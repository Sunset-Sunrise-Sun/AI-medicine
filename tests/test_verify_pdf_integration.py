"""Integration tests for the full ``verify_pdf.py`` entry point.

PDF parsing is replaced with fakes (allowed: "Mock PDF Reader"), so no real PDF,
model or EEG data is needed.  Every case calls the complete ``verify_pdf()``
flow, not just the status-mapping helper.

Run::

    python -m pytest tests/test_verify_pdf_integration.py -q
    python -m unittest tests.test_verify_pdf_integration -v
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import scripts.delivery.verify_pdf as vp

VOICE_CHECK_KEYS = (
    "voice_waveform_placeholder",
    "voice_spectrogram_placeholder",
    "voice_placeholders_present",
)


def make_text(
    *,
    wave_placeholder: bool,
    spec_placeholder: bool,
    include_required_marker: bool = True,
    drop_channel: str | None = None,
    voice_full: bool = False,
) -> str:
    """Build a report-like text with controllable voice placeholders."""
    parts: list[str] = []
    if include_required_marker:
        parts.append("综合分析报告")
        parts.append("数据来源：NEMAR 与 Androids")
        parts.append("模型分数不是患病概率")
    parts.extend(["本次分析结论", "语音模块", "EEG 模块"])
    parts.append("语音波形图")
    if wave_placeholder:
        parts.append("语音波形图暂不可用")
    if voice_full:
        parts.append("相对幅度")
    parts.append("语音频谱图")
    if spec_placeholder:
        parts.append("语音频谱图暂不可用")
    if voice_full:
        parts.append("纵轴：频率")
        parts.append("相对 dB")
    parts.append("EEG 多导联波形图")
    parts.extend(ch for ch in vp.EEG_CHANNELS if ch != drop_channel)
    parts.extend(["EEG 四频段功率图", "Delta Theta Alpha Beta"])

    # required marker「不是患病概率」only when requested as present
    if include_required_marker:
        parts.append("本模型分数不是患病概率")
    else:
        parts = [p for p in parts if "不是患病概率" not in p]
        parts = [p for p in parts if p != "数据来源：NEMAR 与 Androids"]

    # Enough CJK content to satisfy the "chinese_present" threshold.
    parts.append(
        "研究演示报告用于本地验收与结果复核，内容仅作技术验证，"
        "不构成临床诊断，也不对个体健康状况作出判断。"
        "本段为校验用占位说明文字，用于确保报告文本长度符合实际排版。"
    )
    parts.append("报告包含综合摘要、语音图表与脑电图表等固定内容。")
    return "\n".join(parts)


class _FakePdfPage:
    def __init__(self, text: str) -> None:
        self._text = text

    def extract_text(self) -> str:
        return self._text


class _FakeReader:
    def __init__(self, texts: list[str]) -> None:
        self.pages = [_FakePdfPage(text) for text in texts]


class _FakeDocPage:
    def __init__(self) -> None:
        self.rect = SimpleNamespace(width=595.28, height=841.89)

    def get_pixmap(self, dpi: int = 110):  # pragma: no cover - rendering disabled in tests
        return SimpleNamespace(save=lambda path: Path(path).write_bytes(b"png"))


class _FakeDoc:
    def __init__(self, pages: int = 1) -> None:
        self._pages = [_FakeDocPage() for _ in range(pages)]

    def __iter__(self):
        return iter(self._pages)


def run_verify(text: str) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as handle:
        handle.write(b"%PDF-1.4 fake integration test pdf")
        pdf_path = Path(handle.name)
    try:
        with patch.object(vp, "PdfReader", lambda path: _FakeReader([text])), patch.object(
            vp.pymupdf, "open", lambda path: _FakeDoc(1)
        ):
            return vp.verify_pdf(pdf_path)
    finally:
        pdf_path.unlink(missing_ok=True)


class VerifyPdfIntegrationTests(unittest.TestCase):
    def assert_voice_checks_exist(self, report: dict) -> None:
        for key in VOICE_CHECK_KEYS:
            self.assertIn(key, report["checks"], f"missing voice check: {key}")

    def assert_scope_matches_partial(self, report: dict) -> None:
        """all_pass_scope must quote the actual partial_report_pdf status."""
        status = report["chart_acceptance"]["partial_report_pdf"]["status"]
        self.assertIn(
            f"partial-report automated acceptance: {status}.",
            report["all_pass_scope"],
            "all_pass_scope must match chart_acceptance['partial_report_pdf']['status']",
        )

    def test_case1_both_voice_placeholders(self):
        report = run_verify(make_text(wave_placeholder=True, spec_placeholder=True))
        self.assert_voice_checks_exist(report)
        self.assertTrue(report["checks"]["voice_waveform_placeholder"]["pass"])
        self.assertTrue(report["checks"]["voice_spectrogram_placeholder"]["pass"])
        self.assertTrue(report["checks"]["voice_placeholders_present"]["pass"])

        ca = report["chart_acceptance"]
        self.assertEqual(ca["voice_waveform"]["status"], "BLOCKED")
        self.assertEqual(ca["voice_spectrogram"]["status"], "BLOCKED")
        self.assertEqual(ca["summary_cards"]["status"], "PASS")
        self.assertEqual(ca["eeg_multi_lead_waveform"]["status"], "PASS_TEXT_EVIDENCE")
        self.assertEqual(ca["eeg_band_power"]["status"], "PASS_TEXT_EVIDENCE")
        self.assertEqual(ca["partial_report_pdf"]["status"], "PASS")
        self.assertEqual(ca["both_modules_success_pdf"]["status"], "BLOCKED")
        self.assertTrue(report["all_pass"])
        self.assert_scope_matches_partial(report)
        self.assertIn("partial-report automated acceptance: PASS.", report["all_pass_scope"])

    def test_case2_only_waveform_placeholder(self):
        report = run_verify(make_text(wave_placeholder=True, spec_placeholder=False))
        self.assert_voice_checks_exist(report)
        self.assertTrue(report["checks"]["voice_waveform_placeholder"]["pass"])
        self.assertFalse(report["checks"]["voice_spectrogram_placeholder"]["pass"])
        self.assertFalse(report["checks"]["voice_placeholders_present"]["pass"])

        ca = report["chart_acceptance"]
        self.assertEqual(ca["voice_waveform"]["status"], "BLOCKED")
        self.assertEqual(ca["voice_spectrogram"]["status"], "NOT_VERIFIED")
        self.assertEqual(ca["partial_report_pdf"]["status"], "NOT_VERIFIED")
        self.assertFalse(report["all_pass"])
        self.assertIn("voice waveform=BLOCKED", report["all_pass_scope"])
        self.assertIn("voice spectrogram=NOT_VERIFIED", report["all_pass_scope"])
        self.assert_scope_matches_partial(report)
        self.assertIn(
            "partial-report automated acceptance: NOT_VERIFIED.", report["all_pass_scope"]
        )

    def test_case3_only_spectrogram_placeholder(self):
        report = run_verify(make_text(wave_placeholder=False, spec_placeholder=True))
        self.assert_voice_checks_exist(report)
        self.assertFalse(report["checks"]["voice_waveform_placeholder"]["pass"])
        self.assertTrue(report["checks"]["voice_spectrogram_placeholder"]["pass"])
        self.assertFalse(report["checks"]["voice_placeholders_present"]["pass"])

        ca = report["chart_acceptance"]
        self.assertEqual(ca["voice_waveform"]["status"], "NOT_VERIFIED")
        self.assertEqual(ca["voice_spectrogram"]["status"], "BLOCKED")
        self.assertEqual(ca["partial_report_pdf"]["status"], "NOT_VERIFIED")
        self.assertFalse(report["all_pass"])
        self.assert_scope_matches_partial(report)

    def test_case4_no_voice_placeholders(self):
        report = run_verify(make_text(wave_placeholder=False, spec_placeholder=False))
        # The checks must still exist even though both placeholders are absent.
        self.assert_voice_checks_exist(report)
        self.assertFalse(report["checks"]["voice_waveform_placeholder"]["pass"])
        self.assertFalse(report["checks"]["voice_spectrogram_placeholder"]["pass"])
        self.assertFalse(report["checks"]["voice_placeholders_present"]["pass"])

        ca = report["chart_acceptance"]
        self.assertEqual(ca["voice_waveform"]["status"], "NOT_VERIFIED")
        self.assertEqual(ca["voice_spectrogram"]["status"], "NOT_VERIFIED")
        self.assertEqual(ca["partial_report_pdf"]["status"], "NOT_VERIFIED")
        self.assertFalse(report["all_pass"])
        self.assertIn("voice waveform=NOT_VERIFIED", report["all_pass_scope"])
        self.assertIn("voice spectrogram=NOT_VERIFIED", report["all_pass_scope"])
        self.assertNotIn("voice waveform=BLOCKED", report["all_pass_scope"])
        self.assert_scope_matches_partial(report)
        self.assertIn(
            "partial-report automated acceptance: NOT_VERIFIED.", report["all_pass_scope"]
        )

    def test_case5_other_required_check_failure(self):
        report = run_verify(
            make_text(
                wave_placeholder=True,
                spec_placeholder=True,
                include_required_marker=False,
            )
        )
        self.assertFalse(report["checks"]["required_markers"]["pass"])
        ca = report["chart_acceptance"]
        self.assertEqual(ca["partial_report_pdf"]["status"], "FAIL")
        self.assertFalse(report["all_pass"])
        # Voice evidence is still recorded honestly.
        self.assertEqual(ca["voice_waveform"]["status"], "BLOCKED")
        self.assertEqual(ca["voice_spectrogram"]["status"], "BLOCKED")
        self.assert_scope_matches_partial(report)
        self.assertIn("partial-report automated acceptance: FAIL.", report["all_pass_scope"])

    def test_case6_eeg_evidence_failure(self):
        report = run_verify(
            make_text(wave_placeholder=True, spec_placeholder=True, drop_channel="Pz")
        )
        self.assertFalse(report["checks"]["eeg_waveform_text_evidence"]["pass"])
        ca = report["chart_acceptance"]
        self.assertEqual(ca["eeg_multi_lead_waveform"]["status"], "FAIL")
        self.assertEqual(ca["partial_report_pdf"]["status"], "FAIL")
        self.assertFalse(report["all_pass"])
        self.assert_scope_matches_partial(report)
        self.assertIn("partial-report automated acceptance: FAIL.", report["all_pass_scope"])

    def test_case7_full_report_with_voice_charts(self):
        report = run_verify(
            make_text(
                wave_placeholder=False,
                spec_placeholder=False,
                voice_full=True,
            )
        )
        self.assertEqual(report["report_scenario"], "full")
        for key in VOICE_CHECK_KEYS:
            self.assertIn(key, report["checks"])
        self.assertFalse(report["checks"]["voice_waveform_placeholder"]["pass"])
        self.assertFalse(report["checks"]["voice_spectrogram_placeholder"]["pass"])
        self.assertFalse(report["checks"]["voice_placeholders_present"]["pass"])
        self.assertTrue(report["checks"]["voice_waveform_text_evidence"]["pass"])
        self.assertTrue(report["checks"]["voice_spectrogram_text_evidence"]["pass"])

        ca = report["chart_acceptance"]
        self.assertEqual(ca["voice_waveform"]["status"], "TEXT_EVIDENCE_PRESENT")
        self.assertEqual(ca["voice_spectrogram"]["status"], "TEXT_EVIDENCE_PRESENT")
        self.assertEqual(ca["partial_report_pdf"]["status"], "NOT_VERIFIED")
        self.assertEqual(ca["full_report_pdf"]["status"], "PASS_TEXT_EVIDENCE")
        self.assertEqual(ca["both_modules_success_pdf"]["status"], "PASS_TEXT_EVIDENCE")
        self.assertTrue(report["all_pass"])
        self.assertIn("report scenario=full", report["all_pass_scope"])
        self.assertIn(
            "full-report automated acceptance: PASS_TEXT_EVIDENCE.",
            report["all_pass_scope"],
        )

    def test_voice_charts_are_never_pass(self):
        for wave in (True, False):
            for spec in (True, False):
                report = run_verify(
                    make_text(wave_placeholder=wave, spec_placeholder=spec)
                )
                ca = report["chart_acceptance"]
                self.assertNotEqual(ca["voice_waveform"]["status"], "PASS")
                self.assertNotEqual(ca["voice_spectrogram"]["status"], "PASS")
                self.assert_scope_matches_partial(report)


if __name__ == "__main__":
    unittest.main()
