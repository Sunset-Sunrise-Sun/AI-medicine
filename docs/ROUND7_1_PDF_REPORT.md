# Round 7.1 — PDF 分页与卡片完整性修复报告

- 分支：`fix/round7.1-pdf-pagination`（基于 Round 7 `cde4d68`）
- 日期：2026-11-28
- 结论：**PASS** —— 仅调整 `@media print` 样式；完整 PDF 从 4 页调整为 5 页，五个主卡片各自完整成页；02/03 元信息不再孤立，04 的语音/EEG 图表组不再被拆分；网页端、模型、API、预测结果均未改变。

## 1. 修改范围

| 文件 | 改动 |
|---|---|
| `frontend/src/assets/styles.css` | 仅追加/覆盖 `@media print` 规则：主卡片整页、卡片间隔、04 卡片内图表组完整性、打印图表高度与占位符高度 |
| `docs/ROUND7_1_PDF_REPORT.md` | 新增本报告 |

未修改：Vue 模板与业务逻辑、后端/API、模型/算法/数据、预测结果、网页布局与交互、测试逻辑。

## 2. 修复前后对照

| 项目 | 修复前（Round 7 原始 PDF） | 修复后（本轮） |
|---|---|---|
| 完整 PDF | 4 页；第 2 页 03 卡片未完整保留，部分元信息落到第 3 页；第 3 页 04 的 EEG 图表组被拆分，第 4 页开头只剩四频段功率图 | **5 页**；每页一个完整主卡片：01/02/03/04/05；无孤立元信息、无图表组拆分 |
| 部分 PDF | 4 页，图表组存在跨页拆分 | **4 页**；p2 = 02+03，p3 = 04 完整（语音占位 + EEG 两图），p4 = 05 |
| 卡片边框 | 跨页时边框被截断/内容孤立 | 主卡片与子卡片的背景、边框、圆角、内边距保留；04 完整成页 |
| 图表标题 | 可能出现标题与图表分页 | 标题、说明与对应图表同页；图表组分页边界固定为语音组/EEG 组之间 |
| 字号 | — | 未缩小正文字号；仅调整打印图表高度（语音波形/频谱 24mm、EEG 波形 42mm、四频段 30mm） |
| 网页端 | — | 与 Round 7 **完全一致**（只改 `@media print`） |

## 3. 打印分页实现要点

在 `styles.css` 末尾追加打印规则（所有规则均位于 `@media print`）：

1. `.report-section.report-card { break-inside: avoid; }`：01/02/03/05 主卡片整体保持在同一页。
2. `.report-section.report-card[data-test="section-visualization"] { break-inside: auto; }`：04 为大型模块，允许在子卡片边界分页。
3. `.chart-group { break-inside: avoid; }`：语音组/EEG 组各自不被拆开；`break-after: avoid` 确保图表标题不孤立。
4. 打印图表高度：语音波形/频谱各 24mm；EEG 多导联 42mm；四频段功率 30mm（足够可读，不缩字号）。
5. `.chart-placeholder { min-height: 58px; padding: 8px; }`：部分报告中的未就绪占位在打印时更紧凑，使 04 完整留在同一页。
6. 主卡片 `break-inside` 与跨页 `box-decoration-break: clone` 配合，确保边框/背景在分页处连续。

## 4. 完整 PDF 验收

| 页 | 内容 | 检查 |
|---|---|---|
| 1 | 01 本次分析结论（结果子卡片、研究观察、配对提示） | 完整 |
| 2 | 02 语音模型分析（Top3 贡献、偏离、说明） | 完整 |
| 3 | 03 EEG 模型分析（Top3 贡献、频段/质量/时长） | 完整，无元信息残片 |
| 4 | 04 信号可视化（语音波形+频谱、EEG 多导联+四频段） | 两图组均完整，未被拆分 |
| 5 | 05 研究方法与局限 | 完整 |

- 文件：`reports/generated/pdf/round7_1_full_report.pdf`（**5 页 A4**，348,196 B）
- 校验：`verify_pdf.py` → `scenario=full`、`all_pass=true`
- 逐页 PNG：`reports/generated/pdf/round7_1_pages/page-1..5.png`，已逐页人工读图确认无空白页、无图表截断、无文字重叠、卡片边框清晰。

## 5. 部分 PDF 验收

- 文件：`reports/generated/pdf/round7_1_partial_report.pdf`（**4 页 A4**，368,425 B）
- 校验：`verify_pdf.py` → `scenario=partial`、`all_pass=true`；语音 `BLOCKED`，EEG 两图正常。
- 页面：p1 = 01；p2 = 02（未就绪说明）+ 03（完整）；p3 = 04（语音占位 + EEG 两图完整）；p4 = 05。
- 逐页 PNG：`reports/generated/pdf/round7_1_partial_pages/page-1..4.png`。

## 6. 网页端不变性

- 本轮 git 变更仅为 `styles.css` 的 `@media print` 规则与文档；Vue 组件、数据字段、API 与模型代码均未修改。
- 网页端主卡片背景、边框、子卡片、交互与 Round 7 完全一致；已有 Round 7 截图可对照。
- 构建成功，前端测试全部通过。

## 7. 回归测试结果（本轮实际执行）

| 测试 | 结果 |
|---|---|
| 后端 pytest | **26 passed** |
| Python unittest | **36 passed（OK）** |
| PDF 状态/集成 | **8 + 8 passed** |
| 前端默认 | **22 passed, 1 skipped** |
| LIVE_API_BASE 联调 | **23 passed（0 skipped / 0 failed）** |
| 前端构建 | **成功** |
| 真实浏览器 E2E | **5/5，all_pass=true，failures=[]** |
| 语音/EEG 五样本 | 标签、分数、决策分数与 Round 7 完全一致 |
| `git diff --check` | OK |

## 8. 遗留问题

1. 按“一卡一页”保证完整性后，第 1/2/3/5 页下方仍有留白（未用缩小字号或删内容填充）；内容完整性优先。
2. 打印图表高度较网页略小（仍在可读范围内）；这是为 04 卡片完整成页的权衡。
3. 浏览器打印对话框“手动另存为 PDF”仍未自动化（PDF 通过打印媒体 + CDP 管道生成）。
4. 部分报告中语音未就绪说明仍显示占位（符合契约，不伪造图表）。

---

**结论：PASS。** 完整 PDF 共 5 页、部分 PDF 共 4 页，均通过实际渲染逐页检查；02/03 元信息不再孤立，04 的语音/EEG 图表组不再拆分，卡片边框、背景、圆角与内容完整保留；网页端、模型与 API 未改变。
