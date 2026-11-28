"""Round 3 regression: five real EEG demo samples through the live API.

The expected decision scores are the Round 1 saved values (also re-verified in
Round 2).  This script never edits the model or the samples; it only asserts that
the running product still returns the same real inference results and that the
response satisfies the frozen contract, the visualization requirements and the
no-leak rules.

Usage (backend must be running)::

    python scripts/delivery/eeg_regression.py \
        --api http://127.0.0.1:8000 \
        --out reports/generated/round3_eeg_regression.json
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

#: Round 1 saved decision scores (data/eeg/demo/demo_index.json), exact values.
EXPECTED = {
    "EEG-01": {"score": 0.5710275309922389, "label": "archive_MDD"},
    "EEG-02": {"score": 1.5484711305563617, "label": "archive_MDD"},
    "EEG-03": {"score": 1.1332645307912406, "label": "archive_MDD"},
    "EEG-04": {"score": 1.109411436108415, "label": "archive_MDD"},
    "EEG-05": {"score": 1.1741746878652286, "label": "archive_MDD"},
}

EEG_CHANNELS = [
    "Fp1", "F3", "C3", "P3", "O1", "F7", "T3", "T5", "Fz",
    "Fp2", "F4", "C4", "P4", "O2", "F8", "T4", "T6", "Cz", "Pz",
]

FORBIDDEN = [
    r"sub-(HS|MDDS)",
    r"[A-Za-z]:\\",
    r"internal_subject_id",
    r"archive_label_of_record",
    r"127\.0\.0\.1",
]


def request(api: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
    url = f"{api}{path}"
    if payload is None:
        req = urllib.request.Request(url, headers={"User-Agent": "round3-regression"})
    else:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "round3-regression"},
            method="POST",
        )
    with urllib.request.urlopen(req, timeout=120) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--out", default="reports/generated/round3_eeg_regression.json")
    args = parser.parse_args()

    results: list[dict] = []
    failures: list[str] = []

    status, health = request(args.api, "/api/health")
    if status != 200 or health.get("modules", {}).get("eeg", {}).get("ready") is not True:
        failures.append("health: EEG module not ready")

    status, samples = request(args.api, "/api/samples")
    sample_ids = [item["sample_id"] for item in samples["eeg"]["samples"]]
    if sample_ids != list(EXPECTED):
        failures.append(f"samples: unexpected EEG sample ids {sample_ids}")
    if samples["eeg"]["samples"] and any(
        set(item) != {"sample_id", "display_name", "description"}
        for item in samples["eeg"]["samples"]
    ):
        failures.append("samples: public sample payload exposes non-public fields")

    for sample_id, expected in EXPECTED.items():
        status, body = request(args.api, "/api/analyze", {"eeg_sample_id": sample_id})
        eeg = body.get("eeg", {})
        viz = eeg.get("visualization", {})
        waveform = viz.get("waveform", {})
        bands = viz.get("band_powers", {})
        checks = {
            "http_200": status == 200,
            "module_success": eeg.get("status") == "success",
            "label_matches": eeg.get("predicted_label") == expected["label"],
            "score_exact": eeg.get("model_score") == expected["score"],
            "score_is_number": isinstance(eeg.get("model_score"), (int, float)),
            "waveform_19_channels": len(waveform.get("channel_order", [])) == 19,
            "waveform_all_channels_present": all(
                ch in waveform.get("channels", {}) for ch in EEG_CHANNELS
            ),
            "waveform_points": len(waveform.get("times_sec", [])) == 256,
            "band_power_4_bands": bands.get("bands") == ["delta", "theta", "alpha", "beta"],
            "band_power_19_channels": len(bands.get("channel_order", [])) == 19,
            "quality_present": bool(eeg.get("quality")),
            "contract_source_note": bool(eeg.get("source_note")),
            "not_probability_language": "不是患病概率" in (eeg.get("score_description") or ""),
        }
        raw = json.dumps(body, ensure_ascii=False)
        leak_checks = {pattern: bool(re.search(pattern, raw)) for pattern in FORBIDDEN}
        checks["no_leak"] = not any(leak_checks.values())
        failed = [name for name, ok in checks.items() if not ok]
        if failed:
            failures.append(f"{sample_id}: failed checks {failed}")
        results.append(
            {
                "sample_id": sample_id,
                "http_status": status,
                "predicted_label": eeg.get("predicted_label"),
                "model_score": eeg.get("model_score"),
                "expected_score": expected["score"],
                "score_matches_exactly": checks["score_exact"],
                "overall_status": body.get("overall_status"),
                "voice_status": body.get("voice", {}).get("status"),
                "voice_error_code": body.get("voice", {}).get("error", {}).get("code"),
                "checks": checks,
                "leak_checks": leak_checks,
            }
        )

    # invalid sample id -> EEG module failure, no crash.  Voice may succeed or
    # fail depending on whether its resources are delivered, so the overall
    # status is scenario-aware and both module statuses are recorded.
    status, body = request(args.api, "/api/analyze", {"eeg_sample_id": "EEG-99"})
    voice_status = body.get("voice", {}).get("status")
    expected_overall = "partial" if voice_status == "success" else "failed"
    invalid_ok = (
        status == 200
        and body.get("eeg", {}).get("status") == "failed"
        and body.get("eeg", {}).get("error", {}).get("code") == "SAMPLE_NOT_FOUND"
        and body.get("overall_status") == expected_overall
        and voice_status in {"success", "failed"}
    )
    if not invalid_ok:
        failures.append("invalid sample id handling failed")

    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "api": args.api,
        "model": "models/eeg/logreg_eeg.joblib (Round 1, unchanged)",
        "expected_scores_source": "Round 1 data/eeg/demo/demo_index.json",
        "eeg_samples": results,
        "invalid_sample_id": {
            "http_status": status,
            "overall_status": body.get("overall_status"),
            "eeg_error_code": body.get("eeg", {}).get("error", {}).get("code"),
            "voice_error_code": body.get("voice", {}).get("error", {}).get("code"),
            "pass": invalid_ok,
        },
        "failures": failures,
        "all_pass": not failures,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    for item in results:
        print(
            f"{item['sample_id']}: {item['predicted_label']} "
            f"score={item['model_score']} exact={item['score_matches_exactly']} "
            f"checks_ok={all(item['checks'].values())}"
        )
    print(f"invalid sample handling: {'PASS' if invalid_ok else 'FAIL'}")
    print(f"ALL PASS: {not failures}  failures={failures}")
    print(f"evidence -> {out}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
