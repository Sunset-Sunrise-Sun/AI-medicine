"""FastAPI application for Round 2 (local only, no database/Docker/cloud).

Endpoints
---------
GET  /api/health     service + module readiness
GET  /api/samples    preset EEG/voice sample catalog (public fields only)
POST /api/analyze    real inference for one EEG + optional voice sample
GET  /api/docs       interactive API documentation (OpenAPI)

When ``frontend/dist`` exists it is served as the single-page application at
``/`` so the whole product runs on one local port.  During development the Vite
dev server (port 5173) proxies ``/api`` to this service.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app import REPO_ROOT  # noqa: F401  (ensures sys.path side effect)
from backend.app import samples as registry
from backend.app import services
from backend.app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    HealthResponse,
    SamplesResponse,
)
from backend.app.settings import (
    API_PREFIX,
    DEV_ORIGINS,
    FRONTEND_DIST,
    SERVICE_NAME,
    SERVICE_VERSION,
)

app = FastAPI(
    title=SERVICE_NAME,
    version=SERVICE_VERSION,
    description=(
        "本地研究演示原型 API。EEG 与语音为两个独立模块，各自返回统一契约；"
        "不生成融合患病概率，不输出临床诊断。"
    ),
    docs_url=f"{API_PREFIX}/docs",
    redoc_url=None,
    openapi_url=f"{API_PREFIX}/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=DEV_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


def _module_health() -> dict[str, dict]:
    eeg = registry.eeg_status()
    voice = registry.voice_status()
    return {
        "eeg": {
            "ready": eeg["ready"],
            "n_samples": eeg["n_samples"],
            "message": eeg.get("message"),
        },
        "voice": {
            "ready": voice["ready"],
            "n_samples": voice["n_samples"],
            "message": voice.get("message"),
        },
    }


@app.get(f"{API_PREFIX}/health", response_model=HealthResponse, tags=["system"])
def health() -> dict[str, Any]:
    modules = _module_health()
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "version": SERVICE_VERSION,
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "modules": modules,
    }


@app.get(f"{API_PREFIX}/samples", response_model=SamplesResponse, tags=["samples"])
def samples() -> dict[str, Any]:
    eeg = registry.eeg_status()
    voice = registry.voice_status()
    return {
        "eeg": {
            "ready": eeg["ready"],
            "status": "ready" if eeg["ready"] else "not_ready",
            "message": eeg.get("message"),
            "samples": registry.eeg_samples(),
        },
        "voice": {
            "ready": voice["ready"],
            "status": "ready" if voice["ready"] else "not_ready",
            "message": voice.get("message"),
            "samples": registry.voice_samples(),
        },
    }


@app.post(f"{API_PREFIX}/analyze", response_model=AnalyzeResponse, tags=["analysis"])
def analyze(payload: AnalyzeRequest) -> dict[str, Any]:
    try:
        return services.analyze(payload.eeg_sample_id, payload.voice_sample_id)
    except services.ContractViolation as exc:
        # A module produced a payload that breaks the frozen contract. This is a
        # server-side defect; report it instead of returning a malformed result.
        raise HTTPException(
            status_code=500, detail="分析结果未通过接口契约校验，已中止返回。"
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------------------------------------------------------- static SPA
if FRONTEND_DIST.exists():
    _assets = FRONTEND_DIST / "assets"
    if _assets.exists():
        app.mount("/assets", StaticFiles(directory=_assets), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        if full_path.startswith("api"):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and FRONTEND_DIST in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
else:

    @app.get("/", include_in_schema=False)
    def frontend_not_built() -> dict[str, str]:
        return {
            "service": SERVICE_NAME,
            "message": "前端尚未构建。请在 frontend/ 目录执行 npm install 与 npm run build。",
            "api_docs": f"{API_PREFIX}/docs",
        }


__all__ = ["app"]
