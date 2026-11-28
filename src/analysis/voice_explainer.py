"""Coefficient-based explanation for the member's Androids V2 voice model.

Runs in an isolated subprocess (called by :mod:`src.voice.adapter`) so the
adapter itself stays free of scipy/sklearn imports.  It never retrains or
substitutes the model: it only re-uses the member's own ``voice_screen.features``
and the delivered pickle.

The maths is exact for a binary LogisticRegression:

    z = (x_imputed - scaler.mean_) / scaler.scale_
    contribution_i = coef_i * z_i
    decision = intercept + sum(contribution_i)
    P(PT) = sigmoid(decision)
    score_0_100 = round(100 * P(PT), 1)

Feature names/labels below are descriptive statistics taken from the member's
``features()`` order; none of them is assigned a clinical meaning.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

#: (internal name, Chinese display label).  Order is exactly ``features()``.
FEATURE_NAMES: tuple[tuple[str, str], ...] = (
    ("duration_s", "音频时长（秒）"),
    ("voiced_ratio", "发声帧比例"),
    ("median_rms", "帧 RMS 中位数"),
    ("std_rms", "帧 RMS 标准差"),
    ("median_pitch_hz", "基频中位数（Hz）"),
    ("std_pitch_hz", "基频标准差（Hz）"),
    ("pause_rate_per_s", "停顿频率（次/秒，≥0.2 秒停顿）"),
    ("mean_pause_s", "平均停顿时长（秒）"),
    ("pause_total_ratio", "停顿总时长占比"),
    ("mfcc1_mean", "MFCC 1 均值"),
    ("mfcc2_mean", "MFCC 2 均值"),
    ("mfcc3_mean", "MFCC 3 均值"),
    ("mfcc4_mean", "MFCC 4 均值"),
    ("mfcc5_mean", "MFCC 5 均值"),
    ("mfcc6_mean", "MFCC 6 均值"),
    ("mfcc1_std", "MFCC 1 标准差"),
    ("mfcc2_std", "MFCC 2 标准差"),
    ("mfcc3_std", "MFCC 3 标准差"),
    ("mfcc4_std", "MFCC 4 标准差"),
    ("mfcc5_std", "MFCC 5 标准差"),
    ("mfcc6_std", "MFCC 6 标准差"),
)

NOTE = (
    "贡献 = LogisticRegression 系数 × 训练集标准化值；Σ贡献 + 截距 = decision_function。"
    "特征为语音统计量，贡献只说明模型如何使用这些数值，不是临床证据或疾病机制。"
)


def _json_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):  # NaN/inf
        return None
    return round(number, 6)


def explain(model_path: str, wav_path: str, repo_dir: str) -> dict:
    """Compute per-feature contributions for one WAV; returns a JSON-safe dict."""
    repo = Path(repo_dir).resolve()
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))

    import joblib
    import numpy as np
    from voice_screen import features  # member's own read-only feature code

    bundle = joblib.load(model_path)
    model = bundle["model"]
    columns = np.asarray(bundle["columns"])
    imputer = model.named_steps["simpleimputer"]
    scaler = model.named_steps["standardscaler"]
    clf = model.named_steps["logisticregression"]

    raw = np.asarray(features(wav_path), dtype=float)
    if raw.shape != (21,):
        raise ValueError(f"expected 21 features, got {raw.shape}")
    selected = raw[columns]

    transformed = np.asarray(imputer.transform([selected]), dtype=float)[0]
    z = np.asarray(scaler.transform([transformed]), dtype=float)[0]
    coef = np.asarray(clf.coef_, dtype=float)[0]
    intercept = float(np.asarray(clf.intercept_, dtype=float).ravel()[0])
    if not (len(coef) == len(z) == len(transformed)):
        raise ValueError("coefficient/feature dimension mismatch")

    contributions = coef * z
    decision = intercept + float(np.sum(contributions))
    probability = 1.0 / (1.0 + float(np.exp(-decision)))
    score = round(100.0 * probability, 1)

    model_decision = float(model.decision_function([selected])[0])
    model_score = round(100.0 * float(model.predict_proba([selected])[0, 1]), 1)
    consistency = abs(decision - model_decision)

    original_width = len(FEATURE_NAMES)
    indicator = getattr(imputer, "indicator_", None)
    indicator_raw = getattr(indicator, "features_", None)
    indicator_features = (
        [] if indicator_raw is None else [int(v) for v in np.asarray(indicator_raw).ravel()]
    )
    items = []
    for index in range(len(contributions)):
        if index < original_width:
            key, label = FEATURE_NAMES[index]
            source = "feature"
        else:
            indicator_index = index - original_width
            base = int(indicator_features[indicator_index]) if indicator_index < len(indicator_features) else -1
            key = f"missing_indicator_{base}"
            label = (
                f"缺失指示：{FEATURE_NAMES[base][1]}"
                if 0 <= base < original_width
                else f"缺失指示 #{indicator_index}"
            )
            source = "missing_indicator"
        items.append(
            {
                "index": index,
                "name": key,
                "label": label,
                "source": source,
                "raw_value": _json_number(selected[index]) if index < original_width else None,
                "training_mean": _json_number(scaler.mean_[index]),
                "training_scale": _json_number(scaler.scale_[index]),
                "z": _json_number(z[index]),
                "contribution": _json_number(contributions[index]),
            }
        )

    feature_items = [item for item in items if item["source"] == "feature"]
    top_positive = sorted(feature_items, key=lambda item: item["contribution"], reverse=True)[:5]
    top_negative = sorted(feature_items, key=lambda item: item["contribution"])[:5]

    return {
        "available": True,
        "method": "logistic_regression_coefficient_contribution",
        "note": NOTE,
        "model": {
            "pipeline": ["SimpleImputer(median)", "StandardScaler", "LogisticRegression"],
            "n_features": len(FEATURE_NAMES),
            "classes": [int(c) for c in clf.classes_],
            "class_mapping": {"0": "HC", "1": "PT"},
            "decision_logit": _json_number(decision),
            "probability_pt": _json_number(probability),
            "score_0_100": score,
            "score_from_command_line": model_score,
            "intercept": _json_number(intercept),
            "consistency_error_vs_decision_function": _json_number(consistency),
        },
        "features": items,
        "top_positive": top_positive,
        "top_negative": top_negative,
        "missing_indicators": [
            {"index": item["index"], "name": item["name"], "label": item["label"]}
            for item in items
            if item["source"] == "missing_indicator"
        ],
        "reference_note": (
            "training_mean / training_scale 为模型中保存的训练集标准化参数；"
            "z=(原始值-均值)/标准差，用于描述样本相对训练集分布的位置，不是临床异常判断。"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Explain one V2 voice prediction.")
    parser.add_argument("--model", required=True)
    parser.add_argument("--wav", required=True)
    parser.add_argument("--repo", required=True, help="member V2 code directory")
    args = parser.parse_args(argv)
    try:
        payload = explain(args.model, args.wav, args.repo)
    except Exception as exc:  # noqa: BLE001 - never crash the caller
        payload = {
            "available": False,
            "reason": f"特征贡献计算失败（{type(exc).__name__}）",
            "note": NOTE,
        }
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
