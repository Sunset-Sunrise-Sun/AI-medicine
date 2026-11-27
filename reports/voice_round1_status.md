# 语音模块 Round 1 汇总（Task B）

- 日期：2026-11-28
- 负责人：voice-engineer
- 范围：仅语音模块；未触碰 EEG 代码/数据/文档/报告
- 结论：**代码可在本机运行（依赖/导入/CLI 均 PASS），但已训练模型与 5 份演示 WAV 均未交付 → 单 WAV 真实预测 BLOCKED。未伪造任何预测、分数或音频。**

## 1. 状态板

| 交付/检查 | 状态 | 依据 |
|---|---|---|
| 组员代码获取（只读） | PASS | codeload zip，SHA-256 记录，提交号经 GitHub API 确认 |
| 规范要求文件检查 | PASS | 6 个文件 + `.gitignore`，逐文件大小核对 |
| Python 3.14.7 兼容 + 依赖 | PASS | `pip install -r requirements.txt` EXIT=0，全部已满足 |
| 代码导入 / 编译 / CLI | PASS | `import`、`py_compile`、`--help` 全部 EXIT=0 |
| 成员特征/质量函数可执行 | PASS | `features()` 返回 21 维、`quality()` 返回质量字典（合成夹具） |
| 已训练模型文件 | **BLOCKED** | 仓库/项目/全机搜索均无 `.pkl` |
| 训练数据 / 本机重训 | **BLOCKED** | 无 `fold-lists.csv`、无 `Reading-Task`，F 盘不存在 |
| 单 WAV 真实预测 | **BLOCKED** | 模型缺失；未执行真实推理，未用其它模型替代 |
| 5 份演示 WAV | **BLOCKED** | 0 / 5，`data/voice/` 为空 |
| 适配层 + CLI + 校验脚本 | PASS | `src/voice/adapter.py`、`scripts/voice/predict.py`、`scripts/voice/check_round1.py` |
| 适配器失败分支契约 | PASS | 4 类错误码均通过 `validate_result` |
| 适配器成功分支契约 | NOT VERIFIED | 无模型，未伪造结果 |
| 波形/频谱数据 | PASS | 合成夹具：波形 320 点、频谱 40×64 网格 |
| 提交号离线复核 | NOT VERIFIED | 本地 zip 快照无 `.git` |

## 2. 关键事实

- 仓库：https://github.com/66lenomee66/- ，分支 `main`
- 提交：`7865568109a5ffb13e84a23383cb873cf1c811e3`（2026-11-26T13:33:20Z，"Add V2 quality checks and evaluation report"）
- 获取方式：`git clone` 失败（网络），改用 `https://codeload.github.com/66lenomee66/-/zip/refs/heads/main`（10,679 B，SHA-256 `E9A8BBE501AC7DED7DAEDC84E5EA0FCA715AADD7F277A72649E62CFAB38B5A1C`）
- 只读副本位置（项目仓库之外）：`..\_external\androids_v2`
- V2 入口：`androids_screen_v2.py`（需与 `voice_screen.py` 同目录）
  - `train <dataset_dir> <model_path> [--report <csv>]`
  - `predict <model_path> <wav>`
- 模型格式：pickle `{"model", "columns", "report"}`；本项目约定路径 `models/voice/androids_model_v2.pkl`
- 标签：`HC`=0 / `PT`=1；分数 `patient_group_score_0_100 = 100×P(PT)`，阈值 50 → `PT`
- 输入：16-bit PCM WAV，≥5 秒，RMS ≥ 0.005；特征 21 维，内部重采样 16 kHz
- 仓库/项目内均无：模型 `.pkl`、`.wav`、原始 Androids 数据、`fold-lists.csv`

## 3. 实际执行的命令与真实结果

```powershell
# 源码（在 ..\_external 下执行）
git clone https://github.com/66lenomee66/-.git androids_v2
# → fatal: unable to access 'https://github.com/66lenomee66/-.git/':
#   Failed to connect to github.com:443 after 21062 ms: Could not connect to server
Invoke-WebRequest -Uri "https://codeload.github.com/66lenomee66/-/zip/refs/heads/main" -OutFile androids_main.zip -TimeoutSec 120
Expand-Archive -Path androids_main.zip -DestinationPath .\androids_v2_extract -Force

# 依赖（在组员代码目录执行）
python -m pip install -r requirements.txt
# → numpy 2.5.3, scipy 1.18.1, scikit-learn 1.9.1 等全部 "Requirement already satisfied"; EXIT=0

# 可运行性
python -m py_compile androids_screen_v2.py voice_screen.py androids_screen.py        # EXIT=0
python -c "import androids_screen_v2, voice_screen; print('IMPORT OK')"               # IMPORT OK
python androids_screen_v2.py --help                                                   # usage: ... {train,predict}; EXIT=0

# 缺失模型 / 缺失数据时的真实报错
python androids_screen_v2.py predict no_such_model.pkl no_such.wav
# → FileNotFoundError: [Errno 2] No such file or directory: 'no_such_model.pkl'; EXIT=1
python androids_screen_v2.py train <repo_dir> <tmp>\attempt.pkl
# → FileNotFoundError: [Errno 2] No such file or directory: '<repo_dir>\fold-lists.csv'; EXIT=1

# 成员 DSP 代码可执行性（6 秒合成夹具，仅测试，不是演示样本、不参与预测）
python -c "import androids_screen_v2 as v2, voice_screen; q=v2.quality(p); f=voice_screen.features(p); ..."
# → quality={'duration_s': 6.0, 'rms': 0.2154, 'peak': 0.3992, 'warnings': []}
# → n_features=21, feature0_duration=6.0, nonfinite=0

# 模型/数据/录音全机排查
Get-ChildItem D:\医+AI -Recurse -Include *.pkl,*.pickle,*.joblib       # 0
Get-ChildItem D:\医+AI -Recurse -Include *.wav                          # 0
Get-ChildItem D:\ -Directory -Recurse -Filter "*Androids*" -Depth 5     # 仅本轮 _external 副本
Get-ChildItem D:\ -File -Recurse -Filter "fold-lists.csv" -Depth 6      # 0
Get-ChildItem D:\ -Directory -Recurse -Filter "Reading-Task" -Depth 6   # 0
Test-Path F:\                                                           # False
```

适配器与脚本（本项目根目录执行）：

```powershell
python -m py_compile src\voice\adapter.py scripts\voice\predict.py scripts\voice\check_round1.py   # EXIT=0
python -c "import sys; sys.path.insert(0, r'<项目根>'); import src.voice.adapter"
# → numpy/scipy/sklearn 均未加载：False False False
python scripts\voice\check_round1.py --json reports\generated\voice_check_round1.json
# → PASS=16  NOT VERIFIED=2  BLOCKED=6  总体=BLOCKED；EXIT=0
python scripts\voice\predict.py <tmp>\fixture_6s.wav --sample-id probe-B
# → exit=2; "code": "MODEL_MISSING"（契约字段完整）
python scripts\voice\predict.py <tmp>\garbage.wav
# → exit=2; "code": "AUDIO_INVALID"（file does not start with RIFF id）
python scripts\voice\predict.py data\voice\sample_01.wav
# → exit=3; [ERROR] WAV 文件不存在（样本未交付）
```

## 4. 适配层做了什么

- `src/voice/adapter.py`：`predict_wav(path) -> dict`
  - 通过 `subprocess` 调用组员自己的 `androids_screen_v2.py predict`，**不改写**其特征/训练/推理逻辑；
  - 输出统一契约：`status`、`predicted_label`(`PT`/`HC`)、`model_score`(0–100)、`quality`、`visualization`（波形+频谱，由同一 WAV 计算）、`source_note`；
  - 失败统一 `failed_result`：`MODEL_MISSING` / `REPO_MISSING` / `DEP_MISSING` / `AUDIO_INVALID` / `TOO_SHORT` / `QUALITY_REJECTED` / `PREDICT_FAILED`；
  - 惰性导入，`import src.voice.adapter` 不引入 numpy/scipy/sklearn；
  - 路径可配置：`VOICE_REPO_DIR`、`VOICE_MODEL_PATH`。
- `scripts/voice/predict.py`：单 WAV → JSON（成功 exit 0 / 失败 exit 2 / 用法错误 exit 3）。
- `scripts/voice/check_round1.py`：机器实际检查的就绪报告（`--json` 输出机器可读结果，`--strict` 有 BLOCKED 时 exit 1）。

## 5. 缺失资源与责任（需语音同学提供）

| 缺失项 | 影响 | 提供方式 |
|---|---|---|
| `models/voice/androids_model_v2.pkl` | 无法真实推理（当前最大阻塞） | 组员提供 pickle；**不得入库**，仅本地 `models/voice/` |
| `data/voice/sample_01.wav` … `sample_05.wav` | 演示无真实样本 | 组员提供 5 份真实 16-bit PCM、≥5 秒录音；**不得入库** |
| `data/voice/samples_manifest.csv` | 无内部审计清单 | 组员提供受试者键/PT-HC/来源/许可字段；仅本地 |
| 原始 Androids Corpus + `fold-lists.csv` | 本机无法重训 | 或提供本地数据路径与训练说明 |

交付清单细节（格式、时长、音量、许可、命名、目录）见 `docs/VOICE_MODULE_STATUS.md` 第 8 节。

## 6. 未验证 / 未执行（如实声明）

- 真实模型推理与 success 分支契约：**未执行**（无模型，拒绝伪造）。
- 提交号离线复核：本地为 zip 快照，无 `.git`，仅 GitHub API 记录。
- 模型 pickle 与本机 sklearn 1.9.1 的跨版本加载兼容性：无模型文件可测。
- 全新虚拟环境从零安装依赖：本机依赖已满足，未重复下载。
- 5 份演示 WAV 的标签/来源真实性：样本未交付，无法核验。

## 7. 本轮新增文件

- `src/voice/adapter.py`
- `scripts/voice/predict.py`
- `scripts/voice/check_round1.py`
- `docs/VOICE_MODULE_STATUS.md`
- `reports/voice_round1_status.md`
- `reports/generated/voice_check_round1.json`（机器可读检查结果，已 gitignore）

未修改：`src/common/contract.py`、`src/eeg/**`、`data/eeg/**`、`models/eeg/**`、EEG 相关文档/报告。未执行 `git commit`。

## 8. Round 1 判定

语音模块**代码侧就绪**（依赖、导入、CLI、特征/质量函数、适配层与错误处理均已实测通过），**数据/模型侧未就绪**：模型文件与 5 份演示 WAV 是唯一阻塞项，需组员交付后方可完成“真实单 WAV 推理 + 5 样本逐一可运行”的验收项。在此之前，任何语音预测结果都不得展示。
