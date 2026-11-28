"""Local filesystem settings for the Round 2 backend.

Everything is local: no database, no Docker, no cloud, no environment service.
The real EEG files and model weights stay under ``data/`` and ``models/`` which
are git-ignored; the backend only reads them.
"""

from __future__ import annotations

from pathlib import Path

from backend.app import REPO_ROOT

#: Built Vue application (served by FastAPI when present).
FRONTEND_DIST: Path = REPO_ROOT / "frontend" / "dist"

#: Optional voice sample drop-in directory + manifest (resources not delivered yet).
VOICE_DATA_DIR: Path = REPO_ROOT / "data" / "voice"
VOICE_MANIFEST: Path = VOICE_DATA_DIR / "samples_manifest.json"

#: Frontend dev-server origins allowed to call the API (vite defaults).
DEV_ORIGINS = [
    "http://127.0.0.1:5173",
    "http://localhost:5173",
]

API_PREFIX = "/api"
SERVICE_NAME = "AI+医学双模态辅助分析平台 API"
SERVICE_VERSION = "2.0.0-round3"
