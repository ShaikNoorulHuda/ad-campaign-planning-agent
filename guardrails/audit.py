"""Append-only per-session audit log — the single source of truth for
/trace/{session_id} replay (api/main.py) and the ops dashboard
(ops/dashboard.py). One JSONL file per session under audit_log_dir.
"""

import json
import os
import re
from datetime import datetime, timezone

# Session IDs must be alphanumeric, underscore, or hyphen to prevent path traversal.
_SAFE_SESSION_ID = re.compile(r"^[A-Za-z0-9_-]+$")


class AuditLogger:
    def __init__(self, audit_log_dir: str):
        self._dir = audit_log_dir
        os.makedirs(self._dir, exist_ok=True)

    def _path(self, session_id: str) -> str:
        if not _SAFE_SESSION_ID.match(session_id):
            raise ValueError(f"invalid session_id: {session_id!r}")
        return os.path.join(self._dir, f"{session_id}.jsonl")

    def log_event(self, session_id: str, event_type: str, payload: dict) -> None:
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "session_id": session_id,
            "event_type": event_type,
            "payload": payload,
        }
        with open(self._path(session_id), "a", encoding="utf-8") as f:
            f.write(json.dumps(record, default=str) + "\n")

    def read_session(self, session_id: str) -> list[dict]:
        path = self._path(session_id)
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
