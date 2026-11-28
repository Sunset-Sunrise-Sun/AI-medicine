# Round 4 独立验收报告（feat/round4-voice-integration）

- 验收人：`round4-auditor`（独立验收，未参与 Round 4 实现）
- 验收对象：分支 `feat/round4-voice-integration`，HEAD `e4a85370b9601d634062ebda4d2ac8eabb34e9c5`
- 基线：`7631eef77d6d645c74147c50d2b5950e9335d558`
- 验收时间：2026-11-28 17:17–17:30（Asia/Shanghai）
- 环境：Windows + Python 3.14.7 / numpy 2.5.3 / scipy 1.18.1 / scikit-learn 1.9.1 / joblib 1.6.0；Microsoft Edge 158.0.4370.45；后端 `http://127.0.0.1:8000`
- 证据目录（仓库外）：`..\_review_round4\`；V2 只读代码副本：`..\_external\androids_v2`（未修改）
- 方法说明：所有结论均来自本次实际执行的命令/实时接口/真实浏览器/PDF 渲染，不采信实施报告或 Lead 摘要作为证据。
- 公开版本脱敏：Lead 仅对报告中的真实原始文件名、逐样本特征数值与可反推内部标签的表述做脱敏，未改动验收结论与证据来源；审计对象仍为 `e4a8537`。
- 交付：本报告由 Lead 提交至本分支（仅文档，无产品改动）；验收对象仍为 `e4a8537`。

---

## 1. Git 基线与分支状态

实际执行（仓库根目录）：

```powershell
git rev-parse --abbrev-ref HEAD        # feat/round4-voice-integration
git rev-parse HEAD                     # e4a85370b9601d634062ebda4d2ac8eabb34e9c5
git status --porcelain                 # （空 = 干净）
git for-each-ref refs/remotes/origin --format='%(refname) %(objectname)'
git diff --stat 7631eef..HEAD
git diff --name-status 7631eef..HEAD
git ls-tree -r --name-only HEAD
```

| 检查 | 实测结果 | 判定 |
|---|---|---|
| 当前分支 / HEAD | `feat/round4-voice-integration` / `e4a85370…34e9c5` | PASS |
| 工作区 | `git status --porcelain` 为空 | PASS |
| 本地跟踪的远程分支 | `origin/feat/round4-voice-integration = e4a85370…34e9c5` | PASS |
| 远程分支 SHA（GitHub REST API） | `GET /repos/.../git/ref/heads/feat/round4-voice-integration` → `e4a85370…34e9c5`（与本地一致） | PASS |
| 远程 main | `GET .../git/ref/heads/main` → `e6128a0d7eac3589ea688dd061dbcd7170002fa5`，与本地 `origin/main` 一致 | PASS |
| 提交范围 | `7631eef..HEAD` 仅 2 个提交：`431f43f`（12 文件，853+/104-）、`e4a8537`（仅 `docs/ROUND4_IMPLEMENTATION_REPORT.md` 1 行） | PASS |
| 变更文件数 | 12，与任务预期完全一致 | PASS |

`git diff --name-status 7631eef..HEAD` 实测：

```text
M README.md
M backend/tests/test_api.py
M docs/API.md
A docs/ROUND4_IMPLEMENTATION_REPORT.md
M docs/VOICE_MODULE_STATUS.md
M scripts/delivery/eeg_regression.py
M scripts/delivery/pdf_status.py
A scripts/delivery/round4_full_e2e.mjs
M scripts/delivery/verify_pdf.py
M src/voice/adapter.py
M tests/test_pdf_status.py
M tests/test_verify_pdf_integration.py
```

结论：未改动任何冻结方案文档、前端产品页面、EEG 模型/数据处理；backend 业务代码（`backend/app/*.py`）不在 diff 中。`src/voice/adapter.py` 的改动经逐行审阅为**增量字段补齐**（quality 契约键、waveform `times_sec/amplitude`、spectrogram `freqs_hz/times_sec`、WAV 削波/RMS 统计），未改变“调用组员 CLI 完成推理”的结构。

PR/远程说明：本机 `git fetch` 因无 GitHub 出网失败（`Failed to connect to github.com:443`），远程 SHA 改用 GitHub REST API 独立核验。PR #2（`GET /repos/Sunset-Sunrise-Sun/AI-medicine/pulls/2`）实测：`state=open`、`draft=true`、`head.ref=fix/round3-final-cleanup`、`head.sha=7631eef77d6d645c74147c50d2b5950e9335d558`，与要求一致；本次验收未修改 PR。

---

## 2. 模型加载与 SHA 验证

执行脚本：`..\_review_round4\inspect_model.py`（输出 `model_inspection.json`），仓库根目录运行。

```powershell
python ..\_review_round4\inspect_model.py
```

| 项目 | 实测 | 判定 |
|---|---|---|
| 文件 | `models\voice\androids_model_v2.pkl`，3,037 bytes | PASS |
| SHA-256 | `2ce1b194b2fe0cbdd0fc6d3260961b9c6b78e04ce81cf5a405b3ecd8285d683c`，与预期**逐字符一致** | PASS |
| `joblib.load` 类型 / 顶层键 | `dict`；排序后 `['columns','model','report']` | PASS |
| Pipeline | `simpleimputer` → `standardscaler` → `logisticregression` | PASS |
| SimpleImputer | `strategy='median'`、`add_indicator=True`、`missing_values=nan`、`statistics_` 长 21 | PASS |
| StandardScaler | `with_mean=True, with_std=True` | PASS |
| LogisticRegression | `C=0.1, class_weight='balanced', max_iter=2000, solver='lbfgs', classes_=[0,1], coef_ 长度 21, intercept_=0.168984` | PASS |
| `n_features_in_` | 21 | PASS |
| `columns` | `[0,1,…,20]`（长度 21，恒等映射） | PASS |
| `report` | `train_people=90, test_people=22, test_patient_group=7, test_controls=15, training_cv_auc=0.792, auc=0.848, balanced_accuracy=0.829, sensitivity=0.857, specificity=0.8, TN=12/FP=3/FN=1/TP=6` | PASS |

**缺失值处理已执行验证**（不是看注释）：

```text
indicator_features_ []                  # 训练集无缺失，故不增加指示列
statistics_len 21
imputer 对含 1 个 NaN 的 21 维输入输出 shape=(1,21)
NaN 被第 4 列中位数 186.04651162790697 替换
proba_with_nan = proba_manual_impute = 0.13907132320179372（完全相等）
```

**与组员 V2 训练/预测代码对照（实际读取并执行）**：`androids_screen_v2.records_for` 中 `for group, label in (("HC", 0), ("PT", 1))`；`main` 的 predict 分支使用 `saved["model"].predict_proba([features(wav)[cols]])[0, 1]`（P(PT)），输出 `patient_group_score_0_100 = round(100*score,1)`；评估阈值 `score >= 0.5`。适配器 `LABEL_THRESHOLD_0_100=50.0`，判类 `PT if score >= 50 else HC`，与 V2 语义一致。

结论：模型结构、缺失值处理、标签映射、分数语义、训练/留出指标均与文档声明一致。唯一环境风险为 sklearn 版本记录 1.9.0、当前 1.9.1（`InconsistentVersionWarning`，预测链路实测正确，见 §4）。

---

## 3. 21 维特征一致性

执行 `voice_screen.features()`（组员原代码，未改动）逐份计算，并与模型 `columns` 对照：

| 样本 | 返回长度 | 有限值个数 | 前 9 维（时长/发声比/RMS 中位/RMS 标准差/基频中位/基频标准差/停顿频率/平均停顿/停顿占比） |
|---|---:|---:|---|
| voice_01.wav | 21 | 21 | 51.046, 0.685479, 0.016151, 0.013379, 207.792208, 38.11381, 0.313443, 0.5075, 0.159072 |
| voice_02.wav | 21 | 21 | 46.051125, 0.660439, 0.014067, 0.01429, 200.0, 30.548136, 0.39087, 0.513333, 0.200647 |
| voice_03.wav | 21 | 21 | 39.77575, 0.695423, 0.020657, 0.074562, 222.222222, 82.716851, 0.301691, 0.470833, 0.142046 |
| voice_04.wav | 21 | 21 | 51.067062, 0.705583, 0.020523, 0.026341, 200.0, 42.050767, 0.293731, 0.573333, 0.168406 |
| voice_05.wav | 21 | 21 | 43.388688, 0.698409, 0.020987, 0.039104, 173.913043, 42.069123, 0.253522, 0.600909, 0.152344 |

- 全部样本 `len=21`、`all_finite=true`；后 12 维为 6 个 MFCC 均值 + 6 个 MFCC 标准差。
- 模型 `columns=[0..20]` 与 21 维特征顺序一一对应（`columns_is_identity=True`），`n_features_in_=21`。
- 直接以 `features(wav)[columns]` 送入模型得到的未舍入概率可精确舍入为 CLI 分数（见 §4 “direct sklearn”列），证明 A/B/C 三路使用同一特征顺序、同一模型。
- 分数范围 0–100、阈值 50 语义已实测：\(score=0.5 \to 50.0 \to PT\)，\(0.499 \to 49.9 \to HC\)；适配器与 API 均按 `>=50 → PT` 输出。

---

## 4. 五份 WAV 真实预测对照表（A/B/C 三路）

- A：官方 V2 CLI（`cd ..\_external\androids_v2; python androids_screen_v2.py predict <model.pkl> <wav>`）
- B：项目适配器 `src.voice.adapter.predict_wav(...)`
- C：实时 API `POST /api/analyze`（`{"eeg_sample_id":"EEG-01","voice_sample_id":"VOICE-0X"}`）

执行脚本与输出：`..\_review_round4\predict_compare.py` → `predict_compare.json`；API 结果：`api_checks.py` → `api_checks.json`。

| 样本 | 格式 / 采样率 / 声道 / 时长 | 削波比例 | A：V2 CLI | B：适配器 | C：实时 API | A=B=C |
|---|---|---:|---|---|---|---|
| voice_01.wav | 16-bit PCM / 44100 Hz / 单声道 / 51.046 s | 0.0（0 样本） | PT / 66.9 | PT / 66.9 | PT / 66.9 | PASS |
| voice_02.wav | 16-bit PCM / 44100 Hz / 单声道 / 46.051 s | 0.0（0 样本） | PT / 69.7 | PT / 69.7 | PT / 69.7 | PASS |
| voice_03.wav | 16-bit PCM / 44100 Hz / 单声道 / 39.776 s | **0.000782（1371 样本，peak=1.0）** | HC / 12.6（警告：可能存在削波失真） | HC / 12.6（`quality.status=warning`，`clipping_ratio=0.000782`） | HC / 12.6（`quality.status=warning`，`warnings=["可能存在削波失真"]`） | PASS |
| voice_04.wav | 16-bit PCM / 44100 Hz / 单声道 / 51.067 s | 0.0 | HC / 42.0 | HC / 42.0 | HC / 42.0 | PASS |
| voice_05.wav | 16-bit PCM / 44100 Hz / 单声道 / 43.389 s | 0.0 | HC / 41.3 | HC / 41.3 | HC / 41.3 | PASS |

直接 `sklearn`（`features()[columns]`，未舍入）复核：66.9165 / 69.7048 / 12.6294 / 42.0014 / 41.2753，均正确舍入为 A/B/C 的 66.9 / 69.7 / 12.6 / 42.0 / 41.3。5 份 WAV 的 SHA-256 与本地 `internal_mapping.json` 记录逐份一致（`wav_integrity.json`）。

内部标签一致性：按本地只读映射核验为 **4/5 一致**；模型判 HC 的那份不一致样本同时有削波警告，保留原始文件、未做任何后处理/标签修正。为避免在公开报告中扩散逐样本真实标签，本报告不披露不一致样本的编号，也不列出各样本的内部标签。

结论：三路结果逐样本完全一致；VOICE-03 的质量警告与削波比例在适配器与 API 层均如实返回。

---

## 5. 前后端接口验收

### 5.1 健康检查与样本清单

```json
GET /api/health → 200
{"status":"ok","version":"2.0.0-round3",
 "modules":{"eeg":{"ready":true,"n_samples":5},"voice":{"ready":true,"n_samples":5}}}
```

```json
GET /api/samples → 200
voice.samples[*] 仅含 ["sample_id","display_name","description"]（5 条：VOICE-01..05）
```

泄露扫描（对完整响应文本）：不含 `.wav`、`filename`、真实标签字段、本机盘符路径、`PT/HC` 真值字段（实测 `leak_check` 全部 false）。

### 5.2 双模块成功路径

5 组 `POST /api/analyze`（EEG-01 + VOICE-01..05）全部 `HTTP 200`、`overall_status=complete`、`eeg.status=success`、`voice.status=success`，语音分数/标签与 §4-C 完全一致；响应经 `src.common.contract.validate_result` 契约校验（服务端在返回前校验并过滤实现字段/路径）。

### 5.3 失败/边界路径

| 场景 | 实测 | 判定 |
|---|---|---|
| 无效 EEG（`EEG-99`） | 200，`overall_status=partial`；eeg `failed` + `SAMPLE_NOT_FOUND`；voice 仍 `success`（VOICE-01 66.9） | PASS |
| 无效语音（`VOICE-99`） | 200，`overall_status=partial`；eeg success；voice `failed` + `SAMPLE_NOT_FOUND`，无分数 | PASS |
| 缺少 `eeg_sample_id` | HTTP 422，字段校验错误 | PASS |
| 语音资源缺失（隔离模拟） | `overall_status=partial`；voice `failed` + `MODEL_MISSING`；`predicted_label/model_score = null`，`visualization={}`，**无伪造结果** | PASS |

语音缺失模拟方法：`backend/app/settings.py` 中 `VOICE_DATA_DIR/VOICE_MANIFEST` 为**硬编码常量，无环境变量覆盖**，因此按任务约定先检查后采用“隔离副本”验证：将 `backend/`、`src/`、`scripts/` 复制到 `..\_review_round4\partial_repo`，用目录 Junction 指向真实 `models/`、`data/eeg/`、`frontend/dist`，但**不提供 `data/voice/`**，设置 `VOICE_REPO_DIR=..\_external\androids_v2`，在 8001 端口启动同一份后端代码。`GET /api/health` 实测 `voice.ready=false`、`n_samples=0`；`POST /api/analyze` 实测 `partial` + `MODEL_MISSING`，无伪造预测。此为配置层模拟，非产品代码修改。

### 5.4 前端源码核验（无硬编码预测）

| 文件 | 核验点 | 实测 |
|---|---|---|
| `frontend/src/views/AnalysisView.vue` | 调 `getSamples()`/`analyze()`，按 API 返回渲染样本与 loading/error | 读取 API，无硬编码分数 |
| `frontend/src/views/ReportView.vue` | 绑定 `result.voice.visualization.waveform/spectrogram`、`result.eeg.visualization.waveform/band_powers` | 5 个 section 与固定顺序一致 |
| `frontend/src/components/VoiceWaveformChart.vue` | 读取 `waveform.times_sec`、`waveform.amplitude` | 实测渲染 320 点波形 SVG |
| `frontend/src/components/SpectrogramChart.vue` | 读取 `spectrogram.freqs_hz/times_sec/power_db` | Canvas 渲染 40×64 |
| `frontend/src/components/ModuleResultCard.vue` | 读取 `predicted_label`、`model_score`、`quality.clipping_ratio` 等 | 无内置标签/分数表 |
| `frontend/src/api.js` | 相对 `/api` 请求 | 无 mock/硬编码 |

前端源码全文搜索 `66.9|69.7|12.6|42.0|41.3|VOICE-0|EEG-0`：无预测硬编码命中（仅标签显示映射文案）。

---

## 6. 五项可视化验收

真实浏览器（headful Edge + CDP 9241）执行 `node scripts/delivery/round4_full_e2e.mjs --cdp http://127.0.0.1:9241 --app http://127.0.0.1:8000 --out ..\_review_round4\e2e.json`，实测：

```json
"failures": [], "all_pass": true
samples_page: total_cards=10, voice_cards=5, voice_unavailable=false
每轮: sections=5, eeg_polylines=19, eeg_bars=4,
      voice_waveform_svg=true, spectrogram_canvas=true,
      voice_placeholder_absent=true, partial_banner=false,
      subject_leak=false, dev_info_leak=false
```

| # | 可视化 | 验收方式与实测 | 判定 |
|---|---|---|---|
| 1 | 综合摘要结果卡片 | 5 轮均渲染 voice/EEG 两张卡；页面显示标签/分数 = 实时 API（PT 66.9 / PT 69.7 / HC 12.6 / HC 42.0 / HC 41.3，`label_matches/score_matches` 全 true） | PASS |
| 2 | 语音波形图 | 真实 `VoiceWaveformChart` SVG 存在；waveform `times_sec/amplitude` 各 320 点 | PASS |
| 3 | 语音频谱图 | 真实 `SpectrogramChart` Canvas 存在；`freqs_hz=40`、`times_sec=64`、`power_db=40×64` | PASS |
| 4 | EEG 19 导联波形图 | DOM `polyline` 恰好 19 条；`channel_order` 19 | PASS |
| 5 | EEG 四频段功率图 | 4 个柱子（Delta/Theta/Alpha/Beta） | PASS |

数据真实性：波形/频谱由后端用同一 WAV 真实计算（`build_visualization`），适配器返回 `note` 明示“仅用于展示，不是模型特征解释”；页面无占位符、无 partial 横幅，无受试者编号/开发信息泄漏，全部“患病概率”表述均为否定式（`probability_claims=5`，`negated_probability=5`）。

---

## 7. PDF 实际渲染验收（full + partial）

### 7.1 完整报告（双模块真实结果）

```powershell
node scripts/delivery/export_pdf_cdp.mjs --cdp http://127.0.0.1:9241 ^
  --app http://127.0.0.1:8000 --eeg EEG-01 --out ..\_review_round4\full_report.pdf
python scripts/delivery/verify_pdf.py --pdf ..\_review_round4\full_report.pdf ^
  --json ..\_review_round4\full_report_verification.json --render-dir ..\_review_round4\pages_full
```

| 项目 | 实测 | 判定 |
|---|---|---|
| PDF | 191,819 B，3 页 A4，每页 594.96×841.92 pt，SHA-256 `eeb106dc…acdf51` | PASS |
| `report_scenario` | `full` | PASS |
| `all_pass` | **true** | PASS |
| 综合摘要 | `summary_cards=PASS` | PASS |
| 语音波形 / 语音频谱 | 均 `TEXT_EVIDENCE_PRESENT`（文本证据；真实绘制以渲染页确认，永不虚构 PASS） | PASS |
| EEG 19 导联 / 四频段 | 均 `PASS_TEXT_EVIDENCE` | PASS |
| 完整报告 PDF | `full_report_pdf=PASS_TEXT_EVIDENCE` | PASS |
| 双模块成功 PDF | `both_modules_success_pdf=PASS_TEXT_EVIDENCE` | PASS |
| 页数/空白页/中文字体/mojibake | `page_count_sane=true`（3 页）；各页文本长度 422/260/311（无空白页）；429 个 CJK 字符；无乱码 | PASS |
| 禁止内容 | 无“导出 PDF”“重新选择样本”、`127.0.0.1`、`localhost`、`/api/`、盘符路径、`sub-(HS|MDDS)`、`None`、`undefined`、`NaN` | PASS |
| A4 比例 | 3 页均为 594.96×841.92 pt | PASS |

**逐页渲染图人工检查**（`pages_full\page-1..3.png`，均为 909×1287 px @110 dpi）：

- 第 1 页：标题、生成时间、1. 综合摘要结果（语音 66.9/PT，EEG 0.571/MDD）、2. 语音波形图；
- 第 2 页：3. 语音频谱图（0–20 s，258–21771 Hz，颜色条真实）、4. EEG 多导联波形图（19 导联，10 s）、中文显示正常；
- 第 3 页：5. EEG 四频段功率图（Delta 0.286 / Theta 0.149 / Alpha 0.312 / Beta 0.222）、数据来源与边界声明；
- 无截断、无空白页、无本地路径/内部 ID/开发信息，图表尺寸完整。

### 7.2 verify_pdf 抗欺骗测试

构造“只有标题与必需标记、没有任何图表/坐标轴/占位符”的合成 PDF（`make_synthetic_pdf.py` → `synthetic_headings_only.pdf`，2,799 B）运行同一校验器：

```text
required_markers: missing=[]                  # 所有章节标题齐全
chart_section_headings_present: true          # 仅章节标题
voice_waveform = NOT_VERIFIED
voice_spectrogram = NOT_VERIFIED
report_scenario = inconsistent
all_pass = false                              # 退出码 1
```

同时 `tests/test_pdf_status.py`、`tests/test_verify_pdf_integration.py` 的 16 个用例覆盖 full/partial/inconsistent、单占位符、EEG 证据缺失、voice 永不 PASS 等分支。结论：**章节标题本身不能骗过校验器**，语音图表在无占位符且无坐标轴文本证据时判 NOT_VERIFIED，不会 PASS。

### 7.3 部分报告（语音缺失）

方法同 §5.3 的隔离副本（8001 端口，`voice.ready=false`）；用同一 `export_pdf_cdp.mjs` 生成：

| 项目 | 实测 | 判定 |
|---|---|---|
| PDF | 227,193 B，3 页 A4，SHA-256 `b7409c18…89c6fe` | PASS |
| `report_scenario` | `partial` | PASS |
| `all_pass` | **true** | PASS |
| 语音波形 / 频谱 | 均 **BLOCKED**（页面真实占位符“语音波形图暂不可用”“语音频谱图暂不可用”） | PASS |
| 部分报告 PDF | `partial_report_pdf=PASS` | PASS |
| EEG 图表 | `PASS_TEXT_EVIDENCE`；真实 19 导联波形渲染 | PASS |
| 伪造检查 | 语音卡“暂未就绪”，无分数/无假图；未生成任何语音预测 | PASS |

逐页检查 `pages_partial\page-1..3.png`：第 1 页含“部分分析”横幅、语音卡“暂未就绪”、EEG 真实结果；第 2 页为语音两处占位符 + EEG 真实波形；无伪造语音图表/分数。

---

## 8. EEG 回归结果

```powershell
python scripts/delivery/eeg_regression.py --api http://127.0.0.1:8000 ^
  --out ..\_review_round4\eeg_regression.json
```

实测输出：

```text
EEG-01: archive_MDD score=0.5710275309922389 exact=True checks_ok=True
EEG-02: archive_MDD score=1.5484711305563617 exact=True checks_ok=True
EEG-03: archive_MDD score=1.1332645307912406 exact=True checks_ok=True
EEG-04: archive_MDD score=1.109411436108415  exact=True checks_ok=True
EEG-05: archive_MDD score=1.1741746878652286 exact=True checks_ok=True
invalid sample handling: PASS
ALL PASS: True  failures=[]
```

与 Round 1 参考值独立核对：`data\eeg\demo\demo_index.json` 中五条记录的 `model_score` 与上表逐位一致（脚本内 EXPECTED 即来自该本地索引），且每样本 19 导联/256 点波形、四频段、契约与无泄漏检查全部为 true。EEG-01..05 的 logit 分数、标签、可视化均未受 Round 4 影响。

---

## 9. 数据安全检查

| 检查 | 命令/方法 | 实测 | 判定 |
|---|---|---|---|
| 跟踪产物类型 | `git ls-tree -r --name-only HEAD` 过滤 `\.(wav|pkl|zip|pdf|npz)$` | 0 命中 | PASS |
| `internal_mapping`/`samples_manifest` 跟踪 | `git ls-tree` 过滤 | 0 命中 | PASS |
| 本地资源被忽略 | `git check-ignore -v` | `data/`、`models/` 命中 `.gitignore` L15/L16 | PASS |
| 真实原始文件名/受试者编号入库 | 对全部 86 个跟踪文件搜索原始文件名/受试者编号/内部映射类字段（不在公开报告中重复具体值） | 0 命中 | PASS |
| 跟踪文件中的 `sub-HS/MDDS` 字样 | 逐文件检索 | 仅存在于 `test_api.py`、`frontend/tests/*.spec.js`、`eeg_regression.py`、`verify_pdf.py` 等的**防御性检测正则**中，用于断言“不得出现”，非数据泄漏 | PASS（已甄别） |
| API 泄漏 | 对 `api_checks.json` 全文搜索原始音频/受试者编号/内部字段及本机盘符路径 | 0 命中 | PASS |
| PDF 泄漏 | `verify_pdf.py` 禁止项检查 + 元数据检查 | 无路径/内部 ID/开发信息；元数据仅浏览器 UA 与标题 | PASS |
| 五份 WAV 完整性 | SHA-256 对本地映射 | 5/5 逐份一致 | PASS |
| 机器绝对路径入库（Markdown） | 对全部跟踪 Markdown 搜索盘符绝对路径正则 | **1 处命中**：`docs/ROUND4_IMPLEMENTATION_REPORT.md` 第 17 行，以本机盘符绝对路径开头、指向仓库外 `_external\androids_v2` 的完整路径 | **FAIL（P2）** |

补充隐私观察（P2）：`docs/VOICE_MODULE_STATUS.md` 第 23 行声明“公开文档不列出……逐样本真实标签”，但 `docs/ROUND4_IMPLEMENTATION_REPORT.md` §4 以“预测标签 + 与内部标签一致 ✅/❌”逐样本列表，可由二者直接反推每个样本的内部标签（不披露具体样本）。虽未直接写出标签字符串，仍与其自身隐私口径不一致，建议改为仅保留“4/5 一致、唯一不一致为样本 03”的聚合表述。

---

## 10. P0/P1/P2 缺陷清单

| 级别 | 编号 | 缺陷 | 证据 | 影响/建议 |
|---|---|---|---|---|
| P0 | — | 无 | — | — |
| P1 | — | 无 | — | — |
| P2 | P2-1 | 跟踪文档含本机绝对路径：`docs/ROUND4_IMPLEMENTATION_REPORT.md` L17，以本机盘符绝对路径开头、指向 `_external\androids_v2` 的完整路径 | `git show HEAD:docs/ROUND4_IMPLEMENTATION_REPORT.md \| Select-String '盘符正则'` | 违反“跟踪 Markdown 不得含机器绝对路径”检查项；改为相对路径 `..\_external\androids_v2` |
| P2 | P2-2 | API 返回的语音 `source_note` 中仓库 URL 被路径清洗正则截断：`https://github.com/66lenomee66/-` → `http` | 实时 API 响应 `voice.source_note`；独立复现：`_ABS_PATH_RE.sub('', 'https://github.com/66lenomee66/-') == 'http'`（`[A-Za-z]:[\\/]` 误匹配 `s:/`） | 数据来源/出处文本损坏（非功能/预测问题）；建议正则排除 URL scheme 或先保护 `://` |
| P2 | P2-3 | 前端 live 测试陈旧：`frontend/tests/live_api.spec.js` 仍断言“语音模块暂未就绪”，Round 4 语音就绪后启用即失败 | `$env:LIVE_API_BASE='http://127.0.0.1:8000'; npm test` → `1 failed \| 20 passed (1 failed)`，断言 `toContain('语音模块暂未就绪')` 失败（日志 `frontend_live_test.log`）；默认 `npm test` 因该用例 skip 而“通过” | 联调回归失效/误导；应按语音就绪现实更新断言 |
| P2 | P2-4 | 代码内注释/文案陈旧，仍称语音资源“尚未交付”：`backend/app/samples.py` 模块 docstring、`backend/app/settings.py` 注释、`frontend/src/views/AnalysisView.vue` 未就绪文案“语音模型与演示音频尚未交付” | 文件正文（当前 HEAD 未在 Round 4 diff 中修改） | 与实际交付状态矛盾，影响可维护性与运维理解；建议更新为按 `reasons`/`error_code` 展示 |
| P2 | P2-5 | 实施报告逐样本“一致 ✅/❌”可反推内部真实标签，与 `docs/VOICE_MODULE_STATUS.md` 第 23 行“公开文档不列出逐样本真实标签”的声明不一致 | 见 §9 补充隐私观察 | 建议改为聚合披露（仅说明 4/5 一致与 03 不一致） |

说明：`backend/tests/test_api.py` 等处出现的“盘符 + 反斜杠 + secret 目录”字符串是路径清洗测试夹具、`sub-(HS|MDDS)` 是“禁止泄漏”检测正则，均不构成真实数据泄漏，未计入缺陷。

---

## 11. 未验证事项

1. **无环境变量覆盖语音数据目录**：`backend/app/settings.py` 未提供 `VOICE_DATA_DIR` 等 env 覆盖（实测无 `os.environ` 读取），因此“空语音目录第二后端”以隔离副本方式模拟；该副本为验证夹具，不是产品配置路径。
2. **真实模型 TIMEOUT 路径**：仅由 `backend/tests/test_api.py` 的模拟用例覆盖，未在真实 EEG+语音推理上触发模块超时。
3. **V2 训练指标不可独立复训**：本机无 Androids Corpus/`fold-lists.csv`，无法重训复核 CV/hold-out 指标；仅核对了模型 bundle 内 `report` 与文档一致性。
4. **sklearn 版本兼容**：模型训练记录 1.9.0，本机 1.9.1（版本警告）；未在锁定 1.9.0 的环境复跑，残余版本兼容风险。
5. **浏览器覆盖**：仅验证 Microsoft Edge 158；Chrome/Firefox 未验证。
6. **打印对话框手动“另存为 PDF”**：未自动化，使用 CDP `Page.printToPDF` + 打印 CSS 等价验证。
7. **前端 live 联调默认跳过**：默认 `npm test` 中 `live_api.spec.js` 因未设置 `LIVE_API_BASE` 而 skip；设置后实测失败（见 P2-3），不作为通过依据。
8. **数据授权/再分发合规**：未在本次技术验收范围内核查（仅确认本地资源未入库）。

---

## 12. 最终结论

**PARTIAL PASS**

- 功能性验收（模型 SHA/结构/缺失值/标签语义、21 维特征、五份 WAV 的 A/B/C 三路真实预测、前后端接口与五项可视化、完整/部分 PDF 实际渲染、EEG 回归、全部测试套件）**全部通过，未发现 P0/P1 缺陷**。
- 但 1 项明确的仓库卫生检查项**未通过**：跟踪 Markdown 含本机绝对路径（P2-1）；另有 4 项 P2 一致性问题（`source_note` URL 损坏、前端 live 测试陈旧失效、代码内“未交付”陈旧文案、实施报告逐样本一致标记与自身隐私口径冲突）。
- 因此整体判定为 **PARTIAL PASS**：Round 4 的核心交付（真实语音 V2 接入与端到端链路）可接受；建议完成上述 P2 整改（尤其 P2-1 与 P2-3）后即可重审为 PASS。

关键证据文件（均在 `..\_review_round4\`）：

- `model_inspection.json`、`predict_compare.json`、`wav_integrity.json`
- `api_checks.json`、`api_summary.txt`、`partial_api_analyze.json`
- `e2e.json`（`all_pass=true`）
- `full_report.pdf`（191,819 B，3 页，SHA-256 `eeb106dc…acdf51`）、`full_report_verification.json`、`pages_full\page-1..3.png`（909×1287 px）
- `partial_report.pdf`（227,193 B，3 页）、`partial_report_verification.json`、`pages_partial\page-1..3.png`
- `synthetic_headings_only.pdf`、`synthetic_verification.json`（抗欺骗测试：`all_pass=false`）
- `eeg_regression.json`、`unittest.log`、`frontend_live_test.log`
