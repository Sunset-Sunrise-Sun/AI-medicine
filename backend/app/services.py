"""Analysis orchestration: real EEG inference + real voice inference.

Design rules (frozen):

* Each module returns the unified contract dict from ``src/common/contract.py``.
  This module only *filters* keys and strips local filesystem paths; it never
  invents predictions, scores or visualization data.
* The two modules run independently and, when both are ready, concurrently.
  One module failing never overwrites the other module's result.
* No score fusion of any kind is produced.

The public result envelope adds only ``overall_status`` (complete / partial /
failed) on top of the two unchanged module contracts.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone
from typing import Any, Callable

from backend.app.samples import (
    VOICE_NOT_READY_MESSAGE,
    voice_sample_path,
    voice_samples,
    voice_status,
)

from src.common.contract import failed_result, validate_result
from src.analysis.research import build_analysis

#: Fields allowed through the API — exactly the frozen contract surface.
_PUBLIC_CONTRACT_FIELDS = (
    "module",
    "status",
    "sample_id",
    "predicted_label",
    "model_score",
    "score_description",
    "score_range",
    "score_direction",
    "quality",
    "visualization",
    "source_note",
    "error",
    "explanation",
)

#: Absolute Windows / POSIX paths that must never reach the browser.
#: The Windows branch requires the drive letter not to be preceded by a letter
#: or digit, so URL schemes such as ``https://...`` are preserved (the ``s:``
#: inside "https:" must not be mistaken for a drive letter).
_ABS_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9])[A-Za-z]:[\\/][^\s\"'<>]*"
    r"|(?<![:/\w])/(?:home|Users|tmp|var|opt|root|usr|mnt|Volumes|private)/[^\s\"'<>]*"
)

EEG_SOURCE_NOTE_FALLBACK = (
    "EEG 模块基于 NEMAR nm000114 公开数据集的档案标签开展研究性分类，"
    "结果不代表临床诊断或疾病特异性脑标志物。"
)
VOICE_SOURCE_NOTE_FALLBACK = (
    "语音模块沿用组员 Androids V2 算法，仅通过适配层调用；"
    "标签为混合患者组 PT / 健康对照 HC，不是单相抑郁诊断。"
)


class ContractViolation(RuntimeError):
    """Internal guard: a module result did not satisfy the frozen contract."""


def _clean_text(value: str) -> str:
    return _ABS_PATH_RE.sub("", value).strip()


def _clean(obj: Any) -> Any:
    if isinstance(obj, str):
        return _clean_text(obj)
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    if isinstance(obj, tuple):
        return [_clean(v) for v in obj]
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    return obj


def to_public_result(result: dict[str, Any]) -> dict[str, Any]:
    """Filter to contract fields, strip paths, and validate the contract."""
    public = {k: result[k] for k in _PUBLIC_CONTRACT_FIELDS if k in result}
    public = _clean(public)
    problems = validate_result(public)
    if problems:
        raise ContractViolation(f"module={public.get('module')!r} contract: {problems}")
    return public


def _internal_error(module: str, sample_id: str, exc: Exception, source_note: str) -> dict:
    return failed_result(
        module=module,
        sample_id=sample_id or "N/A",
        error_code="INTERNAL_ERROR",
        message=f"模块内部异常（{type(exc).__name__}）",
        source_note=source_note,
    )


# ------------------------------------------------------------------ EEG module
def run_eeg(eeg_sample_id: str) -> dict[str, Any]:
    """Real inference on one of the five Round 1 EEG demo samples."""
    from src.eeg.predict import predict_demo_sample

    try:
        result = predict_demo_sample(eeg_sample_id)
    except Exception as exc:  # noqa: BLE001 - isolated module failure
        return _internal_error("eeg", eeg_sample_id, exc, EEG_SOURCE_NOTE_FALLBACK)
    return to_public_result(result)


# ---------------------------------------------------------------- voice module
def voice_unavailable_result(sample_id: str | None) -> dict[str, Any]:
    """Contract-compliant failed result for missing voice resources.

    ``status`` stays ``failed`` and the error code stays ``MODEL_MISSING`` as
    defined by the frozen contract; the user-facing BLOCKED wording lives in the
    message / UI text, not in a new status value.
    """
    return failed_result(
        module="voice",
        sample_id=sample_id or "VOICE-NA",
        error_code="MODEL_MISSING",
        message=(
            f"{VOICE_NOT_READY_MESSAGE}：缺少已训练模型与演示音频，"
            "本轮不生成任何语音预测。"
        ),
        source_note=VOICE_SOURCE_NOTE_FALLBACK,
    )


def run_voice(voice_sample_id: str) -> dict[str, Any]:
    """Real inference through the Round 1 adapter, when resources exist."""
    from src.voice.adapter import predict_wav

    path = voice_sample_path(voice_sample_id)
    if path is None:
        return failed_result(
            module="voice",
            sample_id=voice_sample_id,
            error_code="SAMPLE_NOT_FOUND",
            message=f"未找到语音演示样本：{voice_sample_id}",
            source_note=VOICE_SOURCE_NOTE_FALLBACK,
        )
    try:
        result = predict_wav(path, sample_id=voice_sample_id)
    except Exception as exc:  # noqa: BLE001 - isolated module failure
        return _internal_error("voice", voice_sample_id, exc, VOICE_SOURCE_NOTE_FALLBACK)
    return to_public_result(result)


# --------------------------------------------------------------- orchestration
#: Per-module wall-clock budgets (seconds). EEG inference is ~2 s in practice;
#: the voice adapter has its own 180 s subprocess timeout, so allow headroom.
MODULE_TIMEOUTS: dict[str, float] = {"eeg": 120.0, "voice": 300.0}


def timeout_result(module: str, sample_id: str, timeout_s: float) -> dict[str, Any]:
    """Contract-compliant failed result for a module that exceeded its budget.

    The response returns immediately; the timed-out worker is not awaited.
    """
    return failed_result(
        module=module,
        sample_id=sample_id or "N/A",
        error_code="TIMEOUT",
        message=(
            f"模块分析超时（>{timeout_s:.0f} 秒），已立即返回超时状态，"
            "不再等待该模块，不影响另一模块。"
        ),
        source_note=(
            EEG_SOURCE_NOTE_FALLBACK if module == "eeg" else VOICE_SOURCE_NOTE_FALLBACK
        ),
    )


def _overall_status(*statuses: str) -> str:
    successes = sum(1 for s in statuses if s == "success")
    if successes == len(statuses):
        return "complete"
    if successes:
        return "partial"
    return "failed"


def analyze(
    eeg_sample_id: str,
    voice_sample_id: str | None = None,
    *,
    eeg_runner: Callable[[str], dict] | None = None,
    voice_runner: Callable[[str], dict] | None = None,
    module_timeouts: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Run both modules (concurrently when ready) and return the API envelope.

    ``eeg_runner`` / ``voice_runner`` / ``module_timeouts`` exist so the
    orchestration can be unit-tested in isolation; production calls always use
    the real functions and the default time budgets.
    """
    eeg_runner = eeg_runner or run_eeg
    voice_runner = voice_runner or run_voice
    timeouts = dict(MODULE_TIMEOUTS)
    if module_timeouts:
        timeouts.update(module_timeouts)

    voice_ready = voice_status()["ready"]
    requested_voice_id = voice_sample_id
    jobs: dict[str, Callable[[], dict]] = {"eeg": lambda: eeg_runner(eeg_sample_id)}
    job_sample_ids: dict[str, str] = {"eeg": eeg_sample_id}
    if voice_ready:
        if requested_voice_id is None:
            voice_list = voice_samples()
            requested_voice_id = voice_list[0]["sample_id"] if voice_list else None
        if requested_voice_id is not None:
            jobs["voice"] = lambda: voice_runner(requested_voice_id)
            job_sample_ids["voice"] = requested_voice_id

    results: dict[str, dict] = {}
    # One worker per scheduled module: genuinely concurrent when both are ready,
    # while each future gets its own wall-clock budget.  The executor is NOT used
    # as a context manager: leaving it would call shutdown(wait=True) and block on
    # an already-timed-out worker, defeating the timeout.
    pool = ThreadPoolExecutor(max_workers=max(1, len(jobs)))
    try:
        futures = {name: pool.submit(fn) for name, fn in jobs.items()}
        for name, fut in futures.items():
            try:
                results[name] = fut.result(timeout=timeouts.get(name, 120.0))
            except FuturesTimeoutError:
                results[name] = timeout_result(
                    name, job_sample_ids.get(name, ""), timeouts.get(name, 120.0)
                )
            except Exception as exc:  # noqa: BLE001 - isolated module failure
                results[name] = _internal_error(
                    name,
                    job_sample_ids.get(name, ""),
                    exc,
                    EEG_SOURCE_NOTE_FALLBACK
                    if name == "eeg"
                    else VOICE_SOURCE_NOTE_FALLBACK,
                )
    finally:
        # Return the response now; do not join a worker that already exceeded its
        # budget (cancel anything still queued).
        pool.shutdown(wait=False, cancel_futures=True)

    if "voice" not in results:
        results["voice"] = voice_unavailable_result(requested_voice_id)

    return {
        "overall_status": _overall_status(
            results["eeg"]["status"], results["voice"]["status"]
        ),
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "eeg": results["eeg"],
        "voice": results["voice"],
        "analysis": build_analysis(results["eeg"], results["voice"]),
    }


__all__ = [
    "ContractViolation",
    "MODULE_TIMEOUTS",
    "to_public_result",
    "run_eeg",
    "run_voice",
    "voice_unavailable_result",
    "timeout_result",
    "analyze",
]
