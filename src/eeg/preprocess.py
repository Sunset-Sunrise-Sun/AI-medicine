"""EEG preprocessing for NEMAR nm000114 eyes-closed (EC) recordings.

Fixed, documented pipeline (all parameters live in ``PREPROCESS_CONFIG`` and are
written into the manifest / report so the run is reproducible):

1. Read the raw EDF and keep only the 19 standard 10-20 scalp electrodes.
   The extra bipolar/derivation channels (``A2-A1``, ``23A-23R``, ``24A-24R``)
   are excluded from the model input because they are not scalp EEG and
   because their presence is itself confounded with the archive label.
2. Zero-phase Butterworth band-pass 1-45 Hz (order 4, SOS).
   (Hardware already applied 0.5 Hz HP / 70 Hz LP / 50 Hz notch.)
3. Detect flat / saturated channels; reject the channel for that subject.
4. Cut into non-overlapping 2 s epochs; reject an epoch when any good scalp
   channel exceeds the amplitude or peak-to-peak threshold.
5. Return the clean epochs, per-subject quality metrics and an artifact
   fraction that is reported (and audited) rather than silently hidden.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .edf import SCALP_10_20, EdfError, read_header, read_signals

PREPROCESS_CONFIG: dict[str, Any] = {
    "scalp_channels": list(SCALP_10_20),
    "highpass_hz": 1.0,
    "lowpass_hz": 45.0,
    "filter_order": 4,
    "epoch_sec": 2.0,
    "epoch_overlap_sec": 0.0,
    # amplitude rejection thresholds (microvolts)
    "abs_reject_uv": 150.0,
    "ptp_reject_uv": 250.0,
    # a channel is unusable when flat or rejected in > this share of epochs
    "flat_std_uv": 0.01,
    "bad_channel_epoch_fraction": 0.5,
    # a subject is unusable when fewer clean epochs than this remain
    "min_clean_epochs": 15,
}


class PreprocessError(RuntimeError):
    pass


@dataclass
class ProcessedRecord:
    subject_id: str
    archive_label: str
    edf_path: str
    sfreq: float
    duration_sec: float
    n_channels_raw: int
    n_scalp_channels_available: int
    scalp_channels: list[str] = field(default_factory=list)
    good_channels: list[str] = field(default_factory=list)
    bad_channels: list[str] = field(default_factory=list)
    n_epochs_total: int = 0
    n_epochs_clean: int = 0
    artifact_fraction: float = float("nan")
    clean_epochs: np.ndarray | None = None  # [n_epochs, n_good_ch, epoch_len]
    quality: dict[str, Any] = field(default_factory=dict)
    ok: bool = False
    reason: str = ""

    def summary(self) -> dict[str, Any]:
        return {
            "subject_id": self.subject_id,
            "archive_label": self.archive_label,
            "sfreq": self.sfreq,
            "duration_sec": round(self.duration_sec, 3),
            "n_channels_raw": self.n_channels_raw,
            "n_scalp_available": self.n_scalp_channels_available,
            "n_good_channels": len(self.good_channels),
            "bad_channels": self.bad_channels,
            "n_epochs_total": self.n_epochs_total,
            "n_epochs_clean": self.n_epochs_clean,
            "artifact_fraction": None
            if np.isnan(self.artifact_fraction)
            else round(self.artifact_fraction, 4),
            "ok": self.ok,
            "reason": self.reason,
            **self.quality,
        }


def bandpass_filter(data: np.ndarray, sfreq: float, cfg: dict[str, Any]) -> np.ndarray:
    nyq = sfreq / 2.0
    low = cfg["highpass_hz"] / nyq
    high = cfg["lowpass_hz"] / nyq
    if not 0 < low < high < 1:
        raise PreprocessError(f"invalid filter band {low=} {high=} for sfreq={sfreq}")
    sos = butter(cfg["filter_order"], [low, high], btype="bandpass", output="sos")
    return sosfiltfilt(sos, data, axis=-1).astype(np.float32)


def load_archive_label(subject_id: str) -> str | None:
    """Archive label from the participant directory naming of nm000114 v1.0.0.

    ``sub-HS*`` -> healthy-control archive label; ``sub-MDDS*`` -> MDD archive
    label.  This is the *dataset archive* label, not a verified diagnosis.
    """
    if subject_id.startswith("sub-MDDS"):
        return "archive_MDD"
    if subject_id.startswith("sub-HS"):
        return "archive_HC"
    return None


def epoch_array(
    data: np.ndarray, sfreq: float, cfg: dict[str, Any]
) -> np.ndarray:
    """Cut ``data[n_ch, n_samp]`` into non-overlapping epochs -> [n_ep, n_ch, L]."""
    epoch_len = int(round(cfg["epoch_sec"] * sfreq))
    if epoch_len < 2:
        raise PreprocessError("epoch too short")
    n_epochs = data.shape[1] // epoch_len
    if n_epochs == 0:
        return np.empty((0, data.shape[0], epoch_len), dtype=data.dtype)
    trimmed = data[:, : n_epochs * epoch_len]
    return trimmed.reshape(data.shape[0], n_epochs, epoch_len).transpose(1, 0, 2)


def detect_flat_channels(data: np.ndarray, labels: list[str], cfg: dict[str, Any]) -> list[str]:
    stds = data.std(axis=1)
    return [lab for lab, sd in zip(labels, stds) if sd < cfg["flat_std_uv"]]


def preprocess_edf(
    path: str | Path,
    subject_id: str,
    archive_label: str,
    cfg: dict[str, Any] | None = None,
) -> ProcessedRecord:
    """Run the full fixed preprocessing chain on one EDF file."""
    cfg = dict(PREPROCESS_CONFIG if cfg is None else cfg)
    path = Path(path)
    header = read_header(path)

    # fall back to channel filtering done by the reader itself
    available = [c for c in header.labels]
    scalp_available = [ch for ch in cfg["scalp_channels"] if ch in available]
    missing = [ch for ch in cfg["scalp_channels"] if ch not in available]

    rec = ProcessedRecord(
        subject_id=subject_id,
        archive_label=archive_label,
        edf_path=str(path),
        sfreq=float(header.sfreq),
        duration_sec=float(header.duration_sec),
        n_channels_raw=header.n_signal_channels,
        n_scalp_channels_available=len(scalp_available),
    )
    rec.quality["n_channels_total"] = header.n_channels
    rec.quality["header_layout"] = header.header_layout
    rec.quality["missing_scalp_channels"] = missing
    rec.quality["raw_labels"] = header.labels

    if len(scalp_available) < 10:
        rec.reason = f"only {len(scalp_available)} scalp channels available"
        return rec

    data, sfreq, labels, _ = read_signals(path, channels=scalp_available)
    rec.sfreq = sfreq
    data = bandpass_filter(data, sfreq, cfg)

    flat = detect_flat_channels(data, labels, cfg)
    kept = [i for i, lab in enumerate(labels) if lab not in flat]
    labels = [labels[i] for i in kept]
    data = data[kept]

    epochs = epoch_array(data, sfreq, cfg)
    if epochs.shape[0] == 0:
        rec.reason = "recording shorter than one epoch"
        return rec

    abs_max = np.abs(epochs).max(axis=2)          # [n_ep, n_ch]
    ptp = epochs.max(axis=2) - epochs.min(axis=2)  # [n_ep, n_ch]
    bad_epoch = (abs_max > cfg["abs_reject_uv"]) | (ptp > cfg["ptp_reject_uv"])
    clean_mask = ~bad_epoch.any(axis=1)

    # channels that are bad in most epochs are dropped and epoching redone
    bad_channel_share = bad_epoch.mean(axis=0)
    channel_bad = [lab for lab, share in zip(labels, bad_channel_share)
                   if share > cfg["bad_channel_epoch_fraction"]]
    if channel_bad:
        keep2 = [i for i, lab in enumerate(labels) if lab not in channel_bad]
        if len(keep2) < 10:
            rec.reason = "too few channels left after artifact rejection"
            rec.bad_channels = flat + channel_bad
            return rec
        labels = [labels[i] for i in keep2]
        epochs = epochs[:, keep2, :]
        abs_max = np.abs(epochs).max(axis=2)
        ptp = epochs.max(axis=2) - epochs.min(axis=2)
        bad_epoch = (abs_max > cfg["abs_reject_uv"]) | (ptp > cfg["ptp_reject_uv"])
        clean_mask = ~bad_epoch.any(axis=1)

    n_total = int(epochs.shape[0])
    n_clean = int(clean_mask.sum())
    rec.scalp_channels = list(cfg["scalp_channels"])
    rec.good_channels = labels
    rec.bad_channels = flat + channel_bad
    rec.n_epochs_total = n_total
    rec.n_epochs_clean = n_clean
    rec.artifact_fraction = 1.0 - (n_clean / n_total if n_total else float("nan"))
    rec.clean_epochs = np.ascontiguousarray(epochs[clean_mask])

    amp_stats = {
        "max_abs_uv_all_epochs": round(float(np.abs(epochs).max()), 3),
        "median_channel_std_uv": round(float(np.median(epochs.std(axis=2))), 3),
    }
    rec.quality.update(amp_stats)
    rec.quality["n_bad_epoch"] = n_total - n_clean

    if n_clean < cfg["min_clean_epochs"]:
        rec.reason = f"too few clean epochs ({n_clean} < {cfg['min_clean_epochs']})"
        rec.ok = False
        return rec

    rec.ok = True
    return rec


__all__ = [
    "PREPROCESS_CONFIG",
    "ProcessedRecord",
    "PreprocessError",
    "bandpass_filter",
    "load_archive_label",
    "epoch_array",
    "detect_flat_channels",
    "preprocess_edf",
]
