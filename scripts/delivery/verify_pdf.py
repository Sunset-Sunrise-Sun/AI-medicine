"""Verify a generated report PDF (real file checks, not CSS claims).

Checks
------
* page count is sane (1..8) and no page is blank;
* Chinese text extracts without mojibake (CJK code points present);
* required report markers exist (title, five fixed sections, data/limitation note);
* the five fixed deliverables are present: two result cards, four chart sections;
* EEG multi-lead chart data is present (19 channel labels) and four band names;
* forbidden content is absent: export button / dev info / API address / local paths /
  internal subject IDs;
* records PDF metadata + sha256 + rendered page images for visual inspection.

Usage::

    python scripts/delivery/verify_pdf.py \
        --pdf reports/generated/pdf/round3_partial_report.pdf \
        --json reports/generated/pdf/pdf_verification.json \
        --render-dir reports/generated/pdf/pages
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

import pymupdf
from pypdf import PdfReader

CJK = re.compile(r"[\u4e00-\u9fff]")
EEG_CHANNELS = [
    "Fp1", "F3", "C3", "P3", "O1", "F7", "T3", "T5", "Fz",
    "Fp2", "F4", "C4", "P4", "O2", "F8", "T4", "T6", "Cz", "Pz",
]

REQUIRED_MARKERS = [
    "综合分析报告",
    "综合摘要结果",
    "语音波形图",
    "语音频谱图",
    "EEG 多导联波形图",
    "EEG 四频段功率图",
    "数据来源",
    "不是患病概率",
]

FORBIDDEN_PATTERNS = [
    r"导出 PDF",
    r"重新选择样本",
    r"127\.0\.0\.1",
    r"localhost",
    r"/api/",
    r"[A-Za-z]:\\",
    r"sub-(HS|MDDS)",
    r"internal_subject_id",
    r"None",
    r"undefined",
    r"NaN",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--json", required=True)
    parser.add_argument("--render-dir", default="")
    args = parser.parse_args()

    pdf_path = Path(args.pdf)
    if not pdf_path.exists():
        raise SystemExit(f"PDF not found: {pdf_path}")
    raw = pdf_path.read_bytes()

    reader = PdfReader(str(pdf_path))
    pages_text = [(page.extract_text() or "") for page in reader.pages]
    full_text = "\n".join(pages_text)

    doc = pymupdf.open(str(pdf_path))
    page_sizes = [
        {"width_pt": round(page.rect.width, 2), "height_pt": round(page.rect.height, 2)}
        for page in doc
    ]

    rendered = []
    render_dir = Path(args.render_dir) if args.render_dir else None
    if render_dir:
        render_dir.mkdir(parents=True, exist_ok=True)
        for index, page in enumerate(doc):
            pixmap = page.get_pixmap(dpi=110)
            path = render_dir / f"page-{index + 1}.png"
            pixmap.save(path)
            rendered.append({"page": index + 1, "path": str(path), "bytes": path.stat().st_size})

    checks: dict[str, dict] = {}

    def check(name: str, ok: bool, detail: object = "") -> None:
        checks[name] = {"pass": bool(ok), "detail": detail}

    page_count = len(pages_text)
    check("page_count_sane", 1 <= page_count <= 8, f"{page_count} pages")
    check(
        "no_blank_pages",
        all(len(text.strip()) >= 40 for text in pages_text),
        [len(text.strip()) for text in pages_text],
    )
    check("chinese_present", len(CJK.findall(full_text)) > 80, f"{len(CJK.findall(full_text))} CJK chars")
    check(
        "no_mojibake",
        "�" not in full_text and "Ã" not in full_text and "å" not in full_text,
        "replacement/garble markers checked",
    )

    missing = [m for m in REQUIRED_MARKERS if m not in full_text]
    check("required_markers", not missing, {"missing": missing})

    missing_channels = [ch for ch in EEG_CHANNELS if ch not in full_text]
    check("eeg_19_channels_in_pdf", not missing_channels, {"missing": missing_channels})

    bands = {b: (b in full_text or b.capitalize() in full_text) for b in ("delta", "theta", "alpha", "beta")}
    check("four_bands_present", all(bands.values()), bands)

    check(
        "four_chart_sections",
        all(
            marker in full_text
            for marker in ("语音波形图", "语音频谱图", "EEG 多导联波形图", "EEG 四频段功率图")
        ),
        "four chart sections + summary cards",
    )

    forbidden_hits = {p: bool(re.search(p, full_text)) for p in FORBIDDEN_PATTERNS}
    check("no_forbidden_content", not any(forbidden_hits.values()), forbidden_hits)

    # A4 portrait, within tolerance
    check(
        "a4_portrait",
        all(abs(s["width_pt"] - 595.28) < 12 and abs(s["height_pt"] - 841.89) < 12 for s in page_sizes),
        page_sizes,
    )

    ok = all(item["pass"] for item in checks.values())
    report = {
        "pdf": str(pdf_path),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "page_count": page_count,
        "pages": page_sizes,
        "page_text_lengths": [len(t.strip()) for t in pages_text],
        "cjk_chars": len(CJK.findall(full_text)),
        "checks": checks,
        "rendered_pages": rendered,
        "all_pass": ok,
        "text_excerpt": full_text[:1200],
    }
    json_path = Path(args.json)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps({k: report[k] for k in ("pdf", "bytes", "page_count", "all_pass", "checks")},
                     indent=2, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
