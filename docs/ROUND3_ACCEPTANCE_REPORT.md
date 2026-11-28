# Round 3 — 最终验收报告

- 版本：Round 3（最终交付验收）
- 日期：2026-11-28
- 验收基线：`feat/round2-product-integration` @ `759e491`
- 验收对象：`feat/round3-delivery-acceptance`
- 验收方式：实现方自测证据 + **未参与实现的独立审查**（独立复跑，不采信自评）
- 最终结论：**PARTIAL PASS** —— 核心交付完成；语音模块资源未交付构成明确外部阻塞（语音五样本与双模块成功 PDF 为 BLOCKED）。

---

## 1. 验收环境

| 项目 | 值 |
|---|---|
| 操作系统 | Windows 11 |
| Python | 3.14.7 |
| Node.js / npm | 24.19.0 / 11.17.0 |
| 浏览器 | Microsoft Edge 158.0.4370.45（真实 PDF 打印） |
| 后端 | FastAPI 0.142.2 + uvicorn 0.54.0，`127.0.0.1:8000` |
| 前端 | Vue 3 + Vite 6，构建产物由 FastAPI 提供 |
| 数据/模型 | Round 1 本地数据与模型（未重训、未替换） |
| 语音资源 | `androids_model_v2.pkl`、5 份 WAV **未交付** |

---

## 2. 逐项验收结论

| # | 验收项 | 结论 | 证据 |
|---|---|---|---|
| 1 | PDF 导出入口 | **PASS** | 报告页「导出 PDF」按钮调用 `window.print()`；真实浏览器生成 PDF |
| 2 | PDF 实际生成并检查 | **PASS** | 3 页 A4 / 227,194 B；逐页图像 + 文本校验（`reports/generated/pdf/pdf_verification.json`） |
| 3 | PDF 中文 | **PASS** | 411 个 CJK 字符，无乱码/替换字符 |
| 4 | PDF 图表：EEG 多导联波形 + 四频段功率 | **PASS** | 两张 EEG 真实图表：19 导联波形、四频段柱状图（真实数值）完整，无截断 |
| 5 | PDF 图表：语音真实波形 + 真实频谱 | **BLOCKED** | 语音模型/WAV 未交付；部分报告中为明确的「暂不可用」占位，**占位不计为真实图表 PASS** |
| 6 | PDF 分页 | **PASS** | 3 页、无空白页（文本长度 358/201/311）、图表未被截断 |
| 7 | PDF 不含开发信息 | **PASS** | 无导出按钮/返回链接、无 `127.0.0.1`/`/api/`、无盘符路径、无 `sub-*`、无 `None/undefined/NaN` |
| 8 | EEG 五样本真实推理 | **PASS** | 5/5 分数与 Round 1 逐位一致；19 导联、四频段、质量信息齐全 |
| 9 | 语音五样本真实推理 | **BLOCKED** | 资源未交付；保持 `MODEL_MISSING`，无假预测 |
| 10 | 模块独立性 | **PASS（部分模拟）** | 单模块失败/异常互不影响（API 实测 + 编排层单测）；真实双模块并行因语音缺失为 BLOCKED |
| 11 | 前后端接口契约 | **PASS** | `/api/health`、`/api/samples`、`/api/analyze` 与 `src/common/contract.py` 一致；返回前校验 |
| 12 | 三个页面 | **PASS** | 首页 / 样本选择 / 综合报告；无新增页面 |
| 13 | 五项固定可视化 | **PARTIAL PASS** | 综合摘要及两项 EEG 图表完成；语音两项 BLOCKED（占位，不伪造） |
| 14 | 重复点击 | **PASS** | 连点 3 次仅 1 次 `/api/analyze` 请求 |
| 15 | 无效样本 ID | **PASS** | `SAMPLE_NOT_FOUND`，整体 `failed`，不崩溃 |
| 16 | 两模块均失败 | **PASS** | `overall_status=failed` |
| 17 | 单模块超时 | **NOT VERIFIED（模拟）** | 编排层单测验证 `TIMEOUT` 隔离；未人为制造真实超时 |
| 18 | 报告刷新 / 重启可用性 | **PASS** | 刷新后报告保留；服务停止→重启后页面/API 正常 |
| 19 | Windows 本地启动 | **PASS** | `start_local.bat` 实测；依赖、构建、API、浏览器访问、失败提示均验证 |
| 20 | 数据安全 | **PASS** | 仓库无 EDF/WAV/PKL/受试者清单/患者报告；`.gitignore` 生效；远程分支复核 |
| 21 | 文档完整性 | **PASS** | README、API、Round 3 实施与验收报告、未解决问题清单 |
| 22 | 独立审查 | **PASS（审查已执行；发现 3 项 P1 已修复）** | 独立审查员复跑并出具报告：`reports/audit/round3_independent_audit.md`（本地，不提交公开仓库）；摘要见 §5 |

统计：**PASS 18 项 / PARTIAL PASS 1 项（#13）/ BLOCKED 2 项（#5、#9）/ NOT VERIFIED 1 项（#17）/ FAIL 0 项**（共 22 项）。

> 独立审查曾指出一项产品缺陷（超时未真正中断，P1）：审查实测 0.3 s 模块 + 0.1 s 预算时请求会等待慢线程。该缺陷已修复（改为超时后不 join 慢线程），并新增「响应耗时 < 0.8 s」单元测试断言；修复后重新执行了后端/前端/端到端回归。

> #10 标注「部分模拟」：编排逻辑已通过单元测试与 API 实测，但「两个真实模型并行」需语音资源到位后才能真实验收。

---

## 3. 关键证据

### 3.1 PDF 实际文件

- 路径：`reports/generated/pdf/round3_partial_report.pdf`（本地，不提交仓库）
- 页数 3 / 大小 227,194 B / sha256 `00a46ef…`（PDF 含生成时间，哈希随每次生成变化，以内容校验为准）
- 校验：页数、无空白页、中文、必备标记、19 导联、四频段、**四个图表区块标题**、禁用内容、A4 均 PASS。
  **注意：标题存在不等于图表已绘制**；EEG 两张图表的真实性由「19 导联/四频段文本证据 + 逐页渲染图像」共同确认；语音两项只检查了未就绪占位，未计为真实图表。
- 逐页图像：`reports/generated/pdf/pages/page-1..3.png`

#### 3.1.1 图表与 PDF 验收口径（统一）

| 项目 | 状态 |
|---|---|
| 综合摘要卡片 | **PASS** |
| EEG 多导联波形（真实图表） | **PASS** |
| EEG 四频段功率（真实图表） | **PASS** |
| 语音真实波形 | **BLOCKED** |
| 语音真实频谱 | **BLOCKED** |
| 部分报告 PDF（语音未就绪 + EEG 成功） | **PASS** |
| 双模块成功 PDF（含语音真实图表） | **BLOCKED** |

> `scripts/delivery/verify_pdf.py` 已把「图表区块标题检查」与「真实图表」分开：`chart_section_headings_present` 仅检查标题；语音占位只记为 BLOCKED；不会把占位提示当作真实语音图表 PASS。

### 3.2 EEG 回归（真实 API）

`reports/generated/round3_eeg_regression.json`：5 样本全部 `score_exact=true`、19 导联、四频段、无泄漏、无效样本处理 PASS。

### 3.3 端到端（真实浏览器）

`reports/generated/round3_e2e.json`：5/5 样本到达报告且显示分数一致；重复点击 1 次请求；刷新持久化；无内部 ID/开发信息泄漏；`all_pass=true`。

### 3.4 自动化测试

| 命令 | 结果 |
|---|---|
| `python -m pytest backend/tests -q` | **17 passed** |
| `cd frontend && npm test` | **20 passed, 1 skipped**（live 用例需环境变量） |
| `python -m unittest discover -s tests` | **16 passed**（Round 1 回归） |
| `cd frontend && npm run build` | 成功 |
| 真实后端联调（`LIVE_API_BASE`） | 通过 |

### 3.5 Windows 启动

- `start_local.bat`：识别已有构建 → 启动 8000 → 浏览器加载页面与资产 → `/api/health` OK。
- `scripts/run_backend.bat`：停止后重启正常，EEG-02 分数 1.5484711305563617。
- 前端未构建：`GET /` 返回明确 JSON 提示；EEG 模型缺失：`eeg.ready=false` + `MODEL_MISSING`，不崩溃。

### 3.6 数据安全

- `git status`：仅代码/测试/脚本/文档改动；`data/`、`models/`、`dist/`、`node_modules/`、`reports/generated/` 均被忽略。
- 仓库内无 `.wav`、无语音 `.pkl`；EEG 模型与原始 EDF 仅本地。
- 患者 Word 报告未使用。
- 远程分支推送后复核文件清单（见 §6）。

---

## 4. 未通过 / 未验证项明细

| 项 | 状态 | 原因 | 解除条件 |
|---|---|---|---|
| 语音五样本真实推理 | BLOCKED | 语言模块负责人未交付模型与 WAV | 提供 `androids_model_v2.pkl` + 5 份合规 WAV + 内部清单 |
| 双模块成功 PDF（含语音真实图表） | BLOCKED | 依赖上项 | 资源到位后按 `scripts/delivery/` 同一脚本重新生成并检查 |
| 单模块真实超时 | NOT VERIFIED | 未人为制造真实超时（避免伪造/破坏真实数据） | 资源与测试环境允许时可注入慢模块复测 |
| 真实双模块并行 | BLOCKED | 语音缺失，仅有编排层模拟 | 语音资源到位后复测 |
| 浏览器兼容性 | 部分验证 | 仅 Edge 158 | Chrome/Firefox 另行回归 |

---

## 5. 独立审查结果

- 审查角色：未参与本轮实现，独立复跑与复核；不采信实现方自评。
- 审查产物：`reports/audit/round3_independent_audit.md`（本地，含本机路径与自生成证据，已由 `.gitignore` 忽略，不提交公开仓库；审查脚本与证据保存在本地临时审查目录，不进入 Git）。
- 审查独立复现并通过：
  - 冻结文档相对 `759e491` 无修改；分支基线与历史正确；`main` 未被改写。
  - 测试：后端 17、前端 20（1 skipped）、Round 1 16，均由其本人重跑。
  - API：自起服务后 153 项断言 0 失败；五样本分数逐位精确一致；契约、19 导联、四频段、无泄漏、无效样本处理均通过。
  - **PDF**：用 headful Edge + CDP 独立重新生成 3 页 A4（594.96×841.92），文本长度 358/201/311、411 CJK、19 导联、四频段、8 项必备标记齐全、0 条禁用串；并用 `Emulation.setEmulatedMedia(print)` 实测页头/页脚/工具栏/提示均在打印媒体下 `display:none`；逐页 PNG 目视无截断、无溢出、无空白页。
  - 抗硬编码：另为 EEG-05 生成 PDF，显示 1.174 且四频段数值与 API 一致，证明内容由真实数据驱动。
  - 数据安全与 Windows 启动：无敏感文件被跟踪；停止/重启、缺前端构建提示均复现。
- 审查发现的问题及修复：
  | 级别 | 问题 | 处理 |
  |---|---|---|
  | P1 | 超时未真正中断（`shutdown(wait=True)` 等待慢线程，实测 3.012 s） | 已修复为超时后 `shutdown(wait=False, cancel_futures=True)` 立即返回；新增耗时断言并通过回归 |
  | P1 | Round 3 尚未提交/推送、报告含占位符 | 审查属于实现完成后的中间态；最终提交、推送与 SHA 见 §6，占位符已替换 |
  | P1 | 自评引用的 `reports/audit/round3_independent_audit.md` 不存在 | 审查报告已落盘该路径（本地、忽略提交），并在本节内联摘要 |
  | P2 | PASS 数误写 18（实为 19）、BLOCKED/NOT VERIFIED 术语不统一、`/api/health` 版本仍 `2.0.0-round2`、README 章节名仍写 Round 2 | 已全部修正（版本改为 `2.0.0-round3`，统计与术语统一） |
- 审查保留的未验证项：真实模块超时未人为制造、打印对话框手动「另存为 PDF」步骤、Chrome/Firefox 兼容性、审查员未重跑 `npm run build`（避免写仓库）。

> 本报告由实现方整理，但验收结论以独立审查的复跑结果为准；未用自评替代实测。

---

## 6. Git 与远程

- 分支：`feat/round3-delivery-acceptance`
- 实现提交：`ca812cf1b74c8808ce1bdcbd15f65431e678e425`
- 远程推送：**成功**，`origin/feat/round3-delivery-acceptance` 已创建（本报告随后追加一次仅更新本节状态的文档提交；最终 HEAD 以 `git ls-remote origin feat/round3-delivery-acceptance` 为准）。
- `main` 未修改：`e6128a0d7eac3589ea688dd061dbcd7170002fa5`；Round 1 / Round 2 历史提交保留。
- 远程分支文件清单复核：**78 个文件**，无 `.edf` / `.wav` / `.pkl` / `.joblib` / `.npz` / `data/` / `models/`，无患者报告或受试者清单。

---

## 7. 最终结论

**PARTIAL PASS。**

- **已完成并真实运行**：PDF 导出（真实生成并检查 3 页 A4 PDF）、PDF 中文与图表/分页、EEG 五样本真实推理回归、三页面与接口端到端、重复点击/无效样本/双模块失败/刷新重启、Windows 一键本地启动、数据安全、文档。
- **明确阻塞**：语音模块模型与 5 份 WAV 未交付 → 语音五样本真实推理、双模块成功报告 PDF 无法验收；按规则标记 BLOCKED，未伪造任何语音结果。
- **不可宣称**：不能宣称「双模态真实推理已完成」；当前产品可完整演示 EEG 真实推理与部分报告的 PDF 导出。
