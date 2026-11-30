# SP1-T0 — Progress

**Prompt:** v1.1 · SHA-256 `db32d4fb8c07771e1270dabb2325e2541f8df96a4117e22c027cde85475eb6e2` (verified 2026-11-23)  
**SOP:** v3.0 · full lane · SPEECH1 Track T0 (SP-D18)  
**Build plan:** `SPEECH1_BUILD_PLAN.md` v1.1 · blob SHA-256 `6129860ecfefbbf5600646c5e458ff2c1c6a10aa181ad341b33d831d522fcdcf`  
**Worktree:** `C:\Users\test\Dev\zola-windows-sp1-t0` · branch `sp1-t0`  
**Guardrails:** G-SCOPE · G-NOBEHAVIOR · G-NO-NEW-PATH · G-ONE-AUTHORITY · G-PRIVACY · G-NO-RESTART · G-GATE · G-PUSH · G-STOP · G-ARCH

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup + stage plan | done | Plan commit `5a325de` |
| 1b Plan merge | done | Merge `bbb8080` pushed to `origin/main`; `sp1-plan` deleted locally |
| 2 Inventory + seam design | done — approved with changes 2026-11-23 | see Phase 2 review |
| 3 Characterization checks | done — source-text pins dropped | gaps G1–G3; floor 322; tip `ce6278e` |
| 4 Implement seam | done — STOP for Claude review | seam `707848e`; tip `24aa290` |
| 5 Review fixes | done — STOP for Claude review | tip `ce352eb` |
| 6 Dev smoke (Brian present) | done — approved | tip `5b76166`; experience recorded |
| 7 Commit, merge, closeout | in progress | on "proceed to commit and merge" |

---

## Phase 1 — Setup and stage the build plan (STOP)

### Baselines

| Item | Value |
|------|-------|
| Prompt SHA-256 | `db32d4fb8c07771e1270dabb2325e2541f8df96a4117e22c027cde85475eb6e2` — **match** (developer-supplied) |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `c504e64f508ead6c8aae08f06aedd58d62f7db1e` · clean · = `origin/main` |
| `origin/main` (after fetch) | `c504e64f508ead6c8aae08f06aedd58d62f7db1e` (≥ expected `c504e64…`) |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` @ `345cd2b057a452236de401d3534b8502a7465e8d` · clean · pin match |
| Worktree | created `C:\Users\test\Dev\zola-windows-sp1-t0` · branch `sp1-plan` from `origin/main` @ `c504e64` |
| Live checkout | **not modified** (no commits / merges / branch switches) |

### Build plan folder

`zola-architecture/lore/build-plans/` (existing: `PROC1_BUILD_PLAN.md`, `PHASE10_BUILD_PLAN.md`, …)

### Line-ending rules (recorded; config not changed)

| Setting | Value |
|---------|-------|
| `core.autocrlf` | `true` |
| `.gitattributes` for `*.md` | none (only `gradlew` eol=lf, `*.bat` eol=crlf, binaries) |
| Source file | LF only (CR count = 0, 497 LF, 32768 bytes) |

### Plan stage (SOP v3 Stage 3, no-bridge)

| Check | Result |
|-------|--------|
| Source SHA-256 | `6129860ecfefbbf5600646c5e458ff2c1c6a10aa181ad341b33d831d522fcdcf` — **match** |
| Copy method | `[System.IO.File]::Copy` byte-for-byte → `zola-architecture/lore/build-plans/SPEECH1_BUILD_PLAN.md` |
| Placed file SHA-256 | `6129860ecfefbbf5600646c5e458ff2c1c6a10aa181ad341b33d831d522fcdcf` — **match** |
| `git status --porcelain` before stage | only that untracked file |
| Staged blob (`git cat-file blob :… \| sha256sum`) | `6129860ecfefbbf5600646c5e458ff2c1c6a10aa181ad341b33d831d522fcdcf` — **match** |
| Note | `git add` warned LF→CRLF on next checkout (autocrlf); **blob remains LF / hash match** |
| Plan commit | `5a325de80aef63b51063ca866276ee0be13fd662` · `docs: SPEECH1 build plan v1.1 (speech track)` on `sp1-plan` |
| Committed blob SHA-256 | `6129860ecfefbbf5600646c5e458ff2c1c6a10aa181ad341b33d831d522fcdcf` — **match** |
| Merge / push | **not done** (awaiting go-ahead) |

### Guardrails summary (this track)

- **G-SCOPE:** inventory call sites + new speech interface/`HermesSpeechEngine` + `Zola.Client.Checks` + `floors.json` + plan + this progress doc; `*.csproj` only if new files need it.
- **G-NOBEHAVIOR:** same RPCs/args/order, timing, threading, cancellation, events, log names/fields, UI.
- **G-NO-NEW-PATH:** one implementation (`HermesSpeechEngine`); no owner/IPC/Cartesia/audio stubs beyond signatures.
- **G-ONE-AUTHORITY:** `TranscriptAdmission` stays sole admission; seam forwards; absorb/wrap `ChatSpeechGateway`.
- **G-PRIVACY:** logs/reports = event names, ids, lengths, reasons, times only.
- **G-NO-RESTART / G-GATE / G-PUSH / G-STOP / G-ARCH:** as prompt.

---

## Phase 1b — Merge the plan

| Item | Value |
|------|-------|
| `git fetch` | `origin/main` still `c504e64` (unchanged since Phase 1) |
| Detach | worktree `HEAD` @ `origin/main` (`c504e64`) |
| Merge | `git merge --no-ff sp1-plan` → `bbb80801a7f2accfc41c0d51835de2618ac0d571` |
| Parents | `c504e64` + `5a325de` |
| Push | `git push origin HEAD:main` → `c504e64..bbb8080` |
| `origin/main` after | `bbb80801a7f2accfc41c0d51835de2618ac0d571` |
| `sp1-plan` | deleted locally (never pushed) |
| Branch `sp1-t0` | created from merge commit in worktree |
| Live checkout | still `main` @ `c504e64` (not pulled; Phase 7 only) |

---

## Phase 2 — Inventory and seam design (STOP)

Worktree tip at write: `7e62c37` (`docs(SP1-T0): progress doc`) on `sp1-t0`. Repo-wide search under
`windows-client/` for `voice.*` / `wake.*` InvokeAsync/CallAsync; presence/HUD consumers; Checks coverage.

### 1a. Outbound Hermes voice/wake RPCs

**Wire sites** (only places that actually send):

| file:line | caller | RPC | purpose | thread notes |
|-----------|--------|-----|---------|--------------|
| `VoiceController.cs:726` | `SpeakQuestionAsync` | `voice.tts` | speak clarify question text | fire-and-forget from UI (`MainWindow` → `Dispatch`); then `ConfigureAwait(false)` |
| `VoiceController.cs:2250` | `RecordAsync` (first attempt) | `voice.record` | start/stop capture | called from capture/stop paths; not UI-thread-affine |
| `VoiceController.cs:2267` | `RecordAsync` (resync retry) | `voice.record` | retry after `SyncVoiceModeAsync` | same |
| `VoiceController.cs:2283` | `ToggleAsync` | `voice.toggle` | status/on/off/tts | shared helper for Stop, gate, mode sync, restore |
| `VoiceController.cs:3926–3934` | `ArmWakeAsync` | `wake.start` | arm Hey Zola | long timeout allowed; `faultOnTimeout: false` |
| `VoiceController.cs:4028` | `DisarmWakeAsync` | `wake.stop` | disarm wake | also `BeforeReplaceAsync` on socket replace |
| `VoiceController.cs:4160` | `PauseWakeAsync` | `wake.pause` | pause before capture / reconcile | |
| `VoiceController.cs:4214` | `ResumeWakeAsync` | `wake.resume` | resume after capture / reconcile | gated refuse |
| `VoiceController.cs:1414–1416` | `CloseGateAsync` | `wake.status` | verify listening false after stop | |
| `VoiceController.cs:4259–` | `ReconcileWakeStatusAsync` | `wake.status` | reconcile after failed/timeout start | |
| `ChatSpeechGateway.cs:86` | `SpeakAsync` | `voice.tts` | proactive unprompted line | 2 s timeout; called from `ProactiveSpeechSession` ~227 |

**Logical callers through helpers** (same RPCs; move with helpers or call `ISpeechEngine`):

| helper / site | callers (purpose) |
|---------------|-------------------|
| `ToggleAsync` | `ExecuteStopSpeakingAsync` (off/on/status/tts restore); `CloseGateAsync` / `OpenGateAsync`; `SyncVoiceModeAsync`; `SyncVoiceModePreservingTtsAsync` / restore sequence (~1736–1774); `EnterTextModeAsync` (off) |
| `RecordAsync` start | `StartCaptureAsync` (~2152) after `PauseWakeForCaptureAsync` |
| `RecordAsync` stop | `SendRecordStopAsync` ← `StopCaptureAsync`, `InvalidateAndStopCaptureAsync`, turn-start cleanup, etc. |
| `ArmWakeAsync` | gate open, Stop restore, voice mode enter, idle reconcile |
| `DisarmWakeAsync` | gate close, text mode, socket `BeforeReplaceAsync` |
| `PauseWake` / `ResumeWake` | capture start/end, `ReconcileWakeRestingAsync` |
| Proactive TTS | `ProactiveSpeechSession` → `_gateway.SpeakAsync` → `voice.tts` |

No other production C# file under `windows-client/` sends `voice.*` / `wake.*`. `ChatSocket` only parses replies/events.

### 1b. Inbound Hermes voice/wake events

| file:line | handler / caller | event | purpose |
|-----------|------------------|-------|---------|
| `ChatSocket.cs:741–743` | `DispatchEvent` → `VoiceStatusChanged` | `voice.status` | recorder state string |
| `VoiceController.cs:332` → `OnVoiceStatus` (~2296) | VC | (via event) | lifecycle `ApplyStatus`; idle ends capture / silent follow-up |
| `ChatSocket.cs:745–752` | → `VoiceTranscriptReceived` | `voice.transcript` | text + stop/no-speech/filtered flags |
| `VoiceController.cs:333` → `OnVoiceTranscript` | VC | (via event) | `TranscriptAdmission.Decide` → admit/drop; follow-up/clarify routing |
| `ChatSocket.cs:754–756` | → `VoiceInterrupted` | `voice.interrupted` | barge / interrupt |
| `VoiceController.cs:334` → `OnVoiceInterrupted` (~2623) | VC | (via event) | invalidate+stop capture; P2-D13 self-interrupt → Text |
| `ChatSocket.cs:758–763` | → `WakeDetected` | `wake.detected` | phrase/profile/start_new_session |
| `VoiceController.cs:336` → `OnWakeDetected` → `HandleWakeDetectedAsync` | VC | (via event) | start Wake capture if Resting / not gated |

No other subscribers to these four ChatSocket events in production client code.

### 1c. Local state / signal consumers (“speaking / finished”)

| file:line | reader | signal | purpose |
|-----------|--------|--------|---------|
| `TtsPlaybackMonitor` (Presence) | `PresenceAnimator` owns instance | bout/segment start/stop; `TakeForcedRelease`; `IsBoutActive` | mouth onset/active/release; exposes bout events |
| `PresenceAnimator` → `PresenceView` | MainWindow wiring | `PlaybackBoutStarted` / `PlaybackBoutStopped(forced)` | forward to VC + proactive |
| `MainWindow.xaml.cs:201–202` | `_voice.NotePlaybackBoutStarted/Stopped` | bout start/stop | **listen-release**: follow-up + clarify question release |
| `MainWindow.xaml.cs:215–216` | `_speech.NotePlayback` | bout start/stop | **proactive ledger** outcomes (delivered / uncertain) |
| `MainWindow.xaml.cs:237–250` | `ConfigureQuestionSpeech` | `PlaybackMonitorAvailable`, `PlaybackBoutActive` | clarify wait + P7-D06 hand-back |
| `VoiceController` `_speakingEstimate` / `Speaking` / `_replyReleaseArmed` | `ZolaDisplayState`, HUD chrome | estimate + armed release | HUD “Speaking”; presence mode Speaking; mic gate |
| `VoiceController.CanStopSpeaking` | `MainWindow` Stop button / Esc | Speaking && !QuestionSpeaking && Voice && !gated | **Stop availability** |
| `VoiceController` `RunReplyFollowUpReleaseAsync` / `HandBackActiveBoutOrAllowEstimateAsync` | self | bout active + 0.5 s quiet / estimate rules | **follow-up open** (P4-D18 / P7-D06) |
| `VoiceController` question release wait | self | question bout + estimate | **clarify capture open** |
| `SpeechEchoGuard` (+ VC refuse) | capture start / admit | Remember / NoteCompleted + 2 s tail | **echo tail / D7(a)** refuse |
| `ProactiveDeliveryCoordinator.NotePlayback` | via session | bout active/forced | delivery outcome mapping |
| `LastBoutStoppedUtc` (monitor → Presence → facts) | `ProactiveDeliveryCoordinator.Idle` | bout stopped timestamp | proactive idle / claim gate |
| `VoiceController.Resting` (includes `!Speaking`) | wake detect / resume | Speaking clears Resting | wake admit blocked while speaking / follow-up armed |
| `VoiceController.CanStartCapture` | Mic / PTT chrome | `!Speaking` among predicates | mic button enable |
| Mouth / segments | `PresenceAnimator` only | `SegmentStarted/Stopped` → `MouthController` | presence mouth only — **segments never leave animator** (not listen-release) |

**Listen-release path (signal):**  
`TtsPlaybackMonitor` bout → `PresenceAnimator` → `PresenceView` events → MainWindow → `VoiceController.NotePlaybackBout*` (+ quiet/estimate in VC) → `StartCaptureAsync(FollowUp|Clarify)`.

**Presence/HUD path (same monitor, different consumers):**  
monitor segments/bout → mouth pipeline; `VoiceController.Speaking` → `ZolaDisplayState` → presence mode / voice label / Stop chrome.

*Cross-check:* explore inventories ([outbound RPCs](b0c72d0f-73d3-4047-b9aa-54bcc96ea863), [inbound + signals](a8232cb9-f61e-4b0c-a0d3-366a68efacab)) agree on the 11 wire sites, four inbound events (VC sole subscriber), and monitor ownership; refinements above folded in.*

### 1d. Exclusions

| Item | Reason |
|------|--------|
| `LocalCodeVoice` / `CodeReader` (Zira) | R1 / ARCH-36 — local code-read TTS; no `voice.tts`; unchanged |
| `proactive.*` RPCs on `ChatSpeechGateway` (recover/snapshot/claim/outcome/…) | ledger/store, not Hermes voice audio; stay on gateway (or wrapped); only `SpeakAsync`→`voice.tts` is speech-seam |
| `prompt.submit` / `session.interrupt` / slash | not voice/wake |
| Hermes Python / plugins | out of scope (VD-1); pin read-only |
| Checks fakes (`SpeechChecks` fake `SpeakAsync`) | test doubles; no live RPC |
| Docs / audits / progress | narrative only |
| UI copy / notices | not RPCs |
| `TtsRestore` pure decision helper | no socket; VC still issues toggles |

### 2. Smallest boundary (proposed)

**Recommendation:** adopt the plan’s `ISpeechEngine` + `HermesSpeechEngine`, sized to today’s operations (not a future owner API dump). Keep orchestration (follow-up state machine, gate worker, admission) in `VoiceController`; move **only** Hermes voice/wake I/O and the listen-release bout signals behind the engine.

```
ISpeechEngine
  // speaking I/O
  Task<TtsReply> SpeakLineAsync(string text, …)     // voice.tts (clarify + proactive)
  Task<ToggleReply> ToggleAsync(string action)      // voice.toggle
  Task StopPlaybackViaToggleOffAsync()              // optional thin alias used by Stop/gate — or just ToggleAsync("off")
  // listening I/O
  Task<RecordReply> RecordAsync(string action, string? sessionId)
  Task<WakeReply> WakeStart/Stop/Pause/Resume/StatusAsync(…)
  // inbound (engine subscribes to ChatSocket once; VC today)
  event VoiceStatus / Transcript / Interrupted / WakeDetected
  // listen-release signals (engine forwards Presence bout events OR accepts IPlaybackBoutSource)
  event BoutStarted / BoutStopped(bool forced)
  bool PlaybackMonitorAvailable { get; }
  bool PlaybackBoutActive { get; }
```

| Operation | Who calls today | Thread / affinity | How interface keeps it |
|-----------|-----------------|-------------------|------------------------|
| `voice.tts` clarify | VC clarify path | async off UI after Dispatch open | same async; no Dispatcher inside engine |
| `voice.tts` proactive | ProactiveSession via gateway | poll timer / async | `HermesSpeechEngine.SpeakLineAsync`; gateway delegates Speak or session takes `ISpeechEngine` |
| `voice.record` start/stop | VC `StartCapture` / `SendRecordStop` | async; generation check **immediately before** start stays in VC | engine only sends; VC keeps stale-generation guard |
| `voice.toggle` | Stop / gate / sync | gate worker / async | engine send; VC keeps order of off→on→status→tts |
| `wake.*` | VC arm/disarm/pause/resume/status | async; Resting/gated checks in VC | engine send; VC keeps refuse predicates |
| inbound events | ChatSocket → VC | socket reader thread → VC handlers | engine may own subscription and re-raise; ordering unchanged |
| bout signals | Presence → MainWindow → VC/proactive | UI Dispatcher for presence; VC handlers sync | engine raises Bout*; MainWindow wires Presence→engine **or** engine takes `IPlaybackBoutSource` |

**Alternatives considered**

| Option | Trade-off |
|--------|-----------|
| A. Fat engine owning follow-up + estimate | Too coarse — pulls orchestration into adapter; hard to keep G-NOBEHAVIOR |
| B. Two interfaces (`ISpeakTransport` + `IListenTransport`) | Cleaner later, more files now; T0 only needs one swap point (SP-D10) |
| C. **Proposed thin `ISpeechEngine`** | Matches SP-D18; leaves VC state machines; one implementation |

**`ChatSpeechGateway`:** absorb TTS into `HermesSpeechEngine`; keep `ISpeechGateway` for `proactive.*` only (Speak delegates to engine, or session gets both). No second TTS route.

**Not pulled into engine:** `TranscriptAdmission`, `CaptureLifecycle`, follow-up generation, gate lock, mouth morphs, Zira.

### 3. Monitor consumers

| Consumer class | Proposal | Reason |
|----------------|----------|--------|
| Follow-up / question release / P7-D06 hand-back | **Through seam events** (`BoutStarted`/`BoutStopped`, `PlaybackBoutActive`) | Required by prompt; T1 swaps these for `safe_to_listen` |
| Proactive `NotePlayback` (ledger) | **Through seam** (same bout events) | Delivery outcomes must retarget with owner later |
| Presence mouth + segment animation | **Narrow adapter: leave reading monitor** | Moving mouth onto seam risks UI timing (G-NOBEHAVIOR); SP-D19 is later |
| HUD Speaking / Stop from `VoiceController.Speaking` | leave as today (estimate + armed) | Already VC-owned; T1/SP-D19 retargets from owner events |
| `KillOwnedPlayback` / prepare monitor | stay on Presence; Stop may call via existing hooks | process kill of ffplay is presence-owned today |

**Signal path (unchanged topology, new hop for listen-release):**  
Monitor → PresenceAnimator → PresenceView → **(T0) HermesSpeechEngine bout forwarder** → VoiceController + ProactiveSession.  
Mouth stays Monitor → PresenceAnimator only.

### 4. Characterization checks (before any code move)

| Proposed check name | One-line assertion | Existing coverage |
|---------------------|--------------------|-------------------|
| `follow-up opens only after bout quiet` | After bout stop, follow-up arm only once quiet rule (0.5 s) elapses without bout restart | **Missing** (release logic lives in VC; extract pure quiet/bout fixture or seam-level fake) |
| `estimate cannot open while bout active` | `HandBackActiveBoutOrAllowEstimate` / equivalent returns false-open while `PlaybackBoutActive` (P7-D06) | **Missing** as named check |
| `clarify admit binds open question only` | Clarify Admit requires matching ClarifyId + open request; else `clarify_not_active` | **Covered** — `Program.cs` TranscriptAdmission clarify rows (~338–346) |
| `Text mode drops capture admit` | `modeText` → Drop `mode_text` | **Covered** — Program.cs ~289–291 |
| `lock/gated drops capture admit` | `gated` → Drop `gated` | **Covered** — Program.cs ~282–287 |
| `Text/lock drop outstanding capture start` | lifecycle / mode refuse (extend if needed for StartCapture facts) | **Partial** — CaptureLifecycle + admission; VC Text cancel is integration |
| `Stop cancels follow-up before TTS cut` | After Stop commit: follow-up generation bumped / release cleared before toggle-off sequencing facts | **Missing** (needs extracted Stop sequence fixture or ordered fake toggle log) |
| `D7(a) refuses capture in 2 s proactive tail` | `SpeechEchoGuard.AllowsCapture` false during tail after `NoteCompleted` | **Covered** — `echo haystack and playback guard`; session tail checks ~706–713 |
| `one capture outstanding at a time` | BeginStart conflicts: Wake/Manual vs FollowUp deferral rules | **Covered** — Program.cs CaptureLifecycle rows (~384–449) |

Add only the **Missing** rows in Phase 3 (plus any small extraction needed so checks pin behaviour without production change). Do not duplicate admission/lifecycle rows already green.

### 5. Files to change (expected size)

| File | Expected delta | Risk notes |
|------|----------------|------------|
| **New** `Speech/ISpeechEngine.cs` (or `Voice/`) | ~80–120 lines | signatures only |
| **New** `Speech/HermesSpeechEngine.cs` | ~150–250 lines | wraps ChatSocket voice/wake + bout forward |
| `VoiceController.cs` (~4.4k lines) | medium–large touch | **Highest risk:** capture start (pause→record), Stop toggle order, follow-up release awaits, wake Resting checks — keep guards in VC |
| `Speech/ChatSpeechGateway.cs` | small | Speak → engine; proactive.* unchanged |
| `Speech/ProactiveSpeechSession.cs` | small | inject engine or gateway Speak redirect |
| `MainWindow.xaml.cs` | small | construct engine; bout wiring via engine |
| `Zola.Client.Checks` + maybe tiny pure helpers | medium | new characterization only |
| `tools/test-gate/floors.json` | tiny | raise floors for new checks |
| `*.csproj` | only if new files not globbed | STOP if other project changes needed |
| This progress doc | updates | |

### 6. Smoke baseline (Phase 6 compare)

| Source | Status |
|--------|--------|
| Stable `voice-timeline.log` | **Present** — `%LOCALAPPDATA%\ZolaClient\logs\voice-timeline.log`, last write **2026-11-23 ~08:20** (session with wake, follow-up, `follow_up_release`, capture lifecycle, transcript admit, `wake.resume`) |
| Dev timeline | Exists but stale (**2026-11-15**); not used as “today” baseline |
| speech-baseline spike | `C:\Users\test\Dev\zola-spikes\speech-baseline\` — event allowlist (L-table), not a full comparable Voice-mode smoke sequence for this track |

**Phase 6 will compare invariants / event names+fields** against the **2026-11-23 stable timeline** patterns, including at least:  
`wake.start` / `wake.detected` / `wake.pause` / `wake.resume`, `follow_up_release rule=…`, `capture lifecycle …`, `transcript admit|drop …`, `stop_speaking …`, `turn_timing` / `turn_ui_finalized`, `question_release` when clarify runs.  
Not whole sequence equality (tool-backed replies may vary). Gaps (timing magnitudes, proactive if not produced) listed at smoke STOP.

---

*End Phase 2 — STOP for Claude review.*

### Phase 2 review (approved 2026-11-23) — binding changes

1. **Intent verbs on `ISpeechEngine`**, not Hermes RPC names. No `ToggleAsync(action)` / `RecordAsync(action)`. Contiguous RPC sequences with no VC decisions between calls move into `HermesSpeechEngine` unchanged; VC-state checks stay in VC.
2. **Listen-release signals by meaning:** `PlaybackStarted`, `PlaybackFinished(reason: natural|forced|estimate)`, `IsPlaybackAudible` (same sources/timing as today).
3. **`LastBoutStoppedUtc` through the seam**, not the presence adapter. Mouth/segments stay on the adapter.
4. **Phase 3 production-code-free:** no helper extraction. Missing checks at existing seams; else Phase 6 smoke gap.

Everything else from Phase 2 proposal approved (thin engine, orchestration in VC, presence adapter for mouth, `ChatSpeechGateway` keeps `proactive.*` only, smoke baseline = stable voice-timeline 2026-11-23 ~08:20).

#### Intent → today's mapping (list before Phase 4 implement)

| `ISpeechEngine` intent | Today's VC / gateway behaviour | Where the RPCs live after T0 |
|------------------------|--------------------------------|------------------------------|
| `SpeakLineAsync(text)` | `SpeakQuestionAsync` → `voice.tts`; proactive `SpeakAsync` → `voice.tts` | `HermesSpeechEngine` |
| `SetVoiceOutputAsync` / status / tts (Stop path) | Stop restore after cancel: off → **VC re-gate** → on → **re-gate** → status → optional tts → **re-gate** → wake | Engine one-shot intents only (no contiguous cut); VC keeps cancel/invalidate **before** off and every interleaved re-gate |
| `SetVoiceOutputAsync(on\|off)` (+ status/tts as needed) | Gate close/open, Text/Voice sync, TTS restore paths where VC checks sit between calls | Engine one-shot intents; VC keeps interleaved state checks |
| `StartCaptureAsync` / `StopCaptureAsync` | `voice.record` start/stop | Engine; VC keeps generation/pause-wake checks around the calls |
| `ArmWakeAsync` / `DisarmWakeAsync` / `PauseWakeAsync` / `ResumeWakeAsync` / `WakeStatusAsync` | matching `wake.*` | Engine; VC keeps Resting/gated refuses |
| events: transcript / status / interrupted / wake detected | ChatSocket → VC today | Engine forwards (or owns subscribe) |
| `PlaybackStarted` / `PlaybackFinished(reason)` / `IsPlaybackAudible` | monitor bout start/stop(+forced) + estimate paths | Seam events (same timing); rename from monitor |
| `LastBoutStoppedUtc` | Presence → speech facts | **Seam property** (not presence adapter) |
| Mouth / segments | `TtsPlaybackMonitor` → PresenceAnimator | **Presence adapter** (unchanged proposal) |

**Stop detail (corrected at Phase 4 implement):** VC `ExecuteStopSpeakingAsync` has **re-gate checks between** toggle steps, so the toggle block is **not** contiguous. T0 keeps invalidate + each re-gate in VC and calls one-shot engine intents (`SetVoiceOutputAsync` / status / tts); wake re-arm stays VC.

---

## Phase 3 — Characterization checks (no production change)

**Production code:** unchanged. No helper extraction.

**Already covered in Checks (unchanged):** clarify bind, Text/lock admit, D7(a) echo tail, one-capture lifecycle.

### Phase 3 review (2026-11-23) — source-text pins dropped

Source-order checks were added then **removed**: they pin strings, not behaviour; Phase 4 would break them without behaviour change, and they would miss real ordering/threading regressions. Floor restored to **322**.

| Commit | Message |
|--------|---------|
| `0e3492e` | `test(SP1-T0): pin today's speaking and listening behaviour — SP-D18` (superseded for the three source pins) |
| *(this)* | `test(SP1-T0): drop source-text pins; record gaps — SP-D18` |

### Gaps G1–G3 (not testable in `Zola.Client.Checks` without production change)

| Gap | Behaviour |
|-----|-----------|
| **G1** | Follow-up opens only after monitor bout + quiet (0.5 s) |
| **G2** | Estimate cannot open while a bout is active (P7-D06 handback) |
| **G3** | Stop cancels follow-up / invalidate before the TTS cut (`voice.toggle` off) |

**Coverage instead**

| (a) Phase 4 path walk | Before/after file:line for each of the three paths; decision code stays in `VoiceController`; only Hermes I/O moves into `HermesSpeechEngine`. |
| (b) Phase 6 smoke invariants | From logs: `follow_up_release` with `quiet_s` ≥ 0.5 only after a natural bout stop; estimate/forced that finds bout active logs handback and does not open a capture; on Stop, `cancel_follow_up` / invalidate lines precede `voice.toggle_off`. |

### Gate at Phase 3 STOP (historical)

Worktree tip `0e3492e`, clean, no `-Promote`: **INFRA** exit 2 (`zola_phone` — stable Zola running); other suites PASS including `client_checks` 325 (while pins were present). Drop-pin tip `ce6278e`.

---

## Phase 4 — Implement the seam (STOP)

**Commit:** `707848e` — `refactor(SP1-T0): speech seam (review draft)`

### What shipped

- New `Speech/ISpeechEngine.cs` + `Speech/HermesSpeechEngine.cs` (intent verbs; Hermes RPC strings only inside the engine).
- `VoiceController` routes voice/wake RPCs through `_speech`; events subscribe on the engine (not `ChatSocket` directly).
- `ChatSpeechGateway.SpeakAsync` → `_speech.SpeakLineAsync(..., 2s, faultOnTimeout: true)` (proactive timeout preserved); `proactive.*` stays on the gateway.
- `MainWindow` constructs `HermesSpeechEngine`, binds playback probe, dual-wires presence bout → engine `NotifyPlayback*` + VC `NotePlayback*`; `ReadSpeechFacts.LastBoutStoppedUtc` from `_speechEngine`.
- **Stop path:** VC keeps re-gate checks between toggle intents (off → re-gate → on → re-gate → status → optional tts → re-gate → wake). No contiguous engine cut — matches review item 1 (VC-state checks stay in VC). Mapping row that said “whole contiguous toggle sequence in engine” is corrected here.

### G-NOBEHAVIOR drifts found mid-implement and fixed before STOP

| Drift | Fix |
|-------|-----|
| Contiguous `CutAndRestoreVoiceOutputAsync` skipped mid-Stop `SystemLocked`/`SystemSuspended` re-gates | Removed cut helper; restored original ToggleAsync sequence with re-gates |
| Proactive `SpeakLineAsync` used default 45s InvokeAsync | Optional timeout; gateway passes 2s + `faultOnTimeout: true` + unreachable catch |

### CURSOR-RUN search (outside HermesSpeechEngine / ChatSocket)

| Search | Result |
|--------|--------|
| `InvokeAsync(` under `Zola.Client/**/*.cs` excluding `HermesSpeechEngine.cs` / `ChatSocket.cs` | Only `ChatSpeechGateway.cs:173` — `proactive.*` CallAsync (approved; not voice/wake) |
| `"voice.(tts\|toggle\|record)"` / `"wake.(start\|stop\|pause\|resume\|status)"` literals | No outbound RPC literals outside engine. VC still has **refuse-reason** strings `wake.start` / `wake.resume` (log text, not InvokeAsync) |
| Presence bout consumers outside Presence/Monitor | MainWindow wires → engine + VC; facts `LastBoutStoppedUtc` via engine; VC listen-release still uses injected `Func`s from MainWindow (`IsPlaybackMonitorAvailable` / `IsPlaybackAudible`) |

### Path walk — inventory wire sites → seam

| Before (Phase 2 / tip `ce6278e`) | After (this tip) | Seam |
|----------------------------------|------------------|------|
| VC `SpeakQuestionAsync` → `_chat.InvokeAsync(voice.tts)` ~726 | VC:721 `_speech.SpeakLineAsync` → engine:74–85 `voice.tts` | speak |
| Gateway `SpeakAsync` → CallAsync `voice.tts` 2s | Gateway:92 `_speech.SpeakLineAsync(phrase, Timeout, true)` → engine | speak |
| VC `InvokeRecordAsync` → `_chat.InvokeAsync(voice.record)` | VC:2265–2266 `_speech.Start/StopCaptureAsync` → engine:112–128 | record |
| VC `ToggleAsync` → `_chat.InvokeAsync(voice.toggle)` | VC:2274–2277 `_speech.SetVoiceOutput/GetStatus/SetSpokenReplies` → engine:88–109 | toggle |
| VC `ArmWakeAsync` → `wake.start` | VC:3923 `_speech.ArmWakeAsync` → engine:130 | wake |
| VC `DisarmWakeAsync` → `wake.stop` | VC:4020 `_speech.DisarmWakeAsync` → engine:143 | wake |
| VC `PauseWakeAsync` / `ResumeWakeAsync` | VC:4152 / 4206 → engine:148 / 153 | wake |
| VC `GetWakeStatus` (gate close / reconcile) | VC:1407 / 4251 `_speech.GetWakeStatusAsync` → engine:158 | wake |
| ChatSocket events → VC ctor | ChatSocket → HermesSpeechEngine forward → VC ctor:338–342 | events |
| Presence bout → VC + proactive | Presence → MainWindow:208–218 engine Notify + VC Note; probe Bind:203–206; facts:880 engine `LastBoutStoppedUtc` | listen-release |

### Path walk — gaps G1–G3 (decision code stays in VC; only I/O moved)

| Gap | Before (`ce6278e`) | After | Unchanged decision |
|-----|--------------------|-------|---------------------|
| **G1** follow-up after bout + quiet 0.5s | `WaitReplyBoutsThenOpenAsync` quiet delay ~3268; open only if quiet RanToCompletion && !`_replyBoutActive` ~3282–3298 | same logic ~3265 / ~3279–3299 | VC |
| **G2** estimate cannot open while bout active | `HandBackActiveBoutOrAllowEstimateAsync` ~3310; called from no_bout ~3155 and forced ~3243 | ~3307 / ~3152 / ~3240 | VC |
| **G3** Stop cancel before TTS cut | `cancel_follow_up` + `InvalidateAndStopCaptureAsync` ~1251–1252 **before** `voice.toggle_off` ~1259 | ~1243–1244 before ~1252 | VC; toggle off via `_speech.SetVoiceOutputAsync(false)` inside `ToggleAsync` |

### Build / checks / gate

| Check | Result |
|-------|--------|
| `dotnet build` Zola.Client Release | **0 errors**; pre-existing CS8604×2 at VoiceController ~1689 (not new) |
| Client checks | **322 PASS / 0 FAIL** (floor 322; Phase 3 checks unchanged) |
| Gate (no `-Promote`) | **INFRA** exit 2 — `zola_phone` (stable Zola running) + dirty tree before commit; all other suites PASS (`client_checks` 322, `stable_scripts` 54, …). Result: `%TEMP%\zola-test-gate\20261123-111545\` |

### Diff artifact

`C:\Users\test\Dev\zola-spikes\prompts\SP1-T0_Phase4.diff` — full diff since Phase 3 drop-pin commit `ce6278e`.

---

## Phase 5 — Review fixes (STOP)

**Commit:** `ce352eb` — `fix(SP1-T0): review fixes`

### Fixes applied

1. **Playback through the seam.** MainWindow feeds presence bout start/stop **only** into `HermesSpeechEngine.NotifyPlayback*`. `VoiceController` subscribes to `ISpeechEngine.PlaybackStarted` / `PlaybackFinished` in its ctor (maps `Forced` → `NotePlaybackBoutStopped(forced: true)`, else natural). Proactive ledger subscribes to the same engine events after `ProactiveSpeechSession` is constructed. Dispatch stays synchronous on the Notify caller’s thread.

   **Original subscriber order (tip `ce6278e`, MainWindow):** VC first, then proactive:

   ```text
   _presence.PlaybackBoutStarted += () => _voice.NotePlaybackBoutStarted();
   _presence.PlaybackBoutStopped += forced => _voice.NotePlaybackBoutStopped(forced);
   // … ProactiveSpeechSession constructed …
   _presence.PlaybackBoutStarted += () => { _ = _speech.NotePlayback(active: true, forced: false); };
   _presence.PlaybackBoutStopped += forced => { _ = _speech.NotePlayback(active: false, forced: forced); };
   ```

   Preserved: VC ctor subscribes before MainWindow attaches proactive to the engine.

2. **`BindPlaybackProbe` / `NotifyPlaybackStarted` / `NotifyPlaybackFinished`** removed from `ISpeechEngine`; remain on `HermesSpeechEngine` only. MainWindow holds `HermesSpeechEngine`. Interface keeps events + `IsPlaybackMonitorAvailable` / `IsPlaybackAudible` / `LastBoutStoppedUtc`.

3. **Proactive SpeakAsync timeout / unreachable — old vs new (identical reasons and return):**

   **Old** (`ce6278e` — `SpeakAsync` → `CallAsync("voice.tts", …)`):

   ```csharp
   // SpeakAsync
   var reply = await CallAsync("voice.tts", new Dictionary<string, string?> { ["text"] = phrase });
   return reply.Ok && string.Equals(reply.Status, "speaking", StringComparison.Ordinal);

   // CallAsync
   try {
       return await _chat.InvokeAsync(method, parameters ?? …, Timeout, faultOnTimeout: true);
   } catch (ChatUnreachableException ex) {
       var reason = ex.Message.Contains("not answered", StringComparison.Ordinal)
           ? SpeechConstants.ReasonSnapshotTimeout
           : SpeechConstants.ReasonBackendDown;
       return new ChatSocket.RpcReply(false, reason, null, null, null);
   }
   ```

   **New** (gateway catch around `SpeakLineAsync`):

   ```csharp
   try {
       reply = await _speech.SpeakLineAsync(phrase, Timeout, faultOnTimeout: true);
   } catch (ChatUnreachableException ex) {
       var reason = ex.Message.Contains("not answered", StringComparison.Ordinal)
           ? SpeechConstants.ReasonSnapshotTimeout
           : SpeechConstants.ReasonBackendDown;
       reply = new ChatSocket.RpcReply(false, reason, null, null, null);
   }
   return reply.Ok && string.Equals(reply.Status, "speaking", StringComparison.Ordinal);
   ```

   Same: 2s `Timeout`, `faultOnTimeout: true`, unreachable → `ReasonSnapshotTimeout` if message contains `"not answered"` else `ReasonBackendDown`, `RpcReply(false, reason, null, null, null)`, bool return on `Ok && Status == "speaking"`.

4. **Known T0 limitation (no change now):** `ISpeechEngine` still returns `ChatSocket.RpcReply` and raises Hermes recorder state strings and `ChatSocket.VoiceTranscript`. **T1** replaces these with engine-owned types when the listening path moves.

### Path walk update — playback + `LastBoutStoppedUtc`

| Signal | Path after Phase 5 (file:line) |
|--------|--------------------------------|
| Bout start | Presence → MainWindow:210 `NotifyPlaybackStarted` → Hermes:64–66 sync `PlaybackStarted` → (1) VC:333/562 `NotePlaybackBoutStarted`; (2) MainWindow:226 proactive `NotePlayback(active: true)` |
| Bout stop | Presence → MainWindow:211–212 `NotifyPlaybackFinished` → Hermes:69–71 → (1) VC:334/564–565 `NotePlaybackBoutStopped(forced)`; (2) MainWindow:227–230 proactive `NotePlayback(active: false, forced)` |
| `LastBoutStoppedUtc` | Presence → BindPlaybackProbe MainWindow:204–207 → Hermes:55 → ReadSpeechFacts MainWindow:880 / `ISpeechEngine` property |
| Probe feed | MainWindow holds `HermesSpeechEngine` (:27); Bind/Notify only on concrete type |

### Build / checks / gate

| Check | Result |
|-------|--------|
| Release build | **0 errors**; same pre-existing CS8604×2 (VoiceController ~1698); **0 new warnings** |
| Client checks | **322 PASS / 0 FAIL** (unchanged; speech rows 40/40) |
| Gate (no `-Promote`) | **INFRA** exit 2 — `zola_phone` (stable Zola running) + dirty before commit; other suites PASS (`client_checks` 322). Result: `%TEMP%\zola-test-gate\20261130-073707\` |

### Diff artifact

`C:\Users\test\Dev\zola-spikes\prompts\SP1-T0_Phase5.diff` — full diff since seam commit `707848e`.

---

## Phase 6 — Dev smoke (Brian present) (STOP)

**Worktree tip smoked:** `5b76166`  
**Exe:** worktree Release `Zola.Client.exe` (role=dev, `why=missing`)  
**Logs:** `%LOCALAPPDATA%\ZolaClient-dev\logs\` (`voice-timeline.log`, `display-state.log`, `proactive.log`, `supervisor.log`)  
**Excerpt:** `%TEMP%\sp1-t0-smoke-timeline.txt` (193 lines, 07:57–08:03 local)

### Close / start times

| Event | Time (local) | Evidence |
|-------|--------------|----------|
| Stable closed (Brian) | before 07:53 | Detector clear 07:53:29 — no `Zola.Client`, `Local\ZolaClient` free |
| Dev start | 07:57:05 | `supervisor.log` `identity role=dev why=missing` |
| Dev closed (Brian) | **08:03** | Brian; watcher stop 08:03:09 |
| Stable started (Brian) | **08:03** | Process StartTime **08:03:15** pid 18224 `stable\fix-s51m` |

### Step-by-step log comparison (invariants + G1–G3)

Baseline event names/fields from Phase 2: `wake.start` / `wake.detected` / `wake.pause` / `wake.resume`, `follow_up_release rule=…`, `capture lifecycle …`, `transcript admit|drop …`, `stop_speaking …`, `turn_timing` / `turn_ui_finalized`, `question_release` when clarify runs.

| Step | What ran | Ordering / fields | Verdict |
|------|----------|-------------------|---------|
| **1** Wake + long tool ask | `wake.start` → `wake.detected` → Wake capture → admit → turn1 `tools=3` → `turn_ui_finalized` / `turn_timing` | Follow-up opens only after `follow_up_release rule=monitor` + `quiet_s=0.5` + `bout_stop=` (07:58:15) then FollowUp `Starting` | **hold** |
| **2** Answer follow-up | FollowUp admit → turn2 `tools=1` → again `rule=monitor` `quiet_s=0.5` → FollowUp open | Same ordering; release precedes capture start | **hold** |
| **3** Clarify by voice | `clarify quiet` → `question_spoken` → `question_release rule=monitor` → Clarify capture → admit `bound=srq-…` | Capture **after** `question_release` (spoken 07:58:47 → release 07:58:53 → start 07:58:53) | **hold** |
| **4** Stop mid long reply | turn6 `tools=10` speaking; `stop_speaking requested` → `cancel_follow_up` → `voice.toggle_off` → on/status/tts/wake_rearm → `done`; later `follow_up_skipped` | **G3:** cancel at `.8402440` **before** toggle_off `.8407246` | **hold** |
| **5** Text → Voice | display `voice="Text mode"` 08:02:09–08:02:22 → Idle → `wake.start` → Voice wake | Mode chrome + wake re-arm present | **hold** |
| **6** Proactive | `proactive.log`: denies / `idle reason=nothing_speakable` only — **no** delivered speak | No proactive TTS this session | **gap** (checks cover Speak path) |

### G1–G3 smoke invariants (Phase 3 gaps §b)

| Gap | Required | Observed this smoke | Verdict |
|-----|----------|---------------------|---------|
| **G1** | `follow_up_release` with `quiet_s` ≥ 0.5 only after natural bout stop | **6/6** releases `rule=monitor`, each has `bout_stop=` and `quiet_s=0.5`; each FollowUp `Starting` within 5 lines after a release | **hold** |
| **G2** | estimate/forced that finds bout active → handback log, no capture open | **No** `rule=no_bout_estimate` / `forced_estimate` / `handback` lines — path not exercised | **gap** (not produced; path walk in Phase 4 still covers) |
| **G3** | Stop: `cancel_follow_up` / invalidate precede `voice.toggle_off` | Exact order on 08:01:42 Stop sequence; `follow_up_skipped` on later complete | **hold** |

### Other required orderings

| Invariant | Result |
|-----------|--------|
| Follow-up never opens before playback-finished condition | **hold** (all six) |
| Clarify capture never opens before question finishes | **hold** (`question_release` before Clarify start) |
| Stop cancels follow-up before Hermes TTS restarted | **hold** (G3 + restore/wake_rearm after cancel) |
| No capture during proactive tail | **n/a** — no proactive speak; poll only denied/idle |

### Gaps not verified this smoke

- **G2** handback (estimate/forced while bout active) — not produced  
- **Proactive speak** + D7(a) capture-refuse during proactive tail — no speakable item  
- Timing magnitude equality vs stable baseline — not required (invariants only)

### Failures

None observed on exercised paths.

### Experience check

**Ask:** *"Did anything feel different from stable?"*  
**Brian (verbatim):** "There were no clipped responses this time."

**G-NOBEHAVIOR note:** T0 did not change the playback path; clipping is intermittent (**KI-S51F-CLIP**, open). Not attributable to T0 — no investigation.

### Gaps accepted (Phase 6 approved)

| Gap | Disposition |
|-----|-------------|
| S6 proactive speak not produced | Accepted — covered by existing checks; path unchanged except seam routing |
| G2 not exercised | Accepted — path walk shows HandBack/estimate code unchanged |

### Phase 6 approval

Approved 2026-11-30. Proceed to Phase 7 on "proceed to commit and merge".

---

## Phase 7 — Commit, merge, closeout

**Closeout commit message:** `refactor(SP1-T0): one speech interface in front of Hermes voice calls — SP-D18`

*(gate / merge SHAs filled after runs below)*

---


