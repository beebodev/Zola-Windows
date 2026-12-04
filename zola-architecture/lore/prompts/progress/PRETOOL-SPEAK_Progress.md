# PRETOOL-SPEAK — Progress

**Prompt:** v1.0 · SHA-256 `677e64213699be911da699b3e720769d4815429e48774d7ce86bce1d8901ad59` (verified 2026-12-04)  
**SOP:** v3.0 · stable runs `pretool-speak`  
**Prior:** PRETOOL-CHECK findings SHA-256 `486a5f32aba7e4a851f2666dc6c6134a914ff3a4cdc79c2233359a36c9af92f6`  
**Worktree:** removed from git (folder may remain: Cursor lock) · was `pretool-speak`  
**Guardrails:** G-SCOPE · G-NO-PHRASE · G-PRIVACY · G-NO-RESTART · G-GATE · G-STOP · G-MERGE

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Confirm on the wire and design | done | Approved 2026-12-04 (Claude precisions 1–5) |
| 2 Implement | done | Approved no fixes |
| 3 Review fixes | skipped | No review fixes |
| 4 Dev smoke | done | 5/5 pre-lookup; tool→sound median 0 worst 897; experience OK; `-Promote` DIRTY exit 3 |
| 5 Commit, merge, tag | done | `a4f951e` / tag `pretool-speak`; both `-Promote` exit 0 |
| 6 Promotion + closeout | done | stable `pretool-speak`; leftovers 0→1; voice+Text OK |

---

## Phase 1 — Confirm on the wire and design (STOP)

### Baselines

| Item | Value |
|------|-------|
| Prompt SHA-256 | `677e64213699be911da699b3e720769d4815429e48774d7ce86bce1d8901ad59` — **match** |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `b64140863497e187a0347de434834f4ff5252dea` · clean · = `origin/main` |
| `git fetch` | done before the worktree |
| Stable `current.txt` | `fix-serve-close` |
| Stable identity | `build-role.json` → `role=stable`, `tag=fix-serve-close`, `commit=4acf1dd0e0a6fac07e9c41c858a9382e514e9f91`; manifest `hermes_head=345cd2b…`. No separate `identity` file. |
| `hermes-agent` | detached HEAD @ `345cd2b057a452236de401d3534b8502a7465e8d` · clean · tag `v2026.9.14` |
| Worktree | `pretool-speak` from `origin/main` @ `b641408…` |
| Temp wire log | added then **removed**; tree clean except this progress doc |
| Wire log path | `%LOCALAPPDATA%\ZolaClient-dev\logs\pretool-speak-wire.log` (208 lines; fields only) |

### Cartesia characters sent

0 this phase for capture instrumentation; live owner may have spoken final answers during Brian's four questions (not counted here).

---

## Phase 2 — Implement (STOP)

**Approved design + Claude precisions 1–5.** No `speech-owner/` change (reuse `text_delta` + `flush`).

### Results

| Item | Result |
|------|--------|
| Release build | PASS (2 warnings, 0 errors) |
| Client checks | **424/424** (floor 424; +7 interim checks); speech 132/132 |
| Owner tests | not re-run (owner untouched); suite floor still 69 |
| Gate (Zola running, dirty tree) | **INFRA exit 2** — `zola_phone` NeedsZolaClosed while client mutex held; all other suites PASS (`client_checks` 424, `stable_scripts` 60, `dev_tools` 16, `zola_workspace` 602, `zola_memory` 174, `zola_tools` 44, `speech_owner` 69, `kotlin_unit` 98, `gate_self` 34). Logs: `%TEMP%\zola-test-gate\20261204-113645\` |
| Diff | `C:\Users\test\Dev\zola-spikes\prompts\PRETOOL-SPEAK_Phase2.diff` |

### Porcelain

``
 M tools/test-gate/floors.json
 M windows-client/Zola.Client.Checks/OwnerSpeechChecks.cs
 M windows-client/Zola.Client.Checks/Zola.Client.Checks.csproj
 M windows-client/Zola.Client/ChatSocket.cs
 M windows-client/Zola.Client/MainWindow.xaml.cs
 M windows-client/Zola.Client/Speech/OwnerSpeechEngine.cs
?? windows-client/Zola.Client/Speech/InterimReply.cs
?? zola-architecture/lore/prompts/progress/PRETOOL-SPEAK_Progress.md
``

### KI candidate (low, not fixed)

Past-conversation reload does not show interim lines (Hermes stores no commentary in `content`).

---

### 2. Hermes semantics (SOURCE) — pin `345cd2b`

| Question | Answer | Evidence |
|----------|--------|----------|
| When is `message.interim` emitted? | **Before the first tool** and **between tool rounds** when new undelivered commentary exists. Also on some non-final paths (verify-on-stop / truncate / trailing-continue). **Not** the normal post-last-tool final-answer channel. | `turn_tool_round.py:141-152` emit then execute; `codex_runtime.py:698-701` live commentary; `prompt_turn.py:535-538` WS emit; gate `server.py:333-336` |
| `already_streamed` meaning / twice? | Means the same visible text was **already** delivered via the `message.delta` stream sink (`_current_streamed_assistant_text` prefix match). Consumers should **seal**, not re-speak. Live Codex commentary always emits with `already_streamed=False` (`stream_delivery.py:175-182`). Duplicate commentary is suppressed via `_delivered_interim_texts` before a second emit. | `stream_delivery.py:101-108`, `175-203` |
| Interim later in delta/complete? | **No for `phase=commentary`** — diverted off the delta/content path (`codex_runtime.py:641-658`). `message.complete` carries `final_response` only (`prompt_turn.py:254-258`). Model may later paraphrase the idea as final answer (new channel). | SOURCE |
| Redacted / tool args? | Redacted placeholders **can** remain after `redact_sensitive_text`. Tool arguments are **not** in interim (commentary `output_text` only). Empty after trim/redact → no emit. | `stream_delivery.py:110-138`, `180-181` |

Defaults: `display.interim_assistant_messages` and `display.show_commentary` both **true** (`config_defaults.py:853-856`).

### 3. Stable and dev config (MEASURED)

| Profile | `display.show_commentary` / `interim_assistant_messages` |
|---------|----------------------------------------------------------|
| `%LOCALAPPDATA%\hermes\profiles\zola\config.yaml` | **Absent** (no `display:` section) → defaults true |
| `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev\config.yaml` | **Absent** → defaults true |

No stable profile key change needed for Phase 6.

### 4. Wire capture (MEASURED) — Brian present 2026-12-04 ~11:21–11:22

Dev from worktree Release with temporary fields-only logger. Stable closed first. Temp line removed afterward; `ChatSocket.cs` clean.

| Turn | Prompt (suggested) | Interim | `already_streamed` | First interim → `tool.start` | Tools | Deltas vs complete |
|------|--------------------|---------|--------------------|------------------------------|-------|--------------------|
| 1 | calendar | 1× `text_len=31` @ t_ms=5006 | 0 | **184 ms** | 2 | deltas≈97 chars; complete `text_len=95` |
| 2 | email | 1× `text_len=26` @ t_ms=2493 | 0 | **312 ms** | 3 | deltas≈285; complete 283 |
| 3 | weather Seattle | 1× `text_len=44` @ t_ms=2421 | 0 | **443 ms** | 1 | deltas≈131; complete 129 |
| 4 | fun fact | **none** | — | — | 0 | deltas≈123; complete 123 |

**Sequence (lookups):** `message.start` → (thinking/reasoning) → **`message.interim`** → **`tool.start`** → tool round(s) → `message.delta`* → `message.complete`.  
**Between-round interim:** none on these three turns (allowed by SOURCE; model simply wrote no mid-task commentary).  
**Non-tool turn:** no interim (as expected for final-answer-only).  
**Privacy:** wire log types/lengths/`already_streamed` only — no interim or reply text.  
**Client today:** `message.interim` falls through `ChatSocket` default and is dropped (`ChatSocket.cs` default arm).

### 5. Design (no code)

#### Speaking
- Parse `message.interim` `{text, already_streamed}` in `ChatSocket` → typed event (text length logged, never text).
- On receive: trim. Empty → **nothing** (G-NO-PHRASE).
- If `already_streamed`: do **not** re-forward text; ensure a sentence/segment break before later answer text (owner flush semantics).
- Else: join the **active reply id** (PD-06, minted at `message.start` via `BeginReply`) by calling the same path as deltas: `_voice.OnTurnDelta(text)` + `_speechEngine.TextDelta(text)`. Existing `tool.start` → `FlushOnToolStart` → owner `flush(reply_id)` speaks held pre-tool text (SP1-T4 / SP-D05). Ensure a sentence break between interim and later `message.delta` (append `"\n\n"` after shown interim if the bubble/owner buffer does not already end a sentence).
- **No active voice reply / Text mode:** `BeginReply(false)` → no `_replyId`; `TextDelta` no-ops → **shown only, not spoken**.
- **After Stop:** owner marks the reply terminal; further `text_delta`/`flush` drop (`speech-owner/engine.py` `_delta` / `_flush_held`). Match existing delta behavior; nothing resumes.
- **During clarify:** `TextDelta` will not reopen while clarify holds the mic (`OwnerSpeechEngine`); show in bubble if a live turn bubble exists. No special phrase injection.

**Owner change:** not expected — reuse `text_delta` + `flush`. Touch `speech-owner/` only if Phase 2 proves flush/segment break insufficient (justify then).

#### Showing
- Append interim to the live reply bubble in arrival order (create live bubble if needed, same as delta).
- Keep a per-turn list `_interimShown` (normalized texts + display strings).
- On `message.complete`, `StyleLive(..., replaceText: true)` currently **replaces** the body with final text only — that would wipe interim. **Reconcile:** set body to `join(interims, "\n\n") + "\n\n" + final` when any interim was shown; else final as today. Order: interim lines in arrival order, then the answer.
- Activity line clears on first visible reply text (existing `NoteReplyTextStarted`) — interim counts as reply text.

#### No duplicates
1. `already_streamed == true` → seal only; do not speak or append again.
2. Same trimmed text already in `_interimShown` this turn → ignore.
3. Final `message.delta`/`complete` content is a **different channel** (wire: complete length ≈ delta sum, not interim+delta). If the model paraphrases the same idea in the final answer, speak/show it as today — not treated as interim replay.

#### Echo and admission (P7-D07)
- Spoken/shown interim joins `_accumulatedReply` via `OnTurnDelta` exactly like reply deltas, so `RememberSpokenEcho` / haystack includes it. Follow-up listen must not admit it as Brian.

#### Past conversations
- `SessionCatalog.MessagesAsync` reads Hermes `content` / `display_content` only; commentary is not stored in `content` (PRETOOL-CHECK + SOURCE). **Reload will not show the pre-lookup line.** Brian sees final answer only after reopen. **Known issue — record, do not fix here.**

#### Memory
- `zola_memory` `sync_turn` reads Hermes message texts, not WinUI bubbles → **unaffected**.

### 6. Tests to add (`Zola.Client.Checks`; floors if needed)

1. Interim before `tool.start` → owner gets `text_delta` with active reply id; `flush` speaks it.
2. Interim between tool rounds → spoken and shown in order.
3. Empty / whitespace interim → nothing spoken or shown.
4. Duplicate interim (same text and/or `already_streamed`) → spoken and shown once.
5. Text mode → shown, not spoken (no `begin_reply` / no `text_delta` to owner).
6. After Stop → neither spoken nor queued (owner drop / no resume).
7. Stale reply id → dropped (existing owner/engine behavior covered).
8. `message.complete` keeps interim lines in the bubble (prepend reconcile).
9. Echo haystack includes the interim text.
10. No interim text in any log line (fields only).

---


## Phase 4 — Dev smoke (STOP)

### Close / start times

| Event | Time |
|-------|------|
| Dev start (worktree Release + smoke logger) | 2026-12-04 11:47:19 -08:00 |
| Smoke done | ~11:52 |
| Stable up (Brian) | 2026-12-04 11:55:41 -08:00 |
| Stable closed for `-Promote` | 2026-12-04 11:55:56 -08:00 |

### Per-lookup (fields only)

| # | interim len | interim->sound | tool.start->sound | bubble | dup |
|---|-------------|----------------|-------------------|--------|-----|
| 1 calendar | 31 | 342 ms | 23 ms | y | 0 |
| 2 email | 57 | 1231 ms | 897 ms | y | 0 |
| 3 weather | 43 | 239 ms | 0 (sound before tool) | y | 0 |
| 4 appointment | 46 | 226 ms | 0 (sound before tool) | y | 0 |
| 5 full moon | 30 | 205 ms | 0 (sound before tool) | y | 0 |

**Lookups:** spoke before wait **5/5**; words varied; dups **0**; self-admissions **0**.  
**tool.start->first sound:** median **0 ms**, worst **897 ms** (baseline ~3.4 s / ~6.3 s).  
**interim->first sound:** median **239 ms**, worst **1231 ms**.  
**Plain:** no interim. **Text:** line shown, silent. **Stop:** silenced; follow-up skipped.

### Experience (Brian verbatim)

> In each case, she told me first before providing the response. The text showed in the bubble on top of the response. The response felt natural and broke up the time needed for the lookup.

### Gate `-Promote` (Zola closed, dirty tree)

**DIRTY exit=3** — every suite PASS (`client_checks` 424, `stable_scripts` 60, `dev_tools` 16, `zola_workspace` 602, `zola_memory` 174, `zola_tools` 44, `zola_phone` 72, `speech_owner` 69, `kotlin_unit` 98, `assemble_debug` 1, `gate_self` 34).  
Logs: `%TEMP%\zola-test-gate\20261204-115556\`

Temp smoke logger removed after capture.

---

## Phase 5 — Commit, merge, tag

| Step | Result |
|------|--------|
| Commit | `a4f951e` `feat(PRETOOL-SPEAK): speak and show her own pre-lookup line (message.interim)` |
| Tip `-Promote` | **PASS exit 0** · `%TEMP%\zola-test-gate\20261204-120832` (progress aside) |
| Merge | ff into `main` on live (`b641408..a4f951e`) |
| Merged tip `-Promote` | **PASS exit 0** · `%TEMP%\zola-test-gate\20261204-121520` |
| Tag | annotated `pretool-speak` → `a4f951e`; pushed `refs/tags/pretool-speak` (branch name clash avoided) |
| `main` / live | `a4f951e` after `git pull --ff-only origin main` |

---

## Phase 6 — Promotion + closeout

**Brian:** *"Promote pretool-speak to stable after the merge."*  
**Plugin (Brian):** *"No plugin or profile changes expected. If Prepare shows any plugin difference, stop and ask me."*

### Leftover checks

| Point | serve (`-p zola` isolated) | stable watcher |
|-------|----------------------------|----------------|
| At Switch | **0** | **0** |
| Before start | **0** | **0** |
| After first start | **one** logical (launcher 34052 → child 25816) | **one** logical (launcher 16064 → child 7364) |

### Prepare / Switch

| Item | Value |
|------|-------|
| Prepare | tag `pretool-speak` @ `a4f951e`; plugin compare **equal=True** (added/removed/changed empty) |
| Note | temp worktree remove hit "Filename too long"; cleaned with `\\?\` rmdir + `git worktree prune` (same as SERVE-CLOSE) |
| Switch | **SUCCESS** backup `pretool-speak-20261204-122404`; drill databases=5 files=830 credentials=5 PASS |
| Plugins | none applied (equal) |
| Identity | `current.txt=pretool-speak`; shortcut → `C:\Users\test\Zola\stable\pretool-speak\Zola.Client.exe`; `build-role.json` role=stable tag=pretool-speak commit=`a4f951e` |

### Stable check

| Step | Result |
|------|--------|
| Start | **12:25:04** identity `tag=pretool-speak`; `serve_job_bound launcher=34052 child=25816`; `proc=serve event=start`; no orphan |
| Voice | “What's on my calendar tomorrow?” → interim **“I'll check tomorrow's calendar.”** above answer (“Nothing scheduled tomorrow…”) |
| Text | “Any new email?” → interim **“I'll check the live mail queue.”** above answer (shown, silent) |

### Experience (Brian verbatim, Phase 4 — holds for stable)

> In each case, she told me first before providing the response. The text showed in the bubble on top of the response. The response felt natural and broke up the time needed for the lookup.

### Closeout

| Item | Result |
|------|--------|
| KI-SP1-PRETOOL | **resolved** (numbers above) |
| KI candidate | **KI-SP1-INTERIM-RELOAD** (low): reloaded conversations omit interim lines |
| Docs commit | this progress + `KNOWN_ISSUES.md` |
| Worktree | git worktree removed/pruned; disk folder `zola-windows-pretool-speak` may remain (Permission denied / Cursor lock) — reported under KI-PROC1-WT |