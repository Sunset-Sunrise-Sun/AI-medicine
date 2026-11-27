"""Unified model-output contract shared by the EEG and voice modules.

Round 1 deliverable (task C).  The two models are independent research
classifiers over *different* datasets and label spaces; the contract keeps that
separation explicit so round 2 can wrap both modules in FastAPI without
redefining anything.

Absolute rules encoded here
---------------------------
* ``voice`` labels are ``PT`` / ``HC`` (Androids mixed patient group vs
  healthy control).  They are **not** a unipolar-MDD label.
* ``eeg`` labels are ``archive_MDD`` / ``archive_HC`` (dataset *archive* labels
  of NEMAR nm000114).  They are not verified clinical diagnoses.
* ``model_score`` is a research model score, never a probability of disease.
* No field combines or fuses the two modules' scores.  Consumers must render
  each module separately.

Only ``dict``/JSON-compatible values are used so the structure can be returned
directly by a FastAPI endpoint in round 2.
"""

from __future__ import annotations

from typing import Any, Iterable

MODULE_VOICE = "voice"
MODULE_EEG = "eeg"
MODULES = (MODULE_VOICE, MODULE_EEG)

STATUS_SUCCESS = "success"
STATUS_FAILED = "failed"
STATUSES = (STATUS_SUCCESS, STATUS_FAILED)

VOICE_LABELS = ("PT", "HC")
EEG_LABELS = ("archive_MDD", "archive_HC")

BANDS = ("delta", "theta", "alpha", "beta")

#: Required top-level keys of every module result.
REQUIRED_KEYS = (
    "module",
    "status",
    "sample_id",
    "predicted_label",
    "model_score",
    "score_description",
    "quality",
    "visualization",
    "source_note",
)

#: Keys that must be present when ``status == "success"``.
SUCCESS_KEYS = ("predicted_label", "model_score", "quality", "visualization")

#: Keys that must be present when ``status == "failed"``.
FAILED_KEYS = ("error",)

DEFAULT_SCORE_DESCRIPTION_VOICE = (
    "Androids V2 模型输出的 0–100 研究用模型分数，数值越高越偏向 PT 组；"
    "该分数未经校准，不是患病概率，也不代表单相 MDD 诊断。"
)
DEFAULT_SCORE_DESCRIPTION_EEG = (
    "Logistic Regression 对 NEMAR nm000114 档案标签的决策分数（logit，正负号"
    "决定类别，0 为决策边界）；该分数未经校准，不是患病概率，仅代表当前数据"
    "与实验流程下的档案标签分类结果。"
)


def _base(module: str, sample_id: str, source_note: str) -> dict[str, Any]:
    if module not in MODULES:
        raise ValueError(f"unknown module: {module!r}")
    return {
        "module": module,
        "status": STATUS_FAILED,  # filled in by the builders below
        "sample_id": sample_id,
        "predicted_label": None,
        "model_score": None,
        "score_description": "",
        "quality": {},
        "visualization": {},
        "source_note": source_note,
    }


def voice_result(
    *,
    sample_id: str,
    predicted_label: str,
    model_score: float,
    quality: dict[str, Any],
    visualization: dict[str, Any],
    score_description: str = DEFAULT_SCORE_DESCRIPTION_VOICE,
    source_note: str,
    score_range: Iterable[float] = (0.0, 100.0),
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a successful voice-module result (label space PT/HC)."""
    if predicted_label not in VOICE_LABELS:
        raise ValueError(f"voice label must be one of {VOICE_LABELS}: {predicted_label!r}")
    out = _base(MODULE_VOICE, sample_id, source_note)
    out.update(
        status=STATUS_SUCCESS,
        predicted_label=predicted_label,
        model_score=float(model_score),
        score_description=score_description,
        score_range=[float(x) for x in score_range],
        quality=quality,
        visualization=visualization,
    )
    if extra:
        out.update(extra)
    return out


def eeg_result(
    *,
    sample_id: str,
    predicted_label: str,
    model_score: float,
    quality: dict[str, Any],
    visualization: dict[str, Any],
    score_description: str = DEFAULT_SCORE_DESCRIPTION_EEG,
    source_note: str,
    score_range: Iterable[float] = (-4.0, 4.0),
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a successful EEG-module result (label space archive_MDD/archive_HC)."""
    if predicted_label not in EEG_LABELS:
        raise ValueError(f"eeg label must be one of {EEG_LABELS}: {predicted_label!r}")
    out = _base(MODULE_EEG, sample_id, source_note)
    out.update(
        status=STATUS_SUCCESS,
        predicted_label=predicted_label,
        model_score=float(model_score),
        score_description=score_description,
        score_range=[float(x) for x in score_range],
        quality=quality,
        visualization=visualization,
    )
    if extra:
        out.update(extra)
    return out


def failed_result(
    *,
    module: str,
    sample_id: str,
    error_code: str,
    message: str,
    source_note: str = "",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a failed module result.

    A failure is reported as a failure.  Callers must never substitute a
    fabricated prediction, score or visualization for a failed module.
    """
    out = _base(module, sample_id, source_note)
    out.update(
        status=STATUS_FAILED,
        error={"code": error_code, "message": message},
        score_description="",
    )
    if extra:
        out.update(extra)
    return out


def validate_result(result: dict[str, Any]) -> list[str]:
    """Return a list of contract violations (empty list == valid)."""
    problems: list[str] = []
    if not isinstance(result, dict):
        return ["result is not a dict"]

    for key in REQUIRED_KEYS:
        if key not in result:
            problems.append(f"missing key: {key}")
    if problems:
        return problems

    module = result["module"]
    if module not in MODULES:
        problems.append(f"module must be one of {MODULES}, got {module!r}")
    status = result["status"]
    if status not in STATUSES:
        problems.append(f"status must be one of {STATUSES}, got {status!r}")

    if status == STATUS_SUCCESS:
        label = result.get("predicted_label")
        allowed = VOICE_LABELS if module == MODULE_VOICE else EEG_LABELS
        if label not in allowed:
            problems.append(f"label {label!r} not allowed for module {module!r}")
        score = result.get("model_score")
        if not isinstance(score, (int, float)) or isinstance(score, bool):
            problems.append("model_score must be a number on success")
        if not isinstance(result.get("quality"), dict) or not result["quality"]:
            problems.append("quality must be a non-empty dict on success")
        viz = result.get("visualization")
        if not isinstance(viz, dict) or not viz:
            problems.append("visualization must be a non-empty dict on success")
        if module == MODULE_VOICE:
            if not viz.get("waveform"):
                problems.append("voice visualization requires waveform")
            if not viz.get("spectrogram"):
                problems.append("voice visualization requires spectrogram")
        elif module == MODULE_EEG:
            if not viz.get("waveform"):
                problems.append("eeg visualization requires waveform")
            if not viz.get("band_powers"):
                problems.append("eeg visualization requires band_powers")
        sd = result.get("score_description") or ""
        if not sd:
            problems.append("score_description must not be empty on success")
        if "概率" in str(sd) and "不是" not in str(sd):
            problems.append("score_description must state the score is not a probability")
        if not result.get("source_note"):
            problems.append("source_note must not be empty on success")
    else:
        err = result.get("error")
        if not isinstance(err, dict) or not err.get("code"):
            problems.append("failed result requires error.code")
        if result.get("predicted_label") is not None:
            problems.append("failed result must not carry a predicted_label")
        if result.get("model_score") is not None:
            problems.append("failed result must not carry a model_score")

    return problems


__all__ = [
    "MODULE_VOICE",
    "MODULE_EEG",
    "MODULES",
    "STATUS_SUCCESS",
    "STATUS_FAILED",
    "VOICE_LABELS",
    "EEG_LABELS",
    "BANDS",
    "REQUIRED_KEYS",
    "DEFAULT_SCORE_DESCRIPTION_VOICE",
    "DEFAULT_SCORE_DESCRIPTION_EEG",
    "voice_result",
    "eeg_result",
    "failed_result",
    "validate_result",
]
