"""Coefficient-based explanation for the EEG band-power Logistic Regression.

The model input is the 19 (channels) × 4 (bands) relative band-power vector in
``channel-major`` order (see :mod:`src.eeg.features`).  This module only reads
the fitted pipeline: it never retrains, rescales or alters the model.

    z = (x - scaler.mean_) / scaler.scale_
    contribution_i = coef_i * z_i
    decision = intercept + sum(contribution_i)

Because the model is a binary LogisticRegression, ``decision`` is exactly the
model's ``decision_function`` (verified by the caller through
``consistency_error_vs_decision_function``).  Contributions describe how the
model combines its input features; they are not clinical evidence.
"""

from __future__ import annotations

import numpy as np

NOTE = (
    "贡献 = LogisticRegression 系数 × 训练集标准化值；Σ贡献 + 截距 = decision_function。"
    "模型输入为 19 导联 × 4 频段相对功率，展示用四频段功率图与模型输入同源；"
    "贡献不是临床证据，也不表示频段功率导致任何疾病。"
)


def _number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return round(number, 6)


def build_eeg_explanation(
    model,
    metadata: dict,
    features: dict,
    decision: float,
    probability_mdd: float,
    predicted_label: str,
) -> dict:
    """Return a JSON-safe explanation block for one EEG inference."""
    scaler = model.named_steps["scaler"]
    clf = model.named_steps["clf"]
    names = list(metadata.get("feature_names") or features["feature_names"])
    x = np.asarray(features["vector"], dtype=float)
    if len(names) != len(x):
        raise ValueError("feature-name/vector length mismatch")

    z = (x - np.asarray(scaler.mean_, dtype=float)) / np.asarray(scaler.scale_, dtype=float)
    coef = np.asarray(clf.coef_, dtype=float)[0]
    intercept = float(np.asarray(clf.intercept_, dtype=float).ravel()[0])
    contributions = coef * z
    total = intercept + float(np.sum(contributions))

    items = []
    for index, name in enumerate(names):
        channel, band = name.rsplit("_", 2)[0], name.rsplit("_", 2)[1]
        items.append(
            {
                "index": index,
                "name": name,
                "label": f"{channel} · {band} 相对功率",
                "channel": channel,
                "band": band,
                "raw_value": _number(x[index]),
                "training_mean": _number(scaler.mean_[index]),
                "training_scale": _number(scaler.scale_[index]),
                "z": _number(z[index]),
                "contribution": _number(contributions[index]),
            }
        )

    positive = sorted(items, key=lambda item: item["contribution"], reverse=True)[:8]
    negative = sorted(items, key=lambda item: item["contribution"])[:8]

    band_totals = {band: 0.0 for band in ("delta", "theta", "alpha", "beta")}
    channel_totals: dict[str, float] = {}
    for item in items:
        band_totals[item["band"]] = band_totals.get(item["band"], 0.0) + item["contribution"]
        channel_totals[item["channel"]] = channel_totals.get(item["channel"], 0.0) + item["contribution"]

    return {
        "available": True,
        "method": "logistic_regression_coefficient_contribution",
        "note": NOTE,
        "model": {
            "pipeline": ["StandardScaler", "LogisticRegression"],
            "n_features": len(names),
            "n_channels": 19,
            "n_bands": 4,
            "classes": [int(c) for c in clf.classes_],
            "class_mapping": {"0": "archive_HC", "1": "archive_MDD"},
            "decision_logit": _number(total),
            "probability_archive_MDD": _number(probability_mdd),
            "predicted_label": predicted_label,
            "intercept": _number(intercept),
            "consistency_error_vs_decision_function": _number(abs(total - float(decision))),
        },
        "features": items,
        "top_positive": positive,
        "top_negative": negative,
        "band_contributions": {
            band: _number(value) for band, value in band_totals.items()
        },
        "channel_contributions": {
            channel: _number(value)
            for channel, value in sorted(
                channel_totals.items(), key=lambda pair: pair[1], reverse=True
            )
        },
        "reference_note": (
            "training_mean / training_scale 为模型中保存的训练集标准化参数；"
            "z 描述当前样本相对训练集分布的位置，不是临床异常判断。"
        ),
        "visualization_note": (
            "报告中的四频段功率图展示的正是模型输入的 19×4 相对频段功率（缺失导联以同类均值填补），"
            "不是独立的事后解释图。"
        ),
    }
