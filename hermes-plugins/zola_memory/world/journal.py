"""Forget journal outside the profile. forget.py is the only caller that appends."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List

try:
    from .. import log as memlog
except ImportError:
    import log as memlog


def journal_path(hermes_home: Path) -> Path:
    """Outside the profile root, so a profile restore neither copies nor displaces it."""
    # P11-T6: PROC1 walks the profile only. This file is not in that walk.
    home = Path(hermes_home)
    if home.parent.name.lower() == "profiles":
        root = home.parent.parent / "forget-journal"
    else:
        root = home.parent / "forget-journal"
    root.mkdir(parents=True, exist_ok=True)
    return root / f"{home.name}.jsonl"


def append_record(path: Path, record: Dict[str, Any]) -> bool:
    line = json.dumps(record, separators=(",", ":"), sort_keys=True) + "\n"
    try:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(line)
            handle.flush()
            os.fsync(handle.fileno())
    except OSError:
        memlog.write_event("zola_memory.journal_failed", reason="append")
        return False
    return True


def read_records(path: Path) -> List[Dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        memlog.write_event("zola_memory.journal_failed", reason="read")
        return []
    lines = raw.splitlines()
    records: List[Dict[str, Any]] = []
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except ValueError:
            if index == len(lines) - 1:
                memlog.write_event("zola_memory.journal_torn", reason="tail")
                continue
            memlog.write_event("zola_memory.journal_torn", reason="line")
            continue
        if isinstance(payload, dict):
            records.append(payload)
    return records


def open_intents(path: Path) -> List[Dict[str, Any]]:
    """Intent records that have no cancelled marker. Committed or not, they apply."""
    cancelled = set()
    intents = []
    for record in read_records(path):
        marker = str(record.get("marker") or "")
        forget_id = str(record.get("forget_id") or "")
        if marker == "cancelled" and forget_id:
            cancelled.add(forget_id)
        elif marker == "intent" and forget_id:
            intents.append(record)
    return [row for row in intents if str(row.get("forget_id")) not in cancelled]


def import_keys_to_skip(path: Path) -> set:
    keys = set()
    for record in open_intents(path):
        for key in record.get("import_keys") or []:
            if key:
                keys.add(str(key))
    return keys
