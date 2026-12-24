"""Ambient turn timestamps and cross-session gap (P6-D05)."""

from __future__ import annotations

import json
import time as _time
from datetime import datetime, timezone
from typing import Any, Callable, Optional

try:
    from . import log as memlog
    from . import registry
    from . import store
except ImportError:  # P6-TIME: flat unittest discover top — P6-D05
    import log as memlog
    import registry
    import store

# P6-TIME: only genuine the speaker TUI turns update the marker — P6-D05
USER_TURN_PLATFORMS = frozenset({"tui"})

# P6-TIME: tunable gap threshold (minutes) — P6-D05
MEANINGFUL_GAP_MINUTES = 30

# P6-TIME: locale-independent English names — P6-D05
DOW_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTH_NAMES = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)

# She reads this on every turn. She saves only when he asks.
_SAVE_RULE = (
    "\n\nCall zola_save only when he asks you to keep, correct, or undo something. "
    "When he asked, confirm in a few words of your own, "
    "and only after a save in this turn returned complete. "
    "Do not say you kept it unless that save returned complete. "
    "For a password, PIN, lock code, or account number, say you won't keep it. "
    "If a save he asked for is refused or fails, say so. "
    "Say it is already in your notes only when a note shown this turn has those words. "
    "A repeat is safe and returns already. If you asked whether to keep a line "
    "and his next message is yes, call zola_save with that same line. "
    "When he asks what you kept today and you only sum up part of the list, offer the rest."
)


def save_rule() -> str:
    """The every-turn save line, including the call shape from the live schema."""
    try:
        from .world import memory_tools
    except ImportError:
        from world import memory_tools
    shape = json.dumps(memory_tools.save_call_shape(), separators=(",", ":"))
    required = next(
        item for item in memory_tools.schemas() if item["name"] == "zola_save"
    )["parameters"].get("required") or []
    return (
        _SAVE_RULE
        + " Call zola_save directly with tool_call. "
        + "tool_describe is only when a tool's parameters are unknown. "
        + "Use this shape: "
        + shape
        + ". Required: "
        + ", ".join(required)
        + "."
    )

# P6-TIME: Windows long TZ names → short abbrev (US zones) — P6-D05
WINDOWS_TZ_ABBREV = {
    "Pacific Standard Time": "PST",
    "Pacific Daylight Time": "PDT",
    "Mountain Standard Time": "MST",
    "Mountain Daylight Time": "MDT",
    "Central Standard Time": "CST",
    "Central Daylight Time": "CDT",
    "Eastern Standard Time": "EST",
    "Eastern Daylight Time": "EDT",
    "Alaskan Standard Time": "AKST",
    "Alaskan Daylight Time": "AKDT",
    "Hawaiian Standard Time": "HST",
    "Hawaiian Daylight Time": "HDT",
}

_UNSET = object()
_clock_override: Optional[Callable[[], datetime]] = None
_tz_override: object = _UNSET


def set_clock_for_tests(
    clock: Optional[Callable[[], datetime]] = None,
    *,
    timezone: object = _UNSET,
) -> None:
    """Test helper: inject clock and/or timezone (``timezone=None`` = system-local)."""
    global _clock_override, _tz_override
    _clock_override = clock
    if timezone is not _UNSET:
        _tz_override = timezone
    elif clock is None:
        _tz_override = _UNSET


def capture_now() -> datetime:
    """Capture the single turn instant (G-ORDER)."""
    if _clock_override is not None:
        return _clock_override()
    from hermes_time import now as hermes_now

    return hermes_now()


def utc_stamp(now: Optional[datetime] = None) -> str:
    """UTC time stored on memory rows: whole seconds, Z suffix.

    A naive value is read as UTC. An aware value is converted to UTC.
    """
    moment = capture_now() if now is None else now
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    else:
        moment = moment.astimezone(timezone.utc)
    return moment.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def wall_timestamp() -> float:
    """Unix seconds from the shared clock. A naive value is read as UTC."""
    moment = capture_now()
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.timestamp()


def get_active_timezone() -> Any:
    """Configured Hermes timezone, or None for server-local (test-overridable)."""
    if _tz_override is not _UNSET:
        return _tz_override
    from hermes_time import get_timezone

    return get_timezone()


def localize_marker(last: datetime) -> datetime:
    """Localize a stored marker for display and calendar-day math."""
    # P6-TIME: never last.astimezone(now.tzinfo) — fixed offsets break DST hours — P6-D05
    tz = get_active_timezone()
    if tz is not None:
        return last.astimezone(tz)
    return last.astimezone()


def is_user_turn(platform: str, parent_session_id: str) -> bool:
    """Allow-list predicate: tui + empty parent only (fail closed)."""
    # P6-TIME: unknown/future platforms never stamp or move the marker — P6-D05
    return (
        str(platform or "").strip().lower() in USER_TURN_PLATFORMS
        and not str(parent_session_id or "").strip()
    )


def short_zone_label(when: datetime) -> str:
    """Short zone: IANA %Z if short; else Windows long-name map; else UTC±HH:MM."""
    abbrev = when.strftime("%Z") or ""
    if abbrev and len(abbrev) <= 5 and " " not in abbrev:
        return abbrev
    mapped = WINDOWS_TZ_ABBREV.get(abbrev)
    if mapped:
        return mapped
    # P7-LATENCY: fallback uses ASCII sign; stamp parenthetical uses utc_offset_label — P7-D10
    offset = when.utcoffset()
    if offset is None:
        return "UTC"
    total = int(offset.total_seconds())
    sign = "+" if total >= 0 else "-"
    total = abs(total)
    hours, rem = divmod(total, 3600)
    minutes = rem // 60
    return f"UTC{sign}{hours:02d}:{minutes:02d}"


def utc_offset_label(when: datetime) -> str:
    """Numeric UTC offset for stamps: ``UTC+05:30`` / ``UTC−07:00`` (Unicode minus)."""
    # P7-LATENCY: always beside the zone abbrev so she can convert places without a tool — P7-D10
    offset = when.utcoffset()
    if offset is None:
        return "UTC"
    total = int(offset.total_seconds())
    sign = "+" if total >= 0 else "\u2212"
    total = abs(total)
    hours, rem = divmod(total, 3600)
    minutes = rem // 60
    return f"UTC{sign}{hours:02d}:{minutes:02d}"


def format_stamp_body(when: datetime) -> str:
    """``Fri Oct 2, 3:45 PM PDT (UTC−07:00)`` — integers; English names; offset always present."""
    dow = DOW_NAMES[when.weekday()]
    month = MONTH_NAMES[when.month - 1]
    day = when.day
    hour24 = when.hour
    minute = when.minute
    hour12 = hour24 % 12
    if hour12 == 0:
        hour12 = 12
    ampm = "AM" if hour24 < 12 else "PM"
    zone = short_zone_label(when)
    offset = utc_offset_label(when)
    # P7-LATENCY: when %Z is missing, zone is already UTC±HH:MM — don't double it — P7-D10
    if zone == offset or zone.replace("-", "\u2212") == offset:
        return f"{dow} {month} {day}, {hour12}:{minute:02d} {ampm} {offset}"
    return f"{dow} {month} {day}, {hour12}:{minute:02d} {ampm} {zone} ({offset})"


def format_stamp(now: datetime) -> str:
    """Labeled stamp line for model-facing injection."""
    return f"[Time: {format_stamp_body(now)}]"


def format_relative(now: datetime, last: datetime) -> str:
    """Relative gap wording (calendar day/week buckets; singular forms)."""
    # P6-TIME: Track 5 reuses this function — P6-D05
    last_local = localize_marker(last)
    now_local = localize_marker(now)

    delta = now_local - last_local
    total_seconds = int(delta.total_seconds())
    if total_seconds < 0:
        total_seconds = 0
    total_minutes = total_seconds // 60
    cal_days = (now_local.date() - last_local.date()).days

    if total_seconds < 60:
        return "less than a minute ago"
    if total_minutes < 60:
        if total_minutes == 1:
            return "1 minute ago"
        return f"{total_minutes} minutes ago"
    if cal_days == 1:
        return "yesterday"
    if 2 <= cal_days < 14:
        return f"{cal_days} days ago"
    if cal_days >= 14:
        weeks = cal_days // 7
        if weeks == 1:
            return "a week ago"
        return f"{weeks} weeks ago"
    # Same calendar day, ≥ 60 minutes
    hours = max(1, int(round(total_minutes / 60)))
    if hours == 1:
        return "about an hour ago"
    return f"about {hours} hours ago"


def build_turn_time_context(now: datetime, last_interaction_at: Optional[str]) -> str:
    """Build stamp (+ gap line when threshold met). Pure; no I/O."""
    stamp = format_stamp(now)
    last = _parse_marker(last_interaction_at)
    if last is None:
        return stamp
    delta = now - last
    gap_minutes = int(delta.total_seconds() // 60)
    if gap_minutes < MEANINGFUL_GAP_MINUTES:
        return stamp
    last_local = localize_marker(last)
    relative = format_relative(now, last)
    past_body = format_stamp_body(last_local)
    gap = f"[Gap: the speaker's last message to me was {relative} ({past_body}).]"
    return stamp + "\n" + gap


def _parse_marker(value: Optional[str]) -> Optional[datetime]:
    if not value or not str(value).strip():
        return None
    text = str(value).strip()
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def marker_iso(now: datetime) -> str:
    """ISO-8601 with offset; time only (no gap text)."""
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc).astimezone()
    return now.isoformat(timespec="seconds")


def pre_llm_call_hook(**kwargs: Any) -> Any:
    """Ambient time injection entry (registry lookup); returns context dict or None."""
    # P6-TIME: resolve provider by session_id registry — never module _provider — P6-D05
    t0 = _time.perf_counter()
    sid = kwargs.get("session_id") or ""
    provider = registry.get(str(sid))
    if provider is None:
        memlog.write_event(
            memlog.LOG_EVENT_TIME_CONTEXT,
            ok=False,
            reason="no_provider",
            gap_minutes="-",
            gap_line=False,
            elapsed_ms=int((_time.perf_counter() - t0) * 1000),
        )
        return None
    return handle_pre_llm_call(provider, **kwargs)


def handle_pre_llm_call(provider: Any, **kwargs: Any) -> Optional[dict]:
    """G-ORDER hook: predicate → now → read → build → persist → return context."""
    t0 = _time.perf_counter()
    try:
        platform = kwargs.get("platform") or ""
        parent_session_id = kwargs.get("parent_session_id") or ""
        if not is_user_turn(platform, parent_session_id):
            return None

        # Take-back runs here, before the reply. on_turn_start is later than this hook.
        if hasattr(provider, "note_turn_id"):
            provider.note_turn_id(str(kwargs.get("turn_id") or ""))
        if hasattr(provider, "take_back_previous_if_asked"):
            provider.take_back_previous_if_asked(str(kwargs.get("user_message") or ""))

        conn = getattr(provider, "_conn", None)
        if conn is None:
            memlog.write_event(
                memlog.LOG_EVENT_TIME_CONTEXT,
                ok=False,
                gap_minutes="-",
                gap_line=False,
                elapsed_ms=int((_time.perf_counter() - t0) * 1000),
            )
            return None

        # P6-TIME: capture_now inside try — hook never raises into Hermes — P6-D05
        now = capture_now()
        with store.locked(conn):
            previous = store.meta_get(conn, store.META_LAST_INTERACTION_AT)
            block = build_turn_time_context(now, previous)
            last = _parse_marker(previous)
            gap_minutes_out: Any = "-"
            gap_line = False
            if last is not None:
                gap_minutes_val = int((now - last).total_seconds() // 60)
                if gap_minutes_val >= MEANINGFUL_GAP_MINUTES:
                    gap_minutes_out = gap_minutes_val
                    gap_line = True

            # P6-TIME: persist only after successful construction — P6-D05
            marker_ok = True
            try:
                conn.execute("BEGIN IMMEDIATE")
                try:
                    store.meta_set(conn, store.META_LAST_INTERACTION_AT, marker_iso(now))
                    conn.commit()
                except Exception:
                    marker_ok = False
                    conn.rollback()
            except Exception:
                marker_ok = False

        memlog.write_event(
            memlog.LOG_EVENT_TIME_MARKER_UPDATE,
            ok=marker_ok,
        )
        memlog.write_event(
            memlog.LOG_EVENT_TIME_CONTEXT,
            ok=True,
            gap_minutes=gap_minutes_out,
            gap_line=gap_line,
            elapsed_ms=int((_time.perf_counter() - t0) * 1000),
        )
        # P6-TIME: keep AUD-36 pre_llm_call visibility — P6-D05
        memlog.write_event(
            memlog.LOG_EVENT_PRE_LLM_CALL,
            session_id=kwargs.get("session_id") or "-",
            observer=1,
        )
        # MEMFILE-GUARD: standalone note after the time line. Cleared at turn end.
        notice = ""
        try:
            try:
                from . import fact_index
            except ImportError:
                import fact_index
            try:
                from . import forget as forget_mod
            except ImportError:
                import forget as forget_mod
            # A background fork and a non-the speaker platform build no notice.
            if forget_mod.is_speaker_conversation(platform, parent_session_id):
                pending = fact_index.pending_notebook_notice(conn)
                sid = str(kwargs.get("session_id") or "")
                if pending and fact_index.notice_told_to_someone_else(sid):
                    fact_index.consume_notebook_notice(conn)
                    fact_index.clear_notice_delivered()
                elif pending:
                    notice = "\n\n" + pending
                    fact_index.mark_notice_delivered(sid)
        except Exception:
            notice = ""
        taken = getattr(provider, "_take_back", None)
        if isinstance(taken, dict):
            if taken.get("ok"):
                notice += (
                    "\n\nThe notes from his previous turn were taken back. "
                    "Say so only in a few words. Do not say a note is still kept."
                )
            else:
                notice += (
                    "\n\nThe take-back failed. Do not say it is done. "
                    "Say you could not take it back."
                )
            provider._take_back = None
        return {"context": block + notice + save_rule()}
    except Exception:
        memlog.write_event(
            memlog.LOG_EVENT_TIME_CONTEXT,
            ok=False,
            gap_minutes="-",
            gap_line=False,
            elapsed_ms=int((_time.perf_counter() - t0) * 1000),
        )
        return None


def handle_post_llm_call(**kwargs: Any) -> None:
    """The turn has ended. Keep its id and coverage before the sync worker runs."""
    sid = str(kwargs.get("session_id") or "")
    provider = registry.get(sid)
    if provider is None:
        return None
    turn_id = str(kwargs.get("turn_id") or "")
    if hasattr(provider, "note_turn_id"):
        provider.note_turn_id(turn_id)
    try:
        from .world import after_save
    except ImportError:
        from world import after_save
    after_save.note_turn_end(
        provider,
        sid,
        str(getattr(provider, "_turn_id", "") or turn_id),
        str(kwargs.get("user_message") or ""),
    )
    return None


def on_session_end_hook(**kwargs: Any) -> None:
    """Clear a delivered notebook note after a finished the speaker turn."""
    sid = str(kwargs.get("session_id") or "")
    try:
        try:
            from . import fact_index, registry as registry_mod
        except ImportError:
            import fact_index
            import registry as registry_mod
        provider = registry_mod.get(sid)
        conn = getattr(provider, "_conn", None) if provider is not None else None
        fact_index.finish_notebook_notice(
            sid,
            completed=bool(kwargs.get("completed")),
            failed=bool(kwargs.get("failed")),
            interrupted=bool(kwargs.get("interrupted")),
            conn=conn,
        )
    except Exception:
        return None
