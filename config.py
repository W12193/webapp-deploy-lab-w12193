"""集中读取环境变量：同一份代码在 IaaS 与 PaaS 上不改一行即可运行。"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path


def _port() -> int:
    value = int(os.environ.get("PORT", "3000"))
    if not 1 <= value <= 65535:
        raise ValueError(f"Invalid PORT: {value}")
    return value


PORT = _port()
HOST = os.environ.get("HOST", "0.0.0.0")

STORAGE = os.environ.get("STORAGE", "file").lower()
if STORAGE not in ("file", "memory"):
    raise ValueError(f"Invalid STORAGE: {STORAGE} (expected file or memory)")

DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parent / "data"))

PLATFORM = os.environ.get("PLATFORM", "local")
# 与 Node 版共用 NODE_ENV 变量名，便于两套方案逐项对照
APP_ENV = os.environ.get("NODE_ENV", "development")
APP_VERSION = os.environ.get("APP_VERSION", "1.0.0")
STARTED_AT = datetime.now(timezone.utc).isoformat()
