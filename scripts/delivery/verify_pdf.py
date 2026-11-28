"""Verify a generated report PDF — text/geometry checks, with explicit chart scope.

What this script CAN prove from the PDF file itself
--------------------------------------------------
* page count is sane (1..8) and no page is blank;
* Chinese text extracts without mojibake;
* the required report markers exist (title, summary, chart **section headings**,
  data-source / limitation note);
* EEG text-level evidence is present: 19 channel labels and four band names;
* whether each voice **not-ready placeholder** is present (always recorded);
* forbidden content is absent (export button / dev info / API address / local
  paths / internal subject IDs);
* PDF metadata + sha256 + rendered page images are recorded for visual review.

What this script does NOT prove
-------------------------------
* Text presence alone does not prove a chart was drawn.  A chart **section
  heading** is recorded as `chart_section_headings_present`, never as a real
  chart.  Real EEG chart rendering must be confirmed by the rendered page images
  (or manual inspection); this script does not perform image recognition.
* Voice waveform / spectrogram can never become PASS from text checks.  They are
  BLOCKED when the not-ready placeholder is present, and NOT_VERIFIED when the
  placeholder is absent (absence does not prove a real chart).

`all_pass` is the automated acceptance result for a **partial report PDF**
(EEG verified, voice resources not delivered).  It is false whenever a voice
placeholder is missing or another required check fails.  It does not mean the
voice model is complete.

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

try:  # package import (pytest / `python -m scripts.delivery.verify_pdf`)
    from scripts.delivery.pdf_status import classify_chart_acceptance
except ImportError:  # direct script execution
    from pdf_status import classify_chart_acceptance

CJK = re.compile(r"[\u4e00-\u9fff]")
EEG_CHANNELS = [
    "Fp1", "F3", "C3", "P3", "O1", "F7", "T3", "T5", "Fz",
    "Fp2", "F4", "C4", "P4", "O2", "F8", "T4", "T6", "Cz", "Pz",
]
BANDS = ("delta", "theta", "alpha", "beta")

VOICE_WAVEFORM_HEADING = "语音波形图"
VOICE_SPECTROGRAM_HEADING = "语音频谱图"
VOICE_WAVEFORM_PLACEHOLDER = "语音波形图暂不可用"
VOICE_SPECTROGRAM_PLACEHOLDER = "语音频谱图暂不可用"
EEG_WAVEFORM_HEADING = "EEG 多导联波形图"
EEG_BAND_POWER_HEADING = "EEG 四频段功率图"

#: Text that only exists when the real voice charts are rendered (axis/caption
#: text); used as *text evidence* for a full report, never as chart PASS.
VOICE_WAVEFORM_AXIS_TEXT = "相对幅度"
VOICE_SPECTROGRAM_AXIS_TEXT = "纵轴：频率"
VOICE_SPECTROGRAM_CAPTION_TEXT = "相对 dB"

REQUIRED_MARKERS = [
    "综合分析报告",
    "本次分析结论",
    VOICE_WAVEFORM_HEADING,
    VOICE_SPECTROGRAM_HEADING,
    EEG_WAVEFORM_HEADING,
    EEG_BAND_POWER_HEADING,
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

#: Checks that are themselves voice/status evidence, not "other required checks".
_NOT_BASE_CHECKS = {
    "voice_waveform_placeholder",
    "voice_spectrogram_placeholder",
    "voice_placeholders_present",
    "voice_waveform_text_evidence",
    "voice_spectrogram_text_evidence",
    "voice_render_scenario",
    "voice_real_charts_not_claimed",
    "chart_acceptance_semantics",
}


def _placeholder_after_heading(text: str, heading: str, placeholder: str) -> bool:
    """True when the not-ready placeholder appears inside that chart section."""
    start = text.find(heading)
    if start < 0:
        return False
    end = text.find(EEG_WAVEFORM_HEADING, start + len(heading))
    if end < 0:
        end = len(text)
    return placeholder in text[start:end]


def verify_pdf(
    pdf_path: str | Path,
    *,
    json_path: str | Path | None = None,
    render_dir: str | Path | None = None,
) -> dict:
    """Run the full verification flow and return the evidence dict.

    This is the single entry point used by the CLI and by the integration tests.
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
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
    if render_dir:
        render_path = Path(render_dir)
        render_path.mkdir(parents=True, exist_ok=True)
        for index, page in enumerate(doc):
            pixmap = page.get_pixmap(dpi=110)
            path = render_path / f"page-{index + 1}.png"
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

    # ---------------------------------------------------------------- EEG charts
    missing_channels = [ch for ch in EEG_CHANNELS if ch not in full_text]
    eeg_waveform_text_evidence = not missing_channels
    check(
        "eeg_waveform_text_evidence",
        eeg_waveform_text_evidence,
        {
            "missing_channels": missing_channels,
            "scope": "19 channel labels present in PDF text; real drawing confirmed by rendered pages",
        },
    )

    bands = {b: (b in full_text or b.capitalize() in full_text) for b in BANDS}
    eeg_band_text_evidence = all(bands.values())
    check(
        "eeg_band_power_text_evidence",
        eeg_band_text_evidence,
        {"bands": bands, "scope": "four band names present in PDF text"},
    )

    # ---------------------------------------------- voice placeholders (always)
    voice_wave_placeholder = _placeholder_after_heading(
        full_text, VOICE_WAVEFORM_HEADING, VOICE_WAVEFORM_PLACEHOLDER
    )
    voice_spec_placeholder = _placeholder_after_heading(
        full_text, VOICE_SPECTROGRAM_HEADING, VOICE_SPECTROGRAM_PLACEHOLDER
    )
    check(
        "voice_waveform_placeholder",
        voice_wave_placeholder,
        {
            "present": voice_wave_placeholder,
            "expected_for_partial_report": True,
            "scope": "placeholder only; NOT a real voice chart",
        },
    )
    check(
        "voice_spectrogram_placeholder",
        voice_spec_placeholder,
        {
            "present": voice_spec_placeholder,
            "expected_for_partial_report": True,
            "scope": "placeholder only; NOT a real voice chart",
        },
    )
    check(
        "voice_placeholders_present",
        voice_wave_placeholder and voice_spec_placeholder,
        {
            "waveform_present": voice_wave_placeholder,
            "spectrogram_present": voice_spec_placeholder,
            "scope": "both placeholders expected for the current partial report",
        },
    )
    check(
        "voice_real_charts_not_claimed",
        True,
        "voice chart placeholders are recorded as BLOCKED/NOT_VERIFIED, never real-chart PASS",
    )

    # Voice chart text evidence (axis/caption text) distinguishes a real full
    # report from a partial report; this is still text evidence, never PASS.
    voice_wave_text_evidence = VOICE_WAVEFORM_AXIS_TEXT in full_text
    voice_spec_text_evidence = (
        VOICE_SPECTROGRAM_AXIS_TEXT in full_text
        or VOICE_SPECTROGRAM_CAPTION_TEXT in full_text
    )
    check(
        "voice_waveform_text_evidence",
        voice_wave_text_evidence,
        {
            "marker": VOICE_WAVEFORM_AXIS_TEXT,
            "scope": "axis text present in PDF text; drawing confirmed by rendered pages",
        },
    )
    check(
        "voice_spectrogram_text_evidence",
        voice_spec_text_evidence,
        {
            "markers": [VOICE_SPECTROGRAM_AXIS_TEXT, VOICE_SPECTROGRAM_CAPTION_TEXT],
            "scope": "axis/caption text present in PDF text; drawing confirmed by rendered pages",
        },
    )

    both_placeholders = voice_wave_placeholder and voice_spec_placeholder
    no_placeholders = (not voice_wave_placeholder) and (not voice_spec_placeholder)
    if both_placeholders:
        report_scenario = "partial"
    elif no_placeholders and voice_wave_text_evidence and voice_spec_text_evidence:
        report_scenario = "full"
    else:
        report_scenario = "inconsistent"
    check(
        "voice_render_scenario",
        report_scenario != "inconsistent",
        {
            "scenario": report_scenario,
            "placeholders": {
                "waveform": voice_wave_placeholder,
                "spectrogram": voice_spec_placeholder,
            },
            "text_evidence": {
                "waveform": voice_wave_text_evidence,
                "spectrogram": voice_spec_text_evidence,
            },
        },
    )

    # ---------------------------------------------------- headings are not charts
    headings_present = all(
        marker in full_text
        for marker in (
            VOICE_WAVEFORM_HEADING,
            VOICE_SPECTROGRAM_HEADING,
            EEG_WAVEFORM_HEADING,
            EEG_BAND_POWER_HEADING,
        )
    )
    check(
        "chart_section_headings_present",
        headings_present,
        "only checks that the four chart SECTION HEADINGS exist; it does NOT prove charts were drawn",
    )
    check(
        "summary_cards_present",
        "本次分析结论" in full_text and "语音模块" in full_text and "EEG 模块" in full_text,
        "summary section heading + both module cards",
    )

    forbidden_hits = {p: bool(re.search(p, full_text)) for p in FORBIDDEN_PATTERNS}
    check("no_forbidden_content", not any(forbidden_hits.values()), forbidden_hits)

    # A4 portrait, within tolerance
    check(
        "a4_portrait",
        all(abs(s["width_pt"] - 595.28) < 12 and abs(s["height_pt"] - 841.89) < 12 for s in page_sizes),
        page_sizes,
    )

    # ------------------------------------------------------- acceptance mapping
    base_checks_ok = all(
        item["pass"] for name, item in checks.items() if name not in _NOT_BASE_CHECKS
    )
    chart_acceptance = classify_chart_acceptance(
        summary_cards_ok=checks["summary_cards_present"]["pass"],
        eeg_waveform_text_evidence=eeg_waveform_text_evidence,
        eeg_band_power_text_evidence=eeg_band_text_evidence,
        voice_waveform_placeholder=voice_wave_placeholder,
        voice_spectrogram_placeholder=voice_spec_placeholder,
        base_checks_ok=base_checks_ok,
        report_scenario=report_scenario,
        voice_waveform_text_evidence=voice_wave_text_evidence,
        voice_spectrogram_text_evidence=voice_spec_text_evidence,
    )
    wave_status = chart_acceptance["voice_waveform"]["status"]
    spec_status = chart_acceptance["voice_spectrogram"]["status"]
    partial_status = chart_acceptance["partial_report_pdf"]["status"]
    full_status = chart_acceptance["full_report_pdf"]["status"]
    check(
        "chart_acceptance_semantics",
        wave_status != "PASS" and spec_status != "PASS",
        {
            "voice_statuses": {"waveform": wave_status, "spectrogram": spec_status},
            "rule": (
                "voice charts are BLOCKED (placeholder) or NOT_VERIFIED/TEXT_EVIDENCE "
                "(no placeholder); never PASS from text checks"
            ),
        },
    )

    scenario_ok = (report_scenario == "partial" and both_placeholders) or (
        report_scenario == "full" and voice_wave_text_evidence and voice_spec_text_evidence
    )
    ok = base_checks_ok and scenario_ok
    all_pass_scope = (
        "automated text/geometry checks only; real chart drawing must be confirmed by "
        "rendered page images. "
        f"report scenario={report_scenario}; "
        f"voice waveform={wave_status}, voice spectrogram={spec_status}; "
        f"partial-report automated acceptance: {partial_status}. "
        f"full-report automated acceptance: {full_status}. "
        "voice charts are never PASS from text checks."
    )
    report = {
        "pdf": str(pdf_path),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "page_count": page_count,
        "pages": page_sizes,
        "page_text_lengths": [len(t.strip()) for t in pages_text],
        "cjk_chars": len(CJK.findall(full_text)),
        "report_scenario": report_scenario,
        "checks": checks,
        "chart_acceptance": chart_acceptance,
        "all_pass": ok,
        "all_pass_scope": all_pass_scope,
        "rendered_pages": rendered,
        "text_excerpt": full_text[:1200],
    }
    if json_path:
        output = Path(json_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--json", required=True)
    parser.add_argument("--render-dir", default="")
    args = parser.parse_args(argv)

    report = verify_pdf(
        args.pdf,
        json_path=args.json,
        render_dir=args.render_dir or None,
    )
    print(
        json.dumps(
            {
                "pdf": report["pdf"],
                "bytes": report["bytes"],
                "page_count": report["page_count"],
                "all_pass": report["all_pass"],
                "all_pass_scope": report["all_pass_scope"],
                "chart_acceptance": report["chart_acceptance"],
                "checks": report["checks"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if report["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
