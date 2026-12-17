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
        # A batch wrapper. Each entry is marked on its own call. A rejected
        # batch never runs those calls, so the wrapper must not leave a pending
        # row or a taint mark. That mark made his next sentence coverage unknown.
        "tool_call",
        "workspace_status",
        "phone_status",
    }
)

_TIMEOUT = False
_FAIL = False
# One turn of message bodies, keyed by conversation and turn. Not the JSON wrapper.
_TURN_TEXT: dict = {}
_TURN_CHANNEL: dict = {}
_CURRENT_TURN: dict = {}
TURN_TEXT_CAP = 32000
_BODY_KEYS = frozenset({"body", "text", "snippet", "content", "message", "plain"})


def set_timeout_for_tests(flag: bool) -> None:
    global _TIMEOUT
    _TIMEOUT = bool(flag)


def set_fail_for_tests(flag: bool) -> None:
    global _FAIL
    _FAIL = bool(flag)


def clear_turn_text_for_tests() -> None:
    _TURN_TEXT.clear()
    _TURN_CHANNEL.clear()
    _CURRENT_TURN.clear()


def note_turn(session_id: str, turn_id: str) -> None:
    """The turn that is open now. Earlier turns of this conversation are dropped."""
    session_id = str(session_id or "")
    turn_id = str(turn_id or "")
    _CURRENT_TURN[session_id] = turn_id
    for key in [key for key in _TURN_TEXT if key[0] == session_id and key[1] != turn_id]:
        _TURN_TEXT.pop(key, None)
        _TURN_CHANNEL.pop(key, None)


def end_turn(session_id: str, turn_id: str = "") -> None:
    """The turn is over. Its message text does not stay for a later turn."""
    session_id = str(session_id or "")
    turn_id = str(turn_id or "")
    if turn_id:
        _TURN_TEXT.pop((session_id, turn_id), None)
        _TURN_CHANNEL.pop((session_id, turn_id), None)
        if _CURRENT_TURN.get(session_id) == turn_id:
            _CURRENT_TURN.pop(session_id, None)
        return
    for key in [key for key in _TURN_TEXT if key[0] == session_id]:
        _TURN_TEXT.pop(key, None)
        _TURN_CHANNEL.pop(key, None)
    _CURRENT_TURN.pop(session_id, None)


def clear_shown(session_id: str = "") -> None:
    """A forget drops the message text held for that conversation."""
    if not session_id:
        _TURN_TEXT.clear()
        _TURN_CHANNEL.clear()
        _CURRENT_TURN.clear()
        return
    end_turn(str(session_id), "")


def turn_text(session_id: str) -> list:
    """Message bodies for the open turn. They are not written to the store."""
    session_id = str(session_id or "")
    turn_id = _CURRENT_TURN.get(session_id, "")
    return list(_TURN_TEXT.get((session_id, turn_id)) or [])


def turn_sources(session_id: str) -> list:
    """Bodies with the channel that produced them. The channel is derived, not hers."""
    session_id = str(session_id or "")
    turn_id = _CURRENT_TURN.get(session_id, "")
    texts = list(_TURN_TEXT.get((session_id, turn_id)) or [])
    channels = list(_TURN_CHANNEL.get((session_id, turn_id)) or [])
    found = []
    for index, text in enumerate(texts):
        channel = channels[index] if index < len(channels) else ""
        found.append({"text": text, "channel": channel})
    return found


def _message_bodies(payload) -> list:
    """Strings that are a message body. A status field is not one."""
    found = []

    def walk(node, key: str) -> None:
        if isinstance(node, str):
            if key in _BODY_KEYS or key == "":
                text = node.strip()
                if text:
                    found.append(text)
            return
        if isinstance(node, dict):
            for name, value in node.items():
                walk(value, str(name))
        elif isinstance(node, list):
            for item in node:
                walk(item, key)

    if isinstance(payload, str):
        walk(payload, "")
    else:
        walk(payload, "skip")
    return found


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


def _already_marked(session_id: str) -> bool:
    """A taint row for this session. A missing sessions row is not one.

    The save rule still fails closed through is_tainted. This check is only
    for the coverage gap: a gap means a capture was lost, not that Hermes has
    not written the session row yet.
    """
    try:
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    module = cross_plugin.resolve_workspace("taint", "is_tainted")
    if module is None:
        return False
    marked = getattr(module, "session_marked", None)
    if callable(marked):
        try:
            if marked(session_id):
                return True
            root = _lineage(session_id)
            if root and root != session_id and marked(root):
                return True
            return False
        except Exception:
            return True
    return _was_tainted(session_id)


def _was_tainted(session_id: str) -> bool:
    try:
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    module = cross_plugin.resolve_workspace("taint", "is_tainted")
    if module is None:
        return False
    try:
        return bool(module.is_tainted(session_id=session_id))
    except TypeError:
        return bool(module.is_tainted(session_id))


def _keep_unknown(session_id: str, lineage: str) -> None:
    try:
        from . import fingerprints
    except ImportError:
        from world import fingerprints
    if not fingerprints.note_gap(session_id, lineage, "unaccounted"):
        raise RuntimeError("coverage flag unavailable")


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
    was = _already_marked(session_id)
    if name != "session_search":
        _mark(session_id, str(kwargs.get("task_id") or ""))
    try:
        from . import fingerprints
    except ImportError:
        from world import fingerprints
    lineage = _lineage(session_id)
    if was and not fingerprints.has_accounted_call(session_id, lineage):
        _keep_unknown(session_id, lineage)
    try:
        fingerprints.mark_pending(session_id, channel, item_id, lineage_key=lineage)
    except Exception:
        _keep_unknown(session_id, lineage)
    return None


def _his_name(role) -> bool:
    return str(role or "").strip().lower() in ("user", "brian")


def _add_text(bucket: dict, text, role) -> None:
    if not isinstance(text, str) or not text.strip():
        return
    if _his_name(role):
        bucket["his"] = True
        return
    bucket["out"].append(text)


def _add_messages(bucket: dict, rows) -> None:
    if not isinstance(rows, list):
        return
    for row in rows:
        if not isinstance(row, dict):
            continue
        role = row.get("role") if str(row.get("role") or "").strip() else ""
        _add_text(bucket, row.get("content"), role)


def _add_discover_hit(bucket: dict, hit) -> None:
    if not isinstance(hit, dict):
        return
    role = hit.get("matched_role")
    _add_text(bucket, hit.get("snippet"), role if str(role or "").strip() else "")
    _add_text(bucket, hit.get("title"), "")
    for key in ("messages", "bookend_start", "bookend_end"):
        _add_messages(bucket, hit.get(key))


def _add_browse_hit(bucket: dict, hit) -> None:
    if not isinstance(hit, dict):
        return
    _add_text(bucket, hit.get("preview"), "")
    _add_text(bucket, hit.get("title"), "")


def _session_search_outside(payload):
    """Outside strings from a real session_search result.

    Returns (only_his, texts, known). An unrecognised shape is not known:
    its text is outside, and an empty extraction must not close the call.
    """
    try:
        from . import fingerprints
    except ImportError:
        from world import fingerprints
    if isinstance(payload, str):
        text = payload.strip()
        return False, ([text] if text else []), False
    if not isinstance(payload, dict):
        return False, fingerprints._outside_strings(payload), False
    bucket = {"his": False, "out": []}
    mode = str(payload.get("mode") or "")
    if mode == "browse":
        for hit in payload.get("results") or []:
            _add_browse_hit(bucket, hit)
        return bool(bucket["his"]) and not bucket["out"], list(bucket["out"]), True
    if mode in ("read", "scroll"):
        _add_messages(bucket, payload.get("messages"))
        return bool(bucket["his"]) and not bucket["out"], list(bucket["out"]), True
    hits = payload.get("results")
    if mode == "discover" or (
        isinstance(hits, list) and hits and isinstance(hits[0], dict) and (
            "snippet" in hits[0] or "matched_role" in hits[0] or "bookend_start" in hits[0]
        )
    ):
        for hit in hits or []:
            _add_discover_hit(bucket, hit)
        return bool(bucket["his"]) and not bucket["out"], list(bucket["out"]), True
    if isinstance(payload.get("messages"), list):
        _add_messages(bucket, payload.get("messages"))
        return bool(bucket["his"]) and not bucket["out"], list(bucket["out"]), True
    return False, fingerprints._outside_strings(payload), False


def _remember(session_id: str, payload, turn_id: str = "", channel: str = "") -> None:
    session_id = str(session_id or "")
    turn_id = str(turn_id or "")
    current = _CURRENT_TURN.get(session_id)
    if current is None:
        _CURRENT_TURN[session_id] = turn_id
        current = turn_id
    elif turn_id and turn_id != current:
        return
    key = (session_id, current)
    bucket = _TURN_TEXT.setdefault(key, [])
    channels = _TURN_CHANNEL.setdefault(key, [])
    used = sum(len(item) for item in bucket)
    for text in _message_bodies(payload):
        room = TURN_TEXT_CAP - used
        if room <= 0:
            return
        piece = text[:room]
        bucket.append(piece)
        channels.append(str(channel or ""))
        used += len(piece)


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
    if name == "session_search":
        only_his, texts, known = _session_search_outside(result)
        if known and only_his:
            fingerprints.delete_pending(session_id, channel, item_id)
            return None
        if known and not texts:
            fingerprints.close_pending(session_id, channel, item_id)
            return None
        if not texts:
            _keep_unknown(session_id, _lineage(session_id))
            return None
        _mark(session_id, str(kwargs.get("task_id") or ""))
        result = texts
    if _FAIL:
        raise RuntimeError("capture failed")
    _remember(session_id, result, str(kwargs.get("turn_id") or ""), channel)
    lineage = _lineage(session_id)
    stored = fingerprints.capture_payload(
        session_id,
        name,
        result if result is not None else {},
        lineage_key=lineage,
        pending_id=item_id,
    )
    if not stored:
        _keep_unknown(session_id, lineage)
    return None


def record_surfaced(session_id: str, rows) -> None:
    """Mail and text placed in context without a tool call.

    This is the owner for that content. It uses the same pending row, lineage,
    and durable flag as a tool result.
    """
    session_id = str(session_id or "")
    lineage = _lineage(session_id)
    was = _already_marked(session_id)
    _mark(session_id, "")
    try:
        from . import fingerprints
    except ImportError:
        from world import fingerprints
    if was and not fingerprints.has_accounted_call(session_id, lineage):
        _keep_unknown(session_id, lineage)
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        source = str(row.get("source") or "mail")
        if source in ("mail", "email", "gmail"):
            channel = "email"
        elif source in ("sms", "mms", "text"):
            channel = "text"
        else:
            channel = channel_for(source)
        item_id = fingerprints.stable_item_id(row)
        try:
            fingerprints.mark_pending(session_id, channel, item_id, lineage_key=lineage)
        except Exception:
            _keep_unknown(session_id, lineage)
            continue
        text = str(row.get("gist") or row.get("subject") or row.get("body") or "")
        stored = fingerprints.capture_payload(
            session_id,
            channel,
            {"id": item_id, "text": text, "subject": str(row.get("subject") or "")},
            lineage_key=lineage,
            pending_id=item_id,
        )
        if not stored:
            _keep_unknown(session_id, lineage)
