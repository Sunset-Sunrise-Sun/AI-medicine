"""Build the 5 EEG demo samples and run real inference on each of them.

Selection rule (fixed before looking at predictions, so results cannot be
cherry-picked):

* candidates = subjects in the held-out **test** split only (``split.json``);
* take archive_MDD candidates in ascending internal subject id order -> first 3;
* take archive_HC candidates in ascending internal subject id order -> first 2;
* no sample is replaced or re-ordered because of a correct/incorrect prediction.

The internal index (``data/eeg/demo/demo_index.json``) keeps the real subject id,
archive label and model prediction for audit traceability and stays local
(``data/`` is git-ignored).  The public sample list exposes only
``EEG 样本 01`` .. ``EEG 样本 05`` plus a neutral description.

Outputs
-------
data/eeg/demo/demo_index.json              internal mapping (local only)
reports/generated/eeg_demo_predictions.json aggregate prediction summary (no IDs)
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from src.common.contract import validate_result  # noqa: E402
from src.eeg.predict import predict_edf  # noqa: E402

PROCESSED = REPO_ROOT / "data" / "eeg" / "processed"
RAW_DIR = REPO_ROOT / "data" / "eeg" / "raw" / "nm000114" / "v1.0.0"
DEMO_DIR = REPO_ROOT / "data" / "eeg" / "demo"
REPORT_DIR = REPO_ROOT / "reports" / "generated"

N_PER_CLASS = {"archive_MDD": 3, "archive_HC": 2}


def main() -> int:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    split = json.loads((PROCESSED / "split.json").read_text(encoding="utf-8"))
    test_subjects = split["test"]["subject_ids_internal"]
    per_subject = json.loads((PROCESSED / "per_subject.json").read_text(encoding="utf-8"))

    by_label: dict[str, list[str]] = {"archive_MDD": [], "archive_HC": []}
    for sid in sorted(test_subjects):
        label = per_subject[sid]["archive_label"]
        by_label[label].append(sid)

    chosen: list[tuple[str, str]] = []
    for label, n in N_PER_CLASS.items():
        pool = by_label[label]
        if len(pool) < n:
            print(f"WARNING: only {len(pool)} {label} test subjects, need {n}", flush=True)
        chosen.extend((sid, label) for sid in pool[:n])

    samples = []
    predictions = []
    for idx, (sid, label) in enumerate(chosen, 1):
        sample_id = f"EEG-{idx:02d}"
        edf_rel = f"data/eeg/raw/nm000114/v1.0.0/{sid}/eeg/{sid}_task-eyesClosed_eeg.edf"
        edf_path = REPO_ROOT / edf_rel
        print(f"[{idx}/{len(chosen)}] {sample_id} <- subject {sid} ({label})", flush=True)
        result = predict_edf(edf_path, sample_id, sid)
        problems = validate_result(result)
        if problems:
            raise SystemExit(f"{sample_id}: contract violations {problems}")
        if result["status"] != "success":
            raise SystemExit(f"{sample_id}: inference failed: {result.get('error')}")

        record = {
            "sample_id": sample_id,
            "display_name": f"EEG 样本 {idx:02d}",
            "description": "闭眼静息态脑电记录（10 秒多导联片段）",
            "subject_id": sid,
            "archive_label_of_record": label,
            "edf_relpath": edf_rel,
            "n_channels_total": result["quality"]["n_channels_total"],
            "duration_sec": result["quality"]["duration_sec"],
            "n_epochs_clean": result["quality"]["n_epochs_clean"],
            "predicted_label": result["predicted_label"],
            "model_score": result["model_score"],
            "correct": result["predicted_label"] == label,
        }
        samples.append(record)
        predictions.append(record)
        print(
            f"        predicted={result['predicted_label']} score={result['model_score']:+.3f} "
            f"true={label} correct={record['correct']}",
            flush=True,
        )

    index = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "note": (
            "INTERNAL audit index. Contains subject IDs and true archive labels; "
            "never expose to the frontend or commit to the public repository."
        ),
        "selection_rule": (
            "held-out test subjects only; first 3 archive_MDD and first 2 archive_HC "
            "by ascending internal subject id; no replacement based on predictions"
        ),
        "n_samples": len(samples),
        "n_distinct_subjects": len({s["subject_id"] for s in samples}),
        "label_coverage": {
            "archive_MDD": sum(1 for s in samples if s["archive_label_of_record"] == "archive_MDD"),
            "archive_HC": sum(1 for s in samples if s["archive_label_of_record"] == "archive_HC"),
        },
        "samples": samples,
    }
    (DEMO_DIR / "demo_index.json").write_text(
        json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    aggregate = {
        "generated_utc": index["generated_utc"],
        "n_samples": len(predictions),
        "n_correct": sum(1 for p in predictions if p["correct"]),
        "n_incorrect": sum(1 for p in predictions if not p["correct"]),
        "label_coverage": index["label_coverage"],
        "note": (
            "results are reported exactly as produced; samples were not replaced "
            "after seeing predictions"
        ),
        "per_sample": [
            {
                "sample_id": p["sample_id"],
                "predicted_label": p["predicted_label"],
                "model_score": round(float(p["model_score"]), 4),
                "correct": p["correct"],
            }
            for p in predictions
        ],
    }
    (REPORT_DIR / "eeg_demo_predictions.json").write_text(
        json.dumps(aggregate, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"wrote {DEMO_DIR / 'demo_index.json'}", flush=True)
    print(f"wrote {REPORT_DIR / 'eeg_demo_predictions.json'}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
