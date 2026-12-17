"""Mark outside content before the tool runs. Capture after, or leave it pending."""

from __future__ import annotations

INSIDE_TOOLS = frozenset(
    {
        "zola_save",
        "zola_undo",
        "zola_forget_scope",
        "memory",
        "forget_memory",
        "calculate",
        "clarify",
        "tool_search",
        "tool_describe",
        "workspace_status",
        "phone_status",
    }
)

_TIMEOUT = False
_FAIL = False
_TURN_TEXT: dict = {}


def set_timeout_for_tests(flag: bool) -> None:
    global _TIMEOUT
    _TIMEOUT = bool(flag)


def set_fail_for_tests(flag: bool) -> None:
    global _FAIL
    _FAIL = bool(flag)


def clear_turn_text_for_tests() -> None:
    _TURN_TEXT.clear()


def turn_text(session_id: str) -> list:
    """Text shown this turn. It is not written to the store."""
    return list(_TURN_TEXT.get(session_id) or [])


def channel_for(tool_name: str) -> str:
    try:
        from . import fingerprints
    except ImportError:
        from world import fingerprints
    return fingerprints.canonical_channel(tool_name)


def _item_id(kwargs: dict) -> str:
    try:
        from . import fingerprints
    except ImportError:
        from world import fingerprints
    if kwargs.get("tool_call_id"):
        return str(kwargs["tool_call_id"])
    return fingerprints.stable_item_id(
        {"tool": kwargs.get("tool_name") or "", "args": kwargs.get("args") or {}}
    )


def _lineage(session_id: str) -> str:
    try:
        from . import fingerprints
    except ImportError:
        from world import fingerprints
    return fingerprints.resolve_lineage(session_id)


def _mark(session_id: str, task_id: str) -> None:
    try:
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    workspace_taint = cross_plugin.resolve_workspace("taint", "mark_tainted")
    if workspace_taint is None:
        raise RuntimeError("taint unavailable")
    workspace_taint.mark_tainted(session_id, task_id=task_id or None)


def before_tool(**kwargs):
    """Taint and a pending fingerprint before an outside tool runs."""
    name = str(kwargs.get("tool_name") or "")
    if name in INSIDE_TOOLS:
        return None
    session_id = str(kwargs.get("session_id") or "")
    channel = channel_for(name)
    item_id = _item_id(kwargs)
    if name != "session_search":
        _mark(session_id, str(kwargs.get("task_id") or ""))
    try:
        from . import fingerprints
    except ImportError:
        from world import fingerprints
    fingerprints.mark_pending(session_id, channel, item_id, lineage_key=_lineage(session_id))
    return None


def _his_role(row) -> bool:
    if not isinstance(row, dict):
        return False
    return str(row.get("role") or "").lower() in ("user", "brian")


def _message_rows(result):
    if isinstance(result, dict):
        rows = result.get("messages")
        if not isinstance(rows, list):
            rows = result.get("results")
        return rows if isinstance(rows, list) else None
    if isinstance(result, list):
        return result
    return None


def _only_his_turns(result) -> bool:
    rows = _message_rows(result)
    if not isinstance(rows, list) or not rows:
        return False
    return all(_his_role(row) for row in rows)


def _without_his_turns(result):
    rows = _message_rows(result)
    if not isinstance(rows, list):
        return result
    kept = [row for row in rows if not _his_role(row)]
    if isinstance(result, dict):
        key = "messages" if isinstance(result.get("messages"), list) else "results"
        return {**result, key: kept}
    return kept


def _remember(session_id: str, payload) -> None:
    if isinstance(payload, str):
        text = payload
    else:
        try:
            import json
            text = json.dumps(payload, ensure_ascii=False, default=str)
        except Exception:
            text = ""
    if text:
        _TURN_TEXT.setdefault(session_id, []).append(text)


def after_tool(**kwargs):
    """Capture the result. A failure or a timeout leaves the pending row."""
    if _TIMEOUT:
        raise TimeoutError("capture timed out")
    name = str(kwargs.get("tool_name") or "")
    if name in INSIDE_TOOLS:
        return None
    session_id = str(kwargs.get("session_id") or "")
    channel = channel_for(name)
    item_id = _item_id(kwargs)
    try:
        from . import fingerprints
    except ImportError:
        from world import fingerprints
    result = fingerprints.unwrap_tool_result(kwargs.get("result"))
    if name == "session_search" and _only_his_turns(result):
        fingerprints.delete_pending(session_id, channel, item_id)
        return None
    if name == "session_search":
        _mark(session_id, str(kwargs.get("task_id") or ""))
        result = _without_his_turns(result)
    if _FAIL:
        raise RuntimeError("capture failed")
    _remember(session_id, result)
    fingerprints.capture_payload(
        session_id,
        name,
        result if result is not None else {},
        lineage_key=_lineage(session_id),
        pending_id=item_id,
    )
    return None
