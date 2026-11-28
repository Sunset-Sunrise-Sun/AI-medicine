# AI+医学双模态辅助分析平台

> 项目方案冻结版本：2026-11-27  
> 交付目标：2026-11-28 晚间完成可本地运行、可完整演示、可导出 PDF 的研究演示原型。

本项目是一个面向 AI+医学比赛的轻量级网页演示系统。用户从预置样本中选择语音与 EEG 数据，系统并行运行两个独立模型，并在一份简洁的医学报告中展示结果和可视化。

**重要定位：** 本项目是研究演示原型，不是临床诊断工具。语音模型输出 Androids 数据集中的混合患者组 PT / 健康对照 HC 分类结果；EEG 模型输出 NEMAR 数据集档案标签 MDD / HC 的研究性分类结果。两种结果独立呈现，不生成未经验证的综合患病概率。

## 冻结方案

- 本地运行；Vue 3 + Vite 前端，FastAPI 后端。
- 仅三个页面：首页、综合分析、综合报告。
- 预置语音样本 5 份、EEG 样本 5 份；不支持现场采集和用户上传。
- 两个模型并行运行、独立输出，最后汇总到一份报告。
- 报告为单页滚动式医学报告，简洁、少字、以可视化为主。
- 固定六项交付：综合摘要结果卡片、语音波形图、语音频谱图、EEG 多导联波形图、EEG 四频段功率图、PDF 导出。
- 不做用户登录、数据库、历史任务、实时设备连接、模型概率融合或额外可选图表。

## 文档入口

| 文档 | 内容 |
|---|---|
| [产品规格与冻结决策](docs/PRODUCT_SPEC.md) | 产品定位、页面、用户流程、固定功能范围 |
| [数据与模型规范](docs/DATA_AND_MODEL_SPEC.md) | 语音项目接入、NEMAR 数据、训练与解释边界 |
| [开发计划](docs/DEVELOPMENT_PLAN.md) | 三轮正式开发、分工、依赖与交付顺序 |
| [验收标准与风险](docs/ACCEPTANCE_AND_RISKS.md) | 功能验收、数据质量、隐私与交付风险 |
| [Round 1 实施报告](docs/ROUND1_REPORT.md) | EEG 数据/训练/指标/混杂审查与语音接入状态 |
| [Round 2 实施报告](docs/ROUND2_IMPLEMENTATION_REPORT.md) | 前后端集成、真实推理结果、测试与启动方式 |
| [Round 3 实施报告](docs/ROUND3_IMPLEMENTATION_REPORT.md) | PDF 导出、端到端回归、Windows 交付与最终实现记录 |
| [Round 3 验收报告](docs/ROUND3_ACCEPTANCE_REPORT.md) | 逐项验收结论（PASS/FAIL/BLOCKED/NOT VERIFIED）与证据 |
| [本地 API 文档](docs/API.md) | FastAPI 接口、示例响应、错误码 |
| [统一接口契约](docs/INTERFACE_CONTRACT.md) | 两个模型的统一输出字段定义 |
| [语音模块状态](docs/VOICE_MODULE_STATUS.md) | 语音 V2 模型与真实样本的接入状态 |
| [Round 4 实施报告](docs/ROUND4_IMPLEMENTATION_REPORT.md) | 语音 V2 真实接入、五样本推理、前端/PDF 与端到端验收 |
| [Round 5 实施报告](docs/ROUND5_INTERPRETABILITY_REPORT.md) | 双模态模型解释、研究性分析、假设性配对与报告升级 |
| [Round 6 实施报告](docs/ROUND6_REPORT.md) | 最终界面精简、首屏结论、特征折叠与 PDF 分页优化 |
| [Round 7 实施报告](docs/ROUND7_UI_REPORT.md) | 五大模块卡片化布局、真实浏览器视觉验证与 PDF 卡片保留 |
| [Round 7.1 PDF 分页报告](docs/ROUND7_1_PDF_REPORT.md) | 主卡片整页、图表组完整性、PDF 分页修复 |
| [模型可靠性审查](docs/MODEL_RELIABILITY_AUDIT.md) | 模型/数据/评估/解释审查与 P0/P1/P2 风险 |
| [EEG 泄漏与格式专项验证](docs/EEG_DATA_LEAKAGE_FORMAT_AUDIT.md) | 信号级近重复复核、metadata 基线、同格式复核与 NO-GO 结论 |

## 当前状态

**Final Release 科学有效性同步（2026-11-29）：EEG 当前分类性能研究为 NO-GO（仅保留研究演示、信号可视化与数据审计能力）。**

- **近重复结论已更正**：11 组元数据候选经信号级复核，2 组为已排除的精确重复对，其余 9 组 REJECTED；**未发现确认的跨 train/test 信号重复**，此前的 11/14 数字不再作为泄漏统计。
- **EEG 采集格式混杂（P0）**：20/22 通道与 archive 标签高度相关；仅通道数规则 BACC 0.890（56 人），metadata-only hold-out BACC 0.929；同格式 20ch BACC 0.529（HC 仅 5 人），22ch 仅 1 个 MDD，无法可靠评估。
- **BACC 0.9046** 是外部论文转述值，**不是本项目实测**，本地无法确认其样本/特征/划分。
- **语音模块**：已完成真实 V2 推理接入；官方第五折指标尚未在本项目本地独立复算；5 份演示样本不构成独立准确率评估。
- 报告页 02/03 卡片已加入科学有效性提示；完整证据见专项报告。

**Round 7（五大模块卡片化布局补救）已完成。** 五个主模块为真实白色主卡片，内部浅灰子卡片；Round 7.1 完成 PDF 分页修复：完整报告 5 页、部分报告 4 页，五个主卡片各自完整成页，图表组不再拆分。

- 主卡片：页面背景 `#f1f4f8`；卡片 `#ffffff`、`1px solid #dce4ee`、圆角 14px、桌面内边距 24px、间距 22px、无阴影。
- PDF：完整 5 页、部分 4 页，`all_pass=true`；02/03 元信息不再孤立，04 语音/EEG 图表组完整；网页与 PDF 卡片边界一致。
- 测试：后端 26、Python 36、PDF 16、前端 22 passed + 1 skipped、Live API 23、E2E 5/5（最终同步后复跑）；模型、预测、API 未改变。

**Round 6（最终界面精简与报告优化）已完成（历史记录）。结论 PASS：报告由 9 区块整合为 5 个主要区域，首屏突出本次分析结论；保留全部模型解释与 5 项可视化；PDF 重新分页；未改模型、算法、阈值、预测结果或 API。**

- 页面：01 本次分析结论（两模型标签/分数/关键特征/研究观察/假设性配对提示）→ 02 语音模型分析 → 03 EEG 模型分析 → 04 信号可视化（语音组/EEG 组可折叠）→ 05 研究方法与局限。
- 解释：默认 Top 3 正向/负向贡献，其余可展开；MFCC/RMS/基频/停顿与导联/频段/相对功率使用轻量说明；数据未删除。
- 视觉：减少卡片堆叠与边框，统一字号/间距，蓝白色系；桌面与 390px 窄屏均无横向溢出；图表分组可展开/收起。
- EEG 口径：原始记录 300 秒；2 秒分段共 150 段（EEG-01 全干净）；模型使用完整记录的干净分段，图表仅展示前 10 秒；页面已分别标注。
- PDF：完整报告 4 页 A4、部分报告 4 页 A4，均 `all_pass=true`；逐页检查无空白页/截断/重叠。
- 测试：后端 26、Python 36、PDF 16、前端 22 passed + 1 skipped、Live API 23 passed、E2E 5/5；预测与特征贡献不变。

**Round 5（双模态模型解释与研究性分析）已完成（历史记录）。结论 PASS：新增特征贡献、研究性分析、假设性配对与 9 区块报告。**

- 语音解释：21 维特征按实际 `features()` 顺序命名；基于 `SimpleImputer(median) → StandardScaler → LogisticRegression` 计算 `贡献 = 系数 × 标准化值`，并验证 `Σ贡献 + 截距 = decision_function`（5/5 样本一致性误差 0）。
- EEG 解释：模型真实输入为 19 导联 × 4 频段相对功率（76 维，channel-major）；报告中的四频段功率图即模型输入；按系数贡献可汇总到频段与导联（5/5 样本一致性误差 0）。
- 报告结构：综合摘要与研究观察 → 语音模型分析 → EEG 模型分析 → 假设性双模态配对 → 5 项原始可视化 → 研究局限；明确标注「假设性配对，不代表同一受试者」，不做分数融合或联合概率。
- 不变性：五份语音预测（PT/PT/HC/HC/HC，66.9/69.7/12.6/42.0/41.3）与 EEG-01..05 决策分数逐位不变；分类阈值与 API 既有字段不变，仅新增 additive 解释字段。
- PDF：完整报告 6 页 A4、部分报告 5 页 A4，均通过 `verify_pdf`（full/partial 场景）与逐页渲染检查，网页与 PDF 内容一致。
- 测试：后端 26、Python 36、PDF 16、前端 21 passed + 1 skipped、Live API 22 passed、E2E 5/5、EEG 回归 ALL PASS。

**Round 4（语音 V2 模型真实接入）已完成（历史记录）。结论 PASS：语音真实推理贯穿后端、前端、PDF 与端到端流程，EEG 回归保持不变。**

- 模型：`androids_model_v2.pkl` SHA-256 与交付值一致（`2ce1b194…683c`）；组员 V2 代码（`androids_screen_v2.py` + `voice_screen.py`）以只读方式调用，未修改、未重训、未替代。
- 语音真实推理：5 份真实意大利语 WAV（16-bit PCM / 单声道 / 44.1 kHz）逐一跑通 V2 CLI 并输出 PT/HC 与 0–100 分数；**4/5 与内部标签一致（仅聚合披露，不指明样本与映射关系）**；其中 1 份样本检测到削波风险（约 0.078%，峰值满幅）并如实保留警告，未修改原始文件。
- 前端：样本页显示 5 份语音样本（仅「语音样本 01–05」，不暴露原始文件名、受试者编号或标签）；报告页展示 PT/HC、模型分数、真实语音波形与真实频谱。
- PDF：完整报告 3 页 A4，含语音真实波形、语音真实频谱、EEG 19 导联波形、EEG 四频段功率；文本 + 渲染页校验通过（`scenario=full`）。
- 测试：后端 23、Python 32（Round 1 16 + PDF 16）、前端 20 passed + 1 skipped、前端构建成功；浏览器 E2E 逐一选择 5 份语音样本全部通过；EEG 5 样本回归逐位一致。
- 数据安全：WAV / PKL / ZIP / 内部映射仅本地保存（`.gitignore` 排除），未提交 GitHub。

**Round 3（最终交付、PDF 与端到端验收）已完成（历史记录）。结论 PARTIAL PASS：当时语音资源未交付，语音图表与「双模块成功」PDF 为 BLOCKED；该状态已被 Round 4 取代。**

- PDF：报告页提供「导出 PDF」，使用浏览器打印样式；Round 3 时实际生成 3 页 A4 部分报告并逐页检查。
- Round 3 报告图表状态（历史）：综合摘要卡片 + 两个 EEG 真实图表 + 语音未就绪占位；Round 4 已补齐语音真实波形/频谱与双模块成功 PDF。

**Round 2（前后端集成）已完成核心产品链路。结论 PARTIAL PASS：EEG 真实推理已贯穿前后端；语音模块因资源未交付，按契约返回未就绪，整体报告标记为「部分分析」。**

- 后端：FastAPI（`backend/`），`GET /api/health`、`GET /api/samples`、`POST /api/analyze`；两个模块独立、双模块就绪时并行；返回前过滤内部字段与本地路径，并用 `src/common/contract.py` 校验契约。
- 前端：Vue 3 + Vite（`frontend/`），仅三个页面（首页 / 样本选择 / 综合报告）；报告严格按固定顺序展示综合摘要、语音波形、语音频谱、EEG 19 导联波形、EEG 四频段功率五项内容；语音未就绪时显示简洁未就绪状态，不使用假图或假分数。
- 真实推理：五份 EEG 样本（EEG-01..05）经后端返回的决策分数与 Round 1 保存值逐位一致。
- 语音：保留 `src/voice/adapter.py`，未修改组员算法；缺少模型/音频时返回 `status="failed"` + `MODEL_MISSING`，不生成语音预测，也不阻塞 EEG。
- 本地启动：`start_local.bat`（一键构建前端并启动 `http://127.0.0.1:8000`），无需数据库 / Docker / 云服务。

**Round 1（数据与模型真实运行）已完成，结论 PARTIAL PASS。** 详见 [Round 1 实施报告](docs/ROUND1_REPORT.md)、[统一接口契约](docs/INTERFACE_CONTRACT.md)、[语音模块状态](docs/VOICE_MODULE_STATUS.md)。

- EEG：已从 NEMAR nm000114 v1.0.0 真实下载闭眼静息态数据（58 份 EDF，去重后 56 名受试者），完成质量检查、受试者级划分、四频段相对功率特征、Logistic Regression 真实训练与测试、单样本真实推理、5 份演示样本、技术元数据混杂审查。模型与数据仅保存在本地（`data/`、`models/` 已被 `.gitignore` 排除）。
- 语音：组员 V2 代码可在本机导入运行，依赖已满足；但**已训练模型文件与 5 份合规 WAV 均未交付**，单 WAV 真实预测处于 BLOCKED，未使用任何替代模型或合成音频。调用适配器与错误处理已完成。
- 统一接口：`src/common/contract.py` 已实现并测试，两个模块各自独立返回，不融合分数。

### 本地启动（产品原型，Windows）

```bat
:: 一次性：安装依赖并构建前端
python -m pip install -r requirements.txt
scripts\build_frontend.bat

:: 一键启动（构建检查 + 启动，浏览器打开 http://127.0.0.1:8000）
start_local.bat

:: 或手动启动后端（若已构建前端，FastAPI 同时提供页面与 API）
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

开发模式（前端热更新，`/api` 由 Vite 代理到 8000）：

```bat
cd frontend
npm install
npm run dev        :: 打开 http://127.0.0.1:5173
```

测试：

```bat
python -m pytest backend/tests -v
cd frontend && npm test
```

### 运行环境（已验证）

| 项目 | 版本 |
|---|---|
| 操作系统 | Windows 11（本地运行，无 Docker） |
| Python | 3.14.7 |
| Node.js / npm | 24.19.0 / 11.17.0 |
| Python 依赖 | 见 `requirements.txt`（fastapi 0.142.2、uvicorn 0.54.0、numpy 2.5.3、scipy 1.18.1、scikit-learn 1.9.1） |
| 前端依赖 | 见 `frontend/package.json`（Vue 3 + Vite 6 + vue-router） |
| 本地地址 | http://127.0.0.1:8000（构建后由 FastAPI 同时提供页面与 API） |

### 导出 PDF

1. 启动本地服务，进入「综合分析」页选择 EEG 样本并点击「开始综合分析」。
2. 进入「综合报告」页后，点击报告页的「导出 PDF」按钮（调用浏览器打印）。
3. 在浏览器打印对话框中，目标选择「另存为 PDF」，纸张 A4、纵向、边距默认，勾选「背景图形」以保证图表颜色，然后保存。
4. 打印样式会自动隐藏顶部导航、页脚以及「导出 PDF / 重新选择样本」等交互控件，只保留报告内容；报告区块与图表设置为不可分页截断。

> 生成文件默认保存到本地（本仓库不提交 PDF）；自动化生成与校验脚本见 `scripts/delivery/`。

### 当前未解决的问题

1. 语音模型是 Androids 混合患者组（PT）vs 健康对照（HC）的研究用模型，**不是单相 MDD 专项分类器**，输出分数不是患病概率，不构成临床诊断。
2. 5 份演示样本中有 1 份检测到削波风险（约 0.078% 样本满幅；具体样本编号与内部标签映射不在公开文档披露）；模型输出仅作研究演示，原始音频保持不变。
3. 语音训练环境记录为 scikit-learn 1.9.0，本机加载使用 1.9.1（仅有 `InconsistentVersionWarning`，真实预测链路已实测通过）；正式复现建议锁定交付环境版本。
4. 真实模块超时仍为模拟验证（NOT VERIFIED）。
5. 打印对话框「手动另存为 PDF」步骤未自动化（以打印媒体 + CDP 打印管线等价验证）。
6. 浏览器兼容性主要验证 Microsoft Edge；Chrome / Firefox 未单独回归。
7. 受试者唯一性残余风险（见 Round 1 报告 §2.4），与前端交付无关。
8. 特征贡献基于线性 Logistic Regression 的系数×标准化值，只说明模型如何加权输入，**不代表因果关系或疾病机制**。
9. 训练集相对偏离（z 值）仅为分布描述；EEG 无匹配的临床参考范围，不构成“频段异常”的临床判断。
10. 假设性双模态配对没有真实受试者身份对应关系，不能据此判断两个模型一致/不一致，也不能融合为单一结论。

### Round 1 本地运行方式

```bat
python -m pip install -r requirements.txt
python -m scripts.eeg.download_nemar_ec.py          :: 下载 NEMAR nm000114 闭眼静息态子集
python -m scripts.eeg.build_manifest                :: 生成数据清单、去重、质量检查、特征
python -m scripts.eeg.train_eeg                     :: 受试者级训练与测试
python -m scripts.eeg.metadata_baseline             :: 技术元数据混杂审查
python -m scripts.eeg.make_demo_samples             :: 生成 5 份演示样本并真实推理
python -m scripts.eeg.predict_one --sample EEG-01   :: 单样本真实预测
python -m unittest discover -s tests -v             :: 运行测试
```


## 项目原则

1. 已有语音算法只做调用适配，不擅自重写。
2. 真实模型输出与真实实验结果优先，不伪造准确率、预测结果或样本来源。
3. EEG 采集格式与诊断标签存在已发表研究指出的混杂风险；模型结果不能解释为已验证的疾病特异性脑电标志物。
4. 不将语音 PT/HC 与 EEG MDD/HC 合并为统一诊断标签或单一概率。
5. 模型解释仅用于研究性说明：特征贡献不是临床证据，不能推导个体是否患病；假设性配对不代表同一受试者。
6. 本文件夹中的冻结文档是本轮开发的唯一产品范围依据。任何新增页面、功能或架构变更，必须先得到项目负责人明确确认。
