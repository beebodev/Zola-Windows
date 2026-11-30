# Ported from speech-spike-2/adapters/cartesia.py
# Source SHA-256: 6dd4f2df491dfac907738dd6e72358e350066a980be708a55dc2b0dc7cb4caec
# Spike tree and hermes-agent are not modified.
# T1: a reply keeps its id when the context expires. renew() opens a new context_id on the
# open websocket, and a new websocket only when the old one has closed. done before end()
# does not finish the reply.
"""Cartesia Sonic streaming TTS adapter (WebSocket, one context per reply).

  context_id starts as reply_id.  Text goes out with continue:true; mid-reply flush is an
  empty-transcript input with flush:true (server answers flush_done); end of input is continue:false.
  server -> {"type":"chunk","data":<base64 pcm_s16le>} | {"type":"flush_done","flush_id":n} |
            {"type":"done"} | {"type":"error","error":...}
  on_flushed on flush_done; on_generation_done on done after end().
  Context expires 1 s after the last audio; cancel only stops generations not yet started.
  After that, renew() uses a new context_id. Callbacks still carry the owner reply id.
"""
from __future__ import annotations

import base64
import json
from typing import Any, Optional

from .base import AdapterEvents, WsAdapter

CARTESIA_VERSION = "2026-08-14"
# SPEECH-SPIKE-2: dated snapshot pin (Part 1 used the floating alias "sonic-3.6"). Never change mid-spike.
MODEL_ID = "sonic-3.6-2026-08-27"
SECRET_FILE = "cartesia_api_key.txt"
URL = "wss://api.cartesia.ai/tts/websocket"


def _context_expired_error(obj: dict) -> bool:
    """True when Cartesia rejected the send because the context was already gone.

    The body is not returned to the log. Detail stays the fixed string "cartesia".
    """
    parts = []
    for key in ("error", "message", "title"):
        value = obj.get(key)
        if isinstance(value, str):
            parts.append(value.lower())
    blob = " ".join(parts)
    if "context" not in blob:
        return False
    return "expir" in blob or "unknown" in blob


class CartesiaAdapter(WsAdapter):
    SERVICE = "cartesia"
    has_flush_ack = True

    def __init__(self, voice_id: str, model_id: str = MODEL_ID, api_key: Optional[str] = None,
                 events: Optional[AdapterEvents] = None, connector=None, language: str = "en"):
        super().__init__(api_key=api_key, events=events, connector=connector)
        self.voice_id = voice_id
        self.model_id = model_id
        self.language = language
        self.flush_count = 0
        self.chars_sent = 0
        self._context_seq = 0
        self._context_id: Optional[str] = None
        self._end_sent = False
        self._audio_pending = False

    def _reset_reply_state(self) -> None:
        self.flush_count = 0
        self.chars_sent = 0
        self._context_seq = 0
        self._context_id = self._reply_id
        self._end_sent = False
        self._audio_pending = False

    def _socket_close_is_fatal(self) -> bool:
        # Text is out and this context has not said done: the audio is still pending.
        # A close with nothing pending is left for the next renew.
        return self._audio_pending

    def _ws_is_open(self) -> bool:
        ws = self._ws
        if ws is None:
            return False
        state = getattr(ws, "state", None)
        if state is None:
            closed = getattr(ws, "closed", None)
            return True if closed is None else not bool(closed)
        name = getattr(state, "name", "")
        if name:
            return name == "OPEN"
        return False

    def _url(self) -> str:
        return URL

    def _headers(self) -> dict:
        return {"Cartesia-Version": CARTESIA_VERSION, "Authorization": f"Bearer {self._api_key()}"}

    def _input(self, reply_id: str, transcript: str, cont: bool, flush: bool = False) -> str:
        body = {
            "model_id": self.model_id,
            "transcript": transcript,
            "voice": {"mode": "id", "id": self.voice_id},
            "output_format": {"container": "raw", "encoding": "pcm_s16le", "sample_rate": 24000},
            "language": self.language,
            "context_id": self._context_id or reply_id,
            "continue": cont,
        }
        if flush:
            body["flush"] = True
        return json.dumps(body)

    async def renew(self, reply_id: str) -> None:
        """New context on the open socket. One new socket if the old one has closed."""
        if reply_id != self._reply_id or self._finished:
            return
        self._context_seq += 1
        self._context_id = f"{reply_id}:{self._context_seq}"
        self._end_sent = False
        self._audio_pending = False
        if not self._ws_is_open():
            await self._reopen(reply_id)

    async def _reopen(self, reply_id: str) -> None:
        old_task, old_ws = self._recv_task, self._ws
        self._recv_task = None
        self._ws = None
        self._closing = False
        if old_ws is not None:
            try:
                await old_ws.close()
            except Exception:  # noqa: BLE001
                pass
        if old_task is not None and old_task is not asyncio.current_task():
            old_task.cancel()
            try:
                await old_task
            except BaseException:  # noqa: BLE001
                pass
        try:
            if self._connector is not None:
                self._ws = await self._connector(self._url(), self._headers())
            else:
                from websockets.asyncio.client import connect as ws_connect
                self._ws = await ws_connect(self._url(), additional_headers=self._headers(),
                                            max_size=None, open_timeout=10)
        except Exception as e:  # noqa: BLE001
            self._ws = None
            self.events.on_error(reply_id, "connect_failed", type(e).__name__)
            return
        self._recv_task = asyncio.create_task(self._recv_loop(reply_id, self._ws))

    async def send_text(self, reply_id: str, text: str) -> None:
        if text:
            self.chars_sent += len(text)
            self._audio_pending = True
            await self._send(reply_id, self._input(reply_id, text, True))

    async def flush(self, reply_id: str) -> None:
        self.flush_count += 1
        await self._send(reply_id, self._input(reply_id, "", True, flush=True))

    async def end(self, reply_id: str) -> None:
        self._end_sent = True
        self._audio_pending = True
        await self._send(reply_id, self._input(reply_id, "", False))

    async def cancel(self, reply_id: str) -> None:
        if reply_id == self._reply_id:
            ctx = self._context_id or reply_id
            await self._send(reply_id, json.dumps({"context_id": ctx, "cancel": True}))
            await self._teardown()

    async def _handle(self, reply_id: str, msg: Any) -> None:
        if isinstance(msg, (bytes, bytearray)):
            return  # Cartesia sends JSON text frames only
        try:
            obj = json.loads(msg)
        except (TypeError, ValueError):
            self.events.on_error(reply_id, "bad_message", "non-JSON text frame")
            return
        ctx = obj.get("context_id")
        current = self._context_id or reply_id
        if ctx is not None and ctx != current:
            return  # a context this reply has already left, or someone else's
        kind = obj.get("type")
        if kind == "chunk":
            data = obj.get("data")
            if data:
                self._emit_pcm(reply_id, base64.b64decode(data))
        elif kind == "flush_done":
            self.events.on_flushed(reply_id, int(obj.get("flush_id") or self.flush_count))
        elif kind == "done" or obj.get("done") is True:
            self._audio_pending = False
            if not self._end_sent:
                settled = getattr(self.events, "on_context_settled", None)
                if settled is not None:
                    settled(reply_id)
                return  # the context finished; the reply continues on the next renew
            self._finished = True
            self.events.on_generation_done(reply_id)
            await self._teardown()
        elif kind == "error":
            if _context_expired_error(obj):
                self._audio_pending = False
                self.events.on_error(reply_id, "context_expired", "cartesia")
            else:
                self.events.on_error(reply_id, "service_error", "cartesia")
