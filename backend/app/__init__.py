"""Round 2 backend package.

Inserting the repository root on ``sys.path`` here (once, before any ``src.*``
import) keeps ``src.common.contract``, ``src.eeg.predict`` and
``src.voice.adapter`` importable no matter how uvicorn is launched.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
