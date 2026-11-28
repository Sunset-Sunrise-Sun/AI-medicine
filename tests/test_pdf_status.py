"""Unit tests for the report-PDF acceptance status mapping.

These are pure-logic tests: no PDF library and no PDF file are needed.
Run with either::

    python -m pytest tests/test_pdf_status.py -q
    python -m unittest tests.test_pdf_status -v
"""

from __future__ import annotations

import unittest

from scripts.delivery.pdf_status import (
    VOICE_BLOCKED,
    VOICE_NOT_VERIFIED,
    classify_chart_acceptance,
)

BASE = dict(
    summary_cards_ok=True,
    eeg_waveform_text_evidence=True,
    eeg_band_power_text_evidence=True,
    base_checks_ok=True,
)


def classify(**overrides):
    kwargs = dict(BASE)
    kwargs.update(overrides)
    return classify_chart_acceptance(**kwargs)


class ChartAcceptanceStatusTests(unittest.TestCase):
    def test_both_voice_placeholders_present(self):
        result = classify(
            voice_waveform_placeholder=True,
            voice_spectrogram_placeholder=True,
        )
        self.assertEqual(result["voice_waveform"]["status"], VOICE_BLOCKED)
        self.assertEqual(result["voice_spectrogram"]["status"], VOICE_BLOCKED)
        self.assertEqual(result["summary_cards"]["status"], "PASS")
        self.assertEqual(result["eeg_multi_lead_waveform"]["status"], "PASS_TEXT_EVIDENCE")
        self.assertEqual(result["eeg_band_power"]["status"], "PASS_TEXT_EVIDENCE")
        self.assertEqual(result["partial_report_pdf"]["status"], "PASS")
        self.assertEqual(result["both_modules_success_pdf"]["status"], VOICE_BLOCKED)

    def test_only_waveform_placeholder(self):
        result = classify(
            voice_waveform_placeholder=True,
            voice_spectrogram_placeholder=False,
        )
        self.assertEqual(result["voice_waveform"]["status"], VOICE_BLOCKED)
        self.assertEqual(result["voice_spectrogram"]["status"], VOICE_NOT_VERIFIED)
        self.assertEqual(result["partial_report_pdf"]["status"], "NOT_VERIFIED")
        self.assertEqual(result["both_modules_success_pdf"]["status"], VOICE_NOT_VERIFIED)

    def test_only_spectrogram_placeholder(self):
        result = classify(
            voice_waveform_placeholder=False,
            voice_spectrogram_placeholder=True,
        )
        self.assertEqual(result["voice_waveform"]["status"], VOICE_NOT_VERIFIED)
        self.assertEqual(result["voice_spectrogram"]["status"], VOICE_BLOCKED)
        self.assertEqual(result["partial_report_pdf"]["status"], "NOT_VERIFIED")
        self.assertEqual(result["both_modules_success_pdf"]["status"], VOICE_NOT_VERIFIED)

    def test_no_voice_placeholders(self):
        result = classify(
            voice_waveform_placeholder=False,
            voice_spectrogram_placeholder=False,
        )
        # Absence of a placeholder does NOT prove a real voice chart exists.
        self.assertEqual(result["voice_waveform"]["status"], VOICE_NOT_VERIFIED)
        self.assertEqual(result["voice_spectrogram"]["status"], VOICE_NOT_VERIFIED)
        self.assertEqual(result["partial_report_pdf"]["status"], "NOT_VERIFIED")
        self.assertEqual(result["both_modules_success_pdf"]["status"], VOICE_NOT_VERIFIED)

    def test_other_required_check_failure_does_not_pass(self):
        result = classify(
            voice_waveform_placeholder=True,
            voice_spectrogram_placeholder=True,
            base_checks_ok=False,
        )
        self.assertEqual(result["partial_report_pdf"]["status"], "FAIL")
        # Voice charts must still never be reported as real-chart PASS.
        self.assertEqual(result["voice_waveform"]["status"], VOICE_BLOCKED)
        self.assertEqual(result["voice_spectrogram"]["status"], VOICE_BLOCKED)

    def test_eeg_evidence_failure_marks_eeg_chart_fail(self):
        result = classify(
            voice_waveform_placeholder=True,
            voice_spectrogram_placeholder=True,
            eeg_waveform_text_evidence=False,
            base_checks_ok=False,
        )
        self.assertEqual(result["eeg_multi_lead_waveform"]["status"], "FAIL")
        self.assertEqual(result["partial_report_pdf"]["status"], "FAIL")

    def test_full_report_scenario(self):
        result = classify_chart_acceptance(
            summary_cards_ok=True,
            eeg_waveform_text_evidence=True,
            eeg_band_power_text_evidence=True,
            voice_waveform_placeholder=False,
            voice_spectrogram_placeholder=False,
            base_checks_ok=True,
            report_scenario="full",
            voice_waveform_text_evidence=True,
            voice_spectrogram_text_evidence=True,
        )
        self.assertEqual(result["voice_waveform"]["status"], "TEXT_EVIDENCE_PRESENT")
        self.assertEqual(result["voice_spectrogram"]["status"], "TEXT_EVIDENCE_PRESENT")
        self.assertEqual(result["partial_report_pdf"]["status"], "NOT_VERIFIED")
        self.assertEqual(result["full_report_pdf"]["status"], "PASS_TEXT_EVIDENCE")
        self.assertEqual(result["both_modules_success_pdf"]["status"], "PASS_TEXT_EVIDENCE")
        # still never a plain PASS from text checks
        self.assertNotEqual(result["voice_waveform"]["status"], "PASS")
        self.assertNotEqual(result["voice_spectrogram"]["status"], "PASS")

    def test_voice_charts_are_never_pass(self):
        for wave in (True, False):
            for spec in (True, False):
                result = classify(
                    voice_waveform_placeholder=wave,
                    voice_spectrogram_placeholder=spec,
                )
                self.assertNotEqual(result["voice_waveform"]["status"], "PASS")
                self.assertNotEqual(result["voice_spectrogram"]["status"], "PASS")
                self.assertNotEqual(result["both_modules_success_pdf"]["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
