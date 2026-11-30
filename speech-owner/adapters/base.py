# Ported from speech-spike-2/adapters/base.py
# Source SHA-256: 96f4bb6f9e2335f1d8a426a3120508361aae8796bb03ba72fae89e78ea52a49c
# Spike tree and hermes-agent are not modified.
# Not ported: HoldGate. The key is passed in; this file does not read a secrets path.
# T1: pause_read/resume_read stop the websocket read (flow control). Error details are
# exception class names only, so a service body cannot enter the log.
# A socket close before the final marker is fatal only when _socket_close_is_fatal()
# says so. Cartesia renews the context instead of failing the reply.
"""TTS adapter interface + shared WebSocket plumbing.

CONTRACT (all adapters)
-----------------------
* Audio handed to AdapterEvents.on_audio is ALWAYS PCM s16le, mono, 24 kHz, whole samples
  (even byte count).  Adapters carry a stray odd byte to the next frame.
* One reply == one connect()/end() cycle.  `reply_id` is on every callback; the owner drops
  anything whose id is not the current reply.
* flush()  = flush-available-text, the reply is NOT finished.  Services with a flush
             acknowledgement report it with on_flushed(reply_id, flush_seq).
  end()    = end-of-input for the whole reply.  Only the service's real final marker may call
             on_generation_done.  Adapters never invent acknowledgements the service lacks.
* Never print or log API keys.  Error details go through common.redact before they leave.
* Callbacks are invoked synchronously on the asyncio loop thread.
"""
from __future__ import annotations

import asyncio
import re
import struct
import threading
from typing import Any, Awaitable, Callable, Iterable, Optional, Protocol, runtime_checkable

_REDACTED = "[REDACTED]"
_KEY_PATTERNS = (
    re.compile(r"\bsk[_-][A-Za-z0-9][A-Za-z0-9_\-]{7,}"),
    re.compile(r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{32,}(?![0-9A-Fa-f])"),
)


def redact_key_like(text: str, keys: Iterable[str] = ()) -> str:
    """Replace known key values and key-shaped tokens. Inlined; spike common/redact.py is not a ported file."""
    if not text:
        return text
    out = str(text)
    for key in sorted({item.strip() for item in (keys or []) if item and item.strip()}, key=len, reverse=True):
        out = out.replace(key, _REDACTED)
    for pattern in _KEY_PATTERNS:
        out = pattern.sub(_REDACTED, out)
    return out

SAMPLE_RATE = 24000
CHANNELS = 1
BYTES_PER_FRAME = 2


class AdapterEvents:
    """Callbacks into the owner.  Default implementations do nothing."""

    def on_audio(self, reply_id: str, pcm_s16le_mono_24k: bytes) -> None: ...

    def on_flushed(self, reply_id: str, flush_seq: int) -> None:
        """Mid or final flush ack, only for services that have one."""

    def on_generation_done(self, reply_id: str) -> None:
        """Final/done marker for the whole reply."""

    def on_error(self, reply_id: str, reason: str, detail: str = "") -> None: ...

    def on_connected(self, reply_id: str) -> None: ...


@runtime_checkable
class BaseAdapter(Protocol):
    has_flush_ack: bool
    events: AdapterEvents

    def set_events(self, events: AdapterEvents) -> None: ...

    async def connect(self, reply_id: str) -> None: ...

    async def send_text(self, reply_id: str, text: str) -> None: ...

    async def flush(self, reply_id: str) -> None:
        """flush-available-text (reply NOT finished)."""

    async def end(self, reply_id: str) -> None:
        """end-of-input for the whole reply."""

    async def cancel(self, reply_id: str) -> None: ...

    async def close(self) -> None: ...


class AdapterCommon:
    """Mixin: events wiring + secret list for log redaction."""

    has_flush_ack: bool = True

    def __init__(self, events: Optional[AdapterEvents] = None):
        self.events: AdapterEvents = events or AdapterEvents()

    def set_events(self, events: AdapterEvents) -> None:
        self.events = events

    def secret_values(self) -> list[str]:
        return []


class WsAdapter(AdapterCommon):
    """Shared WebSocket machinery: connect, receive loop, redacted errors, PCM alignment.

    Subclasses implement `_url()`, `_headers()`, `_after_connect()` and `async _handle(msg)`.
    `connector` (async fn (url, headers) -> ws) is injectable so offline tests can script a
    fake socket without any network.
    """

    SERVICE = "ws"

    def __init__(self, api_key: Optional[str] = None, events: Optional[AdapterEvents] = None,
                 connector: Optional[Callable[[str, dict], Awaitable[Any]]] = None,
                 secret_file: Optional[str] = None):
        super().__init__(events)
        self._key = api_key
        self._secret_file = secret_file
        self._connector = connector
        self._ws: Any = None
        self._recv_task: Optional[asyncio.Task] = None
        self._reply_id: Optional[str] = None
        self._closing = False
        self._finished = False       # service's real final marker seen
        self._carry = b""
        self.audio_bytes = 0
        self._read_allowed = threading.Event()
        self._read_allowed.set()

    def pause_read(self) -> None:
        """Stop calling recv so the TCP window can fill (T1 flow control)."""
        self._read_allowed.clear()

    def resume_read(self) -> None:
        self._read_allowed.set()

    # --- secrets ---------------------------------------------------------------------------
    def _api_key(self) -> str:
        if not self._key:
            raise RuntimeError("key")
        return self._key

    def secret_values(self) -> list[str]:
        return [self._key] if self._key else []

    def _redact(self, text: Any) -> str:
        return redact_key_like(str(text), self.secret_values())

    # --- hooks -----------------------------------------------------------------------------
    def _url(self) -> str: raise NotImplementedError
    def _headers(self) -> dict: raise NotImplementedError
    async def _after_connect(self, reply_id: str) -> None: ...
    async def _handle(self, reply_id: str, msg: Any) -> None: raise NotImplementedError

    def _socket_close_is_fatal(self) -> bool:
        """True: a dropped socket fails the reply. Cartesia overrides this before end()."""
        return True

    # --- lifecycle -------------------------------------------------------------------------
    async def connect(self, reply_id: str) -> None:
        await self._teardown()  # one socket per reply
        self._reply_id = reply_id
        self._closing = False
        self._finished = False
        self._carry = b""
        self.audio_bytes = 0
        self._reset_reply_state()
        try:
            if self._connector is not None:
                self._ws = await self._connector(self._url(), self._headers())
            else:
                from websockets.asyncio.client import connect as ws_connect
                self._ws = await ws_connect(self._url(), additional_headers=self._headers(),
                                            max_size=None, open_timeout=10)
            await self._after_connect(reply_id)
        except Exception as e:  # noqa: BLE001
            self._ws = None
            self.events.on_error(reply_id, "connect_failed", type(e).__name__)
            return
        self._recv_task = asyncio.create_task(self._recv_loop(reply_id, self._ws))
        self.events.on_connected(reply_id)

    def _reset_reply_state(self) -> None: ...

    async def _recv_loop(self, reply_id: str, ws: Any) -> None:
        try:
            while not self._closing and ws is self._ws:
                while not self._read_allowed.is_set():
                    if self._closing or ws is not self._ws:
                        return
                    await asyncio.sleep(0.005)
                msg = await ws.recv()
                if self._closing or ws is not self._ws:
                    return
                await self._handle(reply_id, msg)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 - ConnectionClosed lands here too
            if not (self._closing or self._finished):
                if self._socket_close_is_fatal():
                    name = type(e).__name__
                    reason = "connection_lost" if "ConnectionClosed" in name or "closed" in name.lower() else "adapter_error"
                    self.events.on_error(reply_id, reason, name)
                elif self._ws is ws:
                    self._ws = None
            return
        if not (self._closing or self._finished):
            if self._socket_close_is_fatal():
                self.events.on_error(reply_id, "connection_lost", "socket closed before the final marker")
            elif self._ws is ws:
                self._ws = None

    async def _send(self, reply_id: str, payload: str) -> bool:
        ws = self._ws
        if ws is None or reply_id != self._reply_id:
            return False
        try:
            await ws.send(payload)
            return True
        except Exception as e:  # noqa: BLE001
            if not (self._closing or self._finished):
                self.events.on_error(reply_id, "connection_lost", type(e).__name__)
            return False

    def _emit_pcm(self, reply_id: str, data: bytes) -> None:
        """Whole-sample alignment, then hand to the owner."""
        data = self._carry + data
        n = len(data) - (len(data) % BYTES_PER_FRAME)
        self._carry = data[n:]
        if n:
            self.audio_bytes += n
            self.events.on_audio(reply_id, data[:n])

    async def _teardown(self) -> None:
        self._closing = True
        task, ws = self._recv_task, self._ws
        self._recv_task = None
        self._ws = None
        if ws is not None:
            try:
                await ws.close()
            except Exception:  # noqa: BLE001
                pass
        if task is not None and task is not asyncio.current_task():
            task.cancel()
            try:
                await task
            except BaseException:  # noqa: BLE001
                pass

    async def close(self) -> None:
        await self._teardown()
