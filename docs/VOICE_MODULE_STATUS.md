# 语音模块（Task B）状态报告

- 版本：Round 4（真实接入完成；Round 1 历史记录保留在下方）
- 日期：2026-11-28
- 结论：**语音 V2 模型与 5 份真实 WAV 已接入；真实推理、前后端展示、PDF 与端到端验收通过。** 标签仅 PT/HC，不是 MDD 专项分类器，不是临床诊断工具。

## Round 4（当前）：V2 模型与真实样本已交付并接入

| 项目 | 实测值 |
|---|---|
| 模型文件 | `models/voice/androids_model_v2.pkl`（3,037 B，本地，Git 忽略） |
| SHA-256 | `2ce1b194b2fe0cbdd0fc6d3260961b9c6b78e04ce81cf5a405b3ecd8285d683c`（与交付值一致） |
| 文件结构 | `dict{model, columns, report}`；Pipeline = `SimpleImputer(add_indicator=True, strategy="median")` → `StandardScaler` → `LogisticRegression(C=0.1, class_weight="balanced", max_iter=2000, solver="lbfgs")` |
| 特征维度 | 21；`voice_screen.features()` 实测输出 `(21,)`、全部有限；模型 `columns=[0..20]` 与特征顺序一致 |
| 类别映射 | V2 训练代码：HC=0、PT=1；`predict_proba(...)[:, 1]` 为 P(PT)，分数 0–100，`≥50` 判 PT |
| 运行环境 | Python 3.14.7 / numpy 2.5.3 / sklearn 1.9.1（模型记录 1.9.0，仅 `InconsistentVersionWarning`，真实推理链路已实测） |
| 样本 | 5 份真实 WAV（16-bit PCM / 单声道 / 44.1 kHz，39.8–51.1 s）；公开名为「语音样本 01–05」 |
| 真实推理 | 5/5 成功；4/5 与内部标签一致（仅聚合披露，不指明样本与映射）；1 份样本有削波风险（约 0.078% 满幅），保留原始文件并显示警告 |
| 集成 | 后端 API、前端三页面、完整报告 PDF（3 页）、真实浏览器 E2E 全部通过 |
| 测试 | 后端 23 passed（含 5 份真实语音）；前端 20 passed + 1 skipped；PDF 逻辑 16 passed |
| 数据安全 | WAV / PKL / ZIP / 内部映射只保存在本地并通过 `.gitignore` 排除，未提交 GitHub |

公开文档不列出原始文件名、受试者编号与逐样本真实标签；映射仅保存在本地
`data/voice/internal_mapping.json`。前端只显示「语音样本 01–05」。

## Round 5 更新：特征贡献解释（additive，未改变预测）

- 新增 `src/analysis/voice_explainer.py`：按实际 `voice_screen.features()` 顺序为 21 维特征命名，并基于
  `SimpleImputer(median) → StandardScaler → LogisticRegression` 计算
  `贡献_i = 系数_i × z_i`；`Σ贡献 + 截距 = decision_function`（5/5 演示样本一致性误差为 0）。
- 该模型 `columns=[0..20]` 全选、训练时没有缺失指示特征（`SimpleImputer.indicator_.features_` 为空）；
  若未来出现缺失特征，解释器会将新增指示特征单独列出，不把它们误当作原始 21 维特征。
- 语音结果新增 `explanation` 字段（原始值、训练集均值/尺度、z、贡献、top 正/负向特征）；
  分类标签、0–100 分数、阈值（≥50 判 PT）与原有 API 字段均未改变。
- 特征贡献只说明模型如何加权统计量，不是医学机制、不是临床证据；训练集相对偏离（z）也不是临床异常判断。
- 详细 21 维特征表与五份样本解释结果见 `docs/ROUND5_INTERPRETABILITY_REPORT.md`。

## 历史：Round 1 状态（当时资源未交付）

- 版本：Round 1（研究演示原型）
- 日期：2026-11-28
- 负责人：voice-engineer（仅负责语音模块）
- 当时结论：**代码可在本机导入与运行；已训练模型文件缺失、5 份演示 WAV 缺失 → 单 WAV 真实预测 BLOCKED。全过程未伪造任何预测、分数或音频。**（该状态已被 Round 4 取代）

> 本文件所有 PASS 均对应本轮实际执行的命令；未执行或无法证实的条目明确标为 NOT VERIFIED。
> 本模块标签仅为 **PT / HC**（Androids 混合患者组 vs 健康对照），不是单相 MDD 分类器，不是临床诊断工具。

## 1. 代码来源与获取方式

| 项目 | 值 |
|---|---|
| 组员仓库 | https://github.com/66lenomee66/- |
| 分支 | `main` |
| 提交 | `7865568109a5ffb13e84a23383cb873cf1c811e3`（2026-11-26T13:33:20Z，"Add V2 quality checks and evaluation report"） |
| 提交来源 | GitHub API `GET /repos/66lenomee66/-/commits?per_page=1`（本轮执行） |
| 获取方式 | `git clone` 失败（网络），改用 codeload 分支 zip 下载并解压 |
| zip SHA-256 | `E9A8BBE501AC7DED7DAEDC84E5EA0FCA715AADD7F277A72649E62CFAB38B5A1C`（10,679 字节） |
| 本地只读副本 | `..\_external\androids_v2`（位于项目仓库之外，未修改、未提交、未复制进 git） |

`git clone` 实际错误：

```text
fatal: unable to access 'https://github.com/66lenomee66/-.git/': Failed to connect to github.com:443 after 21062 ms: Could not connect to server
```

说明：本地副本来自 zip 快照，没有 `.git`，因此提交号只能由 GitHub API 记录，**无法在本机离线复核**（NOT VERIFIED）。zip 内容与 API 记录的提交时间一致。

## 2. 仓库实际内容（已逐文件检查）

| 文件 | 大小 | 作用 |
|---|---|---|
| `ANDROIDs_V2_README.md` | 1,551 B | V2 说明、训练/预测命令、第五折指标 |
| `ANDROIDs_README.md` | 1,308 B | V1 说明、数据与依赖 |
| `androids_screen_v2.py` | 6,546 B | **V2 入口**：`train` / `predict` 子命令 |
| `voice_screen.py` | 6,650 B | 被 V2 import 的特征提取 `features()`；另有独立 v1 CLI |
| `androids_screen.py` | 4,145 B | V1 入口（旧模型格式，`test_metrics`） |
| `requirements.txt` | 42 B | `numpy>=1.24` / `scipy>=1.10` / `scikit-learn>=1.3` |
| `.gitignore` | 42 B | 忽略 `*.pkl` `*.wav` `*.m4a` `*.csv` |

仓库内 **没有**：模型 `.pkl`、任何 `.wav`、原始 Androids 数据、`fold-lists.csv`。

## 3. 入口点、CLI、产物路径、标签与分数语义

### 3.1 入口点

- V2 要求 `androids_screen_v2.py` 与 `voice_screen.py` **在同一目录**（后者被 `from voice_screen import features` 导入）。
- 唯一需要调用的入口：`androids_screen_v2.py`。

### 3.2 CLI（实测 `--help` 通过）

```text
python androids_screen_v2.py train  "<dataset_dir>" "<model_path>" [--report <逐样本测试CSV>]
python androids_screen_v2.py predict "<model_path>" "<录音文件.wav>"
```

| 子命令 | 位置参数 | 可选参数 | 行为 |
|---|---|---|---|
| `train` | `dataset_dir`, `model_path` | `--report` | 读取 `fold-lists.csv` + `Reading-Task/audio/{HC,PT}/*.wav`，在官方第 1–4 折内选特征组与 `C`，训练后在官方第 5 折评估并写出 pickle |
| `predict` | `model_path`, `wav` | 无 | 加载 pickle → 质量检查 → 特征 → `predict_proba` → 打印 JSON |

### 3.3 训练数据期望结构（代码隐含契约）

```text
<dataset_dir>/
  fold-lists.csv                    # 官方五折；训练要求恰好 112 条录音、第 5 折含两类
  Reading-Task/audio/HC/*.wav       # 健康对照，label=0
  Reading-Task/audio/PT/*.wav       # 混合患者组，label=1
```

`train` 中的硬校验：`len(records) != 112` 或第 5 折类别不足 2 类即报错 `数据数量或官方第五折类别不符合预期`。

### 3.4 模型产物路径与格式

| 项目 | 值 |
|---|---|
| 本项目约定路径 | `models/voice/androids_model_v2.pkl`（`models/` 已被 gitignore） |
| 覆盖方式 | 环境变量 `VOICE_MODEL_PATH`，或 `predict_wav(..., model_path=...)` |
| pickle 结构 | `{"model": sklearn Pipeline, "columns": np.ndarray[int], "report": dict}` |
| 加载方式 | `pickle.load`（代码注释要求只加载可信来源文件） |

### 3.5 标签与分数语义

| 项目 | 值 |
|---|---|
| 标签空间 | `HC`（0）/ `PT`（1） |
| 分数 | 成员代码 `patient_group_score_0_100` = `100 × P(PT)`，未校准 |
| 判类阈值 | `score >= 50` → `PT`，否则 `HC`（与成员 `report` 的 `>=0.5` 一致） |
| 语义边界 | 研究用模型分数，**不是患病概率**；PT 组含多种抑郁相关诊断（含双相抑郁期），不能称单相 MDD |
| 指标口径 | V2 README 报告第 5 折 AUC 0.848 / 平衡准确率 0.829 / 灵敏度 0.857 / 特异度 0.800（TN=12, FP=3, FN=1, TP=6）；该折已被原作者查看，仅探索性比较，**不是本项目新实验结果** |

### 3.6 特征向量（实测）

在 6 秒合成夹具（仅测试用）上调用成员 `voice_screen.features()`，返回 **21 维**特征：`[时长, 有声比例, RMS 中位数, RMS 标准差, 基频中位数, 基频标准差, 停顿频率, 平均停顿时长, 停顿总占比] + 12 维 MFCC 统计`。`train` 保存的 `columns` 是这 21 维中的索引子集。
（注：`androids_screen_v2.py predict` 对 `features()` 输出按 `columns` 取列，故适配器直接调用其 CLI，不在本地复算或改写特征。）

### 3.7 输入要求（代码实际执行）

- 16-bit PCM WAV（`getsampwidth() != 2` → `仅支持 16-bit PCM WAV`）。
- 采样率任意，`features()` 会重采样到 16 kHz。
- 时长 ≥ **5 秒**（V2 `quality()` 拒绝更短录音）。
- RMS < 0.005 时拒绝评分（`录音音量过低，已拒绝评分`）；峰值 > 0.99 给出削波警告（不拒绝）。

## 4. 本机可运行性（实际执行）

| 检查 | 命令（摘要） | 实际结果 | 状态 |
|---|---|---|---|
| Python | `python -c "import sys; print(sys.version)"` | `3.14.7 (tags/v3.14.7:823f032, Aug 5 2026)` | PASS |
| 依赖安装（真装） | `python -m pip install -r requirements.txt` | 全部 `Requirement already satisfied`：numpy 2.5.3、scipy 1.18.1、scikit-learn 1.9.1、joblib 1.6.0、narwhals 2.29.0、threadpoolctl 3.8.0；EXIT=0 | PASS |
| Python 3.14 兼容性 | 同上 | **兼容**；三项依赖均为当前解释器已装版本，无 wheel 缺失、无编译失败 | PASS |
| 语法编译 | `python -m py_compile androids_screen_v2.py voice_screen.py androids_screen.py` | EXIT=0 | PASS |
| 模块导入 | `python -c "import androids_screen_v2, voice_screen"` | `IMPORT OK`，sklearn 1.9.1 | PASS |
| CLI | `python androids_screen_v2.py --help` | `usage: androids_screen_v2.py [-h] {train,predict} ...`，EXIT=0 | PASS |
| 成员 `quality()` / `features()` 可执行 | 对 6 秒合成夹具调用 | `{'duration_s': 6.0, 'rms': 0.2154, 'peak': 0.3992, 'warnings': []}`；`n_features=21`，无 NaN | PASS |
| 缺模型时 `predict` 行为 | `python androids_screen_v2.py predict <不存在的模型> <wav>` | `FileNotFoundError: [Errno 2] No such file or directory: '...androids_model_v2.pkl'`，EXIT=1 | PASS（错误可预期） |
| 缺数据时 `train` 行为 | `python androids_screen_v2.py train <repo_dir> <tmp>/attempt.pkl` | `FileNotFoundError: [Errno 2] No such file or directory: '...\fold-lists.csv'`，EXIT=1 | BLOCKED（无训练数据） |

> 没有在全新虚拟环境中从零安装依赖（本机已有可用版本，未重复下载），该项为 **NOT VERIFIED**。本机 `pip install` 未出现任何 Python 3.14 不兼容 wheel 错误。

## 5. 训练数据与模型产物排查（全机搜索，实际执行）

| 搜索 | 命令（通用变量，不含本机盘符） | 结果 |
|---|---|---|
| 项目内模型 | `Get-ChildItem $PROJECT_ROOT -Recurse -Include *.pkl,*.pickle,*.joblib` | 0 个 |
| 项目内录音 | `Get-ChildItem $PROJECT_ROOT -Recurse -Include *.wav` | 0 个 |
| 用户目录 / 数据盘 Androids 目录 | 在 `$HOME` 等用户可访问目录做只读目录搜索（`-Filter "*Androids*"`） | 仅本轮创建的只读副本 `_external\androids_v2*` |
| `fold-lists.csv` | 同上路径搜索（`-Filter "fold-lists.csv"`） | 0 个 |
| `Reading-Task` 目录 | 同上路径搜索（`-Filter "Reading-Task"`） | 0 个 |
| 上游 README 示例数据盘 | 上游仓库示例路径指向某个本地数据盘 | 本机不存在该示例盘；不影响结论（上游仓库未随代码提供训练数据） |
| 机器上其它 WAV | 用户文档目录下仅有 6 个**与本项目无关**的竞赛音频（非 Androids 数据集） | **不可使用**（不可用其它数据集冒充 Androids 样本） |

结论：**本机既没有已训练模型，也没有可复现训练所需的 Androids Corpus 与 `fold-lists.csv`；本机重训 BLOCKED。**

## 6. 单 WAV 真实预测：BLOCKED（未伪造）

- 状态：**BLOCKED**，原因是模型文件缺失（无 Androids V2 pickle），且无训练数据可现场重训。
- 未执行任何真实模型推理；未用其它模型替代；未生成或合成演示音频当作数据集样本。
- 已通过适配器与 CLI 验证：在合法 16-bit PCM 6 秒 WAV 上，当前唯一结果就是 `MODEL_MISSING`，契约字段完整、无伪造分数。

实际命令与输出（合成夹具仅为测试文件，非演示样本）：

```text
python scripts/voice/predict.py <tmp>/fixture_6s.wav --sample-id probe-B
exit=2
"code": "MODEL_MISSING",
"message": "未找到已训练的 Androids V2 模型文件（期望 models/voice/androids_model_v2.pkl，可用环境变量 VOICE_MODEL_PATH 指定）。组员未交付模型，单 WAV 推理被阻塞。"
```

## 7. 适配层（本轮主要可控交付）

| 文件 | 作用 |
|---|---|
| `src/voice/adapter.py` | `predict_wav(path) -> dict`：调用组员 V2 代码并返回统一契约结果 |
| `scripts/voice/predict.py` | 单 WAV → JSON 的可执行 CLI（成功 exit 0，失败 exit 2，用法错误 exit 3） |
| `scripts/voice/check_round1.py` | 打印本报告的机器实际检查结果（`--json` 可输出机器可读版） |

适配器设计要点：

1. **不重写算法**：推理通过 `subprocess` 调用组员自己的
   `python androids_screen_v2.py predict <model.pkl> <wav>`，分数由其原代码产生；适配器只做结果转换、可视化与错误分类。
2. `predict_wav(path)` 返回 `voice_result(...)` 或 `failed_result(...)`，字段由 `src/common/contract.py` 校验。
3. 错误码：`MODEL_MISSING` / `REPO_MISSING` / `DEP_MISSING` / `AUDIO_INVALID` / `TOO_SHORT` / `QUALITY_REJECTED` / `PREDICT_FAILED`。
4. **惰性导入**：`import src.voice.adapter` 不会加载 numpy / scipy / scikit-learn（已实测三者均未进入 `sys.modules`）；`numpy` 仅在生成波形/频谱时导入。
5. 可视化：波形（min/max 包络）与频谱（短时 FFT 功率 dB 网格）由**同一 WAV** 计算；报告注明“仅用于展示，不是模型特征解释”。
6. 标签由分数阈值 50 决定（`PT`/`HC`），分数原样输出（0–100），并附 `score_orientation` 与阈值，便于审计。
7. 路径可配置：`VOICE_REPO_DIR`（默认 `..\_external\androids_v2`）、`VOICE_MODEL_PATH`（默认 `models/voice/androids_model_v2.pkl`），代码内不硬编码个人目录。

已实测的适配器行为：

| 场景 | 结果 |
|---|---|
| 组员目录存在、模型缺失、6 秒合法 WAV | `failed` / `MODEL_MISSING`，契约校验无违规 |
| 3 秒合法 WAV | `failed` / `TOO_SHORT`（先于模型检查，明确提示时长不足） |
| 非 RIFF 垃圾文件 | `failed` / `AUDIO_INVALID` |
| 不存在的路径 | `failed` / `AUDIO_INVALID` |
| 成功路径（真实分数） | **NOT VERIFIED**（无模型，未伪造） |
| 契约 success 分支校验 | **NOT VERIFIED**（同上） |

## 8. 5 份演示 WAV 状态与交付清单

- 当前 `data/voice/` 为空：**0 / 5**，BLOCKED。
- 项目内与全机均无合规 Androids 录音；不用无关音频替代。
- 交付后运行 `python scripts/voice/check_round1.py` 应转为 PASS（合规计数 ≥5、单 WAV 推理全部成功）。

### 8.1 组员需交付的文件（放到本项目本地目录，均不进 git）

| 文件 | 内容 | 是否入库 |
|---|---|---|
| `models/voice/androids_model_v2.pkl` | `androids_screen_v2.py train` 生成的 pickle（keys: `model`/`columns`/`report`） | **禁止入库**（`.gitignore` 已忽略 `models/`、`*.pkl`） |
| `data/voice/sample_01.wav` … `sample_05.wav` | 5 份真实录音 | **禁止入库**（`data/`、`*.wav` 已忽略） |
| `data/voice/samples_manifest.csv` | 内部审计清单（见下） | **禁止入库**（`*.csv` 训练/清单不提交；仅本地审计） |

### 8.2 WAV 格式与来源要求

| 要求 | 说明 |
|---|---|
| 编码 | **16-bit PCM WAV**（`getsampwidth()==2`；8-bit/24-bit/float/mp3 均会被拒绝） |
| 声道/采样率 | 单声道或立体声均可；采样率任意（代码内部重采样到 16 kHz） |
| 时长 | **≥ 5 秒**（V2 硬性门槛，建议 10–60 秒） |
| 音量 | RMS ≥ 0.005，避免静音/过低音量；避免削波（峰值 ≤ 0.99） |
| 内容 | 真实受试者录音，不是合成音频；建议为独立留出受试者（不参与训练） |
| 数量 | 5 份，建议覆盖两类标签（PT/HC 实际可用情况如实记录） |
| 命名 | `sample_01.wav` … `sample_05.wav` |
| 来源 | Androids Corpus 意大利语朗读任务录音 |
| 许可 | **仅限学术非商业使用，不得再分发**；不得上传公开 GitHub、不得发送给外部模型/云服务 |
| 隐私 | 不含姓名、病历号等身份信息；内部清单用受试者键，不用真实身份 |

### 8.3 `samples_manifest.csv` 建议字段（本地审计用）

`sample_file,subject_key,label(PT/HC),source_dataset,license,held_out,duration_s,notes`

5 份样本的真实标签与来源必须如实填写，供验收追溯；前端只显示“语音样本 01–05”，不提前显示标签。

### 8.4 替代交付方式

若模型文件无法交付，请提供：原始 Androids Corpus 的**本地访问路径** + `fold-lists.csv` + 准确的训练命令。届时可运行
`python androids_screen_v2.py train "<dataset_dir>" models/voice/androids_model_v2.pkl` 复现训练（本机当前无法训练，缺数据）。

## 9. 状态总表

| # | 检查项 | 状态 | 证据/说明 |
|---|---|---|---|
| 1 | 组员仓库可获取 | PASS | codeload zip，SHA-256 已记录，提交号来自 GitHub API |
| 2 | 规范要求文件齐全 | PASS | 6 个文件 + .gitignore，大小已核对 |
| 3 | 代码入口/CLI 可用 | PASS | `--help`、`py_compile`、import 全部通过 |
| 4 | Python 3.14.7 兼容 | PASS | `pip install -r requirements.txt` EXIT=0，依赖全部已满足 |
| 5 | 第三方依赖可导入 | PASS | numpy 2.5.3 / scipy 1.18.1 / sklearn 1.9.1 |
| 6 | 成员 DSP 代码可执行 | PASS | `quality()`/`features()` 在合成夹具上正常运行（非预测） |
| 7 | 已训练模型文件存在 | **BLOCKED** | 仓库/项目/全机均无 `.pkl` |
| 8 | 训练数据存在 / 本机可重训 | **BLOCKED** | 无 `fold-lists.csv`/`Reading-Task`，F 盘不存在 |
| 9 | 单 WAV 真实预测 | **BLOCKED** | 模型缺失；适配器仅能返回 `MODEL_MISSING` |
| 10 | 5 份演示 WAV | **BLOCKED** | 0/5，data/voice 为空 |
| 11 | 适配器实现与契约失败分支 | PASS | 4 类错误路径均通过 `validate_result` |
| 12 | 适配器成功分支契约 | NOT VERIFIED | 无模型，未伪造 |
| 13 | 波形/频谱数据生成 | PASS | 合成夹具：波形 320 点、频谱 40×64 |
| 14 | 提交号离线复核 | NOT VERIFIED | 本地为 zip 快照，无 `.git` |
| 15 | 模型 pickle 跨版本兼容性 | NOT VERIFIED | 无模型文件可加载测试 |
| 16 | 全新环境从零安装依赖 | NOT VERIFIED | 本机依赖已满足，未重复下载 |

## 10. 复现命令

```powershell
# 0) 只读源码（项目仓库之外）
#    git clone 失败后使用 codeload zip；解压为 ..\_external\androids_v2

# 1) 依赖与可运行性
python -m pip install -r ..\_external\androids_v2\requirements.txt
python -m py_compile ..\_external\androids_v2\androids_screen_v2.py ..\_external\androids_v2\voice_screen.py
python -c "import sys; sys.path.insert(0, r'..\_external\androids_v2'); import androids_screen_v2, voice_screen; print('IMPORT OK')"
python ..\_external\androids_v2\androids_screen_v2.py --help

# 2) 就绪报告（本项目）
python scripts\voice\check_round1.py
python scripts\voice\check_round1.py --json reports\generated\voice_check_round1.json

# 3) 单 WAV 预测（模型与样本到位后）
python scripts\voice\predict.py data\voice\sample_01.wav
python scripts\voice\predict.py data\voice\sample_02.wav --out reports\generated\voice_sample_02.json
```

## 11. 边界声明

- 语音模型是 Androids 意大利语朗读任务上 **PT vs HC** 的研究原型，不是单相 MDD、不是临床筛查或诊断工具；意大利语结果不能推广到中文。
- 0–100 分是未校准模型输出，不是患病概率；与 EEG 模块分数不可比较、不可融合。
- V2 README 的第五折指标为原作者历史结果，已被查看，仅探索性参考，不是本项目实测指标。
- 原始录音、模型文件、演示 WAV 均不得进入公开仓库或转发外部服务（Androids 学术非商业、不得再分发）。
- 本报告不含任何受试者身份信息。
