# Round 6 — 最终产品界面精简与分析报告优化报告

- 分支：`feat/round6-report-refinement`
- 基线：`feat/round5-interpretability` @ `fab3e8134dacd365b312b6f11b914a96f8273c30`
- 日期：2026-11-28
- 结论：**PASS** —— 报告由 9 个区块整合为 5 个主要区域，首屏突出结论；保留全部模型解释与 5 项可视化；PDF 重新分页；未改模型、算法、阈值、预测结果或 API 契约。

## 1. 修改文件清单

| 文件 | 类型 | 说明 |
|---|---|---|
| `frontend/src/views/ReportView.vue` | 重写 | 5 区域报告结构；首屏结论；Top 3 贡献；图表分组折叠；EEG 时长口径 |
| `frontend/src/components/FeatureContributionList.vue` | 修改 | 默认 Top 3，可展开全部；保留原始值/z/贡献数据 |
| `frontend/src/assets/styles.css` | 修改 | 减少卡片/边框；统一字号间距；图表按模态分组；打印分页与图表高度 |
| `frontend/tests/report.spec.js` | 修改 | 5 区域、Top3 展开、图表折叠、EEG 时长断言 |
| `frontend/tests/live_api.spec.js` | 修改 | 区块数改为 5 |
| `scripts/delivery/{verify_pdf,e2e_regression,export_pdf_cdp,round4_full_e2e}.mjs/py` | 修改 | 适配 5 区块与新的“本次分析结论”标题 |
| `tests/test_verify_pdf_integration.py` | 修改 | 适配新摘要标题 |
| `README.md`、`docs/ROUND6_REPORT.md` | 修改/新增 | 当前状态与本报告 |

**未修改**：后端业务逻辑、API 契约与字段、模型/权重/数据、语音算法、分类阈值、预测结果、五份 EEG/语音样本。

## 2. 页面结构调整：9 区块 → 5 个主要区域

| 区域 | 内容 |
|---|---|
| **01 本次分析结论** | 语音/EEG 分类结果与分数；一句话结论（两模型判断）；Top 关键特征摘要；研究性观察；假设性配对提示；不生成疾病概率/联合概率/临床诊断结论 |
| **02 语音模型分析** | 标签/分数；Top 3 正向与 Top 3 负向贡献；可展开全部特征；原始值/z/贡献；训练集相对偏离；MFCC/RMS/基频/停顿说明（轻量展开） |
| **03 EEG 模型分析** | 标签/logit 分数；Top 3 正/负贡献；可展开全部；频段贡献胶囊；信号质量；19×4 输入说明；导联/频段/相对功率说明；EEG 时长口径 |
| **04 信号可视化** | 语音组（波形、频谱）与 EEG 组（多导联波形、四频段功率）各自可展开/收起；提供“展开/收起全部图表”；原有 5 项可视化全部保留 |
| **05 研究方法与局限** | 数据来源、标签空间、为什么独立分析、研究性限制、非临床声明；免责声明集中一处，避免反复复制 |

原先独立成块的“假设性配对”并入 01（保留醒目提示与不可推断说明）；详细技术说明放入 02/03 的轻量展开区；局限统一到 05。

## 3. 视觉与交互优化

- 报告区块从“卡片堆叠”改为标题 + 分隔线 + 留白的信息层级，减少边框/背景/嵌套容器。
- 统一标题字号（区域标题 20px、小节 15px、正文 13–15px、辅助 11.5–12px）与间距。
- 特征贡献默认只显示 Top 3，其余通过“显示全部 N”展开；数据未删除，原始值、z、贡献仍保留。
- 特征说明、导联/频段说明使用 `<details>` 轻量展开，不占用首屏。
- 图表按语音/EEG 分组，支持单组或全部展开/收起；网页默认展示图表但高度较 Round 5 降低，PDF 打印自动完整呈现。
- 桌面 1280px 与窄屏 390px 均无横向溢出；窄屏下摘要/贡献两列自动变单列。
- PDF 打印样式调整图表高度、页边距与分页；限制区域标题孤立，避免“标题在页尾、内容在下一页”。

## 4. EEG 时长口径核查（代码依据 + 运行时）

| 项目 | 实测结果 |
|---|---|
| 原始 EEG 记录时长 | **300.0 秒**（EDF header `duration_sec`） |
| 分段方式 | 2.0 秒/段，共 **150 段**（`epoch_array` 对完整数据按 epoch_len 切分） |
| 干净分段 | EEG-01：**150/150** 段通过伪迹阈值；模型使用 **150** 个干净分段（`n_epochs_used=150`） |
| 模型特征范围 | **完整记录**（全部干净分段的 Welch PSD 平均），不是前 10 秒 |
| 多导联波形展示窗口 | **前 10.0 秒**（`window_sec=10.0`，256 个显示点，仅展示） |
| UI 表述 | 03 区域明确显示“原始记录时长 300 秒；模型分析范围：完整记录的 150/150 个 2 秒干净分段；波形展示窗口：前 10 秒” |

代码依据：`src/eeg/preprocess.py` 的 `PREPROCESS_CONFIG["epoch_sec"]=2.0`、`epoch_array()` 对完整信号切段、`preprocess_edf()` 对全部 epoch 做伪迹判定并保存 `clean_epochs`；`src/eeg/features.py` 对全部 `clean_epochs` 计算 PSD 均值；`src/eeg/predict.py` 使用该特征向量推理，并单独生成前 10 秒展示波形。

## 5. 修改前后页面截图对比

| 文件 | 说明 |
|---|---|
| `reports/generated/screenshots/before-report-top.png` | Round 5 首屏（9 区块，需要滚动才能看到完整信息） |
| `reports/generated/screenshots/before-report-full.png` | Round 5 整页（698,514 B） |
| `reports/generated/screenshots/after-report-top.png` | Round 6 首屏：01 本次分析结论 + 两模型结果 + 研究观察 + 配对提示 |
| `reports/generated/screenshots/after-report-full.png` | Round 6 整页（433,835 B，明显更短） |
| `reports/generated/screenshots/after-report-narrow.png` | 390px 窄屏：无横向溢出，单列布局 |

观察：首屏即可看到两个模型的标签、分数、结论与关键特征；信息密度提高，重复的免责声明集中在 05；图表分组后页面长度明显缩短。

## 6. PDF 验收

| 场景 | 实测 |
|---|---|
| 完整 PDF | `reports/generated/pdf/round6_full_report.pdf`：**4 页 A4**、338,900 B、`scenario=full`、`all_pass=true` |
| 部分 PDF | `reports/generated/pdf/round6_partial_report.pdf`：**4 页 A4**、370,263 B、`scenario=partial`、`all_pass=true`、语音 `BLOCKED`、partial `PASS` |
| 逐页检查 | 4 页 PNG 逐页检查：5 个区域、图表清晰、中文正常、无空白页、无图表截断、无文字重叠；图表高度与分页已调整，避免标题孤立 |
| 网页/PDF 一致性 | 使用同一 DOM 与打印样式；关键结论、贡献 Top 3、配对提示与局限均一致 |

部分 PDF 通过临时隐藏本地语音清单 + 8001 端口模拟语音缺失生成，随后恢复（主服务 `voice.ready=true`、5 份样本可用），未修改任何音频/模型。

## 7. 功能回归与测试结果（本轮实际执行）

| 测试 | 结果 |
|---|---|
| 后端 pytest | **26 passed** |
| Python unittest | **36 passed（OK）** |
| PDF 状态逻辑 | **8 passed** |
| PDF 集成 | **8 passed** |
| 前端默认 | **22 passed, 1 skipped** |
| LIVE_API_BASE 联调 | **23 passed（0 skipped / 0 failed）** |
| 前端生产构建 | **成功** |
| 真实浏览器 E2E（5 份语音） | **5/5，all_pass=true，failures=[]**（5 区域、贡献、配对提示、局限均渲染） |
| 语音五样本 | 5/5 `complete`，PT/PT/HC/HC/HC，66.9/69.7/12.6/42.0/41.3 与 Round 5 完全一致 |
| EEG 五样本 | 决策分数与 Round 5/Round 1 逐位一致 |
| 特征贡献 | 计算逻辑未变；`Σ贡献 + 截距 = decision_function` 一致性仍为 0 |

## 8. Git 与安全检查

| 项目 | 值 |
|---|---|
| 分支 | `feat/round6-report-refinement` |
| 基线 | `fab3e81`（Round 5） |
| 提交 | 本报告所在提交（见最终交付说明） |
| `main` | `e6128a0`（未修改） |
| Draft PR #2 | 未修改、未合并 |
| 新 PR | 未创建 |
| 数据安全 | 无 WAV/PKL/PDF/映射入库；截图与 PDF 均在 `reports/generated/`（Git 忽略）；未修改原数据 |

## 9. 遗留问题

1. PDF 第 3/4 页仍有部分留白（图表分组与局限分页导致），但无空白页/截断/重叠；后续可按需进一步压缩图表高度。
2. 图表折叠后的画布在打印时依赖打印样式强制展开；浏览器打印对话框的手动保存步骤仍未自动化。
3. 语音解释子进程在首次分析时增加约 1–2 秒延迟。
4. 训练集相对偏离、特征贡献仍为模型行为描述，不是临床异常或因果解释。
5. Round 4 D4 历史隐私问题仍待负责人决策；真实 TIMEOUT、Chrome/Firefox 兼容性仍未验证。

---

**结论：PASS。** 本轮完成报告信息架构精简、首屏结论强化、特征解释折叠、图表分组、PDF 分页优化与响应式适配；功能、预测、阈值和解释计算均未改变。
