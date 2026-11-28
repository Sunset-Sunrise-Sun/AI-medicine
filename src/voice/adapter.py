"""Voice module adapter for the member's Androids V2 research model (Task B).

This module is *glue only*.  It never re-implements the member's feature
extraction, training or inference: single-WAV prediction is delegated verbatim
to the member's own CLI

    python androids_screen_v2.py predict <model.pkl> <file.wav>

executed as a subprocess from the read-only external checkout, so the returned
score is produced by their algorithm and not by a copy of it.  The adapter adds:

* conversion of the member's JSON into the unified contract
  :mod:`src.common.contract`;
* waveform / spectrogram data computed from the same WAV (visualisation is
  **not** model explainability, per docs/DATA_AND_MODEL_SPEC.md section 1.3);
* explicit, non-fabricated failure results when the model, the external
  checkout, the dependency set or the audio is unusable.

Hard rules encoded here
-----------------------
* A missing model / missing dependency / invalid audio / too-short audio is
  reported with ``failed_result``.  No prediction, score or visualisation is
  ever invented, and no other model is substituted.
* Labels are ``PT`` / ``HC`` only (Androids mixed patient group vs healthy
  control).  This is not a unipolar-MDD classifier.
* ``model_score`` is V2's ``patient_group_score_0_100``: an uncalibrated 0-100
  research score, higher = closer to the PT group.  It is not a probability of
  disease and is not comparable with the EEG module's score.
* Heavy dependencies are lazy: importing this module pulls only the standard
  library plus the stdlib-only contract.  ``numpy`` is imported inside the
  visualisation helpers; ``scipy`` / ``scikit-learn`` are never imported here
  (the member's CLI imports them in its own process).

Error codes
-----------
``MODEL_MISSING``      no trained V2 pickle could be found.
``REPO_MISSING``       the member's code directory / entry point is absent.
``DEP_MISSING``        numpy/scipy/scikit-learn (or the interpreter) unavailable.
``AUDIO_INVALID``      not a readable 16-bit PCM WAV, empty, or rejected by V2's
                       own quality gate (e.g. volume too low).
``TOO_SHORT``          recording shorter than V2's 5-second minimum.
``QUALITY_REJECTED``   V2 refused to score the recording (low volume).
``PREDICT_FAILED``     the member's CLI failed for any other reason.

The member's CLI (``androids_screen_v2.py``) performs the authoritative audio
checks itself; this adapter only *pre-checks* readability so error taxonomy is
possible without a model, and otherwise defers to the member's code.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Project wiring (import the stdlib-only contract without assuming the caller's
# sys.path already contains the repository root).
# ---------------------------------------------------------------------------
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.common.contract import (  # noqa: E402  (after sys.path wiring)
    DEFAULT_SCORE_DESCRIPTION_VOICE,
    failed_result,
    voice_result,
)

MODULE = "voice"

#: Environment overrides (documented in docs/VOICE_MODULE_STATUS.md).
ENV_REPO_DIR = "VOICE_REPO_DIR"
ENV_MODEL_PATH = "VOICE_MODEL_PATH"

#: Default location of the member's read-only checkout, relative to the project.
DEFAULT_REPO_RELATIVE = Path("..", "_external", "androids_v2")

#: Entry point that must sit next to ``voice_screen.py`` (V2 requirement).
ENTRY_SCRIPT = "androids_screen_v2.py"

#: Accepted model filenames, most specific first.
MODEL_FILENAMES = ("androids_model_v2.pkl", "androids_model.pkl")

#: Members' quality gate (androids_screen_v2.quality): at least 5 seconds.
MIN_DURATION_S = 5.0

#: Score threshold V2 uses to turn the 0-100 score into a PT/HC decision.
LABEL_THRESHOLD_0_100 = 50.0

ERROR_MODEL_MISSING = "MODEL_MISSING"
ERROR_REPO_MISSING = "REPO_MISSING"
ERROR_DEP_MISSING = "DEP_MISSING"
ERROR_AUDIO_INVALID = "AUDIO_INVALID"
ERROR_TOO_SHORT = "TOO_SHORT"
ERROR_QUALITY_REJECTED = "QUALITY_REJECTED"
ERROR_PREDICT_FAILED = "PREDICT_FAILED"

SOURCE_NOTE = (
    "Androids V2 研究原型（组员仓库 https://github.com/66lenomee66/-）："
    "Androids Corpus 意大利语朗读任务中混合患者组 PT 与健康对照 HC 的分类。"
    "分数为未校准的 0–100 研究用模型输出（越高越偏向 PT），不是患病概率；"
    "不适用于中文录音、单相 MDD 诊断或临床筛查。"
)

#: Visualization is computed from the WAV, not from the model.
VIS_NOTE = "波形/频谱由同一 WAV 计算，仅用于展示，不是模型特征解释。"


class VoiceAdapterError(Exception):
    """Internal carrier for one contract failure code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
def project_root() -> Path:
    """Absolute path of the project repository root."""
    return _PROJECT_ROOT


def default_voice_data_dir() -> Path:
    """Where the 5 compliant demo WAV files belong (git-ignored)."""
    return project_root() / "data" / "voice"


def find_repo_dir(explicit: str | os.PathLike[str] | None = None) -> Path | None:
    """Locate the member's read-only V2 checkout, or ``None`` if absent."""
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env = os.environ.get(ENV_REPO_DIR)
    if env:
        candidates.append(Path(env))
    candidates.append(project_root() / DEFAULT_REPO_RELATIVE)
    candidates.append(project_root() / "vendor" / "androids_v2")
    for candidate in candidates:
        try:
            if (candidate / ENTRY_SCRIPT).is_file():
                return candidate.resolve()
        except OSError:
            continue
    return None


def find_model_path(explicit: str | os.PathLike[str] | None = None) -> Path | None:
    """Locate a trained V2 pickle, or ``None`` if absent.

    Search order: explicit argument -> ``VOICE_MODEL_PATH`` -> project
    ``models/voice/`` -> the external checkout itself.
    """
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env = os.environ.get(ENV_MODEL_PATH)
    if env:
        candidates.append(Path(env))
    voice_models = project_root() / "models" / "voice"
    candidates.extend(voice_models / name for name in MODEL_FILENAMES)
    repo = find_repo_dir()
    if repo is not None:
        candidates.extend(repo / name for name in MODEL_FILENAMES)
    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate.resolve()
        except OSError:
            continue
    return None


# ---------------------------------------------------------------------------
# Audio probing (standard library only; does not duplicate V2's model logic)
# ---------------------------------------------------------------------------
def inspect_wav(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Read the WAV header/payload and describe it.

    Raises :class:`VoiceAdapterError` with ``AUDIO_INVALID`` when the file does
    not exist or is not a readable PCM WAV.
    """
    candidate = Path(path)
    if not candidate.is_file():
        raise VoiceAdapterError(
            ERROR_AUDIO_INVALID, f"音频文件不存在或不可读: {candidate.name}"
        )
    try:
        with wave.open(str(candidate), "rb") as handle:
            channels = handle.getnchannels()
            sample_rate = handle.getframerate()
            sample_width = handle.getsampwidth()
            frames = handle.getnframes()
            raw = handle.readframes(frames)
    except (wave.Error, EOFError, OSError) as exc:
        raise VoiceAdapterError(
            ERROR_AUDIO_INVALID, f"无法作为 WAV 读取: {candidate.name} ({exc})"
        ) from exc

    if channels <= 0 or sample_rate <= 0 or frames <= 0 or not raw:
        raise VoiceAdapterError(
            ERROR_AUDIO_INVALID, f"空录音或无效采样率: {candidate.name}"
        )

    duration_s = frames / float(sample_rate)
    # Display/quality statistics are computed from the same WAV samples.
    import array

    samples = array.array("h")
    samples.frombytes(raw[: len(raw) - (len(raw) % 2)])
    total = len(samples)
    clipped = sum(1 for value in samples if abs(value) >= 32767)
    square_sum = sum(float(value) * float(value) for value in samples)
    rms_linear = (square_sum / total) ** 0.5 / 32768.0 if total else 0.0
    peak_linear = (max((abs(v) for v in samples), default=0)) / 32768.0

    return {
        "path": str(candidate),
        "sample_rate_hz": int(sample_rate),
        "channels": int(channels),
        "sample_width_bytes": int(sample_width),
        "bit_depth": int(sample_width * 8),
        "frames": int(frames),
        "duration_s": round(duration_s, 3),
        "is_16bit_pcm": sample_width == 2,
        "meets_5s": duration_s >= MIN_DURATION_S,
        "rms_linear": round(float(rms_linear), 6),
        "peak_linear": round(float(peak_linear), 6),
        "clipping_ratio": round(clipped / total, 6) if total else 0.0,
        "clipped_samples": int(clipped),
    }


def _read_mono_float(path: Path) -> tuple[Any, int]:
    """Return (mono float samples in [-1, 1], sample_rate). Lazy numpy."""
    import numpy as np  # lazy: keeps plain imports light

    with wave.open(str(path), "rb") as handle:
        if handle.getsampwidth() != 2:
            raise VoiceAdapterError(
                ERROR_AUDIO_INVALID, f"仅支持 16-bit PCM WAV: {path.name}"
            )
        sample_rate = handle.getframerate()
        channels = handle.getnchannels()
        frames = handle.getnframes()
        data = np.frombuffer(handle.readframes(frames), dtype="<i2").astype(
            np.float64
        )
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data / 32768.0, int(sample_rate)


# ---------------------------------------------------------------------------
# Visualisation (computed from the WAV; not model explainability)
# ---------------------------------------------------------------------------
def build_visualization(
    path: str | os.PathLike[str],
    *,
    max_wave_points: int = 320,
    spec_max_seconds: float = 20.0,
    spec_freq_bins: int = 40,
    spec_time_frames: int = 64,
) -> dict[str, Any]:
    """Build waveform + spectrogram data from the WAV file."""
    try:
        import numpy as np
    except ImportError as exc:  # pragma: no cover - numpy is a repo dependency
        raise VoiceAdapterError(
            ERROR_DEP_MISSING, f"缺少依赖 numpy，无法生成波形/频谱: {exc}"
        ) from exc

    audio_path = Path(path)
    samples, sample_rate = _read_mono_float(audio_path)
    n = int(samples.size)
    duration_s = n / float(sample_rate)

    # --- waveform: min/max envelope, bounded point count -------------------
    point_count = int(min(max_wave_points, n))
    edges = np.linspace(0, n, point_count + 1).astype(int)
    t_s: list[float] = []
    low: list[float] = []
    high: list[float] = []
    amplitude: list[float] = []
    for i in range(point_count):
        start, end = int(edges[i]), int(edges[i + 1])
        if end <= start:
            end = start + 1
        block = samples[start:end]
        t_s.append(round((start + end) / 2.0 / sample_rate, 4))
        low.append(round(float(block.min()), 4))
        high.append(round(float(block.max()), 4))
        amplitude.append(round(float(block[len(block) // 2]), 4))

    waveform = {
        # Contract keys (frontend VoiceWaveformChart reads times_sec/amplitude)
        "sample_rate_hz": sample_rate,
        "times_sec": t_s,
        "amplitude": amplitude,
        # Extra display helpers (real envelope of the same WAV)
        "t_s": t_s,
        "min": low,
        "max": high,
        "duration_s": round(duration_s, 3),
        "note": VIS_NOTE,
    }

    # --- spectrogram: short-time FFT magnitude in dB, bounded grid ----------
    segment = samples[: int(min(n, spec_max_seconds * sample_rate))]
    window = 1024
    while window > 128 and window > segment.size:
        window //= 2
    window = max(128, window)
    if segment.size < window:
        segment = np.pad(segment, (0, window - segment.size))
    hop = max(1, (segment.size - window) // max(1, spec_time_frames - 1))
    starts = [i * hop for i in range(spec_time_frames)]
    starts = [s for s in starts if s + window <= segment.size]
    if not starts:  # pragma: no cover - defensive
        starts = [0]
    hann = np.hanning(window)
    spectra = np.empty((len(starts), window // 2 + 1), dtype=np.float64)
    for idx, start in enumerate(starts):
        frame = segment[start : start + window] * hann
        spectra[idx] = np.abs(np.fft.rfft(frame)) ** 2
    db = 10.0 * np.log10(np.maximum(spectra, 1e-12))

    # Fold the frequency axis down to ``spec_freq_bins`` by mean-pooling.
    freq_bins_total = db.shape[1]
    bins = int(min(spec_freq_bins, freq_bins_total))
    group_edges = np.linspace(0, freq_bins_total, bins + 1).astype(int)
    pooled = np.empty((bins, db.shape[0]), dtype=np.float64)
    for row in range(bins):
        start, end = int(group_edges[row]), int(group_edges[row + 1])
        if end <= start:
            end = start + 1
        pooled[row] = db[:, start:end].mean(axis=1)
    freq_hz = [
        round(float((0.5 * sample_rate) * (0.5 * (group_edges[row] + group_edges[row + 1]) / freq_bins_total)), 1)
        for row in range(bins)
    ]
    t_frames = [round(float(start + window / 2) / sample_rate, 4) for start in starts]

    spectrogram = {
        # Contract keys (frontend SpectrogramChart reads these exact names)
        "freqs_hz": freq_hz,
        "times_sec": t_frames,
        "power_db": [[round(float(v), 2) for v in pooled[row]] for row in range(bins)],
        # Extra metadata
        "t_s": t_frames,
        "freq_hz": freq_hz,
        "orientation": "rows=frequency, cols=time",
        "window_samples": window,
        "note": VIS_NOTE,
    }
    return {"waveform": waveform, "spectrogram": spectrogram}


# ---------------------------------------------------------------------------
# Member-CLI process handling
# ---------------------------------------------------------------------------
def _missing_dependency_probe() -> list[str]:
    """Names of required third-party modules that cannot be imported right now."""
    import importlib.util

    missing: list[str] = []
    for module_name in ("numpy", "scipy", "sklearn"):
        try:
            if importlib.util.find_spec(module_name) is None:
                missing.append(module_name)
        except (ImportError, ValueError):  # pragma: no cover - defensive
            missing.append(module_name)
    return missing


def _run_member_predict(
    repo_dir: Path,
    model_path: Path,
    wav_path: Path,
    *,
    timeout_s: int = 180,
) -> dict[str, Any]:
    """Run ``androids_screen_v2.py predict`` and return its parsed JSON."""
    entry = repo_dir / ENTRY_SCRIPT
    if not entry.is_file():  # pragma: no cover - find_repo_dir already checks
        raise VoiceAdapterError(
            ERROR_REPO_MISSING, f"缺少组员入口脚本 {ENTRY_SCRIPT}"
        )

    environment = os.environ.copy()
    environment.setdefault("PYTHONIOENCODING", "utf-8")
    command = [
        sys.executable,
        str(entry),
        "predict",
        str(model_path),
        str(wav_path),
    ]
    try:
        completed = subprocess.run(
            command,
            cwd=str(repo_dir),
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            env=environment,
            timeout=timeout_s,
        )
    except FileNotFoundError as exc:  # pragma: no cover - interpreter missing
        raise VoiceAdapterError(
            ERROR_DEP_MISSING, f"无法启动成员代码的 Python 解释器: {exc}"
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise VoiceAdapterError(
            ERROR_PREDICT_FAILED, f"组员推理命令超时（>{timeout_s}s）"
        ) from exc

    if completed.returncode != 0:
        raise _translate_cli_failure(completed.stderr or "", wav_path)
    try:
        payload = json.loads(completed.stdout)
    except (json.JSONDecodeError, TypeError) as exc:
        raise VoiceAdapterError(
            ERROR_PREDICT_FAILED,
            f"组员 predict 输出不是合法 JSON: {exc}; stderr 尾部: "
            f"{(completed.stderr or '')[-300:]}",
        ) from exc
    if not isinstance(payload, dict) or "patient_group_score_0_100" not in payload:
        raise VoiceAdapterError(
            ERROR_PREDICT_FAILED,
            "组员 predict 输出缺少 patient_group_score_0_100 字段",
        )
    return payload


def _translate_cli_failure(stderr: str, wav_path: Path) -> VoiceAdapterError:
    """Map the member's exact failure messages to contract error codes."""
    text = stderr or ""
    name = wav_path.name
    if "ModuleNotFoundError" in text or "No module named" in text:
        missing = _missing_dependency_probe()
        detail = ", ".join(missing) if missing else "见 stderr"
        return VoiceAdapterError(
            ERROR_DEP_MISSING, f"组员推理缺少 Python 依赖（{detail}）"
        )
    if "仅支持 16-bit PCM WAV" in text:
        return VoiceAdapterError(
            ERROR_AUDIO_INVALID, f"仅支持 16-bit PCM WAV: {name}"
        )
    if "录音不足 5 秒" in text:
        return VoiceAdapterError(
            ERROR_TOO_SHORT, f"录音不足 5 秒，V2 拒绝评估: {name}"
        )
    if "音量过低" in text:
        return VoiceAdapterError(
            ERROR_QUALITY_REJECTED, f"V2 判定音量过低，拒绝评分: {name}"
        )
    if "空录音或无效采样率" in text or "wave.Error" in text or "EOFError" in text:
        return VoiceAdapterError(
            ERROR_AUDIO_INVALID, f"空录音或无效 WAV: {name}"
        )
    if "FileNotFoundError" in text and "model" in text.lower():
        return VoiceAdapterError(ERROR_MODEL_MISSING, "模型文件在推理时未能加载")
    tail = text.strip().splitlines()[-3:]
    return VoiceAdapterError(
        ERROR_PREDICT_FAILED,
        "组员 V2 推理失败: " + " | ".join(line.strip() for line in tail if line.strip()),
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def _run_voice_explainer(
    model_path: Path, repo_dir: Path, wav_path: Path
) -> dict[str, Any]:
    """Run the coefficient-contribution helper in an isolated subprocess.

    Failure of the explanation must never change the prediction; it is reported
    as ``available=False`` and the UI shows a short reason instead.
    """
    command = [
        sys.executable,
        "-m",
        "src.analysis.voice_explainer",
        "--model",
        str(model_path),
        "--wav",
        str(wav_path),
        "--repo",
        str(repo_dir),
    ]
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(_PROJECT_ROOT) + os.pathsep + environment.get(
        "PYTHONPATH", ""
    )
    try:
        completed = subprocess.run(
            command,
            cwd=str(_PROJECT_ROOT),
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            env=environment,
            timeout=120,
        )
        if completed.returncode != 0:
            return {"available": False, "reason": "特征贡献子进程返回非零状态"}
        payload = json.loads((completed.stdout or "").strip())
        if not isinstance(payload, dict) or not payload.get("available"):
            return {
                "available": False,
                "reason": (payload.get("reason") if isinstance(payload, dict) else None)
                or "特征贡献不可用",
            }
        return payload
    except Exception as exc:  # noqa: BLE001 - explanation is non-critical
        return {
            "available": False,
            "reason": f"特征贡献计算未完成（{type(exc).__name__}）",
        }


def predict_wav(
    path: str | os.PathLike[str],
    *,
    sample_id: str | None = None,
    model_path: str | os.PathLike[str] | None = None,
    repo_dir: str | os.PathLike[str] | None = None,
    timeout_s: int = 180,
) -> dict[str, Any]:
    """Run the member's Androids V2 model on one 16-bit PCM WAV.

    Returns a dict conforming to :mod:`src.common.contract`: a
    ``status == "success"`` voice result (labels ``PT``/``HC``) or a
    ``status == "failed"`` result carrying one error code from the module
    docstring.  Never raises for expected input/model problems: those become
    ``failed_result`` so callers can render them without fabricating anything.
    """
    wav_path = Path(path)
    resolved_sample_id = sample_id or wav_path.stem

    # 1) Audio readability comes first: it needs no model and keeps the error
    #    taxonomy meaningful (e.g. a broken file is AUDIO_INVALID even when the
    #    model is absent).
    try:
        audio = inspect_wav(wav_path)
    except VoiceAdapterError as exc:
        return failed_result(
            module=MODULE,
            sample_id=resolved_sample_id,
            error_code=exc.code,
            message=exc.message,
            source_note=SOURCE_NOTE,
        )
    if not audio["meets_5s"]:
        return failed_result(
            module=MODULE,
            sample_id=resolved_sample_id,
            error_code=ERROR_TOO_SHORT,
            message=(
                f"录音时长 {audio['duration_s']}s，不足 V2 要求的 "
                f"{MIN_DURATION_S:.0f}s，无法评估"
            ),
            source_note=SOURCE_NOTE,
        )

    # 2) Model artifact: the round-1 blocker.  Report it, never invent a score.
    resolved_model = find_model_path(model_path)
    if resolved_model is None:
        return failed_result(
            module=MODULE,
            sample_id=resolved_sample_id,
            error_code=ERROR_MODEL_MISSING,
            message=(
                "未找到已训练的 Androids V2 模型文件（期望 models/voice/"
                "androids_model_v2.pkl，可用环境变量 VOICE_MODEL_PATH 指定）。"
                "未找到组员模型文件，单 WAV 推理被阻塞。"
            ),
            source_note=SOURCE_NOTE,
        )

    # 3) The member's code must be present (V2 needs both scripts together).
    resolved_repo = find_repo_dir(repo_dir)
    if resolved_repo is None:
        return failed_result(
            module=MODULE,
            sample_id=resolved_sample_id,
            error_code=ERROR_REPO_MISSING,
            message=(
                f"未找到组员 Androids V2 代码目录（期望 {DEFAULT_REPO_RELATIVE}，"
                f"可用环境变量 {ENV_REPO_DIR} 指定）。"
            ),
            source_note=SOURCE_NOTE,
        )

    # 4) Delegate inference to the member's own CLI, verbatim.
    try:
        payload = _run_member_predict(
            resolved_repo, resolved_model, wav_path.resolve(), timeout_s=timeout_s
        )
        quality = _quality_block(payload, audio)
        visualization = build_visualization(wav_path)
    except VoiceAdapterError as exc:
        return failed_result(
            module=MODULE,
            sample_id=resolved_sample_id,
            error_code=exc.code,
            message=exc.message,
            source_note=SOURCE_NOTE,
        )

    try:
        score = float(payload["patient_group_score_0_100"])
    except (TypeError, ValueError):
        return failed_result(
            module=MODULE,
            sample_id=resolved_sample_id,
            error_code=ERROR_PREDICT_FAILED,
            message="组员 predict 输出的分数不是数值",
            source_note=SOURCE_NOTE,
        )

    predicted_label = "PT" if score >= LABEL_THRESHOLD_0_100 else "HC"
    explanation = _run_voice_explainer(
        resolved_model, resolved_repo, wav_path.resolve()
    )
    return voice_result(
        sample_id=resolved_sample_id,
        predicted_label=predicted_label,
        model_score=score,
        score_description=DEFAULT_SCORE_DESCRIPTION_VOICE,
        quality=quality,
        visualization=visualization,
        source_note=SOURCE_NOTE,
        extra={
            "label_threshold_score_0_100": LABEL_THRESHOLD_0_100,
            "score_orientation": "higher_is_more_PT",
            "v2_output_note": payload.get("note", ""),
            "adapter": "src.voice.adapter.predict_wav -> androids_screen_v2.py predict",
            "explanation": explanation,
        },
    )


def _quality_block(payload: dict[str, Any], audio: dict[str, Any]) -> dict[str, Any]:
    """Merge V2's own audio_quality report with the probed WAV header.

    Returns both the frozen-contract quality keys used by the frontend
    (``duration_sec``, ``sample_rate``, ``rms_dbfs``, ``clipping_ratio``, ...)
    and the member's raw linear values for auditability.
    """
    report = payload.get("audio_quality")
    report = dict(report) if isinstance(report, dict) else {}
    warnings = list(report.get("warnings") or [])
    rms_linear = report.get("rms")
    if rms_linear is None:
        rms_linear = audio.get("rms_linear")
    peak_linear = report.get("peak")
    if peak_linear is None:
        peak_linear = audio.get("peak_linear")

    def to_dbfs(value: Any) -> float | None:
        import math

        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        if number <= 0:
            return None
        return round(20.0 * math.log10(number), 2)

    duration = report.get("duration_s", audio["duration_s"])
    return {
        "status": "warning" if warnings else "ok",
        "warnings": warnings,
        "notes": warnings,
        # Contract keys (frontend ModuleResultCard reads these)
        "duration_sec": duration,
        "sample_rate": audio["sample_rate_hz"],
        "channels": audio["channels"],
        "bit_depth": audio["bit_depth"],
        "rms_dbfs": to_dbfs(rms_linear),
        "peak_dbfs": to_dbfs(peak_linear),
        "clipping_ratio": audio.get("clipping_ratio", 0.0),
        "clipped_samples": audio.get("clipped_samples", 0),
        # Raw member/analysis values kept for auditability
        "duration_s": duration,
        "rms": rms_linear,
        "peak": peak_linear,
        "sample_rate_hz": audio["sample_rate_hz"],
        "gate": "androids_screen_v2.quality: 16-bit PCM, >=5s, rms>=0.005",
    }


def readiness() -> dict[str, Any]:
    """Cheap factual snapshot used by ``scripts/voice/check_round1.py``."""
    model = find_model_path()
    repo = find_repo_dir()
    return {
        "project_root": str(project_root()),
        "repo_dir": str(repo) if repo else None,
        "repo_found": repo is not None,
        "entry_script_found": bool(repo and (repo / ENTRY_SCRIPT).is_file()),
        "model_path": str(model) if model else None,
        "model_found": model is not None,
        "missing_dependencies": _missing_dependency_probe(),
        "demo_wav_dir": str(default_voice_data_dir()),
        "error_codes": [
            ERROR_MODEL_MISSING,
            ERROR_REPO_MISSING,
            ERROR_DEP_MISSING,
            ERROR_AUDIO_INVALID,
            ERROR_TOO_SHORT,
            ERROR_QUALITY_REJECTED,
            ERROR_PREDICT_FAILED,
        ],
    }


__all__ = [
    "VoiceAdapterError",
    "ENV_MODEL_PATH",
    "ENV_REPO_DIR",
    "ENTRY_SCRIPT",
    "MODEL_FILENAMES",
    "MIN_DURATION_S",
    "LABEL_THRESHOLD_0_100",
    "SOURCE_NOTE",
    "VIS_NOTE",
    "project_root",
    "default_voice_data_dir",
    "find_repo_dir",
    "find_model_path",
    "inspect_wav",
    "build_visualization",
    "predict_wav",
    "readiness",
]
