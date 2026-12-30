"""zola-phone intake tests. Synthetic ids only (P10-D12)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

PLUGINS = Path(__file__).resolve().parents[2]
if str(PLUGINS) not in sys.path:
    sys.path.insert(0, str(PLUGINS))

from zola_phone import wire
from zola_phone.runtime import Engine, configure_logging, load_store
from zola_phone.serve import allowed_bind, bind_action, create_pipe, pipe_request, serve_pipe

SECRET = "launch-secret-test"
NOW = 1_700_000_000_000
DEVICE = "zp10-device-test"
PYTHON = Path(r"C:\Users\test\Dev\hermes-agent\.venv\Scripts\python.exe")


def _phone_key():
    key = ec.generate_private_key(ec.SECP256R1())
    private = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("ascii")
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")
    return private, public


def _process_tree_pids(root_pid: int) -> set[int]:
    """Root PID plus descendants (venv python.exe is a launcher; the leaf holds sockets).

    Fail closed: if the PowerShell/CIM query fails or returns nothing usable, raise.
    Do not fall back to ``{root_pid}`` alone on query failure.
    """
    try:
        done = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                (
                    "$root=%d; $all=@($root); $q=[System.Collections.Generic.Queue[int]]::new(); "
                    "$q.Enqueue($root); "
                    "while($q.Count){ $p=$q.Dequeue(); "
                    "Get-CimInstance Win32_Process -Filter ('ParentProcessId='+$p) -EA SilentlyContinue | "
                    "ForEach-Object { $id=[int]$_.ProcessId; if($all -notcontains $id){ $all+=$id; $q.Enqueue($id) } } }; "
                    "$all -join ','"
                )
                % root_pid,
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("process tree query failed") from exc
    if done.returncode not in (0, None):
        err = (done.stderr or "").strip() or ("exit %s" % done.returncode)
        raise RuntimeError("process tree query failed: %s" % err)
    text = (done.stdout or "").strip()
    if not text:
        raise RuntimeError("process tree query returned empty")
    out: set[int] = set()
    for part in text.split(","):
        part = part.strip()
        if part.isdigit():
            out.add(int(part))
    if root_pid not in out:
        raise RuntimeError(
            "process tree query unusable: root pid %s missing from %r" % (root_pid, text)
        )
    return out


def _listening_tcp_for_tree(root_pid: int) -> list[str]:
    """LISTENING TCP local addresses owned by root_pid or any descendant.

    Returns ['netstat-unavailable'] when netstat cannot run (must fail the test).
    """
    try:
        done = subprocess.run(
            ["netstat", "-ano", "-p", "tcp"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ["netstat-unavailable"]
    if done.returncode not in (0, None) and not (done.stdout or "").strip():
        return ["netstat-unavailable"]
    pids = {str(p) for p in _process_tree_pids(root_pid)}
    found: list[str] = []
    for line in (done.stdout or "").splitlines():
        parts = line.split()
        # Proto  Local Address  Foreign Address  State  PID
        if len(parts) != 5:
            continue
        if parts[0].upper() != "TCP":
            continue
        if parts[3].upper() != "LISTENING":
            continue
        if parts[4] not in pids:
            continue
        found.append(parts[1])
    return found


def _listening_tcp_for_pid(pid: int) -> list[str]:
    """Compat name: whole process tree (launcher + children)."""
    return _listening_tcp_for_tree(pid)


_CLAIM_PIPE = r"""
import sys, win32file, win32pipe, pywintypes
try:
    h = win32pipe.CreateNamedPipe(sys.argv[1], 0x3 | 0x80000, 0x8, 255, 65536, 65536, 0, None)
except pywintypes.error as exc:
    print("refused %d" % exc.winerror)
    sys.exit(0)
win32file.CloseHandle(h)
print("claimed")
"""


def _other_process_claim(name: str) -> str:
    done = subprocess.run(
        [sys.executable, "-c", _CLAIM_PIPE, name],
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    return done.stdout.strip()


def _pipe(name: str, body: dict) -> dict:
    last: Exception | None = None
    for _ in range(20):
        try:
            return pipe_request(name, body)
        except Exception as exc:
            last = exc
            time.sleep(0.05)
    assert last is not None
    raise last


class IntakeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        configure_logging(self.home)
        self.engine = Engine(self.home, SECRET)
        self.engine.clock = lambda: NOW
        self.private, self.public = _phone_key()
        self.seq = 0
        _addr, _match, _ids, store = load_store()
        store.set_ticket_override_for_tests(True)

    def tearDown(self) -> None:
        _addr, _match, _ids, store = load_store()
        store.set_ticket_override_for_tests(None)
        self.engine.close()
        import logging

        for handler in list(logging.getLogger("zola_phone").handlers):
            handler.close()
        logging.getLogger("zola_phone").handlers.clear()
        self.tmp.cleanup()

    def _payload(self, type_name: str, **extra):
        self.seq += 1
        body = {
            "type": type_name,
            "device_id": DEVICE,
            "seq": self.seq,
            "sent_at_ms": NOW,
            "contract_version": int(self.engine.protocol["contract_version"]),
        }
        body.update(extra)
        return body

    def _signed(self, payload, private=None):
        key = self.private if private is None else private
        return wire.encode_frame("signed", payload, wire.sign_payload(key, payload), self.engine.protocol)

    def _pair(self, conn="c1", device=DEVICE, public=None):
        started = self.engine.local_request({"type": "pairing.start", "secret": SECRET})
        self.assertTrue(started["ok"])
        code = started["code"]
        opened = self._payload("phone_open", public_pem=public or self.public, device_id=device)
        raw = wire.encode_frame("pairing", opened, wire.pairing_mac(code, opened), self.engine.protocol)
        bind = self.engine.receive(conn, raw)
        self.assertEqual(self.engine.last_reason, "accept")
        bind_payload = json.loads(bind.decode("utf-8"))["payload"]
        self.assertEqual(bind_payload["type"], "pc_bind")
        self.assertEqual(bind_payload.get("pc_id"), self.engine.pc_id)
        self.assertEqual(len(self.engine.pc_id), 32)
        self.assertTrue(wire.mac_matches(code, bind_payload, json.loads(bind.decode("utf-8"))["signature"]))
        bound = self._payload("phone_bind", public_pem=public or self.public, device_id=device)
        reply = self.engine.receive(
            conn,
            wire.encode_frame("pairing", bound, wire.pairing_mac(code, bound), self.engine.protocol),
        )
        self.assertEqual(self.engine.last_reason, "accept")
        self.assertEqual(json.loads(reply.decode("utf-8"))["payload"]["type"], "pc_ok")
        return code, reply

    def _event(self, provider="sms-1", body="hello", revision=1):
        payload = self._payload(
            "messages.event",
            provider_id=provider,
            kind="sms",
            revision=revision,
            completeness="complete",
            received_at_ms=NOW,
            sender_raw="+15555550100",
            is_group=0,
            participant_count=1,
            rcs_flag="no",
            body=body,
        )
        return self.engine.receive("c1", self._signed(payload))

    def test_identity_and_size_before_verify(self) -> None:
        _addr, match, _ids, _store = load_store()
        import loops

        self.assertIs(loops.evaluate, match.evaluate)
        before = self.engine.verified_calls
        raw = b"x" * (self.engine.protocol["size_limits"]["frame_bytes"] + 1)
        self.engine.receive("c1", raw)
        self.assertEqual(self.engine.last_reason, "too-large")
        self.assertEqual(self.engine.verified_calls, before)
        both = wire.encode_frame(
            "signed",
            self._payload("messages.event", body="short", kind="sms"),
            "",
            self.engine.protocol,
        ) + raw
        self.engine.receive("c1", both)
        self.assertEqual(self.engine.last_reason, "too-large")
        self.assertEqual(self.engine.verified_calls, before)
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertNotIn("unsigned", log)
        unsigned = wire.encode_frame(
            "signed",
            self._payload("messages.event", body="Z" * 16001, kind="sms"),
            "",
            self.engine.protocol,
        )
        self.engine.receive("c1", unsigned)
        self.assertEqual(self.engine.last_reason, "unsigned")
        self.assertEqual(self.engine.verified_calls, before)

    def test_version_rejected(self) -> None:
        self._pair()
        payload = self._payload("messages.event", contract_version=99, kind="sms", provider_id="sms-v", revision=1, completeness="complete", received_at_ms=NOW, sender_raw="+15555550100", is_group=0, body="x")
        self.engine.receive("c1", self._signed(payload))
        self.assertEqual(self.engine.last_reason, "version")

    def test_pair_ingest_ack_and_watch(self) -> None:
        code, reply = self._pair()
        self.assertIsNotNone(reply)
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertNotIn(code, log)
        _addr, _match, _ids, store = load_store()
        store.insert_loop(
            self.engine.conn,
            intent="fixture",
            predicate={"op": "all", "args": []},
            session_id="sess-zp10",
            name_source="mail",
        )
        ack = self._event()
        parsed = json.loads(ack.decode("utf-8"))
        self.assertEqual(parsed["payload"]["result"], "stored")
        row = self.engine.conn.execute("SELECT watch_evaluated, loop_matched FROM items").fetchone()
        self.assertEqual(row["watch_evaluated"], 1)
        self.assertEqual(row["loop_matched"], 1)

    def test_resend_after_crash_and_restart_replay(self) -> None:
        self._pair()

        def boom(name):
            if name == "after_commit":
                raise RuntimeError("between commit and ack")

        self.engine.fault = boom
        with self.assertRaises(RuntimeError):
            self._event(provider="sms-crash")
        self.engine.fault = None
        again = self._event(provider="sms-crash")
        self.assertEqual(json.loads(again.decode("utf-8"))["payload"]["result"], "duplicate")
        phone_seq = int(self.engine.peer["phone_seq"])
        self.engine.close()
        restarted = Engine(self.home, SECRET)
        restarted.clock = lambda: NOW
        self.engine = restarted
        stale = self._payload("messages.event", seq=phone_seq, kind="sms", provider_id="sms-old", revision=1, completeness="complete", received_at_ms=NOW, sender_raw="+15555550100", is_group=0, body="old")
        self.engine.receive("c1", self._signed(stale))
        self.assertEqual(self.engine.last_reason, "replay")

    def test_watch_recovery_both_faults(self) -> None:
        self._pair()

        def before_eval(name):
            if name == "before_eval":
                raise RuntimeError("before eval")

        self.engine.fault = before_eval
        with self.assertRaises(RuntimeError):
            self._event(provider="sms-eval")
        self.engine.close()
        recovered = Engine(self.home, SECRET)
        row = recovered.conn.execute("SELECT watch_evaluated FROM items").fetchone()
        self.assertEqual(row["watch_evaluated"], 1)
        recovered.close()
        self.engine = Engine(self.home, SECRET)
        self.engine.clock = lambda: NOW
        self.private, self.public = self.private, self.public

        def before_ack(name):
            if name == "before_ack":
                raise RuntimeError("before ack")

        self._pair()
        self.engine.fault = before_ack
        with self.assertRaises(RuntimeError):
            self._event(provider="sms-ack")
        rows = self.engine.conn.execute("SELECT watch_evaluated FROM items").fetchall()
        self.assertTrue(rows)
        self.assertTrue(all(row["watch_evaluated"] == 1 for row in rows))

    def test_supersede_only_after_auth(self) -> None:
        self._pair()
        self._event(provider="sms-live")
        closed = []
        self.engine.closer = closed.append
        bad_key, bad_pub = _phone_key()
        payload = self._payload("messages.event", kind="sms", provider_id="sms-bad", revision=1, completeness="complete", received_at_ms=NOW, sender_raw="+15555550100", is_group=0, body="no")
        self.engine.receive("c2", self._signed(payload, bad_key))
        self.assertEqual(self.engine.last_reason, "bad-signature")
        self.assertEqual(self.engine.current, "c1")
        self.assertEqual(closed, [])
        good = self._payload("messages.event", kind="sms", provider_id="sms-next", revision=1, completeness="complete", received_at_ms=NOW, sender_raw="+15555550100", is_group=0, body="yes")
        self.engine.receive("c2", self._signed(good))
        self.assertEqual(self.engine.current, "c2")
        self.assertEqual(closed, ["c1"])
        self.assertEqual(bad_pub[:0], "")

    def test_old_key_unknown_after_repair(self) -> None:
        self._pair()
        old_private = self.private
        self.private, self.public = _phone_key()
        self._pair(device=DEVICE, public=self.public)
        payload = self._payload("messages.event", kind="sms", provider_id="sms-oldkey", revision=1, completeness="complete", received_at_ms=NOW, sender_raw="+15555550100", is_group=0, body="old")
        self.engine.receive("c1", self._signed(payload, old_private))
        self.assertEqual(self.engine.last_reason, "unknown-key")

    def test_health_states(self) -> None:
        self.assertEqual(self.engine.link_state(), "not_paired")
        self._pair()
        self.engine.note_socket(True)
        self.engine.last_ping_answered = True
        self.assertEqual(self.engine.link_state(), "connected")
        self.assertFalse(self.engine.note_pong_miss())
        self.assertEqual(self.engine.link_state(), "not_responding")
        self.assertTrue(self.engine.note_pong_miss())
        self.assertEqual(self.engine.link_state(), "reconnecting")
        self.engine.closed_at_ms = NOW - 480000
        self.assertEqual(self.engine.link_state(), "offline")
        self.engine.tailnet = False
        self.assertEqual(self.engine.link_state(), "no_tailnet")

    def test_secret_and_read_code_not_logged(self) -> None:
        status = self.engine.local_request({"type": "status"})
        self.assertTrue(status["ok"])
        denied = self.engine.local_request({"type": "read_history"})
        self.assertEqual(denied["reason"], "unauthorized")
        self._pair()
        self.engine.socket_open = True
        self.engine.protocol["timing_ms"]["read_timeout"] = 200
        sent = {}

        def late(frame):
            sent["frame"] = frame

        self.engine.sender = late
        result = self.engine.local_request({"type": "read_code", "secret": SECRET, "provider_id": "sms-1", "kind": "sms"})
        self.assertEqual(result["reason"], "timeout")
        value = "ZP10-CODE-SENTINEL"
        payload = self._payload("code.read.result", request_id=json.loads(sent["frame"].decode("utf-8"))["payload"]["request_id"], status="ok", value=value)
        self.engine.receive("c1", self._signed(payload))
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertIn("late-result", log)
        self.assertNotIn(value, log)
        self.assertNotIn(SECRET, log)

    def test_bind_allows_only_the_tailnet_address(self) -> None:
        port = 47821
        self.assertTrue(allowed_bind("100.102.206.71", port, port))
        self.assertFalse(allowed_bind("0.0.0.0", port, port))
        self.assertFalse(allowed_bind("192.168.1.9", port, port))
        self.assertFalse(allowed_bind("100.102.206.71", 8765, 8765))

    def test_pipe_secret(self) -> None:
        name = r"\\.\pipe\ZolaPhoneTest" + str(os.getpid())
        self.engine.protocol["pipe_name"] = name
        stop = threading.Event()
        threading.Thread(target=serve_pipe, args=(self.engine, stop), daemon=True).start()
        status = _pipe(name, {"type": "status"})
        self.assertEqual(status["link_state"], "not_paired")
        denied = _pipe(name, {"type": "pairing.start"})
        self.assertEqual(denied["reason"], "unauthorized")
        with self.assertRaises(Exception):
            create_pipe(name, first=True)
        stop.set()

    def test_pipe_name_stays_held_across_client_handoff(self) -> None:
        # P11-T7-PROMOTE: force the handoff window; the pipe name must stay owned — P10-D12
        import types
        from unittest import mock

        import win32file
        from zola_phone import serve

        name = r"\\.\pipe\ZolaPhoneHandoff" + str(os.getpid())
        self.engine.protocol["pipe_name"] = name
        serving = threading.Event()
        release_worker = threading.Event()
        worker_closed = threading.Event()
        workers = []
        claims = {}
        real_request = self.engine.local_request
        real_serve = serve._serve_client

        def held_request(body):
            if not serving.is_set():
                serving.set()
                release_worker.wait(20)
            return real_request(body)

        def tracked_serve(engine, handle):
            try:
                real_serve(engine, handle)
            finally:
                if engine is self.engine:
                    worker_closed.set()

        def tracked_thread(*args, **kwargs):
            thread = threading.Thread(*args, **kwargs)
            if kwargs.get("args", (None,))[0] is self.engine:
                workers.append(thread)
            return thread

        def gated_create(pipe_name, *, first=False):
            if pipe_name == name and not first and "handoff" not in claims:
                if workers:
                    serving.wait(10)
                    claims["serving"] = _other_process_claim(pipe_name)
                    release_worker.set()
                    worker_closed.wait(10)
                claims["handoff"] = _other_process_claim(pipe_name)
            return create_pipe(pipe_name, first=first)

        shim = types.SimpleNamespace(Thread=tracked_thread, Event=threading.Event)
        first = create_pipe(name, first=True)
        stop = threading.Event()
        replies = []
        with mock.patch.object(serve, "create_pipe", gated_create), \
                mock.patch.object(serve, "_serve_client", tracked_serve), \
                mock.patch.object(serve, "threading", shim), \
                mock.patch.object(self.engine, "local_request", held_request):
            server = threading.Thread(target=serve_pipe, args=(self.engine, stop, first), daemon=True)
            server.start()
            client = threading.Thread(
                target=lambda: replies.append(pipe_request(name, {"type": "status"})), daemon=True
            )
            client.start()
            try:
                self.assertTrue(serving.wait(20))
                if "serving" not in claims:
                    claims["serving"] = _other_process_claim(name)
                release_worker.set()
                client.join(20)
                self.assertTrue(worker_closed.wait(10))
                claims["after"] = _other_process_claim(name)
            finally:
                release_worker.set()
                stop.set()
                try:
                    pipe_request(name, {"type": "status"})
                except Exception:
                    pass
                server.join(5)
                for worker in workers:
                    worker.join(5)
        self.assertEqual(replies[0]["link_state"], "not_paired")
        for stage in ("handoff", "serving", "after"):
            self.assertTrue(claims[stage].startswith("refused"), "%s: %s" % (stage, claims[stage]))

        self.assertFalse(server.is_alive())
        self.assertFalse(any(worker.is_alive() for worker in workers))
        squatter = create_pipe(name, first=True)
        startup = []

        def start_over_squatter():
            try:
                serve_pipe(self.engine, threading.Event())
            except Exception as exc:
                startup.append(exc)

        try:
            starter = threading.Thread(target=start_over_squatter, daemon=True)
            starter.start()
            starter.join(5)
            self.assertEqual(len(startup), 1)
        finally:
            win32file.CloseHandle(squatter)

    def test_isolation_on_the_real_startup_path(self) -> None:
        env = os.environ.copy()
        env.pop("ZOLA_PHONE_ISOLATION_PROBE", None)
        env["HERMES_HOME"] = str(self.home)
        env["PYTHONPATH"] = str(PLUGINS)
        env["ZOLA_PHONE_LAUNCH_SECRET"] = "isolation-secret"
        # PROC1-GATE: 8765 is refused by allowed_bind (explicit `int(port) == 8765` → False),
        # so listen_forever never calls websockets.serve — no Tailscale TCP listener.
        env["ZOLA_PHONE_LISTEN_PORT"] = "8765"
        self.assertFalse(allowed_bind("100.64.0.1", 8765, 8765))
        self.assertEqual(bind_action("", "100.64.0.1", 8765, 8765), "refuse")
        proc = subprocess.Popen(
            [str(PYTHON), "-m", "zola_phone"],
            cwd=str(PLUGINS),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            log = self.home / "logs" / "zola_phone.log"
            deadline = time.time() + 20
            text = ""
            while time.time() < deadline:
                if log.exists():
                    text = log.read_text(encoding="utf-8")
                    if "zola_phone.start" in text:
                        break
                if proc.poll() is not None:
                    break
                time.sleep(0.1)
            self.assertIn("zola_phone.start", text)
            self.assertIn("forbidden=-", text)
            for name in ("gmail", "read_common", "loops", "taint", "turn_context", "recorded_results"):
                self.assertNotIn(name, text.split("forbidden=", 1)[-1])
            self.assertNotIn("isolation-secret", text)
            self.assertIsNone(proc.poll())
            # Give listen_forever at least one refuse loop, then prove no TCP listener.
            time.sleep(0.5)
            listening = _listening_tcp_for_tree(proc.pid)
            self.assertNotEqual(listening, ["netstat-unavailable"], "netstat must be available")
            self.assertEqual(
                listening,
                [],
                "expected no TCP listener while ZOLA_PHONE_LISTEN_PORT=8765 (allowed_bind refuse)",
            )
        finally:
            proc.kill()
            proc.wait(timeout=10)

    def test_listening_helper_finds_launcher_child_listener(self) -> None:
        """Control: venv python.exe launches a child that binds; helper must see the child socket."""
        script = (
            "import socket,sys,time\n"
            "s=socket.socket(); s.bind(('127.0.0.1',0)); s.listen(1)\n"
            "print(s.getsockname()[1], flush=True)\n"
            "time.sleep(30)\n"
        )
        proc = subprocess.Popen(
            [str(PYTHON), "-c", script],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            line = proc.stdout.readline().strip()
            self.assertTrue(line.isdigit(), line)
            port = int(line)
            deadline = time.time() + 5
            found: list[str] = []
            while time.time() < deadline:
                found = _listening_tcp_for_tree(proc.pid)
                self.assertNotEqual(found, ["netstat-unavailable"], "netstat must be available")
                if any(f.endswith(":" + str(port)) or f.endswith(":%d" % port) for f in found):
                    break
                time.sleep(0.1)
            self.assertTrue(
                any(f.endswith(":" + str(port)) or f.endswith(":%d" % port) for f in found),
                "helper must find LISTENING on 127.0.0.1:%s via launcher child; got %r" % (port, found),
            )
        finally:
            proc.kill()
            proc.wait(timeout=10)

    def test_f7_lan_address_is_not_a_tailnet(self) -> None:
        port = 47821
        self.assertFalse(allowed_bind("192.168.1.9", port, port))
        self.assertFalse(allowed_bind("0.0.0.0", port, port))
        self.assertFalse(allowed_bind("", port, port))
        self.assertFalse(allowed_bind("not-an-ip", port, port))

    def test_f6_missing_revision_stores_nothing(self) -> None:
        self._pair()
        payload = self._payload(
            "messages.event",
            provider_id="sms-missing",
            kind="sms",
            completeness="complete",
            received_at_ms=NOW,
            sender_raw="+15555550100",
            is_group=0,
            body="x",
        )
        payload.pop("revision", None)
        ack = self.engine.receive("c1", self._signed(payload))
        parsed = json.loads(ack.decode("utf-8"))["payload"]
        self.assertEqual(parsed["reason"], "bad_revision")
        count = self.engine.conn.execute("SELECT COUNT(*) AS n FROM items").fetchone()["n"]
        self.assertEqual(count, 0)

    def test_f1_two_missed_pongs_close(self) -> None:
        self._pair()
        self.engine.socket_open = True
        self.engine.current = "c1"
        self.engine.last_frame_ms = NOW
        self.engine.next_ping_ms = NOW
        clock = {"now": NOW}
        self.engine.clock = lambda: clock["now"]
        self.assertEqual(self.engine.keepalive_step(), "ping")
        clock["now"] += 15000
        self.assertEqual(self.engine.keepalive_step(), "miss")
        self.assertEqual(self.engine.link_state(), "not_responding")
        self.assertTrue(self.engine.socket_open)
        self.engine.next_ping_ms = clock["now"]
        self.assertEqual(self.engine.keepalive_step(), "ping")
        clock["now"] += 15000
        self.assertEqual(self.engine.keepalive_step(), "close")
        self.assertFalse(self.engine.socket_open)
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertIn("pong-missed", log)
        self.assertIn("who=pc", log)

    def test_f1_pong_restores_and_read_timeout_pings(self) -> None:
        self._pair()
        self.engine.socket_open = True
        self.engine.current = "c1"
        clock = {"now": NOW}
        self.engine.clock = lambda: clock["now"]
        self.engine.last_frame_ms = NOW
        self.engine.next_ping_ms = NOW
        self.assertEqual(self.engine.keepalive_step(), "ping")
        clock["now"] += 15000
        self.assertEqual(self.engine.keepalive_step(), "miss")
        pong = self._payload("keepalive.pong")
        self.engine.receive("c1", self._signed(pong))
        self.assertEqual(self.engine.link_state(), "connected")
        self.engine.next_ping_ms = clock["now"] + 240000
        self.engine.last_frame_ms = clock["now"]
        self.engine.awaiting_pong = False
        clock["now"] += 15000
        self.assertEqual(self.engine.keepalive_step(), "wait")
        clock["now"] += 240000 - 15000
        self.assertEqual(self.engine.keepalive_step(), "ping")

    def test_f12_idle_link_pings_every_four_minutes(self) -> None:
        self._pair()
        self.engine.socket_open = True
        self.engine.current = "c1"
        clock = {"now": NOW}
        self.engine.clock = lambda: clock["now"]
        self.engine.last_frame_ms = NOW
        self.engine.next_ping_ms = NOW + 240000
        self.engine.awaiting_pong = False
        pings = []
        end = NOW + 20 * 60 * 1000
        while clock["now"] <= end:
            if self.engine.keepalive_step() == "ping":
                pings.append(clock["now"])
                self.engine.receive(
                    "c1",
                    self._signed(self._payload("keepalive.pong", sent_at_ms=clock["now"])),
                )
            clock["now"] += 1000
        self.assertEqual(pings, [NOW + 240000 * i for i in range(1, 6)])

        clock["now"] = NOW
        self.engine.socket_open = True
        self.engine.current = "c1"
        self.engine.next_ping_ms = NOW + 240000
        self.engine.awaiting_pong = False
        self.engine.misses = 0
        self.engine.last_ping_answered = True
        self.engine.protocol["timing_ms"]["read_timeout"] = 30
        self.engine.sender = lambda _frame: None
        timed = self.engine.local_request({"type": "read_history", "secret": SECRET, "request_id": "f12-read"})
        self.assertEqual(timed["reason"], "timeout")
        self.assertEqual(self.engine.keepalive_step(), "ping")
        self.assertEqual(self.engine.keepalive_step(), "wait")
        clock["now"] += 15000
        self.assertEqual(self.engine.keepalive_step(), "miss")
        self.assertEqual(self.engine.link_state(), "not_responding")
        self.assertTrue(self.engine.socket_open)
        self.engine.next_ping_ms = clock["now"]
        self.assertEqual(self.engine.keepalive_step(), "ping")
        clock["now"] += 15000
        self.assertEqual(self.engine.keepalive_step(), "close")
        self.assertFalse(self.engine.socket_open)

    def test_f2_stranger_receives_nothing(self) -> None:
        from zola_phone.serve import adopt_after_frame

        self._pair()
        seen = []

        def record(frame: bytes) -> None:
            seen.append(frame)

        self.engine.socket_open = True
        self.engine.current = "c1"
        self.engine.sender = record
        self.engine._sender_conn = "c1"
        stranger = []
        self.engine.last_reason = "malformed"
        self.assertFalse(adopt_after_frame(self.engine, "c2", stranger.append, b"no"))
        self.assertEqual(stranger, [])
        self.assertIs(self.engine.sender, record)
        self.engine.protocol["timing_ms"]["read_timeout"] = 200
        result = self.engine.local_request({"type": "read_history", "secret": SECRET, "request_id": "r-f2"})
        self.assertEqual(result["reason"], "timeout")
        self.assertEqual(len(seen), 1)
        self.assertEqual(stranger, [])

    def test_f2_frames_do_not_interleave(self) -> None:
        import asyncio
        from zola_phone.serve import FrameWriter

        async def run() -> None:
            busy = {"n": 0, "bad": False}
            sent = []

            async def send(frame: bytes) -> None:
                if busy["n"]:
                    busy["bad"] = True
                busy["n"] += 1
                await asyncio.sleep(0.02)
                busy["n"] -= 1
                sent.append(frame)

            writer = FrameWriter(send, asyncio.get_running_loop())
            writer.submit(b"a")
            writer.submit(b"b")
            await asyncio.sleep(0.1)
            writer.close()
            await writer._task
            self.assertFalse(busy["bad"])
            self.assertEqual(sent, [b"a", b"b"])

        asyncio.run(run())

    def test_f3_concurrent_relays_use_distinct_seqs(self) -> None:
        import queue

        self._pair()
        self.engine.socket_open = True
        self.engine.current = "c1"
        self.engine.protocol["timing_ms"]["read_timeout"] = 5000
        seqs = []
        pending = queue.Queue()

        def sender(frame: bytes) -> None:
            payload = json.loads(frame.decode("utf-8"))["payload"]
            seqs.append(payload["seq"])
            pending.put(payload["request_id"])

        self.engine.sender = sender
        phone = {"n": int(self.engine.peer["phone_seq"])}

        def complete() -> None:
            while True:
                request_id = pending.get()
                if request_id is None:
                    return
                phone["n"] += 1
                payload = {
                    "type": "history.read.result",
                    "device_id": DEVICE,
                    "seq": phone["n"],
                    "sent_at_ms": NOW,
                    "contract_version": int(self.engine.protocol["contract_version"]),
                    "request_id": request_id,
                    "status": "ok",
                    "items": [],
                }
                self.engine.receive("c1", self._signed(payload))

        threading.Thread(target=complete, daemon=True).start()
        results = []

        def relay(index: int) -> None:
            results.append(self.engine.local_request({"type": "read_history", "secret": SECRET, "request_id": f"r{index}"}))

        threads = [threading.Thread(target=relay, args=(index,)) for index in range(50)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=8)
        pending.put(None)
        self.assertEqual(len(results), 50)
        self.assertTrue(all(item.get("ok") for item in results))
        self.assertEqual(seqs, sorted(seqs))
        self.assertEqual(len(set(seqs)), 50)

    def test_f4_status_answers_while_a_read_waits(self) -> None:
        self._pair()
        self.engine.socket_open = True
        self.engine.current = "c1"
        self.engine.sender = lambda _frame: None
        self.engine.protocol["timing_ms"]["read_timeout"] = 3000
        name = r"\\.\pipe\ZolaPhoneStat" + str(os.getpid())
        self.engine.protocol["pipe_name"] = name
        stop = threading.Event()
        threading.Thread(target=serve_pipe, args=(self.engine, stop), daemon=True).start()
        threading.Thread(
            target=lambda: _pipe(name, {"type": "read_history", "secret": SECRET}),
            daemon=True,
        ).start()
        time.sleep(0.3)
        started = time.time()
        status = _pipe(name, {"type": "status"})
        self.assertLess(time.time() - started, 1)
        self.assertEqual(status["link_state"], "connected")
        stop.set()

    def test_f4_long_history_line_arrives_whole(self) -> None:
        import win32file
        import win32pipe

        name = r"\\.\pipe\ZolaPhoneLong" + str(os.getpid())
        body = "Z" * 64000

        def server() -> None:
            handle = create_pipe(name, first=True)
            win32pipe.ConnectNamedPipe(handle, None)
            from zola_phone.serve import read_pipe_line

            read_pipe_line(handle)
            win32file.WriteFile(handle, (json.dumps({"text": body}) + "\n").encode("utf-8"))
            win32file.CloseHandle(handle)

        threading.Thread(target=server, daemon=True).start()
        got = _pipe(name, {"type": "status"})
        self.assertEqual(got["text"], body)

    def test_f6_fields_and_notification_ack(self) -> None:
        self._pair()
        missing_time = self._payload(
            "messages.event",
            provider_id="sms-time",
            kind="sms",
            revision=1,
            completeness="complete",
            sender_raw="+15555550100",
            is_group=0,
            body="x",
        )
        missing_time.pop("received_at_ms", None)
        ack = json.loads(self.engine.receive("c1", self._signed(missing_time)).decode("utf-8"))["payload"]
        self.assertEqual(ack["reason"], "bad_time")
        bad_complete = self._payload(
            "messages.event",
            provider_id="sms-comp",
            kind="sms",
            revision=1,
            completeness="incomplete",
            received_at_ms=NOW,
            sender_raw="+15555550100",
            is_group=0,
            body="x",
        )
        ack = json.loads(self.engine.receive("c1", self._signed(bad_complete)).decode("utf-8"))["payload"]
        self.assertEqual(ack["reason"], "bad_completeness")
        attached = self._payload(
            "messages.event",
            provider_id="sms-file",
            kind="sms",
            revision=1,
            completeness="complete",
            received_at_ms=NOW,
            sender_raw="+15555550100",
            is_group=0,
            body="x",
            attachment_has=1,
            attachment_count=2,
            attachment_kind="image",
        )
        self.engine.receive("c1", self._signed(attached))
        row = self.engine.conn.execute(
            "SELECT attachment_has, attachment_count, attachment_kind FROM items"
        ).fetchone()
        self.assertEqual(tuple(row), (1, 2, "image"))
        note = self._payload(
            "notifications.event",
            package="com.zp10.app",
            notification_key="n1",
            newest_message_timestamp="1000",
            revision=1,
            completeness="complete",
            posted_at_ms=NOW,
            text="ZP10",
            is_group=0,
        )
        ack = json.loads(self.engine.receive("c1", self._signed(note)).decode("utf-8"))["payload"]
        self.assertEqual(ack["type"], "notifications.ack")
        self.assertEqual(ack["package"], "com.zp10.app")
        self.assertEqual(ack["notification_key"], "n1")
        self.assertEqual(ack["newest_message_timestamp"], "1000")

    def test_f7_address_change_rebinds(self) -> None:
        self.assertEqual(bind_action("", "100.64.0.1", 47821, 47821), "rebind")
        self.assertEqual(bind_action("100.64.0.1", "100.64.0.1", 47821, 47821), "keep")
        self.assertEqual(bind_action("100.64.0.1", "100.64.0.2", 47821, 47821), "rebind")
        self.assertEqual(bind_action("100.64.0.1", "10.0.0.8", 47821, 47821), "refuse")
        self.assertEqual(bind_action("100.64.0.1", "", 47821, 47821), "refuse")

    def test_f5_secret_is_removed_before_tools(self) -> None:
        import importlib.util

        path = PLUGINS / "zola_workspace" / "launch_secret.py"
        spec = importlib.util.spec_from_file_location("launch_secret_phase5", path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        os.environ[module.SECRET_ENV] = "sentinel-secret-value"
        self.addCleanup(lambda: os.environ.pop(module.SECRET_ENV, None))
        self.assertEqual(module.take(), "sentinel-secret-value")
        self.assertNotIn(module.SECRET_ENV, os.environ)
        done = subprocess.run(
            [str(PYTHON), "-c", "import os; print(os.environ.get('ZOLA_PHONE_LAUNCH_SECRET',''))"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(done.stdout.strip(), "")
        register = (PLUGINS / "zola_workspace" / "__init__.py").read_text(encoding="utf-8")
        self.assertLess(register.find("launch_secret.take()"), register.find("ctx.register_tool"))
        self.assertNotIn("sentinel-secret-value", (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8"))

    def test_f9_vectors_results_and_local_reasons(self) -> None:
        root = PLUGINS / "zola_workspace" / "contracts"
        protocol = wire.load_protocol()
        keys = json.loads((root / "phone_test_keys.json").read_text(encoding="utf-8"))
        vectors = json.loads((root / "phone_vectors.json").read_text(encoding="utf-8"))
        for case in vectors["cases"]:
            self.assertEqual(wire.decide_case(case, protocol, keys, vectors), case["expect"], case["name"])
        denied = self.engine.local_request({"type": "read_code"})
        self.assertEqual(denied["reason"], "unauthorized")
        self._pair()
        unavailable = self.engine.local_request({"type": "read_code", "secret": SECRET})
        self.assertEqual(unavailable["reason"], "no_connection")
        self.engine.socket_open = True
        self.engine.sender = lambda _frame: None
        self.engine.peer["device_id"] = ""
        not_paired = self.engine.local_request({"type": "diagnostic_read", "secret": SECRET})
        self.assertEqual(not_paired["reason"], "not_paired")
        self.engine.peer["device_id"] = DEVICE
        self.engine.protocol["timing_ms"]["read_timeout"] = 200
        timed = self.engine.local_request({"type": "read_notifications", "secret": SECRET, "request_id": "late-1"})
        self.assertEqual(timed["reason"], "timeout")
        payload = self._payload("code.read.result", request_id="late-1", status="ok", value="ZP10-CODE-SENTINEL")
        self.engine.receive("c1", self._signed(payload))
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertIn("late-result", log)
        self.assertNotIn("ZP10-CODE-SENTINEL", log)

    def test_f9_ack_words_and_source_scan(self) -> None:
        self._pair()
        _addr, _match, _ids, store = load_store()
        first = self._event(provider="sms-word", revision=1)
        self.assertEqual(json.loads(first.decode("utf-8"))["payload"]["result"], "stored")
        again = self._event(provider="sms-word", revision=1)
        self.assertEqual(json.loads(again.decode("utf-8"))["payload"]["result"], "duplicate")
        higher = self._event(provider="sms-word", revision=2)
        self.assertEqual(json.loads(higher.decode("utf-8"))["payload"]["result"], "updated")
        lower = self._event(provider="sms-word", revision=1)
        self.assertEqual(json.loads(lower.decode("utf-8"))["payload"]["result"], "duplicate")
        identity = store._phone_identity(
            kind="sms",
            device_id=DEVICE,
            provider_id="sms-tomb",
            package="",
            notification_key="",
            newest_message_timestamp="",
        )
        store.record_phone_tombstone(self.engine.conn, identity)
        buried = self._event(provider="sms-tomb", revision=1)
        self.assertEqual(json.loads(buried.decode("utf-8"))["payload"]["result"], "suppressed")
        hits = []
        for path in PLUGINS.rglob("*"):
            if not path.is_file() or path.suffix not in {".py", ".cs"}:
                continue
            if "tests" in path.parts or path.name == "phone_test_keys.json":
                continue
            if "phone_test_keys.json" in path.read_text(encoding="utf-8", errors="ignore"):
                hits.append(str(path))
        self.assertEqual(hits, [])
        done = subprocess.run(
            [str(PYTHON), "-m", "zola_phone.tools.fake_phone", "--help"],
            cwd=str(PLUGINS),
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        for word in ("text", "notification", "ping", "read", "bad", "second", "half-open", "oversize", "separator"):
            self.assertIn(word, done.stdout)

    def test_f9_five_wrong_codes_invalidate_and_an_expired_code_is_refused(self) -> None:
        started = self.engine.local_request({"type": "pairing.start", "secret": SECRET})
        code = started["code"]
        opened = self._payload("phone_open", public_pem=self.public, device_id=DEVICE)
        for _ in range(5):
            wrong = wire.encode_frame(
                "pairing", opened, wire.pairing_mac("00000000", opened), self.engine.protocol
            )
            self.assertIsNone(self.engine.receive("c1", wrong))
            self.assertEqual(self.engine.last_reason, "bad-signature")
        self.assertTrue(self.engine.code_dead)
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertIn("invalidated", log)
        still = wire.encode_frame("pairing", opened, wire.pairing_mac(code, opened), self.engine.protocol)
        self.assertIsNone(self.engine.receive("c1", still))
        self.assertFalse(self.engine.peer.get("device_id"))

        self.engine.clock = lambda: NOW
        again = self.engine.local_request({"type": "pairing.start", "secret": SECRET})
        self.assertTrue(again["ok"])
        self.engine.code_expires = NOW - 1
        fresh = self._payload("phone_open", public_pem=self.public, device_id=DEVICE)
        expired = wire.encode_frame(
            "pairing", fresh, wire.pairing_mac(again["code"], fresh), self.engine.protocol
        )
        self.assertIsNone(self.engine.receive("c1", expired))
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertIn("pairing-expired", log)
        self.assertFalse(self.engine.peer.get("device_id"))

    def test_pairing_steps_are_logged_and_drops_say_why(self) -> None:
        started = self.engine.local_request({"type": "pairing.start", "secret": SECRET})
        code = started["code"]
        missing = self._payload("phone_open", device_id=DEVICE)
        dropped = wire.encode_frame(
            "pairing", missing, wire.pairing_mac(code, missing), self.engine.protocol
        )
        self.assertIsNone(self.engine.receive("c1", dropped))
        opened = self._payload("phone_open", public_pem=self.public, device_id=DEVICE)
        bind = self.engine.receive(
            "c1",
            wire.encode_frame("pairing", opened, wire.pairing_mac(code, opened), self.engine.protocol),
        )
        self.assertEqual(json.loads(bind.decode("utf-8"))["payload"]["type"], "pc_bind")
        surprise = self._payload("phone_surprise", device_id=DEVICE)
        self.assertIsNone(
            self.engine.receive(
                "c1",
                wire.encode_frame(
                    "pairing", surprise, wire.pairing_mac(code, surprise), self.engine.protocol
                ),
            )
        )
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertIn("reason=missing result=dropped step=phone_open", log)
        self.assertIn("result=sent step=pc_bind", log)
        self.assertIn("reason=unexpected result=dropped step=phone_surprise", log)
        self.assertNotIn("BEGIN PUBLIC KEY", log)
        self.assertNotIn(code, log)

    def test_f4_second_process_refuses_the_pipe_and_mutex(self) -> None:
        env = os.environ.copy()
        env["HERMES_HOME"] = str(self.home)
        env["PYTHONPATH"] = str(PLUGINS)
        env["ZOLA_PHONE_LAUNCH_SECRET"] = "second-secret"
        # PROC1-GATE: 8765 is refused by allowed_bind (explicit `int(port) == 8765` → False),
        # so listen_forever never calls websockets.serve — no Tailscale TCP listener.
        env["ZOLA_PHONE_LISTEN_PORT"] = "8765"
        self.assertFalse(allowed_bind("100.64.0.1", 8765, 8765))
        self.assertEqual(bind_action("", "100.64.0.1", 8765, 8765), "refuse")
        first = subprocess.Popen(
            [str(PYTHON), "-m", "zola_phone"],
            cwd=str(PLUGINS),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            log = self.home / "logs" / "zola_phone.log"
            deadline = time.time() + 20
            while time.time() < deadline and first.poll() is None:
                if log.exists() and "zola_phone.start" in log.read_text(encoding="utf-8"):
                    break
                time.sleep(0.1)
            self.assertIsNone(first.poll())
            time.sleep(0.5)
            listening = _listening_tcp_for_tree(first.pid)
            self.assertNotEqual(listening, ["netstat-unavailable"], "netstat must be available")
            self.assertEqual(
                listening,
                [],
                "expected no TCP listener while ZOLA_PHONE_LISTEN_PORT=8765 (allowed_bind refuse)",
            )
            second = subprocess.run(
                [str(PYTHON), "-m", "zola_phone"],
                cwd=str(PLUGINS),
                env=env,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(second.returncode, 2, second.stderr)
            self.assertIsNone(first.poll(), "first process must still hold mutex/pipe after refuse-port loop")
            with self.assertRaises(Exception):
                create_pipe(r"\\.\pipe\ZolaPhone", first=True)
        finally:
            first.kill()
            first.wait(timeout=10)
            time.sleep(0.4)

    def test_v3_pc_identity_survives_key_rotation(self) -> None:
        from zola_phone import keys

        first = self.engine.pc_id
        rotated = keys.rotate_key(self.engine.key_dir)
        self.assertEqual(rotated["pc_id"], first)
        self.assertNotEqual(rotated["public_pem"], self.engine._public)
        other = keys.load_or_create(self.home / "other-phone")
        self.assertEqual(len(other["pc_id"]), 32)
        self.assertNotEqual(other["pc_id"], first)

    def test_v3_deleted_notice_is_logged_and_not_stored(self) -> None:
        self._pair()
        first_payload = self._payload(
            "messages.deleted", provider_id="sms-del", kind="sms", revision=1, outcome="deleted",
        )
        first = json.loads(self.engine.receive("c1", self._signed(first_payload)).decode("utf-8"))["payload"]
        self.assertEqual(first["result"], "suppressed")
        second_payload = self._payload(
            "messages.deleted", provider_id="sms-del", kind="sms", revision=1, outcome="deleted",
        )
        second = json.loads(self.engine.receive("c1", self._signed(second_payload)).decode("utf-8"))["payload"]
        self.assertEqual(second["result"], "duplicate")
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertIn("zola_phone.deleted", log)
        self.assertNotIn("sms-del", log)

    def test_v3_hello_health_and_accept_delay_are_counts(self) -> None:
        self._pair()
        hello = self._payload(
            "hello",
            app_version="1.0.0",
            capabilities=["receive_messages", "read_history"],
            cursors={"sms": 1},
            pending_incomplete=2,
            notification_queue_depth=0,
        )
        self.assertIsNone(self.engine.receive("c1", self._signed(hello)))
        health = self._payload(
            "device.health",
            service_state="connected",
            pending_incomplete=1,
            exhausted=0,
            unacked=0,
            rejected=0,
            restored=0,
            suspected_restored=3,
            deleted=0,
            provider_reset=0,
        )
        self.assertIsNone(self.engine.receive("c1", self._signed(health)))
        event = self._event(provider="sms-delay", revision=1)
        self.assertEqual(json.loads(event.decode("utf-8"))["payload"]["result"], "stored")
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertIn("zola_phone.hello", log)
        self.assertIn("pending_incomplete=2", log)
        self.assertIn("capabilities=2", log)
        self.assertIn("zola_phone.health", log)
        self.assertIn("suspected_restored=3", log)
        self.assertIn("delay_ms=", log)

    def test_v3_history_result_is_capped(self) -> None:
        self._pair()
        self.engine.socket_open = True
        self.engine.current = "c1"
        self.engine.sender = lambda _frame: None
        items = [{"body": "x" * 10, "provider_id": str(index)} for index in range(60)]
        payload = self._payload("history.read.result", request_id="cap-1", status="ok", items=items)
        self.engine.pending_events["cap-1"] = threading.Event()
        self.engine.receive("c1", self._signed(payload))
        capped = self.engine.pending_results["cap-1"]["items"]
        self.assertEqual(len(capped), 50)
        self.assertTrue(self.engine.pending_results["cap-1"]["capped"])
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertIn("zola_phone.history", log)
        self.assertIn("kept=50", log)

    def test_history_keeps_the_phone_count_limit_capped_flag(self) -> None:
        # The phone already returns at most 50. A count-limit cut arrives as 50 items with capped=1.
        self._pair()
        self.engine.socket_open = True
        self.engine.current = "c1"
        self.engine.sender = lambda _frame: None
        items = [{"body": "x" * 10, "provider_id": str(index)} for index in range(50)]
        payload = self._payload(
            "history.read.result",
            request_id="cap-phone-1",
            status="ok",
            items=items,
            capped=1,
            read_restricted_messages="ignore",
        )
        self.engine.pending_events["cap-phone-1"] = threading.Event()
        self.engine.receive("c1", self._signed(payload))
        result = self.engine.pending_results["cap-phone-1"]
        self.assertEqual(len(result["items"]), 50)
        self.assertTrue(result["capped"])
        self.assertEqual(result["read_restricted_messages"], "ignore")

    def test_diagnostic_result_keeps_counts_only(self) -> None:
        self._pair()
        self.engine.socket_open = True
        self.engine.current = "c1"
        self.engine.sender = lambda _frame: None
        payload = self._payload(
            "diagnostic_read.result",
            request_id="diag-1",
            status="ok",
            pending_incomplete=4,
            exhausted=1,
            unacked=2,
            restored=0,
            suspected_restored=0,
            deleted=0,
            provider_reset=0,
            rows_since_baseline=9,
            rejected=3,
            cursor_lag=5,
            items=[{"body": "nope"}],
        )
        self.engine.pending_events["diag-1"] = threading.Event()
        self.engine.receive("c1", self._signed(payload))
        result = self.engine.pending_results["diag-1"]
        self.assertEqual(result["pending_incomplete"], 4)
        self.assertEqual(result["rejected"], 3)
        self.assertEqual(result["cursor_lag"], 5)
        self.assertEqual(result["rows_since_baseline"], 9)
        self.assertNotIn("items", result)
        self.assertNotIn("nope", json.dumps(result))

    def test_deleted_seen_is_bounded(self) -> None:
        self._pair()
        limit = int(self.engine.protocol["deleted_seen_limit"])
        first = None
        for index in range(limit + 1):
            payload = self._payload(
                "messages.deleted",
                provider_id=str(index),
                kind="sms",
                revision=1,
                outcome="deleted",
            )
            ack = json.loads(self.engine.receive("c1", self._signed(payload)).decode("utf-8"))
            self.assertEqual(ack["payload"]["result"], "suppressed")
            if index == 0:
                first = ack["payload"]["provider_id"]
        seen = self.engine.peer["deleted_seen"]
        self.assertEqual(len(seen), limit)
        again = self._payload("messages.deleted", provider_id=str(first), kind="sms", revision=1, outcome="deleted")
        repeat = json.loads(self.engine.receive("c1", self._signed(again)).decode("utf-8"))
        self.assertEqual(repeat["payload"]["result"], "suppressed")

    def test_digit_key_vectors_match_the_contract(self) -> None:
        import importlib.util
        import sys

        sys.path.insert(0, str(PLUGINS / "zola_workspace"))
        path = PLUGINS / "zola_workspace" / "phone_ids.py"
        spec = importlib.util.spec_from_file_location("phone_ids_phase5", path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        for case in self.engine.protocol["digit_key_vectors"]:
            kind, canonical = module.normalize(case["raw"])
            if case["e164"] is None:
                self.assertNotEqual(kind, "e164")
            else:
                self.assertEqual(kind, "e164")
                self.assertEqual(canonical, case["e164"])

    def test_code_read_result_passes_value_kind_and_reason(self) -> None:
        self._pair()
        self.engine.socket_open = True
        self.engine.protocol["timing_ms"]["read_timeout"] = 2000
        value = "ZP10-CODE-SENTINEL"

        def answer(frame: bytes) -> None:
            request_id = json.loads(frame.decode("utf-8"))["payload"]["request_id"]
            payload = self._payload(
                "code.read.result",
                request_id=request_id,
                status="ok",
                value=value,
                value_kind="otp",
                reason="masked",
            )
            self.engine.receive("c1", self._signed(payload))

        self.engine.sender = answer
        result = self.engine.local_request(
            {"type": "read_code", "secret": SECRET, "provider_id": "sms-1", "kind": "sms"}
        )
        self.assertEqual(result.get("value_kind"), "otp")
        self.assertEqual(result.get("reason"), "masked")
        self.assertEqual(result.get("value"), value)
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertNotIn(value, log)

    def test_production_entry_does_not_read_scratch_pipe_or_mutex_env(self) -> None:
        # P10-NOTIFY: production stays on contract pipe_name and Local\ZolaPhone — G-SCOPE (e)
        main = (PLUGINS / "zola_phone" / "__main__.py").read_text(encoding="utf-8")
        self.assertNotIn("ZOLA_PHONE_PIPE", main)
        self.assertNotIn("ZOLA_PHONE_MUTEX", main)
        root = PLUGINS.parent
        phone_process = (root / "windows-client" / "Zola.Client" / "PhoneProcess.cs").read_text(
            encoding="utf-8"
        )
        app = (root / "windows-client" / "Zola.Client" / "App.xaml.cs").read_text(encoding="utf-8")
        self.assertNotIn("ZOLA_PHONE_PIPE", phone_process)
        self.assertNotIn("ZOLA_PHONE_MUTEX", phone_process)
        self.assertNotIn("ZOLA_PHONE_PIPE", app)
        self.assertNotIn("ZOLA_PHONE_MUTEX", app)

    def test_debug_and_release_never_treat_shell_as_plain(self) -> None:
        # P10-NOTIFY: com.android.shell is plain only in bench/n9 source sets
        root = PLUGINS.parent / "android-companion" / "app" / "src"
        for variant in ("debug", "release"):
            plain = (root / variant / "kotlin" / "com" / "beebo" / "zola" / "companion" / "NoticePlain.kt").read_text(
                encoding="utf-8"
            )
            auto = (
                root / variant / "kotlin" / "com" / "beebo" / "zola" / "companion" / "NoticeAutoAllowlist.kt"
            ).read_text(encoding="utf-8")
            self.assertNotIn("com.android.shell", plain)
            self.assertIn("emptySet()", auto)
            self.assertNotIn("setOf(SHELL)", auto)
        for variant in ("bench", "n9"):
            plain = (root / variant / "kotlin" / "com" / "beebo" / "zola" / "companion" / "NoticePlain.kt").read_text(
                encoding="utf-8"
            )
            auto = (
                root / variant / "kotlin" / "com" / "beebo" / "zola" / "companion" / "NoticeAutoAllowlist.kt"
            ).read_text(encoding="utf-8")
            self.assertIn("NoticeAutoAllowlist.SHELL", plain)
            self.assertIn("setOf(SHELL)", auto)

    def test_event_required_fields_are_in_the_contract(self) -> None:
        required = self.engine.protocol["event_required"]
        fields = self.engine.protocol["message_types"]["messages.event"]["fields"]
        for name in required:
            self.assertIn(name, fields)
        self.assertIn("selector", self.engine.protocol["message_types"]["history.read.request"]["fields"])
        self.assertIn("capped", self.engine.protocol["message_types"]["history.read.result"]["fields"])
        self.assertEqual(
            ["request_id", "status", "value", "value_kind", "reason"],
            self.engine.protocol["message_types"]["code.read.result"]["fields"],
        )

    def test_v4_health_counts_and_notification_read_is_capped_not_stored(self) -> None:
        self._pair()
        before = self.engine.status()
        self.assertEqual(before["listener_permission"], 1)
        self.assertEqual(before["listener_bound"], 1)
        self.assertEqual(before["allowlist_count"], 0)
        health = self._payload(
            "device.health",
            service_state="connected",
            pending_incomplete=0,
            exhausted=0,
            unacked=0,
            rejected=0,
            restored=0,
            suspected_restored=0,
            deleted=0,
            provider_reset=0,
            listener_permission=0,
            listener_bound=0,
            allowlist_packages=["com.secret.pkg"],
            notification_queue_depth=3,
            notification_queue_drops=1,
            notification_age_drops=2,
            notification_filtered=4,
            allowlist_removed=5,
            notification_rejected=6,
            listener_gap_count=7,
        )
        self.assertIsNone(self.engine.receive("c1", self._signed(health)))
        status = self.engine.status()
        self.assertEqual(status["listener_permission"], 0)
        self.assertEqual(status["listener_bound"], 0)
        self.assertEqual(status["allowlist_count"], 1)
        self.assertEqual(status["allowlist_packages"], ["com.secret.pkg"])
        self.assertEqual(status["notification_queue_depth"], 3)
        self.assertEqual(status["notification_queue_drops"], 1)
        self.assertEqual(status["listener_gap_count"], 7)
        self.assertEqual(status["read_restricted_messages"], "")
        hidden = self._payload(
            "device.health",
            service_state="connected",
            pending_incomplete=0,
            exhausted=0,
            unacked=0,
            rejected=0,
            restored=0,
            suspected_restored=0,
            deleted=0,
            provider_reset=0,
            read_restricted_messages="ignore",
        )
        self.assertIsNone(self.engine.receive("c1", self._signed(hidden)))
        status = self.engine.status()
        self.assertEqual(status["read_restricted_messages"], "ignore")
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertIn("read_restricted_messages=ignore", log)
        self.assertIn("allowlist_count=1", log)
        self.assertIn("listener_permission=0", log)
        self.assertNotIn("com.secret.pkg", log)
        self.engine.socket_open = True
        self.engine.current = "c1"
        self.engine.sender = lambda _frame: None
        sentinel = "ZP10-READ-SENTINEL"
        items = [{"text": sentinel + str(index), "package": "com.facebook.orca"} for index in range(60)]
        rows = self.engine.conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        payload = self._payload("notifications.read.result", request_id="ncap-1", status="ok", items=items, capped=0)
        self.engine.pending_events["ncap-1"] = threading.Event()
        self.engine.receive("c1", self._signed(payload))
        result = self.engine.pending_results["ncap-1"]
        self.assertEqual(len(result["items"]), 50)
        self.assertTrue(result["capped"])
        self.assertEqual(self.engine.conn.execute("SELECT COUNT(*) FROM items").fetchone()[0], rows)
        log = (self.home / "logs" / "zola_phone.log").read_text(encoding="utf-8")
        self.assertNotIn(sentinel, log)

    def test_v4_read_notifications_forwards_package_filter(self) -> None:
        # P10-NOTIFY N12: package must reach notifications.read.request
        self._pair()
        self.engine.socket_open = True
        self.engine.current = "c1"
        self.engine.protocol["timing_ms"]["read_timeout"] = 2000
        sent = []

        def sender(frame: bytes) -> None:
            payload = json.loads(frame.decode("utf-8"))["payload"]
            sent.append(payload)
            phone_n = int(self.engine.peer["phone_seq"]) + 1
            result = {
                "type": "notifications.read.result",
                "device_id": DEVICE,
                "seq": phone_n,
                "sent_at_ms": NOW,
                "contract_version": int(self.engine.protocol["contract_version"]),
                "request_id": payload["request_id"],
                "status": "ok",
                "items": [],
                "capped": 0,
            }
            self.engine.receive("c1", self._signed(result))

        self.engine.sender = sender
        out = self.engine.local_request(
            {
                "type": "read_notifications",
                "secret": SECRET,
                "request_id": "pkg-1",
                "package": "com.instagram.android",
                "max_items": 10,
            }
        )
        self.assertTrue(out.get("ok"))
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["type"], "notifications.read.request")
        self.assertEqual(sent[0]["package"], "com.instagram.android")
        self.assertEqual(sent[0]["max_items"], 10)

    def test_v4_notification_does_not_match_a_compiled_watch(self) -> None:
        from zola_workspace import loops
        from zola_workspace import proactive_store

        compiled = loops.compile_predicate(
            "reply",
            {
                "labels": ["INBOX"],
                "address_hashes": ["abc"],
                "thread_id": "thread-1",
                "message_id": "mail-1",
            },
            created_at="2026-01-01T00:00:00+00:00",
        )
        self.assertTrue(compiled["ok"])
        self._pair()
        note = self._payload(
            "notifications.event",
            package="com.facebook.orca",
            notification_key="n-watch",
            newest_message_timestamp="1000",
            revision=1,
            completeness="complete",
            posted_at_ms=NOW,
            text="hello",
            is_group=0,
            sender_display_name="Ada",
        )
        ack = json.loads(self.engine.receive("c1", self._signed(note)).decode("utf-8"))["payload"]
        self.assertEqual(ack["result"], "stored")
        row = self.engine.conn.execute(
            "SELECT id, source, message_id, sender_address_hash, detected_at, loop_matched FROM items WHERE source = 'notif'"
        ).fetchone()
        view = {
            "source": row["source"],
            "message_id": row["message_id"],
            "sender_address_hash": row["sender_address_hash"],
            "detected_at": row["detected_at"],
        }
        self.assertFalse(loops.evaluate(compiled["predicate"], view))
        self.assertEqual(row["loop_matched"], 0)
        claimed = proactive_store.claim_speech(self.engine.conn, row["id"])
        self.assertFalse(claimed.get("ok"))
        self.assertEqual(claimed.get("refused_reason"), "phone_deferred")

    def _sms(self, provider, received_at_ms=NOW, body="hello"):
        payload = self._payload(
            "messages.event",
            provider_id=provider,
            kind="sms",
            revision=1,
            completeness="complete",
            received_at_ms=received_at_ms,
            sender_raw="+15555550100",
            is_group=0,
            participant_count=1,
            rcs_flag="no",
            body=body,
        )
        return self.engine.receive("c1", self._signed(payload))

    def _person_watch(self, store, digest, after="2020-01-01T00:00:00Z", lifetime="once"):
        return store.insert_loop(
            self.engine.conn,
            intent="person",
            predicate={
                "op": "all",
                "args": [
                    {"op": "sender_any", "address_hashes": [digest]},
                    {"op": "channel", "channel": "text"},
                    {"op": "after", "at": after},
                ],
                "lifetime": lifetime,
                "channel": "text",
                "person_handle": "c_beebo",
            },
            session_id="sess-zp10",
            sender_display_name="Beebo Dev",
            address_hashes=[digest],
            name_source="contacts_index",
        )

    def test_forget_race_phone(self) -> None:
        from datetime import datetime, timezone

        self._pair()
        _addr, _match, ids, store = load_store()
        digest = ids.hash("+15555550100")
        self._person_watch(store, digest)

        def pause(name):
            if name == "after_predicates":
                store.forget_subject(self.engine.conn, address_hashes=[digest])

        self.engine.fault = pause
        self._sms("race-phone", body="secret words")
        self.engine.fault = None
        row = self.engine.conn.execute("SELECT loop_matched, body, content_state FROM items").fetchone()
        self.assertTrue(row is None or row["loop_matched"] == 0)
        self.assertTrue(row is None or row["body"] is None)
        when = datetime.fromtimestamp(NOW / 1000, timezone.utc)
        claim = store.claim_next_speech(self.engine.conn, now=when)
        blob = json.dumps(claim)
        self.assertNotIn("Beebo Dev", blob)
        self.assertNotIn("secret words", blob)
        again = json.loads(self._sms("race-phone", body="secret words").decode("utf-8"))["payload"]
        self.assertEqual(again["result"], "suppressed")
        stored = self.engine.conn.execute("SELECT body FROM items").fetchall()
        self.assertFalse(any(item["body"] == "secret words" for item in stored))

    def test_stop_race_phone(self) -> None:
        from unittest import mock

        from zola_workspace import loops
        from zola_workspace import origin
        from zola_workspace import turn_context

        self._pair()
        _addr, _match, ids, store = load_store()
        digest = ids.hash("+15555550100")
        created = self._person_watch(store, digest)
        loops.note_session_person("sess-zp10", "c_beebo", "Beebo Dev", created["id"])
        turn_context.record_pre_llm_call(
            turn_id="turn-stop", session_id="sess-zp10", platform="tui", user_message="Stop watching for her."
        )
        origin.grant_turn_for_tests("turn-stop", "Stop watching for her.")

        def pause(name):
            if name == "after_predicates":
                with mock.patch.object(turn_context, "current_turn_id_from_context", return_value="turn-stop"):
                    loops.close_listed(self.engine.conn, {"action": "close"})

        self.engine.fault = pause
        self._sms("stop-phone", body="hello")
        self.engine.fault = None
        row = self.engine.conn.execute("SELECT loop_matched FROM items").fetchone()
        self.assertEqual(row["loop_matched"], 0)
        self.assertEqual(self.engine.conn.execute("SELECT closed_intent FROM loops").fetchone()[0], "cancelled")
        self.engine.conn.execute("UPDATE loops SET expires_at = ?", ("2020-01-01T00:00:00Z",))
        self.engine.conn.commit()
        from datetime import datetime, timezone

        when = datetime.fromtimestamp(NOW / 1000, timezone.utc)
        store.purge_retention(self.engine.conn, now=when)
        store.purge_retention(self.engine.conn, now=when)
        self.assertEqual(self.engine.conn.execute("SELECT closed_intent FROM loops").fetchone()[0], "cancelled")

    def test_phone_row_matches_on_detected_at_through_ingest(self) -> None:
        from datetime import datetime, timedelta, timezone

        self._pair()
        _addr, _match, ids, store = load_store()
        moment = datetime.fromtimestamp(NOW / 1000, timezone.utc)
        after = (moment - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self._person_watch(store, ids.hash("+15555550100"), after=after)
        early = json.loads(self._sms("early-at", NOW - 2 * 24 * 3600 * 1000).decode("utf-8"))["payload"]
        late = json.loads(self._sms("late-at", NOW).decode("utf-8"))["payload"]
        self.assertEqual(early["result"], "stored")
        self.assertEqual(late["result"], "stored")
        rows = {
            row["message_id"]: row["loop_matched"]
            for row in self.engine.conn.execute("SELECT message_id, loop_matched FROM items")
        }
        self.assertEqual(rows["early-at"], 0)
        self.assertEqual(rows["late-at"], 1)

    def test_notification_never_matches_through_ingest(self) -> None:
        self._pair()
        _addr, _match, ids, store = load_store()
        self._person_watch(store, ids.hash("+15555550100"))
        note = self._payload(
            "notifications.event",
            package="com.zp10.app",
            notification_key="n-race",
            newest_message_timestamp="1000",
            revision=1,
            completeness="complete",
            posted_at_ms=NOW,
            text="hello",
            is_group=0,
            sender_raw="+15555550100",
        )
        ack = json.loads(self.engine.receive("c1", self._signed(note)).decode("utf-8"))["payload"]
        self.assertEqual(ack["result"], "stored")
        row = self.engine.conn.execute("SELECT id, loop_matched FROM items WHERE source = 'notif'").fetchone()
        self.assertEqual(row["loop_matched"], 0)
        claimed = store.claim_speech(self.engine.conn, row["id"])
        self.assertFalse(claimed.get("ok"))
        self.assertEqual(claimed.get("refused_reason"), "phone_deferred")

    def test_burst_across_phone_restart(self) -> None:
        from datetime import datetime, timezone

        self._pair()
        _addr, _match, ids, store = load_store()
        self._person_watch(store, ids.hash("+15555550100"), lifetime="standing")
        for index, offset in enumerate((0, 30_000, 60_000)):
            ack = json.loads(self._sms("burst-%s" % index, NOW + offset).decode("utf-8"))["payload"]
            self.assertEqual(ack["result"], "stored")
        when = datetime.fromtimestamp((NOW + 90_000) / 1000, timezone.utc)
        first = store.claim_next_speech(self.engine.conn, now=when)
        self.assertTrue(first.get("ok"), first)
        self.engine.close()
        restarted = Engine(self.home, SECRET)
        restarted.clock = lambda: NOW + 90_000
        self.engine = restarted
        second = store.claim_next_speech(self.engine.conn, now=when)
        self.assertNotEqual(second.get("item_id"), first.get("item_id"))
        self.assertFalse(second.get("item_id"))

    def test_burst_resend(self) -> None:
        from datetime import datetime, timezone

        self._pair()
        _addr, _match, ids, store = load_store()
        self._person_watch(store, ids.hash("+15555550100"), lifetime="standing")
        self._sms("burst-a", NOW)
        again = json.loads(self._sms("burst-a", NOW + 1000).decode("utf-8"))["payload"]
        self.assertEqual(again["result"], "duplicate")
        self._sms("burst-b", NOW + 30_000)
        self._sms("burst-c", NOW + 60_000)
        when = datetime.fromtimestamp((NOW + 90_000) / 1000, timezone.utc)
        first = store.claim_next_speech(self.engine.conn, now=when)
        second = store.claim_next_speech(self.engine.conn, now=when)
        self.assertTrue(first.get("ok"), first)
        self.assertFalse(second.get("item_id"))
        self.assertEqual(self.engine.conn.execute("SELECT COUNT(*) FROM items").fetchone()[0], 3)

    def test_resend_suppressed(self) -> None:
        self._pair()
        _addr, _match, ids, store = load_store()
        self._sms("lost-ack", body="secret words")

        def boom(name):
            if name == "after_commit":
                raise RuntimeError("lost ack")

        self.engine.fault = boom
        with self.assertRaises(RuntimeError):
            self._sms("lost-live", body="still secret")
        self.engine.fault = None
        store.forget_subject(self.engine.conn, address_hashes=[ids.hash("+15555550100")])
        again = json.loads(self._sms("lost-live", body="still secret").decode("utf-8"))["payload"]
        self.assertEqual(again["result"], "suppressed")
        bodies = [row["body"] for row in self.engine.conn.execute("SELECT body FROM items")]
        self.assertNotIn("still secret", bodies)

    def test_replay_suppressed(self) -> None:
        self._pair()
        _addr, _match, ids, store = load_store()
        self._sms("replay-me", body="catch up")
        store.forget_subject(self.engine.conn, address_hashes=[ids.hash("+15555550100")])
        self.engine.close()
        restarted = Engine(self.home, SECRET)
        restarted.clock = lambda: NOW
        self.engine = restarted
        again = json.loads(self._sms("replay-me", body="catch up").decode("utf-8"))["payload"]
        self.assertEqual(again["result"], "suppressed")
        self.assertEqual(self.engine.conn.execute("SELECT COUNT(*) FROM items").fetchone()[0], 0)

    def test_repair_resend_suppressed(self) -> None:
        self._pair()
        _addr, _match, ids, store = load_store()
        self._sms("repair-me", body="paired again")
        store.forget_subject(self.engine.conn, address_hashes=[ids.hash("+15555550100")])
        self.engine.close()
        repaired = Engine(self.home, SECRET)
        repaired.clock = lambda: NOW
        self.engine = repaired
        self._pair()
        again = json.loads(self._sms("repair-me", body="paired again").decode("utf-8"))["payload"]
        self.assertEqual(again["result"], "suppressed")
        self.assertEqual(self.engine.conn.execute("SELECT COUNT(*) FROM items").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
