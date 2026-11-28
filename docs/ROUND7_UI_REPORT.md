# Round 7 — 五大模块卡片化布局补救报告

- 分支：`feat/round7-card-layout`（基于 Round 6 `fea8f6f`）
- 日期：2026-11-28
- 结论：**PASS** —— 五个主模块已成为真实白色主卡片（白底、边框、圆角、内边距、模块间距），内部按需求建立浅灰子卡片；网页与 PDF 均实际生效，真实浏览器计算样式与截图已验证。

## 1. Git 基线与修改范围

| 项目 | 值 |
|---|---|
| 起始分支 / HEAD | `feat/round6-report-refinement` / `fea8f6ffec322df891df7308258bb68a2b8cd592` |
| 本轮分支 | `feat/round7-card-layout` |
| 修改文件 | `frontend/src/views/ReportView.vue`、`frontend/src/assets/styles.css`、`README.md`、`docs/ROUND7_UI_REPORT.md`（新增） |
| 未修改 | 模型/算法/数据、后端业务逻辑、API 契约与字段、预测结果、阈值、测试逻辑、main、PR #2 |

本轮只调整报告 DOM 容器与 CSS，无新增功能、无架构变更。

## 2. 实际建立的五个主卡片

`ReportView.vue` 中每个主模块均为独立容器：

```html
<section class="report-section report-card" data-test="section-...">
  <h2><span class="section-number">01</span>…</h2>
  …全部对应内容…
</section>
```

| 主卡片 | 内部结构 |
|---|---|
| 01 本次分析结论 | 2 个 `.sub-card.result-subcard`（语音/EEG 结果）+ 1 个 `.sub-card.observation-subcard`（研究观察）+ 配对提示浅色子块 |
| 02 语音模型分析 | 2 个 `.contribution-box` 子卡片（PT/HC 方向）、1 个 `.meta-group`（偏离+说明）、特征列表 |
| 03 EEG 模型分析 | 2 个 `.contribution-box` 子卡片（MDD/HC 方向）、1 个 `.meta-group`（频段/质量/时长）、说明折叠区 |
| 04 信号可视化 | 2 个 `.chart-group` 子卡片（语音组/EEG 组），内部保留 5 项可视化与折叠交互 |
| 05 研究方法与局限 | 完整独立主卡片，内部以“数据来源与标签空间 / 为什么独立分析 / 研究性限制”小标题分组 |

运行时 DOM 计数（真实浏览器）：主卡片 **5**、结果子卡片 **2**、观察子卡片 **1**、贡献子卡片 **4**、图组子卡片 **2**、元信息子卡片 **2**。

## 3. 主卡片 CSS 实际值

| 属性 | 实际值 |
|---|---|
| 页面背景 | `#f1f4f8` |
| 主卡片背景 | `#ffffff` |
| 主卡片边框 | `1px solid #dce4ee` |
| 圆角 | `14px` |
| 桌面内边距 | `24px` |
| 模块间距 | `margin: 0 0 22px` |
| 阴影 | 无 |
| 子卡片背景 | `#f7f9fc`，边框 `1px solid #e3eaf3`，圆角 `10px`，内边距 `14–18px` |
| 移动端（≤760px） | 主卡片 `padding:16px`、圆角 `12px`、间距 `16px`；子卡片 `padding:12px` |

## 4. 真实浏览器计算样式验证（非仅添加类名）

使用 Edge headful + CDP 打开真实报告页，读取 `getComputedStyle` 与 DOM 计数，证据：`reports/generated/round7_dom_check.json`。

| 主卡片 | computed background | border | radius | padding | margin-bottom |
|---|---|---|---|---|---|
| section-summary | `rgb(255, 255, 255)` | `0.666667px solid rgb(220, 228, 238)` | `14px` | `24px` | `22px` |
| section-voice-analysis | `rgb(255, 255, 255)` | 同上 | `14px` | `24px` | `22px` |
| section-eeg-analysis | `rgb(255, 255, 255)` | 同上 | `14px` | `24px` | `22px` |
| section-visualization | `rgb(255, 255, 255)` | 同上 | `14px` | `24px` | `22px` |
| section-limitations | `rgb(255, 255, 255)` | 同上 | `14px` | `24px` | `22px` |

说明：CSS 声明为 `1px` 边框；当前 Windows/Edge 显示缩放下 `getComputedStyle` 将 1 CSS px 报告为 `0.666667px`（站点头部 1px 边框同样为 0.666667px），实际渲染为清晰、连续的 1 像素边框；截图可见五个卡片边界完整。

响应式：1280px 与 390px 下 `document.documentElement.scrollWidth <= innerWidth`（无横向溢出）；390px 下主卡片仍为 5 个白色卡片，内部两列自动变单列。

## 5. 真实截图（验收材料）

| 文件 | 内容 |
|---|---|
| `reports/generated/screenshots/round7-desktop-top.png` | 1280px 首屏：01 白色主卡片 + 两个浅灰结果子卡片 |
| `reports/generated/screenshots/round7-desktop-full.png` | 1280px 完整报告，五张白色主卡片 |
| `reports/generated/screenshots/round7-mobile-full.png` | 390px 完整报告，五张白色主卡片，无横向溢出 |
| `reports/generated/screenshots/round7-module-summary.png` | 01 本次分析结论 局部 |
| `reports/generated/screenshots/round7-module-voice-analysis.png` | 02 语音模型分析 局部 |
| `reports/generated/screenshots/round7-module-eeg-analysis.png` | 03 EEG 模型分析 局部 |
| `reports/generated/screenshots/round7-module-visualization.png` | 04 信号可视化 局部（语音/EEG 两个浅灰分组子卡片） |
| `reports/generated/screenshots/round7-module-limitations.png` | 05 研究方法与局限 局部 |

截图均为真实浏览器渲染（Edge headful + CDP `Page.captureScreenshot`），不是 DOM 存在性测试或手工贴图。

## 6. PDF 白卡片与分页验证

| 场景 | 结果 |
|---|---|
| 完整 PDF | `reports/generated/pdf/round7_full_report.pdf`：**4 页 A4**、351,325 B、`scenario=full`、`all_pass=true` |
| 部分 PDF | `reports/generated/pdf/round7_partial_report.pdf`：**4 页 A4**、374,072 B、`scenario=partial`、`all_pass=true`、语音 `BLOCKED` |
| 主卡片在 PDF 中 | 打印样式保留白色背景、`#dce4ee` 边框、圆角与内边距；`print-color-adjust: exact` 且 CDP `printBackground: true` |
| 子分组在 PDF 中 | 结果/贡献/图组/元信息浅灰子卡片均保留，与网页一致 |
| 分页 | 04 卡片跨页时使用 `box-decoration-break: clone` 保持边框连续；逐页检查无空白页、无图表截断、无文字重叠 |
| 逐页预览 | `reports/generated/pdf/round7_pages/page-1..4.png`、`round7_partial_pages/page-1..4.png`，均人工读图确认 |

## 7. 回归测试结果（本轮实际执行）

| 测试 | 结果 |
|---|---|
| 后端 pytest | **26 passed** |
| Python unittest | **36 passed（OK）** |
| PDF 状态/集成 | **8 + 8 passed** |
| 前端默认 | **22 passed, 1 skipped** |
| LIVE_API_BASE 联调 | **23 passed（0 skipped / 0 failed）** |
| 前端构建 | **成功** |
| 真实浏览器 E2E（5 份语音） | **5/5，all_pass=true，failures=[]** |
| 语音五样本 | 5/5 `complete`，标签/分数与 Round 6 完全一致 |
| EEG 五样本 | 决策分数与 Round 6/Round 1 逐位一致 |
| `git diff --check` | OK |

## 8. 遗留问题

1. PDF 中 04 卡片跨页续接时，页尾/页首仍有少量留白；卡片边框连续、内容未截断。
2. 当前显示缩放下 `getComputedStyle` 将 1px 边框报告为 0.666667px（与站点其它 1px 边框一致），不影响视觉；不同显示器缩放比例下可能有细微差异。
3. 浏览器打印对话框“手动另存为 PDF”仍未自动化；PDF 通过打印媒体 + CDP 管道生成。
4. 模型解释、临床边界、历史隐私（D4）等既有遗留问题本轮未处理（按要求仅改 UI 布局）。

---

**结论：PASS。** 五个主模块已实际建立为白色主卡片，内部子卡片与分组符合要求；真实浏览器计算样式、1280/390 截图、五个模块局部截图与完整/部分 PDF 逐页预览均已验证；模型、算法、预测、API 与既有交互未改变。
