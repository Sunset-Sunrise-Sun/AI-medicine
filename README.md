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
| [语音模块状态](docs/VOICE_MODULE_STATUS.md) | 语音资源缺失说明与交付清单 |

## 当前状态

**Round 3（最终交付、PDF 与端到端验收）已完成。结论 PARTIAL PASS：PDF 导出、EEG 五样本真实回归、三页面端到端、Windows 本地启动与数据安全均通过；语音模块资源仍未交付，语音五样本真实推理与「双模块均成功」的 PDF 场景标记 BLOCKED。**

- PDF：报告页提供「导出 PDF」，使用浏览器打印样式；实际生成了 3 页 A4 PDF 并逐页检查（中文正常、四张图表完整、无截断/空白页、不含导出按钮/API 地址/内部 ID/文件路径）。
- EEG 回归：EEG-01..05 经真实 API 的决策分数与 Round 1 保存值逐位一致；19 导联波形、四频段相对功率、质量信息完整。
- 端到端：真实浏览器中逐一选择 5 份 EEG 样本并点击分析，报告页显示分数一致；重复点击仅 1 次请求；报告刷新后仍可用。
- Windows：`start_local.bat` 一键启动（自动检测前端构建）实测可用；停止/重启后端、前端未构建与模型缺失均给出清晰提示。
- 语音：资源仍未交付，保持 `MODEL_MISSING`，不生成虚假预测；不阻塞 EEG、PDF 与本地交付。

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

本仓库当前先存放冻结规格与实施约束。模型权重、原始 EEG、语音录音、患者报告等本地数据不得提交到公开仓库；具体规则见根目录的 .gitignore。

开发开始前必须确认：
1. 语音同学提供可运行的 Androids V2 模型文件或可复现训练所需的本地数据、代码和运行说明，并提供 5 份合规的 WAV 演示样本。
2. EEG 数据按官方 NEMAR 来源下载、核对版本和许可、完成受试者去重及采集元数据审查。
3. 两个模型都能在本地独立完成单样本推理，再进入前后端集成。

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

1. **语音模型与五份 WAV 未交付**：`androids_model_v2.pkl`、真实演示 WAV 仍缺失，语音五样本真实推理为 BLOCKED，「双模块均成功」的 PDF 场景为 BLOCKED；需语言模块负责人提供资源。
2. 语音成功分支仅完成 UI 渲染测试（fixture 数据），不代表真实模型推理已通过。
3. PDF 仅实际验证了「语音未就绪 + EEG 成功」的部分报告；双模块成功报告待语音资源到位后复查。
4. 浏览器兼容性主要验证 Microsoft Edge；Chrome / Firefox 未单独回归。
5. 受试者唯一性残余风险（见 Round 1 报告 §2.4），与前端交付无关。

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
5. 本文件夹中的冻结文档是本轮开发的唯一产品范围依据。任何新增页面、功能或架构变更，必须先得到项目负责人明确确认。
