"""Round 1 tests: unified contract, EEG parsing, split integrity, real inference.

Run with the standard library runner (no pytest dependency needed)::

    python -m unittest discover -s tests -v

Tests that need local data/models are skipped when those artefacts are absent,
so the suite still runs in a code-only checkout.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from src.common import contract  # noqa: E402
from src.eeg.edf import SCALP_10_20, read_header, read_signals  # noqa: E402

RAW_DIR = REPO_ROOT / "data" / "eeg" / "raw" / "nm000114" / "v1.0.0"
PROCESSED = REPO_ROOT / "data" / "eeg" / "processed"
MODEL = REPO_ROOT / "models" / "eeg" / "logreg_eeg.joblib"

HAVE_DATA = RAW_DIR.exists() and (PROCESSED / "features.npz").exists()
HAVE_MODEL = MODEL.exists() and (PROCESSED / "split.json").exists()


class TestContract(unittest.TestCase):
    def test_eeg_result_valid(self):
        result = contract.eeg_result(
            sample_id="EEG-01",
            predicted_label="archive_MDD",
            model_score=1.23,
            quality={"status": "ok"},
            visualization={"waveform": {"times_sec": [0]}, "band_powers": {"bands": []}},
            source_note="test",
        )
        self.assertEqual(contract.validate_result(result), [])

    def test_voice_result_valid(self):
        result = contract.voice_result(
            sample_id="VOICE-01",
            predicted_label="PT",
            model_score=63.0,
            quality={"status": "ok"},
            visualization={"waveform": {"times": [0]}, "spectrogram": {"freqs": [0]}},
            source_note="test",
        )
        self.assertEqual(contract.validate_result(result), [])

    def test_label_space_is_enforced(self):
        with self.assertRaises(ValueError):
            contract.eeg_result(
                sample_id="x", predicted_label="PT", model_score=1.0,
                quality={"a": 1}, visualization={"waveform": {}, "band_powers": {}},
                source_note="s",
            )
        with self.assertRaises(ValueError):
            contract.voice_result(
                sample_id="x", predicted_label="archive_MDD", model_score=1.0,
                quality={"a": 1}, visualization={"waveform": {}, "spectrogram": {}},
                source_note="s",
            )

    def test_failed_result_carries_no_prediction(self):
        result = contract.failed_result(
            module="eeg", sample_id="x", error_code="SIGNAL_UNUSABLE", message="bad"
        )
        self.assertEqual(result["status"], "failed")
        self.assertIsNone(result["predicted_label"])
        self.assertIsNone(result["model_score"])
        self.assertEqual(contract.validate_result(result), [])

    def test_validator_flags_fabricated_success(self):
        result = contract.failed_result(
            module="eeg", sample_id="x", error_code="SIGNAL_UNUSABLE", message="bad"
        )
        result["predicted_label"] = "archive_MDD"  # illegal on failure
        self.assertTrue(contract.validate_result(result))


@unittest.skipUnless(HAVE_DATA, "local nm000114 data not present")
class TestEdfParsing(unittest.TestCase):
    def _first_edf(self) -> Path:
        return sorted(RAW_DIR.glob("sub-*/eeg/*task-eyesClosed_eeg.edf"))[0]

    def test_header_matches_sidecar(self):
        edf = self._first_edf()
        header = read_header(edf)
        sidecar = json.loads(
            edf.with_name(edf.name.replace("_eeg.edf", "_eeg.json")).read_text(encoding="utf-8")
        )
        self.assertAlmostEqual(header.sfreq, sidecar["SamplingFrequency"], places=3)
        self.assertEqual(header.n_signal_channels, sidecar["EEGChannelCount"])
        # duration may differ by <= 1 sample due to annotation handling
        self.assertLess(abs(header.duration_sec - sidecar["RecordingDuration"]), 1.0)

    def test_scalp_channels_present_and_annotations_excluded(self):
        header = read_header(self._first_edf())
        for ch in SCALP_10_20:
            self.assertIn(ch, header.labels)
        self.assertNotIn("EDF Annotations", header.labels)
        self.assertEqual(header.n_channels - header.n_signal_channels, 1)

    def test_data_shape_and_finite(self):
        edf = self._first_edf()
        data, sfreq, labels, header = read_signals(edf, channels=list(SCALP_10_20))
        self.assertEqual(data.shape[0], len(SCALP_10_20))
        self.assertTrue(np.isfinite(data).all())
        expected = int(round(header.duration_sec * sfreq))
        self.assertEqual(data.shape[1], expected)
        self.assertGreater(float(data.std()), 0.1)

    def test_alpha_is_posterior_dominant(self):
        from scipy.signal import welch

        data, sfreq, labels, _ = read_signals(self._first_edf(), channels=list(SCALP_10_20))
        def alpha_rel(ch):
            f, p = welch(data[labels.index(ch)], fs=sfreq, nperseg=1024)
            band = (f >= 1) & (f <= 40)
            alpha = (f >= 8) & (f <= 13)
            return float(p[alpha].sum() / p[band].sum())
        self.assertGreater(alpha_rel("O1"), alpha_rel("Fp1"))


@unittest.skipUnless(HAVE_DATA, "local nm000114 data not present")
class TestDatasetIntegrity(unittest.TestCase):
    def test_feature_matrix_shape(self):
        feats = np.load(PROCESSED / "features.npz", allow_pickle=False)
        self.assertEqual(feats["X"].shape[1], 76)
        self.assertEqual(len(feats["subject_ids"]), len(set(feats["subject_ids"])))

    def test_duplicates_excluded(self):
        import csv

        with (PROCESSED / "manifest.csv").open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        excluded = {r["subject_id"] for r in rows if r["is_duplicate_excluded"] == "1"}
        self.assertEqual(len(excluded), 2, "expected exactly two duplicate-excluded records")
        self.assertTrue(excluded, "duplicate-excluded set must not be empty")
        feats = np.load(PROCESSED / "features.npz", allow_pickle=False)
        self.assertTrue(excluded.isdisjoint(set(map(str, feats["subject_ids"]))))

    def test_no_scalp_channel_padding(self):
        # every usable subject must have 19 scalp channels available
        import csv

        with (PROCESSED / "manifest.csv").open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        usable = [r for r in rows if r["ok"] == "1"]
        self.assertTrue(usable)
        for row in usable:
            self.assertEqual(int(row["n_scalp_available"]), 19, row["subject_id"])


@unittest.skipUnless(HAVE_MODEL, "trained model not present")
class TestSplitAndInference(unittest.TestCase):
    def test_split_is_subject_disjoint(self):
        split = json.loads((PROCESSED / "split.json").read_text(encoding="utf-8"))
        train = set(split["train"]["subject_ids_internal"])
        test = set(split["test"]["subject_ids_internal"])
        self.assertTrue(train)
        self.assertTrue(test)
        self.assertEqual(len(train & test), 0)
        self.assertEqual(split["test"]["n"], 14)
        self.assertEqual(split["test"]["archive_MDD"], 7)
        self.assertEqual(split["test"]["archive_HC"], 7)

    def test_demo_samples_are_distinct_test_subjects(self):
        index = json.loads((PROCESSED.parent / "demo" / "demo_index.json").read_text(encoding="utf-8"))
        split = json.loads((PROCESSED / "split.json").read_text(encoding="utf-8"))
        test = set(split["test"]["subject_ids_internal"])
        subjects = [s["subject_id"] for s in index["samples"]]
        self.assertEqual(len(subjects), 5)
        self.assertEqual(len(set(subjects)), 5)
        self.assertTrue(set(subjects).issubset(test))
        labels = {s["archive_label_of_record"] for s in index["samples"]}
        self.assertEqual(labels, {"archive_MDD", "archive_HC"})

    def test_real_inference_returns_valid_contract(self):
        from src.eeg.predict import predict_demo_sample

        result = predict_demo_sample("EEG-01")
        self.assertEqual(result["status"], "success", result.get("error"))
        self.assertEqual(contract.validate_result(result), [])
        viz = result["visualization"]
        self.assertGreaterEqual(len(viz["waveform"]["channel_order"]), 10)
        self.assertEqual(viz["band_powers"]["bands"], ["delta", "theta", "alpha", "beta"])
        self.assertEqual(len(viz["band_powers"]["channel_order"]), 19)

    def test_each_demo_sample_runs(self):
        from src.eeg.predict import predict_demo_sample

        for i in range(1, 6):
            result = predict_demo_sample(f"EEG-{i:02d}")
            self.assertEqual(result["status"], "success", f"EEG-{i:02d}: {result.get('error')}")


if __name__ == "__main__":
    unittest.main()
