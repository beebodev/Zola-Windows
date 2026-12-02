# SP1-T3 — Progress

**Prompt:** v1.1 · SHA-256 `1195b942ca55769b4cefdfccda81c1e9da62bcd4f44503bfe707a3fbdba1f3e7` (verified 2026-12-02)  
**SOP:** v3.0 · full lane · SPEECH1 Track T3  
**Build plan:** `SPEECH1_BUILD_PLAN.md` v1.1 · §Track T3 · SP-D13, SP-D16, SP-D17, SP-D18, SP-D19, VD-1, P7-D01, P7-D07, R1  
**Worktree:** `C:\Users\test\Dev\zola-windows-sp1-t3` · branch `sp1-t3`  
**Previous:** SP1-T2 merged at `d63b37d`, tag `sp1-t2`  
**Guardrails:** G-SCOPE · G-NO-NEW-BEHAVIOUR · G-ONE-PATH · G-STALE · G-NO-SILENT-DELETION · G-SECRETS · G-HERMES-TTS-OFF · G-STABLE-INTACT · G-PRIVACY · G-ISOLATION · G-GATE · G-PUSH · G-STOP · G-NO-RESTART · G-FIX-LOG · G-COST

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | Progress-doc commit `efe8c9e` on `sp1-t3` from `origin/main` @ `d63b37d` |
| 2 Inventory and removal plan | done | Approved 2026-12-02; commit `55d884e` |
| 3 Client removals | done | Commit `c3ad895`; monitor kept (comparison + KillOwnedPlayers only) |
| 4 Deepgram, profile and identity | done | Commit `226c91b`; plugin deleted; suite retired; fail-closed TTS |
| 5 Review fixes | done | Commit `4a0fccf` W1/W2; gate suites PASS (dirty-only exit 3 before commit) |
| 6 Dev smoke | done | Report below; artifact `sp1-t3-smoke/PHASE6_SMOKE_REPORT.md` |
| 7 Smoke fixes | done | K1+K2+K1b-log; K3 no-op; re-test pass; Brian go-ahead for Phase 8 |
| 8 Commit, merge and closeout | done | Merge `342206e`, tag `sp1-t3`; stable Deepgram intact |

---

## Phase 1 — Setup

### Baselines

| Item | Value |
|------|-------|
| Prompt SHA-256 | `1195b942ca55769b4cefdfccda81c1e9da62bcd4f44503bfe707a3fbdba1f3e7` — **match** (developer-supplied, verified before Phase 1) |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `d63b37dcf766154ca7487c7ce1c3b16505a8e104` · clean · = `origin/main` before the worktree |
| `git fetch` | done before the worktree |
| `origin/main` (after fetch) | `d63b37dcf766154ca7487c7ce1c3b16505a8e104` · `d63b37d Merge branch 'sp1-t2'` (≥ expected `d63b37d`) |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` · detached HEAD @ `345cd2b057a452236de401d3534b8502a7465e8d` · `git status --porcelain` empty · pin match · tag `v2026.9.14` |
| Worktree | `C:\Users\test\Dev\zola-windows-sp1-t3` · branch `sp1-t3` from `origin/main` @ `d63b37dcf766154ca7487c7ce1c3b16505a8e104` |
| Upstream | `sp1-t3` tracks `origin/main` (created by `git worktree add -b`). Nothing is pushed from this branch. Merges use a detached HEAD and `git push origin HEAD:main`, as in T1/T2. |
| Live checkout after worktree | still `main` @ `d63b37d` · clean · not modified |
| Progress-doc commit | `efe8c9e4550d12514916e38d1f57bd7c14dc4a50` `docs(SP1-T3): progress doc` |
| Closeouts cited by prompt | `claude/SP1_T1_CLOSED.md` and `claude/SP1_T2_CLOSED.md` not found under Dev; T0/T1/T2 progress docs used as records |

### Cartesia characters sent

0 (no synthesis this phase).

### Key-string search

Phase 1 opened no key file. Phase 2 STOP search: 0 hits for `sk-…` / `dg_…` / `DEEPGRAM_API_KEY=` under client, plugins, gate, identity, and this progress doc. Key file not opened.

---

## Phase 2 — Inventory and removal plan (STOP)

Worktree tip at Phase 1 commit: `efe8c9e`. Inventory written then approved 2026-12-02 (section below).
Nothing removed in Phase 2. Cartesia characters sent: **0**. No key file opened.
Stable profile and build read-only. Dev profile read-only in Phase 2.

### 1. Release rule per capture kind (after T3)

Kinds are declared at `CaptureLifecycle.cs:13-20`. Owner accepts the same strings (`speech-owner/listener/session.py:39-40`).

| Kind | What may open it after T3 | Authorizing event / action | Generation and ids that must hold |
|------|---------------------------|----------------------------|-----------------------------------|
| Wake | Owner `wake_detected` while Resting | `VoiceController` Resting + wake (`VoiceController.cs:518-532`, `4569-4605`) | Fresh lifecycle generation; owner wake id bound only for Wake (`OwnerSpeechEngine.cs:452-455`); listener verifies wake id (`session.py:237-244`). No reply generation. |
| Manual (button / Ctrl+Space) | User mic toggle while `CanStartCapture` | `MainWindow.xaml.cs:650-674` → `ToggleCaptureAsync` (`VoiceController.cs:2033-2047`) | Fresh lifecycle generation; no reply/clarify id. Gate, Voice mode, not speaking, not locked. |
| FollowUp | Current owner generation's `safe_to_listen` for the **active reply** whose release was armed | Owner `safe_to_listen` → natural `PlaybackFinished` → **immediate** `StartCaptureAsync(FollowUp)` (quiet window removed) | Frozen `_followUpGeneration` must still match (`VoiceController.cs:2272-2471`); owner capture binds `reply_id` to `_openedById` (`OwnerSpeechEngine.cs:452-470`, `1060-1065`). Stale `safe_to_listen` (other id / old generation) opens nothing (`OwnerSpeechEngine.cs:675-683`, `1047-1079`). |
| Clarify | Current owner generation's `safe_to_listen` for the **active clarify line** | Same owner bout; `OpenClarifyAnswerCaptureAsync` (`VoiceController.cs:1175-1226`) — already no quiet window | Question-token generation current; clarify id mandatory (`CaptureLifecycle.cs:250-259`); broker request still open in current session (`MainWindow.xaml.cs:268-281`). |
| EchoReopen | Admitted echo on a FollowUp only (not Clarify), ≤3 times | After echo drop, delayed reopen (`VoiceController.cs:117-118`, `2656-2675`, `2832-2855`) | Same follow-up generation; gate/mode/`AwaitingAnswer`. **Without the quiet window:** EchoReopen keeps its **own** 0.5 s delay (`EchoReopenDelaySeconds`); that delay is not the follow-up quiet rule and stays. |

| Interrupt / mode | Effect on pending or open capture |
|------------------|-----------------------------------|
| Stop | `InvalidateCapture` then TTS/owner cut (`VoiceController.cs:1382-1386`, `2921-2964`). Follow-up cancelled before cut. |
| Client cancel / mic stop / new turn / typed submit / session replace / app close | `InvalidateCapture` (same authority). |
| Text mode | Abandons question, invalidates capture, voice.toggle off, disarms wake (`VoiceController.cs:1977-2009`); late transcript dropped `mode_text` (`TranscriptAdmission.cs:72-76`). |
| Lock / suspend | Gate on; abandon question; invalidate; voice.toggle off; disarm wake (`VoiceController.cs:1480-1559`). |
| Owner failure / latch loss | `FailOpenBout` + `LoseCapture`; forced finish; idle status; follow-up cancelled (`OwnerSpeechEngine.cs:652-660`, `998-1035`; `VoiceController.cs:621-638`). |
| Owner restart (new generation) | `LoseCapture`; idle; wake re-armed from Resting (`OwnerSpeechEngine.cs:938-960`; `VoiceController.cs:4117-4133`). |
| Stale `safe_to_listen` | Dropped: wrong generation before handler (`OwnerSpeechEngine.cs:675-683`); wrong/other id ignored (`1047-1079`); while clarify pending, reply id cannot release (`1158-1165`). **Never opens a capture.** |

### 2. Every current listen-release path

| Path | Today | After T3 | Notes |
|------|-------|----------|-------|
| Owner `safe_to_listen` bout | Authoritative natural release after drain + 220 ms tail (`speech-owner/engine.py:23-34`, `383-392`) | **Kept** | Only FollowUp/Clarify opener. |
| Physical `TtsPlaybackMonitor` bout (450 ms debounce) | Emits BoutStopped (`TtsPlaybackMonitor.cs:439-527`; debounce default `PresenceLife.cs:90-94`) | **Listen role removed** | With `OwnerDrivesMouth`, presence only compares (`PresenceAnimator.cs:583-621`). Does not authorize capture today either. |
| Estimate (P7-D06) | Question and follow-up estimate / `forced_estimate` / `monitor_unavailable` (`VoiceController.cs:53-72`, `980-1147`, `3317-3492`) | **Removed** as a capture opener | Owner-not-ready already refuses estimate open (`VoiceController.cs:3371-3410`; check `owner not ready does not open the estimate follow-up`). |
| 450 ms monitor debounce | Physical bout end delay | **Removed with listen role** (or stays only if monitor kept for non-listen consumers) | Not a capture opener in owner mode. |
| 0.5 s quiet window | `FollowUpPostBoutQuietSeconds = 0.5` after natural bout (`VoiceController.cs:67`, `3496-3543`) | **Removed** | Intended behaviour change: follow-up at `safe_to_listen`. |
| EchoReopen 0.5 s delay | Separate from quiet (`EchoReopenDelaySeconds`) | **Kept** | Not a listen-release; post-echo reopen. |
| Lifecycle timers | start 3 s, pending 5/15 s, settle 30/180 s, lost-idle 65 s | **Kept** | Not listen-release authorities. |
| Owner drain-idle failure 5 s | Forced release, not `safe_to_listen` | **Kept** | Fail-closed. |

**Follow-up flow after removal (step by step):**

1. Reply acceptance → `PlaybackStarted` (`OwnerSpeechEngine.cs:162-206`).
2. `message.complete` arms `_followUpArmed` and freezes generation (`VoiceController.cs:2134-2200`).
3. Owner emits `playback_finished` (drain) then `safe_to_listen` (+220 ms).
4. Client accepts only current generation + releasable reply id → `PlaybackFinished(Natural)` (`OwnerSpeechEngine.cs:1047-1079`).
5. `VoiceController` records bout stop (`621-711`).
6. **New:** call `OnFollowUpTimerAsync` / open FollowUp **immediately** (no quiet loop at `3496-3543`).
7. Generation/gate/mode/turn checks → `StartCaptureAsync(FollowUp)` (`2895-2918`).
8. Owner `open_capture` → `capture_accepting` → lifecycle `listening`.

Clarify already skips the quiet window (`VoiceController.cs:1032-1076`, `1150-1166`).

### 3. Playback-monitor consumers

| Consumer | Uses monitor for | After T3 | Behaviour check |
|----------|------------------|----------|-----------------|
| `PresenceAnimator` / mouth | Owner mode: comparison logging only (`PresenceAnimator.cs:583-621`); non-owner: drives mouth | **Keep monitor** for comparison logging + `KillOwnedPlayers`; mouth stays on owner `MouthLevel` | Mouth moves during speech / stops after (smoke); owner mouth event checks |
| Proactive `prepareMonitor` | Starts physical monitor (`MainWindow.xaml.cs:226-234`, `860-873`) | **Keep start** if monitor kept; listen role unused | Proactive delivered/uncertain ledger checks (`SpeechChecks.cs`) |
| Proactive / supervision kill | `KillOwnedPlayback` → ffplay under serve (`MainWindow.xaml.cs:230`; `MainWindow.Supervision.cs:96`) | **Keep** as failsafe while Hermes TTS could still exist on stable-era paths; no listen authority | Kill path still callable; G-HERMES-TTS-OFF smoke (0 ffplay under serve) |
| Proactive ledger / echo tail | Owner `PlaybackStarted`/`Finished` + `SpeechEchoGuard` 2 s (`MainWindow.xaml.cs:237-247`; `SpeechConstants.cs:11`) | **Unchanged** (already owner events) | Echo haystack / playback guard checks; D7(a) proactive opens no capture |
| Clarify / follow-up release | `IsPlaybackMonitorAvailable` is **owner ready** (`OwnerSpeechEngine.cs:127-142`), not physical monitor | **Rewire names if needed**; authority stays owner | Follow-up / clarify owner checks |
| Zira code reads | Independent WAV path (`LocalCodeVoice.cs`); not a monitor consumer | **Unchanged** (R1) | Code-read checks / smoke |
| Core Systems Voice row | Owner latch / listening-down (`SystemsCopy.cs:184-203`) | **Unchanged** | Restart-notice checks |
| `ChatSpeechGateway` | Speaks via `ISpeechEngine` only | **Unchanged** | Proactive speech checks |
| `HermesSpeechEngine.BindPlaybackProbe` | Defined, **no call site** | Goes away with class removal | — |

**Verdict:** keep `TtsPlaybackMonitor` for presence comparison + kill failsafe; **remove its listen-release role** (already unused for capture in owner mode). Do not delete the class in T3 unless a later review shows zero remaining consumers after Deepgram retirement.

### 4. `HermesSpeechEngine` and the seam

**Remove:** `HermesSpeechEngine.cs` (entire class) and every forbidden executable call it owns: `voice.tts`, `voice.record`, `wake.start/stop/pause/resume/status` (`HermesSpeechEngine.cs:5-13`, `86-189`). Live construction is already owner-only (`MainWindow.xaml.cs:190-195`; `OwnerSpeechEngine.Live.cs:3-8`).

**Also remove:** `listenOnOwner` / `_capture` fallback branches used only for tests/legacy (`OwnerSpeechEngine.cs:46-70`, `319-434`); Hermes-only status string mapping stays as lifecycle vocabulary (`"listening"` / `"idle"`) because `CaptureLifecycle` still consumes those strings (`CaptureLifecycle.cs:57-59`) — keep the semantics, drop the Hermes engine.

**`voice.toggle` still needed (allowed):**

| Action | Why |
|--------|-----|
| `on` | Voice mode / gate open enables Hermes voice flag without opening mic (`methods_voice.py:627-639`; `VoiceController` gate/mode sync) |
| `off` | Stop / lock / Text mode tear down continuous capture + force TTS off (`methods_voice.py:640-649`) |
| `status` | Probe `enabled` + `tts` for restore / gate steps |
| `tts` | Force `HERMES_VOICE_TTS` off when status shows TTS on (`VoiceController.cs:2487-2526`, stop/gate sequences) |

**What `HERMES_VOICE` still changes in Hermes (pin `345cd2b`):** voice mode flag; barge eligibility; whether `voice.record` would be accepted (client must not call it); stop-phrase/end-chat; toggle on/off teardown. It does **not** select the TTS provider. `HERMES_VOICE_TTS` independently gates synthesis (`methods_voice.py:47-48`, `652-669`).

**`ISpeechEngine` afterwards:** keep the current intent surface (speak / stop / clarify / voice.toggle trio / capture start-stop-bind / wake arm-disarm-pause-resume-status / events / bout flags). Delete Hermes implementation only. Optional later cleanup (not required for T3 behaviour): replace `ChatSocket.RpcReply` with a neutral reply type — **propose leave RpcReply for this track** (G-NO-NEW-BEHAVIOUR; seam shape change risks T1/T2 paths).

### 5. Stale-capture rule (G-STALE) and `_closedCaptureIds` trim

**Authority (independent of the set):** admit ack / accepting / candidate / ended / failed only when generation matches current owner **and** id is the currently authorized open/ack id.

| Event | Generation check | Id check |
|-------|------------------|----------|
| Any owner line | Drop if ≠ current (`OwnerSpeechEngine.cs:675-683`) | — |
| capture ack | — | closed-set refuse; must equal `_captureAckId` (`787-805`) |
| capture_accepting | — | must equal `_activeCaptureId` (`815-822`) |
| capture_candidate | — | closed-set refuse; not cancelling; equals `_activeCaptureId` + accepted (`849-866`) |
| capture_ended / failed | — | matches active/cancelling; adds to closed set (`875-906`) |
| LoseCapture / accept timeout | — | closes ids; adds to closed set (`964-1035`) |

**Proposed trim:** clear `_closedCaptureIds` when owner generation changes (inside/after `LoseCapture` on generation change), and optionally bound to last N (e.g. 32) as a belt. Generation drop already rejects other-generation events; active-id equality rejects random GUID reuse. Trim must not make a late event for a trimmed id admissible — tests below prove it.

**Tests that must pass after trimming (none reach `TranscriptReady`):**

1. Late candidate for a trimmed id  
2. Duplicate candidate  
3. Candidate after cancel  
4. Candidate from previous generation after owner restart  
5. Ack after accept timeout  

### 6. Deepgram retirement (G-STABLE-INTACT, G-HERMES-TTS-OFF)

#### Stable TTS command path (read-only)

| Build | Profile | Script path in `config.yaml` |
|-------|---------|------------------------------|
| Stable `fix-s51m` | `%LOCALAPPDATA%\hermes\profiles\zola\` | `C:\Users\test\AppData\Local\hermes\profiles\zola\zola-tts\deepgram_tts.py` |
| Dev | `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev\` | `C:\Users\test\AppData\Local\hermes-dev\profiles\zola-dev\zola-tts\deepgram_tts.py` |

Stable does **not** point into `C:\Users\test\Dev\zola-windows\hermes-plugins\…`. The AppData file is a regular file (not a link into the checkout). **Repo plugin deletion does not break running stable.** Profiles are separate (`zola` vs `zola-dev`), so **dev profile edits do not touch stable**.

**Proposal:** delete `hermes-plugins/zola_tts/` (script + tests) in T3; leave both AppData copies alone; record deleting the **stable AppData** script (and provider) as a **promotion** step. Gate suite `zola_tts` floor 9 → retire suite (or floor 0 with recorded reason: plugin removed; SP-D16 / PR-D01).

#### Hermes with no / failed provider (pin `345cd2b`)

- Command provider present but command missing / nonzero / timeout → **error envelope, no Edge fallback** (`tts_command_provider.py:309-342`; `tts_tool.py:319-364`).
- Provider name `deepgram` with **no** command row and no plugin → `_select_builtin_engine` **falls through to Edge** if edge-tts is importable (`tts_tool.py:198-212`, `319-344`). **Unsafe if TTS is on.**

**Supported configuration that guarantees no audible Hermes fallback (propose for approval):**

1. **Primary (already live):** client keeps `HERMES_VOICE_TTS=false` via `voice.toggle` on/off/status/tts (VD-1 / T1). Per-turn evidence: `reply_tts ok=true tts=false`, 0 `voice.tts`, no ffplay under serve.  
2. **Dev + template config:** remove `tts.providers.deepgram` and do **not** leave `tts.provider: deepgram` bare. Set `tts.provider` to a **fail-closed command stub** (non-built-in name + command that exits nonzero / missing script) **or** leave provider unset only if paired with TTS-off proof — prefer an explicit fail-closed command so a mistaken TTS-on cannot reach Edge.  
3. **Edge block** may remain in the file as inactive historical keys (template today) only if (1)+(2) hold; otherwise strip active selection away from Edge.  
4. Checks for start-up / reconnect / voice re-sync / TTS toggle / missing command: exercise without Hermes source edits where possible (client scripted session + profile fixture).

#### Retirement list

| Item | Action |
|------|--------|
| Template `zola-architecture/identity/VOICE_CONFIG.md` yaml block lines 11–23 (deepgram provider) + prose 53–56 | Remove / rewrite provider config (Brian-approved identity wording for prose is item 7 — separate) |
| Dev profile `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev\config.yaml` | Backup + diff; remove deepgram provider keys; apply fail-closed TTS config above |
| Stable profile / AppData script | **Untouched** |
| `hermes-plugins/zola_tts/` | **Delete** (stable cleared: not in live checkout path) |
| Gate `zola_tts` suite + floor 9 | Retire suite / lower with recorded reason |
| Client Deepgram/Pandora audio calls | None today; infrastructure key-path guards **stay** |
| Deepgram key guard rows | **Stay while key file may exist** (deliberate deviation from plan; record) |
| Deepgram key file | Brian deletes later |

### 7. Identity wording (quote only — no replacements)

**SOUL path:** `zola-architecture/identity/SOUL.md`

Voice-related lines (provider names do not appear; speaking-style only):

| Lines | Text |
|------|------|
| 7–9 | `I speak naturally and adapt to the moment. Sometimes Brian needs a detailed explanation; sometimes he just needs a straight answer.` |
| 35–40 | `… We mostly talk out loud, with text when he'd rather type, and through his phone I can see his texts and the notifications he's chosen to share. …` |
| 42–64 | Full section **How I talk out loud** (composed/unhurried; not bubbly/customer-service; quiet warmth; short first sentence; natural sentences; no document formatting; times/numbers; never read timestamps; one clear question; stop when useful). |
| 122 | `I never guess, repeat or make up a verification code; only the code reader says or shows it.` |

**`zola-architecture/identity/VOICE_CONFIG.md` voice / provider lines:**

| Lines | Topic |
|------|-------|
| 11–23 | Live yaml: `tts.provider: deepgram`; Edge Sonia block; deepgram command provider; model `aura-2-pandora-en`; speed `0.95` |
| 53–56 | Prose: Deepgram active; Edge inactive; Pandora model; speed; key file path named (not opened) |
| 57–61 | `voice.*` behaviour keys |
| 89–106 | Historical Sonia / Edge P4-VOICE |
| 108–125 | Historical command-provider Edge |
| 127–142 | Barge-in off |
| 165–177 | ffplay / Edge mp3 playback setup |
| 192–208 | Tuning log: Aria, Sonia, Edge, Deepgram/Pandora, speeds |

**Don't propose replacements.** Claude drafts; Brian approves; Phase 4 applies verbatim to exactly the quoted lines.

### 8. T0 / characterization checks

T0's three source-text gaps (G1 quiet, G2 estimate-vs-bout, G3 Stop-before-cut) were never landed as source checks (`SP1-T0_Progress.md:318-342`). Live coverage is in `OwnerSpeechChecks.cs` / `SpeechChecks.cs`.

| Check | Plan |
|-------|------|
| `natural follow-up opens after the quiet rule` (`OwnerSpeechChecks.cs:301`, `334-355`) | **Updated** — old: natural finish + ~0.5 s quiet before capture; new: natural `safe_to_listen` / finish opens capture with **no** quiet delay (assert capture after short wait ≪ 500 ms, and not before finish). |
| `open owner bout at complete uses the quiet rule` (`:302`, `370-396`) | **Updated** — old: complete while bout open does not open until finish+quiet; new: complete while bout open does not open until **owner natural finish**; no quiet after. |
| `forced follow-up never opens` (`:303`, `398-414`) | **Unchanged** (owner-based; forced never opens). |
| `owner not ready does not open the estimate follow-up` (`:306`, `450-466`) | **Updated** — old: estimate window elapses, still 0 captures; new: assert **no estimate path** can open (same outcome; rename/assertion text to owner-not-ready / no-opener). |
| `forced stop before reply arm skips follow-up and rests` | **Unchanged** |
| `follow-up stays blocked while clarify is pending` | **Unchanged** |
| `live constructor does not wrap Hermes` / `scripted session sends no wake or record rpc` | **Unchanged** (strengthen after class deletion: file absent). |
| `proactive safe_to_listen opens no capture` | **Unchanged** (D7(a) / SP-D13) |
| Stale / other-id `safe_to_listen` checks | **Unchanged** |
| Owner restart notice checks (`:83-99`) | **Unchanged** (item 10) |
| New: G-STALE trim suite (item 5 list) | **Add** |
| New: no monitor/estimate/debounce/timer opens capture | **Add** (owner-based; not silent delete of G1/G2) |
| SpeechChecks proactive / echo / quiet-hours | **Unchanged** |
| DevChecks Deepgram key-path guards | **Unchanged** (retained by design) |
| zola_tts unittest suite | **Removed** with plugin (reason: SP-D16 retirement; floor recorded) |

### 9. Timing baseline from T2 (comparison for smoke)

Source: T2 Phase 6 resumed run, 46 follow-ups (`SP1-T2_Progress.md`).

| Interval | Median | Worst |
|----------|-------:|------:|
| drain → `safe_to_listen` | 223 ms | 229 ms |
| `safe_to_listen` → capture request (`follow_up_open`) | **514 ms** | **525 ms** |
| capture request → `capture_accepting` | 19 ms | 41 ms |
| drain → `capture_accepting` | 758 ms | 781 ms |

T2 also reported drain→accepting ≈ 20/42 ms for the last hop in one summary line; the table above is the QPC split used for comparison. The **514 ms** safe_to_listen→request is dominated by the 0.5 s quiet rule; after T3 that hop should collapse toward ~0–50 ms scheduling delay. Pre-roll floor (drain + 220 ms) unchanged → opening words kept.

### 10. Owner-restart notice — current rule

T1 decision (`SP1-T1_Progress.md`): Voice row shows **RESTARTING** while supervising a restart; conversation line only when Stopped or keeps failing; one bubble until next `owner_ready`; words: *"My voice isn't working right now — I'll answer here in text."*

**Code:**

- Row Restarting: `SystemsCopy.cs:196-198`
- Row No speech when Stopped/keeps-failing: `186-188`
- Notice text: `OwnerRelease.cs:12-19`
- Bubble only if `KeepsFailing || Latch == Stopped` — **not** Restarting: `MainWindow.xaml.cs:949-963`
- Latch reset on Ready: `MainWindow.xaml.cs:217-223`
- Checks: `OwnerSpeechChecks.cs:83-99`

Smoke: brief restart → no conversation line; terminal failure **simulated in a check** → exactly one line.

### 11. Leak and noise metrics

| Metric | Definition | Smoke counts |
|--------|------------|--------------|
| `lead_echo_match` | How many of the candidate's **first 5** words match, in order, inside the **last 8** words of the line whose `safe_to_listen` opened the capture. ≥ 2 → possible lead echo of her closing words into Brian's turn. | Every FollowUp/Clarify candidate's value; flag any ≥ 2 |
| `noise_dropped` | Peak-VAD gate **0.95** (`NOISE_FILTER_MODE=enforce`, `NOISE_MIN_PEAK_VAD=0.95`). Log: `noise_dropped dur=<ms> peak=<p> tokens=<n> capture=<id>`. | Every drop in the run; silent-noise follow-up must submit **0** |

### 12. Smoke coverage decision (for developer approval)

Build plan asks to repeat T1+T2 smokes. Prompt proposes the shorter Phase 6 script. Mapping:

| # | T1/T2 smoke item | T3 plan | Why |
|---|------------------|---------|-----|
| 1 | Startup / one-build / owner role / pipe / models / mic open / Watch-ServeMic | **re-run** | Isolation + G-ONE-PATH evidence |
| 2 | Immediate follow-up pairs (calendar / turbocharger style) | **re-run** (prompt lines 1–2) | Quiet-window removal timing |
| 3 | Silent-noise follow-up | **re-run** (prompt line 3) | noise_dropped / no submit |
| 4 | Mid-thought pause | **re-run** (prompt line 4) | Listener unchanged but release timing changed |
| 5 | Clarify by voice + draft-only | **re-run** (prompt line 5) | Clarify release path touched |
| 6 | Stop mid-reply | **re-run** (prompt line 6) | InvalidateCapture still required |
| 7 | Text mode then wake | **re-run** (prompt line 7) | Mode path |
| 8 | Unprompted line / D7(a) | **re-run** if occurs (prompt line 8) | SP-D13 |
| 9 | Owner-kill mid-reply + notice rule | **re-run** (prompt step 3) | Notice + recovery |
| 10 | G-HERMES-TTS-OFF / forbidden calls / serve mic 0 | **re-run** | Deepgram retirement / Hermes off |
| 11 | lead_echo / self-admissions / opening word / timings vs T2 | **re-run** | Metrics |
| 12 | Stable still Deepgram after close | **re-run** | G-STABLE-INTACT |
| 13 | Experience check | **re-run** | Required |
| 14 | T1 five long-reply timing-belt/email/weather variants | **relies on T2/T1** | Same owner speak path; T3 only removes listen release / Hermes engine / Deepgram — speaking path unchanged (G-NO-NEW-BEHAVIOUR) |
| 15 | T2 wake paused×5 / continuous×5 / false-wake room | **relies on T2** | Wake path not retired; no Hermes wake RPCs already |
| 16 | T2 spoken send-approval email | **relies on T2** | Not a listen-release concern; removal can't affect SMTP path |
| 17 | T2 mic-loss Don't-allow | **relies on T2** | Owner capture device path unchanged |
| 18 | T2 manual mic-button | **relies on T2** | Manual kind unchanged |
| 19 | T2 CPU/memory baselines (full) | **re-run** abbreviated vs T2 | Prompt asks owner/client CPU/memory against T2 |
| 20 | Mouth animation | **relies on T1** | Owner mouth events unchanged; monitor listen role unused |
| 21 | Cartesia character totals | **re-run** (record) | Cost guard |
| — | Default-device live | **unverified** | Still one-device / fake-only gap from T2 |
| — | S3 latency tuning / Stop-until-text / tool approval cards | **unverified** / out of scope | Known issues; do not fix |

**Proposed default:** run the prompt's Phase 6 script as written. Developer may add rows back to **re-run** at this STOP.

### 13. Files to change (expected size / risk)

| File | ~bytes now | Change | Risk to T1/T2 speak/listen |
|------|-----------:|--------|----------------------------|
| `Speech/HermesSpeechEngine.cs` | 6830 | **Delete** | Low — not constructed live |
| `Speech/OwnerSpeechEngine.cs` | 35081 | Trim `_closedCaptureIds`; remove capture fallback; keep toggle | Medium — capture ack/candidate path |
| `Speech/ISpeechEngine.cs` | 2132 | Docs only / optional cleanup | Low if RpcReply kept |
| `VoiceController.cs` | 182138 | Remove quiet window; remove estimate openers; FollowUp on `safe_to_listen` | **High** — follow-up/clarify release |
| `Presence/TtsPlaybackMonitor.cs` | 21462 | Keep; ensure no listen authority | Low |
| `Presence/PresenceAnimator.cs` | 35530 | Keep comparison; no listen | Low |
| `Voice/CaptureLifecycle.cs` | 31091 | Only if status mapping comments | Low |
| `Zola.Client.Checks/OwnerSpeechChecks.cs` | (suite) | Update quiet/estimate checks; add G-STALE / no-opener | Medium — floors |
| `hermes-plugins/zola_tts/*` | 5875+10929 | **Delete** | Gate floor only; stable AppData intact |
| `tools/test-gate/Suites.psd1` / `floors.json` | 6674 / 1129 | Retire `zola_tts` / record floor | Gate |
| `identity/VOICE_CONFIG.md` | 18921 | Template provider + Brian wording | Profile restore docs |
| `identity/SOUL.md` | 10587 | Only Brian-approved lines | Identity |
| Dev profile `config.yaml` | (outside repo) | Backup + provider removal | Dev Hermes TTS only |
| This progress doc | — | Ongoing | — |

**Out of scope / do not touch:** echo matcher, 2 s tail, D7(a), Stop behaviour, Zira, Hermes source, stable build/profile, Deepgram key file deletion, SOUL speaking-style beyond approved lines, S3/restart tuning.

### Phase 2 approvals (2026-12-02)

Developer approvals, recorded verbatim where marked:

1. Release-rule table approved, incl. EchoReopen keeping its own 0.5 s delay.
2. Quiet window, estimate openers and the monitor's listen role are removed; FollowUp opens at the current generation's `safe_to_listen` for the active reply.
3. `TtsPlaybackMonitor` kept for presence comparison logging + the `KillOwnedPlayers` failsafe, with no listen authority. **Only consumers after T3:** presence comparison logging; `KillOwnedPlayers` failsafe.
4. Delete `HermesSpeechEngine`. Keep `voice.toggle` on/off/status/tts as the allowed calls. Keep `ChatSocket.RpcReply` on `ISpeechEngine` for this track.
5. `_closedCaptureIds`: clear on owner generation change, plus a bound of 32. The authority stays generation + active-id equality. The five G-STALE tests are required.
6. Deepgram: delete repo `hermes-plugins/zola_tts` and retire the `zola_tts` gate suite (recorded reason: SP-D16, plugin removed; floor 9 → suite retired). Stable profile and its AppData script untouched; deleting them is a promotion step.  
   Hermes TTS config, in the template AND the dev profile:  
   - `tts.provider` set to a fail-closed command provider (a non-built-in name whose command always exits non-zero, e.g. `cmd /c exit 1`; no script shipped);  
   - remove the deepgram provider block, and remove Edge from the active config, so no path can fall through to Edge;  
   - keep the client's TTS-off (`voice.toggle`) as the primary guard.  
   Add checks for the reachable no-fallback cases. Dev profile: Zola closed, timestamped backup, before/after diff. Guard rows stay.  
   *(Applied in Phase 4.)*
7. IDENTITY WORDING (Brian, verbatim: "Approve as written"). Apply verbatim in Phase 4:  
   - `SOUL.md`: **NO change in T3.** Speaking-style lines are T4.  
   - `VOICE_CONFIG.md` lines 53–56 (current voice prose) are replaced by exactly:  
     "Zola's voice is Cartesia Julia (British; voice 273f9ef7-9fc2-4def-88bb-ab108c6249ca, model sonic-3.6-2026-08-27), spoken by the Zola speech owner, a separate supervised process, never by Hermes. Hermes text-to-speech is held off at all times, and the provider above is a fail-closed stub so nothing can fall back to another voice. If Cartesia or the speech owner is unavailable, her voice fails closed and the app says so in text; there is no backup voice (SP-D16). Verification codes are read only by the local Zira voice, never by Julia (R1). The Cartesia key lives in the running build's own secrets folder and is never written here."  
   - Add this exact line as a header at the top of each of the sections at lines 89–106, 108–125 and 165–177, and under the 192–208 tuning log heading:  
     "Superseded — kept for the record; none of these settings are in use (SP-D09, SP-D16)."  
   - Append to the tuning log, exactly:  
     "2026-11-16: Cartesia Julia chosen blind (SP-D09). 2026-12: Deepgram/Pandora retired (SP-D16)."  
   - Lines 11–23 (yaml) follow item 6, not this wording. Lines 57–61 and 127–142 are unchanged.  
   *(Applied in Phase 4.)*
8. Check plan approved (quiet/estimate → owner assertions; nothing silently deleted).
9. T2 baseline accepted. Expected after T3: `safe_to_listen` → request ≈ 0–50 ms; drain → accepting ≈ 240–300 ms (vs 758 ms).
10. Restart-notice rule confirmed: a brief restart shows no line; a terminal failure shows exactly one (in a check).
11. Metric definitions accepted.
12. Smoke coverage table approved as proposed.
13. File list accepted.

Phase 2 inventory + approvals commit: `docs(SP1-T3): Phase 2 inventory and approvals`.

---

## Phase 3 — Client removals (STOP)

Applied approved items **1–5, 8, 10**. Deepgram / identity (6–7) wait for Phase 4.

### What changed

| Item | Result |
|------|--------|
| FollowUp release | Opens at natural owner bout stop (`safe_to_listen`); **0.5 s quiet removed** |
| Estimate openers | Removed for FollowUp and Clarify (unavailable / forced / no-bout no longer open) |
| EchoReopen | Own 0.5 s delay **kept** |
| `TtsPlaybackMonitor` | **Kept**. Only consumers: presence comparison logging; `KillOwnedPlayers` failsafe. No listen authority |
| `HermesSpeechEngine` | **Deleted** |
| `voice.toggle` | Kept on/off/status/tts (only allowed Hermes voice RPC) |
| `ISpeechEngine` | Still returns `ChatSocket.RpcReply` |
| `_closedCaptureIds` | Clear on owner generation change; bound **32**; authority remains generation + active-id |
| Restart notice | Checks added: brief Restarting → no notice; Stopped/keeps-failing → notice condition |

### G-ONE-PATH search (executable)

| Group | Result |
|-------|--------|
| Forbidden `InvokeAsync("voice.record"\|"voice.tts"\|wake.*)` | **0** |
| `HermesSpeechEngine.cs` | **absent** |
| Allowed `InvokeAsync("voice.toggle")` | `OwnerSpeechEngine.cs:411` only |
| Retained text | Comments / timeline format strings still name `voice.record` / `wake.*` historically — not executable |
| Tests | Owner checks assert no wake/record RPC in scripted session; live ctor asserts Hermes file gone |

### Checks (G-NO-SILENT-DELETION)

| Check | Old | New / removed | Reason |
|-------|-----|---------------|--------|
| `natural follow-up opens after the quiet rule` | Natural + ~0.5 s quiet → capture | **Updated** → `natural follow-up opens at safe_to_listen` (capture within ~200 ms of natural finish; none before) | SP-D17 |
| `open owner bout at complete uses the quiet rule` | Finish + quiet | **Updated** → waits for natural finish, then opens without quiet | SP-D17 |
| `owner not ready does not open the estimate follow-up` | 10 s estimate window, 0 captures | **Updated** → `owner not ready does not open a follow-up` (short wait; refuse path) | estimate opener gone |
| `estimate and monitor-unavailable paths never open follow-up` | (was estimate assertion) | **Added** (same refuse path) | owner-based replacement for estimate checks |
| `forced follow-up never opens` | unchanged | unchanged | — |
| `live constructor does not wrap Hermes` | no Hermes in Live.cs | **Updated** — also requires `HermesSpeechEngine.cs` absent | class deleted |
| replaced source pair | hermes speak line defined | **Updated** → `HermesSpeechEngine is deleted` | G-NO-SILENT-DELETION |
| `brief restart shows no voice-down notice` | — | **Added** | item 10 |
| `terminal owner failure shows exactly one voice-down notice condition` | — | **Added** | item 10 |
| `trimmed closed id late candidate never reaches transcript` | — | **Added** | G-STALE + bound 32 |
| `previous generation candidate after owner restart never reaches transcript` | — | **Added** | G-STALE |
| duplicate / cancel / accept-timeout late paths | already present | unchanged | G-STALE suite |

Client checks: **395** passed, 0 failed (was floor 390).

### Floors

| Suite | Before → after | Reason |
|-------|----------------|--------|
| `client_checks` | 390 → **395** | New owner-release / G-STALE / restart-notice checks (SP1-T3 Phase 3) |

### Gate (dirty tree expected before commit)

All suites PASS at floors. Overall exit **3** = dirty working tree only (not a suite failure).

`speech_owner` 66/66 · `zola_tts` still 9/9 (Phase 4 retires it).

### Diff

`C:\Users\test\Dev\zola-spikes\prompts\SP1-T3_Phase3.diff` (~60 KB).

### Key / cost

Key-string search: **0**. Cartesia characters: **0**. No key file opened.

**STOP** — awaiting developer review before Phase 4.

---

## Phase 4 — Deepgram, profile and identity (STOP)

Applied Phase 2 approvals items **6** and **7** exactly.

### Deepgram / Hermes TTS (item 6)

| Action | Result |
|--------|--------|
| Repo `hermes-plugins/zola_tts/` | **Deleted** |
| Gate suite `zola_tts` | **Retired** from `Suites.psd1` + `floors.json` (reason: SP-D16, plugin removed; floor 9 → suite retired) |
| Template yaml (`VOICE_CONFIG.md`) | `tts.provider: zola_fail_closed`; command `cmd /c exit 1`; deepgram + Edge **removed** from active config |
| Dev profile | Backup `config.yaml.bak-SP1-T3-20261202-130054`; same fail-closed TTS; before/after at `SP1-T3_Phase4_dev-profile.diff` |
| Stable profile / AppData script | **Untouched** (still Deepgram/Pandora) — deletion is a promotion step |
| Guard rows (Deepgram key path) | **Retained by design** |
| Primary TTS-off | Client `voice.toggle` unchanged |
| `Sync-DevPluginTree` | No longer requires/copies `zola_tts`; still syncs workspace/memory/tools; skips phone + hold guard. **Outside original G-SCOPE** (`tools/dev/`); approved at Phase 4 review as a necessary follow-on to plugin deletion |
| DevTools check | Old: `sync copies deepgram into zola-tts…` → **Updated**: `sync copies workspace plugins and does not copy zola_tts phone or the hold guard` |

### Identity (item 7)

| Item | Result |
|------|--------|
| `SOUL.md` | **No change** |
| `VOICE_CONFIG.md` lines 53–56 prose | Replaced verbatim with Brian's Cartesia Julia paragraph |
| Superseded headers | Added to Sonia section, command-provider section, Edge/ffplay block, and under Tuning log (4× exact line) |
| Tuning log append | `2026-11-16: Cartesia Julia chosen blind (SP-D09). 2026-12: Deepgram/Pandora retired (SP-D16).` |
| Yaml 11–23 | Follows item 6 |
| Lines 57–61, 127–142 | Unchanged |

### Checks added

- `hermes tts template is fail-closed without deepgram or edge`
- `fail-closed tts command exits non-zero`
- `zola_tts gate suite is retired`

Client checks: **398** passed. Floor `client_checks` 395 → **398**.

### Search

- Forbidden executable Hermes voice/wake RPCs: **0**
- Allowed: `voice.toggle` only
- Plugin path absent
- Deepgram/Pandora/`zola_tts` remaining hits: guard rows, promotion tooling, historical VOICE_CONFIG sections, retirement comment — retained by design / until promotion
- Key-string search: **0**. Cartesia characters: **0**. `SOUL.md` clean.

### Diff

`C:\Users\test\Dev\zola-spikes\prompts\SP1-T3_Phase4.diff` (written at STOP).

**STOP.**

---

## Phase 5 — Review fixes

Brian (verbatim: "Approve both"):

- **W1:** Restored Zira verification-code bullet after the Cartesia Julia paragraph; only change from the pre-Phase-4 text is "never reaches Deepgram" → "never reaches a cloud voice". Julia paragraph kept; both are list items.
- **W2:** Tuning-log header replaced with: `Partly superseded — the Hermes voice, Edge and Deepgram entries are no longer in use (SP-D09, SP-D16); the echo-guard notes still apply.` Other three Superseded headers unchanged.

`Sync-DevPluginTree` / `Test-DevTools` change in `tools/dev/` recorded as outside the original G-SCOPE list, approved at Phase 4 review.

Commit `4a0fccf` `fix(SP1-T3): review fixes — voice config wording`. Gate suites PASS (dirty exit 3 only before that commit).

**STOP** was not used here — proceeded to Phase 6 per Brian.

---

## Phase 6 — Dev smoke (Brian present)

**Tip:** `4a0fccf` · started ~13:49 local 2026-12-02 · Watch-ServeMic on serve child 33412.

### Startup
One-build none. Dev Release from worktree: role=`dev`, pipe `\\.\pipe\Zola.SpeechOwner.dev`, wake models present, mic open, UI listening.

### Results (fields)
- Self-admissions: **0**
- lead_echo_match: **0×7, 1×1** (none ≥2)
- noise_dropped: **4** (ambient / silent follow-ups)
- Step 3 silent-noise: **nothing submitted**
- Short answers submitted: Monday works / No / It's for Brian… — **3/3**
- Follow-up `safe_to_listen→capture_accepting`: n=15, **median 17.8 ms, worst 22.9 ms** (T2 drain→accepting median 20 / worst 42; T2 quiet ~514 ms gone)
- Opening word kept on immediate answers (Brian-audible)
- Mid-thought split: **0/1**
- Clarify: asked aloud → answer bound → draft tools=3 approval=0; capture kind was **FollowUp** not Clarify (same T2)
- Stop: `released outcome=partial reason=stop`; turn interrupted; silent
- Text mode: no voice submit; wake works after (date admit)
- Unprompted line: none — skipped
- G-HERMES-TTS-OFF: `reply_tts ok=true tts=false` ×16; forbidden calls 0; serve capture_session **0** (Watch-ServeMic; poll-only not a pass)
- Owner-kill: quiet briefly at 14:05:28; restart ~2s; mic/pipe ~12s; **no conversation notice**; Restarting label not seen in display-state; **new owner then resumed the long reply** (`estimated-speech=631.8s`) until Stop/natural end; `are you back?` worked with no mode toggle
- Client WS ~550–700 MB; owner ~949 MB at end; Cartesia released chars ≈4920
- G-STABLE-INTACT: stable `tts.provider: deepgram` intact; Brian confirmed Deepgram voice (started 14:07:24, tag `fix-s51m`)

### Coverage
re-run: rows 1–13, 19, 21 as approved. unverified: default-device live; S3 / Stop-until-text / tool cards (oos).

### Experience check
- Quoted words *"She still uses the Deepgram voice. She still hears her own voice unlike the T2 build."* — Brian (verbatim): **"That was the stable build."** Describes pre-T1 stable; expected. Not the T3/dev experience check.
- Dev-build experience check (*"Did anything feel different from the T2 build?"*), Brian verbatim: **"Nothing felt different from the T2 build except the owner kill continued after recovery. I don't have a problem with that."**

### Owner-kill resume — approved behaviour
Brian (verbatim): *"In all honestly, the kill felt like a blip and she picked up where she left off from. I don't see that as a bad thing."*

→ Resuming the in-progress reply after an owner restart is **APPROVED**. It replaces the T1 "interrupted reply is never re-spoken" rule **for replies only**.

### Artifact
`zola-architecture/lore/prompts/progress/sp1-t3-smoke/PHASE6_SMOKE_REPORT.md`

**STOP** lifted for Phase 7 per Brian.

---

## Phase 7 — Smoke fixes (G-FIX-LOG)

### Brian — go-ahead and experience (verbatim)
- Phase 8 go-ahead: *"proceed to commit and merge."*
- Dev experience: *"Nothing felt different from the T2 build except the owner kill continued after recovery. I don't have a problem with that."*
- Resume decision: *"In all honestly, the kill felt like a blip and she picked up where she left off from. I don't see that as a bad thing."* → **APPROVED** (replaces T1 “never re-speak” **for replies only**).

### K3 — Clarify-as-FollowUp (line 5)
Turn 9 (`14:01:08`) `tools=0`; no `srq` / clarify request in voice-timeline, tool-events, or server-requests. Hermes asked inside the reply text. Capture opened as FollowUp because no clarify request was sent.

**Record:** Hermes behaviour, not a client bug. **No code change.**

### K1 — Mechanism (before fix)
On owner latch leaving `Running`, `OnOwnerLatch` → `FailOpenBout()` clears `_replyId` / `_lineId` but leaves `_replyWanted` (`OwnerSpeechEngine.cs` FailOpenBout / OnOwnerLatch). Later `TextDelta` hits the T2 clarify-reopen path (`TextDelta` reopen when `id is null && _replyWanted && !_clarifyPending && _lineId is null`) and calls `BeginReply` again, forwarding **only new chunks** — accidental resume of remaining stream text.

### K2 — Restarting not visible ~12 s
`SpeechOwnerProcess.Spawn` set `Latch=Running` as soon as the child process started (before `owner_ready`). Restarting lasted only the backoff (~2 s); the remaining ~10 s to mic-ready looked like Running. Systems Voice row uses `OwnerLatch == Restarting` (`SystemsCopy`).

### G-FIX-LOG
| Id | Change | Fail-first check | Fix |
|----|--------|------------------|-----|
| K1 | Deliberate reply resume after owner loss | `owner loss mid-reply resumes remaining text only` (+ complete / speak_line / clarify / stop) | `_replyResumePending`; remaining `TextDelta` only; `reply_resumed_after_owner_restart`; clarify pending kept; lines not resumed |
| K2 | Voice row Restarting for whole reload | `owner restarting stays visible until ready` | Latch stays Restarting until `owner_ready`; timeline `systems_voice state=RESTARTING` |
| K3 | Clarify-as-FollowUp | (log inspection) | No code — Hermes asked in reply text (`tools=0`, no srq) |
| K1-log | `chars_resumed` = total after resume (not first delta) | same K1 check with two resumed deltas; reject `chars_resumed=3` | emit log at `EndTurn` with accumulated `_resumedCharsSent` |

Client checks: **404** passed. Floor `client_checks` 398 → **404**.

### Targeted re-test (Brian)
- **Kill 1** (after `message.complete`) → **not resumed** (K1b) + RESTARTING visible. Correct.
- **Kill 2** (mid-stream) → RESTARTING; `reply_resumed_after_owner_restart … chars_resumed=7` (first-delta value at the time); continued speaking (~2683 chars released after resume); no conversation line; FollowUp opened after natural end; `are you back?` worked (admitted on follow-up, no mode toggle).

### Notes (no behaviour change)
- **`chars_resumed=7` vs ~2683 spoken after resume:** the Phase 7 re-test log field measured the first resumed delta only. Fixed under G-FIX-LOG **K1-log** so `chars_resumed` is the total characters sent after the resume (logged at `EndTurn`).
- **"Hey Zola" during an open follow-up** stays in the transcript (trim applies to Wake captures only). Known behaviour; no change.

### Artifact
`sp1-t3-smoke/PHASE7_RETEST_REPORT.md`  
Diff: `C:\Users\test\Dev\zola-spikes\prompts\SP1-T3_Phase7.diff`

**STOP** lifted for Phase 8 per Brian.

---

## Phase 8 — Commit, merge and closeout

**Brian go-ahead (verbatim):** "proceed to commit and merge."

| Step | Result |
|------|--------|
| Tip commit | `285c9d4` `fix(SP1-T3): deliberate reply resume after owner loss; Restarting until ready` |
| Tip `-Promote` (Zola closed) | **PASS exit 0** — client_checks 404, stable_scripts 54, dev_tools 16, zola_workspace 583, zola_memory 174, zola_tools 44, zola_phone 72, speech_owner 66, kotlin_unit 98, assemble_debug 1, gate_self 34 · `zola_tts` suite retired (SP-D16) |
| Merge | `342206e` `Merge branch 'sp1-t3'` from detached `origin/main` (`--no-ff`) |
| Merged `-Promote` (Zola closed) | **PASS exit 0** — same suite counts |
| Push | `origin/main` = `342206e` |
| Tag | annotated `sp1-t3` → `342206e` |
| Live checkout | `C:\Users\test\Dev\zola-windows` `git pull --ff-only` → `342206e` |
| Stable after pull | Brian started `fix-s51m` @ 14:48:20; `tts.provider: deepgram` intact; speaking confirmed (voice-timeline turns @ 14:48–14:49). Brian (verbatim): *"She still uses the deepgram voice."* |
| Worktree | removed |

**No promotion.** Preconditions carry forward: privacy page names Cartesia; stable `wake_word` off at promotion; stable Deepgram provider and AppData script removed at promotion; models on stable.

## Phase 8 complete
