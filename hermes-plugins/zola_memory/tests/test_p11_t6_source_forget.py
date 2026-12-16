"""P11-T6: a read through capture, then forget on the tool thread, then the source scope.

Discovery, one agent, then the gateway's second provider load. gmail_read and
phone_read_texts run for real against a scripted message. No network. Forget
is handle_function_call on a DaemonThreadPoolExecutor, as the gateway dispatches.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_PLUGINS = _MEMORY.parent
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
_PYTHON = _HERMES / ".venv" / "Scripts" / "python.exe"

_SCRIPT = textwrap.dedent(
    r"""
    import base64
    import json
    import os
    import sys
    import types
    from datetime import datetime, timezone
    from pathlib import Path

    home = sys.argv[1]
    hermes = sys.argv[2]
    report_path = sys.argv[3]
    os.environ["HERMES_HOME"] = home
    sys.path.insert(0, hermes)
    os.chdir(home)

    def finish(payload):
        Path(report_path).write_text(json.dumps(payload), encoding="utf-8")

    try:
        from hermes_cli.plugins import discover_plugins
        from plugins.memory import load_memory_provider
        from run_agent import AIAgent
        from tui_gateway.server import _load_enabled_toolsets

        discover_plugins()
        enabled = _load_enabled_toolsets("cli")
        agent = AIAgent(
            model="test-model",
            api_key="test",
            base_url="http://127.0.0.1:9/v1",
            provider="openrouter",
            max_iterations=1,
            quiet_mode=True,
            skip_context_files=True,
            skip_memory=False,
            platform="cli",
            enabled_toolsets=enabled,
            disabled_toolsets=["memory"],
        )
        live = agent._memory_manager._providers[0]
        load_memory_provider("zola_memory", register_skills=False)
        session_id = agent.session_id or ""

        import hermes_plugins.zola_workspace.auth as auth
        import hermes_plugins.zola_workspace.gmail as gmail
        import hermes_plugins.zola_workspace.google_http as google_http
        import hermes_plugins.zola_workspace.origin as origin
        import hermes_plugins.zola_workspace.phone_tools as phone_tools
        import hermes_plugins.zola_workspace.proactive_store as proactive_store
        import hermes_plugins.zola_workspace.turn_context as turn_context
        from tools.approval_context import _approval_turn_id
        from tools.daemon_pool import DaemonThreadPoolExecutor
        from model_tools import handle_function_call

        class _Rec:
            scopes = [auth.SCOPE_GMAIL_READONLY]

        auth.maybe_clear_stale_reconnect = lambda: None
        auth.store_status = lambda: {"connected": True, "needs_reconnect": "", "missing_scopes": []}
        auth.load_token_record = lambda: _Rec()
        auth.authorization_header = lambda: {"Authorization": "Bearer scripted"}

        message_id = "cedarbox1"
        body = "Sable Wren left a cedar box on the porch. The lid is painted blue."
        encoded = base64.urlsafe_b64encode(body.encode("utf-8")).decode("ascii")
        message = {
            "id": message_id,
            "threadId": "thread-1",
            "labelIds": ["INBOX"],
            "snippet": "cedar",
            "payload": {
                "mimeType": "text/plain",
                "headers": [
                    {"name": "From", "value": "Sable Wren <sable@example.com>"},
                    {"name": "Subject", "value": "The cedar box"},
                    {"name": "Date", "value": "Tue, 15 Dec 2026 12:00:00 -0800"},
                ],
                "body": {"data": encoded, "size": len(body)},
            },
        }

        def transport(method, url, **kwargs):
            return google_http.GoogleHttpResponse(200, json.dumps(message))

        google_http.set_transport_for_tests(transport)

        turn_id = "turn-source"
        _approval_turn_id.set(turn_id)
        turn_context.record_pre_llm_call(
            turn_id=turn_id,
            session_id=session_id,
            task_id=session_id,
            platform="tui",
            user_message="Read me my newest email.",
        )
        origin.install_wrap()
        origin.grant_turn_for_tests(turn_id, "Read me my newest email.")

        store_path = Path(home) / "proactive" / "proactive.db"
        pconn = proactive_store.connect(store_path)
        planted = proactive_store.insert_item(
            pconn,
            source="gmail",
            message_id=message_id,
            thread_id="thread-1",
            subject="The cedar box",
            body=body,
        )
        pconn.commit()

        import hermes_plugins.zola_workspace.read_common as read_common
        import sqlite3
        fingerprints = read_common.memory_fingerprints()
        read_raw = gmail.gmail_read_handler({"message_id": message_id})
        if fingerprints is not None:
            worker = fingerprints._WORKERS.get(session_id)
            if worker is not None:
                worker.join(timeout=10)
        mem = sqlite3.connect(str(Path(home) / "zola_memory" / "zola_memory.db"))
        seen = [
            (str(row[0]), str(row[1]))
            for row in mem.execute(
                "SELECT channel, item_id FROM fingerprint_seen WHERE session_id = ?",
                (session_id,),
            ).fetchall()
        ]
        def _call(name, args):
            return handle_function_call(name, args, session_id=session_id, turn_id=turn_id)

        pool = DaemonThreadPoolExecutor(max_workers=1)
        package_name = type(live).__module__.rsplit(".", 1)[0]
        live._conn.commit()
        email_raw = pool.submit(_call, "zola_forget_scope", {"scope": "email", "count": 1}).result(timeout=60)
        try:
            email = json.loads(email_raw)
        except Exception:
            email = {"raw": str(email_raw)[:180]}

        gmail_key = "gmail:" + message_id
        gmail_digest = proactive_store.address_hash(gmail_key)
        tombs = [
            str(row[0])
            for row in pconn.execute("SELECT identity_key_hash FROM phone_tombstones").fetchall()
        ]
        gmail_left = pconn.execute(
            "SELECT COUNT(*) FROM items WHERE idempotency_key = ?",
            (gmail_key,),
        ).fetchone()[0]
        resent = proactive_store.insert_item(
            pconn,
            source="gmail",
            message_id=message_id,
            thread_id="thread-1",
            subject="The cedar box",
            body=body,
        )

        device_id = "dev-1"
        provider_id = "prov-1"
        phone_planted = proactive_store.ingest_phone_item(
            pconn,
            kind="sms",
            device_id=device_id,
            provider_id=provider_id,
            revision=1,
            completeness="complete",
            received_at=datetime(2026, 12, 15, tzinfo=timezone.utc),
            sender_raw="+15550001111",
            body="The lid is painted blue.",
            is_group=0,
        )
        pconn.commit()
        identity = proactive_store._phone_identity(
            kind="sms",
            device_id=device_id,
            provider_id=provider_id,
            package="",
            notification_key="",
            newest_message_timestamp="",
        )

        def phone_call(request, **fields):
            return {
                "ok": True,
                "status": "ok",
                "device_id": device_id,
                "items": [{
                    "provider_id": provider_id,
                    "kind": "sms",
                    "direction": "in",
                    "received_at_ms": 1,
                    "body": "The lid is painted blue.",
                    "is_group": 0,
                    "participant_count": 1,
                    "truncated": 0,
                }],
            }

        phone_tools.phone_call = phone_call
        text_raw_read = phone_tools.phone_read_texts_handler({"person": "+15550001111"})
        if fingerprints is not None:
            worker = fingerprints._WORKERS.get(session_id)
            if worker is not None:
                worker.join(timeout=10)
        text_seen = [
            (str(row[0]), str(row[1]))
            for row in mem.execute(
                "SELECT channel, item_id FROM fingerprint_seen WHERE session_id = ?",
                (session_id,),
            ).fetchall()
        ]
        live._conn.commit()
        text_forget_raw = pool.submit(
            _call, "zola_forget_scope", {"scope": "text", "count": 1}
        ).result(timeout=60)
        try:
            text_forget = json.loads(text_forget_raw)
        except Exception:
            text_forget = {"raw": str(text_forget_raw)[:180]}
        text_digest = proactive_store.address_hash(identity or "")
        tombs_after = [
            str(row[0])
            for row in pconn.execute("SELECT identity_key_hash FROM phone_tombstones").fetchall()
        ]
        text_left = pconn.execute(
            "SELECT COUNT(*) FROM items WHERE idempotency_key = ?",
            (identity or "",),
        ).fetchone()[0]
        text_resent = proactive_store.ingest_phone_item(
            pconn,
            kind="sms",
            device_id=device_id,
            provider_id=provider_id,
            revision=2,
            completeness="complete",
            received_at=datetime(2026, 12, 15, tzinfo=timezone.utc),
            sender_raw="+15550001111",
            body="The lid is painted blue.",
            is_group=0,
        )
        def flagged(turn, user_line, next_id):
            message["id"] = next_id
            proactive_store.insert_item(
                pconn,
                source="gmail",
                message_id=next_id,
                thread_id="thread-1",
                subject="The cedar box",
                body=body,
            )
            pconn.commit()
            read_turn = turn + "-read"
            _approval_turn_id.set(read_turn)
            turn_context.record_pre_llm_call(
                turn_id=read_turn,
                session_id=session_id,
                task_id=session_id,
                platform="tui",
                user_message="Read me my newest email.",
            )
            origin.grant_turn_for_tests(read_turn, "Read me my newest email.")
            gmail.gmail_read_handler({"message_id": next_id})
            if fingerprints is not None:
                worker = fingerprints._WORKERS.get(session_id)
                if worker is not None:
                    worker.join(timeout=10)
            live._conn.commit()
            _approval_turn_id.set(turn)
            turn_context.record_pre_llm_call(
                turn_id=turn,
                session_id=session_id,
                task_id=session_id,
                platform="tui",
                user_message=user_line,
            )
            origin.grant_turn_for_tests(turn, user_line)
            raw = pool.submit(
                lambda name="zola_forget_scope", args={
                    "scope": "email",
                    "count": 1,
                    "keep_nothing_new": True,
                    "about": "cedar box",
                }, forget_turn=turn: handle_function_call(
                    name, args, session_id=session_id, turn_id=forget_turn
                )
            ).result(timeout=60)
            try:
                parsed = json.loads(raw)
            except Exception:
                parsed = {"state": "", "reason": str(raw)[:120]}
            digest = proactive_store.address_hash("gmail:" + next_id)
            tomb = pconn.execute(
                "SELECT COUNT(*) FROM phone_tombstones WHERE identity_key_hash = ?",
                (digest,),
            ).fetchone()[0]
            return parsed, int(tomb)

        plain, plain_tomb = flagged("turn-plain", "Forget that email.", "cedarbox2")
        asked, asked_tomb = flagged(
            "turn-asked",
            "Forget that email and don't keep anything new about it.",
            "cedarbox3",
        )
        suppress_rows = mem.execute(
            "SELECT COUNT(*) FROM suppression WHERE name_key IS NOT NULL AND lifted_at IS NULL"
        ).fetchone()[0]
        ignored_notes = 0
        for path in Path(home).rglob("*"):
            if not path.is_file():
                continue
            try:
                blob = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            ignored_notes += blob.count("zola_memory.keep_nothing_new_ignored")
        pool.shutdown(wait=True)

        import importlib
        journal = importlib.import_module(package_name + ".world.journal")
        journal_file = journal.journal_path(Path(home))
        lines = []
        if journal_file.is_file():
            for line in journal_file.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    lines.append(json.loads(line))
        markers = sorted({str(row.get("marker") or "") for row in lines})
        intent_hashes = sorted({
            str(row.get("source_key_hash") or "")
            for row in lines
            if row.get("marker") == "intent" and row.get("source_key_hash")
        })

        finish({
            "ok": True,
            "planted": planted.get("result") or ("created" if planted.get("created") else planted.get("reason")),
            "read_framed": "untrusted_tool_result" in str(read_raw),
            "seen": seen,
            "email_state": email.get("state"),
            "email_reason": email.get("reason"),
            "gmail_digest": gmail_digest,
            "tomb_has_gmail": gmail_digest in tombs,
            "gmail_left": int(gmail_left),
            "resend": resent.get("result"),
            "phone_planted": phone_planted.get("result"),
            "text_read_framed": "untrusted_tool_result" in str(text_raw_read),
            "text_seen": text_seen,
            "identity": identity or "",
            "text_state": text_forget.get("state"),
            "text_reason": text_forget.get("reason"),
            "text_digest": text_digest,
            "tomb_has_text": text_digest in tombs_after,
            "text_left": int(text_left),
            "text_resend": text_resent.get("result"),
            "markers": markers,
            "intent_hashes": intent_hashes,
            "plain_state": plain.get("state"),
            "plain_reason": plain.get("reason"),
            "plain_tomb": plain_tomb,
            "asked_state": asked.get("state"),
            "asked_reason": asked.get("reason"),
            "asked_tomb": asked_tomb,
            "suppress_rows": int(suppress_rows),
            "ignored_notes": ignored_notes,
        })
    except Exception as exc:
        finish({"ok": False, "error": type(exc).__name__ + ": " + str(exc)})
        raise
    """
)


class SourceForgetLiveOrderTests(unittest.TestCase):
    def test_read_then_forget_tombstones_the_proactive_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            plugins = home / "plugins"
            for name in ("zola_memory", "zola_workspace"):
                shutil.copytree(
                    _PLUGINS / name,
                    plugins / name,
                    ignore=shutil.ignore_patterns("tests", "slowtests", "__pycache__", "*.pyc"),
                )
            (home / "memories").mkdir()
            (home / "memories" / "USER.md").write_text("", encoding="utf-8")
            (home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
            (home / "config.yaml").write_text(
                "agent:\n"
                "  disabled_toolsets: [memory]\n"
                "memory:\n"
                "  provider: zola_memory\n"
                "plugins:\n"
                "  enabled:\n"
                "    - zola_memory\n"
                "    - zola_workspace\n",
                encoding="utf-8",
            )
            report = home / "source-forget.json"
            env = os.environ.copy()
            env["HERMES_HOME"] = str(home)
            completed = subprocess.run(
                [str(_PYTHON), "-c", _SCRIPT, str(home), str(_HERMES), str(report)],
                cwd=str(home),
                env=env,
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )
            detail = report.read_text(encoding="utf-8") if report.is_file() else ""
            self.assertEqual(completed.returncode, 0, (completed.stderr or "")[-2000:] + "\n" + detail)
            payload = json.loads(detail)
        self.assertTrue(payload["ok"], payload.get("error"))
        self.assertTrue(payload["seen"], payload)
        self.assertTrue(payload["read_framed"], payload)
        self.assertTrue(any(row[0] == "gmail_read" for row in payload["seen"]), payload["seen"])
        self.assertEqual(payload["email_state"], "complete", payload["email_reason"])
        self.assertTrue(payload["tomb_has_gmail"], payload)
        self.assertEqual(payload["gmail_left"], 0)
        self.assertEqual(payload["resend"], "suppressed")
        self.assertTrue(payload["text_read_framed"], payload)
        self.assertTrue(any(row[0] == "phone_read_texts" for row in payload["text_seen"]), payload["text_seen"])
        self.assertIn("\x1f", payload["identity"])
        self.assertTrue(any(row[1] == payload["identity"] for row in payload["text_seen"]), payload["text_seen"])
        self.assertEqual(payload["text_state"], "complete", payload["text_reason"])
        self.assertTrue(payload["tomb_has_text"], payload)
        self.assertEqual(payload["text_left"], 0)
        self.assertEqual(payload["text_resend"], "suppressed")
        self.assertIn("intent", payload["markers"])
        self.assertIn("committed", payload["markers"])
        self.assertIn(payload["gmail_digest"], payload["intent_hashes"])
        self.assertIn(payload["text_digest"], payload["intent_hashes"])
        self.assertEqual(
            (
                payload["plain_state"], payload["plain_reason"], payload["plain_tomb"],
                payload["asked_state"], payload["asked_reason"], payload["asked_tomb"],
                payload["suppress_rows"],
            ),
            ("complete", "forgotten", 1, "complete", "forgotten", 1, 0),
        )
        self.assertGreaterEqual(payload["ignored_notes"], 1)


_NAME_SCRIPT = textwrap.dedent(
    r"""
    import json
    import os
    import sys
    from pathlib import Path

    home = sys.argv[1]
    hermes = sys.argv[2]
    report_path = sys.argv[3]
    os.environ["HERMES_HOME"] = home
    sys.path.insert(0, hermes)
    os.chdir(home)

    def finish(payload):
        Path(report_path).write_text(json.dumps(payload), encoding="utf-8")

    try:
        from hermes_cli.plugins import discover_plugins
        from plugins.memory import load_memory_provider
        from run_agent import AIAgent
        from tui_gateway.server import _load_enabled_toolsets

        discover_plugins()
        enabled = _load_enabled_toolsets("cli")
        agent = AIAgent(
            model="test-model",
            api_key="test",
            base_url="http://127.0.0.1:9/v1",
            provider="openrouter",
            max_iterations=1,
            quiet_mode=True,
            skip_context_files=True,
            skip_memory=False,
            platform="cli",
            enabled_toolsets=enabled,
            disabled_toolsets=["memory"],
        )
        live = agent._memory_manager._providers[0]
        load_memory_provider("zola_memory", register_skills=False)
        session_id = agent.session_id or ""

        import hermes_plugins.zola_workspace.origin as origin
        import hermes_plugins.zola_workspace.turn_context as turn_context
        from tools.approval_context import _approval_turn_id
        from tools.daemon_pool import DaemonThreadPoolExecutor
        from model_tools import handle_function_call

        origin.install_wrap()
        pool = DaemonThreadPoolExecutor(max_workers=1)

        def call(turn_id, message, name, args):
            def run(tool=name, payload=args, turn=turn_id, text=message):
                _approval_turn_id.set(turn)
                turn_context.record_pre_llm_call(
                    turn_id=turn,
                    session_id=session_id,
                    task_id=session_id,
                    platform="tui",
                    user_message=text,
                )
                origin.grant_turn_for_tests(turn, text)
                live._conn.commit()
                return handle_function_call(tool, payload, session_id=session_id, turn_id=turn)
            raw = pool.submit(run).result(timeout=60)
            try:
                return json.loads(raw)
            except Exception:
                return {"state": "", "reason": str(raw)[:180]}

        def memory_text():
            path = Path(home) / "memories" / "MEMORY.md"
            return path.read_text(encoding="utf-8") if path.is_file() else ""

        nia = "Nia Pell keeps a blue kettle on the stove."
        saved = call(
            "turn-save",
            "Remember that Nia Pell keeps a blue kettle on the stove.",
            "zola_save",
            {"text": nia, "sensitivity": "ordinary", "about": "world"},
        )
        asked = call(
            "turn-forget",
            "Forget Nia Pell, and don't keep anything new about her.",
            "zola_forget_scope",
            {"scope": "person_or_thing", "about": "Nia Pell", "keep_nothing_new": True},
        )
        yes = call(
            "turn-yes",
            "Yes",
            "zola_forget_scope",
            {"scope": "person_or_thing", "confirm": True},
        )
        hidden = "kettle" not in memory_text().casefold()
        refused = call(
            "turn-again",
            "Remember that Nia Pell moved the kettle.",
            "zola_save",
            {"text": "Nia Pell moved the kettle.", "sensitivity": "ordinary", "about": "world"},
        )
        brought = call(
            "turn-back",
            "Bring Nia Pell back.",
            "zola_forget_scope",
            {"scope": "bring_back", "about": "Nia Pell"},
        )
        returned = "kettle" in memory_text().casefold()
        allowed = call(
            "turn-allow",
            "Remember that Nia Pell moved the kettle.",
            "zola_save",
            {"text": "Nia Pell moved the kettle.", "sensitivity": "ordinary", "about": "world"},
        )
        wren = "Wren Pell keeps a tin cup on the shelf."
        other = call(
            "turn-wren",
            "Remember that Wren Pell keeps a tin cup on the shelf.",
            "zola_save",
            {"text": wren, "sensitivity": "ordinary", "about": "world"},
        )
        asked_no = call(
            "turn-wren-forget",
            "Forget Wren Pell, and don't keep anything new about her.",
            "zola_forget_scope",
            {"scope": "person_or_thing", "about": "Wren Pell", "keep_nothing_new": True},
        )
        no = call(
            "turn-no",
            "No",
            "zola_forget_scope",
            {"scope": "person_or_thing", "confirm": False},
        )
        stayed = "tin cup" in memory_text().casefold()
        pool.shutdown(wait=True)
        finish({
            "ok": True,
            "saved": saved.get("state"),
            "saved_reason": saved.get("reason"),
            "asked": asked.get("state"),
            "asked_reason": asked.get("reason"),
            "yes": yes.get("state"),
            "yes_reason": yes.get("reason"),
            "hidden": hidden,
            "refused": refused.get("reason"),
            "brought": brought.get("state"),
            "brought_reason": brought.get("reason"),
            "returned": returned,
            "allowed": allowed.get("state"),
            "other": other.get("state"),
            "asked_no": asked_no.get("state"),
            "no": no.get("state"),
            "no_reason": no.get("reason"),
            "stayed": stayed,
        })
    except Exception as exc:
        finish({"ok": False, "error": type(exc).__name__ + ": " + str(exc)})
        raise
    """
)


class NameSetAsideLiveOrderTests(unittest.TestCase):
    def test_save_then_forget_asks_and_bring_back_restores(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            plugins = home / "plugins"
            for name in ("zola_memory", "zola_workspace"):
                shutil.copytree(
                    _PLUGINS / name,
                    plugins / name,
                    ignore=shutil.ignore_patterns("tests", "slowtests", "__pycache__", "*.pyc"),
                )
            (home / "memories").mkdir()
            (home / "memories" / "USER.md").write_text("", encoding="utf-8")
            (home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
            (home / "config.yaml").write_text(
                "agent:\n"
                "  disabled_toolsets: [memory]\n"
                "memory:\n"
                "  provider: zola_memory\n"
                "plugins:\n"
                "  enabled:\n"
                "    - zola_memory\n"
                "    - zola_workspace\n",
                encoding="utf-8",
            )
            report = home / "name-aside.json"
            env = os.environ.copy()
            env["HERMES_HOME"] = str(home)
            completed = subprocess.run(
                [str(_PYTHON), "-c", _NAME_SCRIPT, str(home), str(_HERMES), str(report)],
                cwd=str(home),
                env=env,
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )
            detail = report.read_text(encoding="utf-8") if report.is_file() else ""
            self.assertEqual(completed.returncode, 0, (completed.stderr or "")[-2000:] + "\n" + detail)
            payload = json.loads(detail)
        self.assertTrue(payload["ok"], payload.get("error"))
        self.assertEqual(payload["saved"], "complete", payload)
        self.assertEqual((payload["asked"], payload["asked_reason"]), ("ask", "mention_notes"), payload)
        self.assertEqual((payload["yes"], payload["yes_reason"]), ("complete", "set_aside"), payload)
        self.assertTrue(payload["hidden"], payload)
        self.assertEqual(payload["refused"], "suppressed", payload)
        self.assertEqual((payload["brought"], payload["brought_reason"]), ("complete", "lifted"), payload)
        self.assertTrue(payload["returned"], payload)
        self.assertEqual(payload["allowed"], "complete", payload)
        self.assertEqual(payload["other"], "complete", payload)
        self.assertEqual(payload["asked_no"], "ask", payload)
        self.assertEqual(payload["no"], "complete", payload)
        self.assertTrue(payload["stayed"], payload)
