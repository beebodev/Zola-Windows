"""Simulate wake-start rules. Counts only. Nothing is applied."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

from harness.measure_recordings import read_wav
from listener.stt import ParakeetFinal

WAV = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechFixtures" / "wake_brian_2026-12-01.wav"
MARKS = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechFixtures" / "wake_brian_2026-12-01.marks.json"
DET = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechFixtures" / "sweep_det.json"
MODELS = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechModels" / "parakeet"

HEY = {"hey", "hay", "heyy"}
HEY_PART = {"he", "y"}
ZOLA = {"zola", "zolah", "zolla", "sola"}
ZOLA_PART = {"z", "o", "la", "zo", "ol", "ola"}
RULES = (("a", 0.450, True), ("b", 1.000, True), ("c", 1.000, False))


def _letters(token: str) -> str:
    return "".join(ch for ch in token.lower().replace("▁", "") if ch.isalpha())


def _windows(marks: list[dict], duration: float) -> dict[tuple[str, int], tuple[float, float]]:
    found = {}
    for index, mark in enumerate(marks):
        if mark["kind"] not in ("paused_phrase", "continuous"):
            continue
        start = max(0.0, float(mark["t_s"]) - 0.25)
        end = duration
        for later in marks[index + 1:]:
            if later["kind"] in ("paused_phrase", "continuous"):
                end = float(later["t_s"]) - 0.05
                break
        found[(mark["kind"], int(mark["index"]))] = (start, max(start + 0.2, end))
    return found


def _phrase(tokens: list[str]) -> tuple[int, str] | None:
    pieces = [_letters(token) for token in tokens]
    for start in range(len(pieces)):
        joined = ""
        for end in range(start, min(start + 8, len(pieces))):
            joined += pieces[end]
            if "zola" in joined and joined.endswith("zola"):
                following = ""
                for piece in pieces[end + 1:end + 4]:
                    following += piece
                    if len(following) >= 3:
                        return end, following
                return end, ""
            if "zola" not in joined and not "zola".startswith(joined) and not joined.startswith("hey"):
                break
    return None


def _trim(tokens: list[str]) -> list[str]:
    """Drop a completed leading hey/zola only. A partial fragment is put back."""
    pieces = [_letters(token) for token in tokens]
    index = 0
    commit = 0
    hey = ""
    zola = ""
    state = "start"
    while index < len(pieces):
        piece = pieces[index]
        if not piece:
            index += 1
            continue
        if state in ("start", "in_hey"):
            trial = hey + piece
            hey_ok = piece in HEY or (piece in HEY_PART and "hey".startswith(trial))
            if hey_ok:
                hey = trial
                index += 1
                if hey in HEY or hey == "hey":
                    commit = index
                    state = "after_hey"
                else:
                    state = "in_hey"
                continue
            if state == "in_hey":
                break
        if state in ("start", "after_hey", "in_zola"):
            trial = zola + piece
            zola_ok = piece in ZOLA or (piece in ZOLA_PART and ("zola".startswith(trial) or trial in ZOLA))
            if zola_ok:
                zola = trial
                index += 1
                if zola in ZOLA or zola == "zola":
                    commit = index
                    break
                state = "in_zola"
                continue
        break
    return tokens[commit:]


def _residue(tokens: list[str]) -> bool:
    if not tokens:
        return False
    piece = _letters(tokens[0])
    if piece in HEY or piece in HEY_PART or piece in ZOLA or piece in ZOLA_PART:
        return True
    return False


def _cut_tokens(stt: ParakeetFinal, pcm: np.ndarray, rate: int, start_s: float, end_s: float, cache: dict):
    a = max(0, int(start_s * rate))
    b = min(pcm.size, int(end_s * rate))
    key = (a, b)
    if key not in cache:
        _times, tokens = stt.token_times(pcm[a:b])
        cache[key] = tokens
    return cache[key]


def main() -> int:
    floor_s = None
    if len(sys.argv) > 1 and sys.argv[1] != "none":
        floor_s = float(sys.argv[1])
    pcm, rate = read_wav(WAV)
    marks = json.loads(MARKS.read_text(encoding="utf-8"))["marks"]
    windows = _windows(marks, pcm.size / rate)
    det = json.loads(DET.read_text(encoding="utf-8"))
    stt = ParakeetFinal(MODELS)
    cache: dict = {}
    full_cache: dict = {}
    for key, payload in det.items():
        for name, offset, do_trim in RULES:
            buckets = {
                "paused_phrase": {"n": 0, "residue": 0, "prefix_miss": 0, "absent": 0, "wrong": 0, "scored": 0},
                "continuous": {"n": 0, "residue": 0, "prefix_miss": 0, "absent": 0, "wrong": 0, "scored": 0},
            }
            for row in payload["detections"]:
                bucket = buckets.get(row["kind"])
                if bucket is None:
                    continue
                bucket["n"] += 1
                window = windows.get((row["kind"], int(row["index"])))
                if window is None:
                    continue
                start_s, end_s = window
                detector = float(row["detector_s"])
                cut = max(start_s, detector - offset)
                if (start_s, end_s) not in full_cache:
                    full_cache[(start_s, end_s)] = _cut_tokens(stt, pcm, rate, start_s, end_s, cache)
                full = full_cache[(start_s, end_s)]
                found = _phrase(full)
                following = found[1] if found else ""
                raw_tokens = _cut_tokens(stt, pcm, rate, cut, end_s, cache)
                tokens = _trim(raw_tokens) if do_trim else raw_tokens
                result = "".join(_letters(token) for token in tokens)
                if do_trim and len(following) >= 3:
                    raw_letters = "".join(_letters(token) for token in raw_tokens)
                    phrase_spellings = HEY | ZOLA | {"heyzola"}
                    if raw_letters.startswith(following) and not result.startswith(following):
                        if following not in phrase_spellings:
                            bucket["wrong"] += 1
                if _residue(tokens):
                    bucket["residue"] += 1
                if len(following) >= 3:
                    bucket["scored"] += 1
                    if not result.startswith(following):
                        bucket["prefix_miss"] += 1
                    if following not in result:
                        bucket["absent"] += 1
            for kind, bucket in buckets.items():
                label = "paused" if kind == "paused_phrase" else "continuous"
                print(
                    f"threshold {key} rule {name} {label} n {bucket['n']} residue {bucket['residue']} "
                    f"prefix_miss {bucket['prefix_miss']} of {bucket['scored']} "
                    f"absent {bucket['absent']} wrong {bucket['wrong']}",
                    flush=True,
                )
    print(f"floor_s {floor_s if floor_s is not None else 'none'} playback_in_file 0", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
