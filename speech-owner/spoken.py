# Sentence cutting ported from hermes-agent/tools/tts_streaming.py
# at pin 345cd2b057a452236de401d3534b8502a7465e8d
# Source SHA-256: 1b07d39f6988eda4899312f32a1f4f96973d6ab938a22280cb0dbd84cf72f1a0
# Lines 62-96 (SENTENCE_BOUNDARY_RE, _THINK_BLOCK_RE, SentenceChunker).
#
# Per-sentence speak rule ported from hermes-agent/tools/tts_tool_speaker.py
# at the same pin.
# Source SHA-256: e507d7cd10b07819ebb8bb6caf838c4e299f334de48ed8a5680fb739c3979ddc
# Lines 305-336: SentenceChunker, clean with prepare_spoken_text (no length cap),
# skip empty, skip a duplicate of a sentence already spoken in this stream,
# idle-flush when the buffer is longer than 100 characters.
# hermes-agent is not modified.

from __future__ import annotations

import re

from spoken_text import _strip_markdown_for_tts

# Sentence boundary: after .!? followed by whitespace, or a blank line.
SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[.!?])(?:\s|\n)|(?:\n\n)")
_THINK_BLOCK_RE = re.compile(r"<think[\s>].*?</think>", flags=re.DOTALL)

IDLE_FLUSH_NS = 500_000_000
IDLE_FLUSH_CHARS = 100


class SentenceChunker:
    """Incremental sentence cutter for LLM token deltas, shared by the speaker pipeline and the
    speak-stream WebSocket so every surface cuts speech identically. Strips ``<think>`` blocks (even
    split across deltas) and merges fragments shorter than *min_len* into the following sentence."""

    def __init__(self, min_len: int = 20):
        self.min_len = min_len
        self.buf = ""

    def feed(self, delta: str) -> list[str]:
        """Absorb *delta*; return every complete sentence now ready to speak."""
        self.buf = _THINK_BLOCK_RE.sub("", self.buf + delta)
        if "<think" in self.buf and "</think>" not in self.buf:
            return []  # open think tag — the closing tag may arrive next delta
        out: list[str] = []
        start = 0  # skip boundaries that would leave the head too short
        while m := SENTENCE_BOUNDARY_RE.search(self.buf, start):
            head = self.buf[: m.end()]
            if len(head.strip()) < self.min_len:
                start = m.end()
                continue
            out.append(head)
            self.buf = self.buf[m.end():]
            start = 0
        return out

    def flush(self) -> list[str]:
        """Drain the tail (end-of-text or long-idle flush)."""
        tail, self.buf = _THINK_BLOCK_RE.sub("", self.buf).strip(), ""
        return [tail] if tail else []


class SpokenStream:
    """Turn deltas into the same cleaned sentences Hermes would speak."""

    def __init__(self) -> None:
        self.chunker = SentenceChunker()
        self._spoken: list[str] = []
        self._last_delta_ns: int | None = None

    def feed(self, delta: str, now_ns: int) -> list[str]:
        self._last_delta_ns = now_ns
        return self._keep(self.chunker.feed(delta))

    def idle(self, now_ns: int) -> list[str]:
        """Hermes flushes a long buffer after 0.5 s with no delta (tts_tool_speaker.py:328-331)."""
        if self._last_delta_ns is None:
            return []
        if now_ns - self._last_delta_ns < IDLE_FLUSH_NS:
            return []
        if len(self.chunker.buf) <= IDLE_FLUSH_CHARS:
            return []
        self._last_delta_ns = now_ns
        return self._keep(self.chunker.flush())

    def flush(self) -> list[str]:
        self._last_delta_ns = None
        return self._keep(self.chunker.flush())

    def _keep(self, sentences: list[str]) -> list[str]:
        kept: list[str] = []
        for sentence in sentences:
            cleaned = _strip_markdown_for_tts(sentence).strip()
            if not cleaned:
                continue
            key = cleaned.lower().rstrip(".!,")
            if any(prev.lower().rstrip(".!,") == key for prev in self._spoken):
                continue
            self._spoken.append(cleaned)
            kept.append(cleaned)
        return kept


def speak_line_text(text: str) -> str:
    """voice.tts cleans the whole line with prepare_spoken_text and no length cap."""
    return _strip_markdown_for_tts(text).strip()
