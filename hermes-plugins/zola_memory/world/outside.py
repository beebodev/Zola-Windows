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
    return fingerprints.TOOL_CHANNEL.get(tool_name, "tool_result")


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
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    workspace_taint = cross_plugin.resolve_workspace("taint", "lineage_root")
    if workspace_taint is None:
        return ""
    try:
        return str(workspace_taint.lineage_root(session_id) or "")
    except Exception:
        return ""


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


def _only_his_turns(result) -> bool:
    rows = None
    if isinstance(result, dict):
        rows = result.get("messages") or result.get("results")
    elif isinstance(result, list):
        rows = result
    if not isinstance(rows, list) or not rows:
        return False
    for row in rows:
        if not isinstance(row, dict):
            return False
        if str(row.get("role") or "") not in ("user", "brian"):
            return False
    return True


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
    result = kwargs.get("result")
    try:
        from . import fingerprints
    except ImportError:
        from world import fingerprints
    if name == "session_search" and _only_his_turns(result):
        fingerprints.delete_pending(session_id, channel, item_id)
        return None
    if name == "session_search":
        _mark(session_id, str(kwargs.get("task_id") or ""))
    if str(kwargs.get("status") or "") == "error":
        return None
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
