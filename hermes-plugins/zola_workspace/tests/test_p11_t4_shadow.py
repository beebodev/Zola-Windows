"""The shadow logs beside the old rule and cannot change it."""

from __future__ import annotations

import sys
import tempfile
import threading
import unittest
from pathlib import Path

_PLUGIN = Path(__file__).resolve().parents[1]
_MEMORY = _PLUGIN.parent / "zola_memory"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY), str(_PLUGIN)):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

import guards
import log as wslog
import taint
import turn_context
from world import fingerprints
from world import shadow

SESSION = "sess-shadow"


class ShadowTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t4sh_")
        home = Path(self._dir.name)
        taint.set_store_path_for_tests(home / "taint.sqlite")
        taint.set_lineage_root_fn_for_tests(lambda _key: None)
        taint.mark_tainted(SESSION)
        turn_context.clear_all_for_tests()
        shadow.reset_for_tests()
        fingerprints.set_capture_home(home)
        self.events = []
        shadow.set_emit(lambda event, **fields: self.events.append((event, fields)))

    def tearDown(self) -> None:
        fingerprints.set_capture_home(None)
        shadow.reset_for_tests()
        taint.reset_store_path_for_tests()
        turn_context.clear_all_for_tests()
        self._dir.cleanup()

    def _eval(self, message: str, content: str):
        turn_context.record_pre_llm_call(
            turn_id="turn-s",
            task_id=SESSION,
            session_id=SESSION,
            platform="tui",
            user_message=message,
        )
        return guards.evaluate_memory_taint(
            tool_name="memory",
            args={"action": "add", "content": content},
            session_id=SESSION,
            turn_id="turn-s",
        )

    def test_old_decision_is_unchanged_and_shadow_has_no_text(self) -> None:
        shadow.set_sources_for_tests(["The puppy has a blue collar."])
        result = self._eval("Remember that the puppy has a blue collar.", "the puppy has a blue collar")
        self.assertIsNone(result)
        names = [event for event, _fields in self.events]
        self.assertIn("attribution_shadow", names)
        fields = next(fields for event, fields in self.events if event == "attribution_shadow")
        self.assertEqual(fields["old_decision"], "allow")
        self.assertEqual(fields["writer_decision"], "not_speaker")
        blob = str(fields)
        self.assertNotIn("puppy", blob)
        self.assertNotIn("collar", blob)

    def test_timeout_does_not_change_the_decision_or_log_late(self) -> None:
        started = threading.Event()

        def _pause():
            started.set()
            threading.Event().wait(0.2)

        shadow.set_pause_for_tests(_pause)
        shadow.set_sources_for_tests(["The puppy has a blue collar."])
        result = self._eval("My cousin got a puppy.", "My cousin got a puppy.")
        self.assertIsNotNone(result)
        self.assertEqual(result["action"], "block")
        self.assertTrue(started.is_set())
        names = [event for event, _fields in self.events]
        self.assertIn("shadow_timeout", names)
        self.assertNotIn("attribution_shadow", names)

    def test_a_running_shadow_is_skipped(self) -> None:
        release = threading.Event()
        shadow.set_pause_for_tests(lambda: release.wait(0.3))
        shadow.set_sources_for_tests([])
        first = threading.Thread(target=lambda: self._eval("I left the garage door up.", "door"))
        first.start()
        threading.Event().wait(0.02)
        second = self._eval("I need to grab cash.", "cash")
        release.set()
        first.join(1)
        names = [event for event, _fields in self.events]
        self.assertIn("shadow_skipped", names)
        self.assertIsNotNone(second)

    def test_shadow_never_takes_the_writer_lock(self) -> None:
        import store

        calls = []
        real = store.locked

        def _wrapped(conn, **kwargs):
            calls.append("locked")
            return real(conn, **kwargs)

        store.locked = _wrapped
        try:
            shadow.set_sources_for_tests(["The puppy has a blue collar."])
            self._eval("Remember that the puppy has a blue collar.", "the puppy has a blue collar")
        finally:
            store.locked = real
        self.assertEqual(calls, [])


class ShadowResolveTests(unittest.TestCase):
    def test_uses_the_shadow_beside_the_initialized_fingerprints(self) -> None:
        import types

        fps_name = "_hermes_user_memory.zola_memory__source_0123456789abcdef.world.fingerprints"
        shadow_name = "_hermes_user_memory.zola_memory__source_0123456789abcdef.world.shadow"
        fps = types.ModuleType(fps_name)
        fps.capture_home = lambda: "set"
        sibling = types.ModuleType(shadow_name)
        saved_fps = sys.modules.get(fps_name)
        saved_shadow = sys.modules.get(shadow_name)
        sys.modules[fps_name] = fps
        sys.modules[shadow_name] = sibling
        try:
            self.assertIs(guards.resolve_shadow(), sibling)
        finally:
            if saved_fps is None:
                sys.modules.pop(fps_name, None)
            else:
                sys.modules[fps_name] = saved_fps
            if saved_shadow is None:
                sys.modules.pop(shadow_name, None)
            else:
                sys.modules[shadow_name] = saved_shadow


class CaptureModuleTests(unittest.TestCase):
    def test_prefers_the_provider_module(self) -> None:
        import types

        import read_common

        pkg = types.ModuleType("hermes_plugins.zola_memory.world.fingerprints")
        pkg.capture_home = lambda: None
        flat = types.ModuleType("world.fingerprints")
        flat.capture_home = lambda: None
        provider = types.ModuleType("_hermes_user_memory.zola_memory__source_0123456789abcdef.world.fingerprints")
        provider.capture_home = lambda: "set"
        key = "hermes_plugins.zola_memory.world.fingerprints"
        provider_key = "_hermes_user_memory.zola_memory__source_0123456789abcdef.world.fingerprints"
        saved_pkg = sys.modules.get(key)
        saved_flat = sys.modules.get("world.fingerprints")
        saved_provider = sys.modules.get(provider_key)
        sys.modules[key] = pkg
        sys.modules["world.fingerprints"] = flat
        sys.modules[provider_key] = provider
        try:
            self.assertIs(read_common.memory_fingerprints(), provider)
        finally:
            if saved_provider is None:
                sys.modules.pop(provider_key, None)
            else:
                sys.modules[provider_key] = saved_provider
            if saved_pkg is None:
                sys.modules.pop(key, None)
            else:
                sys.modules[key] = saved_pkg
            if saved_flat is None:
                sys.modules.pop("world.fingerprints", None)
            else:
                sys.modules["world.fingerprints"] = saved_flat


class ForeignModuleTests(unittest.TestCase):
    def test_ignores_a_non_zola_module_with_a_home(self) -> None:
        import types

        import read_common

        sample_name = "_hermes_user_memory.sample.world.fingerprints"
        sample = types.ModuleType(sample_name)
        sample.capture_home = lambda: "set"
        saved = sys.modules.get(sample_name)
        previous = fingerprints.capture_home()
        fingerprints.set_capture_home(None)
        sys.modules[sample_name] = sample
        try:
            self.assertIsNone(read_common.memory_fingerprints())
            self.assertIsNone(guards.resolve_shadow())
        finally:
            fingerprints.set_capture_home(previous)
            if saved is None:
                sys.modules.pop(sample_name, None)
            else:
                sys.modules[sample_name] = saved


class UnavailableTests(unittest.TestCase):
    def setUp(self) -> None:
        self.events = []
        self._write = wslog.write_event
        wslog.write_event = lambda event, **fields: self.events.append((event, fields))
        self._home = fingerprints.capture_home()
        fingerprints.set_capture_home(None)

    def tearDown(self) -> None:
        wslog.write_event = self._write
        fingerprints.set_capture_home(self._home)

    def test_missing_home_logs_capture_unavailable(self) -> None:
        import read_common

        import surface

        surface._capture_rows("sess-miss", [{"source": "gmail_read", "id": "none"}])
        self.assertIn(("fingerprint_capture_unavailable", {"channel": "gmail_read"}), self.events)

    def test_missing_home_logs_shadow_unavailable(self) -> None:
        guards._shadow_observe("block", "sess-miss", "turn-miss")
        self.assertIn(("shadow_unavailable", {"old_decision": "block"}), self.events)

    def test_resolve_error_logs_shadow_failed(self) -> None:
        original = guards.resolve_shadow

        def _boom():
            raise RuntimeError("resolve")

        guards.resolve_shadow = _boom
        try:
            guards._shadow_observe("block", "sess-miss", "turn-miss")
        finally:
            guards.resolve_shadow = original
        self.assertIn(
            ("shadow_failed", {"turn_id": "turn-miss", "old_decision": "block"}),
            self.events,
        )
        self.assertNotIn("resolve", str(self.events))

    def test_observe_error_logs_shadow_failed(self) -> None:
        original = guards.resolve_shadow

        class _Shadow:
            def ensure_emit(self, _emit) -> None:
                return None

            def observe(self, *_args, **_kwargs) -> None:
                raise RuntimeError("observe")

        guards.resolve_shadow = lambda: _Shadow()
        try:
            guards._shadow_observe("allow", "sess-miss", "")
        finally:
            guards.resolve_shadow = original
        self.assertIn(
            ("shadow_failed", {"turn_id": "-", "old_decision": "allow"}),
            self.events,
        )
        self.assertNotIn("observe", str(self.events))


def _install_provider_package(digest: str):
    """Load fingerprints.py and shadow.py under the serve module name."""
    import importlib
    import importlib.machinery
    import types

    base = f"_hermes_user_memory.zola_memory__source_{digest}"
    world_name = f"{base}.world"
    parents = {
        "_hermes_user_memory": None,
        base: _MEMORY,
        world_name: _MEMORY / "world",
    }
    created = [name for name in parents if name not in sys.modules]
    for name, path in parents.items():
        if name in sys.modules:
            continue
        mod = types.ModuleType(name)
        mod.__package__ = name
        mod.__path__ = [] if path is None else [str(path)]
        spec = importlib.machinery.ModuleSpec(name, None, is_package=True)
        spec.submodule_search_locations = mod.__path__
        mod.__spec__ = spec
        sys.modules[name] = mod
    before = set(sys.modules)
    fps = importlib.import_module(f"{world_name}.fingerprints")
    shadow_mod = importlib.import_module(f"{world_name}.shadow")
    loaded = [name for name in sys.modules if name not in before]
    return fps, shadow_mod, created + loaded


def _drop_modules(names) -> None:
    for name in names:
        sys.modules.pop(name, None)


class SameStoreTests(unittest.TestCase):
    def test_capture_and_shadow_share_the_provider_store(self) -> None:
        import importlib
        import os
        import sqlite3
        from datetime import datetime, timezone

        digest = "0123456789abcdef"
        previous = fingerprints.capture_home()
        fingerprints.set_capture_home(None)
        folder = tempfile.TemporaryDirectory(prefix="p11t4same_")
        old_home = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = folder.name
        names = []
        try:
            fps, shadow_mod, names = _install_provider_package(digest)
            fps.set_capture_home(Path(folder.name))
            fps.set_capture_hold_for_tests(False)
            outside = importlib.import_module(
                f"_hermes_user_memory.zola_memory__source_{digest}.world.outside"
            )
            names.append(outside.__name__)
            outside._mark = lambda *args, **kwargs: None
            outside._was_tainted = lambda *args, **kwargs: False
            outside._lineage = lambda session_id: session_id
            outside.record_surfaced(
                "sess-same",
                [{"source": "mail", "id": "crate", "subject": "The crate has a green ribbon today."}],
            )
            worker = fps._WORKERS.get("sess-same")
            if worker is not None:
                worker.join(2)
            self.assertIs(guards.resolve_shadow(), shadow_mod)
            path = shadow_mod._store_file()
            self.assertEqual(Path(path), Path(folder.name) / "zola_memory" / "zola_memory.db")
            conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row
            try:
                coverage = shadow_mod.fingerprints.coverage(
                    conn,
                    "sess-same",
                    tainted=True,
                    now=datetime.now(timezone.utc),
                )
                count = conn.execute(
                    "SELECT COUNT(*) FROM fingerprint_seen WHERE session_id = 'sess-same'"
                ).fetchone()[0]
            finally:
                conn.close()
            self.assertEqual(count, 1)
            self.assertEqual(coverage, "present")
            self.assertIs(shadow_mod.fingerprints, fps)
        finally:
            fingerprints.set_capture_home(previous)
            memlog = sys.modules.get(f"_hermes_user_memory.zola_memory__source_{digest}.log")
            if memlog is not None and hasattr(memlog, "reset_log_handler_for_tests"):
                memlog.reset_log_handler_for_tests()
            _drop_modules(names)
            if old_home is None:
                os.environ.pop("HERMES_HOME", None)
            else:
                os.environ["HERMES_HOME"] = old_home
            folder.cleanup()

    def test_no_home_logs_both_events_and_writes_no_rows(self) -> None:
        import os

        events = []
        write = wslog.write_event
        wslog.write_event = lambda event, **fields: events.append((event, fields))
        previous = fingerprints.capture_home()
        fingerprints.set_capture_home(None)
        folder = tempfile.TemporaryDirectory(prefix="p11t4none_")
        old_home = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = folder.name
        try:
            import surface

            surface._capture_rows(
                "sess-none",
                [{"source": "gmail_read", "id": "none", "subject": "The crate has a green ribbon today."}],
            )
            guards._shadow_observe("block", "sess-none", "turn-none")
            self.assertIn(
                ("fingerprint_capture_unavailable", {"channel": "gmail_read"}),
                events,
            )
            self.assertIn(("shadow_unavailable", {"old_decision": "block"}), events)
            self.assertFalse((Path(folder.name) / "zola_memory" / "zola_memory.db").exists())
        finally:
            wslog.write_event = write
            fingerprints.set_capture_home(previous)
            if old_home is None:
                os.environ.pop("HERMES_HOME", None)
            else:
                os.environ["HERMES_HOME"] = old_home
            folder.cleanup()


if __name__ == "__main__":
    unittest.main()
