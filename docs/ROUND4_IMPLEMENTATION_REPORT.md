# Round 4 — 语音 V2 模型真实接入与端到端验收报告

- 分支：`feat/round4-voice-integration`
- 基线：`fix/round3-final-cleanup` @ `7631eef77d6d645c74147c50d2b5950e9335d558`
- 日期：2026-11-28
- 结论：**PASS** —— V2 模型与 5 份真实 WAV 已真实接入；语音推理贯穿后端、前端、PDF 与浏览器端到端；EEG 回归与既有产品行为保持不变。
- 本轮未重新训练模型、未修改组员算法、未使用 Mock 结果替代真实推理。

## 1. 开发前基线

| 检查 | 实际结果 |
|---|---|
| 起始分支 / HEAD | `fix/round3-final-cleanup` / `7631eef…d558`（与预期一致） |
| 工作区 | 干净；Round 1/2/3 代码完整 |
| 远程 | `origin` 各基线分支未被改写 |
| EEG 五样本 | 真实推理可用，分数与 Round 1 逐位一致 |
| V2 只读代码副本 | `..\_external\androids_v2`（`androids_screen_v2.py`、`voice_screen.py`，未修改） |
| Round 4 分支 | 已创建 `feat/round4-voice-integration`（未重置、未覆盖其他分支） |

## 2. 资源验收

### 2.1 模型文件

| 项目 | 实测 |
|---|---|
| 本地路径 | `models/voice/androids_model_v2.pkl`（Git 忽略，仅本地） |
| 大小 | 3,037 bytes |
| SHA-256 | `2ce1b194b2fe0cbdd0fc6d3260961b9c6b78e04ce81cf5a405b3ecd8285d683c`（与交付值一致） |
| 顶层结构 | `dict{model, columns, report}` |
| Pipeline | `SimpleImputer(add_indicator=True, strategy="median")` → `StandardScaler` → `LogisticRegression(C=0.1, class_weight="balanced", max_iter=2000)` |
| 输入维度 | 21（`n_features_in_=21`） |
| `columns` | `[0..20]`（索引 0–20，全部特征参与） |
| 类别 | `classes_=[0, 1]` |
| report | target=PT vs HC；train 90 / test 22；CV AUC 0.792；hold-out AUC 0.848、BACC 0.829、敏感度 0.857、特异度 0.800 |

模型在项目现有环境加载成功：Python 3.14.7 / numpy 2.5.3 / scikit-learn 1.9.1；
仅有 `InconsistentVersionWarning`（模型记录 1.9.0）。真实预测结果与 V2 CLI 一致，未重新训练或替换模型。

### 2.2 五份 WAV

ZIP 内 5 个 WAV + `样本标签.txt`。解压到本地（Git 忽略），逐份校验：

| 公开样本 | 通道 | 位深 | 采样率 | 时长 | 削波比例 | 质量 |
|---|---|---:|---:|---:|---:|---|
| 语音样本 01 | 单声道 | 16-bit PCM | 44.1 kHz | 51.046 s | 0% | OK |
| 语音样本 02 | 单声道 | 16-bit PCM | 44.1 kHz | 46.051 s | 0% | OK |
| 语音样本 03 | 单声道 | 16-bit PCM | 44.1 kHz | 39.776 s | 0.0782% | **削波警告**（峰值满幅，保留原文件） |
| 语音样本 04 | 单声道 | 16-bit PCM | 44.1 kHz | 51.067 s | 0% | OK |
| 语音样本 05 | 单声道 | 16-bit PCM | 44.1 kHz | 43.389 s | 0% | OK |

原始文件名、受试者编号与标签映射只保存在本地 `data/voice/internal_mapping.json`；
公开清单 `data/voice/samples_manifest.json` 仅含 `sample_id / display_name / description / filename`。
前端只显示「语音样本 01–05」。

## 3. 特征与类别映射核对

- `voice_screen.features(wav)` 实测返回 `(21,)`、全部有限值。
- 模型 `columns=[0..20]` 与 21 维特征顺序一致，Pipeline 期望 21 维。
- V2 训练代码：`("HC", 0)`、`("PT", 1)`；`predict` 使用 `predict_proba(...)[0, 1]` = P(PT)。
- 分数 = `patient_group_score_0_100`（0–100，未校准）；适配器按 `≥50` 判 PT，否则 HC。
- 分数不是患病概率，不与 EEG 的 logit 决策分数比较或融合。

## 4. 五份真实推理结果（V2 CLI，未 Mock）

| 样本 | 预测标签 | 分数 | 质量 |
|---|---|---:|---|
| 语音样本 01 | PT | 66.9 | OK |
| 语音样本 02 | PT | 69.7 | OK |
| 语音样本 03 | HC | 12.6 | **削波警告** |
| 语音样本 04 | HC | 42.0 | OK |
| 语音样本 05 | HC | 41.3 | OK |

汇总：5/5 真实预测成功；**4/5 与内部标签一致（仅聚合披露，不指明样本与映射关系）**；不一致样本与削波样本均按研究真实性保留，未做任何后处理或标签修正。

## 5. 集成改动

| 文件 | 改动 |
|---|---|
| `src/voice/adapter.py` | 补齐契约字段：quality 增加 `duration_sec / sample_rate / rms_dbfs / peak_dbfs / clipping_ratio / notes`；waveform 增加 `times_sec / amplitude`；spectrogram 增加 `freqs_hz / times_sec`（保留原有审计字段）；削波统计由 WAV 真实样本计算 |
| `backend/tests/test_api.py` | 按语音就绪新现实更新：语音真实推理契约、五样本逐一真实推理、`complete` 整体状态、资源缺失模拟（`MODEL_MISSING`）与双模块失败隔离 |
| `scripts/delivery/eeg_regression.py` | 无效 EEG 样本断言改为场景感知（语音就绪时为 `partial`，缺失时为 `failed`） |
| `scripts/delivery/pdf_status.py` | 支持 partial / full 两种报告场景；语音图表状态为 BLOCKED / NOT_VERIFIED / TEXT_EVIDENCE_PRESENT，永不 PASS |
| `scripts/delivery/verify_pdf.py` | 检测 `scenario=partial/full/inconsistent`；full 场景要求语音图表文本证据；`all_pass` 与 scope 按场景动态生成 |
| `tests/test_pdf_status.py`、`tests/test_verify_pdf_integration.py` | 新增 full 场景用例；保留 partial 场景回归 |
| `scripts/delivery/round4_full_e2e.mjs` | 真实浏览器 E2E：逐一选择 5 份语音样本，比对页面显示与实时 API 结果，检查图表/占位/泄漏/概率措辞 |

后端业务代码、前端页面代码、EEG 模型与数据处理、语音组员算法均未修改；未新增依赖。

## 6. 后端与前端验证

- `GET /api/health`：`eeg.ready=true`、`voice.ready=true`、`n_samples=5`。
- `GET /api/samples`：语音返回 5 条公开样本（仅 `sample_id / display_name / description`）。
- `POST /api/analyze`（`EEG-01` + `VOICE-01`）：`overall_status=complete`，两模块均 `success`，语音 `PT / 66.9`，契约校验通过。
- 五份语音逐一经 API 真实推理：`complete`，标签/分数与 §4 一致。
- 浏览器 E2E（`reports/generated/round4_e2e.json`）：5/5 轮均通过；
  页面显示标签（PT（混合患者组）/ HC（健康对照））与分数与实时 API 完全一致；
  语音波形 SVG、频谱 Canvas 均存在；无占位、无 partial 横幅、无受试者编号/开发信息泄漏；
  全部「患病概率」表述均为否定式。

## 7. PDF 验证

生成完整报告（EEG-01 + 语音样本 01，真实浏览器打印管线）：

| 项目 | 结果 |
|---|---|
| 文件 | `reports/generated/pdf/round4_full_report.pdf`（191,600 B，3 页 A4，Git 忽略） |
| `report_scenario` | `full` |
| `all_pass` | **true** |
| 综合摘要 | PASS |
| EEG 19 导联波形 / 四频段功率 | PASS_TEXT_EVIDENCE |
| 语音波形 / 语音频谱 | **TEXT_EVIDENCE_PRESENT**（文本证据；真实绘制经渲染页确认） |
| 完整报告 PDF | PASS_TEXT_EVIDENCE |
| 双模块成功 PDF | PASS_TEXT_EVIDENCE |
| 部分报告场景 | 仍按原语义验证（旧 partial PDF：scenario=partial、all_pass=true） |

渲染 3 页逐页检查：语音真实波形、语音真实频谱（0–20 s、258–21771 Hz）、EEG 19 导联波形、四频段功率图，中文正常、无截断/空白页，不含导出按钮、API 地址、内部 ID 或文件路径。

## 8. 测试结果

| 命令 | 结果 |
|---|---|
| `python -m pytest backend/tests -q` | **23 passed**（含 5 份真实语音推理） |
| `python -m unittest discover -s tests -v` | **32 passed（OK）**（Round 1 16 + PDF 逻辑 16） |
| `python -m pytest tests/test_pdf_status.py tests/test_verify_pdf_integration.py -q` | **16 passed** |
| `cd frontend && npm test` | **20 passed, 1 skipped**（live 用例需 `LIVE_API_BASE`） |
| `cd frontend && npm run build` | **成功** |
| 真实浏览器 E2E（5 份语音） | **all_pass=true，failures=[]** |
| EEG 回归（真实 API） | **ALL PASS**（EEG-01..05 与 Round 1 逐位一致；无效样本处理 PASS） |
| 完整报告 PDF 校验 | `scenario=full`、`all_pass=true` |

## 9. 数据安全与隐私

| 检查 | 结果 |
|---|---|
| Git 跟踪 WAV / PKL / ZIP / NPZ / PDF | **无**（`data/`、`models/`、`reports/generated/` 均被忽略） |
| 真实受试者编号 / 原始文件名进入公开文件 | **0 命中**（仅本地 `internal_mapping.json`） |
| 前端/API 暴露真实标签、文件名、路径 | **无**（E2E 与契约测试断言） |
| 受试者映射、内部标签 | 仅本地保存，未提交 |
| 冻结方案文档 | **未修改** |
| EEG 模型/数据处理、组员语音算法 | **未修改** |

## 10. 局限与未解决事项

1. 语音模型是 Androids 混合患者组（PT）vs 健康对照（HC）研究模型，**不是单相 MDD 分类器**，分数不是患病概率、不构成临床诊断。
2. 5 份样本中 1 份存在削波风险（约 0.078% 样本满幅）；不一致样本与削波样本的编号/内部标签映射不在公开文档披露，预测与质量结果均按研究真实性保留，不做修正。
3. 训练环境记录 sklearn 1.9.0，本机加载为 1.9.1（仅版本警告，预测链路实测通过）；正式复现建议锁定版本。
4. 真实模块超时仍为模拟验证（NOT VERIFIED）。
5. 打印对话框「手动另存为 PDF」未自动化（以打印媒体 + CDP 打印管线等价验证）。
6. 浏览器兼容性主要验证 Microsoft Edge。
7. 受试者唯一性残余风险（Round 1 记录）。

## 11. Git 状态

- 分支：`feat/round4-voice-integration`（基于 `7631eef`）
- 实现提交：`431f43f4b523357770647a892f1b6b10cf942903`
- 本轮未创建/合并 PR；未修改 `main` 与现有 Draft PR #2。
- 未提交模型、WAV、ZIP、内部映射或生成 PDF。

---

**结论：PASS。** 语音 V2 模型与 5 份真实 WAV 已完成真实接入，前后端、PDF、浏览器端到端与 EEG 回归全部通过；组员算法、EEG 链路与既有产品架构未改动。
