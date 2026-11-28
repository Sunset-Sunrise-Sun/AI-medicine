#!/usr/bin/env python
"""Round-1 factual readiness report for the VOICE module (Task B).

    python scripts/voice/check_round1.py
    python scripts/voice/check_round1.py --json reports/voice_check_round1.json
    python scripts/voice/check_round1.py --androids-repo data/external/androids_corpus
    python scripts/voice/check_round1.py --strict   # exit 1 when BLOCKED items exist

Every row is produced by something actually executed or inspected at run time;
nothing is assumed.  Rows are labelled PASS / NOT VERIFIED / BLOCKED.  The
expected round-1 outcome is that the *model artifact* and the *5 demo WAV
samples* are BLOCKED -- the report says so instead of pretending.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import unicodedata
import wave
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.common.contract import validate_result  # noqa: E402
from src.voice import adapter  # noqa: E402

STATUS_PASS = "PASS"
STATUS_NOT_VERIFIED = "NOT VERIFIED"
STATUS_BLOCKED = "BLOCKED"

#: Recorded from GitHub API at round-1 time; the local checkout is a codeload
#: zip without .git, so this cannot be re-verified offline.
EXPECTED_COMMIT = "7865568109a5ffb13e84a23383cb873cf1c811e3"
EXPECTED_SOURCE = "https://github.com/66lenomee66/- (branch main, codeload zip)"

#: Files the frozen spec requires us to inspect.
REQUIRED_REPO_FILES = (
    "ANDROIDs_V2_README.md",
    "ANDROIDs_README.md",
    "androids_screen_v2.py",
    "voice_screen.py",
    "androids_screen.py",
    "requirements.txt",
)

#: Recommended delivery names for the 5 demo samples (data/ is git-ignored).
EXPECTED_SAMPLE_NAMES = tuple(f"sample_{i:02d}.wav" for i in range(1, 6))

#: Optional Androids Corpus location.  Precedence: ``--androids-repo`` CLI ->
#: ``$ANDROIDS_REPO`` environment variable -> repository-relative default.
#: Nothing is hard-coded to a specific machine or drive letter.
ENV_ANDROIDS_REPO = "ANDROIDS_REPO"
DEFAULT_ANDROIDS_REPO_RELATIVE = Path("data", "external", "androids_corpus")

ROWS: list[dict[str, str]] = []


def resolve_androids_repo(
    cli_value: str | None = None, environ: dict[str, str] | None = None
) -> tuple[Path, str]:
    """Resolve the Androids Corpus path and where it came from (never raises)."""
    env = os.environ if environ is None else environ
    if cli_value:
        return Path(cli_value).expanduser(), "--androids-repo"
    env_value = env.get(ENV_ANDROIDS_REPO)
    if env_value:
        return Path(env_value).expanduser(), f"${ENV_ANDROIDS_REPO}"
    return PROJECT_ROOT / DEFAULT_ANDROIDS_REPO_RELATIVE, "仓库相对默认路径"


def describe_training_data(androids_repo: Path, source: str) -> tuple[str, str]:
    """Describe the configured training-data directory without crashing.

    Returns ``(status, detail)`` for the "[代码] 训练数据" row.  A missing
    directory is reported clearly instead of probing a fixed drive letter.
    """
    fold_lists = androids_repo / "fold-lists.csv"
    audio_root = androids_repo / "Reading-Task" / "audio"
    if not androids_repo.is_dir():
        return STATUS_BLOCKED, (
            f"训练数据目录不存在（{source}）: {androids_repo}；"
            "可通过 --androids-repo 或环境变量 $ANDROIDS_REPO 指定（未找到，不中断检查）"
        )
    if not fold_lists.is_file():
        return STATUS_BLOCKED, (
            f"训练数据目录已配置（{source}）: {androids_repo}，但缺少 fold-lists.csv；"
            f"Reading-Task/audio 存在: {audio_root.is_dir()}"
        )
    return STATUS_PASS, (
        f"训练数据目录（{source}）: {androids_repo}；fold-lists.csv 存在: True；"
        f"Reading-Task/audio 存在: {audio_root.is_dir()}"
    )


def prefer_utf8_when_piped() -> None:
    """Capturing tools (pipes) decode UTF-8; keep an interactive console's own code page."""
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream is not None and hasattr(stream, "reconfigure") and not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass


# ---------------------------------------------------------------------------
# tiny reporting helpers
# ---------------------------------------------------------------------------
def _width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def _pad(text: str, width: int) -> str:
    return text + " " * max(0, width - _width(text))


def add(item: str, status: str, detail: str) -> None:
    ROWS.append({"item": item, "status": status, "detail": detail})


def _tail(text: str | None, lines: int = 4) -> str:
    if not text:
        return ""
    picked = [line.strip() for line in text.strip().splitlines() if line.strip()]
    return " | ".join(picked[-lines:])[:420]


def run(cmd: list[str], cwd: Path | None = None, timeout: int = 180) -> dict:
    environment = os.environ.copy()
    environment.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        completed = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            env=environment,
            timeout=timeout,
        )
        return {
            "code": completed.returncode,
            "stdout": completed.stdout or "",
            "stderr": completed.stderr or "",
        }
    except FileNotFoundError as exc:
        return {"code": -1, "stdout": "", "stderr": f"FileNotFoundError: {exc}"}
    except subprocess.TimeoutExpired:
        return {"code": -1, "stdout": "", "stderr": f"timeout after {timeout}s"}


# ---------------------------------------------------------------------------
# fixtures (clearly synthetic; NEVER demo samples)
# ---------------------------------------------------------------------------
SYNTHETIC_NOTE = "合成测试音频（非数据集、非演示样本，仅用于适配器错误路径自检）"


def write_synthetic_wav(path: Path, seconds: float, sample_rate: int = 16000) -> None:
    """Write a deterministic synthetic 16-bit PCM mono WAV fixture."""
    import math

    frame_count = int(seconds * sample_rate)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        frames = bytearray()
        for index in range(frame_count):
            t = index / sample_rate
            value = 0.28 * math.sin(2 * math.pi * 180 * t) + 0.12 * math.sin(
                2 * math.pi * 320 * t
            )
            frames += int(value * 32767).to_bytes(2, "little", signed=True)
        handle.writeframes(bytes(frames))


# ---------------------------------------------------------------------------
# sections
# ---------------------------------------------------------------------------
def check_code(
    check_repo: Path | None, androids_repo: Path, androids_source: str
) -> None:
    repo = adapter.find_repo_dir()
    if repo is None:
        add(
            "[代码] 组员 V2 目录",
            STATUS_BLOCKED,
            f"未找到（期望 {adapter.DEFAULT_REPO_RELATIVE} 或 $VOICE_REPO_DIR）",
        )
        return
    add("[代码] 组员 V2 目录", STATUS_PASS, str(repo))

    present = [name for name in REQUIRED_REPO_FILES if (repo / name).is_file()]
    missing = [name for name in REQUIRED_REPO_FILES if name not in present]
    if missing:
        add("[代码] 规范要求的文件", STATUS_BLOCKED, f"缺少: {', '.join(missing)}")
    else:
        sizes = ", ".join(f"{name}({ (repo / name).stat().st_size }B)" for name in REQUIRED_REPO_FILES)
        add("[代码] 规范要求的文件", STATUS_PASS, sizes)

    pkls = sorted(str(p.relative_to(repo)) for p in repo.glob("*.pkl"))
    add(
        "[代码] 仓库内模型文件 (*.pkl)",
        STATUS_PASS if pkls else STATUS_BLOCKED,
        ", ".join(pkls) if pkls else "0 个（仓库未随代码提供模型）",
    )
    add(
        "[代码] 来源与提交",
        STATUS_NOT_VERIFIED,
        f"{EXPECTED_SOURCE}; 记录提交 {EXPECTED_COMMIT[:12]}（GitHub API，本地 zip 无 .git 无法离线复核）",
    )

    # V2 requires both scripts in one directory.
    if (repo / "androids_screen_v2.py").is_file() and (repo / "voice_screen.py").is_file():
        add("[代码] V2 同目录要求", STATUS_PASS, "androids_screen_v2.py + voice_screen.py 同目录")
    else:
        add("[代码] V2 同目录要求", STATUS_BLOCKED, "缺少其中一个脚本")

    training_status, training_detail = describe_training_data(
        androids_repo, androids_source
    )
    add("[代码] 训练数据", training_status, training_detail)


def check_runtime(repo: Path | None) -> None:
    version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    add("[运行] Python 解释器", STATUS_PASS, f"Python {version} ({sys.executable})")

    missing = []
    versions = []
    for module_name in ("numpy", "scipy", "sklearn"):
        probe = run([sys.executable, "-c", f"import {module_name} as m; print(m.__version__)"])
        if probe["code"] == 0:
            versions.append(f"{module_name} {probe['stdout'].strip()}")
        else:
            missing.append(f"{module_name}: {_tail(probe['stderr'], 2)}")
    if missing:
        add("[运行] 第三方依赖可导入", STATUS_BLOCKED, "; ".join(missing))
    else:
        add("[运行] 第三方依赖可导入", STATUS_PASS, ", ".join(versions))

    if repo is None:
        add("[运行] py_compile", STATUS_NOT_VERIFIED, "组员目录缺失，无法编译检查")
        add("[运行] import androids_screen_v2", STATUS_NOT_VERIFIED, "组员目录缺失")
        add("[运行] CLI --help", STATUS_NOT_VERIFIED, "组员目录缺失")
        return

    compile_check = run(
        [sys.executable, "-m", "py_compile", "androids_screen_v2.py", "voice_screen.py"],
        cwd=repo,
    )
    add(
        "[运行] py_compile",
        STATUS_PASS if compile_check["code"] == 0 else STATUS_BLOCKED,
        "androids_screen_v2.py + voice_screen.py 编译通过"
        if compile_check["code"] == 0
        else _tail(compile_check["stderr"]),
    )

    import_check = run(
        [sys.executable, "-c", "import androids_screen_v2, voice_screen; print('IMPORT OK')"],
        cwd=repo,
    )
    add(
        "[运行] import androids_screen_v2",
        STATUS_PASS if import_check["code"] == 0 else STATUS_BLOCKED,
        import_check["stdout"].strip() or _tail(import_check["stderr"]),
    )

    help_check = run([sys.executable, "androids_screen_v2.py", "--help"], cwd=repo)
    ok = help_check["code"] == 0 and "predict" in help_check["stdout"]
    add(
        "[运行] CLI --help",
        STATUS_PASS if ok else STATUS_BLOCKED,
        "usage: androids_screen_v2.py {train,predict}" if ok else _tail(help_check["stderr"]),
    )


def check_model(repo: Path | None) -> None:
    model = adapter.find_model_path()
    if model is not None:
        add("[模型] 已训练模型文件", STATUS_PASS, str(model))
        return
    add(
        "[模型] 已训练模型文件",
        STATUS_BLOCKED,
        "未找到 models/voice/androids_model_v2.pkl（或 $VOICE_MODEL_PATH、组员目录内 *.pkl）",
    )

    if repo is None:
        add("[模型] 缺失模型时的 predict 行为", STATUS_NOT_VERIFIED, "组员目录缺失")
        return
    # Show the member CLI failing on a missing pickle (exact command + error).
    with tempfile.TemporaryDirectory(prefix="voice_check_") as tmp:
        fixture = Path(tmp) / "fixture_6s.wav"
        write_synthetic_wav(fixture, 6)
        probe = run(
            [
                sys.executable,
                "androids_screen_v2.py",
                "predict",
                str(PROJECT_ROOT / "models" / "voice" / "androids_model_v2.pkl"),
                str(fixture),
            ],
            cwd=repo,
        )
    add(
        "[模型] 缺失模型时的 predict 行为",
        STATUS_PASS if probe["code"] != 0 else STATUS_BLOCKED,
        f"exit={probe['code']}; {_tail(probe['stderr'], 2)}",
    )


def check_retraining(repo: Path | None) -> None:
    if repo is None:
        add("[训练] 本机重训可行性", STATUS_NOT_VERIFIED, "组员目录缺失")
        return
    with tempfile.TemporaryDirectory(prefix="voice_train_") as tmp:
        probe = run(
            [
                sys.executable,
                "androids_screen_v2.py",
                "train",
                str(repo),
                str(Path(tmp) / "attempt.pkl"),
            ],
            cwd=repo,
        )
    add(
        "[训练] 本机重训可行性",
        STATUS_BLOCKED,
        f"缺 Androids Corpus 数据，train 命令 exit={probe['code']}: {_tail(probe['stderr'], 2)}",
    )


def _demo_wavs() -> list[Path]:
    data_dir = adapter.default_voice_data_dir()
    if not data_dir.is_dir():
        return []
    return sorted(path for path in data_dir.rglob("*") if path.suffix.lower() == ".wav")


def check_samples() -> list[dict]:
    wavs = _demo_wavs()
    compliant = []
    compliant_names: set[str] = set()
    rejects = []
    for path in wavs:
        try:
            info = adapter.inspect_wav(path)
        except adapter.VoiceAdapterError as exc:
            rejects.append(f"{path.name}: {exc.code}")
            continue
        if info["is_16bit_pcm"] and info["meets_5s"]:
            compliant.append(f"{path.name} ({info['duration_s']}s)")
            compliant_names.add(path.name)
        else:
            rejects.append(f"{path.name}: 16bit={info['is_16bit_pcm']} 5s={info['meets_5s']}")
    if len(compliant) >= 5:
        add("[样本] 5 份合规 16-bit PCM WAV", STATUS_PASS, ", ".join(compliant))
    else:
        add(
            "[样本] 5 份合规 16-bit PCM WAV",
            STATUS_BLOCKED,
            f"找到 {len(compliant)}/5 份合规（目录 {adapter.default_voice_data_dir()}）"
            + (f"; 不合规: {'; '.join(rejects)}" if rejects else ""),
        )
    return [
        {
            "path": str(path),
            "name": path.name,
            "status": "ok" if path.name in compliant_names else "rejected",
        }
        for path in wavs
    ]


def check_prediction(repo: Path | None, wavs: list[dict]) -> None:
    model = adapter.find_model_path()
    if model is None:
        add(
            "[推理] 单 WAV 推理",
            STATUS_BLOCKED,
            f"模型缺失，未执行任何真实推理；演示 WAV {len(wavs)}/5 份",
        )
        return
    if not wavs:
        add("[推理] 单 WAV 推理", STATUS_BLOCKED, "无演示 WAV，无法执行")
        return

    outcomes = []
    ok_count = 0
    for record in wavs:
        result = adapter.predict_wav(record["path"])
        problems = validate_result(result)
        if result["status"] == "success" and not problems:
            ok_count += 1
            outcomes.append(f"{record['name']}: {result['predicted_label']}/{result['model_score']}")
        else:
            outcomes.append(
                f"{record['name']}: {result.get('error', {}).get('code', 'CONTRACT')}"
            )
    add(
        "[推理] 单 WAV 推理",
        STATUS_PASS if ok_count == len(wavs) else STATUS_BLOCKED,
        f"{ok_count}/{len(wavs)} 成功; " + ", ".join(outcomes),
    )


def check_adapter() -> None:
    # 1) Importable without heavy deps.
    probe_code = (
        "import sys; sys.path.insert(0, r'%s'); import src.voice.adapter;"
        "print('numpy' in sys.modules, 'scipy' in sys.modules, 'sklearn' in sys.modules)"
        % PROJECT_ROOT
    )
    probe = run([sys.executable, "-c", probe_code])
    if probe["code"] == 0:
        flags = probe["stdout"].split()
        heavy = [name for name, flag in zip(("numpy", "scipy", "sklearn"), flags) if flag == "True"]
        add(
            "[适配器] 无重型依赖可导入",
            STATUS_PASS if not heavy else STATUS_BLOCKED,
            "import src.voice.adapter 未加载 numpy/scipy/sklearn"
            if not heavy
            else f"意外加载: {', '.join(heavy)}",
        )
    else:
        add("[适配器] 无重型依赖可导入", STATUS_BLOCKED, _tail(probe["stderr"], 3))

    # 2) Failure paths, using clearly synthetic fixtures only.
    with tempfile.TemporaryDirectory(prefix="voice_adapter_") as tmp:
        tmp_dir = Path(tmp)
        ok_wav = tmp_dir / "fixture_6s.wav"
        short_wav = tmp_dir / "fixture_3s.wav"
        garbage = tmp_dir / "garbage.wav"
        write_synthetic_wav(ok_wav, 6)
        write_synthetic_wav(short_wav, 3)
        garbage.write_bytes(b"this is not a wav file")

        cases: list[tuple[str, Path, set[str], str]] = [
            (
                "[适配器] 模型缺失 -> MODEL_MISSING",
                ok_wav,
                {adapter.ERROR_MODEL_MISSING, adapter.ERROR_REPO_MISSING},
                "6s 合成夹具",
            ),
            ("[适配器] 音频过短 -> TOO_SHORT", short_wav, {adapter.ERROR_TOO_SHORT}, "3s 合成夹具"),
            ("[适配器] 非 WAV -> AUDIO_INVALID", garbage, {adapter.ERROR_AUDIO_INVALID}, "垃圾字节"),
            (
                "[适配器] 文件缺失 -> AUDIO_INVALID",
                tmp_dir / "missing.wav",
                {adapter.ERROR_AUDIO_INVALID},
                "不存在的路径",
            ),
        ]
        for item, path, expected, label in cases:
            result = adapter.predict_wav(path)
            code = (result.get("error") or {}).get("code")
            problems = validate_result(result)
            passed = (
                result["status"] == "failed"
                and code in expected
                and not problems
                and result["predicted_label"] is None
                and result["model_score"] is None
            )
            add(item, STATUS_PASS if passed else STATUS_BLOCKED, f"{label}: code={code}, 契约违规={problems or '无'}")

    add(
        "[适配器] 成功路径契约",
        STATUS_NOT_VERIFIED if adapter.find_model_path() is None else STATUS_PASS,
        "模型缺失，无法验证 success 分支（未伪造结果）",
    )
    add(
        "[适配器] 错误码集合",
        STATUS_PASS,
        ", ".join(adapter.readiness()["error_codes"]),
    )


def check_contract() -> None:
    with tempfile.TemporaryDirectory(prefix="voice_contract_") as tmp:
        garbage = Path(tmp) / "not.wav"
        garbage.write_bytes(b"broken")
        result = adapter.predict_wav(garbage, sample_id="contract-probe")
    problems = validate_result(result)
    add(
        "[契约] validate_result",
        STATUS_PASS if not problems else STATUS_BLOCKED,
        f"failed 分支字段完整（errors={problems or '无'}）；success 分支未验证",
    )


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def render(rows: list[dict[str, str]]) -> str:
    item_width = max([_width("检查项")] + [_width(row["item"]) for row in rows]) + 2
    status_width = max([_width("状态")] + [_width(row["status"]) for row in rows]) + 2
    lines = [
        _pad("检查项", item_width) + _pad("状态", status_width) + "证据 / 说明",
        "-" * (item_width + status_width + 60),
    ]
    for row in rows:
        lines.append(
            _pad(row["item"], item_width)
            + _pad(row["status"], status_width)
            + row["detail"]
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    prefer_utf8_when_piped()
    parser = argparse.ArgumentParser(description="Voice module round-1 readiness report.")
    parser.add_argument("--json", default=None, help="also write machine-readable report here")
    parser.add_argument(
        "--androids-repo",
        default=None,
        help=(
            "Androids Corpus 本地路径（含 fold-lists.csv 与 Reading-Task/audio）；"
            "也可通过环境变量 $ANDROIDS_REPO 指定；"
            "默认使用仓库相对路径 data/external/androids_corpus"
        ),
    )
    parser.add_argument(
        "--strict", action="store_true", help="exit 1 when any BLOCKED item exists"
    )
    args = parser.parse_args(argv)

    androids_repo, androids_source = resolve_androids_repo(args.androids_repo)
    repo = adapter.find_repo_dir()
    check_code(repo, androids_repo, androids_source)
    check_runtime(repo)
    check_model(repo)
    check_retraining(repo)
    samples = check_samples()
    check_prediction(repo, samples)
    check_adapter()
    check_contract()

    counts = {status: sum(1 for row in ROWS if row["status"] == status) for status in (STATUS_PASS, STATUS_NOT_VERIFIED, STATUS_BLOCKED)}
    overall = STATUS_BLOCKED if counts[STATUS_BLOCKED] else (
        STATUS_NOT_VERIFIED if counts[STATUS_NOT_VERIFIED] else STATUS_PASS
    )

    print("=" * 100)
    print("语音模块 Round 1 就绪报告（全部结论均来自本次实际执行）")
    print("=" * 100)
    print(render(ROWS))
    print("-" * 100)
    print(
        f"汇总: PASS={counts[STATUS_PASS]}  NOT VERIFIED={counts[STATUS_NOT_VERIFIED]}  "
        f"BLOCKED={counts[STATUS_BLOCKED]}  总体={overall}"
    )
    print()
    print("解除阻塞所需的交付（组员提供，放入 data/voice/ 与 models/voice/）:")
    print(
        "  1. models/voice/androids_model_v2.pkl  —— V2 train 生成的 pickle"
        "（keys: model/columns/report），不得入库、不得外发"
    )
    print(
        "  2. data/voice/sample_01.wav … sample_05.wav —— 16-bit PCM、单声道或立体声、"
        "≥5 秒、真实录音、独立留出受试者，学术非商业使用"
    )
    print("  3. data/voice/samples_manifest.csv —— 内部审计清单（受试者键、PT/HC、来源、许可），不要提交到公开仓库")
    print(
        "  或：原始 Androids Corpus 本地访问路径 + fold-lists.csv，使本机可复现训练"
    )
    print()
    print("样本到位后执行:")
    print("  python scripts/voice/predict.py data/voice/sample_01.wav")
    print("  python scripts/voice/check_round1.py")

    if args.json:
        payload = {
            "overall": overall,
            "counts": counts,
            "rows": ROWS,
            "samples": samples,
            "readiness": adapter.readiness(),
            "training_data_dir": str(androids_repo),
            "training_data_source": androids_source,
        }
        out_path = Path(args.json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[INFO] 机器可读报告已写入 {out_path}", file=sys.stderr)

    if args.strict and counts[STATUS_BLOCKED]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
