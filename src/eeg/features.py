"""Band-power feature extraction for the nm000114 eyes-closed EEG model.

Feature definition (fixed for round 1, written into the report):

* Spectral estimation: Welch periodogram per 2 s epoch (Hann window,
  ``nperseg = 512`` at 256 Hz -> 0.5 Hz resolution, 50 % overlap), averaged
  across the clean epochs of a subject.
* Frequency bands (Hz):
    - delta 1-4
    - theta 4-8
    - alpha 8-13
    - beta  13-30
* Power integration: trapezoidal integration of the one-sided PSD over the band.
* Normalisation: **relative** power = band power / total power over 1-45 Hz
  on the same channel.  Relative power removes the overall amplitude/gain scale
  and is therefore the primary input to the classifier.  Values within a channel
  sum to <= 1 (the residual is the 30-45 Hz upper beta/gamma tail).
* Aggregation: one feature per (scalp channel x band) = 19 x 4 = 76 features.
  No further subject-level scaling is applied here; standardisation is fitted
  on the training subjects only inside the training script.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.signal import welch

from .edf import SCALP_10_20
from .preprocess import PREPROCESS_CONFIG, ProcessedRecord

BANDS: dict[str, tuple[float, float]] = {
    "delta": (1.0, 4.0),
    "theta": (4.0, 8.0),
    "alpha": (8.0, 13.0),
    "beta": (13.0, 30.0),
}
BAND_ORDER = ("delta", "theta", "alpha", "beta")
TOTAL_BAND = (1.0, 45.0)
PSD_NPERSEG = 512
PSD_OVERLAP = 0.5

# numpy >= 2.0 renamed trapz -> trapezoid; support both.
_trapezoid = getattr(np, "trapezoid", None) or getattr(np, "trapz")


def epoch_psd(epochs: np.ndarray, sfreq: float) -> tuple[np.ndarray, np.ndarray]:
    """Welch PSD per epoch, averaged over epochs.

    Parameters
    ----------
    epochs : np.ndarray
        ``[n_epochs, n_channels, epoch_len]`` filtered signal in microvolts.

    Returns
    -------
    freqs : np.ndarray  ``[n_freq]``
    psd : np.ndarray    ``[n_channels, n_freq]`` mean PSD in uV^2/Hz
    """
    if epochs.ndim != 3:
        raise ValueError(f"epochs must be 3-D, got shape {epochs.shape}")
    nperseg = min(PSD_NPERSEG, epochs.shape[2])
    freqs, psd = welch(
        epochs,
        fs=sfreq,
        window="hann",
        nperseg=nperseg,
        noverlap=int(nperseg * PSD_OVERLAP),
        detrend="constant",
        scaling="density",
        axis=-1,
    )
    # welch over [n_epochs, n_ch, epoch_len] -> [n_epochs, n_ch, n_freq]
    psd_mean = psd.mean(axis=0)
    return freqs, psd_mean


def _integrate(freqs: np.ndarray, psd_row: np.ndarray, lo: float, hi: float) -> float:
    mask = (freqs >= lo) & (freqs <= hi)
    if mask.sum() < 2:
        return float("nan")
    return float(_trapezoid(psd_row[mask], freqs[mask]))


def band_powers(
    freqs: np.ndarray, psd: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return ``(absolute[n_ch, 4], relative[n_ch, 4], total[n_ch])``."""
    n_ch = psd.shape[0]
    absolute = np.full((n_ch, len(BAND_ORDER)), np.nan, dtype=np.float64)
    total = np.full(n_ch, np.nan, dtype=np.float64)
    for c in range(n_ch):
        total[c] = _integrate(freqs, psd[c], *TOTAL_BAND)
        for b, name in enumerate(BAND_ORDER):
            absolute[c, b] = _integrate(freqs, psd[c], *BANDS[name])
    with np.errstate(invalid="ignore", divide="ignore"):
        relative = absolute / total[:, None]
    return absolute, relative, total


def extract_features(record: ProcessedRecord) -> dict[str, Any]:
    """Build the fixed feature dict for one subject-level record.

    The feature vector ordering is ``channel-major``: for every scalp channel in
    ``SCALP_10_20`` order, the four relative band powers in ``BAND_ORDER``.
    Channels that were dropped for this subject are imputed with the across-good-
    channel mean of the same band, which keeps the vector length fixed across
    subjects while being recorded in the quality block.
    """
    if not record.ok or record.clean_epochs is None:
        raise ValueError(f"record {record.subject_id} is not usable: {record.reason}")

    freqs, psd = epoch_psd(record.clean_epochs, record.sfreq)
    absolute, relative, total = band_powers(freqs, psd)

    label_to_row = {ch: i for i, ch in enumerate(record.good_channels)}
    n_bands = len(BAND_ORDER)
    matrix = np.full((len(SCALP_10_20), n_bands), np.nan, dtype=np.float64)
    imputed: list[str] = []
    for i, ch in enumerate(SCALP_10_20):
        if ch in label_to_row:
            matrix[i] = relative[label_to_row[ch]]
        else:
            imputed.append(ch)
    if imputed:
        col_means = np.nanmean(matrix, axis=0)
        for ch in imputed:
            i = SCALP_10_20.index(ch)
            matrix[i] = col_means

    feature_names = [f"{ch}_{band}_rel" for ch in SCALP_10_20 for band in BAND_ORDER]
    vector = matrix.reshape(-1)

    global_rel = np.nanmean(relative, axis=0)
    global_abs = np.nansum(absolute, axis=0)

    return {
        "subject_id": record.subject_id,
        "feature_names": feature_names,
        "vector": vector.astype(np.float64),
        "matrix": matrix,                              # [19, 4]
        "channels": list(SCALP_10_20),
        "bands": list(BAND_ORDER),
        "global_relative_power": {
            band: float(global_rel[b]) for b, band in enumerate(BAND_ORDER)
        },
        "global_absolute_power_uv2": {
            band: float(global_abs[b]) for b, band in enumerate(BAND_ORDER)
        },
        "imputed_channels": imputed,
        "dropped_channels": list(record.bad_channels),
        "psd_freqs": freqs,
        "psd_mean": psd,
        "sfreq": record.sfreq,
        "n_epochs_used": int(record.n_epochs_clean),
        "method": {
            "psd": "Welch (hann, nperseg=%d, overlap=%.1f%%)" % (PSD_NPERSEG, PSD_OVERLAP * 100),
            "bands_hz": {k: list(v) for k, v in BANDS.items()},
            "total_band_hz": list(TOTAL_BAND),
            "normalisation": "relative = band power / total power (1-45 Hz), per channel",
            "aggregation": "mean PSD across clean epochs of one subject",
            "n_features": len(feature_names),
        },
    }


__all__ = [
    "BANDS",
    "BAND_ORDER",
    "TOTAL_BAND",
    "PSD_NPERSEG",
    "epoch_psd",
    "band_powers",
    "extract_features",
    "PREPROCESS_CONFIG",
]
