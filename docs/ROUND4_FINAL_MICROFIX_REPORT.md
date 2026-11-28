# Round 4 Final Microfix — D1 / D3 报告

- 分支：`fix/round4-p2-remediation`
- 基线：`538c303a2508bf332cf0e9afd9e87b9d9202f005`
- 日期：2026-11-28
- 本轮范围：仅修复最终独立验收的 D1、D3；D4 保留待项目负责人决策。

## 1. Git 基线

| 检查 | 实际结果 |
|---|---|
| 起始分支 / HEAD | `fix/round4-p2-remediation` / `538c303` |
| 远程 HEAD | GitHub API ref 同为 `538c303`（一致） |
| 工作区 | 干净；仅保留未跟踪的独立验收报告 `docs/ROUND4_FINAL_INDEPENDENT_AUDIT.md`（未提交、未修改） |
| 既有提交 | 未 reset、未覆盖、未改写；本轮正常追加提交 |
| `main` | `e6128a0`（未修改） |
| Draft PR #2 | 未修改、未合并 |

## 2. D1：机器路径修复

**修改前**（`scripts/voice/check_round1.py` "训练数据" 检查）：

- 硬编码了一段以盘符开头的第三方 README 示例绝对路径；
- 通过 `Path('<盘符>:/').exists()` 探测固定盘符；
- 两者均属机器专属信息，且无法在新环境复用。

**修改后**：

| 能力 | 实现 |
|---|---|
| 命令行参数 | 新增 `--androids-repo PATH` |
| 环境变量 | 新增 `$ANDROIDS_REPO` |
| 默认值 | 仓库相对路径 `data/external/androids_corpus`（无盘符、无用户名） |
| 优先级 | CLI > 环境变量 > 仓库相对默认 |
| 缺失提示 | 目录不存在时输出 `BLOCKED`：说明来源、路径与两种配置方式，并明确"未找到，不中断检查"；不崩溃 |
| 目录校验 | 存在时检查 `fold-lists.csv` 与 `Reading-Task/audio`，通过则 `PASS`，缺清单则 `BLOCKED` |
| 既有功能 | 原有 6 项代码检查、运行检查、模型/样本/适配器/契约检查逻辑全部保留 |
| JSON | 机器可读报告新增 `training_data_dir` / `training_data_source` |

新增 `resolve_androids_repo()` 与 `describe_training_data()` 两个纯函数，便于无副作用测试；`check_round1.py` 不再包含任何盘符路径或固定盘符探测。

## 3. D3：URL/路径过滤测试补齐

`backend/tests/test_api.py` 新增 `test_clean_text_url_and_path_matrix`，显式覆盖：

| 用例 | 断言 |
|---|---|
| `https://github.com/66lenomee66/-` | 完整保留 |
| `https://example.com:8443/path` | 完整保留（带端口 URL 不被误伤） |
| `http://127.0.0.1:8000/api` | 完整保留 |
| 正斜杠盘符的合成示例路径 | 被过滤 |
| 反斜杠盘符的合成示例路径 | 被过滤 |
| 合成 Unix 家目录/挂载路径 | 被过滤 |
| `中文：冒号不是路径` | 不被修改（冒号不被误判） |

实现逻辑未改动（无需修改 `services.py`）；仅补测试覆盖。上述路径均为明确的合成测试夹具，不涉及真实机器路径。

## 4. 修改文件清单

| 文件 | 类型 |
|---|---|
| `scripts/voice/check_round1.py` | 修改：D1 可配置路径 + 移除固定盘符 |
| `tests/test_voice_check_round1.py` | 新增：D1 路径解析/缺失/默认行为测试（4 项） |
| `backend/tests/test_api.py` | 修改：D3 URL/路径过滤矩阵测试 |
| `docs/ROUND4_FINAL_MICROFIX_REPORT.md` | 新增：本报告 |

未修改：四份冻结方案、EEG 算法/模型/数据处理、组员 V2 语音算法、五份 WAV、模型文件、前端页面、API 契约、PDF 业务逻辑。未提交未跟踪的独立验收报告。

## 5. 全量回归结果（本轮实际执行）

| 测试 | 实际结果 |
|---|---|
| `python -m pytest backend/tests -q` | **25 passed**（原 24 + D3 1 项） |
| `python -m unittest discover -s tests -v` | **36 passed（OK）**（原 32 + D1 4 项） |
| `python -m pytest tests/test_pdf_status.py -q` | **8 passed** |
| `python -m pytest tests/test_verify_pdf_integration.py -q` | **8 passed** |
| `cd frontend && npm test` | **20 passed, 1 skipped** |
| `cd frontend && npm run build` | **成功** |
| LIVE_API_BASE 联调 | **21 passed（0 skipped / 0 failed）** |
| EEG 五样本回归 | **ALL PASS**（EEG-01..05 与 Round 1 逐位一致；无效样本 PASS） |
| 语音五样本真实推理 | 5/5 `complete`，分数 66.9/69.7/12.6/42.0/41.3，削波信息不变 |
| 完整 PDF（既有文件复验） | 3 页，`scenario=full`、`all_pass=true` |
| 部分 PDF（既有文件复验） | 3 页，`scenario=partial`、`all_pass=true`、语音 `BLOCKED` |
| `git diff --check` | **OK** |

D1 CLI 冒烟：`python scripts/voice/check_round1.py --androids-repo data/external/does-not-exist` 输出清晰的 `BLOCKED` 训练数据行，进程正常结束。

## 6. 全仓隐私扫描（当前分支跟踪文件）

| 检查 | 结果 |
|---|---|
| Windows 盘符绝对路径 | 仅剩测试夹具中的合成示例（`backend/tests/test_api.py` 的示例盘符路径与 `frontend/tests/report.spec.js` 的禁止路径正则）；**无真实机器路径** |
| Unix 机器绝对路径 | 仅测试夹具中的 `demo` 合成路径，非真实用户路径 |
| 真实受试者编号 / 原始样本文件名 | **0 命中** |
| EDF / WAV / PKL / ZIP / NPZ / JOBLIB / PDF / 内部映射 / 清单 | **未跟踪** |
| `.gitignore` | `data/`、`models/`、`reports/generated/` 仍被忽略 |
| 未跟踪文件 | 仅保留独立验收报告，未提交 |

`scripts/voice/check_round1.py` 已无任何盘符路径或固定盘符探测。

## 7. Git 提交 SHA 与远程状态

| 项目 | 值 |
|---|---|
| 本轮整改提交 | `3162609da8070456dddbca4d37aeb32671c1f5ed` |
| 本报告提交 | 随后一个提交（最终 HEAD 以远程分支为准） |
| 远程分支 | `origin/fix/round4-p2-remediation`（普通推送，无 force） |
| 新 PR | 未创建 |
| `main` / Draft PR #2 | 未修改 / 未合并 |

## 8. 未解决问题

1. **D4（历史隐私）**：旧提交与旧远端分支仍保留整改前的逐样本标签一致性信息与机器路径；本轮按约束不改写历史，等待项目负责人决策。
2. NV1：scikit-learn 1.9.0 训练环境未复跑（本机 1.9.1，仅版本警告）。
3. NV2：真实模块 TIMEOUT 未触发（仍为模拟验证）。
4. NV3：打印对话框"手动另存为 PDF"未自动化。
5. NV4：浏览器兼容性仅验证 Microsoft Edge。

---

## 结论

- **D1：PASS** —— 机器专属路径与固定盘符探测已移除，改为 CLI/环境变量/仓库相对默认，缺失时清晰提示且不崩溃；检查功能保留；新增 4 项测试通过。
- **D3：PASS** —— URL（含端口/GitHub）保留、盘符与 Unix 路径过滤均有显式测试，原有脱敏无回归。
- **D4：保留待决策** —— 历史隐私未处理（按约束不改写历史）。
- **本轮整体：PASS** —— 全量回归与隐私扫描通过，未产生越界修改。

本轮完成后停止，不继续开发其他功能。
