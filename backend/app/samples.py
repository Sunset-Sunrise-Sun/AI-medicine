"""Sample registries and module readiness for the local API.

EEG samples are the five real Round 1 demo samples (``data/eeg/demo/demo_index.json``
via ``src.eeg.predict``).  Only the public fields are exposed: no internal subject
ID and no archive label.

Voice samples are optional drop-in resources (real WAVs + the trained pickle are
kept locally and git-ignored).  When they are absent — for example on a fresh
clone — this module reports "not ready" and never fabricates samples.  Dropping
``data/voice/samples_manifest.json`` + the WAVs under ``data/voice/`` makes the
voice module become ready without code changes.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.app.settings import VOICE_DATA_DIR, VOICE_MANIFEST

VOICE_NOT_READY_MESSAGE = "语音模块暂未就绪"

#: Manifest entry keys accepted for a delivered voice sample.
_REQUIRED_MANIFEST_KEYS = ("sample_id", "display_name", "filename")


def _eeg_predict():
    from src.eeg import predict as eeg_predict

    return eeg_predict


def _voice_adapter():
    from src.voice import adapter as voice_adapter

    return voice_adapter


# ---------------------------------------------------------------- EEG registry
def eeg_status() -> dict[str, Any]:
    """Readiness of the EEG module (real data + model + demo index)."""
    try:
        samples = _eeg_predict().list_demo_samples()
    except Exception as exc:  # noqa: BLE001 - readiness must never crash the API
        return {
            "ready": False,
            "n_samples": 0,
            "message": "EEG 样本库不可用",
            "reasons": [f"DEMO_INDEX_UNAVAILABLE: {type(exc).__name__}"],
        }
    from backend.app.settings import REPO_ROOT

    model_present = (REPO_ROOT / "models" / "eeg" / "logreg_eeg.joblib").exists()
    ready = bool(samples) and model_present
    return {
        "ready": ready,
        "n_samples": len(samples),
        "model_present": model_present,
        "message": None if ready else "EEG 模型或样本不可用",
        "reasons": [] if ready else ["EEG_MODEL_OR_SAMPLES_MISSING"],
    }


def eeg_samples() -> list[dict[str, str]]:
    """Public EEG sample list (``EEG-01``..``EEG-05`` only)."""
    try:
        raw = _eeg_predict().list_demo_samples()
    except Exception:  # noqa: BLE001
        return []
    return [
        {
            "sample_id": item["sample_id"],
            "display_name": item["display_name"],
            "description": item["description"],
        }
        for item in raw
    ]


# -------------------------------------------------------------- voice registry
def _read_voice_manifest() -> dict[str, Any] | None:
    if not VOICE_MANIFEST.exists():
        return None
    try:
        manifest = json.loads(VOICE_MANIFEST.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    samples = manifest.get("samples")
    if not isinstance(samples, list) or not samples:
        return None
    for item in samples:
        if not isinstance(item, dict) or any(k not in item for k in _REQUIRED_MANIFEST_KEYS):
            return None
    return manifest


def voice_manifest_entries() -> list[dict[str, Any]]:
    manifest = _read_voice_manifest()
    return list(manifest["samples"]) if manifest else []


def voice_status() -> dict[str, Any]:
    """Readiness of the voice module; never exposes local paths."""
    reasons: list[str] = []
    try:
        readiness = _voice_adapter().readiness()
    except Exception as exc:  # noqa: BLE001
        return {
            "ready": False,
            "n_samples": 0,
            "message": VOICE_NOT_READY_MESSAGE,
            "reasons": [f"ADAPTER_UNAVAILABLE: {type(exc).__name__}"],
        }

    if not readiness.get("repo_found"):
        reasons.append("VOICE_REPO_MISSING")
    if not readiness.get("model_found"):
        reasons.append("MODEL_MISSING")
    if readiness.get("missing_dependencies"):
        reasons.append("DEP_MISSING")

    entries = voice_manifest_entries()
    if not entries:
        reasons.append("DEMO_AUDIO_MISSING")
    else:
        missing = [
            item["filename"]
            for item in entries
            if not (VOICE_DATA_DIR / item["filename"]).exists()
        ]
        if missing:
            reasons.append("DEMO_AUDIO_MISSING")

    ready = not reasons
    return {
        "ready": ready,
        "n_samples": len(entries) if ready else 0,
        "message": None if ready else VOICE_NOT_READY_MESSAGE,
        "reasons": reasons,
    }


def voice_samples() -> list[dict[str, str]]:
    if not voice_status()["ready"]:
        return []
    return [
        {
            "sample_id": item["sample_id"],
            "display_name": item["display_name"],
            "description": item.get("description", "真实语音演示样本"),
        }
        for item in voice_manifest_entries()
    ]


def voice_sample_path(sample_id: str) -> Path | None:
    if not voice_status()["ready"]:
        return None
    for item in voice_manifest_entries():
        if item["sample_id"] == sample_id:
            return VOICE_DATA_DIR / item["filename"]
    return None


__all__ = [
    "VOICE_NOT_READY_MESSAGE",
    "eeg_status",
    "eeg_samples",
    "voice_status",
    "voice_samples",
    "voice_sample_path",
]
