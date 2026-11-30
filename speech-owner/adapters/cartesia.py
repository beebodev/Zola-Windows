# Ported from speech-spike-2/adapters/cartesia.py
# Source SHA-256: 6dd4f2df491dfac907738dd6e72358e350066a980be708a55dc2b0dc7cb4caec
# Spike tree and hermes-agent are not modified.
"""Cartesia Sonic streaming TTS adapter (WebSocket, one context per reply).

  context_id = reply_id.  Text goes out with continue:true; mid-reply flush is an empty-transcript
  input with flush:true (server answers flush_done); end of input is continue:false.
  server -> {"type":"chunk","data":<base64 pcm_s16le>} | {"type":"flush_done","flush_id":n} |
            {"type":"done"} | {"type":"error","error":...}
  on_flushed on flush_done; on_generation_done on done.
  Context expires 1 s after the last audio; cancel only stops generations not yet started.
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

    def _reset_reply_state(self) -> None:
        self.flush_count = 0
        self.chars_sent = 0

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
            "context_id": reply_id,
            "continue": cont,
        }
        if flush:
            body["flush"] = True
        return json.dumps(body)

    async def send_text(self, reply_id: str, text: str) -> None:
        if text:
            self.chars_sent += len(text)
            await self._send(reply_id, self._input(reply_id, text, True))

    async def flush(self, reply_id: str) -> None:
        self.flush_count += 1
        await self._send(reply_id, self._input(reply_id, "", True, flush=True))

    async def end(self, reply_id: str) -> None:
        await self._send(reply_id, self._input(reply_id, "", False))

    async def cancel(self, reply_id: str) -> None:
        if reply_id == self._reply_id:
            await self._send(reply_id, json.dumps({"context_id": reply_id, "cancel": True}))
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
        if ctx is not None and ctx != reply_id:
            return  # someone else's context
        kind = obj.get("type")
        if kind == "chunk":
            data = obj.get("data")
            if data:
                self._emit_pcm(reply_id, base64.b64decode(data))
        elif kind == "flush_done":
            self.events.on_flushed(reply_id, int(obj.get("flush_id") or self.flush_count))
        elif kind == "done" or obj.get("done") is True:
            self._finished = True
            self.events.on_generation_done(reply_id)
            await self._teardown()
        elif kind == "error":
            self.events.on_error(reply_id, "service_error", "cartesia")
