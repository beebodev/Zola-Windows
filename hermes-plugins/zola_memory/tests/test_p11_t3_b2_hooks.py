"""P11-T3 B2: pin memory.provider hook order and origin ticket path (Brian 2026-12-10)."""

from __future__ import annotations

import contextvars
import os
import re
import sys
import tempfile
import types
import unittest
import uuid
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_REPO = _MEMORY.parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_WORKSPACE), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_WORKSPACE))
sys.path.insert(0, str(_MEMORY))

import consolidate
import forget
import log as memlog
import origin
import store
import turn_context
from provider import ZolaMemoryProvider
import registry
from world import hermes_adapter as adapter_mod

QUERY = "What is Person Hook doing?"
SUMMARY = "Person Hook toured Harbor 2."
PERSON = "Person Hook"


def _enabled_plugins_from_yaml(text: str) -> list[str]:
    in_plugins = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("plugins:"):
            in_plugins = True
            continue
        if in_plugins and stripped.startswith("enabled:"):
            raw = stripped.split(":", 1)[1].strip()
            if not raw:
                return []
            return [part.strip() for part in raw.split(",") if part.strip()]
        if in_plugins and stripped and not stripped.startswith("#") and ":" in stripped:
            break
    return []


def _proc1_template_enabled_line() -> str:
    ps1 = (_REPO / "tools" / "dev" / "Test-DevTools.ps1").read_text(encoding="utf-8")
    match = re.search(r"plugins:\s*\n\s*enabled:\s*([^\n]+)", ps1)
    if not match:
        raise AssertionError("PROC1 dev template yaml not found in Test-DevTools.ps1")
    return match.group(1).strip()


def _install_wrapped_submit_server(session: dict, session_id: str = "sid-hook") -> None:
    marker = origin.MARKER
    submit = lambda *args, **kwargs: None  # noqa: E731
    setattr(submit, marker, True)
    record_var: contextvars.ContextVar = contextvars.ContextVar("runtime_session")
    record_var.set(session)
    server = types.SimpleNamespace(
        _methods={"prompt.submit": submit},
        _sessions={session_id: session},
        _current_runtime_session_record=record_var,
    )
    sys.modules["tui_gateway.server"] = server


class ConfigContractTests(unittest.TestCase):
    def test_zola_memory_not_in_plugins_enabled(self) -> None:
        sources: list[tuple[str, str]] = []
        local = os.environ.get("LOCALAPPDATA", "")
        if local:
            for rel in (
                "hermes-dev/profiles/zola-dev/config.yaml",
                "hermes/profiles/zola-dev/config.yaml",
            ):
                path = Path(local) / rel
                if path.is_file():
                    sources.append((str(path), path.read_text(encoding="utf-8")))
        sources.append(("PROC1 template (Test-DevTools.ps1)", _proc1_template_enabled_line()))
        self.assertTrue(sources, "expected at least the PROC1 template source")
        problems = []
        for label, text in sources:
            enabled = _enabled_plugins_from_yaml(text) if ":" in text or "\n" in text else [
                p.strip() for p in text.split(",") if p.strip()
            ]
            if "zola_memory" in enabled:
                problems.append(label)
        self.assertEqual(problems, [], problems)


class HookOrderTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t3b2_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        forget.set_client_origin_override_for_tests(None)
        forget._origin_override = None
        origin.clear_for_tests()
        turn_context.clear_all_for_tests()
        self.conn = store.open_store(self.home)
        entity = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        episode_id = str(uuid.uuid4())
        self.conn.execute(
            "INSERT INTO episodes (id, summary, event_time, open_items_json, source_user_time) "
            "VALUES (?, ?, ?, ?, ?)",
            (episode_id, SUMMARY, "2026-06-01", "[]", "2026-06-01T12:00:00Z"),
        )
        self.conn.execute(
            "INSERT OR IGNORE INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
            (episode_id, entity),
        )
        self.conn.commit()
        self.session = {"session_key": "s-hook"}
        _install_wrapped_submit_server(self.session, "s-hook")
        origin.mint(self.session, QUERY)
        provider = ZolaMemoryProvider()
        provider._conn = self.conn
        provider._platform = "tui"
        provider._parent_session_id = ""
        registry.put("s-hook", provider)
        self.kwargs = {
            "session_id": "s-hook",
            "turn_id": "turn-hook",
            "task_id": "task-hook",
            "platform": "tui",
            "parent_session_id": "",
            "user_message": QUERY,
        }

    def tearDown(self) -> None:
        sys.modules.pop("tui_gateway.server", None)
        forget._origin_override = None
        forget.set_client_origin_override_for_tests(None)
        origin.clear_for_tests()
        turn_context.clear_all_for_tests()
        memlog.reset_log_handler_for_tests()
        try:
            self.conn.close()
        except Exception:
            pass
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def test_workspace_hook_before_adapter_with_real_ticket(self) -> None:
        turn_context.pre_llm_call_hook(**self.kwargs)
        self.assertTrue(turn_context.is_brian_turn("turn-hook"))
        result = adapter_mod.pre_llm_call_hook(**self.kwargs)
        self.assertIsNotNone(result)
        self.assertIn(SUMMARY, str(result.get("context") or ""))

    def test_adapter_before_workspace_returns_nothing_and_logs_reason(self) -> None:
        pending_before = origin.pending_count_for_tests(self.session)
        turn_context.record_pre_llm_call(
            turn_id="turn-hook",
            task_id="task-hook",
            session_id="s-hook",
            platform="tui",
            parent_session_id="",
            user_message=QUERY,
        )
        result = adapter_mod.pre_llm_call_hook(**self.kwargs)
        self.assertTrue(result is None or not str(result.get("context") or "").strip())
        self.assertEqual(origin.pending_count_for_tests(self.session), pending_before)
        log_path = memlog.log_path_for_tests()
        self.assertIsNotNone(log_path)
        body = log_path.read_text(encoding="utf-8") if log_path else ""
        self.assertIn("reason=no_origin_ticket", body)
        turn_context.pre_llm_call_hook(**self.kwargs)
        self.assertEqual(origin.pending_count_for_tests(self.session), 0)


if __name__ == "__main__":
    unittest.main()