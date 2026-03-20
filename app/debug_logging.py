from __future__ import annotations

import json
import os
import time
from typing import Any


DEBUG_LOG_PATH = "/Users/penso/Documents/Challenge/.cursor/debug.log"


def log_debug_ndjson(
    hypothesis_id: str,
    location: str,
    message: str,
    data: dict[str, Any] | None = None,
    run_id: str = "debug",
) -> None:
    """
    Escribe un NDJSON line en `DEBUG_LOG_PATH`.
    No levanta excepciones para no romper la app.
    """
    payload: dict[str, Any] = {
        "id": f"log_{int(time.time() * 1000)}",
        "timestamp": int(time.time() * 1000),
        "runId": run_id,
        "hypothesisId": hypothesis_id,
        "location": location,
        "message": message,
        "data": data or {},
    }
    try:
        os.makedirs(os.path.dirname(DEBUG_LOG_PATH), exist_ok=True)
        with open(DEBUG_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=True) + "\n")
    except Exception:
        pass

