"""Cold-load recovery. The memory process has not imported the workspace store."""

from __future__ import annotations

import importlib
import importlib.machinery
import importlib.util
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
MEMORY = Path(__file__).resolve().parents[1]
WORKSPACE = MEMORY.parent / "zola_workspace"
PLUGINS = MEMORY.parent
STAMP = "2026-10-04T12:00:00Z"
DIGEST = "abcdef0123456789"


def _serve_package():
    base = f"_hermes_user_memory.zola_memory__source_{DIGEST}"
    if base in sys.modules and hasattr(sys.modules[base], "_reconcile_before_sessions"):
        return sys.modules[base]
    if "_hermes_user_memory" not in sys.modules:
        parent = types.ModuleType("_hermes_user_memory")
        parent.__path__ = []
        parent.__package__ = "_hermes_user_memory"
        spec = importlib.machinery.ModuleSpec("_hermes_user_memory", None, is_package=True)
        spec.submodule_search_locations = []
        parent.__spec__ = spec
        sys.modules["_hermes_user_memory"] = parent
    spec = importlib.util.spec_from_file_location(
        base,
        MEMORY / "__init__.py",
        submodule_search_locations=[str(MEMORY)],
    )
    module = importlib.util.module_from_spec(spec)
    module.__package__ = base
    module.__path__ = [str(MEMORY)]
    sys.modules[base] = module
    spec.loader.exec_module(module)
    return module


class _Ctx:
    def register_hook(self, *_args, **_kwargs) -> None:
        return None

    def register_tool(self, *_args, **_kwargs) -> None:
        return None

    def on_unload(self, _fn) -> None:
        return None


def _resend(home: Path) -> str:
    proactive = None
    for mod in list(sys.modules.values()):
        if getattr(mod, "PROACTIVE_STORE_MARKER", None) == "p9-store":
            proactive = mod
            break
    if proactive is None:
        raise RuntimeError("missing_loaded_store")
    conn = proactive.connect(home / "proactive" / "proactive.db")
    resent = proactive.insert_item(
        conn, source="gmail", message_id="gmail-gap-5b", subject="s", body="b"
    )
    conn.close()
    return str(resent.get("result"))


def _snapshot(home: Path) -> dict:
    memory = sqlite3.connect(home / "zola_memory" / "zola_memory.db")
    proactive = sqlite3.connect(home / "proactive" / "proactive.db")
    row = memory.execute(
        "SELECT step, state, attempts FROM forget_recovery"
    ).fetchone()
    stored = proactive.execute("SELECT body, gist, subject FROM items").fetchall()
    memory_log = home / "logs" / "zola_memory.log"
    workspace_log = home / "logs" / "zola_workspace.log"
    memory_text = memory_log.read_text(encoding="utf-8") if memory_log.exists() else ""
    workspace_text = workspace_log.read_text(encoding="utf-8") if workspace_log.exists() else ""
    out = {
        "step": None if row is None else row[0],
        "state": None if row is None else row[1],
        "attempts": None if row is None else row[2],
        "items": proactive.execute("SELECT COUNT(*) FROM items").fetchone()[0],
        "body_len": 0 if not stored else len(stored[0][0] or ""),
        "gist_len": 0 if not stored else len(stored[0][1] or ""),
        "subject_len": 0 if not stored else len(stored[0][2] or ""),
        "tombstones": proactive.execute("SELECT COUNT(*) FROM phone_tombstones").fetchone()[0],
        "waiting": memory_text.count("zola_memory.recovery_waiting_dependency"),
        "exhausted": memory_text.count("zola_memory.recovery_exhausted"),
        "unavailable": workspace_text.count("zola_workspace.forget_resume_unavailable"),
    }
    memory.close()
    proactive.close()
    return out


def _cold(mode: str, home: str) -> None:
    os.environ["HERMES_HOME"] = home
    sys.path.insert(0, str(HERMES))
    if "proactive_store" in sys.modules:
        raise SystemExit("proactive_store was already imported")
    home_path = Path(home)
    if mode == "a":
        sys.path.insert(0, str(PLUGINS))
        plugin = _serve_package()
        plugin._reconcile_before_sessions()
        after_memory = _snapshot(home_path)
        workspace = importlib.import_module("zola_workspace")
        workspace.register(_Ctx())
        after_workspace = _snapshot(home_path)
        resent = _resend(home_path)
        print(json.dumps({
            "after_memory": after_memory,
            "after_workspace": after_workspace,
            "resend": resent,
        }))
        return
    sys.path.insert(0, str(PLUGINS))
    workspace = importlib.import_module("zola_workspace")
    workspace.register(_Ctx())
    after_workspace = _snapshot(home_path)
    plugin = _serve_package()
    plugin._reconcile_before_sessions()
    after_memory = _snapshot(home_path)
    resent = _resend(home_path)
    print(json.dumps({
        "after_workspace": after_workspace,
        "after_memory": after_memory,
            "resend": resent,
    }))


def _prepare(home: Path) -> None:
    os.environ["HERMES_HOME"] = str(home)
    sys.path.insert(0, str(HERMES))
    sys.path.insert(0, str(WORKSPACE))
    sys.path.insert(0, str(MEMORY))
    import log as memlog
    import forget
    import store
    import proactive_store

    memlog.reset_log_handler_for_tests()
    (home / "memories").mkdir()
    (home / "memories" / "USER.md").write_text("", encoding="utf-8")
    (home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
    conn = store.open_store(home)
    conn.execute(
        "INSERT INTO entities (id, name, kind, created_at) VALUES ('micah', 'Micah', 'person', ?)",
        (STAMP,),
    )
    item = "gmail-gap-5b"
    conn.execute(
        "INSERT INTO claim_batches (id, writer, created_at, undone_at, undo_reason, batch_kind, claim_ids) "
        "VALUES ('b-gap', 'test', ?, NULL, NULL, 'write', '[\"c-gap\"]')",
        (STAMP,),
    )
    conn.execute(
        "INSERT INTO claims (id, subject_kind, subject_id, predicate, object_kind, "
        "object_entity_id, object_mention_id, value_text, value_number, value_date, "
        "claim_kind, source_party_id, channel, source_ref, lineage_root, observed_at, "
        "event_time, valid_from, valid_to, event_time_basis, valid_from_basis, "
        "valid_to_basis, record_state, sensitivity, writer, batch_id, "
        "direct_knowledge, independence_evidence) VALUES ("
        "'c-gap', 'entity', 'micah', 'running_state', 'text', NULL, NULL, 'noted', NULL, NULL, "
        "'attribute', 'micah', 'email', ?, ?, ?, NULL, NULL, NULL, 'unknown', 'unknown', 'unknown', "
        "'active', 'ordinary', 'test', 'b-gap', 0, NULL)",
        (item, item, STAMP),
    )
    conn.commit()
    pconn = proactive_store.connect(home / "proactive" / "proactive.db")
    proactive_store.insert_item(pconn, source="gmail", message_id=item, subject="s", body="body")
    with mock.patch.object(forget, "_purge_source_item", side_effect=RuntimeError("stop")):
        stopped = forget.apply_scope(
            conn, {"scope_kind": "source", "item_id": item, "source_key": "gmail:" + item}
        )
    if stopped.get("state") != "steps_pending" or stopped.get("reason") != "interrupted":
        raise RuntimeError(str({k: stopped.get(k) for k in ("state", "reason")}))
    conn.close()
    pconn.close()
    memlog.close_file_handler()
    import log as wslog
    if hasattr(wslog, "reset_log_handler_for_tests"):
        wslog.reset_log_handler_for_tests()


class ColdLoadTests(unittest.TestCase):
    def setUp(self) -> None:
        self.home = Path(tempfile.mkdtemp(prefix="p11t5_5b_"))
        self._old = os.environ.get("HERMES_HOME")

    def tearDown(self) -> None:
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        shutil.rmtree(self.home, ignore_errors=True)

    def _run(self, mode: str) -> dict:
        _prepare(self.home)
        completed = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), mode, str(self.home)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr[-1500:] + completed.stdout[-500:])
        return json.loads(completed.stdout.strip().splitlines()[-1])

    def test_a_memory_cold_load_waits_and_workspace_load_purges(self) -> None:
        report = self._run("a")
        waiting = report["after_memory"]
        self.assertEqual(waiting["state"], "steps_pending")
        self.assertEqual(waiting["step"], "purge")
        self.assertEqual(waiting["attempts"], 1)
        self.assertEqual(waiting["items"], 1)
        self.assertGreater(waiting["body_len"] + waiting["gist_len"] + waiting["subject_len"], 0)
        self.assertGreaterEqual(waiting["waiting"], 1)
        done = report["after_workspace"]
        self.assertEqual(done["state"], "complete")
        self.assertEqual(done["step"], "done")
        self.assertEqual(done["items"], 0)
        self.assertEqual(done["gist_len"], 0)
        self.assertGreaterEqual(done["tombstones"], 1)
        self.assertEqual(report["resend"], "suppressed")

    def test_b_workspace_load_first_then_memory_load_purges(self) -> None:
        report = self._run("b")
        held = report["after_workspace"]
        self.assertEqual(held["state"], "steps_pending")
        self.assertEqual(held["step"], "purge")
        self.assertEqual(held["attempts"], 1)
        self.assertEqual(held["items"], 1)
        self.assertGreater(held["body_len"] + held["gist_len"] + held["subject_len"], 0)
        self.assertGreaterEqual(held["unavailable"], 1)
        self.assertEqual(held["waiting"], 0)
        done = report["after_memory"]
        self.assertEqual(done["state"], "complete")
        self.assertEqual(done["step"], "done")
        self.assertEqual(done["items"], 0)
        self.assertEqual(report["resend"], "suppressed")

    def test_c_a_real_purge_failure_counts_and_exhaustion_still_retries(self) -> None:
        os.environ["HERMES_HOME"] = str(self.home)
        sys.path.insert(0, str(HERMES))
        sys.path.insert(0, str(WORKSPACE))
        sys.path.insert(0, str(MEMORY))
        import log as memlog
        import forget
        import store
        import proactive_store

        memlog.reset_log_handler_for_tests()
        memlog.close_file_handler()
        (self.home / "logs").mkdir(exist_ok=True)
        conn = store.open_store(self.home)
        proactive_store.connect(self.home / "proactive" / "proactive.db").close()
        forget._recovery(conn, "source", "steps_pending", "purge", source_hash="abc", item_hash="def")
        conn.commit()
        with mock.patch.object(forget, "_purge_source_item", side_effect=RuntimeError("disk")):
            for _ in range(3):
                result = forget.resume_recovery(conn)
                self.assertEqual(result, 0)
            row = conn.execute("SELECT state, step, attempts FROM forget_recovery").fetchone()
            self.assertEqual(row["state"], "steps_pending")
            self.assertEqual(row["step"], "purge")
            self.assertEqual(row["attempts"], 3)
            text = (self.home / "logs" / "zola_memory.log").read_text(encoding="utf-8")
            self.assertGreaterEqual(text.count("zola_memory.recovery_exhausted"), 1)
            again = forget.resume_recovery(conn)
            self.assertEqual(again, 0)
            later = conn.execute("SELECT state, attempts FROM forget_recovery").fetchone()
            self.assertEqual(later["state"], "steps_pending")
            self.assertEqual(later["attempts"], 4)
        finished = forget.resume_recovery(conn)
        self.assertEqual(finished, 1)
        final = conn.execute("SELECT state, step FROM forget_recovery").fetchone()
        self.assertEqual(final["state"], "complete")
        self.assertEqual(final["step"], "done")
        conn.close()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] in ("a", "b"):
        _cold(sys.argv[1], sys.argv[2])
    else:
        unittest.main()
