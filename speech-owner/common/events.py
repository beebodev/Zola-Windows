# Ported from speech-spike-2/common/events.py
# Source SHA-256: eb6924d3d26afa094601256766267ee2c2a32aa446bdaa52862b376627726679
# Spike tree and hermes-agent are not modified.
"""JSONL event log: one line per event {t_ns, reply_id, event, **fields}."""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Callable, Optional

from .clock import now_ns


class EventLog:
    def __init__(self, path, clock: Callable[[], int] = now_ns, redactor: Optional[Callable[[str], str]] = None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock
        self._redactor = redactor  # e.g. lambda s: redact_key_like(s, keys)
        self._lock = threading.Lock()
        self._fh = open(self.path, "a", encoding="utf-8", newline="\n")

    def log(self, event: str, reply_id=None, t_ns: Optional[int] = None, **fields) -> int:
        """Append one event. Returns the t_ns used. Thread-safe."""
        t = self._clock() if t_ns is None else int(t_ns)
        rec = {"t_ns": t, "reply_id": reply_id, "event": event}
        rec.update(fields)
        line = json.dumps(rec, ensure_ascii=False, default=str)
        if self._redactor:
            line = self._redactor(line)
        with self._lock:
            self._fh.write(line + "\n")
            self._fh.flush()
        return t

    def close(self) -> None:
        with self._lock:
            if not self._fh.closed:
                self._fh.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
