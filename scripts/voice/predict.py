#!/usr/bin/env python
"""Single-WAV voice prediction CLI (Task B, Round 1).

    python scripts/voice/predict.py data/voice/sample_01.wav
    python scripts/voice/predict.py <wav> --model models/voice/androids_model_v2.pkl
    python scripts/voice/predict.py <wav> --sample-id demo-03 --out result.json

Runs the member's Androids V2 model through ``src.voice.adapter.predict_wav`` and
prints the unified contract JSON.  A missing model/dependency or invalid audio
is printed as a ``status == "failed"`` contract result -- this CLI never
fabricates a prediction.

Exit codes
----------
0  contract result has ``status == "success"``
2  contract result has ``status == "failed"`` (reason in ``error.code``)
3  usage error (bad arguments, nothing executed)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.common.contract import validate_result  # noqa: E402
from src.voice import adapter  # noqa: E402


def prefer_utf8_when_piped() -> None:
    """Capturing tools (pipes) decode UTF-8; keep an interactive console's own code page."""
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream is not None and hasattr(stream, "reconfigure") and not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the Androids V2 voice model on one 16-bit PCM WAV and "
        "print the unified contract JSON.",
    )
    parser.add_argument("wav", help="16-bit PCM WAV file (>= 5 seconds)")
    parser.add_argument(
        "--model",
        default=None,
        help="trained V2 pickle (default: models/voice/androids_model_v2.pkl "
        "or $VOICE_MODEL_PATH)",
    )
    parser.add_argument(
        "--repo",
        default=None,
        help="member's read-only Androids V2 checkout (default: ../_external/"
        "androids_v2 or $VOICE_REPO_DIR)",
    )
    parser.add_argument(
        "--sample-id",
        default=None,
        help="sample identifier returned in the contract (default: WAV stem)",
    )
    parser.add_argument("--out", default=None, help="also write the JSON here")
    parser.add_argument(
        "--indent", type=int, default=2, help="JSON indent (default: 2)"
    )
    parser.add_argument("--timeout", type=int, default=180, help="subprocess timeout")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    prefer_utf8_when_piped()
    args = parse_args(argv)
    wav = Path(args.wav)
    if not wav.is_file():
        print(f"[ERROR] WAV 文件不存在: {wav}", file=sys.stderr)
        return 3

    result = adapter.predict_wav(
        wav,
        sample_id=args.sample_id,
        model_path=args.model,
        repo_dir=args.repo,
        timeout_s=args.timeout,
    )
    problems = validate_result(result)
    if problems:
        print(f"[ERROR] 结果不符合统一契约: {problems}", file=sys.stderr)
        return 2

    payload = json.dumps(result, ensure_ascii=False, indent=args.indent)
    print(payload)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload + "\n", encoding="utf-8")
        print(f"[INFO] JSON 已写入 {out_path}", file=sys.stderr)

    if result["status"] == "success":
        print(
            f"[INFO] 成功: {result['sample_id']} -> {result['predicted_label']} "
            f"(score={result['model_score']}, 研究用模型分数，不是患病概率)",
            file=sys.stderr,
        )
        return 0
    print(
        f"[BLOCKED] {result['sample_id']}: {result['error']['code']} - "
        f"{result['error']['message']}",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
