"""Research-oriented interpretation built only from real inference outputs.

This module never re-runs a model, never fuses scores and never emits clinical
claims.  Every sentence is derived from the two module result dicts (label,
score, quality) plus the coefficient-contribution blocks produced by
``src.analysis.voice_explainer`` / ``src.analysis.eeg_explainer``.
"""

from __future__ import annotations

from typing import Any

VOICE_LABEL_TEXT = {"PT": "PT（混合患者组）", "HC": "HC（健康对照）"}
EEG_LABEL_TEXT = {
    "archive_MDD": "archive_MDD（数据集档案标签）",
    "archive_HC": "archive_HC（数据集档案标签）",
}

DISCLAIMER = (
    "本页所有内容为研究性分析，不构成临床诊断、疾病概率或治疗建议；"
    "语音与 EEG 来自不同数据集和不同标签空间，未做任何分数融合。"
)


def _label_text(module: str, label: str | None) -> str:
    if module == "voice":
        return VOICE_LABEL_TEXT.get(label or "", "未分类")
    return EEG_LABEL_TEXT.get(label or "", "未分类")


def _fmt(value: Any, digits: int = 2) -> str:
    try:
        return f"{float(value):+.{digits}f}"
    except (TypeError, ValueError):
        return "—"


def _top_items(explanation: dict | None, key: str, limit: int = 4) -> list[dict]:
    if not isinstance(explanation, dict):
        return []
    items = explanation.get(key)
    return items[:limit] if isinstance(items, list) else []


def _feature_text(items: list[dict], module: str) -> str:
    if not items:
        return "无可用特征贡献。"
    parts = []
    for item in items:
        label = item.get("label") or item.get("name") or "特征"
        contribution = item.get("contribution")
        value = item.get("raw_value")
        if module == "eeg":
            parts.append(f"{label}（贡献 {_fmt(contribution, 3)}）")
        else:
            parts.append(
                f"{label}（原始值 {_fmt(value, 3)}，贡献 {_fmt(contribution, 3)}）"
            )
    return "、".join(parts)


def _z_outliers(explanation: dict | None, limit: int = 5) -> list[str]:
    if not isinstance(explanation, dict):
        return []
    rows = []
    for item in explanation.get("features") or []:
        if item.get("source") not in (None, "feature"):
            continue
        z = item.get("z")
        if isinstance(z, (int, float)) and abs(z) >= 2.0:
            rows.append((abs(z), item))
    rows.sort(key=lambda pair: pair[0], reverse=True)
    return [
        f"{item.get('label') or item.get('name')}（z={_fmt(item.get('z'))}）"
        for _, item in rows[:limit]
    ]


def _voice_summary(voice: dict) -> dict:
    if voice.get("status") != "success":
        return {
            "available": False,
            "label": None,
            "label_text": "语音模块本次未完成",
            "score_text": "无可用的模型输出分数",
            "reason": (voice.get("error") or {}).get("message", "语音模块未就绪"),
            "top_positive_text": "",
            "top_negative_text": "",
            "deviation_text": "",
        }
    explanation = voice.get("explanation")
    score = voice.get("model_score")
    return {
        "available": True,
        "label": voice.get("predicted_label"),
        "label_text": _label_text("voice", voice.get("predicted_label")),
        "score_text": (
            f"0–100 研究用模型输出分数 {score:.1f}（越高越偏向 PT；不是患病概率）"
            if isinstance(score, (int, float))
            else "模型输出分数不可用"
        ),
        "top_positive_text": _feature_text(_top_items(explanation, "top_positive"), "voice"),
        "top_negative_text": _feature_text(_top_items(explanation, "top_negative"), "voice"),
        "deviation_text": (
            "；".join(_z_outliers(explanation))
            if _z_outliers(explanation)
            else "未发现 |z|≥2 的训练集相对偏离特征（描述性，不是临床异常）"
        ),
        "explanation_available": bool(explanation and explanation.get("available")),
    }


def _eeg_summary(eeg: dict) -> dict:
    if eeg.get("status") != "success":
        return {
            "available": False,
            "label": None,
            "label_text": "EEG 模块本次未完成",
            "score_text": "无可用的模型决策分数",
            "reason": (eeg.get("error") or {}).get("message", "EEG 模块未完成"),
            "top_positive_text": "",
            "top_negative_text": "",
            "band_text": "",
            "quality_text": "",
        }
    explanation = eeg.get("explanation") or {}
    score = eeg.get("model_score")
    quality = eeg.get("quality") or {}
    band_contributions = explanation.get("band_contributions") or {}
    band_sorted = sorted(
        ((band, value) for band, value in band_contributions.items() if isinstance(value, (int, float))),
        key=lambda pair: abs(pair[1]),
        reverse=True,
    )
    band_text = "、".join(f"{band} {_fmt(value, 3)}" for band, value in band_sorted) if band_sorted else ""
    quality_parts = []
    if isinstance(quality.get("artifact_fraction"), (int, float)):
        quality_parts.append(f"伪迹比例 {(quality['artifact_fraction'] * 100):.1f}%")
    if quality.get("n_epochs_clean") is not None and quality.get("n_epochs_total") is not None:
        quality_parts.append(f"干净分段 {quality['n_epochs_clean']}/{quality['n_epochs_total']}")
    imputed = quality.get("imputed_channels") or []
    if imputed:
        quality_parts.append(f"缺失导联按同类均值填补：{', '.join(imputed)}")
    return {
        "available": True,
        "label": eeg.get("predicted_label"),
        "label_text": _label_text("eeg", eeg.get("predicted_label")),
        "score_text": (
            f"logit 决策分数 {_fmt(score, 3)}（正负号决定类别，0 为决策边界；不是患病概率）"
            if isinstance(score, (int, float))
            else "模型决策分数不可用"
        ),
        "top_positive_text": _feature_text(_top_items(explanation, "top_positive"), "eeg"),
        "top_negative_text": _feature_text(_top_items(explanation, "top_negative"), "eeg"),
        "band_text": band_text,
        "quality_text": "；".join(quality_parts) if quality_parts else "信号质量信息不可用",
        "explanation_available": bool(explanation.get("available")),
    }


def build_analysis(eeg: dict, voice: dict) -> dict:
    """Build the additive research-analysis block for one analyze response."""
    voice_summary = _voice_summary(voice)
    eeg_summary = _eeg_summary(eeg)

    observations: list[dict[str, str]] = []
    if voice_summary["available"]:
        observations.append(
            {
                "category": "语音模型判断",
                "text": (
                    f"语音模型将当前样本判为 {voice_summary['label_text']}；"
                    f"{voice_summary['score_text']}。"
                ),
            }
        )
        if voice_summary.get("explanation_available"):
            observations.append(
                {
                    "category": "语音特征贡献",
                    "text": (
                        f"对 PT 方向贡献较大的特征：{voice_summary['top_positive_text']}；"
                        f"对 HC 方向贡献较大的特征：{voice_summary['top_negative_text']}。"
                        "贡献只描述模型如何使用这些统计量，不表示医学机制。"
                    ),
                }
            )
            observations.append(
                {
                    "category": "训练集相对偏离",
                    "text": f"语音特征相对训练集分布的偏离：{voice_summary['deviation_text']}。",
                }
            )
        else:
            observations.append(
                {"category": "语音特征贡献", "text": "本次未能计算语音特征贡献（原因见上）。"}
            )
    else:
        observations.append(
            {
                "category": "语音模型判断",
                "text": f"语音模块本次未完成：{voice_summary.get('reason', '未就绪')}。",
            }
        )

    if eeg_summary["available"]:
        observations.append(
            {
                "category": "EEG 模型判断",
                "text": (
                    f"EEG 模型将当前样本判为 {eeg_summary['label_text']}；"
                    f"{eeg_summary['score_text']}。"
                ),
            }
        )
        if eeg_summary.get("explanation_available"):
            observations.append(
                {
                    "category": "EEG 特征贡献",
                    "text": (
                        f"按频段汇总的贡献：{eeg_summary['band_text'] or '不可用'}；"
                        f"单特征贡献最大的项：{eeg_summary['top_positive_text'] or '无'}。"
                        "四频段功率图即模型输入的 19×4 相对功率，不是事后解释图。"
                    ),
                }
            )
        observations.append(
            {
                "category": "EEG 信号质量",
                "text": f"{eeg_summary['quality_text']}。",
            }
        )
    else:
        observations.append(
            {
                "category": "EEG 模型判断",
                "text": f"EEG 模块本次未完成：{eeg_summary.get('reason', '未完成')}。",
            }
        )

    cross_modal = {
        "hypothetical": True,
        "warning": (
            "假设性双模态配对：两份样本没有真实受试者配对关系，不代表同一真实受试者。"
        ),
        "can_observe": [
            "两个模型各自的分类结果与其特征贡献（独立呈现）。",
            "两份样本各自的信号质量与相对训练集分布位置的描述性信息。",
        ],
        "cannot_infer": [
            "不能把 PT 与 archive_MDD 当作同一疾病类别，也不能宣称两个结果一致或相互验证。",
            "不能计算融合分数、联合概率或跨模态诊断结论。",
            "不能由模型分数推断临床状态或个体是否患病。",
        ],
        "descriptive": (
            f"语音侧：{voice_summary['label_text'] if voice_summary['available'] else '不可用'}；"
            f"EEG 侧：{eeg_summary['label_text'] if eeg_summary['available'] else '不可用'}。"
            "两侧结果独立，标签语义与数据来源不同，不能据此判断“一致/不一致”。"
        ),
    }

    limitations = [
        "EEG 标签来自 NEMAR nm000114 数据集档案字段，不等于临床诊断；语音标签为 Androids PT/HC（混合患者组/健康对照），不是单相 MDD。",
        "两个模型分数均未经校准，不是患病概率；语音 0–100 分与 EEG logit 分数不可直接比较或相加。",
        "演示样本来自公开研究数据集，样本量小，结果仅用于方法演示。",
        "特征贡献来自线性 Logistic Regression 的系数×标准化值，说明模型如何加权输入，不代表因果关系或疾病机制。",
        "训练集相对偏离（z 值）是分布描述，不是临床异常判定；缺少匹配的临床参考范围。",
        "语音模型在意大利语朗读任务上训练，不能直接推广到中文或其它语种；EEG 数据存在采集格式混杂风险。",
        "当前证据不足以支持任何临床结论或个人健康判断。",
    ]

    return {
        "status": "complete" if (voice_summary["available"] and eeg_summary["available"]) else "partial",
        "voice": voice_summary,
        "eeg": eeg_summary,
        "observations": observations,
        "cross_modal": cross_modal,
        "limitations": limitations,
        "disclaimer": DISCLAIMER,
    }


__all__ = [
    "DISCLAIMER",
    "build_analysis",
    "EEG_LABEL_TEXT",
    "VOICE_LABEL_TEXT",
]
