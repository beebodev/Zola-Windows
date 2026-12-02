# Speech owner process (SP1-T1, SP-D11).
# Speaking rules ported from speech-spike-2/owner.py
# Source SHA-256: 60fc0638ec971937c72d94eb7368a425dd6fada44153c8abbb4cffcd9fc09ad5
# The process entry, IPC, and role binding are T1. Mic, loopback, capture, wav
# dump, and the run-dir harness are not ported. The spike tree is not modified.
# Arguments are --role and --data-root only. The key is read here and nowhere else.

from __future__ import annotations

import asyncio
import json
import os
import sys
import threading
import time
from pathlib import Path

from adapters.base import redact_key_like
from common.clock import now_ns
from common.events import EventLog
from engine import ReplyEngine
from ipc import PIPE_NAMES, close_pipe, create_pipe, parse_message, ready_line, wire_line

JULIA_VOICE_ID = "273f9ef7-9fc2-4def-88bb-ab108c6249ca"
_ROLE_DIR = {"stable": "ZolaClient", "dev": "ZolaClient-dev"}


class StartupError(Exception):
    def __init__(self, kind: str):
        self.kind = kind
        super().__init__(kind)


def parse_args(argv: list[str]) -> tuple[str, Path]:
    if len(argv) != 5 or argv[1] != "--role" or argv[3] != "--data-root":
        raise StartupError("args")
    role = argv[2]
    if role not in _ROLE_DIR:
        raise StartupError("role")
    return role, Path(argv[4])


def check_role(role: str, data_root: Path) -> None:
    if role not in _ROLE_DIR or Path(data_root).name != _ROLE_DIR[role]:
        raise StartupError("role")


def read_key(data_root: Path) -> str:
    path = Path(data_root) / "secrets" / "cartesia_api_key.txt"
    try:
        raw = path.read_bytes()
    except OSError:
        raise StartupError("key") from None
    try:
        text = raw.decode("utf-8").strip()
    except UnicodeError:
        raise StartupError("key") from None
    if not text:
        raise StartupError("key")
    return text


def startup_line(kind: str) -> str:
    return json.dumps({"v": 1, "type": "owner_error", "kind": kind}, ensure_ascii=True)


class _AsyncTransport:
    def __init__(self, adapter, loop: asyncio.AbstractEventLoop):
        self.adapter = adapter
        self.loop = loop
        self.engine = None

    def connect(self, reply_id: str) -> None:
        self._run(self.adapter.connect(reply_id))

    def send_text(self, reply_id: str, text: str) -> None:
        self._run(self.adapter.send_text(reply_id, text))

    def end(self, reply_id: str) -> None:
        self._run(self.adapter.end(reply_id))

    def cancel(self, reply_id: str) -> None:
        self._run(self.adapter.cancel(reply_id))

    def renew(self, reply_id: str) -> None:
        self._run(self.adapter.renew(reply_id))

    def _run(self, coro) -> None:
        future = asyncio.run_coroutine_threadsafe(coro, self.loop)
        future.result(timeout=30)


def _serve(
    handle,
    engine: ReplyEngine,
    outbound,
    generation: str,
    role: str,
    stop: threading.Event,
    listening_ready: bool,
) -> None:
    import queue
    # WriteFile before a client is connected returns ERROR_PIPE_LISTENING and the process exits.
    _connect_client(handle)
    _kernel_write(handle, ready_line(generation, role, os.getpid(), listening_ready).encode("utf-8"))
    buf = b""
    while not stop.is_set() and not engine.stop_requested:
        while True:
            try:
                outbound_line = outbound.get_nowait()
            except queue.Empty:
                break
            _kernel_write(handle, outbound_line)
        piece = _kernel_read_available(handle)
        if piece is None:
            time.sleep(0.005)
            continue
        if piece == b"":
            break
        buf += piece
        while b"\n" in buf:
            raw, buf = buf.split(b"\n", 1)
            _accept(engine, raw)
        if len(buf) > 65536:
            engine.note_reject({"kind": "oversize", "bytes": len(buf), "id": None})
            break


def _accept(engine: ReplyEngine, raw: bytes) -> None:
    msg, fields = parse_message(raw)
    if msg is None:
        engine.note_reject(fields or {"kind": "malformed", "bytes": len(raw), "id": None})
        return
    engine.handle(msg)


def _kernel_write(handle, data: bytes) -> None:
    import ctypes
    from ctypes import wintypes
    written = wintypes.DWORD(0)
    ok = ctypes.windll.kernel32.WriteFile(handle, data, len(data), ctypes.byref(written), None)
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


def _connect_client(handle) -> None:
    import ctypes
    ok = ctypes.windll.kernel32.ConnectNamedPipe(handle, None)
    if ok:
        return
    err = ctypes.get_last_error()
    if err != 535:  # ERROR_PIPE_CONNECTED: the client arrived first
        raise ctypes.WinError(err)


def _kernel_read_available(handle) -> bytes | None:
    import ctypes
    from ctypes import wintypes
    avail = wintypes.DWORD(0)
    ok = ctypes.windll.kernel32.PeekNamedPipe(handle, None, 0, None, ctypes.byref(avail), None)
    if not ok:
        err = ctypes.get_last_error()
        if err == 536:  # ERROR_PIPE_LISTENING
            return None
        if err in (109, 232, 233):
            return b""
        return None
    if avail.value <= 0:
        return None
    buf = ctypes.create_string_buffer(avail.value)
    read = wintypes.DWORD(0)
    ok = ctypes.windll.kernel32.ReadFile(handle, buf, avail.value, ctypes.byref(read), None)
    if not ok:
        return b""
    return buf.raw[: read.value]


def _run(role: str, data_root: Path, key: str) -> int:
    import queue

    from adapters.cartesia import CartesiaAdapter
    from wasapi.render import WasapiRenderer

    generation = os.urandom(8).hex()
    log_path = data_root / "logs" / "speech-owner.jsonl"
    log = EventLog(log_path, redactor=lambda line: redact_key_like(line, [key]))
    outbound: queue.Queue[bytes] = queue.Queue()
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, name="speech-owner-io", daemon=True).start()
    adapter = CartesiaAdapter(JULIA_VOICE_ID, api_key=key)
    transport = _AsyncTransport(adapter, loop)
    renderer = WasapiRenderer(auto_open=False)
    engine = ReplyEngine(generation=generation, transport=transport, renderer=renderer, now_ns=now_ns)
    adapter.set_events(engine)

    def listener(record: dict) -> None:
        fields = {
            field: value for field, value in record.items()
            if field not in ("event", "id", "t_ns", "text")
        }
        log.log(record["event"], reply_id=record.get("id"), t_ns=record.get("t_ns"), **fields)
        line = wire_line(record)
        if line is not None:
            outbound.put(line.encode("utf-8"))

    engine.listener = listener
    from listener.models import models_root
    from listener.runtime import config_fields, start_listening

    log.log("listen_config", **config_fields())
    runtime, down = start_listening()
    if runtime is None:
        log.log("listening_down", reason=down, path=str(models_root()))
    else:
        engine.listen = runtime
        if runtime.capture is not None:
            mic = runtime.capture
            granted_ms = mic.buffer_frames / mic.native_rate * 1000.0 if mic.native_rate else 0.0
            log.log(
                "mic_open",
                device_ref=mic.device_id,
                raw=int(bool(mic.raw_applied)),
                buffer_requested_hns=mic.buffer_hns_requested,
                buffer_frames=mic.buffer_frames,
                buffer_ms=round(granted_ms, 3),
                position_rate=mic.position_rate,
                mmcss=mic.mmcss_task,
            )
    stop = threading.Event()
    threading.Thread(target=lambda: _pump(engine, stop), name="speech-owner-pump", daemon=True).start()
    handle = create_pipe(PIPE_NAMES[role])
    try:
        _serve(handle, engine, outbound, generation, role, stop, listening_ready=runtime is not None)
    finally:
        stop.set()
        if engine.listen is not None:
            closer = getattr(engine.listen, "close", None)
            if callable(closer):
                try:
                    closer()
                except Exception:
                    pass
            elif getattr(engine.listen, "capture", None) is not None:
                try:
                    engine.listen.capture.close()
                except Exception:
                    pass
        log.log("shutdown", chars=engine.chars_total)
        log.close()
        try:
            renderer.close()
        except Exception:
            pass
        close_pipe(handle)
        loop.call_soon_threadsafe(loop.stop)
    return 0


def _pump(engine: ReplyEngine, stop: threading.Event) -> None:
    while not stop.is_set():
        engine.pump()
        time.sleep(0.005)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv if argv is None else argv)
    try:
        role, root = parse_args(args)
        check_role(role, root)
        key = read_key(root)
    except StartupError as exc:
        sys.stderr.write(startup_line(exc.kind) + "\n")
        return 1
    return _run(role, root, key)


if __name__ == "__main__":
    sys.exit(main())
