"""Deferred write surface (P11-T3 / design §15.2). No production caller."""

from __future__ import annotations

import json
from typing import Any

def write_propose(*_args: Any, **_kwargs: Any) -> str:
    return json.dumps({"ok": False, "reason": "deferred_t4"})


def write_confirm(*_args: Any, **_kwargs: Any) -> str:
    return json.dumps({"ok": False, "reason": "deferred_t4"})


def write_correct(*_args: Any, **_kwargs: Any) -> str:
    return json.dumps({"ok": False, "reason": "deferred_t4"})


def write_retract(*_args: Any, **_kwargs: Any) -> str:
    return json.dumps({"ok": False, "reason": "deferred_t4"})


def write_link(*_args: Any, **_kwargs: Any) -> str:
    return json.dumps({"ok": False, "reason": "deferred_t4"})


def write_resolve(*_args: Any, **_kwargs: Any) -> str:
    return json.dumps({"ok": False, "reason": "deferred_t4"})


def write_forget(*_args: Any, **_kwargs: Any) -> str:
    return json.dumps({"ok": False, "reason": "deferred_t5"})