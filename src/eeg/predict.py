"""Real single-sample EEG inference for the NEMAR nm000114 archive-label model.

This is the module the round-2 backend will call.  It performs genuine inference
on a real EDF recording: read -> fixed preprocessing -> relative band-power
features -> standardise (training statistics stored in the pipeline) ->
Logistic Regression -> unified contract dict.

No prediction value, score or waveform is ever hard-coded: everything is
computed from the EDF file at call time.

Public API
----------
predict_edf(edf_path, sample_id, subject_id=None) -> dict
predict_demo_sample(sample_id) -> dict
list_demo_samples() -> list[dict]   (public fields only, no subject IDs)

Both ``predict_*`` functions return the unified contract dict defined in
``src/common/contract.py``.  Failures are returned as ``status="failed"``
results; a fabricated prediction is never substituted.
"""

from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.common.contract import eeg_result, failed_result  # noqa: E402
from src.eeg.edf import SCALP_10_20, EdfError, read_signals  # noqa: E402
from src.eeg.features import BAND_ORDER, BANDS, TOTAL_BAND, extract_features  # noqa: E402
from src.eeg.preprocess import (  # noqa: E402
    PREPROCESS_CONFIG,
    PreprocessError,
    bandpass_filter,
    load_archive_label,
    preprocess_edf,
)

MODEL_DIR = REPO_ROOT / "models" / "eeg"
RAW_DIR = REPO_ROOT / "data" / "eeg" / "raw" / "nm000114" / "v1.0.0"
DEMO_INDEX = REPO_ROOT / "data" / "eeg" / "demo" / "demo_index.json"

DISPLAY_CHANNELS = list(SCALP_10_20)
DISPLAY_SECONDS = 10.0
DISPLAY_POINTS = 256

SOURCE_NOTE = (
    "数据来源：NEMAR nm000114 v1.0.0 闭眼静息态 EEG（CC-BY-4.0，"
    "DOI 10.82901/nemar.nm000114）。方法：19 导 10-20 头皮导联，1–45 Hz "
    "零相位带通，2 s 分段并按幅值剔除伪迹，Welch 功率谱，Delta/Theta/Alpha/Beta "
    "相对功率，Logistic Regression 分类数据集档案标签（archive_MDD/archive_HC）。"
    "该结果是研究性分类结果，不代表临床诊断或已验证的疾病特异性脑电标志物。"
)

#: classifier classes are integer-coded during training; map back to labels.
LABEL_BY_CLASS = {0: "archive_HC", 1: "archive_MDD"}


@lru_cache(maxsize=1)
def load_model():
    import joblib

    path = MODEL_DIR / "logreg_eeg.joblib"
    if not path.exists():
        raise FileNotFoundError(f"model file not found: {path}")
    return joblib.load(path)


@lru_cache(maxsize=1)
def load_model_metadata() -> dict:
    path = MODEL_DIR / "model_metadata.json"
    if not path.exists():
        raise FileNotFoundError(f"model metadata not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _filtered_display_signal(edf_path: Path) -> tuple[np.ndarray, list[str], float]:
    """Continuously filtered signal for the plot window (display only)."""
    data, sfreq, labels, _header = read_signals(edf_path, channels=DISPLAY_CHANNELS)
    filtered = bandpass_filter(data, sfreq, PREPROCESS_CONFIG)
    return filtered, labels, sfreq


def _waveform_block(edf_path: Path) -> dict:
    filtered, labels, sfreq = _filtered_display_signal(edf_path)
    n_disp = min(int(DISPLAY_SECONDS * sfreq), filtered.shape[1])
    window = filtered[:, :n_disp]
    stride = max(1, window.shape[1] // DISPLAY_POINTS)
    decimated = window[:, ::stride]
    times = np.arange(decimated.shape[1]) * stride / sfreq
    return {
        "sfreq_hz": round(float(sfreq), 3),
        "display_sfreq_hz": round(float(sfreq / stride), 3),
        "start_sec": 0.0,
        "window_sec": round(float(n_disp / sfreq), 2),
        "decimation_stride": int(stride),
        "unit": "uV (band-passed 1-45 Hz)",
        "channel_order": labels,
        "times_sec": [round(float(t), 3) for t in times],
        "channels": {
            ch: [round(float(v), 3) for v in decimated[i]]
            for i, ch in enumerate(labels)
        },
    }


def _band_power_block(features: dict) -> dict:
    matrix = features["matrix"]
    per_channel = {
        ch: [round(float(matrix[i, b]), 6) for b in range(len(BAND_ORDER))]
        for i, ch in enumerate(SCALP_10_20)
    }
    return {
        "bands": list(BAND_ORDER),
        "band_ranges_hz": {b: list(BANDS[b]) for b in BAND_ORDER},
        "total_band_hz": list(TOTAL_BAND),
        "normalization": (
            "relative power = band power / total power (1-45 Hz) per channel; "
            "values are dimensionless and sum to <= 1 within a channel"
        ),
        "unit": "relative power (dimensionless)",
        "channel_order": list(SCALP_10_20),
        "channel_relative_power": per_channel,
        "global_relative_power": {
            b: round(float(features["global_relative_power"][b]), 6) for b in BAND_ORDER
        },
        "global_absolute_power_uv2": {
            b: round(float(features["global_absolute_power_uv2"][b]), 6) for b in BAND_ORDER
        },
    }


def _quality_block(record, features: dict) -> dict:
    return {
        "status": "ok",
        "sfreq_hz": round(float(record.sfreq), 3),
        "duration_sec": round(float(record.duration_sec), 2),
        "n_channels_total": int(record.quality.get("n_channels_total", 0)),
        "n_signal_channels": int(record.n_channels_raw),
        "n_scalp_channels_used": len(record.good_channels),
        "usable_channels": list(record.good_channels),
        "excluded_channels": list(record.bad_channels),
        "n_epochs_total": int(record.n_epochs_total),
        "n_epochs_clean": int(record.n_epochs_clean),
        "artifact_fraction": round(float(record.artifact_fraction), 4)
        if not np.isnan(record.artifact_fraction) else None,
        "epoch_sec": PREPROCESS_CONFIG["epoch_sec"],
        "imputed_channels": list(features["imputed_channels"]),
        "reject_rules": {
            "abs_uv": PREPROCESS_CONFIG["abs_reject_uv"],
            "ptp_uv": PREPROCESS_CONFIG["ptp_reject_uv"],
        },
    }


def predict_edf(
    edf_path: str | Path,
    sample_id: str,
    subject_id: str | None = None,
) -> dict:
    """Run real inference on one EDF recording and return a contract dict."""
    edf_path = Path(edf_path)
    if not edf_path.exists():
        return failed_result(
            module="eeg", sample_id=sample_id, error_code="FILE_NOT_FOUND",
            message=f"EEG 文件不存在：{edf_path.name}", source_note=SOURCE_NOTE,
        )
    subject_id = subject_id or edf_path.parents[1].name
    archive_label = load_archive_label(subject_id)

    try:
        record = preprocess_edf(edf_path, subject_id, archive_label or "unknown")
    except (EdfError, PreprocessError, ValueError) as exc:
        return failed_result(
            module="eeg", sample_id=sample_id, error_code="PREPROCESS_FAILED",
            message=f"EEG 预处理失败：{exc}", source_note=SOURCE_NOTE,
        )
    except Exception as exc:  # noqa: BLE001 - converted to a contract failure
        return failed_result(
            module="eeg", sample_id=sample_id, error_code="PREPROCESS_FAILED",
            message=f"EEG 预处理异常：{type(exc).__name__}: {exc}",
            source_note=SOURCE_NOTE,
        )
    if not record.ok:
        return failed_result(
            module="eeg", sample_id=sample_id, error_code="SIGNAL_UNUSABLE",
            message=f"EEG 信号质量不足：{record.reason or 'unknown'}",
            source_note=SOURCE_NOTE,
            extra={"quality": _quality_block(record, {"imputed_channels": []})},
        )

    features = extract_features(record)
    try:
        model = load_model()
        meta = load_model_metadata()
    except FileNotFoundError as exc:
        return failed_result(
            module="eeg", sample_id=sample_id, error_code="MODEL_MISSING",
            message=f"EEG 模型文件缺失：{exc}", source_note=SOURCE_NOTE,
        )

    X = features["vector"].reshape(1, -1)
    if X.shape[1] != meta["n_features"]:
        return failed_result(
            module="eeg", sample_id=sample_id, error_code="FEATURE_MISMATCH",
            message=f"特征维度 {X.shape[1]} 与模型 {meta['n_features']} 不一致",
            source_note=SOURCE_NOTE,
        )
    proba = model.predict_proba(X)[0]
    decision = float(model.decision_function(X)[0])
    classes = list(model.named_steps["clf"].classes_)
    if classes != [0, 1]:
        return failed_result(
            module="eeg", sample_id=sample_id,
            error_code="MODEL_CLASSES_UNEXPECTED",
            message=f"模型类别顺序异常：{classes}", source_note=SOURCE_NOTE,
        )
    class_index = int(model.predict(X)[0])
    predicted = LABEL_BY_CLASS[class_index]

    quality = _quality_block(record, features)
    quality["model_class_probability"] = {
        "archive_HC": round(float(proba[0]), 4),
        "archive_MDD": round(float(proba[1]), 4),
        "note": (
            "class-weighted model posterior, NOT a calibrated probability of disease"
        ),
    }

    try:
        from src.analysis.eeg_explainer import build_eeg_explanation

        explanation = build_eeg_explanation(
            model, meta, features, decision, float(proba[1]), predicted
        )
    except Exception as exc:  # noqa: BLE001 - explanation is additive, never fatal
        explanation = {
            "available": False,
            "reason": f"特征贡献计算未完成（{type(exc).__name__}）",
        }

    result = eeg_result(
        sample_id=sample_id,
        predicted_label=predicted,
        model_score=decision,
        quality=quality,
        visualization={
            "waveform": _waveform_block(edf_path),
            "band_powers": _band_power_block(features),
        },
        source_note=SOURCE_NOTE,
        score_range=(-6.0, 6.0),
        extra={
            "score_direction": "positive -> archive_MDD, negative -> archive_HC",
            "score_range_note": (
                "the decision score is unbounded; score_range is an advisory display "
                "range, not a hard bound"
            ),
            "model_confidence": round(float(proba[class_index]), 4),
            "archive_label_of_record": archive_label,
            "internal_subject_id": subject_id,
            "n_epochs_used": int(features["n_epochs_used"]),
            "explanation": explanation,
        },
    )
    return result


# ---------------------------------------------------------------- demo samples
def load_demo_index() -> dict:
    if not DEMO_INDEX.exists():
        raise FileNotFoundError(
            f"demo index not found: {DEMO_INDEX}; run scripts/eeg/make_demo_samples.py"
        )
    return json.loads(DEMO_INDEX.read_text(encoding="utf-8"))


def list_demo_samples() -> list[dict]:
    """Public sample list for the frontend: no subject IDs, no true labels."""
    index = load_demo_index()
    return [
        {
            "sample_id": item["sample_id"],
            "display_name": item["display_name"],
            "description": item["description"],
        }
        for item in index["samples"]
    ]


def predict_demo_sample(sample_id: str) -> dict:
    index = load_demo_index()
    item = next((s for s in index["samples"] if s["sample_id"] == sample_id), None)
    if item is None:
        return failed_result(
            module="eeg", sample_id=sample_id, error_code="SAMPLE_NOT_FOUND",
            message=f"未找到 EEG 演示样本：{sample_id}", source_note=SOURCE_NOTE,
        )
    return predict_edf(REPO_ROOT / item["edf_relpath"], sample_id, item["subject_id"])


__all__ = [
    "predict_edf",
    "predict_demo_sample",
    "list_demo_samples",
    "load_demo_index",
    "load_model",
    "load_model_metadata",
    "SOURCE_NOTE",
]
