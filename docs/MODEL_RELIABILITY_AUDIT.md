# AI+医学平台 — 模型可靠性审查报告

- 审查对象：`AI-medicine` 仓库当前工作区（分支 `fix/round7.1-pdf-pagination`，HEAD `bd32702`）
- 审查日期：2026-11-28
- 审查性质：**只读技术审查**，未修改模型、算法、数据、API、前端、PDF 排版或预测结果
- 结论摘要：**产品工程链路可追溯；特征贡献数学正确；但 EEG 模型的“档案标签分类”结果存在严重的采集格式混杂，现有测试指标不能证明模型学到了抑郁相关脑电信号；语音模型缺少可本地复现的独立验证。** 近重复候选经专项信号级复核后未确认跨训练/测试重复（详见 `docs/EEG_DATA_LEAKAGE_FORMAT_AUDIT.md`）；EEG 分类性能研究判定为 NO-GO。风险等级见第 7 节。

> **2026-11-29 最终同步：** 专项信号级验证已更正本报告早期的近重复结论：11 组元数据候选中，2 组为已排除的精确重复对，其余 9 组信号级 REJECTED；未发现确认的跨 train/test 信号重复。采集格式混杂仍是 P0；EEG 当前分类性能研究为 **NO-GO**；BACC 0.9046 是外部论文转述值，不是本项目实测。详细证据见 `docs/EEG_DATA_LEAKAGE_FORMAT_AUDIT.md`。

> 本报告只陈述有代码/配置/本地数据/运行证据的内容。无法在本地证实的事项明确标为 **NOT VERIFIED**。

---

## 1. 项目当前模型架构与数据流

### 1.1 端到端数据流

```
前端三页面（Vue）
   │  GET /api/samples, POST /api/analyze
   ▼
FastAPI（backend/app）
   ├─ EEG：src/eeg/predict.py → EDF 读取 → 预处理 → 76 维相对频段功率
   │        → StandardScaler → LogisticRegression → decision_function
   └─ 语音：src/voice/adapter.py → 子进程调用组员 V2 CLI
            androids_screen_v2.py predict → voice_screen.features() → 21 维
            → SimpleImputer → StandardScaler → LogisticRegression → P(PT)
   ▼
统一契约（src/common/contract.py）→ 顶层 analysis（src/analysis/research.py）
   → 报告页/PDF（只展示，不融合）
```

- 两个模块**始终独立执行**；`backend/app/services.py` 明确声明 “No score fusion of any kind”；`src/analysis/research.py` 只做假设性配对描述，不计算融合分数/联合概率。
- 成功模块附加 `explanation`（系数贡献），顶层附加 `analysis`（研究性观察）；均为 additive，不改变预测、阈值或既有 API 字段。
- 本地模型/数据均在 `models/`、`data/`（Git 忽略），未提交仓库。

### 1.2 模型与数据清单

| 项目 | 实测 |
|---|---|
| 语音模型 | `models/voice/androids_model_v2.pkl`，3,037 B，SHA-256 `2ce1b194…683c` |
| 语音 Pipeline | `SimpleImputer(median, add_indicator=True)` → `StandardScaler` → `LogisticRegression`（C=0.1、class_weight=balanced、max_iter=2000）；21 维输入；无缺失指示特征 |
| EEG 模型 | `models/eeg/logreg_eeg.joblib`，Pipeline(`StandardScaler`, `LogisticRegression`)；76 维输入；C=0.1、class_weight=balanced |
| EEG 元数据 | `models/eeg/model_metadata.json`（特征名、split、测试指标、CI、within-format 探索性结果） |
| 语音数据 | 本地 `data/voice/samples/voice_01..05.wav`；原始文件名/标签映射只在本地 `internal_mapping.json` |
| EEG 数据 | `data/eeg/raw/nm000114/v1.0.0`（58 个 EC EDF）；`data/eeg/processed`（manifest/features/split/audit） |
| 运行环境 | Python 3.14.7 / numpy 2.5.3 / scipy 1.18.1 / sklearn 1.9.1（模型记录 1.9.0，加载有版本警告） |

---

## 2. 语音模型审查

### 2.1 来源、数据范围与标签

| 项目 | 结论 | 证据 |
|---|---|---|
| 代码来源 | 组员 V2 只读副本（`androids_screen_v2.py`、`voice_screen.py`）；本机无 `.git`，提交号只能依赖交付方文档 | `docs/VOICE_MODULE_STATUS.md` §1 |
| 数据范围 | Androids Corpus 意大利语朗读任务，112 段录音；官方 5 折：第 1–4 折 90 段训练，第 5 折 22 段测试 | 组员 README；`androids_screen_v2.py` L101–107 |
| 标签 | PT（混合患者组，含多种抑郁相关诊断，含双相障碍抑郁期）/ HC（健康对照）；**不是单相 MDD** | 组员 README；`docs/DATA_AND_MODEL_SPEC.md` L25–28 |
| 原始语料本地可得性 | **不存在**：本机搜索 `fold-lists.csv` / `Reading-Task` 均为 0 命中（NOT VERIFIED：无法本地复核划分与录音身份） | `docs/VOICE_MODULE_STATUS.md` L80/L166；本次全机搜索 |
| 5 份演示样本 | 本地真实 WAV；内部映射 3 份 PT、2 份 HC；前端不暴露真实标签 | `data/voice/internal_mapping.json`（本地） |

### 2.2 训练/验证/测试划分

代码事实（`androids_screen_v2.py` L101–132）：

- 读取官方 `fold-lists.csv`，每条录音带 fold 1–5；
- `train = fold != 5`（90 段），`test = fold == 5`（22 段）；
- 特征组（all / acoustic_only / no_duration）与 C（0.01/0.1/1.0）只在第 1–4 折内部做留一折 AUC 选择（L109–123）；
- 最终模型在 90 段上拟合，在第 5 折上评估一次；模型报告明确写“第五折结果已被项目查看；新版结果仅为探索性比较，不能称为全新独立验证”。

**限制：**

- 代码只校验 `len(records)==112` 和第 5 折含两类，**没有校验“同一自然人只出现一次”**；如果官方 fold 列表为录音级而非受试者级，会存在同人跨集合风险。代码假定官方 fold 已按人划分，但本机无 `fold-lists.csv`，**NOT VERIFIED**。
- 5 份演示 WAV 无法在本地映射到 fold 1–4 或 fold 5；因此无法确认演示样本是否与训练集重叠。**NOT VERIFIED（关键限制）**。
- 模型报告的 `train_people`/`test_people` 实际是 `int(train.sum())`/`int(test.sum())`（录音条数），不是去重人数；语义为“录音数”，文档称 people 不精确。

### 2.3 预处理与 21 维特征（`voice_screen.py` L20–68）

1. WAV 必须 16-bit PCM；多声道取均值；幅度除以 32768。
2. 若采样率 ≠ 16 kHz，用 `scipy.signal.resample_poly` 重采样到 16 kHz；长度 <1 s 拒绝。
3. 去均值；帧长 400（25 ms），帧移 160（10 ms）。
4. 帧 RMS；发声阈值 `max(0.008, P80 × 0.2)`；未发声帧不参与基频/MFCC。
5. 基频：对发声帧每 5 帧做自相关，搜索 75–350 Hz，峰值 >0.35×零延迟峰才接受，否则 NaN。
6. 停顿：连续未发声段 ≥0.2 s 记一次停顿。
7. MFCC：16 个 Mel 三角滤波器（0–8 kHz）、`rfft`、log、DCT-II 取第 1–6 系数；对发声帧取均值与标准差。
8. 21 维顺序：时长、发声比例、RMS 中位/标准差、基频中位/标准差、停顿频率/平均时长/总占比、MFCC1–6 均值、MFCC1–6 标准差。

**限制：**

- 阈值（0.008、P80×0.2、0.35 自相关、≥0.2 s 停顿、75–350 Hz）是启发式，无外部验证或敏感性分析。
- MFCC 的 16 个 Mel 滤波器、只取 6 个倒谱系数，均为自定义配置，未与标准工具对齐；特征医学含义未经验证（代码/产品也未声称医学含义）。
- 训练与推理都调用同一 `features()`，特征一致性是好的；但特征数值没有做数据集级归一化（标准化只在模型 Pipeline 内，用训练集拟合）。

### 2.4 推理、分数与阈值

- `predict`：`score = model.predict_proba([features(wav)[cols]])[0,1]`，输出 `patient_group_score_0_100 = round(100*score,1)`（L87–98）。
- 训练标签：HC=0、PT=1；`predict_proba[:,1]` = P(PT)；阈值 `>=50` 判 PT（产品适配器）。
- 分数是 **未校准的模型输出分数**，不是患病概率；class_weight=balanced 也不等于概率校准。
- 质量门：时长 ≥5 s、RMS ≥0.005（V2 代码），削波只警告不拒绝（EEG-03 演示样本即削波但被保留评分）。

### 2.5 评估结果（来源：模型 bundle 的 `report`）

| 指标 | 值 | 计算/来源 |
|---|---:|---|
| 测试集 | 22 段（7 PT / 15 HC），官方第 5 折 | 模型 `report`；训练代码 L105–107 |
| Confusion Matrix | TN=12, FP=3, FN=1, TP=6 | 模型 `report.confusion_matrix` |
| Accuracy | 0.8182（18/22） | 由 CM 推导 |
| Balanced Accuracy | 0.829（报告值；由 Sens/Spec 推导 0.8286） | 报告 + CM |
| Precision (PT) | 0.6667（6/9） | 由 CM 推导 |
| Recall / Sensitivity | 0.8571（6/7） | 报告 + CM |
| Specificity | 0.800（12/15） | 报告 + CM |
| F1 (PT) | 0.75 | 由 CM 推导 |
| ROC-AUC | 0.848 | 模型 `report.auc` |
| 训练内部 CV AUC | 0.792（第 1–4 折平均） | 模型 `report.training_cv_auc` |
| 置信区间 | 未提供 | — |

**评估可靠性判断：**

- 上述指标来自组员训练产物，**本机没有原始语料/fold 列表/逐样本测试 CSV，无法独立复算**，只能确认 bundle 中记录数值一致（PARTIALLY VERIFIED）。
- 第 5 折此前已被项目查看；这是一次性同数据集留出，不是外部独立验证；22 段样本小，且类别不平衡（7 vs 15）。
- 没有概率校准、没有阈值选择分析、没有多随机种子/重复留出、没有外部数据集验证。
- **5 份演示样本的 4/5 内部标签一致不能当作 accuracy 或模型泛化指标**；可能是训练集样本、也可能是测试折样本，本地无法确认。

### 2.6 语音模型结论

- 代码/推理/分数映射/特征贡献链路可追溯，预测结果与说明一致。
- **不能声称该模型经过独立验证**：唯一留出折已被查看、样本小、无外部验证；演示样本 fold 归属未知。
- **不能声称 PT/HC 分类具有临床或医学机制意义**；产品文档的表述基本正确。

---

## 3. EEG 模型审查

### 3.1 数据来源、标签与计数

| 项目 | 实测 | 证据 |
|---|---|---|
| 数据集 | NEMAR nm000114 v1.0.0，仅 eyesClosed 任务 | `src/eeg/preprocess.py`; `docs/DATA_AND_MODEL_SPEC.md` |
| 原始 participants.tsv | 64 个 participant ID | `data/eeg/raw/.../participants.tsv` |
| 实际 EC EDF | 58 个（每个有 EC 的受试者一个文件） | 本机目录；`data/eeg/processed/audit.json` |
| 精确重复 | 2 对（保留 1、排除 1）：最终 56 名可用受试者 | `audit.json.duplicates_excluded` |
| 可用标签 | archive_MDD=29，archive_HC=27 | `audit.json.archive_label_counts_usable` |
| 标签来源 | **仅来自 participant 目录名前缀**：`sub-HS*`→archive_HC，`sub-MDDS*`→archive_MDD | `src/eeg/preprocess.py` `load_archive_label` L103–113；`audit.json.notes` |
| 诊断真值 | participants.tsv 只有 age/sex/hand/weight/height（且多为 n/a），**没有诊断字段**；archive 标签是数据集档案标签，不是临床诊断 | `participants.tsv`；`audit.json.notes` |
| 计数矛盾 | README 介绍段写 34 人；自动报告/目录为 64 participant/181 scans；2026 专项审查论文去重+QC 后 53 人（27 MDD/26 HC）；本项目本地 56 人 | `data/eeg/raw/.../README.md`；`docs/DATA_AND_MODEL_SPEC.md` L74、L89–94 |
| 标签不平衡 | 29 MDD / 27 HC（可用的 EC 子集），接近平衡 | `audit.json` |
| 数据完整性 | 58 个 EDF 的 SHA-1 与 manifest 全部一致（58/58） | 本次实际计算 |

**标签可靠性判断：** archive_MDD/HC 是数据集提供方的归档标签，来源于目录命名，**不能等同于临床诊断**。产品/文档已用 “数据集档案标签” 表述（正确），但模型评估仍受标签质量限制（未知的误诊/标签错误）。

### 3.2 训练/测试划分与泄漏

| 项目 | 实测 | 证据 |
|---|---|---|
| 划分单位 | subject-level；random_state=42，test_size=0.25 | `model_metadata.json.split`；`scripts/eeg/train_eeg.py` |
| 训练/测试 | 42 / 14 人；测试 7 MDD / 7 HC | metadata |
| 训练-测试 subject 交集 | 0 | `split.json` 本次核对 |
| 测试预测文件 | `data/eeg/processed/test_predictions.csv` 14 行，subject ID 与 split 测试集完全一致 | 本次核对 |
| 演示样本归属 | 5/5 均来自测试集，0 在训练集 | demo_index vs split 本次核对 |
| 演示样本预测 | 3/5 正确（EEG-04/05 为 HC 被预测为 MDD） | `demo_index.json` |
| **近重复候选（已更正）** | 11 个元数据候选组；信号级复核：2 组为已排除的精确重复对，9 组 REJECTED；确认跨 train/test 信号重复组 **0**、跨标签重复组 **0**、受影响 train/test 受试者 **0** | `docs/EEG_DATA_LEAKAGE_FORMAT_AUDIT.md`（信号级验证） |

**近重复候选的最终结论（以专项信号级验证为准）：**

- 11 个元数据候选组中，只有 2 组各含一对 SHA-1 完全相同的精确重复，且这两对 **已在正式 split 前排除**；其余 9 组逐通道波形相关接近随机，判为 REJECTED。
- **未发现确认的跨 train/test 信号重复**；因此早期“6 组跨集合/11/14 测试受试者”的数字是元数据候选，不能作为实际泄漏统计。
- 但这不改变采集格式混杂的 P0 结论；详见 `docs/EEG_DATA_LEAKAGE_FORMAT_AUDIT.md`。

### 3.3 预处理、导联与 150 个 2 秒分段

| 项目 | 实测 | 证据 |
|---|---|---|
| 采样率 | 256 Hz（EDF header，全部 58 个文件一致） | manifest |
| 导联 | 仅 19 个标准 10-20 头皮导联进模型；额外 A2-A1/23A/24A 双极导联排除 | `preprocess.py`、`features.py` |
| 滤波 | 零相位 Butterworth 1–45 Hz，order 4，SOS | `PREPROCESS_CONFIG` |
| 分段 | 2.0 s 非重叠 epoch；300 s → 150 段 | `epoch_array`；运行时确认 |
| 伪迹阈值 | 任一好导联 \|x\|>150 µV 或峰峰值>250 µV → 该 epoch 剔除；平坦导联 std<0.01 µV 剔除；坏导联 epoch 比例>0.5 剔除导联；至少 15 个干净 epoch | `PREPROCESS_CONFIG` |
| 特征 | Welch PSD（2 s epoch，nperseg=512，50% overlap 平均），delta 1–4 / theta 4–8 / alpha 8–13 / beta 13–30，相对 1–45 Hz 总功率；19×4=76 维，channel-major | `src/eeg/features.py` |
| 标准化 | `StandardScaler` 只在训练集拟合；推理使用训练参数 | `train_eeg.py`、模型 |
| 缺失导联 | 若某受试者缺导联，用其他好导联同频段均值填补（记录在 quality） | `features.py`；本次 56 人均 19/19，缺失=0 |
| 模型 | LogisticRegression C=0.1、class_weight=balanced、lbfgs、max_iter=5000；classes=[0,1]，0=archive_HC、1=archive_MDD | 模型对象/ metadata |
| 输出 | `decision_function` = logit；正负号决定 archive_MDD/HC；0 为边界；**不是患病概率** | 代码/元数据 |

**关于 0% 伪迹：**

- EEG-01 的 `n_epochs_total=150, n_epochs_clean=150`，故 `artifact_fraction=0`；EEG-02 为 140/150（6.7%），EEG-03 149/149，EEG-04 149/150（0.67%），EEG-05 146/146。运行时实测。
- “0% 伪迹”仅表示**全部 2 秒 epoch 均未超过 150 µV / 250 µV 的幅度阈值**，不是 ICA/肌电/眼电/电极移动等综合伪迹剔除；数据集 README 称“artifact-free segments”，但本项目自己的 QC 只是幅度阈值。**不能把 0% 解读为“完全无伪迹”。**

### 3.4 EEG 评估结果

**主测试集（14 人，同数据集留出）**：

| 指标 | 值 | 来源 |
|---|---:|---|
| Train / Test | 42 / 14 人 | metadata |
| Confusion Matrix | TN=4, FP=3, FN=1, TP=6 | metadata；`test_predictions.csv` 本次复算一致 |
| Accuracy | 0.7143（10/14） | 复算 |
| Balanced Accuracy | 0.7143 | metadata |
| Precision (MDD) | 0.6667（6/9） | 由 CM 推导 |
| Recall / Sensitivity | 0.8571（6/7） | metadata/复算 |
| Specificity | 0.5714（4/7） | metadata/复算 |
| F1 (MDD) | 0.75 | 由 CM 推导 |
| ROC-AUC | 0.8367 | metadata |
| BACC 95% CI | [0.478, 0.938]（宽，包含接近随机水平） | metadata |
| AUC 95% CI | [0.556, 1.0]（极宽） | metadata |
| 训练内部 CV BACC | 0.840（5 折训练内选择） | metadata |

**within-format 探索性结果（仅 20 通道记录，33 人）**：

| 指标 | 值 |
|---|---:|
| 样本 | 33 人（28 MDD / 5 HC） |
| Accuracy | 0.7576 |
| Balanced Accuracy | **0.5286**（接近随机） |
| Sensitivity | 0.8571 |
| Specificity | **0.2000** |
| Precision | 0.8571 |
| F1 | 0.8571 |
| AUC | 0.6571 |

**采集格式混杂（P0 级科学有效性）：**

- 可用标签 × 原始通道数：MDD 中 28/29 为 20 通道；HC 中 22/28 为 22 通道；测试集 MDD 7/7 为 20 通道，HC 6/7 为 22 通道。证据：`audit.json.usable_label_x_raw_channels`。
- 固定通道/重采样/相对功率**不能消除**采集/导出格式混杂；`within-format` 控制后 BACC=0.529，说明去掉格式差异后模型几乎学不到可泛化信号。
- 冻结规范转述：外部论文仅用技术元数据（文件大小、原始通道数、归一化字节率）报告 BACC 0.9046；**该数字是外部论文值，不是本项目实测，NOT VERIFIED**。本次本地 metadata-only 基线为 CV BACC 0.890/hold-out 0.929（见 EEG 专项报告）。
- 因此 **0.714 的主测试 BACC 不能解释为“抑郁档案标签分类能力”**；测试集格式组成偏斜（MDD 全 20ch，HC 6/7 22ch）足以解释大部分性能。
- 演示样本 5/5 都在测试集，3/5 正确；这些是测试子集，不是额外独立证据。

---

## 4. 数据集与标签可靠性分析

| 项目 | 语音 | EEG |
|---|---|---|
| 数据来源 | Androids Corpus（组员交付；本机无原始语料/fold 列表） | NEMAR nm000114 v1.0.0（本地 EDF；SHA1 与 manifest 一致） |
| 标签来源 | 数据集 PT/HC；PT 为混合患者组，含双相抑郁期 | 目录名前缀 `sub-HS/sub-MDDS`；非临床诊断字段 |
| 许可 | 学术非商业、不得再分发（组员 README） | CC-BY-4.0（数据集 metadata） |
| 本地可复现 | **否**（无语料/fold-lists） | **是**（本地 EDF + manifest + split + 测试预测） |
| 数据完整性 | 5 份 WAV 为真实文件；模型 SHA 一致 | 58/58 SHA1 校验通过；56 人可用；2 对精确重复已排除 |
| 受试者唯一性 | 无法验证（代码不检查、fold 文件缺失） | 56 个唯一 ID；2 对精确重复已排除；信号级验证未确认其他跨 split 重复 |
| 计数一致性 | README 90/22 与代码录音计数一致（但“people”语义未验证） | README 34 vs participants 64 vs 论文 53 vs 本地 56；存在已记录矛盾 |
| 主要风险 | 独立测试/演示 fold 归属无法确认 | 采集格式混杂 + 小测试集（近重复候选已由信号级验证排除） |

**结论：**

- EEG 的数据完整性（文件哈希、split、特征矩阵）可复现；但**标签的临床真值不可验证**，且采集格式混杂未处理；近重复候选经信号级验证未确认跨 split 重复。
- 语音的数据/标签/划分只能依赖组员报告，本项目本地无法复核；**所有语音评估指标属于“组员报告值”，不是本产品独立实验结果**。

---

## 5. 模型评估结果及缺失项

### 5.1 汇总表（仅真实数据；演示样本不计入指标）

| 指标 | 语音 V2（PT vs HC） | EEG（archive_MDD vs archive_HC） |
|---|---:|---:|
| 数据集 | Androids Corpus（组员报告） | NEMAR nm000114 EC |
| 训练样本 | 90 段（官方 1–4 折） | 42 人 |
| 测试样本 | 22 段（官方第 5 折） | 14 人（7/7） |
| 划分方式 | 官方录音级 fold；是否按人未验证 | subject-level random split（seed 42） |
| Accuracy | 0.8182 | 0.7143 |
| Balanced Accuracy | 0.8286 | 0.7143 |
| Precision | 0.6667 | 0.6667 |
| Recall / Sensitivity | 0.8571 | 0.8571 |
| Specificity | 0.8000 | 0.5714 |
| F1 | 0.7500 | 0.7500 |
| ROC-AUC | 0.848 | 0.8367 |
| 置信区间 | 无 | BACC [0.478,0.938]；AUC [0.556,1.0] |
| 来源/可复现 | 模型 bundle 报告；本机无法复算（NOT VERIFIED） | metadata + 本地 test_predictions 复算一致（VERIFIED） |
| 独立外部验证 | 无 | 无 |
| 格式控制后结果 | 不适用 | within-format BACC 0.5286（接近随机） |

### 5.2 缺失或不足

1. 两个模型都没有**外部独立数据集**验证。
2. 语音测试折此前已被查看；没有多随机种子/重复留出。
3. EEG 测试仅 14 人，CI 极宽；主要受采集格式混杂影响；同格式 20ch 仅 5 个 HC、22ch 仅 1 个 MDD，无法可靠评估。
4. 两个模型均**没有概率校准**（Platt/isotonic 等）；0–100/logit 均不是患病概率。
5. 语音没有本地逐样本测试报告/语料，指标无法复算。
6. 演示样本结果（语音 4/5、EEG 3/5）**不是 accuracy**，不应作为性能指标；EEG 演示全部来自测试集，语音 fold 归属未知。
7. 没有按采集格式分层的完整报告（仅 EEG 有一项探索性 20ch CV）。

---

## 6. 特征解释正确性分析

### 6.1 语音

- 数学定义：`z = (x_imputed - scaler.mean_) / scaler.scale_`；`contribution_i = coef_i × z_i`；`Σcontribution + intercept = decision_function`；`P(PT)=sigmoid(decision)`；`score = round(100×P(PT),1)`。
- 实现：`src/analysis/voice_explainer.py`；`src/voice/adapter.py` 通过独立子进程调用，失败不影响预测。
- 验证（本次运行 5/5 演示样本）：解释模型 `decision_logit` 与 `decision_function` 一致性误差 **0**；Σ贡献+截距误差 ≤1e-6；`score_0_100` 与 CLI 输出一致（66.9 等），模型 `classes_=[0,1]`，映射 HC=0/PT=1；`missing_indicators=[]`（本模型无缺失指示特征）。
- z 值来自训练集 `StandardScaler` 参数，**只表示相对训练集分布的位置**；不是临床异常。

### 6.2 EEG

- 数学定义：`z=(x-scaler.mean_)/scaler.scale_`；`contribution_i=coef_i×z_i`；`Σcontribution+intercept=decision_function`；score 即 logit，不是概率。
- 实现：`src/analysis/eeg_explainer.py`；`src/eeg/predict.py` 直接复用同一次推理的模型/特征。
- 验证（本次 5/5）：解释 `coefficients` 与 `model_metadata.json.coef` 完全一致；intercept 一致；Σ贡献+截距与 `decision_function` 误差 ≤1e-6（多数为 0）；76 个特征顺序与 metadata 一致；频段/导联汇总为贡献之和。
- z 值同样只是训练集相对位置；无临床参考范围。

### 6.3 解释边界与产品表述

- 代码/文档/UI 均声明：贡献是线性模型权重×标准化值，不是因果/医学机制；无临床诊断；分数不是患病概率；双模态不融合、不判断一致性。检查 `README`、`docs/DATA_AND_MODEL_SPEC.md`、`frontend/src/views/ReportView.vue`、`src/analysis/research.py` 未发现相反的过度声明。
- **解释数学本身：PASS**；**解释的医学/科学意义：不能由特征贡献推导**。模型即使数学解释正确，也不能弥补第 3 节的采集格式混杂问题。

---

## 7. 风险清单（P0/P1/P2）

| 编号 | 级别 | 问题 | 证据位置 | 实际影响 | 建议处理 |
|---|---|---|---|---|---|
| P0-1 | **P0（科学有效性）** | EEG 采集格式混杂：20/22 通道与 archive 标签高度相关；仅通道数规则 BACC 0.890，metadata-only hold-out BACC 0.929；同格式 20ch BACC 0.529（HC 仅 5 人） | `docs/EEG_DATA_LEAKAGE_FORMAT_AUDIT.md` §5–§7；`model_metadata.json.within_format_exploratory` | 现有 EEG 测试 BACC 0.714/AUC 0.837 不能证明抑郁相关信号；性能可由格式解释 | 停止把 EEG 指标作为能力声明；做格式平衡数据/外部验证；产品保留研究演示边界（已执行） |
| P0-2 | P0（科学有效性，同源） | EEG 标签来自目录名前缀，非临床诊断；README 34/64/论文 53/本地 56 计数不一致 | `preprocess.py` `load_archive_label`；`audit.json`；README；frozen spec L74 | 标签噪声/错误无法量化；档案标签可能包含非 MDD 或错标 | 获取权威数据字典/标签来源；做标签审计；把 archive_MDD 严格作为档案标签披露 |
| P1-1 | P1 | 语音无独立验证：唯一第 5 折已被查看；无外部数据；无 CI/校准；训练/测试是否为唯一自然人未验证 | `androids_screen_v2.py` L101–132；模型 report note；本机无 fold-lists | 0.848 AUC 等不能作为本产品/本团队的独立可复现指标 | 获取官方 fold 列表/语料，核验人级唯一性；找外部留出集；重复评估并报告 CI/校准 |
| P1-2 | P1 | 5 份语音演示样本 fold 归属未知；模型 metrics 无法本地复算 | 本机无 Androids 语料/fold 文件；`internal_mapping.json` 无 fold | 演示 4/5 可能来自训练集，不能当作泛化证据 | 交付方补充 fold/身份映射；演示样本只从测试折选；本地记录 fold 归属 |
| P1-3 | P1 | EEG 测试集仅 14 人，BACC 95% CI [0.478,0.938]；演示样本全部来自测试集；同格式样本不足 | metadata；demo_index/split；EEG 专项报告 | 指标不稳定，演示与测试不独立；同格式不可评估 | 增加格式平衡样本/外部验证；演示只作为 UI 示例，不用于评估 |
| P1-4 | P1 | 语音指标来自组员 bundle，无法复算；`train_people` 实为录音条数 | 模型 report；代码 L127–129；本机无语料 | 文档中的“people”语义不精确，独立审查不可完成 | 修正文档语义；保留 per-record 测试 CSV；发布可复现实验记录 |
| P2-1 | P2 | EEG “0% 伪迹”只是幅度阈值（150 µV/250 µV ptp）结果，不是综合伪迹剔除 | `PREPROCESS_CONFIG`；运行时 150/150 | 可能把含眼电/肌电的 epoch 视为干净 | 增加 ICA/肌电/眼电检测或明确标注“幅度阈值内干净” |
| P2-2 | P2 | 语音特征阈值/MFCC 配置自定义，无敏感性分析；MFCC 特征医学意义未验证 | `voice_screen.py` L20–68 | 特征稳定性/可重复性未知 | 做参数敏感性分析；与标准库对比；不赋予医学含义 |
| P2-3 | P2 | 两个模型分数未校准；阈值（语音 50、EEG 0）为约定值 | adapter；训练代码 evaluate 0.5 | 用户可能误读为概率/临床阈值 | 提供校准分析；UI 继续明确“不是概率”；不做临床阈值解释 |
| P2-4 | P2 | sklearn 1.9.0 训练、本机 1.9.1 加载（版本警告） | 加载模型日志 | 长期可复现性风险 | 锁定依赖版本；保存 environment/lockfile |
| P2-5 | P2 | 演示样本结果为 4/5、3/5，不是评估指标；EEG 演示 5/5 来自测试集 | demo_index；internal mapping | 易被误读为准确率 | 文档明确演示=示例；不用于性能结论 |
| P2-6 | P2 | 语音原始语料/模型训练产物未随仓库交付；训练不可复现 | `VOICE_MODULE_STATUS.md` L80/L166 | 无法独立复现/审计语音训练 | 交付方提供受控数据访问/训练记录/hash |

**无 P0 安全/隐私/功能崩溃问题**；P0-1/P0-2 是科学有效性问题（产品已用研究性表述降低误用风险，但不能视为已验证模型）。

---

## 8. 最小修复建议（本轮不实施）

1. **EEG（最高优先）**
   - 不将元数据候选组重新当作近重复泄漏；如需 group-aware 评估，只按信号级 CONFIRMED 的组处理。重点转为采集格式分层与外部验证。
   - 按采集格式（20ch/22ch）分层报告测试指标；不要只报告混合 BACC。
   - 在模型卡/README/UI 中把 EEG 结果明确标为“档案标签分类的研究演示，未证明疾病特异性信号”；不要在文案中出现“识别 MDD”等表述（当前产品已基本做到，需保持）。
   - 若不能重新训练/评估，至少把 P0-1 作为已知限制公开，不将 0.714/0.837 作为模型能力结论。
2. **语音**
   - 由交付方提供 `fold-lists.csv`、逐样本测试 CSV、数据许可说明与模型训练环境；核验同一自然人只出现一次。
   - 用真正未参与任何选择的独立留出集评估；报告 CI 与校准；演示样本明确标出 fold 归属（只从测试折选）。
3. **数据/标签**
   - 建立 participant 级审计表：来源、标签依据、重复/近重复组、格式、可用性；对标签做人工/文献复核。
4. **解释与评估**
   - 保持现有系数贡献/z 计算（已验证）；增加校准分析、特征敏感性分析；不把 z/贡献解释为医学异常。
5. **工程**
   - 锁定 sklearn/numpy 版本；保存完整 metrics/CI/混淆矩阵/数据版本。

---

## 9. 下一阶段开发优先级

| 优先级 | 任务 | 原因 |
|---|---|---|
| **P0** | EEG 采集格式混杂修复/重新评估（或明确停止把 EEG 指标作为能力声明） | 当前测试指标不可信；影响产品科学定位 |
| **P0** | 更新模型卡/产品文案，明确两个模型均为研究演示、未独立验证、不能用于诊断 | 降低误用风险（已补科学有效性提示） |
| **P1** | 语音独立验证资源（fold/CSV/语料/环境）与指标复现 | 目前语音指标只能引用组员报告 |
| **P1** | EEG 标签与 participant 计数权威化（34/64/53/56 差异） | 标签可靠性是评估前提 |
| **P1** | 两个模型概率校准、阈值与置信区间分析 | 当前分数/阈值不适合概率解释 |
| **P2** | 伪迹检测增强、特征敏感性、演示样本独立性 | 提升长期可信度 |

---

## 附：本次审查使用的关键证据/命令

- 模型加载与结构：`joblib.load` 检查 Pipeline/classes/coef/intercept、SHA-256。
- 语音指标：模型 bundle `report` + 由 confusion matrix 推导 precision/F1/CI（无 CI）。
- EEG 指标：`models/eeg/model_metadata.json` + `data/eeg/processed/test_predictions.csv` 独立复算（14/14 一致）。
- 数据划分：`data/eeg/processed/split.json`（train/test 不相交；demo 5/5 在 test）。
- 泄漏：以 `docs/EEG_DATA_LEAKAGE_FORMAT_AUDIT.md` 的信号级结论为准：2 组精确重复（已排除），9 组 REJECTED，确认跨 train/test 信号重复组 0。
- 标签：`load_archive_label()` 代码 + `participants.tsv` 无诊断字段 + `audit.json.notes`。
- 解释：直接调用 `src.analysis.voice_explainer` / `eeg_explainer` 对 10 个样本计算 Σ贡献+截距 vs decision_function（误差 0/≤1e-6）。
- 数据完整性：58 个 EDF SHA-1 与 manifest 全一致。

**审查结论：** 工程链路和解释数学 **PASS**；EEG 可靠性与评估 **FAIL（P0，科学有效性）**；语音独立验证 **NOT VERIFIED/部分验证（P1）**；产品无融合/无临床诊断声明的边界 **PASS**。本轮未修改任何代码、模型、数据、API、UI 或 PDF，等待项目负责人审查。
