# 本地 API 文档（Round 2）

- 服务：FastAPI，默认 `http://127.0.0.1:8000`
- 交互式文档：`http://127.0.0.1:8000/api/docs`（OpenAPI：`/api/openapi.json`）
- 只做本地运行；无数据库、Docker、Redis、微服务、云部署。
- 每个模块的返回结构严格遵循冻结契约 `src/common/contract.py` 与
  `docs/INTERFACE_CONTRACT.md`；本文只补充 HTTP 层的请求/响应封装。

## 1. 模块就绪状态

| 模块 | 当前状态 | 说明 |
|---|---|---|
| EEG | 就绪 | 五份真实样本 EEG-01..05，模型与本地数据齐全 |
| 语音 | **未就绪** | `androids_model_v2.pkl` 与五份 WAV 未交付；接口保留接入能力 |

语音缺失不阻塞 EEG：`POST /api/analyze` 仍会返回 EEG 真实结果，并把语音模块
标记为 `status="failed"` + `error.code="MODEL_MISSING"`，整体 `overall_status="partial"`。

## 2. GET /api/health

响应示例：

```json
{
  "status": "ok",
  "service": "AI+医学双模态辅助分析平台 API",
  "version": "2.0.0-round3",
  "time_utc": "2026-11-28T02:11:14+00:00",
  "modules": {
    "eeg": { "ready": true, "n_samples": 5, "message": null },
    "voice": { "ready": false, "n_samples": 0, "message": "语音模块暂未就绪" }
  }
}
```

## 3. GET /api/samples

只返回公开字段（`sample_id`、`display_name`、`description`），
**不返回内部受试者编号、真实标签、文件路径或文件名**。

```json
{
  "eeg": {
    "ready": true,
    "status": "ready",
    "message": null,
    "samples": [
      { "sample_id": "EEG-01", "display_name": "EEG 样本 01", "description": "闭眼静息态脑电记录（10 秒多导联片段）" }
    ]
  },
  "voice": {
    "ready": false,
    "status": "not_ready",
    "message": "语音模块暂未就绪",
    "samples": []
  }
}
```

语音资源到位后，只需放置 `data/voice/samples_manifest.json` 与 WAV 文件，
接口即返回真实语音样本，无需修改后端代码（清单格式见 `docs/VOICE_MODULE_STATUS.md`）。

## 4. POST /api/analyze

请求：

```json
{ "eeg_sample_id": "EEG-01", "voice_sample_id": null }
```

- `eeg_sample_id`：必填，`EEG-01`..`EEG-05`。
- `voice_sample_id`：语音资源就绪后使用；未就绪时可不传。

响应（语音未就绪时）：

```json
{
  "overall_status": "partial",
  "analyzed_at": "2026-11-28T02:11:15+00:00",
  "eeg": { "...": "符合统一契约，status=success" },
  "voice": {
    "module": "voice",
    "status": "failed",
    "sample_id": "VOICE-NA",
    "predicted_label": null,
    "model_score": null,
    "score_description": "",
    "quality": {},
    "visualization": {},
    "source_note": "…",
    "error": { "code": "MODEL_MISSING", "message": "语音模块暂未就绪：…" }
  }
}
```

`overall_status` 取值：

| 值 | 含义 |
|---|---|
| `complete` | 两个模块都成功 |
| `partial` | 仅一个模块成功（当前语音未交付时的常态） |
| `failed` | 两个模块都失败 |

约束：

- 两个模块独立返回，任何情况下都不相加、不平均、不融合为综合患病概率。
- 失败模块不携带 `predicted_label` / `model_score` / `visualization`。
- EEG 的 `model_score` 是 logit 决策分数；语音的 `model_score` 是 0–100 未校准分数；
  两者都不是患病概率。
- 后端返回前用 `src.common.contract.validate_result` 校验，并在返回前过滤内部字段
  （`internal_subject_id`、`archive_label_of_record`）与本地绝对路径。

## 5. 错误码

模块级错误码见 `docs/INTERFACE_CONTRACT.md` §5。后端另有两个 HTTP/封装级错误：

| 位置 | code | 含义 |
|---|---|---|
| HTTP 422 | — | 请求体缺少必填字段 |
| 模块结果 | `INTERNAL_ERROR` | 模块内部异常（已隔离，不影响另一模块） |
| 模块结果 | `TIMEOUT` | 模块超过时间预算（EEG 120 s / 语音 300 s），立即返回超时状态、不再等待该模块，不影响另一模块；前端提示「分析超时」 |

## 6. 本地启动

```bat
:: 方式一：一键（构建前端 + 启动，默认 http://127.0.0.1:8000）
start_local.bat

:: 方式二：分别启动
python -m pip install -r requirements.txt
scripts\build_frontend.bat
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

:: 开发模式（前端热更新，/api 由 Vite 代理到 8000）
cd frontend && npm install && npm run dev   :: http://127.0.0.1:5173
```

## 7. 测试

```bat
python -m pytest backend/tests -v
cd frontend && npm test
```

真实后端联调（先启动后端）：

```powershell
$env:LIVE_API_BASE='http://127.0.0.1:8000'; cd frontend; npm test
```
