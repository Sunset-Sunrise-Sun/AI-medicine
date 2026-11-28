"""Command-line single-sample EEG prediction.

Examples
--------
    python -m scripts.eeg.predict_one --list
    python -m scripts.eeg.predict_one --sample EEG-01
    python -m scripts.eeg.predict_one --sample EEG-04 --json-out tmp/eeg04.json
    python -m scripts.eeg.predict_one --edf "data/eeg/raw/nm000114/v1.0.0/<participant_id>/eeg/<participant_id>_task-eyesClosed_eeg.edf"

The command performs real inference on the EDF file.  It never reads a stored
prediction.  Exit code is 0 on success, 2 on a failed module result.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from src.common.contract import validate_result  # noqa: E402
from src.eeg.predict import list_demo_samples, predict_demo_sample, predict_edf  # noqa: E402


def _summarise(result: dict) -> str:
    lines = [
        f"module            : {result['module']}",
        f"status            : {result['status']}",
        f"sample_id         : {result['sample_id']}",
    ]
    if result["status"] == "success":
        q = result["quality"]
        lines += [
            f"predicted_label   : {result['predicted_label']}",
            f"model_score       : {result['model_score']:+.4f}  "
            f"({result.get('score_direction', '')})",
            f"channels used     : {q.get('n_scalp_channels_used')} scalp "
            f"(excluded: {q.get('excluded_channels')})",
            f"duration_sec      : {q.get('duration_sec')}",
            f"clean epochs      : {q.get('n_epochs_clean')}/{q.get('n_epochs_total')}",
            f"artifact_fraction : {q.get('artifact_fraction')}",
            "global rel power  : "
            + ", ".join(
                f"{b}={v:.3f}"
                for b, v in result["visualization"]["band_powers"][
                    "global_relative_power"
                ].items()
            ),
            f"waveform channels : {len(result['visualization']['waveform']['channel_order'])}",
            f"score_description : {result['score_description']}",
        ]
    else:
        lines.append(f"error              : {result.get('error')}")
    problems = validate_result(result)
    lines.append(f"contract           : {'valid' if not problems else problems}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--list", action="store_true", help="list demo samples and exit")
    ap.add_argument("--sample", help="demo sample id, e.g. EEG-01")
    ap.add_argument("--edf", help="path to an EDF file for ad-hoc prediction")
    ap.add_argument("--sample-id", default="EEG-ADHOC", help="sample id for --edf")
    ap.add_argument("--subject-id", default=None, help="internal subject id for --edf")
    ap.add_argument("--json-out", default=None, help="write the full JSON result here")
    args = ap.parse_args(argv)

    if args.list:
        samples = list_demo_samples()
        print(json.dumps(samples, indent=2, ensure_ascii=False))
        return 0

    if not args.sample and not args.edf:
        ap.error("pass --sample, --edf or --list")

    if args.edf:
        edf = Path(args.edf)
        if not edf.is_absolute():
            edf = REPO_ROOT / edf
        result = predict_edf(edf, args.sample_id, args.subject_id)
    else:
        result = predict_demo_sample(args.sample)

    print(_summarise(result))
    if args.json_out:
        out = Path(args.json_out)
        if not out.is_absolute():
            out = REPO_ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nfull JSON -> {out}")
    return 0 if result["status"] == "success" else 2


if __name__ == "__main__":
    sys.exit(main())
