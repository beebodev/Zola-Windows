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
        self.events = []
        shadow.set_emit(lambda event, **fields: self.events.append((event, fields)))

    def tearDown(self) -> None:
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
        self.assertEqual(fields["writer_decision"], "not_brian")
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

        fps_name = "_hermes_user_memory.sample.world.fingerprints"
        shadow_name = "_hermes_user_memory.sample.world.shadow"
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
        provider = types.ModuleType("_hermes_user_memory.zola_memory.world.fingerprints")
        provider.capture_home = lambda: "set"
        key = "hermes_plugins.zola_memory.world.fingerprints"
        provider_key = "_hermes_user_memory.zola_memory.world.fingerprints"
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


if __name__ == "__main__":
    unittest.main()
