# Round 2 — 完整产品开发与模块集成 实施报告

- 版本：Round 2（前后端集成）
- 日期：2026-11-28
- 开发分支：`feat/round2-product-integration`（从 `feat/round1-data-model` @ `1150103` 创建）
- 结论：**PARTIAL PASS** —— 核心产品链路真实运行（EEG 真实推理已贯穿前后端、三个页面与五项可视化完成）；语音模块因外部资源未交付，按契约返回未就绪，整体报告标记为「部分分析」。

> 本报告所有数字、命令与结果均来自本轮实际执行；未执行的项目明确标记。没有硬编码预测、静态假图或虚构指标；未修改组员语音算法，未重新训练或重下 EEG 数据。

---

## 1. 本轮实际完成情况

| 交付项 | 状态 | 证据 |
|---|---|---|
| FastAPI 后端 | PASS | `backend/app/`，三类接口真实运行 |
| Vue3 + Vite 前端 | PASS | `frontend/`，`npm run build` 成功（dist 115 KB JS / 6 KB CSS） |
| EEG 真实推理集成 | PASS | 五份样本决策分数与 Round 1 保存值逐位一致 |
| 语音模块适配集成 | PASS（资源 BLOCKED） | 未改算法；缺资源返回 `status=failed` + `MODEL_MISSING` |
| 三个页面 | PASS | 首页 / 样本选择 / 综合报告；路由仅 3 条 |
| 五项可视化 | PASS | 摘要卡片、语音波形、语音频谱、EEG 19 导联、EEG 四频段 |
| API 文档 | PASS | `docs/API.md` + `/api/docs`（OpenAPI） |
| Windows 启动说明 | PASS | `start_local.bat`、`scripts/*.bat`，实际启动验证 |
| 自动化测试 | PASS | 后端 15 项、前端 16 项（+1 项真实后端联调）、Round 1 16 项回归 |
| 实施报告 | PASS | 本文档 |

**边界遵守**：未重新下载 NEMAR 数据、未重新训练 EEG 模型、未改特征/划分；未修改组员语音仓库与算法；未使用患者 Word 报告；未引入数据库/Docker/Redis/微服务/云；PDF 导出留待 Round 3。

---

## 2. 项目原始状态（开发前检查）

| 检查项 | 实际结果 |
|---|---|
| 当前目录 | `$PROJECT_ROOT`（仓库根目录） |
| 起始分支 | `feat/round1-data-model`（符合要求） |
| Round 1 提交 | `1150103` 存在 |
| 工作区 | 干净（无未提交用户修改） |
| EEG 原始数据 | `data/eeg/raw/nm000114/v1.0.0` 下 58 份 EDF 齐全 |
| 模型 | `models/eeg/logreg_eeg.joblib` + `model_metadata.json` 齐全 |
| 演示样本 | `data/eeg/demo/demo_index.json`（EEG-01..05）齐全 |
| 特征/划分 | `features.npz`、`split.json` 齐全 |
| Round 1 测试 | `python -m unittest discover -s tests` → 16 tests OK |
| 接口契约 | `src/common/contract.py`、`docs/INTERFACE_CONTRACT.md` 齐全 |
| 语音适配器 | `src/voice/adapter.py` 齐全（模型/WAV 仍缺） |

检查通过后创建分支：`git checkout -b feat/round2-product-integration`。

---

## 3. 新增和修改文件

### 3.1 新增（后端）

- `backend/__init__.py`、`backend/app/__init__.py`
- `backend/app/main.py`（FastAPI 应用、路由、CORS、SPA 静态服务）
- `backend/app/settings.py`（本地路径与常量）
- `backend/app/schemas.py`（请求/响应模型）
- `backend/app/samples.py`（EEG/语音样本注册与就绪状态）
- `backend/app/services.py`（真实推理调度、契约过滤、路径脱敏）
- `backend/tests/__init__.py`、`backend/tests/test_api.py`（15 项测试）

### 3.2 新增（前端）

- `frontend/package.json`、`package-lock.json`、`vite.config.js`、`index.html`
- `frontend/src/main.js`、`App.vue`、`router.js`、`api.js`、`store.js`
- `frontend/src/assets/styles.css`
- `frontend/src/views/HomeView.vue`、`AnalysisView.vue`、`ReportView.vue`
- `frontend/src/components/ModuleResultCard.vue`、`EegWaveformChart.vue`、`BandPowerChart.vue`、`VoiceWaveformChart.vue`、`SpectrogramChart.vue`
- `frontend/tests/home.spec.js`、`analysis.spec.js`、`report.spec.js`、`charts.spec.js`、`live_api.spec.js`、`setup.js`

### 3.3 新增（脚本 / 文档）

- `start_local.bat`、`scripts/run_backend.bat`、`scripts/build_frontend.bat`
- `docs/API.md`、`docs/ROUND2_IMPLEMENTATION_REPORT.md`（本文档）

### 3.4 修改

- `README.md`（Round 2 状态、本地启动方式、文档入口）
- `requirements.txt`（追加 fastapi / uvicorn / httpx / pytest，Round 1 依赖保持不变）

### 3.5 未修改

- 冻结方案文档（`docs/PRODUCT_SPEC.md` 等 4 份）未改。
- Round 1 代码：`src/common/contract.py`、`src/eeg/*`、`src/voice/adapter.py` 未改。
- 组员语音仓库（项目外只读副本）未改。

---

## 4. 前端实现情况

技术栈：Vue 3 + Vite + vue-router（无额外 UI/图表库，图表用 SVG / Canvas 自绘）。

### 4.1 页面（严格三个）

| 路由 | 页面 | 内容 |
|---|---|---|
| `/` | 首页 | 产品名称、一句话介绍、语音/EEG 双模态说明、「开始综合分析」按钮、研究原型与非临床提示 |
| `/analysis` | 样本选择 | 语音区（未就绪提示）、EEG 区（EEG 样本 01–05，默认 EEG-01，可更换）、唯一主按钮「开始综合分析」 |
| `/report` | 综合报告 | 单页纵向滚动，严格 5 个区块 + 简短数据来源/局限说明 |

### 4.2 报告页顺序（与冻结要求逐项对应）

1. 综合摘要结果卡片（语音 + EEG 两张独立卡片）
2. 语音波形图
3. 语音频谱图
4. EEG 多导联波形图（19 导联）
5. EEG 四频段功率图（Delta / Theta / Alpha / Beta 相对功率）

无 topomap、热力图、额外条形图、仪表盘、模型解释面板等额外图表。

### 4.3 数据与状态处理

- 所有图表数据均来自 `POST /api/analyze` 返回的真实数组（波形 `channels`、频谱 `power_db`、频段功率 `global_relative_power`），无静态图片或预置数值。
- 语音未就绪：语音卡片显示「语音模块暂未就绪」；语音波形/频谱位置显示简洁未就绪占位；不显示任何语音分数。
- 整体结果 `overall_status=partial` 时显示「部分分析」提示；EEG 结果照常完整展示。
- 加载、失败（样本加载失败 / 分析失败）均有普通用户可理解的中文提示。
- 不展示 JSON、API 地址、文件路径、Python/模型参数、日志、内部受试者 ID（见 §8 联调证据）。

---

## 5. 后端实现情况

技术栈：FastAPI + uvicorn，本地 `127.0.0.1:8000`，无数据库 / Docker / Redis / 云。

### 5.1 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 服务与模块就绪状态 |
| GET | `/api/samples` | EEG 5 份公开样本；语音未就绪时 `ready=false`、`samples=[]` |
| POST | `/api/analyze` | 真实推理；返回 `overall_status` + 两个独立模块契约 |
| GET | `/api/docs` | OpenAPI 交互文档 |

### 5.2 关键实现约束

1. **复用 Round 1**：直接调用 `src.eeg.predict.predict_demo_sample` 与 `src.voice.adapter.predict_wav`，未复制或改写推理逻辑。
2. **契约校验**：返回前调用 `src.common.contract.validate_result`，并用白名单只保留契约字段；非法结果触发 500，不返回畸形数据。
3. **内部信息过滤**：丢弃 `internal_subject_id`、`archive_label_of_record` 等 Round 1 审计字段，并剥离本地绝对路径（正则仅匹配盘符路径与常见 POSIX 路径，不误伤数据集 URL）。
4. **模块独立**：一个模块异常被捕获为 `INTERNAL_ERROR` 失败结果，不影响另一模块。
5. **并行调度**：两模块均就绪时用 `ThreadPoolExecutor(max_workers=2)` 并行执行；仅 EEG 就绪时直接执行 EEG，语音构造契约失败结果。
6. **不融合**：响应中不存在任何分数融合字段；`overall_status` 仅表达完成度（complete / partial / failed）。
7. **静态服务**：存在 `frontend/dist` 时由 FastAPI 提供 SPA（含 `/analysis`、`/report` 回退 index.html），实现单端口本地运行。

### 5.3 语音未就绪时的契约表达

```json
{
  "module": "voice",
  "status": "failed",
  "sample_id": "VOICE-NA",
  "predicted_label": null,
  "model_score": null,
  "score_description": "",
  "quality": {},
  "visualization": {},
  "source_note": "…",
  "error": { "code": "MODEL_MISSING", "message": "语音模块暂未就绪：缺少已训练模型与演示音频，本轮不生成任何语音预测。" }
}
```

保持既有字段与 `status=failed` 语义；「BLOCKED」只作为 UI 文案与运行状态说明，未新增状态值。

---

## 6. EEG 五份真实推理结果

经 `POST /api/analyze` 实际调用（服务端真实加载 Round 1 模型与 EDF 数据）：

| 样本 | 预测标签 | 模型决策分数（logit） | Round 1 保存值 | 一致 |
|---|---|---|---|---|
| EEG-01 | archive_MDD | 0.5710275309922389 | 0.5710275309922389 | ✅ |
| EEG-02 | archive_MDD | 1.5484711305563617 | 1.5484711305563617 | ✅ |
| EEG-03 | archive_MDD | 1.1332645307912406 | 1.1332645307912406 | ✅ |
| EEG-04 | archive_MDD | 1.109411436108415 | 1.109411436108415 | ✅ |
| EEG-05 | archive_MDD | 1.1741746878652286 | 1.1741746878652286 | ✅ |

- 五份均为真实推理，非硬编码；数值完全一致说明模型加载、特征处理与样本映射未被改动。
- 每份返回：19 导联 × 10 秒真实滤波波形（256 点/导联）、19×4 相对功率、质量信息（19 头皮导联、干净分段数、伪迹比例、时长）。
- 说明：EEG-04、EEG-05 在 Round 1 已知为 HC 档案标签但被误判为 MDD，本轮如实保留，未替换样本。

---

## 7. 语音模块状态

| 项目 | 实际状态 |
|---|---|
| 组员 V2 代码 | 可导入运行（Round 1 已验证），依赖满足 |
| 已训练模型 `androids_model_v2.pkl` | **未交付** |
| 五份合规 WAV | **未交付**（0/5） |
| 单 WAV 真实预测 | BLOCKED（无模型，未使用替代模型或合成音频） |
| 适配器 | 保留 `src/voice/adapter.py`，未修改 |
| 后端行为 | `/api/samples` 返回 `ready=false`、`message="语音模块暂未就绪"`、`samples=[]`；`/api/analyze` 返回 `MODEL_MISSING` 失败结果 |
| 是否阻塞 EEG | 否（EEG 正常返回，整体标记 partial） |
| 资源到位后接入 | 放置 `data/voice/samples_manifest.json` + WAV 即自动就绪，无需改代码 |

---

## 8. 前后端联调情况

### 8.1 真实服务启动

```bat
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

### 8.2 HTTP 实测（真实运行）

- `GET /api/health` → 200，`eeg.ready=true`、`voice.ready=false`
- `GET /api/samples` → 200，EEG 5 份（EEG-01..05），语音 0 份且明确未就绪
- `POST /api/analyze` × 5 → 均 200，`overall_status=partial`，EEG `success`，语音 `failed/MODEL_MISSING`
- `GET /`、`/analysis`、`/report` → 200 且返回 SPA index.html；`/assets/*` → 200
- `GET /api/docs` → 200
- UTF-8 中文响应正确（用 Python 独立解码核验，非 PowerShell 控制台显示）
- 泄漏检查：响应中无 `sub-*`、无盘符路径、无 `internal_subject_id` / `archive_label_of_record`

### 8.3 Vite 开发代理

`npm run dev` 启动 5173 后：`GET http://127.0.0.1:5173/api/health` → 200（代理到 8000），首页 HTML 正常返回。

### 8.4 真实浏览器端到端（无头 Edge + CDP）

在真实浏览器中打开 `/analysis` 并点击「开始综合分析」，等待真实后端返回后检查 `/report`：

- `/analysis`：5 张 EEG 样本卡、语音未就绪提示、部分分析提示、主按钮「开始综合分析」
- 点击后自动跳转 `/report`，渲染结果：
  - 区块顺序：`section-summary → section-voice-waveform → section-voice-spectrogram → section-eeg-waveform → section-eeg-bandpower`（恰好 5 个）
  - EEG 波形折线 19 条；四频段柱 4 根
  - 展示真实分数 `0.571`、标签 `MDD（数据集档案标签）`
  - 语音两处占位、部分分析横幅、报告脚注均存在
  - 无 `sub-*` 泄漏、无开发信息泄漏
- 「患病概率」全文出现 4 次，上下文分别为「不是患病概率」「不生成综合患病概率」「不构成综合患病概率」「不输出综合患病概率」——**全部为否定/提示表述，无误用**。

---

## 9. 自动化测试结果

| 测试 | 命令 | 结果 |
|---|---|---|
| Round 1 回归 | `python -m unittest discover -s tests` | **16 passed** |
| 后端 API | `python -m pytest backend/tests -q` | **15 passed** |
| 前端单元/组件 | `cd frontend && npm test` | **16 passed, 1 skipped**（live 用例未设环境变量时跳过） |
| 前端真实后端联调 | `$env:LIVE_API_BASE='http://127.0.0.1:8000'; npm test` | **17 passed** |
| 前端构建 | `npm run build` | 成功（dist 产出） |
| 真实浏览器 E2E | 无头 Edge + CDP 脚本 | 通过（见 §8.4） |

后端 15 项覆盖：健康检查、样本接口（5 份且无内部字段）、EEG 五份分数回归、语音未就绪契约、未知样本不崩溃、参数校验、并行调度（<0.55s 断言）、失败隔离、契约守卫、内部字段/路径过滤。
前端 16 项覆盖：首页内容、样本页（语音未就绪不造假、5 份 EEG、默认选中、切换、点击调用 API 并跳转、语音就绪后一起提交）、报告页（5 区块顺序、19 折线/4 柱、真实分数渲染、分数非概率、语音占位、无泄漏、空状态）、图表组件数据驱动。

---

## 10. 本地启动方式（Windows）

```bat
:: 1) 安装依赖（Python 与前端）
python -m pip install -r requirements.txt
cd frontend
npm install
cd ..

:: 2) 构建前端
scripts\build_frontend.bat

:: 3) 一键启动（自动构建检查 + 启动并打开浏览器）
start_local.bat
:: 地址：http://127.0.0.1:8000
```

或分别启动：

```bat
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

开发模式：`cd frontend && npm run dev`（http://127.0.0.1:5173，`/api` 代理到 8000）。

---

## 11. 未解决的问题

| 问题 | 状态 | 说明 / 需要谁 |
|---|---|---|
| 语音模型与 5 份 WAV 未交付 | **BLOCKED（外部依赖）** | 需语音同学提供 `androids_model_v2.pkl` 与 `sample_01..05.wav`；本轮不伪造 |
| 双模态真实并行推理 | 未验证（因语音资源缺失） | 并行调度逻辑已用单元测试覆盖；真实双模块并行需资源到位后复测 |
| 语音 success 分支端到端渲染 | 未验证 | 无真实语音结果；组件与占位逻辑已就绪 |
| PDF 导出 | 未开始（按计划 Round 3） | 冻结范围明确留到第三轮 |
| 跨浏览器兼容 | 部分验证 | 已在 Edge 验证；Chrome/Firefox 未单独测试 |
| 受试者唯一性残余风险 | 延续 Round 1 | 与 Round 2 集成无关，见 Round 1 报告 §2.4 |

---

## 12. Git commit SHA

- 代码提交（Round 2 全部实现 + 测试）：`cc6aa4d0b2fbea1dea5d204911286a5edb5716d1`
- 实施报告提交：`57ab3098a0a025546d44f8575b3920ea868df1a3`
- 远程推送：**成功**。已创建 `origin/feat/round2-product-integration`
  （推送后分支 tip 为更新本节后的文档提交，最终 SHA 以
  `git ls-remote origin feat/round2-product-integration` 为准）。
- `main` 分支未被修改：`e6128a0d7eac3589ea688dd061dbcd7170002fa5`。
