# SP1-T1 — Progress

**Prompt:** v1.1 · SHA-256 `2d9908900d8ef2ea0c2299ce048909d1570d01f6560d8a1133ed7c51b5450258` (verified 2026-11-30)  
**SOP:** v3.0 · full lane · SPEECH1 Track T1  
**Build plan:** `SPEECH1_BUILD_PLAN.md` v1.1 · §Track T1 · PD-01 to PD-07  
**Worktree:** `C:\Users\test\Dev\zola-windows-sp1-t1` · branch `sp1-t1`  
**Guardrails:** G-SCOPE · G-LISTEN-UNCHANGED · G-ONE-VOICE · G-NO-FALLBACK · G-SECRETS · G-PRIVACY · G-IPC · G-ISOLATION · G-INSTALL · G-COST · G-NO-RESTART · G-GATE · G-PUSH · G-STOP · G-ARCH

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | Progress-doc commit `86005bf` on `sp1-t1` from `origin/main` @ `98a579d` |
| 2 Design and install plan | approved | Flags 1–7 and changes A–F. Phase 3 notes: sentence segmentation with the cleaner; `released.reason = truncated` |
| 3 Owner process | done | Owner venv installed. Stop flushes the device. Context renewal and write epoch added. Suite `speech_owner` 24/24. Full gate: every suite PASS. Overall DIRTY (exit 3) on the uncommitted tree. Not promoted. |
| 4 Client wiring | done | Client speaks through the owner. `client_checks` 322 → 341. `zola_workspace` 582 → 583. |
| 5 Review fixes | done | Ledger waits for the line. `client_checks` 341 → 358. `speech_owner` 26 → 27. Owner suite runs with `-B`. |
| 6 Dev smoke (Brian present) | done | Rerun and owner-kill accepted. Voice-down notice only on Stopped or keeps-failing. |
| 7 Commit, merge, closeout | done | Closeout recorded on this tip. Merge SHA is in the final message. No promotion. |

---

## Phase 1 — Setup

### Baselines

| Item | Value |
|------|-------|
| Prompt SHA-256 | `2d9908900d8ef2ea0c2299ce048909d1570d01f6560d8a1133ed7c51b5450258` — **match** (developer-supplied, same message) |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `98a579da42ae5f2e632283b416c7a77d796e5e67` · clean · = `origin/main` |
| `git fetch` | done before the worktree |
| `origin/main` (after fetch) | `98a579da42ae5f2e632283b416c7a77d796e5e67` · `98a579d Merge branch 'sp1-t0' — SP-D18 speech seam` (≥ expected `98a579d`) |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` · detached HEAD @ `345cd2b057a452236de401d3534b8502a7465e8d` · `git status --porcelain` empty · pin match · tag `v2026.9.14` |
| Worktree | `C:\Users\test\Dev\zola-windows-sp1-t1` · branch `sp1-t1` from `origin/main` @ `98a579da42ae5f2e632283b416c7a77d796e5e67` |
| Upstream | `sp1-t1` tracks `origin/main` (created by `git worktree add -b`). Nothing is pushed from this branch. Merges use a detached HEAD and `git push origin HEAD:main`, as in T0. |
| Live checkout after worktree | still `main` @ `98a579d` · clean · not modified |

### Spike folder listing (must not change)

`C:\Users\test\Dev\zola-spikes\speech-spike-2`

| Item | Value |
|------|-------|
| File count (recursive, all files) | 6595 |
| Listing fingerprint | SHA-256 `55a89ca2c304a765f0b7449975895e07630eb009b12c8009ee1fba666144f335` over UTF-8 lines `relative-path\|length`, sorted by full path |
| Source files outside `__pycache__`, `.venv`, `runs` | 171 |
| Part 1 synthesis | `C:\Users\test\Dev\zola-spikes\speech-spike\SPEECH-SPIKE-1_SYNTHESIS.md` · SHA-256 `c15835e777ecb9be725b9c3344c84a3a13adaa255111414bdb29c65fb9fa392e` · 13719 bytes |

Named sources (SHA-256, size, path under the spike):

| SHA-256 | Bytes | Path |
|---------|------:|------|
| `60fc0638ec971937c72d94eb7368a425dd6fada44153c8abbb4cffcd9fc09ad5` | 50256 | `owner.py` |
| `6bc35749ae62800b996be6b0151f7a2b84e084e63a26981911c16b3d3f72a233` | 14182 | `wasapi\render.py` |
| `c3ec1dd4c4b1c65a6481a129958f9dd93ee050052bf79ffd7d86837ce671b3b7` | 2780 | `wasapi\mmcss.py` |
| `96f4bb6f9e2335f1d8a426a3120508361aae8796bb03ba72fae89e78ea52a49c` | 9800 | `adapters\base.py` |
| `6dd4f2df491dfac907738dd6e72358e350066a980be708a55dc2b0dc7cb4caec` | 4214 | `adapters\cartesia.py` |
| `3444cbffe6c1e57770ba521246fef2d7e0bdeaf6af0eb2dad86e44e47df6e293` | 1751 | `common\clock.py` |
| `eb6924d3d26afa094601256766267ee2c2a32aa446bdaa52862b376627726679` | 1485 | `common\events.py` |
| `5d17b6aadc9b51c6ddef78ce1c0b2cf0468d5c520d29dc4046a0731f8c062d31` | 9376 | `common\device_gate.py` |
| `775074e36fd32323031ee8714ace3e10c5459aa0cef9ba27a1732623535faf2e` | 10196 | `runs\phase2_eval\config_frozen.json` |
| `227b9af1eb722217b8856fe118e14c0c422c559e9cbeb7fa97e0cd3587c5008d` | 34549 | `SPEECH-SPIKE-2_Progress.md` |

Top-level entries: `.venv`, `adapters`, `Claude outputs`, `common`, `docs`, `listener`, `models`, `offline_nonblocking`, `runs`, `schedules`, `scripts`, `wasapi`, `__pycache__`, plus the root scripts (`owner.py`, `talkover.py`, and the rest recorded in the listing fingerprint).

### Cartesia characters sent

0 (no synthesis this phase).

### Key-string search

Not yet run (no new logs or command output that could contain a key). Phase 2 reads code and docs only; keys are not opened.

---

## Phase 2 — Design and install plan (STOP)

Worktree tip at the Phase 1 commit: `86005bf` `docs(SP1-T1): progress doc`. This section is uncommitted.
Nothing installed. Cartesia characters sent: **0**. No key file was opened.
Review of 2026-11-30 applied below. Flags 1–7 are approved. Changes A–F replace the earlier queue, supersede, reconnect, pipe-loss, and timeline rules.

Spike listing at the end of this phase: file count **6595**, fingerprint `55a89ca2c304a765f0b7449975895e07630eb009b12c8009ee1fba666144f335` — **unchanged**. `hermes-agent` still detached at `345cd2b057a452236de401d3534b8502a7465e8d`, porcelain empty. Live checkout still `main` @ `98a579d`, porcelain empty.

### 1. Which replies Hermes speaks today

Hermes turn speech is not a client `voice.tts` call. It is the process-global streaming pipeline, armed only when `HERMES_VOICE_TTS=1`.

| Stream | Spoken today in Voice mode? | Condition (file:line) |
|--------|-----------------------------|------------------------|
| Voice-submitted turn | Yes | Same `prompt.submit` as typed (`ChatSocket.cs:310–323`). Hermes `_run_prompt_submit` emits `message.start` then `_start_turn_voice` → `_tts_stream_begin` (`prompt_turn.py:796–820`, `183–187`; `methods_voice.py:95–98`). Client keeps TTS on via `SyncVoiceModeAsync` when `status.Tts == false` (`VoiceController.cs:1622–1630`). `ClockEligible` is `Mode == Voice && _ttsOn == true` (`VoiceController.cs:2030`). |
| Typed turn while Voice mode | Yes | Same RPC and the same TTS arm. `OnTypedSubmit` only cancels a follow-up (`VoiceController.cs:2005–2011`). It does not skip speech. |
| Heartbeat, `/loop`, goal follow-up, notification and bot-DM turns | Yes, **if they fire** while TTS is on | They call `_run_prompt_submit` (`session_notifications.py:158–161`, `198–223`, `372–377`). Same `_tts_stream_begin` gate. Prior Zola smokes recorded heartbeat/loop/goal unarmed; the mechanism still speaks a turn that fires. The owner speaks that same client-visible `message.start` / `delta` / `complete` stream. It does not add a new one. |
| Whole-reply fallback | Yes, only if the stream could not start **and** TTS is on | `prompt_turn.py:344–348`. With TTS off this branch does not run. |
| Clarify question | Yes, and **not** gated by `HERMES_VOICE_TTS` | `SpeakQuestionAsync` when not gated, Voice mode, `_ttsOn == true`, non-empty text (`VoiceController.cs:685–730`) → `SpeakLineAsync` → `voice.tts` (`HermesSpeechEngine.cs:74–86`; `methods_voice.py:765–775`). |
| Proactive / unprompted line | Yes, same ungated `voice.tts` | `ProactiveSpeechSession.cs:227` → `ChatSpeechGateway.SpeakAsync` (`ChatSpeechGateway.cs:86–92`) → `SpeakLineAsync`. D7(a): this path does not arm a follow-up. |
| Text-mode turns | No | `EnterTextModeAsync` sends `voice.toggle off`, which sets `HERMES_VOICE` and `HERMES_VOICE_TTS` to 0 (`VoiceController.cs:1805–1824`; `methods_voice.py:627–648`, `51–53`). |
| Codes (R1) | No, not Hermes | `LocalCodeVoice` / Zira. No `voice.tts` (`LocalCodeVoice.cs:7`). Stays off the owner. |
| `message.interim` | No separate speak | The client has no interim handler. Text that Hermes already put on the TTS queue arrived as `message.delta`. |
| Tool-call events | No | No speech on `tool.start` today. Pre-tool acknowledgement is T4. |

`voice.toggle off` cuts the live stream (`_set_voice_tts(False)` → `_tts_stream_stop`, `methods_voice.py:652–657`). `voice.toggle on` does **not** turn TTS on (`methods_voice.py:627–648`). Action `tts` **flips** TTS (`methods_voice.py:660–664`). The client sends that flip only when a status read says `tts == false`, which turns it on.

### 2. Turning Hermes TTS off (VD-1)

Supported mechanism: keep voice **mode** on (`HERMES_VOICE=1`, so `voice.record` and wake still work) and keep `HERMES_VOICE_TTS` off. There is no "set TTS off" action. The client must status-read and send action `tts` only when the reply says `tts == true`, which flips it off. If a second status read still says `tts == true`, voice output fails closed (no owner audio for that session) and this track stops: two voices would be possible.

`_ttsOn` today is copied from the Hermes status field (`VoiceController.cs:2298`) and is also the "may she speak" flag (`ClockEligible`, `SpeakQuestionAsync` at `700`, clarify capture at `1065`). After this track `_ttsOn` means **Zola wants speech** (Voice mode, not gated off). It is set locally. It is no longer "Hermes TTS is on".

Paths that turn Hermes TTS back on today, and what they do instead:

| Path | Today | T1 |
|------|--------|-----|
| `SyncVoiceModeAsync` `1622–1630` | If `status.Tts == false`, flip TTS **on** | If `status.Tts == true`, flip it **off** and read status again. If already false, send nothing. Then set local speech-wanted. |
| Stop restore `1315–1324` | If speech was on and status says `tts == false`, flip TTS **on** | Do not restore Hermes TTS. After `off` then `on` (recording), if status says `tts == true`, flip it off. `off` then `on` stay, because they keep the recorder. Cancel-follow-up stays **before** the cut (G3, `1250–1262`). |
| Gate open `1507–1516` | If the snapshot had speech and `tts == false`, flip **on** | If the snapshot wants speech and `tts == true`, flip **off**. |
| `RestoreTtsAfterVoiceOnAsync` `1717–1794`, action `SetTts` at `1773` | Drives Hermes TTS toward the pre-gap snapshot | Target for Hermes is always off. Local speech-wanted follows the snapshot. Same-process leftover audio still uses `off` then `on` (`1761–1765`). |
| Reconnect / `SyncVoiceAndWakeAsync` `1636–1662` | Calls the sync above, or the restore | Same off-only rule. |
| `EnterTextModeAsync` | `toggle off` (TTS off with the mode) | Unchanged, plus owner `stop all`. |

The client never calls `voice.tts`. `SpeakLineAsync` on the live engine sends `speak_line` to the owner. `HermesSpeechEngine.SpeakLineAsync` remains in the file and is not the constructed engine (`MainWindow.xaml.cs:184` switches to `OwnerSpeechEngine`).

**Evidence Hermes synthesized nothing.** A config flag or a missing call site is not the proof. Per path:

| Path | Signal that it ran | How the smoke checks it did not |
|------|--------------------|----------------------------------|
| Turn stream (`_tts_stream_begin`) | New `ffplay` child of the serve process, one per sentence (`voice_mode.py` play path; Audit 02). `voice.toggle` status field `tts == true`. | During each smoked reply: status log `tts=false`, and no `ffplay` child of serve. The playback monitor, left attached for comparison only, logs no audio session on serve's pid. |
| Whole-reply fallback (`prompt_turn.py:346`) | Same `ffplay` / speaker path via `_speak_text_with_barge`. | Same no-`ffplay` observation. This branch also requires TTS on, so one disarm covers it. Not separately stimulated if the stream begin is simply off. |
| `voice.tts` (clarify, proactive) | Same playback, and it ignores `HERMES_VOICE_TTS`. | No client invoke of `voice.tts` (grep in Phase 4). No `ffplay` during the clarify and during any unprompted line. |
| Heartbeat / loop / goal / other `_run_prompt_submit` | Same stream. A firing turn also logs `tui prompt accepted` (`prompt_turn.py:809–819`) and a `message.start`. | If no such `message.start` occurs, the path was not exercised: **gap**, same gate as the turn stream, not a separate observation. If one occurs, the no-`ffplay` check covers it. |
| Reconnect / Stop restore | The next turn's `ffplay`, or status `tts=true` after the restore. | Status line after Stop and after the Text-mode round-trip shows `tts=false`, then the next reply has no `ffplay`. |
| Thinking sound / beeps | `start_thinking_sound` runs whenever voice **mode** is on (`prompt_turn.py:188–203`), even if the TTS queue is null. | Profile template has `voice.thinking_sound: false` and `voice.beep_enabled: false` (`VOICE_CONFIG.md:32–33`). Smoke notes any beep. Not her voice. Not an owner path. |

Unobservable without the process check: Hermes does not log "TTS skipped" when the flag is off. The `ffplay` absence plus `tts=false` is the observation.

### 3. Port list (PD-01)

Speaking half only. Each ported file's header names the spike path and the SHA-256 below.

| Spike source | SHA-256 | Becomes | Left out of the port |
|--------------|---------|---------|----------------------|
| `owner.py` | `60fc0638ec971937c72d94eb7368a425dd6fada44153c8abbb4cffcd9fc09ad5` | `speech-owner/owner.py` | Mic, loopback, capture factory, wav dump, run-dir harness. `enable_mic` and `enable_loopback` stay false and the capture methods are not ported. |
| `wasapi/render.py` | `6bc35749ae62800b996be6b0151f7a2b84e084e63a26981911c16b3d3f72a233` | `speech-owner/wasapi/render.py` | — |
| `wasapi/mmcss.py` | `c3ec1dd4c4b1c65a6481a129958f9dd93ee050052bf79ffd7d86837ce671b3b7` | `speech-owner/wasapi/mmcss.py` | — |
| `wasapi/comdefs.py` | `4b1c12e740927f555944204e701f95c519e662449c94596050515199cb90a174` | `speech-owner/wasapi/comdefs.py` | **Flag.** Not in the prompt's named list. `render.py` imports it, and the vtable order is the COM layout. Port the whole file. Capture interface types sit unused until T2. Do not split them in this track. |
| `adapters/base.py` | `96f4bb6f9e2335f1d8a426a3120508361aae8796bb03ba72fae89e78ea52a49c` | `speech-owner/adapters/base.py` | `HoldGate` (fault harness) is not ported. |
| `adapters/cartesia.py` | `6dd4f2df491dfac907738dd6e72358e350066a980be708a55dc2b0dc7cb4caec` | `speech-owner/adapters/cartesia.py` | Key lookup. The spike helper reads a hard-coded stable folder. The port takes the role path from item 11. Model pin and Julia id stay. |
| `common/clock.py` | `3444cbffe6c1e57770ba521246fef2d7e0bdeaf6af0eb2dad86e44e47df6e293` | `speech-owner/common/clock.py` | — |
| `common/events.py` | `eb6924d3d26afa094601256766267ee2c2a32aa446bdaa52862b376627726679` | `speech-owner/common/events.py` | Payloads stay ids, lengths, timings, outcomes. No reply text. |

Left in the spike, not ported: `wasapi/capture.py`, `wasapi/effects.py`, `listener/`, `adapters/replay.py`, `adapters/fake.py`, `adapters/deepgram.py`, `adapters/elevenlabs.py`, `common/device_gate.py` (Realtek-only harness; Zola uses the default console render device), `common/connection_guard.py` (the owner hard-pins `wss://api.cartesia.ai/tts/websocket` and takes no host from config), `common/secrets.py` (hard-codes `ZolaClient`), `common/redact.py`, `common/wavutil.py`, `talkover.py`, `runner.py`, scoring and offline scripts. New tests use a new fake renderer and a fake Cartesia socket, written under `speech-owner/tests/`, not the spike fakes.

`wasapi/comdefs.py` is ported whole (flag 2 approved). Capture vtables stay unused until T2.

### 3b. Speakable text (review change B)

Hermes cleans text before synthesis. The streaming turn path does it **per sentence**, after `SentenceChunker`, and with no length cap:

`stream_tts_to_speaker` → `_speak_sentence` calls `_strip_markdown_for_tts(sentence).strip()` (`tools/tts_tool_speaker.py:311–313`). That name is `prepare_spoken_text(text, max_chars=None)` (`tools/tts_text_normalize.py:217–219`). An empty result is not spoken (`313`). A sentence that matches one already spoken in the same stream is skipped (`314–316`).

`voice.tts` / `speak_text` cleans the **whole line** with the same function before synthesis (`hermes_cli/voice.py:599–607`). The legacy regex list at `voice.py:550–562` runs only if that import fails.

`prepare_spoken_text` (`tts_text_normalize.py:204–214`) is, in order:

| Step | What it removes or rewrites | Lines |
|------|-----------------------------|-------|
| `strip_nonspoken_blocks` | `<think>` blocks, including an unclosed one, and the file-mutation verifier footer | `180–186` |
| `strip_markdown_for_tts` | fenced code blocks (replaced by a space, contents not spoken), images, links (label kept), bare URLs, inline code markers, bold, italic, strike, heading markers, blockquotes, list markers, horizontal rules, table pipes | `54–75` |
| `normalize_symbols_for_tts` | odd spaces, minus and ellipsis, temperatures and degree units, km/h, mm, cm, m, "per", currency, percent, bullets, arrows, emoji and variation selectors | `91–123` |
| `smooth_whitespace_for_tts` | heading fold-in, line pauses, collapsed whitespace | `126–165` |
| `flatten_newlines_for_payload` | newlines become sentence breaks on one line | `189–201` |

Source file at the Hermes pin: `tools/tts_text_normalize.py`, SHA-256 `b9f505432c55080ba50f0ae7d7ddba0ad059228ce8a403b72cc219002e7fd974`.

The spike did **not** do this. `CartesiaAdapter.send_text` sends the transcript it is given (`adapters/cartesia.py:62–65`). Spike "strip" helpers are listener-hypothesis filters in the trial scripts, not TTS cleaning.

The owner applies this same pipeline, copied into `speech-owner` (not imported from Hermes). Turn deltas are cleaned per sentence, as `tts_tool_speaker.py:311` does, including the empty-sentence skip and the duplicate-sentence skip. A `speak_line` is cleaned as one line, as `voice.py:599–607` does. The client still sends the raw reply text; the screen text is not the cleaned text. Invented-text tests compare owner output to the Hermes function's output on the same strings. A reply or line that is empty after cleaning completes with `frames_submitted = 0` and `frames_played = 0`, emits `safe_to_listen`, and releases normally (`completed`).

**Phase 3 note.** Sentence segmentation is ported with the cleaner, from `SentenceChunker` in `tools/tts_streaming.py` (SHA-256 `1b07d39f6988eda4899312f32a1f4f96973d6ab938a22280cb0dbd84cf72f1a0`, lines 62–96) and the speak loop in `tools/tts_tool_speaker.py` (SHA-256 `e507d7cd10b07819ebb8bb6caf838c4e299f334de48ed8a5680fb739c3979ddc`, lines 305–336), both at pin `345cd2b`. That is the feed, the 0.5 s idle flush when the buffer is longer than 100 characters, the flush on end, the empty skip, and the duplicate skip. Headers on `speech-owner/spoken.py` and `speech-owner/spoken_text.py` name those paths and hashes. A fake test splits a fenced code block and a URL across several deltas; neither is spoken. The spoken result is the same string Hermes produces for that stream.

Spike outcome names on the wire become the PD-07 names: spike `complete` → `completed`; spike `cancelled` → `partial` (frames kept). `failed` stays `failed`.

Pinned from the spike, not from a Zola config file: voice `273f9ef7-9fc2-4def-88bb-ab108c6249ca`, model `sonic-3.6-2026-08-27`, Cartesia version header `2026-08-14`, PCM s16le 24000 Hz mono, post-speech tail **220 ms**, prebuffer **150 ms**, drain-idle / `no_final_marker` timeout **5.0 s** of device-idle time (`owner.py:26–29`, `134`). Drain is `IAudioClock` position ≥ frames written. Padding is a cross-check only (`render.py` drain rule).

### 4. IPC (PD-04)

Role-bound pipe, local only: `\\.\pipe\Zola.SpeechOwner.stable` and `\\.\pipe\Zola.SpeechOwner.dev`.

ACL matches the phone pipe's rule (`hermes-plugins/zola_phone/keys.py:40–49`, `serve.py:61–76`): owner is the current user, DACL allows that SID only, `PIPE_REJECT_REMOTE_CLIENTS`, first-instance flag. No `Everyone`. No network. Implemented with ctypes in the owner so **pywin32 is not a dependency**.

Framing: one UTF-8 JSON object per line, field `v` = `1` on every message. Maximum message **65536** bytes (phone buffer size). Oversize or malformed: connection drop for that message, log `kind`, `bytes`, and `id` only, reply not spoken.

Client checks it is the process it started: `owner_ready.pid` must equal the spawned pid, and `GetNamedPipeServerProcessId` must equal that pid. A mismatch closes the pipe and fails closed.

**Bounds (review change A).** The spike does not fail a reply for having more than 2 s of audio.

- The 2 s figure is the WASAPI shared-mode buffer (`WasapiRenderer`, `buffer_duration_s=2.0`, `wasapi/render.py:51`, applied at `106–110`). `write()` blocks while `GetCurrentPadding` leaves no free frames, sleeps 5 ms, and raises `TimeoutError` only after **30 s** (`199–236`). A full device buffer is back-pressure, not a failed reply.
- PCM from Cartesia is put on an unbounded `asyncio.Queue` (`owner.py:104`, `put_nowait` at `501`). The spike never pauses the websocket.

T1 keeps that blocking device write. It adds flow control in front of it, because Cartesia generates faster than real time and an unbounded queue would hold the whole reply:

- High water **4 s** of PCM not yet written (192000 bytes at 24000 Hz s16le). Low water **1 s** (48000 bytes). At high water the owner stops sending text and stops reading the websocket. At low water it resumes. Not reading the socket is TCP back-pressure on Cartesia.
- Memory cap, only if that pause cannot hold the buffer: a 32000-character reply at a slow **8 characters per second** is `32000 / 8 * 24000 * 2` = **192000000** bytes. The next PCM chunk that would pass that cap fails the reply `backpressure`. There is no retry. A normal long reply never reaches it.
- Text is bounded by **characters**, not by message count. There is no 64-message limit. The running total is 32000 characters per reply (length only in the log). Further deltas are dropped and the reply still completes. That drop is not `backpressure`. **Phase 3 note:** `released.reason` is `truncated` and the outcome stays `completed`. The timeline logs `text_dropped` with that reason.

A fake test feeds audio faster than the fake clock drains, holds more than 2 s buffered, and still completes.

Client → owner:

| type | fields |
|------|--------|
| `begin_reply` | `v`, `generation`, `reply_id` |
| `text_delta` | `v`, `generation`, `reply_id`, `text` |
| `reply_complete` | `v`, `generation`, `reply_id` |
| `speak_line` | `v`, `generation`, `line_id`, `purpose` (`clarify` or `proactive`), `text` |
| `stop` | `v`, `generation`, `id` (`reply_id`, `line_id`, or `all`) |
| `shutdown` | `v`, `generation` |

Owner → client:

| type | fields |
|------|--------|
| `owner_ready` | `v`, `generation`, `pid`, `role` |
| `speaking_started` | `v`, `generation`, `id` |
| `playback_finished` | `v`, `generation`, `id` (drain, before the 220 ms tail) |
| `safe_to_listen` | `v`, `generation`, `id` |
| `released` | `v`, `generation`, `id`, `outcome`, `frames_submitted`, `frames_played`, `reason` |
| `mouth` | `v`, `generation`, `id`, `level` (0..1, about every 33 ms while audible) |
| `owner_error` | `v`, `generation`, `kind`, optional `id` |

`text` is the only content field. It exists on `text_delta` and `speak_line` only. Logs of those messages store `chars`, never `text`.

### 5. Reply identity, ordering, outcomes

Every id the client matches is the pair **(owner generation, reply or line id)**. `owner_ready.generation` changes on every owner process start. An event whose generation is not the current one is dropped and logged (`stale_generation`). It cannot open the mic.

The client mints `reply_id` at `message.start` (`MainWindow.xaml.cs:1168–1195` → `OnTurnStarted`). Deltas (`OnMessageDelta`) and `reply_complete` use that id. A delta after `stop` or after `reply_complete` is dropped by id (`audio_dropped` / `text_dropped`). Reordered events for an id already `released` are dropped.

**Supersede (review change C).** One render stream. What a new id does depends on what it is. Today's behaviour first:

| Case | Today | T1 |
|------|--------|----|
| New user turn, `session.interrupt`, Stop, interrupted complete | A new turn's `_tts_stream_begin` calls `_tts_stream_stop` before starting another stream (`methods_voice.py:106`). Stop sends `voice.toggle off`, which also stops the stream (`652–657`). `session.interrupt` is `MainWindow.xaml.cs:1104–1110` / `ChatSocket.cs:329–337`. | `stop` the active id. It releases `partial` and does not emit `safe_to_listen`. |
| Clarify `speak_line` during that same turn's reply | `SpeakQuestionAsync` does not wait for the reply to finish. It calls `SpeakLineAsync` immediately (`VoiceController.cs:721–730`). `voice.tts` starts `_speak_text_with_barge` (`methods_voice.py:765–775`, `262–278`) and does **not** call `_tts_stream_stop`. The question is a second speak, started at once, overlapping the reply. | Queued behind that reply on the **same** stream. The reply plays out, then the line. The reply's drain does **not** raise `PlaybackFinished` and does **not** open a follow-up or the clarify capture. Accepting the line cancels any follow-up already armed. A later `message.complete` for that turn does not arm a new follow-up while the line is queued or playing (guard at the existing arm site; the 0.5 s rule itself is not rewritten). Only the clarify line's `safe_to_listen` opens the clarify capture, with no extra 0.5 s (flag 4). Mouth and HUD stay up across the handoff. |
| Proactive `speak_line` while any reply or line is active | It does not speak over her. `LocalGate` returns `turn` while a turn is in flight (`ProactiveDeliveryCoordinator.cs:481–483`, also `AfterSnapshot` `99–101`) and `playback` while playback is set (`486–488`). `Deny` (`427–434`) stops before claim, so the item is not marked delivered and the next poll can try again (`PollSeconds` 20). If `SpeakAsync` returns false after a claim, `AfterSpeak` records `delivery_uncertain` / `voice_tts_refused` (`204–219`). | The client keeps those gates. If a `speak_line` still arrives, the owner returns `owner_error kind=busy` and does not queue it. `SpeakAsync` returns false, so `AfterSpeak` records uncertain (not delivered) and the existing retry/hold rules stay. |

Only the id that is allowed to release listening can. A `safe_to_listen` for any other id or generation is dropped.

Outcomes (A07 §10.5 / Audit 06 §3; proactive store keeps P9's two values in `SpeechConstants.cs:58–59`):

| Owner outcome | When | Proactive ledger (P9-D11) | Ordinary reply |
|---------------|------|---------------------------|----------------|
| `completed` | Final marker, drain, 220 ms tail, then `safe_to_listen`. `frames_played` caught the submitted frames. | `delivered` | Timeline only. No new ledger. |
| `partial` | Stop, Esc, a new user turn, `session.interrupt`, or a client reconnect `stop`. `frames_played` ≤ `frames_submitted`. No `safe_to_listen`. | `delivery_uncertain` (the store has no `partial`; push-to-talk already records uncertain) | Timeline with both frame counts. |
| `failed` | Cartesia or network error, device loss, drain-idle timeout, or the memory cap. No `safe_to_listen`. | `delivery_uncertain` if any frame was submitted, otherwise the existing not-delivered failure path | Timeline `reason` only. |
| `uncertain` | Owner killed after `speaking_started` and before `released`. | `delivery_uncertain` | Timeline. |

`frames_submitted` is what the owner wrote to the device. `frames_played` is the device-clock position at stop or drain.

### 5b. Listening outcome for every way a reply ends

Pending follow-up or clarify capture: **released** (may open), **cancelled** (must not open), or **held** (not this track's job to open or cancel).

| Ending | Capture | Proof her audio stopped |
|--------|---------|-------------------------|
| Natural completion of the id that is allowed to release | **Released.** Follow-up: after that id's `safe_to_listen` and the existing 0.5 s quiet rule. Clarify: after the clarify line's `safe_to_listen` only, no extra 0.5 s. A reply with a clarify line queued behind it does not release. | `playback_finished` then `safe_to_listen` for that generation and id. `frames_played` covers `frames_submitted`. Zero-frame cleaned-empty replies still take this row. |
| Stop or Esc | **Cancelled** before the cut (G3, `CancelFollowUp` at `VoiceController.cs:2908–2917` bumps `_followUpGeneration`) | Owner `stop`, then `released` `partial`. Late chunks for that id are dropped and cannot resume. |
| New turn or `session.interrupt` | **Cancelled** for the old id. The new id is a new reply. | `stop` of the old id, `released` `partial`, no `safe_to_listen` for the old id. |
| Cartesia or network failure before or during audio | **Cancelled** (fail closed) | `released` `failed`. No `safe_to_listen`. |
| Device loss mid-reply | **Cancelled** | `released` `failed` reason `device`. Next reply opens the current default device. |
| Drain-idle timeout (5 s device-idle after `end`, no final marker) | **Cancelled** | `released` `failed` reason `no_final_marker`. |
| Owner process exit mid-reply | **Cancelled**. No automatic capture. Wake word and the mic button work only after the client has seen the process exit. | `Process.HasExited`. Outcome `uncertain` if audio had started and no `released` arrived. |
| Pipe loss while the process is still running (review change E) | **Cancelled**. The client kills the owner (job object, or `Kill` if the job did not take it) and waits until `HasExited` (same 5 s wait as `SupervisedPython.KillChild`). Her audio is not treated as stopped before that. | `HasExited` after the kill. Mic stays closed until then. |
| Owner restart | **Cancelled** for the old generation. Events from the old generation are dropped. | New `owner_ready` generation. Old generation cannot match. |
| Client reconnect to serve (review change D) | **Cancelled.** The outage path already invalidates capture (`InvalidateCaptureForOutage`). The client also sends owner `stop` for the active id immediately, outcome `partial`. It does not leave the owner on the 5 s `no_final_marker` timeout. Hermes TTS is forced off again. The owner process keeps running. | `released partial` for that id, then status `tts=false`. |

No estimate, monitor callback, stale event, or timeout opens a capture while an owner reply is active. The way that stays true **without editing** `RunReplyFollowUpReleaseAsync` is in item 6.

### 5c. Timeline per reply

Logged as fields only (no text). **Review change F:** every stamp is converted to one clock, QueryPerformanceCounter, before any gap is computed. The owner already reads QPC (`common/clock.py`). The device clock's position time is converted into that same QPC domain the way the spike converts `qpc_100ns`. The client stamps `message.start` and `follow_up_open` with QPC, not UTC. UTC may still be written beside a stamp for a person reading the log. Median and worst use the QPC differences only.

| Stamp | QPC source |
|-------|------------|
| `message.start` | client QPC |
| `first_audio_submitted` | owner QPC, first PCM handed to the renderer |
| `first_audible` | device clock converted to QPC, when position passes the reply base |
| `last_frame_submitted` | owner QPC |
| `playback_finished` | device clock converted to QPC, at drain |
| `safe_to_listen` | `playback_finished` + 220 ms, same domain |
| `follow_up_open` | client QPC when the existing release calls the capture start |

The smoke reports `follow_up_open − safe_to_listen` (the 0.5 s quiet rule lives in this gap): median and worst. `message.start` to `first_audible` is the same pair of QPC stamps.

### 6. The seam

`OwnerSpeechEngine` implements `ISpeechEngine`. Capture and wake members delegate to the existing `HermesSpeechEngine` unchanged: `StartCaptureAsync`, `StopCaptureAsync`, `ArmWakeAsync`, `DisarmWakeAsync`, `PauseWakeAsync`, `ResumeWakeAsync`, `GetWakeStatusAsync`, and the four Hermes events (`VoiceStatusChanged`, `VoiceTranscriptReceived`, `VoiceInterrupted`, `WakeDetected`).

Speaking members:

| Member | Owner behaviour |
|--------|-----------------|
| `SpeakLineAsync` | `speak_line`. `Ok` when the owner queued a clarify line. `Ok` false on proactive `busy`, which is `AfterSpeak` → `delivery_uncertain` (`ProactiveDeliveryCoordinator.cs:217–219`). Does not call Hermes. The T0 limitation (the interface still uses `ChatSocket.RpcReply`) stays. |
| `SetVoiceOutputAsync` | Still Hermes `voice.toggle` `on`/`off` (recording). |
| `GetVoiceOutputStatusAsync` | Still Hermes status (the `tts` field is the disarm evidence). |
| `SetSpokenRepliesAsync` | Sent only by the off-only rule in item 2. Not a "turn speech on" call anymore. |
| `PlaybackStarted` | Raised when the active id is accepted (`begin_reply` / `speak_line`), so a bout exists before audio. |
| `PlaybackFinished(Natural)` | Raised only for the `safe_to_listen` that is allowed to release (the reply, or the clarify line if one was queued behind that reply). Not raised for the reply's drain while a clarify line is still queued. |
| `PlaybackFinished(Forced)` | Raised only **after** `CancelFollowUp` / `AbandonPendingQuestion`, for stop, failure, and supersede. |
| `IsPlaybackMonitorAvailable` | True while this owner generation is up. False when the owner is down (estimate must not run in that gap; the capture is already cancelled). |
| `IsPlaybackAudible` | True from `speaking_started` until `safe_to_listen` or `released`. |
| `LastBoutStoppedUtc` | Time of the last `safe_to_listen` or `released`. |

One bout from accept until the releasing `safe_to_listen` (natural) or `released` (anything else). A clarify line queued behind its reply stays inside that same bout. Sentence gaps do not end it.

**VoiceController's follow-up rules are not edited.** `FollowUpPostBoutQuietSeconds` (0.5) still runs in `WaitReplyBoutsThenOpenAsync` (`VoiceController.cs:3262–3308`) after a **natural** `PlaybackFinished`. That is safe because:

- `IsPlaybackMonitorAvailable` stays true while the owner is up, so the monitor-unavailable estimate (`3088–3110`) does not run.
- `PlaybackStarted` at accept completes the bout-start wait inside the 5.3 s startup window (`ReplyBoutStartupWindowSeconds`, `49–56`). The no-bout estimate (`3128–3171`) does not win.
- Natural completion is the only `PlaybackFinished` that reaches the quiet-then-open branch.
- Every other ending calls the existing `CancelFollowUp` (`2908–2917`), which bumps `_followUpGeneration` and `ClearReplyFollowUpRelease`, **before** any `Forced` signal. `IsReplyReleaseCurrent` (`3071–3073`) then fails, so the forced-estimate branch (`3228–3258`) cannot open a capture.
- A `safe_to_listen` for any other id or generation is dropped before it becomes `PlaybackFinished`.

Clarify uses the existing question wait (`WaitForQuestionReleaseThenCaptureAsync`), which opens the answer capture on a natural bout stop and does **not** add the follow-up's extra 0.5 s (`937–944`, then `OpenClarifyAnswerCaptureAsync`). Approved (flag 4): that is today's behaviour; the prompt's wording was too broad. `PlaybackStarted` for the question is raised when the line is queued, so the 5.3 s no-bout estimate does not open the clarify capture during the rest of a long reply. `PlaybackFinished(Natural)` waits until that line's `safe_to_listen`.

D7(a) stays: a proactive `speak_line` drives mouth, HUD, and the ledger, and does not arm a follow-up. The 2 s echo tail stays.

### 7. Presence and HUD (SP-D19)

Today: `TtsPlaybackMonitor` watches ffplay sessions under serve → segment start/stop → `PresenceAnimator.OnPlaybackBoutStarted` (`561`) → `MouthController`, and `MainWindow` forwards bout start/stop into the engine (`MainWindow.xaml.cs:210–211`). HUD Speaking and Stop use `_voice.Speaking` and `CanStopSpeaking` (`VoiceController.cs:432–440`, `MainWindow.xaml.cs:2177–2179`). `Speaking` is the word-clock estimate **or** the reply-release arm, so it is true before any audio.

T1:

- Mouth moves from `speaking_started` until `safe_to_listen` / `released`. The owner sends `mouth.level` about every 33 ms (`PresenceLife.DefaultSpeakingTickIntervalMs`) from renderer PCM RMS. The animator treats a non-zero level as the segment that today comes from the monitor. Level 0 while the bout is open is a pause, not the end.
- HUD Speaking and `CanStopSpeaking` follow the owner bout (accept → released), not the word clock. Stop is available as soon as the reply is accepted, including before the first sample. The word clock still updates the timeline estimate. It does not set `Speaking` and it does not arm listening.
- The ffplay monitor stays running and logs comparison lines only (session present/absent, pid). It no longer raises `PlaybackBoutStarted` / `Stopped` and it no longer feeds the mouth. Unplugging that forward is the presence change.

### 8. Supervision and failure (SP-D11)

`SpeechOwnerProcess` follows `PhoneProcess` / `SupervisedPython`: start with the client (`App.xaml.cs` next to phone and watcher), job object kill-on-close, latch, restart policy **3 attempts / 10 minutes** then keeps-failing, backoff **2 s** (`SupervisionConstants.cs:6–8`). It does **not** use `HermesLaunchResolver` or the Hermes venv. The interpreter is the fixed path in item 12. Arguments: `--role` and `--data-root` only. The key is not an argument.

Role binding: data root, log folder, key path, and pipe name come from `ClientPaths` for the running role (`ClientFolderStable` / `ClientFolderDev`, `ClientPaths.cs:12–13`, `38`, `53`). Dev never receives stable's data root.

Owner down or keeps-failing: no fallback voice. The existing Core Systems row is already labelled `VOICE` (`SystemsCopy.cs:11`, `181–186`) and today means Hermes voice availability (`Unavailable` / `Outage`). Approved (flag 3): keep the label; when the owner is down show state `NO SPEECH` (level Down); while the supervisor is restarting show `RESTARTING`. One conversation line, once, until the next `owner_ready`, via the same system bubble as the lost-turn notice (`MainWindow.xaml.cs:1383`). The words are: "My voice isn't working right now — I'll answer here in text." Not spoken aloud.

A reply in progress when the owner dies: item 5b, crash row. When the owner is back, the next `message.start` or `speak_line` speaks. The interrupted reply is not retried.

### 9. Stop / Esc (SP-D14)

Stop and Esc call owner `stop` for the active id (or `all` if a proactive line is the active id). Queued audio for that id is dropped. Outcome `partial` with both frame counts. `CancelFollowUp` runs first, as today, then the owner stop. Hermes `voice.toggle off` then `on` stay so the recorder comes back. The TTS **restore** step does not.

Unprompted lines: `CanStopSpeaking` is true for an active proactive bout, so Stop/Esc cut them too (KI-S51F-STOP). The mic button is unchanged (`ToggleCaptureAsync`, `1859`). It still does not itself send owner `stop` except where proactive delivery already cancels a line on push-to-talk (`1869–1870`), which now also `stop`s that line id.

Late Cartesia chunks after cancel: the adapter cancel plus the id check (`owner.py` rule: any other or closed id → `audio_dropped`, never played). A chunk that arrives after `released` cannot open a new stream for that id.

**Pass mark proposed:** from the Stop or Esc timestamp already logged (`stop_speaking requested`) to the last non-silent sample at the speaker, **≤ 150 ms**. The spike measured owner stop about **2.5 ms** and loopback silence about **76–78 ms** after cancel (Part 1 F4). 150 ms is that speaker figure plus margin. Owner `released partial` must be logged, and no later sample for that id. Measurement is the device clock plus, in the smoke, a loopback check if Brian wants it; the client log alone cannot hear the speaker.

### 10. Devices (SP-D15)

Each `begin_reply` / `speak_line` opens one WASAPI render stream on the **default console render device** at that moment. Laptop speakers. No Bluetooth work.

Device loss mid-reply: `released failed` reason `device`, capture cancelled (item 5b), stream closed. The next reply opens whatever is the default then. A default-device change between replies is the same open path. A change during a reply fails that reply rather than migrating the stream. No hang: the drain wait also ends on device error.

### 11. Keys and guard rows (PD-05, SP-D16)

| Role | Key path | This phase |
|------|----------|------------|
| stable | `%LOCALAPPDATA%\ZolaClient\secrets\cartesia_api_key.txt` | Exists, size > 0. Contents not read. |
| dev | `%LOCALAPPDATA%\ZolaClient-dev\secrets\cartesia_api_key.txt` | Brian ran the copy. Confirmed 2026-11-30: file exists, size > 0. Not opened. |

The owner reads that file itself, from the role data root, UTF-8, stripped. Missing or empty → `owner_error kind=key`, process exits, voice fails closed. The path is never logged. The value is never logged, never put on a command line, and never sent to the client.

**Guard file.** The Deepgram rows are not in a profile template. They are `hermes-plugins/zola_workspace/guards.py` `evaluate_deepgram_key` (`661–673`), tools `terminal`, `read_file`, `write_file`, `patch`. The regex is `(?i)(?:zolaclient[/\\]+secrets|deepgram_api_key)` (`35`). That already matches `ZolaClient\secrets\...`. It does **not** match `ZolaClient-dev\secrets\...` (`-dev` sits between the folder name and the slash) and it does not match the bare name `cartesia_api_key.txt`.

**Approved (flag 1).** Add `cartesia_api_key\.txt` and `zolaclient-dev[/\\]+secrets` to that same block message and the same four tools, plus the matching cases in `hermes-plugins/zola_workspace/tests/test_p9_fix_tts.py`. No other plugin edit. No profile yaml edit. The `zola_workspace` floor rises with the new cases and is called out at the Phase 4 STOP.

The running dev profile loads a **copy** of the plugins. **Approved (flag 7):** run `tools/dev/Sync-DevPlugins.ps1 -From <worktree>\hermes-plugins` before Phase 6, not now. Stable's profile is not synced (no promotion).

### 12. Install plan (G-INSTALL)

**Approved (flag 5).** Not installed yet. Phase 3 runs the setup script and reports the freeze.

| Item | Choice |
|------|--------|
| Interpreter | uv CPython **3.12.14** (same as the spike venv and the Hermes venv on this machine). |
| Environment | `%LOCALAPPDATA%\ZolaSpeechOwner\venv` — outside the repo, **role-independent**. Packages are not data. Role binding is the data root, the pipe, and the key. |
| How the client finds it | Fixed path `%LOCALAPPDATA%\ZolaSpeechOwner\venv\Scripts\python.exe`. No setting. |
| If it is missing | Supervisor logs `resolve_failed`, latch stopped, VOICE row `NO SPEECH`, the one conversation line. No fallback. No install at runtime. |

Direct dependencies, pins taken from `speech-spike-2/requirements-lock.txt` except pytest (the spike venv has no pytest; its checks are scripts):

| Package | Version | Why |
|---------|---------|-----|
| `websockets` | `17.4` | Cartesia WebSocket (`adapters/cartesia.py`) |
| `numpy` | `2.5.5` | PCM level / buffer math the owner already uses |
| `comtypes` | `1.5.0` | WASAPI (`wasapi/comdefs.py`) |
| `pytest` | `8.3.5` | Owner unit tests. Approved pin. |

No STT, no sherpa, no onnxruntime, no faster-whisper, no torch, no Deepgram, no pywin32. Transitive packages are whatever those four require; the setup script writes them into `speech-owner/requirements.lock` and the Phase 3 STOP reports the freeze. Nothing is installed into the Hermes venv or system Python.

Setup script `speech-owner/setup.ps1`, run only after this list is approved:

1. Require `uv` on PATH (already present: WinGet `astral-sh.uv`).
2. `uv venv --python 3.12.14` at the path above. A CPython download, if uv does not already have 3.12.14 cached, happens here and only here.
3. `uv pip install` the four pins into that venv.
4. `uv pip freeze` → `speech-owner/requirements.lock`.
5. Print the interpreter path and the package versions. Do not print any secrets path contents.

### 13. Tests

**Owner pytest** (new gate suite `speech_owner`, floor = the number of tests once written, raised only by the gate's floor update on a commit). Fake renderer (device clock the test advances) and fake Cartesia (scripted chunks / errors). No real device and no network, except the two marked local-only below, which are not in the gate.

| Test | Real device or network? |
|------|-------------------------|
| `safe_to_listen` only after drain + 220 ms | Fake |
| Drain-idle 5 s → `failed` `no_final_marker`, and the idle clock pauses while audio is still playing | Fake |
| `stop` → `partial` with `frames_submitted` and `frames_played`, no `safe_to_listen` | Fake |
| Late text or audio after cancel dropped by id | Fake |
| Device loss → `failed`, next reply opens again | Fake |
| Cartesia error → `failed`, no second connect | Fake |
| Key value never appears in a log line (fixture key is a fake string) | Fake |
| Audio emitted faster than the fake clock drains, more than 2 s buffered, reply still `completed` | Fake |
| Memory cap exceeded → `failed` `backpressure`, and no second connect | Fake |
| Deltas past 32000 characters dropped; the reply still completes with `released.reason = truncated` | Fake |
| Invented markdown, code block, link, and emoji clean to the same string as Hermes `prepare_spoken_text` | Fake |
| A code block and a URL split across deltas are not spoken | Fake |
| Empty after cleaning → `completed`, zero frames, `safe_to_listen` still emitted | Fake |
| New user turn, interrupt, or stop cancels the active id; a clarify line queues behind the reply; a proactive line while active is `busy` | Fake |
| Stale generation or wrong id: `safe_to_listen` dropped | Fake |
| Oversize and malformed IPC messages rejected, log has lengths only | Fake |
| Default-device render open and a loopback Stop timing | **Local-only**, Phase 6, not the gate |
| Live Cartesia (pinned model, Julia, character count) | **Local-only**, Phase 6 smoke and only if Brian approves a live call |

**Client checks** (new, in `Zola.Client.Checks`): follow-up and clarify open only after the active id's `safe_to_listen` (clarify: after the natural bout, as today); every row of item 5b; no `voice.tts` invoke from the owner engine; owner down → fail closed and one notice; presence/HUD read owner events; the spoken set is item 1 (voice and typed turns, clarify, proactive; not text mode; not codes; heartbeat only when a `message.start` actually arrives).

**Existing checks.** Searched `Zola.Client.Checks` for monitor-release assertions (`PlaybackFinished`, `no_bout_estimate`, `follow_up_release`, bout quiet). **None.** T0 left that as gaps G1–G3 (`SP1-T0_Progress.md` Phase 3) because the decision code is inside `VoiceController` and was not extracted. Those gaps stay gaps until the new client checks above. Nothing is deleted or weakened.

These existing checks mention playback and **stay as they are** (they drive a fake gateway, not Hermes TTS):

| Check | Asserts | T1 |
|-------|---------|----|
| `echo haystack and playback guard` | Echo haystack, not the monitor | Unchanged |
| `push to talk during tts stops and records uncertain` | Proactive outcome `delivery_uncertain` | Unchanged. Matches the partial → uncertain map. |
| `stamp during playback is never delivered` | A stamp mid-playback is not `delivered` | Unchanged |
| `crash after dispatch is not spoken again` | No second speak; uncertain | Unchanged |
| `proactive method names match the contract` | `proactive.*` names in the gateway source | Unchanged, unless a rename is forced. No rename is planned. |

`client_checks` floor is **322**. It rises only if the new checks land and the gate's floor update is committed with them. New suite `speech_owner` gets its own floor. `zola_workspace` is **582** today. The approved guard tests raise that floor. The Phase 4 STOP names the old floor, the new floor, and the new cases.

### 14. Files to change

| File | Expected size | Listening risk |
|------|---------------|----------------|
| `speech-owner/**` (new) | Port plus IPC, tests, setup, lock, README. Owner module on the order of the spike's speaking half (hundreds of lines, capture removed). | None. No mic. |
| `Speech/OwnerSpeechEngine.cs` (new) | ~400–700 lines | Delegates capture and wake. The only listen effect is which signal becomes `PlaybackFinished`. |
| `SpeechOwnerProcess.cs` (new) | ~250–400 lines | None. |
| `VoiceController.cs` | TTS off-only at the four sites in item 2; `Speaking` from the owner bout; `CancelFollowUp` on non-natural owner outcomes. Follow-up quiet rule **not** edited. | The disarm edits sit next to recording toggles. Capture start/stop call sites stay. Diff of those call sites against `98a579d` must show no capture-argument change. |
| `MainWindow.xaml.cs` | Construct `OwnerSpeechEngine`; forward deltas by reply id; one system line; stop forwarding monitor bouts into the engine. | Transcript admission unchanged. |
| `Speech/ChatSpeechGateway.cs`, `ProactiveSpeechSession.cs` | `SpeakAsync` goes to `speak_line`. Claim, stamp, and D7(a) order unchanged. | Proactive must not arm a follow-up. |
| `Presence/PresenceAnimator.cs` | Mouth from `mouth.level`. Monitor logs only. | Bout events no longer come from ffplay. |
| `Speech/SystemsCopy.cs` | New state words on the existing VOICE row. | None. |
| `App.xaml.cs`, `ClientPaths.cs` | Start the owner; role-bound key path `secrets\cartesia_api_key.txt`. | None. |
| `Zola.Client.Checks/**` | New checks. Existing playback checks unchanged. | None. |
| `tools/test-gate/Suites.psd1`, `floors.json` | Register `speech_owner`. | None. |
| `hermes-plugins/zola_workspace/guards.py` and `tests/test_p9_fix_tts.py` | Approved. Cartesia rows only. | None. |
| This progress doc | This file. | None. |

Not touched: `hermes-agent`, other plugins, `android-companion`, `tools/stable`, `tools/dev` (the sync script is listed, not edited), lore other than this doc, the live and dev profiles on disk.

### Decision flags

All seven are approved. Recorded here so Phase 3 does not re-open them.

1. **Guard edit approved.** `guards.py` + `test_p9_fix_tts.py`, Cartesia rows only. `zola_workspace` floor rises with the new cases; call it out at Phase 4.
2. **`wasapi/comdefs.py` whole — approved.** Capture vtables unused until T2.
3. **VOICE row `NO SPEECH` / `RESTARTING` — approved.** Conversation line, once, not spoken: "My voice isn't working right now — I'll answer here in text."
4. **Clarify opens on `safe_to_listen` without the extra 0.5 s — approved.** Today's behaviour. The prompt's wording was too broad.
5. **Install list approved** as item 12. Report the freeze at Phase 3.
6. **Dev key.** Brian ran the copy. Exists, size > 0. Not opened.
7. **Dev plugin sync approved** before Phase 6. Not run now.

Review changes A–F are in items 3b, 4, 5, 5b, 5c, and 13. Phase 3 notes (sentence segmentation, `truncated`) are in items 3b, 4, and 13.

### Cartesia characters sent

0.

### Key-string search

Command output this phase: paths, lengths-as-boolean (`size_gt_0`), file hashes of source, Python versions. **0** key-like strings. The key file was not opened.

---

## Phase 3 — Owner process

### Install

`speech-owner/setup.ps1` ran on 2026-11-30. uv used the cached CPython 3.12.14. Nothing was installed into the Hermes venv or system Python.

| Item | Value |
|------|--------|
| Interpreter | `%LOCALAPPDATA%\ZolaSpeechOwner\venv\Scripts\python.exe` |
| Python | 3.12.14 |

Freeze written to `speech-owner/requirements.lock`:

| Package | Version |
|---------|---------|
| colorama | 0.4.6 |
| comtypes | 1.5.0 |
| iniconfig | 2.3.1 |
| numpy | 2.5.5 |
| packaging | 26.4 |
| pluggy | 1.7.0 |
| pytest | 8.3.5 |
| websockets | 17.4 |

Direct pins match the approved list. The other four are what those pins require.

### Owner

`speech-owner/` holds the ported spike speaking files (headers name the spike path and SHA-256), the Hermes cleaner and `SentenceChunker` (headers name the Hermes path and SHA-256 at `345cd2b`), the IPC server, and the reply engine. Tests are fakes: no WASAPI device and no Cartesia connection. The gate suite is `speech_owner`, kind `owner_unittest`, floor **16**, run with the owner venv rather than the Hermes venv.

`released.reason` is `truncated` when characters past 32000 are dropped. Outcome stays `completed`. The timeline event is `text_dropped`.

### Cartesia characters sent

0. No live synthesis.

### Key-string search

Owner tests use the fixture string `fixture-cartesia-key-value` and assert it is absent from logs. The real key file was not opened. **0** key-like strings in command output.

### Gate

Ran `tools/test-gate/Run-TestGate.ps1` in the worktree before this phase's commit. The tree was dirty. Zola was running, so the owner was not started or stopped.

| Suite | Result | Passed | Floor |
|-------|--------|-------:|------:|
| client_checks | PASS | 322 | 322 |
| stable_scripts | PASS | 54 | 54 |
| dev_tools | PASS | 16 | 16 |
| zola_workspace | PASS | 582 | 582 |
| zola_memory | PASS | 174 | 174 |
| zola_tools | PASS | 44 | 44 |
| zola_tts | PASS | 9 | 9 |
| zola_phone | INFRA | 0 | 72 |
| speech_owner | PASS | 16 | 16 |
| kotlin_unit | PASS | 98 | 98 |
| gate_self | PASS | 34 | 34 |

`zola_phone` reason: stable Zola is running; close Zola for a clean run. `assemble_debug` is promote-only and did not run. Overall **INFRA** (exit 2) because of that phone suite and the dirty tree. No suite FAILed.

### Spike listing

Recomputed with the Phase 1 method. File count **6595**. Fingerprint `55a89ca2c304a765f0b7449975895e07630eb009b12c8009ee1fba666144f335`. Source files outside `__pycache__`, `.venv`, and `runs`: **171**. Unchanged.

### Review — device flush

Stop, supersede, and failure of an id that has written audio now follow the spike. `speech-spike-2/owner.py:738-757` (`_stop_playback`) sets the stop flag and waits until the in-flight writer returns. `owner.py:725-736` (`_renderer_stop_reset`) reads the device position and calls `renderer.reset()`. `wasapi/render.py` `reset()` stops the client first, then `IAudioClient.Reset`, which discards audio still in the buffer and zeros the clock. `frames_played` is read before that reset.

`WasapiRenderer.write()` checks an abort flag in its wait loop. A write blocked on a full buffer returns without submitting more frames once the id is cancelled. The next item starts on an empty device buffer. A natural clarify handoff does not Reset; that reply has already drained.

The fake renderer keeps a device buffer (frames written, not yet played). `speech_owner` is 20 tests, floor **20**. New cases: stop discards buffered frames and writes nothing more of that id; stop while `write` is blocked; the next reply contains none of the old audio; supersede and device-fail flush too.

### Cartesia idle mid-reply

A reply can send some text, pause 10–30 s for a tool call, then send more. Cartesia's context does not stay usable across that pause.

Cartesia's contexts page (https://docs.cartesia.ai/use-the-api/tts-websocket/contexts): "Contexts automatically expire 1 second after the last audio output is streamed out. Attempting to send another input on the same context ID after expiry is not supported." The same sentence is the spike's Cartesia column in `speech-spike/SPEECH-SPIKE-1_Progress.md` (vendor table, Connection limits / timeouts) and the header of `speech-spike-2/adapters/cartesia.py` (line 8). The websocket is a different timer: Cartesia closes an idle TTS websocket after 5 minutes (https://docs.cartesia.ai/use-the-api/concurrency-limits-and-timeouts). A 10–30 s pause expires the context and leaves the websocket up.

The owner does not fail that reply. It keeps the same reply id and opens a new Cartesia context for the remaining text (a new `context_id`, because the expired one cannot be reused). It reuses the open websocket when that socket is still up, and opens a new websocket only if the 5-minute idle close has already happened.

Implemented in the review follow-up. When more text (or the final end) is due and the last audio is at least 1 s old, the engine calls `renew` on that same reply. No new `begin_reply`. The timeline event is `context_renewed` with the renewal count only. Prebuffer and flow control stay on the reply; they are not reset for the new context. A socket close before `end` does not fail the reply. `done` before `end` does not finish it. A Cartesia error on the renewed context fails the reply once.

`reset()` bumps a write epoch. The pump captures the epoch when it takes a chunk. `write()` returns 0 frames when the epoch has changed, so a chunk taken before Stop cannot land after Reset.

Renew margin is **0.7 s** after the last audio (`CONTEXT_RENEW_NS`), inside Cartesia's 1 s expiry. A send that still races, and comes back as context expired or unknown context, renews once and resends that text. A second such error fails the reply. A socket close while that context still owes audio (`text` sent, no `done`) fails `connection_lost`. A close with nothing pending waits for the next renew. Suite `speech_owner` is 26.

### Gate (review)

Ran `tools/test-gate/Run-TestGate.ps1` in the worktree before this review's commit. The tree was dirty. Zola was not closed.

| Suite | Result | Passed | Floor |
|-------|--------|-------:|------:|
| client_checks | PASS | 322 | 322 |
| stable_scripts | PASS | 54 | 54 |
| dev_tools | PASS | 16 | 16 |
| zola_workspace | PASS | 582 | 582 |
| zola_memory | PASS | 174 | 174 |
| zola_tools | PASS | 44 | 44 |
| zola_tts | PASS | 9 | 9 |
| zola_phone | PASS | 72 | 72 |
| speech_owner | PASS | 20 | 20 |
| kotlin_unit | PASS | 98 | 98 |
| gate_self | PASS | 34 | 34 |

No suite failed. Overall **DIRTY** (exit 3) because of the uncommitted tree. `assemble_debug` is promote-only and did not run. Cartesia characters sent: **0**.

### Gate (continuation)

Ran again before the continuation commit. Tree dirty. `speech_owner` floor **24**.

| Suite | Result | Passed | Floor |
|-------|--------|-------:|------:|
| client_checks | PASS | 322 | 322 |
| stable_scripts | PASS | 54 | 54 |
| dev_tools | PASS | 16 | 16 |
| zola_workspace | PASS | 582 | 582 |
| zola_memory | PASS | 174 | 174 |
| zola_tools | PASS | 44 | 44 |
| zola_tts | PASS | 9 | 9 |
| zola_phone | PASS | 72 | 72 |
| speech_owner | PASS | 24 | 24 |
| kotlin_unit | PASS | 98 | 98 |
| gate_self | PASS | 34 | 34 |

No suite failed. Overall **DIRTY** (exit 3). Cartesia characters sent: **0**.

### Phase 4 — Client wiring

`SpeechOwnerProcess` supervises `%LOCALAPPDATA%\ZolaSpeechOwner\venv` (the path lives on `ClientPaths.SpeechOwnerPython`) and `speech-owner\owner.py` with `--role` and `--data-root` only. `OwnerSpeechEngine` is the constructed seam. Capture and wake delegate to `HermesSpeechEngine`. `MainWindow` no longer constructs `HermesSpeechEngine` and no longer forwards ffplay bouts. Mouth levels come from the owner. `Speaking` and `CanStopSpeaking` follow the owner bout.

Hermes turn TTS is off-only at the four sites in item 2. `SetSpokenRepliesAsync` runs only when a status says `tts` is true. A second status that still says true sets `_hermesTtsStuck` and local speech stays off. `TtsRestoreSession` is constructed with `targetOn: false`.

A clarify handoff (`released` `completed`, no `safe_to_listen`) is `OwnerReleaseKind.Handoff`: not natural, no follow-up, no failure notice. `message.complete` does not arm follow-up while a clarify is pending. Every turn ending sends `reply_complete` (complete) or `stop` (interrupted, error, lost turn, reconnect, Stop, text mode).

`client_checks` floor **322 → 341** (11 ending rows plus the follow-up, notice, VOICE row, spoken-set, and source checks). `zola_workspace` floor **582 → 583**. New case: `test_cartesia_key_and_dev_secrets_use_the_same_block` (terminal, read, write, and patch for `cartesia_api_key.txt` and `ZolaClient-dev\secrets`, same block message). `speech_owner` stays **26**.

### Phase 5 — Review fixes

At `c6fad15`, `SpeakLineAsync` returned Ok at owner acceptance with `Status` null, and raised `PlaybackStarted` before returning. `ChatSpeechGateway.SpeakAsync` (`ChatSpeechGateway.cs:102`) requires `Status == "speaking"`, so `AfterSpeak` (`ProactiveDeliveryCoordinator.cs:217-221`) stored `delivery_uncertain` / `voice_tts_refused` at acceptance. A start that arrived before `_accepted` was dropped, so a later natural end never stored `delivered`.

Acceptance now returns `Status` `speaking`. A start before acceptance is kept and applied in `AfterSpeak` (`ProactiveDeliveryCoordinator.cs:231-235`). `delivered` is stored only when that start is followed by `NotePlayback(active: false, forced: false)` (`BeginDelivered`, `ProactiveDeliveryCoordinator.cs:417`), which is the line's `safe_to_listen`. `partial` and owner loss are `Forced` and store `delivery_uncertain` (`ReasonReservationLost`, line 284). `failed` with no submitted frame uses the existing not-delivered path (`ReasonVoiceTtsRefused`, line 261). `failed` after any submitted frame stores `delivery_uncertain`. Claim order and stamp order are unchanged.

Every `begin_reply` and `speak_line` waits for `accepted` or `owner_error` on the same generation and id. No reply inside the bounded wait is not accepted: the id is stopped and `accept_timeout` is logged with no text (`OwnerSpeechEngine.cs:304`).

If speech is wanted and the owner is not ready, or the begin is not accepted, `BeginReply` returns false. `VoiceController.NoteOwnerMissedReply` cancels that turn's follow-up, and `OnTurnCompleted` does not arm it, so the estimate path does not open a capture. Wake word and the mic button are unchanged. A `Forced` finish cancels follow-up before the bout note. A natural finish still waits the 0.5 s quiet.

Source-text checks replaced, not dropped:

- `owner engine does not call voice.tts`
- `hermes speak line remains defined and is not constructed`

Replaced by scripted owner lines and the VoiceController follow-up rows. `client_checks` **341 → 358**. `speech_owner` **26 → 27** (`test_begin_and_queued_line_are_accepted`). The owner suite runs under `python -B` and `PYTHONDONTWRITEBYTECODE=1`.

### Phase 6 smoke fixes

The first smoke (steps 1–9, owner-kill not run) sent 5617 Cartesia characters. Two long replies failed `connection_lost` and the two replies after Stop plus Text mode failed `no_final_marker` with no frames. The socket read was paused at the audio high-water mark, so keepalive pings were not read, and stop cleared `paused` without resuming the read. The read is no longer paused. High water only stops sending more text. The memory cap is the only bound on buffered audio.

Six follow-ups opened on `no_bout_estimate`. The seed read `IsPlaybackAudible`, which is false until the first sample is written, so a bout that was already open at `message.complete` was missed and the startup window never saw another start. The seed and the follow-up probe now read `IsOwnerBoutOpen`. While the owner is up, that path does not open on the estimate. The HUD says Listening only when the capture lifecycle is Accepting.

Mouth levels are queued against the device clock and emitted when those frames have played. When the owner drives the mouth, the animator enters the speaking mouth phase from the owner bout. `first_audible` is stamped from the device clock. `follow_up_open` is stamped on the client QPC. Each spoken reply writes one `reply_tts` line.

The same commit includes the ready-line connect-then-write fix and `WasapiRenderer.closed`. `speech_owner` **27 → 31**. `client_checks` **358 → 359**.

### Phase 6 rerun and owner-kill

Rerun generation `430326bfe1cbe041`. Fourteen replies, 8953 Cartesia characters on the released rows. Thirteen completed with every submitted frame played. The Stop reply was `partial` (488400 submitted, 440072 played). No `connection_lost` and no `no_final_marker`. Each reply wrote one `reply_tts ok=true tts=false`. No `voice.tts`. The playback monitor started and stopped 14 times with no segment. No transcript was admitted while the display said Speaking. All 13 `safe_to_listen` releases opened on `rule=monitor`. Drain to `safe_to_listen` was 221–228 ms. Drain to capture-open, calibrated because the logged `qpc_ns` had wrapped, was 727–745 ms (median 740, worst 745). Text mode lasted about 3 s and the next reply played. The draft answer was follow-up generation 17, length 54, `bound=none`. Tools: `gmail_search` 3, `gmail_draft` 2, and no send-named tool. `server-requests.log` was unchanged since 07:59.

`first_audible` is submit time: the device clock was already at the reply base when the first sample was submitted (0.2–0.6 ms after that write). It is not speaker onset. Text to that stamp: median 460 ms, worst 819 ms. Admit to that stamp: median 8.1 s, worst 28.6 s, which includes waiting for the answer.

Stop at 14:35:09.985. The owner released `partial` 13 ms later. Speaker silence was not instrument-measured. Brian's ear: silent right away.

Clarify did not fire on the live run. No question id was bound and no clarify capture opened. That path stays covered by the fake checks (`follow-up stays blocked while clarify is pending`, and the clarify handoff rows).

Mouth levels were emitted through each reply. The logged `mouth_sync` (per-reply median 4 ms to 31.5 s, worst 73.7 s) is not that movement. It subtracted the device clock's frame count from the write counter (`(clock_frames - start_frame) * 1000 / 24000`). Those two counters were not the same number line, and the gap grew with the reply. A mouth line stores emit `t_ns` and `level` only, not the device-clock time of its frames, so this run's offset cannot be recomputed. It is unmeasured. The metric is now emit time minus the device-clock time of those frames: padding ahead of the write, added to the clock's own timestamp.

The `follow_up_open` stamp multiplied the raw QPC tick by 1e9 before dividing by the frequency, which overflows a 64-bit integer. The logged values wrapped (first −436743332738, last 500366577061). The conversion now splits ticks into seconds and a remainder.

Owner-kill at 14:50:10.181, during reply `e96a1633`, while text was still arriving. The client and the serve process stayed up. `FailOpenBout` set the outcome to `uncertain` and raised a forced finish. The owner log has no `released` row, because the process was terminated before it could write one. The follow-up line is `owner_forced` with `followUpStarted=False`. No capture opened for that reply. The next capture was the wake at 14:52:13. The voice-down notice did not post: it runs only when the latch is Stopped or keeps failing, and this restart went Restarting then Running (`restarts=1`, no `keeps_failing`). The VOICE row follows that latch, so it was RESTARTING from 14:50:10.217 until `job_assigned` at 14:50:12.227, then running again. `owner_ready` is not a log line. Kill to the new process assignment is 2.046 s, which is the 2 s backoff plus the spawn. The ready line is the first pipe write after connect and has no stamp. The next reply, generation `a588c2c8f4af9c3a`, id `9b350fd2-d88d-4337-a42b-665034bff91a`, completed: 13 characters, 42240 frames submitted and played.

Dev process exited 14:58:04. Brian started stable at 2:58.

Experience, his words:

> Whats different:
>
> Julia is the new voice
> She doesn't interrupt herself
> She starts responding as soon as text appears.

`client_checks` **359 → 360** (`qpc nanoseconds do not overflow the tick multiply`). `speech_owner` stays **31**.

### Closeout

The voice-down notice shows only when the owner latch is Stopped or keeps failing. A restart that returns within the 2 s backoff does not show it. That is the intended behaviour. The owner-kill took that restart path (`restarts=1`, no `keeps_failing`), so the notice correctly did not post.

Brian's closeout statement, in his words: "Julia is the new voice. She doesn't interrupt herself. She starts responding as soon as text appears."

Open at closeout: the clarify live path was not exercised (fake checks only). Speaker onset and speaker silence after Stop were not instrument-measured. The mouth offset for this run is unmeasured. Drain to capture-open was about 740 ms, and the 0.5 s quiet rule stays until T3. Before any stable promotion of T1, the privacy page must name Cartesia (SPEECHPRE-AUD-25). No promotion in this track.

