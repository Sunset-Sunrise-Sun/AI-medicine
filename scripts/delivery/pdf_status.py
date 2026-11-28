"""Pure acceptance-status mapping for report PDFs (no PDF-library dependencies).

Kept separate from ``verify_pdf.py`` so the status rules can be unit-tested
without pymupdf/pypdf.  Two scenarios are supported:

* **partial report** — voice resources unavailable: both voice not-ready
  placeholders are expected; the voice charts are BLOCKED.
* **full report** — both modules ran: no voice placeholder; voice charts are
  confirmed only at text-evidence level (never ``PASS``), because text checks
  cannot prove drawing.

Rules:

* A chart **section heading** is never treated as a real chart.
* A not-ready **placeholder** means the corresponding voice chart is BLOCKED.
* Without a placeholder, text evidence is required; otherwise NOT_VERIFIED.
* ``partial_report_pdf`` is PASS only for a proper partial report whose other
  required checks pass; FAIL when those checks fail; NOT_VERIFIED otherwise.
* ``full_report_pdf`` is PASS_TEXT_EVIDENCE only for a proper full report whose
  other required checks pass; FAIL when those checks fail; NOT_VERIFIED otherwise.
* Voice charts never become ``PASS`` from text-only evidence.
"""

from __future__ import annotations

VOICE_BLOCKED = "BLOCKED"
VOICE_NOT_VERIFIED = "NOT_VERIFIED"
VOICE_TEXT_EVIDENCE = "TEXT_EVIDENCE_PRESENT"


def _voice_status(
    *, placeholder: bool, text_evidence: bool, label: str
) -> dict[str, str]:
    if placeholder:
        return {
            "status": VOICE_BLOCKED,
            "evidence": f"{label} shows a not-ready placeholder; no real voice chart",
        }
    if text_evidence:
        return {
            "status": VOICE_TEXT_EVIDENCE,
            "evidence": (
                f"{label} axis/caption text is present in the PDF (text evidence only; "
                "drawing confirmed via rendered pages), never chart PASS"
            ),
        }
    return {
        "status": VOICE_NOT_VERIFIED,
        "evidence": (
            f"{label} has no placeholder and no text evidence; cannot prove a real chart"
        ),
    }


def classify_chart_acceptance(
    *,
    summary_cards_ok: bool,
    eeg_waveform_text_evidence: bool,
    eeg_band_power_text_evidence: bool,
    voice_waveform_placeholder: bool,
    voice_spectrogram_placeholder: bool,
    base_checks_ok: bool,
    report_scenario: str = "partial",
    voice_waveform_text_evidence: bool = False,
    voice_spectrogram_text_evidence: bool = False,
) -> dict[str, dict[str, str]]:
    """Map automated evidence flags to per-chart acceptance statuses."""
    summary_ok = bool(summary_cards_ok)
    eeg_wave_ok = bool(eeg_waveform_text_evidence)
    eeg_band_ok = bool(eeg_band_power_text_evidence)
    wave_placeholder = bool(voice_waveform_placeholder)
    spec_placeholder = bool(voice_spectrogram_placeholder)
    wave_text = bool(voice_waveform_text_evidence)
    spec_text = bool(voice_spectrogram_text_evidence)
    base_ok = bool(base_checks_ok)
    scenario = str(report_scenario)

    both_placeholders = wave_placeholder and spec_placeholder
    no_placeholders = (not wave_placeholder) and (not spec_placeholder)
    proper_partial = scenario == "partial" and both_placeholders
    proper_full = scenario == "full" and no_placeholders and wave_text and spec_text

    if not base_ok:
        partial_status, partial_evidence = "FAIL", "required automated checks failed"
        full_status, full_evidence = "FAIL", "required automated checks failed"
    else:
        partial_status = "PASS" if proper_partial else "NOT_VERIFIED"
        partial_evidence = (
            "voice not ready (both placeholders) + EEG charts have text evidence"
            if proper_partial
            else "not a proper partial report (scenario=%s)" % scenario
        )
        full_status = "PASS_TEXT_EVIDENCE" if proper_full else "NOT_VERIFIED"
        full_evidence = (
            "both modules present: no voice placeholder + voice chart text evidence"
            if proper_full
            else "not a proper full report (scenario=%s)" % scenario
        )

    if proper_full:
        both_success_status = "PASS_TEXT_EVIDENCE"
        both_success_evidence = "full report: EEG + voice chart text evidence present"
    elif proper_partial:
        both_success_status = VOICE_BLOCKED
        both_success_evidence = "voice resources unavailable; not fabricated"
    else:
        both_success_status = VOICE_NOT_VERIFIED
        both_success_evidence = "inconsistent or incomplete voice render state"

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
        "voice_waveform": _voice_status(
            placeholder=wave_placeholder, text_evidence=wave_text, label="voice waveform"
        ),
        "voice_spectrogram": _voice_status(
            placeholder=spec_placeholder, text_evidence=spec_text, label="voice spectrogram"
        ),
        "partial_report_pdf": {"status": partial_status, "evidence": partial_evidence},
        "full_report_pdf": {"status": full_status, "evidence": full_evidence},
        "both_modules_success_pdf": {
            "status": both_success_status,
            "evidence": both_success_evidence,
        },
    }


__all__ = [
    "classify_chart_acceptance",
    "VOICE_BLOCKED",
    "VOICE_NOT_VERIFIED",
    "VOICE_TEXT_EVIDENCE",
]
