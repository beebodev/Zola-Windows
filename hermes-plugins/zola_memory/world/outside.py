"""Mark outside content before the tool runs. Capture after, or leave it pending."""

from __future__ import annotations

INSIDE_TOOLS = frozenset(
    {
        "zola_save",
        "zola_kept_today",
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
# Message bodies shown in this conversation. Memory only.
# A forget, a conversation change, and shutdown clear them.
_TURN_TEXT: dict = {}
_TURN_CHANNEL: dict = {}
_TURN_LABEL: dict = {}
_TURN_DIR: dict = {}
_TURN_SENDER: dict = {}
_TURN_ORDER: dict = {}
_YES_KEEP: dict = {}
_CURRENT_TURN: dict = {}
_MAIL_BRIEFED: set = set()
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
    _TURN_LABEL.clear()
    _TURN_DIR.clear()
    _TURN_SENDER.clear()
    _TURN_ORDER.clear()
    _CURRENT_TURN.clear()
    _YES_KEEP.clear()
    _MAIL_BRIEFED.clear()


def _drop_key(key) -> None:
    _TURN_TEXT.pop(key, None)
    _TURN_CHANNEL.pop(key, None)
    _TURN_LABEL.pop(key, None)
    _TURN_DIR.pop(key, None)
    _TURN_SENDER.pop(key, None)


def _kept_turns(session_id: str) -> list:
    return list(_TURN_ORDER.get(session_id) or [])


def note_turn(session_id: str, turn_id: str) -> None:
    """Open this turn. Shown text stays for the rest of this conversation."""
    session_id = str(session_id or "")
    turn_id = str(turn_id or "")
    order = _TURN_ORDER.setdefault(session_id, [])
    new_turn = not order or order[-1] != turn_id
    if not order or order[-1] != turn_id:
        order.append(turn_id)
    if new_turn:
        _advance_keep(session_id)
    _CURRENT_TURN[session_id] = turn_id


def end_turn(session_id: str, turn_id: str = "") -> None:
    """A finished turn keeps its text for the rest of this conversation.

    The hook often has no turn id. That is still just the end of a turn.
    A forget, a conversation change, and shutdown call clear_shown.
    """
    return


def clear_shown(session_id: str = "") -> None:
    """A forget, a conversation change, or shutdown drops the held text at once."""
    if not session_id:
        clear_turn_text_for_tests()
        return
    session_id = str(session_id)
    for key in [key for key in _TURN_TEXT if key[0] == session_id]:
        _drop_key(key)
    _TURN_ORDER.pop(session_id, None)
    _CURRENT_TURN.pop(session_id, None)
    _YES_KEEP.pop(session_id, None)
    _MAIL_BRIEFED.discard(session_id)


def mail_briefed(session_id: str) -> bool:
    """True when this conversation was shown a mail briefing. The gist is not held."""
    return str(session_id or "") in _MAIL_BRIEFED


def offer_keep(session_id: str, line: str) -> None:
    """The line she just asked him about. It is not written down."""
    text = str(line or "").strip()
    if not session_id or not text:
        return
    _YES_KEEP[str(session_id)] = {"line": text, "ready": False}


def _advance_keep(session_id: str) -> None:
    """His next message may answer. The one after that may not."""
    row = _YES_KEEP.get(str(session_id))
    if not row:
        return
    if not row.get("ready"):
        row["ready"] = True
        return
    _YES_KEEP.pop(str(session_id), None)


def take_ready_keep(session_id: str) -> str:
    """The line waiting for this message, then drop it."""
    row = _YES_KEEP.get(str(session_id))
    if not row or not row.get("ready"):
        return ""
    _YES_KEEP.pop(str(session_id), None)
    return str(row.get("line") or "")


def drop_ready_keep(session_id: str) -> None:
    """A message that is not a yes spends the offer."""
    row = _YES_KEEP.get(str(session_id))
    if row and row.get("ready"):
        _YES_KEEP.pop(str(session_id), None)


def turn_text(session_id: str) -> list:
    """Message bodies still held for this conversation. They are not written."""
    session_id = str(session_id or "")
    found = []
    for turn_id in _kept_turns(session_id):
        found.extend(_TURN_TEXT.get((session_id, turn_id)) or [])
    return found


def relabel(session_id: str, text: str, label: str) -> None:
    """The sender name intake resolved for a text that arrived without one."""
    session_id = str(session_id or "")
    body = str(text or "")
    name = str(label or "").strip()
    if not session_id or not body or not name:
        return
    for turn_id in _kept_turns(session_id):
        key = (session_id, turn_id)
        texts = _TURN_TEXT.get(key) or []
        labels = _TURN_LABEL.get(key) or []
        senders = _TURN_SENDER.get(key) or []
        for index, held in enumerate(texts):
            if held == body and index < len(labels):
                labels[index] = name
                if index < len(senders) and not senders[index]:
                    senders[index] = name


def turn_sources(session_id: str) -> list:
    """Bodies with the channel and a resolved sender name. The name is not hers."""
    session_id = str(session_id or "")
    found = []
    for turn_id in _kept_turns(session_id):
        key = (session_id, turn_id)
        texts = list(_TURN_TEXT.get(key) or [])
        channels = list(_TURN_CHANNEL.get(key) or [])
        labels = list(_TURN_LABEL.get(key) or [])
        directions = list(_TURN_DIR.get(key) or [])
        senders = list(_TURN_SENDER.get(key) or [])
        for index, text in enumerate(texts):
            channel = channels[index] if index < len(channels) else ""
            label = labels[index] if index < len(labels) else ""
            direction = directions[index] if index < len(directions) else ""
            sender = senders[index] if index < len(senders) else ""
            found.append(
                {
                    "text": text,
                    "channel": channel,
                    "label": label,
                    "direction": direction,
                    "sender": sender,
                }
            )
    return found


def _address(payload) -> str:
    found = []

    def walk(node) -> None:
        if isinstance(node, dict):
            for key in ("from_address", "from"):
                value = node.get(key)
                if isinstance(value, str) and "@" in value:
                    found.append(value.strip())
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(payload)
    return found[0] if found else ""


SHOWN_NAME_CAP = 80
_SHOWN_PREFIX = "shown:"


def clean_shown_name(value: str) -> str:
    """A name from the message, not a confirmed contact. Capped like other outside text."""
    cleaned = " ".join(
        "".join(ch if ch.isprintable() and ch not in "\r\n\t" else " " for ch in str(value or "")).split()
    )
    return cleaned[:SHOWN_NAME_CAP].strip()


def shown_name(payload, channel: str) -> str:
    """The name already on an email or a text. Nothing is looked up."""
    channel = str(channel or "")
    if channel in {"email", "gmail", "mail"}:
        keys = ("from_name",)
    elif channel in {"text", "sms"}:
        keys = ("sender_display_name", "from_name", "from", "person_name")
    else:
        return ""
    found = []

    def walk(node) -> None:
        if isinstance(node, dict):
            for key in keys:
                value = node.get(key)
                if isinstance(value, str) and value.strip():
                    found.append(value)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(payload)
    return clean_shown_name(found[0]) if found else ""


def sender_name(payload, channel: str) -> str:
    """The sender's name when one contact owns that address. Otherwise nothing."""
    if str(channel or "") not in {"email", "gmail", "mail"}:
        return ""
    address = _address(payload)
    if not address:
        return ""
    try:
        from . import fingerprints
    except ImportError:
        import fingerprints
    digest = fingerprints._email_hash(address)
    if not digest or digest == "-":
        return ""
    try:
        from .. import identity
    except ImportError:
        import identity
    person = identity._resolve_unshared(digest, "email")
    name = str(getattr(person, "display_name", "") or "").strip()
    return name


def _quote_payload(name: str, result):
    """Original words only. A summary, a list, a snippet, or an unknown tool is not held."""
    if name == "gmail_read" and isinstance(result, dict):
        text = result.get("text")
        if not isinstance(text, str) or not text.strip():
            return None
        held = {"text": text}
        for key in ("from_name", "from_address"):
            value = result.get(key)
            if isinstance(value, str) and value.strip():
                held[key] = value
        return held
    if name == "phone_read_texts" and isinstance(result, dict):
        messages = []
        for row in result.get("messages") or []:
            if not isinstance(row, dict):
                continue
            body = row.get("body")
            if isinstance(body, str) and body.strip():
                held = {"body": body}
                direction = row.get("direction")
                if isinstance(direction, str) and direction.strip():
                    held["direction"] = direction.strip()
                for key in ("from", "sender_display_name", "person_name"):
                    value = row.get(key)
                    if isinstance(value, str) and value.strip():
                        held[key] = value
                messages.append(held)
        if not messages:
            return None
        return {"messages": messages}
    return None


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
    return str(role or "").strip().lower() in ("user", "speaker")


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


def _held_chars(session_id: str) -> int:
    total = 0
    for turn_id in _kept_turns(session_id):
        total += sum(len(item) for item in _TURN_TEXT.get((session_id, turn_id)) or [])
    return total


def _drop_oldest(session_id: str) -> bool:
    """Drop the oldest held piece. False when nothing is left to drop."""
    for turn_id in list(_TURN_ORDER.get(session_id) or []):
        key = (session_id, turn_id)
        bucket = _TURN_TEXT.get(key) or []
        if not bucket:
            continue
        bucket.pop(0)
        channels = _TURN_CHANNEL.get(key) or []
        labels = _TURN_LABEL.get(key) or []
        directions = _TURN_DIR.get(key) or []
        senders = _TURN_SENDER.get(key) or []
        if channels:
            channels.pop(0)
        if labels:
            labels.pop(0)
        if directions:
            directions.pop(0)
        if senders:
            senders.pop(0)
        return True
    return False


def _remember(session_id: str, payload, turn_id: str = "", channel: str = "", label: str = "") -> None:
    session_id = str(session_id or "")
    turn_id = str(turn_id or "")
    current = _CURRENT_TURN.get(session_id)
    if current is None:
        _CURRENT_TURN[session_id] = turn_id
        _TURN_ORDER.setdefault(session_id, [])
        if not _TURN_ORDER[session_id] or _TURN_ORDER[session_id][-1] != turn_id:
            _TURN_ORDER[session_id].append(turn_id)
        current = turn_id
    elif turn_id and turn_id != current:
        # The tool hook's id is not the turn index. A result for a turn we
        # already opened belongs to that turn, not this one.
        if turn_id in set(_kept_turns(session_id)):
            return
    key = (session_id, current)
    bucket = _TURN_TEXT.setdefault(key, [])
    channels = _TURN_CHANNEL.setdefault(key, [])
    labels = _TURN_LABEL.setdefault(key, [])
    directions = _TURN_DIR.setdefault(key, [])
    senders = _TURN_SENDER.setdefault(key, [])
    used = _held_chars(session_id)
    for text, resolved, direction, sender in _held_rows(payload, channel, label):
        while used + len(text) > TURN_TEXT_CAP:
            if not _drop_oldest(session_id):
                break
            used = _held_chars(session_id)
        room = TURN_TEXT_CAP - used
        if room <= 0:
            return
        piece = text[:room]
        bucket.append(piece)
        channels.append(str(channel or ""))
        labels.append(resolved)
        directions.append(direction)
        senders.append(sender)
        used += len(piece)


def _held_rows(payload, channel: str, label: str):
    """One held row per body, with that body's own sender."""
    channel = str(channel or "")
    if isinstance(payload, dict) and isinstance(payload.get("messages"), list):
        rows = []
        for row in payload.get("messages") or []:
            if not isinstance(row, dict):
                continue
            body = str(row.get("body") or "").strip()
            if not body:
                continue
            direction = str(row.get("direction") or "")
            sender = ""
            resolved = ""
            if direction != "out":
                sender = str(
                    row.get("from")
                    or row.get("from_name")
                    or row.get("sender_display_name")
                    or row.get("person_name")
                    or ""
                ).strip()
                resolved = _label_for_sender(sender, channel, payload)
            rows.append((body, resolved, direction, sender))
        if rows:
            return rows
    resolved = str(label or "")
    sender = ""
    direction = ""
    if isinstance(payload, dict):
        direction = str(payload.get("direction") or "")
        sender = str(
            payload.get("from")
            or payload.get("from_name")
            or payload.get("sender_display_name")
            or payload.get("person_name")
            or ""
        ).strip()
        if not sender and payload.get("from_address"):
            sender = str(payload.get("from_address") or "").strip()
    if direction == "out":
        resolved = ""
        sender = ""
    elif not resolved:
        resolved = sender_name(payload, channel)
        if resolved:
            sender = sender or resolved
        else:
            shown = shown_name(payload, channel)
            if shown:
                resolved = _SHOWN_PREFIX + shown
                sender = sender or shown
            elif sender:
                resolved = _label_for_sender(sender, channel, payload)
    rows = []
    for text in _message_bodies(payload):
        rows.append((text, resolved, direction, sender))
    return rows


def _label_for_sender(sender: str, channel: str, payload) -> str:
    """A contact name stays a name. A number stays the number. An unresolved name is shown."""
    sender = str(sender or "").strip()
    if not sender:
        return ""
    if channel in {"email", "gmail", "mail"}:
        resolved = sender_name(payload, channel)
        if resolved:
            return resolved
        return _SHOWN_PREFIX + clean_shown_name(sender)
    if _looks_like_number(sender):
        return sender
    return sender


def _looks_like_number(value: str) -> bool:
    text = str(value or "").strip()
    if not text:
        return False
    digits = "".join(ch for ch in text if ch.isdigit())
    return len(digits) >= 7 and all(ch.isdigit() or ch in "+-() ." for ch in text)


def close_blocked(tool_name: str = "", session_id: str = "", tool_call_id=None, args=None) -> None:
    """A blocked call showed her nothing. Close the pending row before_tool wrote."""
    name = str(tool_name or "")
    if not name or name in INSIDE_TOOLS:
        return
    session_id = str(session_id or "")
    channel = channel_for(name)
    item_id = _item_id(
        {"tool_name": name, "tool_call_id": tool_call_id, "args": args or {}}
    )
    try:
        from . import fingerprints
    except ImportError:
        from world import fingerprints
    fingerprints.close_pending(session_id, channel, item_id)


def _inline_tool_names():
    """Tools that skip transform_tool_result. post_tool_call is the capture."""
    try:
        from agent.agent_runtime_helpers import AGENT_RUNTIME_POST_HOOK_TOOL_NAMES

        return AGENT_RUNTIME_POST_HOOK_TOOL_NAMES
    except Exception:
        return frozenset({
            "todo_list", "session_search", "memory", "clarify", "read_terminal",
            "desktop_preview", "drive_preview", "annotate_preview", "read_window_below",
            "setup_mcp", "gui_tour", "delegate_task",
        })


def capture_inline(**kwargs):
    """Capture a successful inline tool. The same item id as before_tool.

    Registry tools already capture on transform_tool_result. A second capture
    of a finished call is skipped because the pending row is gone.
    """
    if str(kwargs.get("status") or "") != "ok":
        return None
    name = str(kwargs.get("tool_name") or "")
    if name not in _inline_tool_names() or name in INSIDE_TOOLS:
        return None
    session_id = str(kwargs.get("session_id") or "")
    channel = channel_for(name)
    item_id = _item_id(kwargs)
    try:
        from . import fingerprints
    except ImportError:
        from world import fingerprints
    if not fingerprints.has_pending(session_id, channel, item_id):
        return None
    return after_tool(**kwargs)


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
    quoted = _quote_payload(name, result)
    if quoted is not None:
        _remember(
            session_id,
            quoted,
            str(kwargs.get("turn_id") or ""),
            channel,
            label=sender_name(result, channel),
        )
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


def record_surfaced(session_id: str, rows, turn_id: str = "") -> None:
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
        captured = {
            "id": item_id,
            "text": text,
            "subject": str(row.get("subject") or ""),
            "body": str(row.get("body") or ""),
        }
        for key in ("sender_hash", "sender_address_hash", "when_ms", "received_at_ms"):
            if row.get(key) not in (None, ""):
                captured[key] = row.get(key)
        if captured.get("when_ms") in (None, "") and row.get("received_at_ms") not in (None, ""):
            captured["when_ms"] = row.get("received_at_ms")
        stored = fingerprints.capture_payload(
            session_id,
            channel,
            captured,
            lineage_key=lineage,
            pending_id=item_id,
        )
        if not stored:
            _keep_unknown(session_id, lineage)
            continue
        if channel == "email":
            # The gist is the ranker's sentence. It is not the sender's words.
            _MAIL_BRIEFED.add(session_id)
            continue
        if channel == "text":
            # A phone row's body is the sender's exact words. A gist is not.
            body = str(row.get("body") or "").strip()
            if body:
                held = {"body": body}
                direction = str(row.get("direction") or "")
                if direction:
                    held["direction"] = direction
                label = str(row.get("person_name") or row.get("sender_display_name") or row.get("from") or "").strip()
                if label:
                    held["from"] = label
                    held["person_name"] = label
                _remember(
                    session_id,
                    {"messages": [held]},
                    str(turn_id or ""),
                    channel,
                    label=label,
                )
