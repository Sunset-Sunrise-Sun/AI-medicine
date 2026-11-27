# Round 1 — 数据与模型真实运行 实施报告

- 版本：Round 1（第一轮正式开发）
- 日期：2026-11-28
- 分支：`feat/round1-data-model`
- 结论：**PARTIAL PASS** —— EEG 全链路真实跑通；语音模块代码/适配完成但模型与样本未交付，单 WAV 真实预测 BLOCKED。
- 独立审查：`reports/audit/round1_independent_audit.md`（由独立审查员在未参与实现的前提下复算）。**该目录含受试者级 ID，已加入 `.gitignore`，仅本地保留，不进入公开仓库。**

> 本报告所有数字均来自本地实际执行输出；未执行、无法验证的项目明确标记 NOT VERIFIED。没有使用任何硬编码预测、静态图片或虚构指标。患者 Word 脑电报告（`脑电图.zip` 529 份、`健康对照.rar`）全程未解压、未使用、未上传。

---

## 1. 本轮完成情况

| 任务 | 状态 | 说明 |
|---|---|---|
| A. EEG 数据获取 | PASS | NEMAR nm000114 v1.0.0 闭眼静息态 58 份 EDF 真实下载并校验 |
| A. 数据整理与质量检查 | PASS | 去重（2 组完全重复文件）、通道核对、伪迹剔除、质量清单 |
| A. 特征提取 | PASS | 19 导 × Delta/Theta/Alpha/Beta 相对功率 = 76 维 |
| A. Logistic Regression 训练 | PASS | 受试者级划分 42/14，真实训练与测试 |
| A. 真实实验指标与混淆矩阵 | PASS | Acc 0.714，BAcc 0.714，Sens 0.857，Spec 0.571，AUC 0.837 |
| A. 技术元数据偏差审查 | PASS | 元数据基线 BAcc 0.929 > EEG 模型 0.714（混杂确凿） |
| A. 5 份 EEG 演示样本 | PASS | 5 名不同测试受试者，3/5 预测正确，错误如实保留 |
| A. 单样本真实预测脚本 | PASS | `scripts/eeg/predict_one.py` |
| B. 语音代码运行检查 | PASS | 依赖满足、import/编译/CLI 通过 |
| B. 语音模型文件确认 | BLOCKED | 仓库与本机均无 `.pkl` 模型 |
| B. 单 WAV 真实预测 | BLOCKED | 无模型，`FileNotFoundError`；未替代、未伪造 |
| B. 5 份 WAV 样本 | BLOCKED | 0/5，未交付 |
| B. 语音调用适配器 | PASS | `src/voice/adapter.py`，失败分支契约合规 |
| C. 统一接口字段约定 | PASS | `src/common/contract.py` + `docs/INTERFACE_CONTRACT.md` |
| 文档 | PASS | 本报告、接口契约、语音状态、README 更新 |

---

## 2. EEG 数据获取情况

### 2.1 数据来源与版本

| 项目 | 值 |
|---|---|
| 数据集 | NEMAR nm000114 — MDD Patients and Healthy Controls EEG Data |
| 版本 | **v1.0.0**（`data/eeg/raw/download_provenance.json`） |
| DOI | 10.82901/nemar.nm000114 |
| 许可 | CC-BY-4.0 |
| 来源 | `https://data.nemar.org/nm000114/v1.0.0/` |
| 下载脚本 | `scripts/eeg/download_nemar_ec.py`（可复现、可续传、校验尺寸与 git checksum） |
| 下载时间（UTC） | 2026-11-27T16:15:20 → 2026-11-27T16:16:42 |
| 下载文件 | 178 个（58 份 EDF + 侧车 JSON/TSV + 数据集元数据），194,590,786 字节，失败 0 |
| 任务子集 | 仅 `task-eyesClosed`；未下载/未处理 eyesOpen 与 P300 |

### 2.2 实际受试者数量与标签（以实际下载为准，未硬编码）

- `participants.tsv`：**64** 个 ID —— `sub-HS*` 30 个、`sub-MDDS*` 34 个。
- 档案标签来自受试者目录命名：`sub-HS*` → `archive_HC`，`sub-MDDS*` → `archive_MDD`（**数据集档案标签，不是临床诊断**）。
- 有闭眼静息态记录者：**58** 名。
- **6 名无 EC 记录**（记录缺失，非删除）：`sub-HS12`、`sub-HS18`、`sub-MDDS4`、`sub-MDDS8`、`sub-MDDS12`、`sub-MDDS16`。
- 本项目实际可用：**56 名**（`archive_MDD` 29 / `archive_HC` 27），与论文报告的 53 名不同 —— 因为去重/质控策略不同，本报告以本项目实际审计为准，不引用论文数字冒充结果。

### 2.3 重复记录核查

按文件 SHA-1 全量比对，发现 **2 组完全相同的记录**：

| 重复组 | 处理 |
|---|---|
| `sub-HS27` = `sub-HS30`（sha1 `8cb05f82…`） | 保留 `sub-HS27`，排除 `sub-HS30` |
| `sub-MDDS33` = `sub-MDDS34`（sha1 `54c6daaf…`） | 保留 `sub-MDDS33`，排除 `sub-MDDS34` |

另做了「同文件大小 + 同通道数 + 同时长」的近似重复分组检查：这些组（如全部 300 s、22 通道文件）字节内容不同（sha1 不同），判定为**同批次正常记录而非重复**，不排除。

### 2.4 受试者唯一性假设与残余风险（不使用论文数字掩盖）

本轮**受试者单位 = participant ID**，这是显式假设而非已验证事实。数据集自身文档即存在计数不一致：

- NEMAR `README.md` 介绍段写「**34 participants (19 healthy controls and 15 MDD patients)**」；
- 同一 README 的自动报告写 **64 participants**；
- `participants.tsv` 实际为 **64 个 ID**；
- 同一 README 明确写「**One participant (MDD S15) had two separate recording sessions, resulting in duplicate recordings**」；
- 2026 年专项审查论文去重质控后为 **53 名**（27 MDD / 26 HC）。

本项目只做了**可证明的字节级去重**（2 组完全相同文件），得到 56 个 ID。额外做了特征相似度筛查（`scripts/eeg/subject_uniqueness_check.py`，阈值 r≥0.95）：出现 3 个相关簇，但**每个簇都混合了 archive_HC 与 archive_MDD**，说明特征相似度反映的是 EEG 共同 1/f 频谱形状，**不能作为同一自然人的证据**。因此不据此剔除，而作为残余风险记录。

敏感性检查：若按「每簇只保留 1 人」激进去重（56 → 44 人），「20 通道 → archive_MDD」规则的平衡准确率仅从 **0.8902 降到 0.8592**，采集格式混杂结论不变。详见 `reports/generated/subject_uniqueness_check.json`（本地）。


### 2.4 通道与信号质量

- **发现并处理的 EDF 格式问题（本轮关键技术风险）**：
  1. 该数据集 EDF 使用**字段分块（field-major）通道头**，而非标准 EDF 的每导联 256 字节布局。标准解析器会静默读错导联名，但头长度与数据偏移不变（6144 + 300×23×256×2 = 3,538,944 字节，与实际文件精确吻合）。
  2. `EDF Annotations` 是 23 个数据通道之一，占用数据帧空间。若把它从头列表删除后再重排数组，会**静默错位全部信号**。
  3. 解析器 `src/eeg/edf.py` 自动识别两种布局，并保留注释通道参与分帧。已用 BIDS 侧车（`channels.tsv`/`eeg.json`）与后部 alpha 优势验证正确性。
- 原始通道数：22 信号通道（19 头皮 + `A2-A1` + `23A-23R` + `24A-24R`）或 20 信号通道（19 头皮 + `A2-A1`）。
- **模型输入只用 19 个标准 10-20 头皮导联**：Fp1 F3 C3 P3 O1 F7 T3 T5 Fz Fp2 F4 C4 P4 O2 F8 T4 T6 Cz Pz。双极导联一律排除。
- 采样率 256 Hz，记录时长 180–376 s（中位约 300 s）。
- 预处理：1–45 Hz 零相位 Butterworth 带通（4 阶 SOS）；2 s 分段；任一好导联 |幅值|>150 µV 或峰峰值>250 µV 即剔除该段；平坦导联（std<0.01 µV）剔除。
- 质量结果：**56/56 可用**，每名受试者 146–150 个干净 epoch（共约 150 个），坏段比例均值 MDD 0.028 / HC 0.005。

### 2.5 采集格式混杂（必须记录的核心限制）

**信号通道数 × 档案标签交叉表（56 名可用受试者）**

| 档案标签 | 20 通道 | 22 通道 |
|---|---|---|
| archive_HC | 5 | 22 |
| archive_MDD | 28 | 1 |

技术元数据与标签的关联（Mann–Whitney U）：

| 技术字段 | MDD 均值 | HC 均值 | p |
|---|---|---|---|
| 信号通道数 | 20.07 | 21.63 | ≈0 |
| 文件大小 (B) | 3,175,918 | 3,553,280 | 1e-6 |
| 每秒字节数 | 10,806.7 | 11,606.2 | ≈0 |
| 记录时长 (s) | 293.9 | 306.0 | 0.0022 |
| 伪迹剔除比例 | 0.0277 | 0.0051 | 0.0044 |

**同标签内格式效应**（`archive_HC` 内部 20 通道 vs 22 通道）：Delta 相对功率 0.324 vs 0.189（p=0.023），Theta/Alpha/Beta 无显著差异。说明不同采集格式本身即带来频谱差异。

→ 结论：**采集/导出格式与档案标签高度混杂**，与项目文档记录的已发表审查一致；相对功率特征不能消除该影响。

---

## 3. EEG 模型训练和真实测试结果

### 3.1 特征提取方法（固定）

| 项目 | 定义 |
|---|---|
| 频谱估计 | Welch 周期图，Hann 窗，`nperseg=512`（2 s @256 Hz → 0.5 Hz 分辨率），重叠 50%，逐 epoch 计算后对干净 epoch 取平均 |
| 频段 | Delta 1–4 Hz；Theta 4–8 Hz；Alpha 8–13 Hz；Beta 13–30 Hz |
| 功率积分 | 单边 PSD 在频段内梯形积分 |
| 归一化 | **相对功率 = 频段功率 / 同导联 1–45 Hz 总功率**（无量纲） |
| 聚合 | 逐受试者（一份 EC 记录）平均功率谱 |
| 最终特征 | 19 导 × 4 频段 = **76 维**相对功率 |

### 3.2 受试者级划分

- 单位：受试者（每名受试者恰有一条 EC 记录，天然满足受试者级划分）。
- 分层随机划分：`StratifiedShuffleSplit(test_size=0.25, random_state=42)`。
- 训练集 **42** 名（MDD 22 / HC 20）；测试集 **14** 名（MDD 7 / HC 7）。
- 断言校验：训练/测试受试者集合交集为空。
- **划分内采集格式构成（必须公开，因为它决定了指标可解释性）**：

| 划分 | HC 20ch | HC 22ch | MDD 20ch | MDD 22ch |
|---|---|---|---|---|
| 训练集（42） | 4 | 16 | 21 | 1 |
| 测试集（14） | 1 | 6 | 7 | 0 |

  测试集中 7 名 MDD **全部**是 20 通道文件，7 名 HC 中 6 名为 22 通道文件 —— 测试集本身几乎可用「通道数」直接分开。这是 EEG 模型指标（0.714）低于元数据规则（0.929）的直接原因。
- 划分清单（含内部受试者 ID）仅保存在本地 `data/eeg/processed/split.json`，不进入公开仓库。
- 标准化与超参数选择**只使用训练集**。

### 3.3 模型与训练参数

- 模型：`StandardScaler` → `LogisticRegression(class_weight="balanced", solver="lbfgs", max_iter=5000, random_state=42)`。
- 超参数：`C ∈ {0.01, 0.1, 1, 10}`，训练集内 5 折分层交叉验证，评分 = 平衡准确率。
- 选中：**C = 0.1**，内层 CV 平衡准确率 **0.840**。
- 模型文件：`models/eeg/logreg_eeg.joblib`（本地，未入库）。
- **复现性注意**：内层交叉验证的 C 选择对特征矩阵行序敏感（行序 = `features.npz` 中的受试者顺序）。若用不同受试者顺序重建 `features.npz`，可能选出 C=0.01 且指标轻微变化（非泄漏，是 CV 折划分随行序改变所致）。严格复现顺序：`download → build_manifest → train_eeg`。

### 3.4 真实测试集指标（14 名独立测试受试者）

| 指标 | 数值 |
|---|---|
| Accuracy | **0.7143** |
| Balanced Accuracy | **0.7143** |
| Sensitivity（archive_MDD 召回） | **0.8571** |
| Specificity（archive_HC 召回） | **0.5714** |
| AUC | **0.8367** |
| Balanced Accuracy 95% CI（bootstrap 2000） | [0.478, 0.938] |
| AUC 95% CI | [0.556, 1.000] |

混淆矩阵（行为真实、列为预测，标签顺序 HC, MDD）：

|  | 预测 HC | 预测 MDD |
|---|---|---|
| 真实 HC | 4 (TN) | 3 (FP) |
| 真实 MDD | 1 (FN) | 6 (TP) |

> 测试集仅 14 名受试者，置信区间很宽，指标不稳定；不得据此宣称泛化能力。

### 3.5 技术元数据基线审查（本轮关键偏差检查）

使用**与 EEG 模型完全相同的划分**，仅用技术元数据：

| 基线 | 测试集 | 全体受试者级 5 折 CV |
|---|---|---|
| 单规则「20 通道 → archive_MDD」 | Acc 0.9286 / BAcc **0.9286** | — |
| 元数据 Logistic Regression（通道数、文件大小、字节率、时长、伪迹比例） | BAcc **0.9286** / AUC 0.9184 | BAcc **0.8902** / AUC 0.8780 |

**元数据基线的平衡准确率（0.89–0.93）高于 EEG 特征模型（0.71）。**

### 3.6 同格式内验证（探索性）

仅在 20 通道记录内（n=33：MDD 28 / HC 5）做受试者级 5 折交叉验证：

| 指标 | 数值 |
|---|---|
| Balanced Accuracy | **0.5286**（接近随机） |
| AUC | 0.6571 |

**这是本轮最重要的科学结论**：当采集格式几乎恒定时，四频段相对功率几乎不能区分档案标签。结合 3.5，说明主模型 0.71 的测试表现**主要由采集格式混杂解释，不能解释为疾病特异性脑电标志物**。

### 3.7 结果表述（强制）

> 本模块基于 NEMAR nm000114 公开 EEG 数据集的 MDD/HC **档案标签**开展研究性分类实验。由于该数据集存在采集/导出技术信息与档案标签相关的混杂风险（本项目实测：元数据基线 BAcc 0.93 > EEG 特征模型 0.71，同格式内仅 0.53），模型输出仅代表当前数据和实验流程下的分类结果，**不代表已验证的疾病特异性脑电标志物、临床诊断或单相抑郁识别能力**，模型分数不是患病概率。

---

## 4. EEG 五份演示样本情况

选择规则（在查看预测前固定，防止挑选结果）：

1. 候选仅来自**独立测试集** 14 名受试者；
2. 按内部受试者 ID 升序，取前 3 名 `archive_MDD`、前 2 名 `archive_HC`；
3. 不因预测对错替换或重排任何样本。

| 样本 | 内部受试者 | 档案标签 | 预测 | 分数（logit） | 正确 |
|---|---|---|---|---|---|
| EEG-01 | sub-MDDS13 | archive_MDD | archive_MDD | +0.571 | ✅ |
| EEG-02 | sub-MDDS15 | archive_MDD | archive_MDD | +1.548 | ✅ |
| EEG-03 | sub-MDDS19 | archive_MDD | archive_MDD | +1.133 | ✅ |
| EEG-04 | sub-HS11 | archive_HC | archive_MDD | +1.109 | ❌ |
| EEG-05 | sub-HS16 | archive_HC | archive_MDD | +1.174 | ❌ |

- 5 份来自 **5 名不同受试者**，覆盖两类档案标签，全部在独立测试集内。
- 真实推理结果 **3 正确 / 2 错误**，两份 HC 被误判为 MDD，**如实保留，未替换**。
- 内部映射 `data/eeg/demo/demo_index.json`（含受试者 ID 与真实标签）仅本地保存；前端只暴露 `EEG 样本 01`–`05`。
- 每份样本经 `python -m scripts.eeg.predict_one --sample EEG-0X` 可复现同一结果。

---

## 5. 语音模型接入情况

### 5.1 结论：代码侧就绪，资源侧 BLOCKED

| 检查项 | 结果 |
|---|---|
| 组员仓库 | https://github.com/66lenomee66/- ，提交 `7865568109a5ffb13e84a23383cb873cf1c811e3`（main，GitHub API 记录） |
| 获取方式 | `git clone` 网络失败 → codeload zip（10,679 B，SHA-256 已记录），只读副本在项目外 `_external/androids_v2` |
| 依赖 | `numpy 2.5.3 / scipy 1.18.1 / scikit-learn 1.9.1`，`pip install -r` EXIT=0，无 wheel 不兼容 |
| 代码可运行 | `py_compile`、`import`、`--help` 均 PASS；成员 `quality()`/`features()` 在合成夹具上实跑返回 21 维特征 |
| 已训练模型 | **不存在**（仓库、项目、全机 0 个 `.pkl`） |
| 训练数据 | **不存在**（无 Androids Corpus、无 `fold-lists.csv`），本机无法重训 |
| 单 WAV 预测 | **BLOCKED**：`FileNotFoundError: ...androids_model_v2.pkl`；未使用替代模型 |
| 5 份演示 WAV | **0/5**，`data/voice/` 为空；未用合成音频冒充 |
| 适配器 | `src/voice/adapter.py`：`predict_wav(path) -> dict`，subprocess 调用组员原 CLI（**不重写算法**），惰性导入，7 个错误码，失败分支通过契约校验 |
| 就绪报告 | `python scripts/voice/check_round1.py` → PASS 16 / NOT VERIFIED 2 / BLOCKED 6 |

### 5.2 需要语音同学提供的交付清单（解除阻塞的唯一路径）

1. `models/voice/androids_model_v2.pkl` —— 已训练且可在本机加载的模型文件；
2. `data/voice/sample_01.wav` … `sample_05.wav` —— 16-bit PCM、≥5 秒、真实 Androids 录音、优先独立留出受试者；
3. `data/voice/samples_manifest.csv` —— 样本与真实标签（PT/HC）的内部对应关系；
4. 或：原始 Androids Corpus 本地访问方式 + `fold-lists.csv` + 可复现训练命令（供本机重训）。
5. 数据使用条款说明（学术非商业、不得再分发）。

**约束**：原始录音与模型权重不得上传公开仓库；语音标签只能表述为 PT/HC，不是单相 MDD；0–100 分不是患病概率。

---

## 6. 统一接口实现情况

- 代码：`src/common/contract.py`（权威定义），文档：`docs/INTERFACE_CONTRACT.md`。
- 顶层字段：`module`、`status`、`sample_id`、`predicted_label`、`model_score`、`score_description`、`quality`、`visualization`、`source_note`（失败时附 `error`）。
- 语音：PT/HC 标签、模型分数、音频质量、真实波形、真实频谱。
- EEG：archive_MDD/archive_HC 标签、模型分数（logit 决策分数）、信号质量、19 导真实多导联波形、19 导 × 4 频段相对功率。
- 强制约束（已由 `validate_result` 与测试保证）：
  - 失败结果不得携带 `predicted_label`/`model_score`/可视化数据；
  - 标签空间不可混用（`PT` 不能进 EEG 结果，反之亦然）；
  - `score_description` 必须声明"不是患病概率"；
  - 两个模块独立返回，无任何分数融合字段。
- 第二轮可直接封装：后端分别调用 `src/eeg/predict.py` 与 `src/voice/adapter.py`，把两个 dict 并列返回即可。

---

## 7. 新增和修改的文件清单

### 7.1 提交到仓库（代码/文档/测试）

| 文件 | 说明 |
|---|---|
| `README.md` | 更新"当前状态"，新增 Round 1 运行方式 |
| `requirements.txt` | 固定依赖版本（numpy/scipy/scikit-learn/joblib） |
| `docs/INTERFACE_CONTRACT.md` | 统一接口契约（新增） |
| `docs/VOICE_MODULE_STATUS.md` | 语音模块状态与交付清单（新增） |
| `docs/ROUND1_REPORT.md` | 本报告（新增） |
| `src/common/contract.py` | 统一输出契约实现 |
| `src/eeg/edf.py` | EDF 读取器（支持字段分块头、注释通道分帧） |
| `src/eeg/preprocess.py` | 固定预处理链 |
| `src/eeg/features.py` | 四频段相对功率特征 |
| `src/eeg/predict.py` | 单样本真实推理 + 演示样本接口 |
| `src/voice/adapter.py` | 语音调用适配器（不重写原算法） |
| `scripts/eeg/download_nemar_ec.py` | NEMAR EC 子集下载（可复现） |
| `scripts/eeg/build_manifest.py` | 清单/去重/质控/特征/审计 |
| `scripts/eeg/train_eeg.py` | 受试者级训练与评估 |
| `scripts/eeg/metadata_baseline.py` | 技术元数据基线审查 |
| `scripts/eeg/subject_uniqueness_check.py` | 受试者唯一性筛查与去重敏感性检查 |
| `scripts/eeg/make_demo_samples.py` | 5 份演示样本 + 真实推理 |
| `scripts/eeg/predict_one.py` | 单样本预测 CLI |
| `scripts/voice/predict.py` | 单 WAV 预测 CLI |
| `scripts/voice/check_round1.py` | 语音就绪报告 |
| `tests/test_eeg_pipeline.py` | 16 个测试 |
| `.gitignore` | 追加忽略 `reports/audit/`（含受试者 ID 的审查证据） |
| `reports/voice_round1_status.md` | 语音汇总报告 |
| `reports/audit/round1_independent_audit.md` | 独立审查报告 |

### 7.2 仅本地保存（已被 `.gitignore` 排除，禁止入库）

- `data/eeg/raw/nm000114/v1.0.0/`（58 份 EDF 及侧车，194.6 MB）
- `data/eeg/processed/`（manifest.csv、features.npz、audit.json、split.json、per_subject.json、test_predictions.csv）
- `data/eeg/demo/demo_index.json`（含内部受试者 ID 与真实标签）
- `models/eeg/logreg_eeg.joblib`、`models/eeg/model_metadata.json`
- `reports/generated/*.json`（指标与检查结果）

### 7.3 未改动

- 冻结方案文档 `docs/PRODUCT_SPEC.md`、`docs/DATA_AND_MODEL_SPEC.md`、`docs/DEVELOPMENT_PLAN.md`、`docs/ACCEPTANCE_AND_RISKS.md` **未修改**。
- 组员语音仓库**未修改**（只读副本在项目外）。

---

## 8. 实际执行的命令（关键序列）

```bat
:: 环境
python -m pip install scipy scikit-learn
git clone https://github.com/Sunset-Sunrise-Sun/AI-medicine      :: 网络失败，改用 codeload zip

:: EEG 数据
python -m scripts.eeg.download_nemar_ec.py --workers 6
python -m scripts.eeg.build_manifest
python -m scripts.eeg.train_eeg
python -m scripts.eeg.metadata_baseline
python -m scripts.eeg.subject_uniqueness_check
python -m scripts.eeg.make_demo_samples

:: 单样本真实预测
python -m scripts.eeg.predict_one --list
python -m scripts.eeg.predict_one --sample EEG-01
python -m scripts.eeg.predict_one --sample EEG-04
python -m scripts.eeg.predict_one --sample EEG-05

:: 测试
python -m unittest discover -s tests -v

:: 语音
python -m pip install -r _external/androids_v2/requirements.txt
python -m py_compile _external/androids_v2/androids_screen_v2.py _external/androids_v2/voice_screen.py
python _external/androids_v2/androids_screen_v2.py --help
python _external/androids_v2/androids_screen_v2.py predict androids_model_v2.pkl <wav>   :: FileNotFoundError
python scripts/voice/check_round1.py
```

---

## 9. 测试结果与运行证据

- **单元测试**：`python -m unittest discover -s tests -v` → **16 tests, OK**（含契约校验、EDF 头部与侧车一致性、信号有限性、后部 alpha 优势、去重、划分不重叠、演示样本独立性、5 份样本逐一真实推理）。
- **数据下载**：178/178 文件校验通过，`failed: []`。
- **模型训练**：内层 CV 0.840 → C=0.1；测试集指标见 §3.4，原始输出 `reports/generated/metrics.json`。
- **元数据基线**：`reports/generated/metadata_baseline.json`。
- **演示样本**：`reports/generated/eeg_demo_predictions.json`，3/5 正确。
- **语音**：`reports/generated/voice_check_round1.json`，PASS 16 / NOT VERIFIED 2 / BLOCKED 6。
- **独立审查（PASS，0 FAIL）**：独立审查员用自己实现的读取/特征/训练代码复算，未引用 `src/eeg/*`：
  - EDF：58/58 识别 field-major 头与注释通道数据槽；与 BIDS 侧车（EEGChannelCount / SamplingFrequency / RecordingDuration / channels.tsv 顺序）**0 失配**；字节算术与 NEMAR manifest sha256 58/58 一致。
  - 特征：56/56 从 EDF 重算 76 维，与 `features.npz` 最大差 2.97e-8。
  - 指标：acc/bacc 0.7142857、sens 0.8571429、spec 0.5714286、AUC 0.8367347、CM 4/3/1/6，与 `metrics.json` **逐位一致**；bootstrap CI 一致。
  - 泄漏：`scaler.mean_` 与训练集均值差 0.0000（与全体均值差 2.075e-2），证明标准化只用训练集；C=0.1 与内层 CV 0.84 可复现。
  - 元数据混杂与 within-format 0.5286 复算一致；演示样本 5/5 重跑 score 逐位一致，3 对 2 错未替换；契约 9 字段齐全；仓库无硬编码结果。
  - 审查提出的 6 项非阻断问题（指标文件内嵌受试者 ID、去重口径、测试集混杂、C 选择行序敏感、`reports/audit/` 未忽略、文档小不一致）**已全部处理并复核**。
- **独立审查报告**：`reports/audit/round1_independent_audit.md`（本地，含 ID，已 gitignore）。

---

## 10. 未完成事项及其原因

| 事项 | 状态 | 原因 / 需要谁 |
|---|---|---|
| 语音单 WAV 真实预测 | BLOCKED | 缺已训练模型 `androids_model_v2.pkl`（语音同学） |
| 5 份语音 WAV 样本 | BLOCKED | 未交付；原始 Androids 录音未随代码发布（语音同学） |
| 语音本机重训 | BLOCKED | 缺 Androids Corpus 与 `fold-lists.csv` 本地访问（语音同学） |
| 语音 success 分支契约验证 | NOT VERIFIED | 无模型，拒绝伪造（需模型后复测） |
| 语音仓库提交离线复核 | NOT VERIFIED | zip 快照无 `.git`，提交号来自 GitHub API |
| 跨版本 pickle 兼容 | NOT VERIFIED | 模型未交付，无法测试 |
| 受试者 = 自然人的唯一性 | NOT VERIFIED / 残余风险 | 数据集中文自述 34 人、64 ID、1 人两次 session，外部审查去重后 53 人；本项目只做字节级去重，按 participant ID 计 56 人（见 §2.4） |
| EEG 疾病特异性解释 | 不成立 | 混杂审查证明不能作此声明（非未完成，是结论） |
| 睁眼静息态 / P300 | 本轮不做 | 按冻结范围只处理 EC |

---

## 11. 是否满足进入第二轮开发的条件

**EEG 模块：满足**。单样本真实推理、5 份演示样本、可视化数据、质量信息、统一契约均已打通，可直接被封进 FastAPI。

**语音模块：不满足**。缺模型文件与 5 份 WAV，第二轮的"10 份样本均触发真实推理"验收项无法完成。适配层已就位，资源到位后即可联调，无需改代码。

**结论：PARTIAL PASS** —— 部分完成，存在明确阻塞（语音模型与演示音频未交付）。EEG 侧可先行进入第二轮前后端集成；语音侧需在第二轮开始前拿到模型与样本，否则第二轮验收必然无法通过。

---

## 12. 给第二轮的接口要点（供参考）

- EEG：`src.eeg.predict.predict_demo_sample("EEG-01")` → 契约 dict；`list_demo_samples()` → 前端样本清单（无标签/无受试者 ID）。
- 语音：`src.voice.adapter.predict_wav(path)` → 契约 dict；缺模型时返回 `MODEL_MISSING` 失败结果，前端应显示可理解的失败提示。
- 两个结果并列返回，禁止任何形式分数融合；EEG 分数必须标注为"模型输出分数"而非患病概率。
