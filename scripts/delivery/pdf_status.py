"""Pure acceptance-status mapping for report PDFs (no PDF-library dependencies).

Kept separate from ``verify_pdf.py`` so the status rules can be unit-tested
without pymupdf/pypdf.  The rules are deliberately conservative:

* A chart **section heading** is never treated as a real chart.
* A not-ready **placeholder** means the corresponding voice chart is BLOCKED.
* If a voice placeholder is absent, text checks still cannot prove a real voice
  chart exists, so the status is NOT_VERIFIED (never PASS).
* ``partial_report_pdf`` is PASS only when the automated base checks pass AND
  both voice placeholders are present (the real partial-report shape); if other
  required checks fail it is FAIL; otherwise NOT_VERIFIED.
* ``both_modules_success_pdf`` is BLOCKED while both placeholders are present;
  otherwise it is NOT_VERIFIED because a real voice report needs its own file.
"""

from __future__ import annotations

VOICE_BLOCKED = "BLOCKED"
VOICE_NOT_VERIFIED = "NOT_VERIFIED"


def classify_chart_acceptance(
    *,
    summary_cards_ok: bool,
    eeg_waveform_text_evidence: bool,
    eeg_band_power_text_evidence: bool,
    voice_waveform_placeholder: bool,
    voice_spectrogram_placeholder: bool,
    base_checks_ok: bool,
) -> dict[str, dict[str, str]]:
    """Map automated evidence flags to the per-chart acceptance statuses.

    ``base_checks_ok`` must cover every PDF/geometry/text check except the voice
    placeholder checks themselves and this mapping's own self-check.
    """
    summary_ok = bool(summary_cards_ok)
    eeg_wave_ok = bool(eeg_waveform_text_evidence)
    eeg_band_ok = bool(eeg_band_power_text_evidence)
    wave_placeholder = bool(voice_waveform_placeholder)
    spec_placeholder = bool(voice_spectrogram_placeholder)
    base_ok = bool(base_checks_ok)

    def voice_status(placeholder: bool, label: str) -> dict[str, str]:
        if placeholder:
            return {
                "status": VOICE_BLOCKED,
                "evidence": f"{label} shows a not-ready placeholder; no real voice chart",
            }
        return {
            "status": VOICE_NOT_VERIFIED,
            "evidence": (
                f"{label} has no placeholder, but text/geometry checks cannot prove "
                "a real voice chart; needs a separate real-voice PDF"
            ),
        }

    both_placeholders = wave_placeholder and spec_placeholder

    if not base_ok:
        partial_status = "FAIL"
        partial_evidence = "required automated checks failed; report cannot pass"
    elif both_placeholders and summary_ok and eeg_wave_ok and eeg_band_ok:
        partial_status = "PASS"
        partial_evidence = "voice not ready (both placeholders) + EEG charts have text evidence"
    else:
        partial_status = "NOT_VERIFIED"
        partial_evidence = (
            "voice state incomplete or EEG text evidence missing; cannot classify as partial report"
        )

    if both_placeholders:
        both_success_status = VOICE_BLOCKED
        both_success_evidence = "voice model/WAV are not delivered; not fabricated"
    else:
        both_success_status = VOICE_NOT_VERIFIED
        both_success_evidence = "needs a separate real-voice PDF; text checks cannot prove it"

    return {
        "summary_cards": {
            "status": "PASS" if summary_ok else "FAIL",
            "evidence": "summary heading + voice/EEG result cards",
        },
        "eeg_multi_lead_waveform": {
            "status": "PASS_TEXT_EVIDENCE" if eeg_wave_ok else "FAIL",
            "evidence": "19 channel labels present in PDF text; visual confirmation via rendered pages",
        },
        "eeg_band_power": {
            "status": "PASS_TEXT_EVIDENCE" if eeg_band_ok else "FAIL",
            "evidence": "four band names present in PDF text; visual confirmation via rendered pages",
        },
        "voice_waveform": voice_status(wave_placeholder, "voice waveform"),
        "voice_spectrogram": voice_status(spec_placeholder, "voice spectrogram"),
        "partial_report_pdf": {"status": partial_status, "evidence": partial_evidence},
        "both_modules_success_pdf": {
            "status": both_success_status,
            "evidence": both_success_evidence,
        },
    }


__all__ = ["classify_chart_acceptance", "VOICE_BLOCKED", "VOICE_NOT_VERIFIED"]
