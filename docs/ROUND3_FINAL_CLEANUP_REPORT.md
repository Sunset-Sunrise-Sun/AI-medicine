# Round 3 — 最终合并前修订报告（文档准确性 / 隐私 / 验收口径）

- 日期：2026-11-28
- 修复分支：`fix/round3-final-cleanup`（从 Round 3 HEAD `4a4f2de` 创建）
- 清理提交 SHA：`0875c40a1e923b6e5a07459fac99a16b15da3281`
- 本报告为随后追加的文档提交（最终 HEAD 以远程分支 `fix/round3-final-cleanup` 为准）
- 结论：**PASS** —— 本任务列出的文档准确性、隐私与验收口径问题已全部修正；未触碰冻结方案、模型算法、数据处理流程与产品页面。

> 本轮只修正公开交付内容的准确性，不重做任何已完成的开发功能。

---

## 1. 任务范围

| 任务 | 内容 | 结果 |
|---|---|---|
| A | 修正 PDF 图表验收口径（文档 + `verify_pdf.py` 语义） | 完成 |
| B | 清理公开文档中的受试者编号与内部样本映射 | 完成 |
| C | 清理机器专属路径 | 完成 |
| D | 修正 README 过时状态描述 | 完成 |
| E | 独立审查报告保持本地、公开摘要脱敏 | 完成 |
| — | 全量扫描、测试、差异检查、提交推送 | 完成 |

---

## 2. 逐文件修改情况

### 2.1 `README.md`

- 修改前：`实际生成了 3 页 A4 PDF …（中文正常、四张图表完整、无截断/空白页 …）` —— 与实际不符（语音未就绪，只有两个 EEG 真实图表）。
- 修改后：拆为两条准确表述：
  - 综合摘要卡片 + **两个 EEG 真实图表**（19 导联波形、四频段功率）；
  - **语音真实波形与真实频谱显示「暂不可用」占位**，不计为真实图表；语音资源到位前双模块成功 PDF 为 BLOCKED。
- 删除过时段落：
  - 「本仓库当前先存放冻结规格与实施约束…」；
  - 「开发开始前必须确认：1… 2… 3…」旧前置步骤。
- 保留：项目简介、三页面说明、本地运行步骤、PDF 导出说明、EEG 数据来源、语音 BLOCKED 状态、非临床诊断声明、当前未解决问题。

### 2.2 `docs/ROUND1_REPORT.md`（隐私清理）

| 修改前 | 修改后 |
|---|---|
| `64` 个 ID —— `sub-HS*` 30 个、`sub-MDDS*` 34 个 | `64` 个 participant ID，按命名前缀分两组（健康对照 30、MDD 档案 34），不保留具体编号 |
| `sub-HS*` → `archive_HC`、`sub-MDDS*` → `archive_MDD` | 以命名前缀表示档案分组，不出现编号字面量 |
| 6 名无 EC 记录（逐个列出 `sub-…` 编号） | 只保留 **6 名**，不保留具体编号 |
| 重复记录表（两组 ID + sha1 前缀 + 保留/排除对象） | 保留「**2 组**完全相同记录、共排除 **2 条**」；具体编号与哈希仅本地审计，不公开 |
| 演示样本表含「内部受试者」列（EEG-01..05 → 真实编号） | 删除该列；保留 EEG-01..05、档案标签、预测、分数、正确性；明确「公开报告不含演示编号与真实编号的映射」 |

保留未动：真实实验指标、混淆矩阵、训练/测试人数统计、数据集来源与 DOI、实验方法、模型限制与混杂风险。

### 2.3 `docs/ROUND2_IMPLEMENTATION_REPORT.md`

- `当前目录 | D:\医+AI\AI-medicine` → `$PROJECT_ROOT`（仓库根目录）。

### 2.4 `docs/ROUND3_IMPLEMENTATION_REPORT.md`（PDF 口径）

- §1 表格「PDF 图表 PASS」→ 拆分为「两个 EEG 真实图表 PASS；语音波形/频谱 BLOCKED 占位」。
- 原「四张图表 PASS（四个区块齐全）」→ 改为分项：
  - `图表区块标题（4 个）` PASS，并注明**标题存在 ≠ 图表已绘制**；
  - `EEG 多导联波形` PASS（19 电极名/时间轴/µV + 逐页图像）；
  - `EEG 四频段功率` PASS（四频段 + 真实数值 + 逐页图像）；
  - `语音真实波形` / `语音真实频谱` **BLOCKED**（占位，不计为真实图表）。
- 新增 §4.4「图表与 PDF 验收口径（统一）」7 行状态表（摘要卡片 PASS、两个 EEG 图 PASS、语音两项 BLOCKED、部分报告 PDF PASS、双模块成功 PDF BLOCKED），并说明校验脚本的标题检查边界；原「两种场景」顺延为 §4.5。

### 2.5 `docs/ROUND3_ACCEPTANCE_REPORT.md`（PDF 口径 + 审查脱敏）

- 验收表 #4 改为「PDF 图表：EEG 多导联波形 + 四频段功率 PASS」；#5 改为「PDF 图表：语音真实波形 + 真实频谱 BLOCKED，占位不计为真实图表 PASS」。
- #13 改为「PASS（分项见 §3.1）」并注明语音两项为 BLOCKED 占位。
- §3.1 增加「**标题存在不等于图表已绘制**」说明，并新增 3.1.1 7 行统一验收口径表。
- 删除本机审查目录绝对路径（`D:\医+AI\_review3\`），改为「本地临时审查目录（不进入 Git）」；保留脱敏审查摘要、测试数量、P1 修复情况与最终验证结果。

### 2.6 `docs/VOICE_MODULE_STATUS.md` / `reports/voice_round1_status.md`（机器路径）

- 所有 `Get-ChildItem D:\医+AI …`、`Get-ChildItem D:\ …`、`Test-Path F:\` 等本机盘符命令，改为通用变量：
  - `$PROJECT_ROOT`、`$HOME`；上游 README 示例数据盘改为文字说明「本机不存在该示例盘」。
- 保留有实际价值的运行命令与结论（0 个模型/录音、无法重训、未经许可不得替代数据）。

### 2.7 `scripts/delivery/verify_pdf.py`（核心语义修正）

| 修改前 | 修改后 |
|---|---|
| `four_chart_sections`：只检查四个标题是否出现，易被误读为「四张真实图表通过」 | `chart_section_headings_present`：明确「仅检查四个图表**区块标题**存在，不代表图表已绘制」 |
| 未区分 EEG 文本证据与语音占位 | 新增 `eeg_waveform_text_evidence`（19 电极名）、`eeg_band_power_text_evidence`（四频段名） |
| 语音未就绪未单独校验 | 新增 `voice_not_ready_placeholders_present`：按「标题 → 下一次 EEG 标题」区间检查两个占位提示；新增 `voice_real_charts_not_claimed`，明确占位不计真实图表 |
| 输出无图表级结论 | 新增 `chart_acceptance`：摘要卡片 PASS、EEG 两图 PASS_TEXT_EVIDENCE、语音两图 **BLOCKED**、部分报告 PDF PASS、双模块成功 PDF **BLOCKED** |
| `all_pass` 含义含糊 | 新增 `all_pass_scope`：自动化仅做文本/几何检查，真实绘制由逐页图像确认；语音占位永不记为真实图表 PASS |

实测输出（对现有部分报告 PDF）：
`all_pass=true`；`chart_acceptance` = 摘要 PASS、EEG 波形/频段 PASS_TEXT_EVIDENCE、语音波形/频谱 **BLOCKED**、部分报告 PDF PASS、双模块成功 PDF **BLOCKED**。

### 2.8 其他小幅清理（测试/示例，非产品功能）

- `scripts/eeg/predict_one.py`：示例命令中的真实受试者路径 → `<participant_id>` 占位符。
- `tests/test_eeg_pipeline.py`：重复记录测试由「精确断言两个具体受试者编号」改为「断言恰好 2 条被排除且不在特征集中」——验证强度不变，不再包含编号字面量。
- `backend/tests/test_api.py`：移除机器专属正则 `r"D:\\医"`（已有通用盘符检测）；合成夹具 `sub-MDDS13` → `sub-EXAMPLE01`。
- `frontend/tests/report.spec.js`：合成夹具 `sub-MDDS13` → `sub-EXAMPLE01`。

> 以上测试改动仅替换合成夹具/断言方式，未改变任何产品代码、模型、算法、数据处理或页面。

---

## 3. 受试者 ID 扫描结果

| 扫描项 | 命令 | 结果 |
|---|---|---|
| Git 跟踪 Markdown 中的 `sub-HS` / `sub-MDDS` | `git grep -n -E 'sub-(HS|MDDS)' -- '*.md'` | **0 命中** |
| 全部 Git 跟踪文件中的**具体**编号（带数字） | `git grep -n -E 'sub-(HS[0-9]+|MDDS[0-9]+)'` | **0 命中** |
| 演示编号与真实编号映射 | 人工检查 `docs/ROUND1_REPORT.md` §4 | 已删除映射列与映射说明 |
| 内部映射文件是否入库 | `git ls-files` 检查 `demo_index` / `manifest.csv` / `split.json` | **未跟踪**（仅本地 `data/`，已 gitignore） |

说明：非公开的算法代码仍保留数据集的 participant-ID 命名前缀常量（`sub-` 前缀分组判断，属于解析逻辑），以及测试中的泄漏检测正则；它们不是受试者编号或样本映射，也不出现在公开文档中。

---

## 4. 本机路径扫描结果

| 扫描项 | 命令 | 结果 |
|---|---|---|
| Markdown 中的盘符路径（排除 URL / 127.0.0.1） | `git grep -n -E '[A-Za-z]:[\\/][^/]' -- '*.md'` + 过滤 | **0 命中** |
| Markdown 中的本机项目路径片段 `医+AI` | `git grep -n '医+AI' -- '*.md'` | **0 命中** |
| Markdown 中的本地审查目录 `_review3` | `git grep -n '_review3' -- '*.md'` | **0 命中** |
| 命令中的通用变量 | `$PROJECT_ROOT` / `$HOME` | 已统一 |

---

## 5. PDF 验收语义修正说明

- **修正前问题**：`four_chart_sections` 仅检查四个标题是否存在，无法证明四张真实图表已绘制；且在某些表述中容易被解读为「四张真实图表全部 PASS」。
- **修正后**：
  1. 标题检查命名为 `chart_section_headings_present`，并在 detail 中明确「不等于图表已绘制」。
  2. EEG 两张真实图表分别以「19 电极名 / 四频段」文本证据 + 逐页渲染图像确认，标记为 `PASS_TEXT_EVIDENCE`（不是纯标题检查）。
  3. 语音两项在资源缺失时只检查「暂不可用」占位（按图表区块区间定位），标记 `BLOCKED`，并有 `voice_real_charts_not_claimed` 防止误记为真实图表 PASS。
  4. `chart_acceptance` 输出固定 7 项状态；`all_pass_scope` 明确自动化边界。
- **未引入复杂 PDF 图像识别**，符合任务要求。

---

## 6. 测试执行结果

| 命令 | 结果 |
|---|---|
| `python -m pytest backend/tests -q` | **17 passed** |
| `python -m unittest discover -s tests` | **16 passed** |
| `cd frontend && npm test` | **20 passed, 1 skipped**（live 用例需 `LIVE_API_BASE`） |
| `python scripts/delivery/verify_pdf.py …`（现有部分报告 PDF） | **all_pass=true**；`chart_acceptance` 中语音两项为 BLOCKED、双模块成功 PDF 为 BLOCKED |

---

## 7. Git 状态

- 分支：`fix/round3-final-cleanup`（基于 `4a4f2de`）
- 清理提交：`0875c40a1e923b6e5a07459fac99a16b15da3281`
- 本报告为随后追加的文档提交；最终 HEAD 以远程分支为准
- 冻结方案文档：**未修改**
- 产品代码（`frontend/src`、`backend/app`、`src/`）：**未修改**（`git diff 4a4f2de -- frontend/src backend/app src` 为空）
- 未提交任何 PDF / EDF / WAV / PKL / JOBLIB / 模型权重 / 受试者映射
- `reports/audit/` 仍保持 Git 忽略，未进入仓库
- `main`、Round 2 分支未修改；未创建或合并 PR

---

## 8. 尚未解决的问题（非本轮范围）

1. **语音模型 `androids_model_v2.pkl` 与 5 份 WAV 仍未交付** → 语音真实波形/频谱、语音五样本真实推理、双模块成功 PDF、真实双模块并行均为 BLOCKED。
2. 真实单模块超时仍为模拟验证（NOT VERIFIED）。
3. 打印对话框「手动另存为 PDF」步骤未自动化（以打印媒体与 CDP 打印管线等价验证）。
4. 浏览器兼容性仅验证 Microsoft Edge。
5. 受试者唯一性残余风险（Round 1 记录，属研究局限，非本轮文档问题）。

---

## 9. 结论

**PASS** —— Round 3 最终合并前的文档准确性、隐私与验收口径问题均已修正：

- 公开文档不再包含具体受试者编号、内部样本映射或机器专属绝对路径；
- PDF 验收不再把「标题存在」等同于「真实图表存在」，语音占位不再被计为真实图表 PASS；
- README 与当前实际交付一致；
- 冻结方案、模型算法、数据处理流程与产品页面均未改动；
- 全部测试与 PDF 校验通过；改动范围仅限文档、测试夹具与校验脚本。

本轮结束后停止开发，等待项目负责人最终审查。
