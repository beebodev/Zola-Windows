# SP1-T4 — Progress

**Prompt:** v1.0 · SHA-256 `7ae12eaa789a53cf1c3ed1b6b2e18ee12e9262b256f737f66488b9b8f2bf0d60` (verified 2026-12-02)  
**SOP:** v3.0 · full lane · SPEECH1 Track T4 · §Release verification (Stage 7)  
**Build plan:** `SPEECH1_BUILD_PLAN.md` v1.1 · §Track T4 · SP-D05, S51F-D02, SP-D10  
**Worktree:** `C:\Users\test\Dev\zola-windows-sp1-t4` · branch `sp1-t4`  
**Previous:** SP1-T3 merged at `342206e`, tag `sp1-t3`; tip after closeout `3d8824b`  
**Guardrails:** G-SCOPE · G-NO-HARDCODED-PHRASE · G-TEXT-MODE · G-PRIVACY · G-ISOLATION · G-GATE · G-PUSH · G-STOP · G-NO-RESTART · G-FIX-LOG · G-COST · G-SECRETS

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | Progress-doc commit `cf6cde3` on `sp1-t4` from `origin/main` @ `3d8824b` |
| 2 Investigation | done | Approved 2026-12-02; flush design + (A)/(B) verbatim; Text-mode (B) known issue |
| 3 Implement | done | Feat `2673373`; artifact `SP1-T4_Phase3.diff` |
| 4 Review fixes | skipped | No review fixes |
| 5 T4 smoke + release verification | done | Part A FAIL 0/5; D2 corrected; Brian chose B (firm SOUL) |
| 6 Smoke fixes | done | Firm (A); re-test STOP 0/4; KI-SP1-PRETOOL (b); close without pre-tool pass |
| 7 Commit, merge and closeout | done | Merge `61a904b` · tag `sp1-t4` · gates PASS |

---

## Phase 1 — Setup

### Baselines

| Item | Value |
|------|-------|
| Prompt SHA-256 | `7ae12eaa789a53cf1c3ed1b6b2e18ee12e9262b256f737f66488b9b8f2bf0d60` — **match** (developer-supplied, verified before Phase 1) |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `3d8824b15905597899cf9e09b30b2d7d825f8105` · clean · = `origin/main` |
| Commit after `342206e` merge | `3d8824b` `docs(SP1-T3): Phase 8 closeout — merge, tag, stable Deepgram intact` |
| `git fetch` | done before the worktree |
| `origin/main` (after fetch) | `3d8824b15905597899cf9e09b30b2d7d825f8105` (≥ expected `3d8824b`) |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` · detached HEAD @ `345cd2b057a452236de401d3534b8502a7465e8d` · clean · pin match · tag `v2026.9.14` |
| Worktree | `C:\Users\test\Dev\zola-windows-sp1-t4` · branch `sp1-t4` from `origin/main` @ `3d8824b15905597899cf9e09b30b2d7d825f8105` |
| Upstream | `sp1-t4` tracks `origin/main` (created by `git worktree add -b`). Nothing is pushed from this branch. Merges use a detached HEAD and `git push origin HEAD:main`. |
| Live checkout after worktree | still `main` @ `3d8824b` · clean · not modified |
| Progress-doc commit | `cf6cde3ec635ad4f422475a24564268722668d99` `docs(SP1-T4): progress doc` |

### Cartesia characters sent

0 (no synthesis this phase).

### Key-string search

Phase 1 opened no key file.

---

## Phase 2 — Investigation (STOP)

Worktree tip at Phase 1 commit: `cf6cde3`. Cartesia characters sent: **0**. No key file opened.
Stable profile and build read-only. `hermes-agent` read-only at pin `345cd2b`.

### 1. How SOUL.md reaches Hermes

Hermes does not read `zola-architecture/identity/SOUL.md`. It loads `<profile>/SOUL.md` into the identity slot of the system prompt (`hermes-agent/agent/prompt_builder.py:1452-1468`, `hermes-agent/agent/system_prompt.py:488-494`).

The client sets `HERMES_HOME` to the role's profile directory and passes `-p` (`windows-client/Zola.Client/HermesProcessManager.cs:242-253`). Paths: `ClientPaths.cs:8-11`, `28-37`.

| Role | Profile `-p` | Copy Hermes reads |
|------|--------------|-------------------|
| DEV | `zola-dev` | `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev\SOUL.md` |
| STABLE | `zola` | `%LOCALAPPDATA%\hermes\profiles\zola\SOUL.md` |

**Dev sync step for this track:** there is no repo script that copies `identity/SOUL.md` → dev. `New-DevProfile` / `New-DevProfileTree` copies **stable → dev** (`tools/dev/DevCommon.psm1:284-297`) — wrong direction here. `Sync-DevPlugins` copies plugins only (`DevCommon.psm1:315-347`). The existing tooling is the manual backup + copy + diff used for profile SOUL edits (ARCH-SWAP pattern): back up `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev\SOUL.md`, copy repo `identity/SOUL.md` over it, diff. That writes **only the dev copy**.

**Stable untouched:** `Promote-Stable.ps1` has no SOUL copy; `Sync-DevPlugins` refuses a live-profile target (`DevCommon.psm1:323-325`). Stable's SOUL stays as-is until a later promotion. An open session will not see the new file (system prompt built once / restored from session — `system_prompt.py:605-612`, `conversation_loop.py:651-701`); a new dev session is required after the copy.

### 2. Does pre-tool text reach the client before the tool runs?

**Yes. No STOP.** Text written before tool-call deltas is emitted as `message.delta` before `tool.start`.

- Hermes chat-completions: content before any `tool_calls` accumulator → `_emit_text` → `_fire_stream_delta` (`hermes-agent/agent/chat_completion_helpers.py:2586-2588`, `2816-2829`). After tool-call deltas start, further content is `_route_suppressed_text` (display only, not `message.delta`). Pending text is flushed when tool-call deltas arrive (`2831-2833`).
- Gateway writes `message.delta` on the socket from the stream callback (`tui_gateway/prompt_turn.py:523-531`, `server.py:623-624`).
- `tool.start` is later, at tool execution (`tool_executor.py:909-932` → `tui_gateway/tool_progress.py:232-252`).
- Client: `message.delta` parsed and forwarded immediately (`ChatSocket.cs:751-756` → `MainWindow.xaml.cs:298`, `1276-1298`). `tool.start` is a separate path (`ChatSocket.cs:810-818` → `MainWindow.xaml.cs:1092-1098`) and today does **not** talk to the owner.

`message.interim` (just before tools, `turn_tool_round.py:141-144`) has no client handler (`ChatSocket.cs:853-855`). Speech follows `message.delta` only. Hermes TTS stays off (`HERMES_VOICE_TTS`).

### 3. Owner text buffering and proposed flush

Owner sends to Cartesia only as cleaned sentences, on three triggers (`speech-owner/spoken.py`, `engine.py`):

1. **Sentence end** — `.!?` + whitespace or blank line, head ≥ 20 chars (`spoken.py:20-21`, `33-52`) → queued in `_delta` (`engine.py:473-488`) → `send_text` on pump (`engine.py:248-249`, `278-284`; `adapters/cartesia.py:151-155`).
2. **Idle + long** — after 0.5 s with no delta, only if buffer **> 100** chars (`spoken.py:24-25`, `72-81`).
3. **Reply complete** — `reply_complete` sets `end_called` and flushes the tail (`engine.py:490-495`); client sends that only at turn end (`OwnerSpeechEngine.cs:321-324`).

A short pre-tool line with no sentence-ending punctuation **waits** in `SentenceChunker.buf` until `reply_complete` (after the tool). Under 20 chars with `.!?` also stays buffered (`spoken.py:45-47`).

**No existing flush-without-end.** IPC types today: `begin_reply`, `text_delta`, `reply_complete`, `speak_line`, `stop`, `shutdown`, listen commands (`ipc.py:17-29`). `reply_complete` would cut the rest of the reply. `CartesiaAdapter.flush` is a provider control frame; engine `on_flushed` ignores it (`engine.py:179-180`) — do not reuse.

**Proposed flush (matches prompt item 3):**

| Layer | Change |
|-------|--------|
| Owner IPC | New message `flush` with `reply_id` (`ipc.py` `_TYPES`) |
| Owner engine | On active matching reply: `SpokenStream.flush()` → queue sentences; do **not** set `end_called`; add **no** words. Empty buffer → `[]` (`spoken.py:54-57`, `83-85`) → nothing synthesized. Wrong `reply_id` ignored (same as `_finish_input`, `engine.py:490-493`). Stale generation already dropped (`engine.py:122-124`). |
| Client send | `SpeechOwnerProcess.TrySend` gains a `flush` arm (today `110-117` has no flush) |
| Client trigger | `OnToolStarted` (`MainWindow.xaml.cs:1092-1098`) forwards one `flush(reply_id)` only when there is an active voice reply (`OwnerSpeechEngine._replyId` set via `BeginReply(true)`, `166-171`) |

Nothing is injected into the text (G-NO-HARDCODED-PHRASE).

### 4. Voice vs Text mode

**The model cannot tell a spoken turn from a typed one.**

- `prompt.submit` sends only `session_id` + `text` (`ChatSocket.cs:336-340`). No `client_surface` (`hud`/`voice-live` only in gateway — `methods_prompt.py:541`, `582-588`); Zola sends neither → empty surface note.
- `HERMES_VOICE` is a runtime flag from `voice.toggle` (`methods_voice.py:16`, `43-48`); it does not change the system prompt or user message. Text mode turns it off (`VoiceController.cs:1876-1896`).
- Both modes share the cached SOUL, including `## How I talk out loud`.

**SOUL sites (approved wording):**

- **(A)** replace `SOUL.md:53`: *"If something will take me a moment, like looking it up, a few words to say so is enough."* Neighbors: `:52` (don't repeat/narrate), `:54` (don't structure like a document).
- **(B)** insert after `:57` (…commands and identifiers precise.), before the timestamp paragraph `:58-60`.

**In Text mode:**

- **(A)** she may also write a short "I'm on it" line before a lookup. Harmless in the transcript.
- **(B)** is not tied to "when we're talking" and is stronger than the existing bullets rule (`:54-55`). In Text mode she can drop lists and lead with a count — **that can make written answers worse.** Needs Brian's decision before Phase 3 applies (B) as-is (or scopes it to spoken turns only via wording / a per-turn note — both out of the approved verbatim apply unless he decides).

### 5. Tests to add

**Owner** (`speech-owner/tests/test_owner.py`, beside `begin_reply` / `text_delta` / `reply_complete` ~259-267, 322-327):

- After `begin_reply` + delta with no sentence end (e.g. `Let me look that up`), one `flush` for that reply id queues the held text on the next pump; reply stays open for a later delta.
- `flush` for another reply id, or a stale `generation`, sends nothing and leaves the buffer.
- `flush` on an empty buffer sends no text (nothing synthesized).

**Client** (`windows-client/Zola.Client.Checks/OwnerSpeechChecks.cs`, beside scripted `BeginReply` / `TextDelta` rows ~257-276):

- Voice reply open (`BeginReply(true)`; `WantsSpeech` is Voice+TTS on at `VoiceController.cs:457`): one `tool.start` while that reply is current → one `flush` with that reply id.
- Text mode (`BeginReply(false)` leaves `_replyId` unset, `OwnerSpeechEngine.cs:166-171`): `tool.start` → no `flush`.
- After turn end clears the reply: late `tool.start` → no `flush`.

Wire from `OnToolStarted` only when the speech engine still holds that voice reply.

### Decisions (approved 2026-12-02)

1. **`flush(reply_id)`** approved as proposed: client forwards `tool.start` on the active voice reply; owner speaks only text already held for that reply; no `end_called`; empty buffer synthesizes nothing; wrong/stale id ignored; none in Text mode. Add the five tests listed.
2. **SOUL (A) and (B)** apply verbatim. Brian on Text mode, verbatim: *"Apply (B), log the gap (Recommended)"*.
3. **Dev SOUL sync:** backup of the dev profile's `SOUL.md`, copy `identity/SOUL.md` over it, before/after diff. Stable's `SOUL.md` untouched.

### Known issue (recorded, not fixed)

> Zola's model cannot tell a spoken turn from a typed one, so her out-loud speaking rules (including (B)) also shape typed replies. Fix later with a per-turn spoken/typed note (small track).

---

## Phase 3 — Implement (STOP)

### SOUL wording

- **(A)** and **(B)** applied verbatim to `zola-architecture/identity/SOUL.md` (existing wrap style).
- Dev sync: backup `SOUL.md.bak-SP1-T4-20261202-151241` under `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev\`; copied identity over it; before/after diff = (A)+(B) only.
- Dev SHA-256 after: `7edaf252b77b2c759e484854398d5a90d763a32cae3fc7d705838a9c73956077` (= identity).
- Stable SHA-256 unchanged: `11e84261d6379c97164163e4927f6d60fb07d34070d03cf3004ccaa28da65ac5`.

### Flush at tool.start

| Layer | Mechanism |
|-------|-----------|
| Owner IPC | `flush` + `reply_id` (`ipc.py`) |
| Owner engine | `_flush_held`: `SpokenStream.flush()` into `outq`; no `end_called`; wrong id / ended / non-reply ignored |
| Client send | `SpeechOwnerProcess.TrySend("flush", …)` |
| Client trigger | `MainWindow.OnToolStarted` → `OwnerSpeechEngine.FlushOnToolStart()` only while `_replyWanted && _replyId` (none in Text mode; none after `EndTurn`) |

No hard-coded phrase. Empty buffer → nothing synthesized.

### Tests

| Suite | New | Total |
|-------|-----|-------|
| `speech_owner` | 3 flush tests | **69** |
| `client_checks` | 3 tool.start flush tests | **407** |

Floors: `client_checks` 404→407; `speech_owner` 66→69.

### Gate (dirty tip; Zola may be running)

All suites PASS. Overall **DIRTY exit=3** (uncommitted Phase 3 changes — expected before this commit).  
`client_checks` 407 · `stable_scripts` 54 · `dev_tools` 16 · `zola_workspace` 583 · `zola_memory` 174 · `zola_tools` 44 · `zola_phone` 72 · `speech_owner` 69 · `kotlin_unit` 98 · `gate_self` 34.

Cartesia characters sent this phase: **0** (no live synthesis; owner tests use FakeTransport).

### Known issue (unchanged)

> Zola's model cannot tell a spoken turn from a typed one, so her out-loud speaking rules (including (B)) also shape typed replies. Fix later with a per-turn spoken/typed note (small track).

Brian: *"Apply (B), log the gap (Recommended)"*.

### Artifact

`SP1-T4_Phase3.diff` (from `origin/main`…HEAD after the feat commit).

---

## Phase 5 — T4 smoke + release verification (STOP)

**Tip:** `2673373` · Dev session `20261202_154208_abd9a3` started **2026-12-02T15:41:56** (after SOUL copy **15:12:22**) · role=`dev` · Watch-ServeMic hits **0** · **No code changes this phase.**

### Part A result — FAIL

Brian, verbatim: **"She never spoke before lookup."** Speaks-before-wait **0/5**. Recorded; not fixed.

### D1 — Per lookup turn (fields only)

Session system_prompt_hash `084f9082…cc9bb5` (SOUL (A)+(B) present). Flush path: `OnToolStarted` → `FlushOnToolStart` whenever voice reply open; no dedicated flush log line — inferred from code path + empty `text_in` before tool.

| Q | message.start (client) | pre-tool message.delta | tool.start | flush sent / reply_id | held at flush | speaking_started / first_audible | class |
|---|------------------------|------------------------|------------|----------------------|---------------|----------------------------------|-------|
| 1 calendar | 15:57:08.712 | **0 / 0 chars** | 15:57:12.531, 15:57:15.908 | y / `81572600-…` | **0 bytes** (nothing synthesized) | ~15:57:18.79 / same | **(1)** |
| 2 email | 15:59:12.586 | **0 / 0** | 15:59:14.670, 15:59:17.053 | y / `ffa21dd6-…` | **0** | ~15:59:20.03 | **(1)** |
| 3 weather (tool turn) | 16:00:00.006 | **0 / 0** | 16:00:03.712 | y / `b80823ed-…` | **0** | ~16:00:07.09 | **(1)** |
| 4 dentist | 16:01:00.330 | **0 / 0** | 16:01:04.147 | y / `1569292f-…` | **0** | ~16:01:07.51 | **(1)** |
| 5 timing belt | 16:04:21.183 | **0 / 0** | 16:04:24.547 | y / `097b9c97-…` | **0** | ~16:04:27.07 | **(1)** |

tool.start → first sound (ms): 6262 / 5364 / 3378 / 3373 / 2526. Median ~3378; worst 6262.

Serve-side (`state.db` messages): every tool-round assistant row has **content_len=0** then `finish=tool_calls`; final text only after tools. Confirms **(1)** — model wrote no pre-tool text (not a flush bug).

### D2 — IF (1): cause and options (corrected 2026-12-03)

**SOUL in this session:** HIT Phase-3 (A) and (B); prompt_chars **63105**, hash `084f9082…`.

**Correction (review):** `TOOL_USE_ENFORCEMENT_GUIDANCE` (`prompt_builder.py:317-326`) does **not** forbid a pre-tool sentence — it requires the tool call in the **same** response and even cites *“Let me check the file”*. `OPENAI_MODEL_EXECUTION_GUIDANCE` has no narration ban either. Cause: **the model’s default of calling tools silently**, plus a descriptive SOUL line that wasn’t firm enough. Flush did its job on empty buffers.

**Decision (Brian):** **option B** — strengthen SOUL (A). Leave Hermes enforcement on (**C rejected**). Option A (per-turn spoken/typed note) stays the logged known issue for later.

### D3 — IF (2)–(4)

N/A — all five are **(1)**. Flush/client path not implicated.

### Rest of Part A

| Item | Result |
|------|--------|
| Email rundown | No unread mail (Brian). Not a list read. Count/lead N/A. |
| Text mode | “List my unread emails” + “What's on my calendar this week?” — Brian: **“replies look normal.”** |

### Part B (abbreviated; before diagnose STOP)

1–2 long+tool / immediate: done · 3 mid-thought: single Wake, not split · 4 clarify: treated as future instruction (`clarify=none`) · 5 unprompted+Stop: skipped · 6 typed: done · 7 owner kill mid-playback after complete: `RESTARTING`, wake back, no resume (expected post-complete) · 8 wakes: done.

Invariants so far: self-admit **0** · lead_echo all **0** · noise_dropped **2** · Hermes `tts=false` · serve mic hits **0** · Stop unused.

### Experience checks / stable

Collected in Phase 6 closeout (below).

### Artifact

`zola-architecture/lore/prompts/progress/sp1-t4-smoke/PHASE5_DIAGNOSIS.md`

---

## Phase 6 — Smoke fixes + close without pre-tool pass

**Decision:** option B — firm SOUL (A). Synced to dev (`SOUL.md.bak-SP1-T4-P6-20261203-075100`). New session `20261203_075132_e2ebd7`, firm (A) in prompt (hash `5312eab1…`). Flush + (B) kept. Text-mode (B) remains the known issue from Phase 2/3.

### Part A re-test — STOP 0/4

Brian, verbatim: *"I've gotten through Q4 and still no speech. I don't want to continue the testing if we know it isn't working."* Q5 and Text-mode re-checks not run. **Speaks before the wait: 0/5 (Phase 5) + 0/4 (firm wording).**

| Q | content_len | message.delta before tool.start | flush held | tool→sound ms |
|---|-------------|----------------------------------|------------|---------------|
| 1 calendar | 0 | 0 | 0 | 8609 |
| 2 email | 0 | 0 | 0 | 11419 |
| 3 weather | 0 | 0 | 0 | 3358 |
| 4 dentist | 0 | 0 | 0 | 3775 |

### Log-only diagnosis (corrected)

See `sp1-t4-smoke/PHASE6_DIAGNOSIS.md`.

**Conclusion (b):** the model writes pre-tool `output_text` as `message` with `phase=commentary`; Hermes does not put it on `content` / `message.delta` (`codex_responses_adapter.py:967-982`, `codex_runtime.py:637-658`). Stored type order each turn: `reasoning`, `message(phase=commentary)`, `function_call:…`. No Hermes raw item-type dump. `display.show_commentary` (default true) only chooses interim vs reasoning — does not promote to `message.delta`.

### Known issue — KI-SP1-PRETOOL

**"She doesn't speak before a lookup."** Cause: **(b)** commentary-phase pre-tool text not delivered as spoken `message.delta`. Options (no hard-coded/injected phrase): for (a)-style later, prompt/model so the line is unphased content; for (b), no promoting Hermes setting — later conversation layer (e.g. speak/forward `message.interim`). **Brian decides later.**

### Part A other / Part B (carry forward)

| Item | Result |
|------|--------|
| Email rundown | No unread mail (Brian). Not a list read. |
| Text mode | Brian: **"replies look normal."** |
| Part B 1–8 | As Phase 5: 5 skipped; clarify=`none`; owner-kill post-complete OK; invariants self-admit 0 · Hermes TTS off · serve mic 0 |

### Experience / stable

Brian, verbatim:
1. *"She sounds like she is speaking to me. Some longer answers from lookups seem a little more like reading, but that is normal I guess."*
2. All confirmed (T4 / T1 / T2 / Hey Zola lines).

Dev closed (Brian). Stable start-and-speak (pre-merge): Brian **"stable ok"** (`fix-s51m`).

### Commit

`2714705` `fix(SP1-T4): pre-tool line as a firm rule` — firm (A) in repo SOUL; flush mechanism and tests already on tip `2673373`.

---

## Phase 7 — Commit, merge and closeout

**Brian go-ahead (verbatim):** "proceed to commit and merge."

| Step | Result |
|------|--------|
| Tip docs | `6b0e230` `docs(SP1-T4): Phase 5-6 diagnosis, KI-SP1-PRETOOL, experience` (firm SOUL `2714705`) |
| Tip `-Promote` (Zola closed) | **PASS exit 0** — client_checks 407, stable_scripts 54, dev_tools 16, zola_workspace 583, zola_memory 174, zola_tools 44, zola_phone 72, speech_owner 69, kotlin_unit 98, assemble_debug 1, gate_self 34 |
| Merge | `61a904b` `Merge branch 'sp1-t4'` from detached `origin/main` (`--no-ff`) |
| Merged `-Promote` (Zola closed) | **PASS exit 0** — same suite counts |
| Push | `origin/main` = `61a904b` |
| Tag | annotated `sp1-t4` → `61a904b` |
| Live checkout | `C:\Users\test\Dev\zola-windows` `git pull --ff-only` → `61a904b` (this closeout) |
| Stable after merge | pending Brian start-and-speak |
| Worktree | pending remove |

## Phase 7 complete (pending stable confirm + worktree remove)

---

## Promotion checklist (awaiting Brian's approval)

**No promotion in this track.** Preconditions for a later promotion with Brian's approval:

- Privacy page names Cartesia (Brian publishes).
- Stable profile: `wake_word.enabled: false`; TTS fail-closed stub; Deepgram provider removed; AppData `zola-tts` script removed; SOUL synced (incl. firm (A) and (B)).
- Models folder and manifest on the stable role; Cartesia key in stable's secrets (Brian places it).
- Stable backup and restore drill.
- Build and switch per PROC1 stable procedure.
- Post-promotion check lines for Brian (start-and-speak; wake; Deepgram absent; Cartesia Julia).
