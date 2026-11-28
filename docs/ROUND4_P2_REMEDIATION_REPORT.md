# Round 4 P2 最小整改报告

- 分支：`fix/round4-p2-remediation`
- 基线：`feat/round4-voice-integration` @ `244330bf39e5afebd5c1b26f8375efe3aa27760a`
- 日期：2026-11-28
- 结论：**PASS** —— 独立验收提出的 5 项 P2 全部最小整改并实测验证；未扩大范围，未重训模型、未改算法/样本、未改变五份预测结果。

## 1. 基线与分支

| 检查 | 实际结果 |
|---|---|
| 起始分支 / HEAD | `feat/round4-voice-integration` / `244330b`（与远程 GitHub API ref 一致） |
| 工作区 | 干净 |
| `main` | `e6128a0`（未修改） |
| Draft PR #2 | 未修改、未合并（仍 draft/open，head `7631eef`） |
| 整改分支 | 基于 `244330b` 创建 `fix/round4-p2-remediation` |

## 2. P2 修复清单

| 编号 | 问题 | 修复 | 涉及文件 |
|---|---|---|---|
| P2-1 | 公开文档含本机盘符绝对路径 | 改为仓库相对路径 `..\_external\androids_v2`；全仓 Markdown 盘符扫描 0 命中 | `docs/ROUND4_IMPLEMENTATION_REPORT.md` |
| P2-2 | 语音 `source_note` 的 GitHub URL 被路径正则截断为 `http` | Windows 绝对路径正则增加负向前瞻 `(?<![A-Za-z0-9])`，避免把 `https:` 中的 `s:` 当盘符；URL 完整保留、盘符路径仍被过滤 | `backend/app/services.py`、`backend/tests/test_api.py` |
| P2-3 | `frontend/tests/live_api.spec.js` 仍断言“语音模块暂未就绪”，启用 LIVE_API_BASE 即失败 | 重写为双模块成功联调：health 语音 ready、analyze=complete、报告 5 区块/19 导联/4 频段/语音波形+频谱/真实分数；不再以旧现实作为通过条件 | `frontend/tests/live_api.spec.js` |
| P2-4 | 代码/文案仍称语音“尚未交付” | 未就绪文案改为“语音模块暂未就绪（模型或演示音频不可用）”；docstring/注释/版本号同步为当前就绪现实；新增单元断言禁止“尚未交付”文案 | `frontend/src/views/AnalysisView.vue`、`frontend/tests/analysis.spec.js`、`backend/app/samples.py`、`backend/app/settings.py`、`src/voice/adapter.py` |
| P2-5 | 实施报告逐样本“与内部标签一致 ✅/❌”可反推真实标签 | 改为聚合披露：删除逐样本一致列与标记，只保留“4/5 一致（不指明样本与映射）”；README/语音状态/独立验收报告同步不再关联样本与内部标签 | `docs/ROUND4_IMPLEMENTATION_REPORT.md`、`README.md`、`docs/VOICE_MODULE_STATUS.md`、`docs/ROUND4_INDEPENDENT_ACCEPTANCE_REPORT.md` |

未修改：四份冻结方案、EEG 模型/数据处理、组员 V2 语音算法、五份 WAV、模型文件、预测结果。

## 3. 测试与运行证据

| 验证 | 命令 | 结果 |
|---|---|---|
| 后端（含 URL 保留与路径过滤用例） | `python -m pytest backend/tests -q` | **24 passed** |
| Round 1 + PDF 逻辑 | `python -m unittest discover -s tests` | **32 passed（OK）** |
| PDF 逻辑专项 | `python -m pytest tests/test_pdf_status.py tests/test_verify_pdf_integration.py -q` | **16 passed** |
| 前端默认（live 用例 skip） | `cd frontend; npm test` | **20 passed, 1 skipped** |
| **真实联调（LIVE_API_BASE）** | `$env:LIVE_API_BASE='http://127.0.0.1:8000'; npm test` | **21 passed（0 skipped）**，live 用例真实执行 |
| 前端构建 | `npm run build` | **成功** |
| 真实浏览器 E2E（5 份语音） | `node scripts/delivery/round4_full_e2e.mjs` | **all_pass=true，failures=[]**（页面标签/分数=API，语音波形+频谱真实渲染） |
| EEG 回归 | `python scripts/delivery/eeg_regression.py` | **ALL PASS**：EEG-01..05 与 Round 1 逐位一致；无效样本处理 PASS |

**URL 完整性实测**：`GET /api/analyze` 的 `voice.source_note` 含完整 `https://github.com/66lenomee66/-`；`_ABS_PATH_RE` 对 `D:\...`、`/home/...` 仍过滤。`/api/health` 版本为 `2.0.0-round4`。

**五份语音预测不变**（与 Round 4 验收一致）：66.9 / 69.7 / 12.6 / 42.0 / 41.3；标签 PT/PT/HC/HC/HC；`overall_status=complete`；削波质量信息照常返回。

## 4. PDF 回归

| 场景 | 文件 | 结果 |
|---|---|---|
| 完整（双模块） | `reports/generated/pdf/round4_full_report_remediation.pdf`（191,603 B，3 页 A4） | `scenario=full`、`all_pass=true`；语音波形/频谱 `TEXT_EVIDENCE_PRESENT`；EEG/整份 `PASS_TEXT_EVIDENCE`；渲染页逐页检查通过 |
| 部分（语音缺失） | `reports/generated/pdf/round4_partial_report_remediation.pdf`（227,194 B，3 页 A4） | `scenario=partial`、`all_pass=true`；语音 `BLOCKED`、partial `PASS`；渲染页检查含部分分析横幅+语音占位 |

部分 PDF 的生成方式：临时隐藏本地 `samples_manifest.json`（Git 忽略资源），在 8001 启动一个模拟语音缺失的后端生成 PDF，随后立即恢复清单（已验证恢复后主服务 `voice.ready=true`，5 份样本可用）。未修改任何音频/模型或公开资源。

## 5. 隐私与数据安全检查

| 检查 | 结果 |
|---|---|
| Git 跟踪 WAV/PKL/ZIP/PDF/NPZ/内部映射/清单 | **无** |
| 公开文档真实原始文件名/受试者编号 | **0 命中** |
| 公开 Markdown 盘符绝对路径 | **0 命中** |
| 逐样本“与内部标签一致 ✅/❌” | **0 命中**（仅聚合披露） |
| `git diff --check` | OK |
| 模型/算法/WAV/预测结果改动 | **无** |
| 冻结方案 / main / Draft PR #2 | **未修改** |

## 6. 未验证与局限

1. 模型训练记录的 scikit-learn 1.9.0 环境未复跑（本机为 1.9.1，仅版本警告，预测链路已实测）。
2. 真实模块超时仍为模拟验证（未触发真实 TIMEOUT）。
3. 浏览器兼容性仍主要验证 Microsoft Edge。
4. 打印对话框“手动另存为 PDF”未自动化（以打印媒体 + CDP 管线等价验证）。
5. 部分 PDF 通过“临时隐藏本地清单 + 独立 8001 服务”生成，未新增 env 覆盖机制（属本地资源操作，已恢复）。

## 7. Git 状态

- 分支：`fix/round4-p2-remediation`（基于 `244330b`）
- 整改提交：`cf053d41002e68f01aa802cc940ae046b56e1999`
- 本报告提交：随后一个提交（HEAD 以远程分支为准）
- 未创建 PR、未合并、未修改 main 与 Draft PR #2。

---

**结论：PASS。** 5 项 P2 已按最小范围修复并有实际运行证据；原有 EEG/语音/PDF/前端行为未回归，五份真实预测结果未改变。等待项目负责人独立验收。
