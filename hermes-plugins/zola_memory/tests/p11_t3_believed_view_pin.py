"""P11-T3: believed() view equivalence pin vs engine at 6b98519."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict

_MEMORY = Path(__file__).resolve().parents[1]
_BASE_COMMIT = "6b98519c913a3ebec241e000c8ac00f39ae77065"
DAY0 = datetime(2026, 6, 3, tzinfo=timezone.utc)

_CORE_KEYS = frozenset(
    {"state", "reason", "value", "named", "about_time", "independent_lineages", "valid_to"}
)
_ALLOWED_EXTRA = frozenset({"channel", "observed_at", "sensitivity", "disputed_sides", "source_party_id"})

ENT_PERSON = "pin-person-0001"
ENT_OTHER = "pin-other-0002"
ENT_VEHICLE = "pin-vehicle-0003"
ENT_VEHICLE2 = "pin-vehicle-0004"
ENT_VEHICLE3 = "pin-vehicle-0005"
ENT_EVENT = "pin-event-0006"


def _day(n: int) -> datetime:
    return DAY0 + timedelta(days=n)


def _stamp(moment: datetime) -> str:
    import time_context

    return time_context.utc_stamp(moment)


def seed_pin_store(conn: sqlite3.Connection) -> None:
    from world import claim_engine, stages

    stamp0 = _stamp(DAY0)
    for eid, name, kind in (
        (ENT_PERSON, "Pin Person", "person"),
        (ENT_OTHER, "Pin Other", "person"),
        (ENT_VEHICLE, "Pin Vehicle", "vehicle"),
        (ENT_VEHICLE2, "Pin Vehicle 2", "vehicle"),
        (ENT_VEHICLE3, "Pin Vehicle 3", "vehicle"),
        (ENT_EVENT, "Pin Event", "event"),
    ):
        conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, ?, ?)",
            (eid, name, kind, stamp0),
        )
    conn.commit()

    with stages.use_harness(("why_it_matters",)):
        claim_engine.write_batch(
            conn,
            "pin-writer",
            [
                {
                    "subject_id": ENT_VEHICLE,
                    "predicate": "why_it_matters",
                    "claim_kind": "inference",
                    "object_kind": "text",
                    "value_text": "guess-only",
                    "source_party_id": ENT_PERSON,
                    "channel": "conversation",
                    "source_ref": "ref-guess",
                    "lineage_root": "pin-root",
                    "sensitivity": "ordinary",
                    "observed_at": _stamp(_day(1)),
                }
            ],
        )

    with stages.use_harness(("running_state",)):
        claim_engine.write_batch(
            conn,
            "pin-writer",
            [
                {
                    "subject_id": ENT_VEHICLE,
                    "predicate": "running_state",
                    "claim_kind": "condition",
                    "object_kind": "text",
                    "value_text": "not_running",
                    "source_party_id": ENT_PERSON,
                    "channel": "conversation",
                    "source_ref": "ref-run",
                    "lineage_root": "pin-root",
                    "sensitivity": "ordinary",
                    "observed_at": _stamp(DAY0),
                    "valid_from": _stamp(DAY0),
                    "valid_from_basis": "stated",
                }
            ],
        )

    with stages.use_harness(("occurs_at",)):
        claim_engine.write_batch(
            conn,
            "pin-writer",
            [
                {
                    "subject_id": ENT_EVENT,
                    "predicate": "occurs_at",
                    "claim_kind": "attribute",
                    "object_kind": "date",
                    "value_date": "2026-06-03T17:00:00Z",
                    "source_party_id": ENT_PERSON,
                    "channel": "email",
                    "source_ref": "ref-d1",
                    "lineage_root": "pin-root",
                    "sensitivity": "ordinary",
                    "observed_at": _stamp(_day(2)),
                }
            ],
        )
        claim_engine.write_batch(
            conn,
            "pin-writer",
            [
                {
                    "subject_id": ENT_EVENT,
                    "predicate": "occurs_at",
                    "claim_kind": "attribute",
                    "object_kind": "date",
                    "value_date": "2026-06-03T18:00:00Z",
                    "source_party_id": ENT_OTHER,
                    "channel": "conversation",
                    "source_ref": "ref-d2",
                    "lineage_root": "pin-root",
                    "sensitivity": "ordinary",
                    "observed_at": _stamp(_day(3)),
                }
            ],
        )

    with stages.use_harness(("running_state",)):
        opened = claim_engine.write_batch(
            conn,
            "pin-writer",
            [
                {
                    "subject_id": ENT_VEHICLE2,
                    "predicate": "running_state",
                    "claim_kind": "condition",
                    "object_kind": "text",
                    "value_text": "not_running",
                    "source_party_id": "principal",
                    "channel": "conversation",
                    "source_ref": "ref-echo-base",
                    "lineage_root": "pin-echo",
                    "sensitivity": "ordinary",
                    "observed_at": _stamp(_day(1)),
                }
            ],
        )
        echo = claim_engine.write_batch(
            conn,
            "pin-writer",
            [
                {
                    "subject_id": ENT_VEHICLE2,
                    "predicate": "running_state",
                    "claim_kind": "condition",
                    "object_kind": "text",
                    "value_text": "not_running",
                    "source_party_id": ENT_PERSON,
                    "channel": "conversation",
                    "source_ref": "ref-echo",
                    "lineage_root": "pin-echo",
                    "sensitivity": "ordinary",
                    "observed_at": _stamp(_day(1)),
                }
            ],
        )
        conn.execute(
            "INSERT INTO claim_links (id, from_claim_id, to_claim_id, link_kind, "
            "support_role, batch_id, created_at) VALUES (?, ?, ?, 'supports', "
            "'echo', ?, ?)",
            (
                "pin-link-echo",
                echo["claim_ids"][0],
                opened["claim_ids"][0],
                echo["batch_id"],
                _stamp(_day(1)),
            ),
        )
        conn.commit()

    with stages.use_harness(("owns", "about", "occurs_at")):
        opened = claim_engine.write_batch(
            conn,
            "pin-writer",
            [
                {
                    "subject_id": ENT_PERSON,
                    "predicate": "owns",
                    "claim_kind": "relationship",
                    "object_kind": "entity",
                    "object_entity_id": ENT_VEHICLE3,
                    "source_party_id": ENT_PERSON,
                    "channel": "conversation",
                    "source_ref": "ref-own-open",
                    "lineage_root": "pin-root",
                    "sensitivity": "ordinary",
                    "observed_at": _stamp(_day(0)),
                }
            ],
        )
        episode_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO episodes (id, summary, event_time, open_items_json, source_user_time) "
            "VALUES (?, ?, ?, ?, ?)",
            (episode_id, "sold", "2026-06-30", "[]", _stamp(_day(27))),
        )
        conn.commit()
        events = [
            {
                "subject_id": ENT_VEHICLE3,
                "predicate": "about",
                "claim_kind": "attribute",
                "object_kind": "text",
                "value_text": "sold",
                "source_party_id": ENT_PERSON,
                "channel": "conversation",
                "source_ref": "ref-ev",
                "lineage_root": "pin-root",
                "sensitivity": "ordinary",
                "observed_at": _stamp(_day(27)),
            },
            {
                "subject_id": episode_id,
                "predicate": "occurs_at",
                "claim_kind": "attribute",
                "object_kind": "date",
                "value_date": _stamp(_day(27)),
                "source_party_id": ENT_PERSON,
                "channel": "conversation",
                "source_ref": "ref-ev-when",
                "lineage_root": "pin-root",
                "sensitivity": "ordinary",
                "observed_at": _stamp(_day(27)),
            },
        ]
        claim_engine.end_relationship(
            conn,
            "pin-writer",
            opened["claim_ids"][0],
            events,
            {
                "subject_id": ENT_PERSON,
                "predicate": "owns",
                "claim_kind": "relationship",
                "object_kind": "entity",
                "object_entity_id": ENT_VEHICLE3,
                "source_party_id": ENT_PERSON,
                "channel": "conversation",
                "source_ref": "ref-own-end",
                "lineage_root": "pin-root",
                "sensitivity": "ordinary",
                "observed_at": _stamp(_day(10)),
                "valid_to": _stamp(_day(27)),
                "valid_to_basis": "stated",
            },
        )

    with stages.use_harness(("owns",)):
        claim_engine.write_batch(
            conn,
            "pin-writer",
            [
                {
                    "subject_id": ENT_PERSON,
                    "predicate": "owns",
                    "claim_kind": "relationship",
                    "object_kind": "entity",
                    "object_entity_id": ENT_VEHICLE,
                    "source_party_id": ENT_PERSON,
                    "channel": "conversation",
                    "source_ref": "ref-o1",
                    "lineage_root": "pin-root",
                    "sensitivity": "ordinary",
                    "observed_at": _stamp(DAY0),
                }
            ],
        )
        claim_engine.write_batch(
            conn,
            "pin-writer",
            [
                {
                    "subject_id": ENT_PERSON,
                    "predicate": "owns",
                    "claim_kind": "relationship",
                    "object_kind": "entity",
                    "object_entity_id": ENT_VEHICLE2,
                    "source_party_id": ENT_PERSON,
                    "channel": "conversation",
                    "source_ref": "ref-o2",
                    "lineage_root": "pin-root",
                    "sensitivity": "ordinary",
                    "observed_at": _stamp(DAY0),
                }
            ],
        )
    conn.commit()


def _stable_named(conn: sqlite3.Connection, named: list[str] | None) -> list[str]:
    if not named:
        return []
    refs: list[str] = []
    for claim_id in named:
        row = conn.execute(
            "SELECT source_ref FROM claims WHERE id = ?",
            (claim_id,),
        ).fetchone()
        refs.append(str(row["source_ref"]) if row else claim_id)
    return sorted(refs)


def capture_pin_views(conn: sqlite3.Connection) -> Dict[str, Any]:
    from world import believed

    out: Dict[str, Any] = {}
    out["single_source"] = believed.believed(
        conn, ENT_VEHICLE, "why_it_matters", at=_day(1)
    )
    out["no_news_days"] = believed.believed(
        conn, ENT_VEHICLE, "running_state", at=_day(8)
    )
    out["expired"] = believed.believed(conn, ENT_VEHICLE, "running_state", at=_day(11))
    out["disputed"] = believed.believed(conn, ENT_EVENT, "occurs_at", at=_day(4))
    out["established"] = believed.believed(
        conn, ENT_VEHICLE2, "running_state", at=_day(1)
    )
    out["ended"] = believed.believed(conn, ENT_PERSON, "owns", at=_day(40))
    out["many"] = believed.believed(conn, ENT_PERSON, "owns", at=_day(1))
    return _serialize_views(out, conn)


def _serialize_views(views: Dict[str, Any], conn: sqlite3.Connection) -> Dict[str, Any]:
    serial: Dict[str, Any] = {}
    for key, value in views.items():
        if isinstance(value, list):
            serial[key] = [_normalize_row(conn, row) for row in value]
        else:
            serial[key] = _normalize_row(conn, value)
    return serial


def _normalize_row(conn: sqlite3.Connection, row: dict) -> dict:
    out = dict(row)
    about = out.get("about_time")
    if about is not None and not isinstance(about, str):
        out["about_time"] = str(about)
    named = out.get("named")
    if isinstance(named, list):
        out["named"] = _stable_named(conn, named)
    return out


def assert_views_match_base(base: Dict[str, Any], tip: Dict[str, Any]) -> None:
    for key in base:
        base_val = base[key]
        tip_val = tip[key]
        if isinstance(base_val, list):
            if not isinstance(tip_val, list):
                raise AssertionError(f"{key}: tip is not a list")
            base_sorted = sorted(base_val, key=lambda row: (row.get("value"), sorted(row.get("named") or [])))
            tip_sorted = sorted(tip_val, key=lambda row: (row.get("value"), sorted(row.get("named") or [])))
            if len(base_sorted) != len(tip_sorted):
                raise AssertionError(f"{key}: list length {len(base_sorted)} vs {len(tip_sorted)}")
            for index, (b_row, t_row) in enumerate(zip(base_sorted, tip_sorted)):
                _assert_row_equiv(key, index, b_row, t_row)
        else:
            _assert_row_equiv(key, None, base_val, tip_val)


def _assert_row_equiv(key: str, index: int | None, base: dict, tip: dict) -> None:
    label = key if index is None else f"{key}[{index}]"
    for field in _CORE_KEYS:
        if field not in base and field not in tip:
            continue
        if base.get(field) != tip.get(field):
            raise AssertionError(f"{label}.{field}: {base.get(field)!r} != {tip.get(field)!r}")
    for name in set(tip) - set(base):
        if name not in _ALLOWED_EXTRA:
            raise AssertionError(f"{label}: unexpected tip key {name!r}")


def _ensure_import_paths() -> None:
    import sys

    memory = Path(__file__).resolve().parents[1]
    hermes = Path(r"C:\Users\test\Dev\hermes-agent")
    workspace = memory.parent / "zola_workspace"
    for entry in (str(hermes), str(workspace), str(memory)):
        while entry in sys.path:
            sys.path.remove(entry)
    sys.path.insert(0, str(hermes))
    sys.path.insert(0, str(workspace))
    sys.path.insert(0, str(memory))


def capture_fixture(out_path: Path) -> Dict[str, Any]:
    import tempfile

    _ensure_import_paths()
    import log as memlog
    import store

    memlog.reset_log_handler_for_tests()
    home = Path(tempfile.mkdtemp(prefix="p11t3belpin_"))
    os.environ["HERMES_HOME"] = str(home)
    conn = store.open_store(home)
    seed_pin_store(conn)
    views = capture_pin_views(conn)
    conn.close()
    payload = {"base_commit": _BASE_COMMIT, "views": views}
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def main() -> int:
    import argparse
    import sys

    parser = argparse.ArgumentParser()
    parser.add_argument("--write-fixture", type=Path)
    args = parser.parse_args()
    if not args.write_fixture:
        print("use --write-fixture PATH", file=sys.stderr)
        return 2
    capture_fixture(args.write_fixture)
    print(f"wrote {args.write_fixture}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())