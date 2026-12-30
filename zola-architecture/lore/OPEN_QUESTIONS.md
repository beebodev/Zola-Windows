# Zola-Windows Open Questions
Remaining Decisions-Locked items from `Zola_WINH00_MasterSynthesis.md`
Section 5, not yet resolved. Resolved items move to
`DESIGN_DECISIONS.md` and are removed from here. IDs match the master
synthesis document.
---
## Research needed (surfaced after Decisions Locked closed)
- **S13 — Windows-viable path to read the user's own incoming SMS.**
  See `DESIGN_DECISIONS.md` S13. Candidates to evaluate: Microsoft
  Phone Link (companion sync from a paired Android/iPhone), a
  Twilio-provisioned number (texts arrive at a Twilio number, not the
  user's personal number — different UX tradeoff), or another
  mechanism not yet identified. Needs research before it can be scoped
  into a build track. The `SMS On-Demand Query Path` pattern in
  `Zola_Sms_Intelligence_Architecture.md` (on-demand read/search/send,
  independent of the Daily Brief pipeline) is the likely v1 shape once
  an access path is found — not the full five-stage intelligence
  analyzer, which is deferred with the rest of the Daily Brief per S12.
  **Brainstorm intake (P9-KICKOFF, 2026-10-09; not a decision):** The brainstorm favored an Android companion app over Phone Link or Google Messages for Web (neither has a public API; both would mean reverse-engineering a private protocol). Shape discussed: a `NotificationListenerService` on Google Messages, whose `MessagingStyle` extras usually carry the last several messages of the thread (RCS has no public read API; group history and older messages are not available); replies through the notification's `RemoteInput` action, which could cover RCS and SMS (to verify on an RCS group thread); push from the phone rather than polling, with queueing while Windows is offline; its own auth token on the phone-to-PC channel; LAN-only v1 versus a relay undecided. Replies stay under `A1`. Brian (verbatim): "Let's remember that for when we get to that point." See `S73` and the strawman `Zola_Architecture_Distributed_Presence_Device_Capabilities.md` (DP-Q06).
  **Phase 10: RESOLVED.** Original scope: a Windows-viable path to read the user's own incoming SMS. The path that shipped is phone-side: the companion reads the phone's own message store and feeds the PC. Evidence: C3, C8, C10, and R2 (`P10-COMPANION_Progress.md`, `P10-READ_Progress.md`). Sending and replying are S90, not this question.
- **S14 — Structured memory store (foundation complete, not resolved).**
  Phase 6 built a local Zola store beside the flat files: structured fact
  index (files remain fact authority), episodes with consolidation and
  lexical/entity retrieval, ambient time, and forget with physical erasure
  (`P6-D01`–`D11`). **Still open:** (1) long-term retrieval quality —
  associative/paraphrased episode recall was 0/4 under fixed blind queries
  (see `S46`); (2) evidence-based migration of fact authority to the store
  (relevance, prompt cost, memory quality — not fill %); (3) measurement
  plan — report fill %, prefetch relevance, and prompt cost before any
  migration call. Tiers/confidence/decay and environmental facts remain
  out of scope until that evidence exists.

- **S16 — Google Workspace Integration (Gmail, Calendar, Drive,
  Contacts) — deferred from Phase 1.** Phase 1's email track
  (`P1-EMAIL`) was blocked in grounding. None of the paths already in
  the pinned Hermes checkout fit an email-only, app-password,
  config-only track that also keeps send behind a real gate. The
  bundled IMAP/SMTP adapter (`plugins/platforms/email/`) is only an
  autonomous gateway poll-and-reply loop. It registers no
  agent-callable tool, so the Windows chat cannot read or send through
  it on demand. Himalaya and the Google Workspace skill are both
  already present and both run through the terminal tool. That tool
  does not call `request_tool_approval()` for ordinary commands, so
  once credentials exist the agent can send with no approval step.
  `approvals.deny` can block a command string, but it does not
  understand the skill, cannot see inside a script, and a different
  command using the same credential still reaches the API. The
  Workspace skill's pinned `setup.py` always requests the full scope
  list (`gmail.readonly`, `gmail.send`, `gmail.modify`, plus Calendar,
  Drive, Contacts, Sheets, and Docs). The `--services` flag described
  in the skill text is not implemented, so this script cannot consent
  to read-only now and add send later. Brian wants the eventual scope
  to be Gmail, Calendar, Drive, and Contacts together, not email
  alone, so a narrow OAuth setup now would be redone later. When this
  is picked up, the recommended shape is a custom user-plugin tool
  (`%LOCALAPPDATA%\hermes\profiles\zola\plugins\<name>\`,
  `register_tool()`, no edit to the pinned checkout): register read
  operations first, and add send later as its own tool behind
  `request_tool_approval()`. That is a code-level gate, not a
  bypassable command filter, and it is its own build once the full
  Workspace surface is being designed. OAuth consent has not been
  started: no Google Cloud project, OAuth client, consent screen, test
  user, or token exists for this profile.
  **Phase 8: RESOLVED.** Shipped as `zola_workspace` across P8-HARDEN, P8-CONNECT, P8-READ, and P8-SEND. Calendar past and upcoming; read-only Gmail triage; Drive find and read, including PDF; Contacts lookup; Gmail drafts and passphrase-approved sends. SEND closeout: five `drafts.send`, zero `messages.send`. The send gate is the passphrase in P8-D06, not the card S16 recommended.
- **S17 — Audio-driven lip sync and precise speaking end.**
  Partially resolved by `P3-D23` (mouth follows TTS playback presence) and
  Phase 4 monitor-driven follow-up / question release (`P4-D18`, `P4-D13`).
  Trailing silence on Sonia 0.95: median **~0.50 s** per sentence (bout stop
  minus last segment stop; n=9; `P4-VOICE` Phase 7). `P2-D15` refit values:
  WPS 2.5, FSL 3.3, OV 0.5, margin 5.0; startup window 5.3 s (separate).
  Still open historically: no true end-of-playback signal from Hermes; mouth still cannot
  see mid-sentence pauses; shapes remain synthetic. Peak meter still 0 on
  this machine.
  **SPEECH1 / SP1-LORE (2026-12-03): RESOLVED by T1.** The speech owner reports playback outcomes and `safe_to_listen` is the sole listen-release (SP-D17). Precise end of playback comes from the owner, not Hermes (SOURCE: `SP1-T1_Progress.md`, SP-D17). Mouth/presence follow owner events (SP-D19).

- **S18 — Global push-to-talk hotkey.** `Ctrl+Space` works only while
  the window is focused. A system-wide hotkey is deferred.
- **S19 — Directed-speech detection (Master Plan §12).** Wake word is
  the primary trigger. Detecting speech meant for Zola without it,
  with addressee confidence tiers, is the long-term target. Hermes
  has no implementation (WINH09-AUD-14/15).
  **SPEECH1 / SP1-LORE (2026-12-03):** unchanged.

- **S21 — Typed Send and Cancel during speech are recorded as spoken
  interruptions.** Hermes still latches `SPEECH_INTERRUPTED_NOTE` for typed
  Cancel during speech. Phase 4 lock gate and Stop speaking (`P4-D02`,
  `P4-D29`) use the no-latch `voice.toggle off` path and avoid the latch.
  Still open for typed Cancel (and any other latching interrupt path).


- **S23 — First-utterance speech-to-text delay.** About 7 s for the
  first transcription after launch (model load), then about 1.7 s
  (P2-VOICE). A warm-up could hide it.
- **S24 — GLB asset rework.** Separate eye geometry (saccade), a hair mesh
  (strand shimmer), projection geometry, head/neck articulation (head
  motion, `P3-D22`), a frown/negative mouth target, and an eye-softness
  target (`P3PRE-AUD-10`–`16`). Any rework must keep the 15 morph targets
  and their order, or update `MorphTarget.cs`.
- **S25 — HUD data sources.** Attention level, conversational momentum,
  emotional tone, system health, environment, version, and the dock and
  Core Systems destinations (Memory, Environment, Awareness, Behavior,
  Security, Systems, Settings, Account). Each needs a real source first
  (`P3-D06`). `ALERT` has no Windows trigger; its Track 5 values are
  placeholder-safe until one exists.
  **Phase 9 annotation.** Watcher health is the first real HUD source. It is the Systems panel (P9-D12), not a guessed Attention or Core Systems value. The other fields in this question stay open.
- **S26 — A missing `message.complete` leaves the turn "Thinking".**
  `_streaming` never clears (Audit 04 §1b); presence can stay `THINKING`.
  Phase 4 activity line (`P4-D16`) improves visibility during tools. Related
  gap (K7 / A11): resuming a still-running turn can leave `_streaming=false`
  ("resumed-running"). Still open.

- **S27 — Mic-input meter in the identity block.** Track 5 did not fill
  the reserved waveform space: the client has no mic level (`P2-D01`), so
  a meter needs a new source (`P3-D07`).
- **S28 — Session UI retirement.** The developer expects his memory system
  to make sessions unnecessary. When it does, remove the SESSION HUD line
  and the Sessions dock button together.
  **Phase 6:** episodes now exist (P6-EPISODES) with cross-session
  prefetch. Session UI retirement can be evaluated; no retirement decision
  yet.

- **S29 — Markdown rendering in chat bubbles.** Bubbles are plain text, so
  fenced code, lists and links show as raw markdown. Predates Phase 3.

- **S30 — Presence backdrop and decoration.** Warm background glow, floor
  rings, base light pooling (concept art), corner brackets if wanted, and
  particles — all deferred by the developer (`P3-D21`; particles dropped in
  Track 5). On this WinUI + Helix SharpDX surface, Composition `Forever`
  keyframe animations do not advance. Tried: (1) `AnimationController.Progress`
  setter — access-violates, kills the process; (2) negative `DelayTime` —
  `ArgumentException`; (3) `CompositionPropertySet.StartAnimation("t",
  Forever)` — starts, `t` never advances; (4) Forever on ElementVisual /
  ShapeVisual Offset/Opacity — Start succeeds, Progress stays 0. Any future
  animated decoration must solve that first.
- **S31 — Helix reload memory.** Each F10 debug reload adds about **150 MB**
  of native memory inside Helix's texture registration; managed memory stays
  flat (~160 MB after the first real reload). Ordinary lock, sleep and
  minimize reuse the scene. No product fix in Phase 3; F10 stays debug-only.
- **S33 — Non-interactive Windows states beyond lock/sleep.** UAC / secure
  desktop, screen-off, remote disconnect, user switch — no existing client
  signal (`P4-D04`). Also: **Modern Standby gap** on the Latitude 7430 —
  sleep did not deliver WTS lock or APM suspend (`suspended=true` never
  fired); Track 1 ⚠️ PARTIAL; mitigated/verified via sign-in-on-wake
  (`P4-REQUEST` B16). Fix candidates include
  `RegisterPowerSettingNotification` and related power APIs. Priority:
  raised vs Phase 3 S32 residual.

- **S34 — Hermes per-sentence chunking and voice-only reply shaping.**
  Whole-line / paragraph synthesis is blocked while Hermes hardcodes
  `SentenceChunker` (`P4-D24`). Related: a `voice-live` / `VOICE_LIVE_TURN_NOTE`
  path exists in Hermes for GPT-Live delegation but is unused by Windows;
  wording assumes paraphrase (inaccurate for Edge reading exact text) (B40).
  Also: markdown / em-dash in replies can collapse spoken pauses on Edge
  (`P4-VOICE` Phase 6 notes). Best path is upstream note or careful adopt of
  `voice-live` after tracing surface effects.
  **Phase 7:** Track 4 (`P7-VOICEPROSE`) **cut** — Brian (verbatim): "Cut it;
  go to lore closeout (Recommended)". Reasons: S-sentence ≈4% of the wait;
  prose shaping depends on the Phase 8 voice-pipeline choice (streaming TTS);
  the voice-live note's Edge "paraphrase" claim is false (P7-D12 evaluation).
  Inputs carried to Phase 8 voice work: voice-live note evaluation; short-
  first-sentence idea; one-sentence end-of-stream flush (6/8 baseline replies
  spoken only after the full stream); Brian's observation that speech lags
  the text. `P4-D20` and `P4-D24` unchanged.

- **S35 — Approval scopes beyond "once"; revisit `approvals.mode`.**
  Phase 4 forces `manual` (`P4-D27`) because Hermes's default `smart` can
  auto-approve. Session/always scopes and whether `manual` remains required
  need their own decision.
  Observation (P5-WAKE smoke B3): a plain arithmetic question produced
  one approval card per math problem (developer: "she showed a card for
  each math problem for approval.").
  **Phase 6:** arithmetic case **RESOLVED** by `P6-CALC` / `P6-D08` —
  bounded `calculate` tool; three arithmetic prompts, zero cards; control
  still cards; `P4-D07`/`P4-D27` stand. **Session/always scopes stay open.**

- **S36 — Bring back talk-over barge-in without breaking Phase 4.**
  **Developer-requested.** Reframe: detecting speech and interrupting her are
  separate — state-aware policy: speech during her reply → interrupt; during
  open clarify → answer; her echo → ignore. **Feasibility gate: NO** (P5PRE
  AUD-14/15/16; `P5-D08`). Acceptance (all): (a) talk-over stops a long
  reply; (b) spoken clarify answer works with no "Interrupted"; (c) no
  `P2-D13` loop; (d) Track 1 gate still fails closed; (e) an instant answer
  given as soon as she stops speaking (before the beep) keeps its first word
  (needs ~1.2 s pre-roll; `voice.record` has none — Probe 2 / AUD-37 residual
  ~1 s clip). Blocked by one process-global Hermes listener. Options matrix:
  O1 fails (b) and (e); O3 has no hook that passes without turning barge-in
  on; O4 fails (b); O5 conflicts with `P2-D01`; only upstream O2
  (clarify-aware listener, discardable record stop, pre-roll on
  `voice.record`) can pass (a)/(b)/(e), and it is not on this pin.
  `voice.barge_in` stays `false` (`P4-D28`). Stays open, upstream-gated. Keep
  `P4-D13`/`D14`/`D15`/`D18`. Echo filter still only drops ≥3-word / ≥60%
  tail runs (A32).
  **Phase 7:** the "her echo → ignore" part of this policy is now the P7
  transcript-admission authority (`P7-D01`–`D08`; content matcher remains
  defense only, `P7-D07`). Barge-in / talk-over itself stays upstream-gated.
  **Phase 9 annotation.** Wake during playback remains (`voice.barge_in` stays false). The mic button and Stop speaking are the interim interrupts. P9-SUPERVISE N2a: a wake during speech did nothing and she kept talking. P9-SPEAK K7 met on the mic button, not on the wake word. A wake was ignored once as a follow-up phrase (`wake ignored: follow-up phrase=hey zola`, `P9-SPEAK_Progress.md`). Brian (Appendix Q, 2026-10-12): "I would rather wait and do this later. We've already gone off track with P9. Let's finish what we started and document this in lore for follow up in a later phase." That deferral covers barge-in as well as latency. Changing the TTS provider does not restore barge-in.
  **SPEECH1 / SP1-LORE (2026-12-03) annotation.** Talk-over parked (SP-D10); `voice.barge_in` still false (P4-D28). Not resolved.

- **S38 — Listen-to-think latency.** Too long between the user finishing and
  Zola starting to think. Measured in P5PRE / `P5-D09` (warm, after he stops
  talking): 1500 ms configured silence; 1562–1847 ms WAV → transcript
  (Whisper `base` + delivery), roughly flat across 2.5–11 s clips; other
  stages under 15 ms. That is a substantial per-turn transcription component
  worth isolating later. Shorter silence risks cutting mid-thought (B44). No
  Phase 5 tuning. Stays open.
  **Phase 7 (`P7-LATENCY` / P7-D10) — updated, not resolved.** Instrumented
  `turn_timing` (observation only). **Baseline** EoS→first audio median
  **9534 ms** (n=7). Additive median shares: S-model **51.4%**, pre-submit
  **31.3%**, S-tts (Edge) **19.3%** (≈2.0 s), S-sentence **4.3%**, S-play
  **1.5%**; 6/8 replies spoken only on end-of-stream flush. **Tool vs
  no-tool:** submit→first audio **17.8 s** vs **5.4 s**. **AUD-26 = in-call**
  (standalone `transcribe_recording` ≈1.0 s, idle-serve ≈1.2 s, live ≈1.6 s).
  **Pauses (LT-G3):** median **120 ms**, p90 **484 ms**, max **1360 ms** vs
  `silence_duration` 1500 ms (0 pauses ≥1500 ms). Remeasure after narrow SOUL
  + UTC offset: causal B1/B2 still used tools; additive shares shifted but
  wait remained. **Root cause:** Hermes `OPENAI_MODEL_EXECUTION_GUIDANCE` /
  `agent.execution_guidance` outranks `SOUL.md` (see `S54`). SOUL "Everyday
  answers" applied then reverted; UTC offset kept. Brian (verbatim): "The
  wait still feels the same." Causal pass bar ❌; closed on findings
  (Brian: "C: close on findings (Recommended)").

- **S39 — Voice timbre (husky / breathiness).** Developer wants her huskier
  or deeper. Edge exposes rate/pitch/volume only; texture needs a premium
  provider (`P4-D23`). Also: Edge "Yeah" inflection noted live (`P4-VOICE`).
  Revisit by listening.

- **S40 — UI polish after Phase 4.** Esc priority vs open clarify panel
  (F7); hold important request notices before the next status line replaces
  them; activity line can show a finished tool during a concurrent Hermes
  batch (A31 / A34).
  Observation (P5-MEMORY cleanup): an "empty box while thinking" was
  seen once before she said "forgotten"; watch for recurrence.



- **S44 — No clarify card in Voice mode (partly resolved).**
  **Original scope:** In Voice mode, clarify questions should be purely
  conversational: she asks, he answers out loud, and no card appears; the
  conversation panel is not forced open. Approvals keep cards (`P4-D07`,
  never by voice). Text mode keeps the clarify card (`P4-D08`). Open then:
  voice Cancel/Skip ("never mind", "skip", timeout); multi-select; batch
  `questions[]`; late-answer drop (`P4-D14`) tied today to card Cancel.
  **Phase 7 (partly resolved by `P7-CLARIFY` / P7-D09):** single questions
  are voice-first with spoken choices and the **quiet card** (card still
  built in the conversation; panel never auto-opens). Typed fill-then-send
  in Voice mode only; no-answer opens the panel once; C3 adapted (composer
  lives inside the panel). Batch and multi-select still use the visual card.
  Exact "stop" unchanged; no new command words.
  **Remainder (Brian, 2026-10-07, verbatim):** "I want the only time a card
  is necessary is when in text mode.  No need in voice mode." Full Voice-
  mode-with-no-cards scope (batch / multi-select by voice, and open
  sub-questions on approvals and typed answers) → **`S57`**. Not marked
  fully RESOLVED.

- **S46 — Semantic / associative episode retrieval.**
  Direct lexical episode recall passed in Track 5. Associative /
  paraphrased retrieval found **0/4** under the fixed blind queries
  (shared-word counts with stored summaries: Q2=0, Q3=1, Q4=0, Q5=0;
  prefetch miss on all four). This is a **retrieval-quality** limitation,
  not an episodic-memory persistence failure. Phase 6 intentionally did
  not add embeddings or vector retrieval. Next-phase question: "What is
  the minimum semantic retrieval mechanism that materially improves
  associative recall without creating another memory authority?"

- **S47 — Notebook-fact clarification is model judgment.**
  For notebook facts, whether she asks before erasing is SOUL-guided
  judgment, not code-enforced: with Mara (separate messages) she asked;
  with two Rosas in one sentence she erased both, then restored the aunt
  on correction (Brian accepted). The `forget_guard` / `ask_brian` path
  enforces clarification for episode memory and after a forget lookup
  flags `ask_brian`, not for ordinary notebook removes. Decide whether
  notebook clarification needs a stronger gate.

- **S48 — Consolidator honors "no need to save a note" as don't-remember.**
  Observed in Track 5 (S1' and Fernhill leak-test): an explicit "no need
  to save a note" / don’t-note request was treated as consent not to
  write an episode. Not designed as a product rule. Decide whether that
  is the intended consent behavior and document it if so.

- **S49 — Background-review skill edits — is a policy needed?**
  During Phase 6 smokes, background review created/patched procedural
  skills (`communication/conversation-memory`,
  `communication/everyday-assistance`; 0 personal facts). Brian
  (verbatim): "Keep". Pattern: background review edits skills
  autonomously. Decide whether that needs an explicit policy (what it may
  write, review cadence, or a hold).

- **S50 — Phase 6 memory tunables after real use.**
  Named starting values shipped and smoke-checked:
  `MEANINGFUL_GAP_MINUTES = 30`, `CONSOLIDATE_QUIET_MINUTES = 10`,
  `EPISODE_MIN_SCORE = 0.15` (calibrated on synthetic related vs
  single-common-word corpus). Retune only with measured over-mention,
  missed consolidations, or prefetch false-positives/negatives — not by
  feel.

- **S51 — Backend native crash + no automatic recovery.**
  Serve child dies as native APPCRASH (`0xc0000005`) with no Python
  traceback; Zola needs a manual relaunch. P7-FORENSIC-SERVE: (a) 08:48:12
  `python312.dll` (not Track-1-related; same class as three crashes on
  2026-10-05); (b) 10:52:31 `ntdll.dll` during silence auto-stop → client
  `voice.record stop` → `_resume_voice_wake` while silence-path STT in
  flight (indirect Track 1 relation). Clue: **zero** python APPCRASHes
  09-01→10-04, then **five in two days** (something changed ~10-04/10-05;
  not yet checked). Future work: find what changed (Windows/driver, uv
  CPython, Hermes env packages, P7PRE); persist Hermes stderr; enable WER
  local dumps; backend supervision (client respawns serve on unexpected
  exit; fail-closed voice during restart). Upstream note for the native
  crash. **Brian (verbatim, 2026-10-06):** "Let's file both the hotfix and
  the crash issue and prioritize for a future phase."
  **Phase 8 annotation (2026-10-08 ~11:07):** During CONNECT-FIX, a typed sentence landed at 11:07:48 on a process that died before the turn finished. After relaunch, Hermes replayed it with a leading interrupted-turn note. The memory guard failed closed on that note. A later message with the sentence alone was saved. The progress doc records a process death and that side effect. It does not record a new APPCRASH classification for this occurrence.
  **Phase 9 (P9-D02): RESOLVED in part.** The client restarts `hermes serve` after an unexpected exit, voice fails closed in the gap, stderr goes to a rotating log, and WER local dumps are on. Three natural dumps were captured on 2026-10-17. They were not opened. `python.exe.2812.dmp` (22,854,843 bytes, 08:31:21) is Zola serve: `zola_memory.store_open pid=2812` at 08:21:09, then `supervisor proc=serve event=restart` at 08:31:22. `python.exe.27712.dmp` (23,091,216 bytes, 08:35:09) is Zola serve: `store_open pid=27712` at 08:31:32, then `proc=serve event=restart` at 08:35:10. `python.exe.29172.dmp` (7,543,225 bytes, 16:53:44) is Zola serve: `store_open pid=29172` at 16:52:55, 16:53:00, and 16:53:17, after the documented kill of serve shim 4676 at 16:52:45, then `proc=serve event=stale` at 16:53:43 and `event=restart` at 16:53:45. None of these PIDs is a watcher `job_assigned` pid. The watcher log has no line for them. The supervisor log does not record a serve pid, so the process match is the memory-store open plus the serve restart one second later. `serve-stderr.log` names no pid and does not identify them. The dumps are not analyzed. The crash cause stays open. The client deletes them after 14 days (about 2026-10-31). Brian chose: Identify, then diagnose later. A separate diagnostic task must run before that prune if the dumps are to be analyzed. Nothing in this task extends or changes the prune.
  **Phase 10 annotation. The cause stays open.** On 2026-11-03 at 10:14:02 a native crash of `python.exe` left `ZolaClient\dumps\python.exe.25760.dmp`. The progress doc says it was not caused by Track 5 (`P10-READ_Progress.md`). A `zola-phone` survived a client close in Track 4 (pid 36076). A serve survived a client close in Track 5 (pid 4364) (`P10-NOTIFY_Progress.md`, `P10-READ_Progress.md`). Copies of the 2026-10-17 dumps and a fourth crash dump from 2026-10-20 (`python.exe.28836.dmp`, 2:00 PM) are in `C:\Users\test\Dev\zola-spikes\crash-dumps-2026-10-17`; the live dumps folder was left unchanged; the pid 2812 dump (2026-10-17 08:31) was displaced before the copy and is lost (Claude's project record `CRASH_DUMPS_SAVED.md`, 2026-10-28). Phase 5 listed three later live dumps, names and sizes only: `python.exe.41148.dmp` (23,071,438 bytes, 2026-11-04 11:04), `python.exe.18424.dmp` (7,457,959 bytes, 2026-11-05 13:32), `python.exe.15400.dmp` (22,598,519 bytes, 2026-11-05 14:46). WER captures every `python.exe` on the machine, so the crashing process is not identified.
  **PROC1-LORE / S51F / S51M update (2026-11-16).** PortAudio Group A is mitigated by S51F (thinking sound and beeps off); no PortAudio-module Application Error since 2026-11-09 13:23:08 (MEASURED). **Group A stream direction (playback vs recording / mic ownership on the shared PortAudio stream) remains UNRESOLVED** inside this S51 update — not a separate open-question id. The `0x3b1ff` / sqlite class matches the S51M shutdown-vs-consolidator race on measured live stacks (Nov-12 pair; Nov-14 16:22; Nov-15 12:54). Fix shipped and promoted as `fix-s51m` (serve watch restart 2026-11-16 07:43:37). History fit remains 6/3/1 (`0x3b1ff`) and 0/2/1 (sqlite) — whether that accounts for all historical rows is **S103**. Counting rule: serve `child_pid` in `supervisor.log`, or a faulthandler block in `serve-stderr`. Supervision/recovery from P9 remains. Serious flags in `KNOWN_ISSUES.md`: KI-S51-PA mitigated/watching; KI-S51-3B1FF and KI-S51-SQLITE fix shipped/watching (~to 2026-11-23).
  **SP1-LORE / S51 closeout (2026-12-03).** Crash work closed operationally. Live serve crashes since 2026-11-16 07:43:37: **0** (MEASURED). KI-S51-3B1FF and KI-S51-SQLITE resolved — watch quiet, reopen if seen. KI-S51-PA mitigated, not serious (Brian: "Mitigated, not serious (Recommended)"). **Stream direction stays UNRESOLVED.** Brian (2026-12-02): "I've decided to proceed with the closeout of the S51F. If it pops up again, we can re-open." Folded into SP1-LORE (Brian: "Fold into this lore closeout (Recommended)").

- **S52 — Stop-vs-silence-STT race client guard.**
  Same forensic window as `S51`(b). Proposed client guard: once Hermes
  reports `transcribing` for the current capture, a cancel invalidates
  only (no `voice.record stop`; transcript dropped as `cancelled`; idle
  settles); Cancel on an already-Cancelled capture is a no-op (no
  duplicate stop). Needs grounding that wake resumes on its own after
  silence-path idle. Upstream: `voice.record stop` should not resume wake
  until the silence/forced-stop pipeline reaches idle. **Brian (verbatim,
  2026-10-06):** "Let's file both the hotfix and the crash issue and
  prioritize for a future phase."

- **S53 — Hermes capture correlation ID + `voice.record cancel` (upstream).**
  No capture/correlation ID on `voice.transcript` or status terminals
  (`P7-D03`; AUD-23). `voice.record stop` always force-transcribes; there
  is no `voice.record cancel` that ends without transcription. Client
  lifecycle is enough for Phase 7; durable fix is upstream (Track 1
  progress notes / P7-D13).

- **S54 — `agent.execution_guidance` decision.**
  Largest measured latency lever from `P7-LATENCY`: tool rounds ≈ **+8–12 s
  per turn**; submit→first audio **17.8 s** with tools vs **5.4 s** without.
  Hermes `OPENAI_MODEL_EXECUTION_GUIDANCE` `<mandatory_tool_use>`
  (time/date/timezone → terminal; arithmetic → terminal) + `<act_dont_ask>`,
  gated by `agent.execution_guidance` (`prompt_builder.py` ~L333–345,
  402–431, 470), outranks `SOUL.md`; reinforced by MUST-`skill_view` /
  `everyday-assistance`. Needs its own audit: what each part of the block
  protects; a broad regression test; possibly a `SOUL.md` replacement for
  the good parts. Upstream note: the time/date → terminal rule conflicts
  with a trusted time context, and `TZ=… date` is wrong on Windows.
  **Phase 8 annotation:** Retiring `google-workspace`, `himalaya`, and `email-inbox-triage` removed the Gmail `skill_view` route. In CONNECT C9, asked to check email with Himalaya, she ran `command -v himalaya` (exit 1) and did not `skill_view` that skill. The terminal guard now blocks commands that name Google API hosts or the token store. That C9 command names neither. The `execution_guidance` decision stays open.

- **S55 — Streaming TTS bake-off.**
  Raised by Brian during Track 3. ElevenLabs, OpenAI, Gemini and xAI
  streamers exist at the Hermes pin; Edge has none; Cartesia is not built
  in. Voice choice is Brian's. Any switch must re-validate the playback
  monitor and Track 1/2 admission / clarify behavior on the new playback
  path. Related: Edge S-tts ≈2.0 s per first sentence; one-sentence flush
  (`S34` inputs).
  **Brainstorm intake (P9-KICKOFF, 2026-10-09; not a decision):** Brian (verbatim, 2026-09-24): "Zola's wit is coming through better in text than verbally." Untested free lever: SSML prosody and breaks on Edge, if Hermes's Edge path can pass SSML at all (to check at the pin). Edge does not expose Azure's `express-as` styles. Candidates beyond Edge for expressive delivery: the full Azure Speech SDK (same voice family, with styles), ElevenLabs, and OpenAI TTS (natural-language tone direction). Any switch keeps the re-validation rule above. Related: `S39`.

- **S56 — Voice I/O ownership study.**
  Brian asked (2026-10-06) whether to fork Hermes. Compare (read-only
  pre-audit): (1) status quo; (2) a minimal documented patch set on a fork;
  (3) Zola owns voice I/O (client- or helper-process mic + STT; Hermes stays
  stock as the brain — reverses `C3` / `P2-D01`). Every upstream-blocked
  voice item (capture ID, record cancel, `S52` race, `S36` barge-in/pre-roll,
  likely `S51` native crashes) sits in the voice/audio layer. Wholesale fork
  of the whole agent is not the default recommendation (provider/API drift
  and security fixes become Zola's burden).
  **Brian, 2026-10-06 (verbatim):** "I'm not so much thinking about that. I think I will continue with the current way we are doing things." The pinned upstream checkout stays (no fork). The study remains available if a concrete voice-layer need reopens it.
  **Phase 9 annotation.** The speech-pipeline options include client-owned speech (S77), which would give one owner for voice I/O. The study itself is not decided.

- **S57 — Voice mode with no cards.**
  **Brian (verbatim, 2026-10-07):** "I want the only time a card is necessary
  is when in text mode.  No need in voice mode." Scope: batch and
  multi-select clarify by voice (AUD-13; a voice protocol for several
  answers). Continues the unresolved remainder of `S44` after the quiet-card
  Phase 7 reading. **Open sub-questions, not decided:** (1) whether this
  extends to **approvals** (P4-D07 / P4-D27; voice approval of commands
  carries echo and mis-hearing risk); (2) typed answers in Voice mode
  currently need the panel open (composer lives inside it).
  **Phase 8: partly answered.** Workspace sends are approved by the passphrase in text and voice, with no card (P8-D06). Command approvals remain visual (P4-D07). Batch and multi-select by voice stay open. The two sub-questions stay open.

- **S58 — Smaller Whisper models (P2-D17 install decision).**
  Download = install (`P2-D17`). AUD-26 / LT-G1: standalone entry ≈**1.0 s**,
  live ≈**1.6 s** (in-call). Candidate sizes and English-only variants need
  measured WER vs latency before any change. No Phase 7 Whisper model change
  (P7-D10).

- **S59 — `silence_duration` (data only).**
  Live `silence_duration` = **1500 ms**. LT-G3 within-utterance pauses
  (9 clips, 78 pauses): median **120 ms**, p90 **484 ms**, max **1360 ms**;
  **0** pauses ≥1500 ms. Data filed for a future decision; **no
  recommendation** in Phase 7 (P7-D10: no silence change without new
  evidence).

- **S60 — Gmail triage actions.** Mark read, archive, and label. They need `gmail.modify`. Deferred by P8-D07. **Brian (verbatim):** "3. Read only for now."

- **S61 — Calendar writes.** Create, then update and delete, including invitations. Deferred: side effects on other people, and enough new authority already in Phase 8.

- **S62 — Gmail attachment content.** Phase 8 returns name, type, and size only. Attachment content was left out by the locked P8-D08 (Brian: "approved."). A later read would reuse the Drive reader.

- **S63 — Provenance-aware memory.** Would allow P8-D09 Option B, an attributed save. Not chosen. **Brian (verbatim):** "Let's go with option A for now."

- **S64 — Office extraction.** Word, Excel, and PowerPoint stay `unsupported_type`. PDF is installed (pypdf 6.19.0, P2-D17). The candidate Office libraries pull in compiled `lxml`. This is an install decision, not a default.

- **S65 — An OS-level credential boundary.** A broker process or a separate Windows user, if the application boundary in P8-D02 proves insufficient. Phase 8 accepted the application boundary. Same-user code can still reach the token.

- **S66 — Proactive Workspace surfacing.** Push, webhooks, and the brainstorm items (email or calendar raised without a question). Proactive behavior is its own phase.
  **Brainstorm intake (P9-KICKOFF, 2026-10-09; not a decision):** Brian (verbatim, 2026-10-06): "I'm also thinking about proactive actions. Surfacing important emails or messages without being asked. Following up on them and reporting what action was taken suggesting a response based on what it knows about my day to day." Brainstorm staging: ingest and rank, then tie items to calendar and memory, then open loops (`S71`), and only then limited approved actions. Start with a quiet surface (an on-request "what's pending", or a digest); add voice or push interrupts only after ranking has proven itself on real mail, since a wrong interruption costs more trust than a missed one. Email and message bodies are untrusted (`P8-D09`). Habits such as "you usually handle this the same day" are inferred at read time, not stored as facts. **Authority conflict to resolve before any background surfacing:** `P8-D02` makes Workspace Brian-only (`platform == "tui"` and an empty `parent_session_id`) and excludes cron, subagents and background review, so a background reader needs a new, narrow, read-only authority decision, or surfacing must happen inside Brian's own turns. Relates to `S12` (Daily Brief) and `S4` (texting Brian).
  **Phase 9: RESOLVED in part.** Original scope: push, webhooks, and email or calendar raised without a question. Shipped: the watcher polls (Gmail 2 minutes, Calendar 2 hours), ranking writes a gist, a gap note surfaces in conversation, and a loop match is spoken unprompted. Push and webhooks were deferred by the plan. Evidence: K1 redo spoke item `e148f77c0dcd254a` (`delivered`) after the source message was refused; K2 held speech through an active conversation and delivered after idle; K5 left item `532281269e52d06e` `delivery_uncertain` and did not speak it again.

- **S67 — Summary selectivity.** R1, R8, and the R1 rerun left both smoke emails out of the triage summary. Asked for a gist of a reviewed draft, she omitted both addresses. That gist turn had no passphrase. The harness refused `not_reviewed` when a reply omitted the Bcc address. Candidate: a structured per-sender breakdown from `gmail_search`, after diagnosing read versus unread. **Brian (verbatim):** "I think this is a bit much. I can confirm that the smoke test passed." Accepted, not fixed.

- **S68 — OAuth publishing.** The app is in Testing. Refresh tokens last about seven days, so setup is re-run until it is published. Production needs a homepage and a privacy-policy URL. Pages were drafted for GitHub Pages. **Brian (verbatim, 2026-10-07):** "I went with test for now to keep things moving. I will work on setting up the site later." After publishing, run setup once.
  **Phase 9: RESOLVED.** Original scope: the app is in Testing, so refresh tokens last about seven days until it is published. Brian (verbatim, 2026-10-09): "Okay.  We are "In production".  Audit is still running." The Testing-era token then expired, as AUD-14 predicted. Setup was re-run 2026-10-16. `needs_reconnect`, then setup, then polling resumed, is proven live (`P9-RANK_Progress.md`).

- **S69 — Whole-message matches versus Hermes-injected text.** The interrupted-turn note in front of a replayed message blocked a valid save (CONNECT-FIX, 2026-10-08, fail-closed). The passphrase matcher has the same exposure: a message containing "previous turn was interrupted" anywhere never matches (`send_gate.py` L133). Decide whether to strip a known Hermes prefix, and how to prove the prefix is Hermes's, or keep failing closed with her explanation.
  **Phase 9 annotation.** The original question is the interrupted-turn note that a crash replay put in front of a replayed message, which then failed a whole-message match. `desktop.auto_continue.enabled: false` turns that replay off (`P9-FIX-ARM_Progress.md`): the replay that produced the note no longer runs a model turn. Whether the note can still appear by another path is not established. Matching against a known Hermes prefix stays open.

- **S70 — Voice playback-completion signal.** A read-back interrupted mid-speech still counts as reviewed. There is no playback-completion signal. Ties to the voice I/O ownership study (`S56`).
  **Phase 9 annotation.** Unprompted delivery uses the playback monitor's completion of the same attempt (P9-D11). There is still no serve-side playback-completion signal. A cut-off read-back can still count as reviewed.

- **S71 — Open loops (follow-up commitments).** Brainstorm intake (P9-KICKOFF, 2026-10-09; not a decision). When Zola says she will watch for something or follow up, a real record must exist behind it: source, subject, what closes it, an expiry, and a place Brian can see it. A promise with nothing watching is worse than not offering. Open loops are the foundation for proactive surfacing (`S66`), background agents (`S72`) and escalation (`S74`). Open: which store owns them (one authority; the Phase 6 store is the candidate); how a loop closes (event, Brian, expiry); how she lists them by voice ("what's pending").
  **Phase 9: RESOLVED.** Original scope: which store owns a loop, how it closes, and how she lists it. `proactive.db` is the store (Track 2). Close is a deterministic predicate or "Brian confirms close". `whats_pending` lists open loops (Track 5). A matched loop is not closed by the match.

- **S72 — Background agents and agent status.** Brainstorm intake (P9-KICKOFF, 2026-10-09; not a decision). Brian (verbatim, 2026-10-07): "Background agents for email, sms, and other functions. These agents would report up to Zola, but I could also communicate directly with each agent. They would show up in the HUD for online status in the left side as we had in the Android version. Zola would be able to report verbally on each status as well." On the channel (verbatim): "All voice." Brainstorm notes: agents prepare and Zola alone decides what surfaces; an agent never messages Brian on its own, never bypasses a send gate, and never writes memory on its own authority because Brian was the one talking to it; HUD and spoken status come from observed health (last successful check, queue size, errors) and never from an agent's self-report, with at least online, degraded and unknown states; most monitors can be plain code that calls the model only when something new arrives (cost and reliability); by voice, addressing needs a design (a hand-off with a visible "on the line" state versus naming the agent each time), each agent needs a distinct voice or spoken cue, and replies stay short while barge-in is off (`S36`). Shape (Hermes subagents, cron under `S7`, or Windows-side services) depends on the WINH08 tooling findings. Touches `S25` (HUD data sources) and the `P8-D02` authority conflict noted in `S66`.
  **Phase 9: partly.** Original scope includes agents in the left HUD and a spoken status, plus talking to each agent. The workspace watcher has a Systems-panel row and a spoken health sentence from the same row. Per-agent voices and direct conversations remain. The Companion watcher row waits for Phase 10.
  **Phase 10.** The Companion row shipped, including Connected, DEGRADED, Offline, Reconnecting, and Not paired (P10-D12). Per-agent voices and direct conversations remain.

- **S73 — Android companion and distributed presence.** Brainstorm intake (P9-KICKOFF, 2026-10-09; not a decision). Brian's strawman `zola-architecture/Zola_Architecture_Distributed_Presence_Device_Capabilities.md` (v0.1, 2026-10-03; every DP-D entry is a proposal, and its DP IDs are local to that draft) is committed by P9-KICKOFF. It predates Phases 6–8, so its references to S16, S42, Workspace and memory are out of date. Brainstorm review (2026-10-03): resolve gateway placement (DP-Q01) before designing the capability registry; the transitional state where Windows keeps its direct RPC beside the gateway needs a hard cutover condition, or it becomes a permanent duplicate path; hardcode the first two or three capabilities before building a general registry. Same Zola from the phone: a second client reaching the same `hermes serve` through an authenticated tunnel works in principle, because sessions are per user, gated on serve's network binding, the PC being awake, the `H1`–`H6` revisit trigger for off-device exposure, and wake and mic ownership by one socket. Avatar on the phone: a passive mirror of Windows state only, shown in the foreground only; Ava on the same phone should be a deliberate choice. SMS: see `S13`.
  **Phase 10: partly.** The Android companion shipped with device ids and capability-named contracts (R4, P10-D05, P10-D12). Distributed presence, other devices, the phone as a speaking endpoint, and the same Zola from the phone remain. The SMS read path is S13, resolved. An avatar was not built.

- **S74 — Remote escalation (phone call).** Brainstorm intake (P9-KICKOFF, 2026-10-09; not a decision). Idea: when Zola judges something urgent and Brian is away from the PC, she escalates through a ladder ending in a phone call, and Brian can also call her. Brainstorm notes: a late rung, not an early feature; telephony is a new voice transport and needs a reviewed change to Windows audio ownership (`C3` / `P2-D01`); inbound calls need authentication beyond caller ID (spoofable) and beyond a voiceprint (`S1` deferred), such as a PIN; raw Hermes JSON-RPC is never exposed publicly; escalation needs hard limits (maximum attempts, quiet hours, an acknowledgement that stops it, and stop when unsure). `P8-D06` approves a send by a spoken passphrase in Brian's room; a phone line is a weaker channel and needs its own decision. Suggested first step: a companion high-priority push that opens a talk-to-Zola screen (`S73`).
  **Phase 10: status unchanged.** Phase 10 progress docs do not answer a ladder that ends in a phone call, or Brian calling her. The companion is the text and notification path.

- **S75 — Speaker and face recognition as signals.** Brainstorm intake (P9-KICKOFF, 2026-10-09; not a decision). Brian (verbatim, 2026-10-06): "voice recognition and eventually facial recognition through the PC or cellular camera." Brainstorm notes: both are signals Zola weighs, never authentication. Speaker identification (Brian versus others, the TV, guests) supports directed speech (`S19`) and revisits `S1`; the voiceprint is biometric, kept local, deletable, and never an ordinary memory fact. For "is this Brian at the PC", use Windows Hello rather than a custom face matcher; identifying other people raises consent. Cameras are user-initiated with a visible indicator, never continuous; processing is local; an uncertain match is reported as uncertain. Order: speaker identification before any camera work.

- **S76 — Smart home: Kasa lights.** Brainstorm intake (P9-KICKOFF, 2026-10-09; not a decision). Brian (verbatim, 2026-10-08): "I use Kasa devices. Is there a way to give Zola control?" and "I only have lights, so not a big concern." Brainstorm notes: a small local tool built on `python-kasa` (an install decision under `P2-D17`); Home Assistant only if other device types are added; same network as the PC only. With lights only there is no confirmation tier: she acts, then reads the device state back and says so plainly when a light is unreachable. To check: whether current Kasa firmware needs TP-Link account credentials for local control (if so, storage follows the `P8-D04` DPAPI precedent).


- **S77 — Speech pipeline.** Latency, sentence gaps, timing, prosody, emotion, and the root cause of the ordinary-reply echo. Brian (Appendix Q, 2026-10-13): "Speech is working.  I think we have some tightening to to on timing, prosody and emotion.  She sounds more robotic than on Edge.  We can tackle that later though." Deferrals (Appendix Q): "I would rather wait and do this later. We've already gone off track with P9. Let's finish what we started and document this in lore for follow up in a later phase." And: "I think there may be something bigger to fix here.  In Android, speech started a lot closer to text using deepgram, so she didn't wait so long to start speaking.  We also didn't have big gaps in speech.  Perhaps there is some tuning that we can do there altogether." Then: "It feels like this is larger than a hotfix that goes into P9.  Perhaps we document this for a later phase and finish up P9." `P9-FIX-TTS_Progress.md` does not record these timings. `PHASE9_TRACK_LOG.md` (2026-10-12) records submit to first audio at about 4.6 s on a simple turn and about 16 s on a tool turn. The follow-up release rule is bout stop plus 0.5 s quiet (`P9-SPEAK_Progress.md`). That quiet is shorter than the multi-second gaps between sentences. That is the suspected path by which the echo became a Brian turn (`PHASE9_TRACK_LOG.md`). Working hypothesis: a per-sentence command provider. Options: (a) trims, (b) a streaming TTSProvider plugin, (c) client-owned speech. Design rule: speed is not the safety mechanism. The ordinary-reply echo stays an accepted risk. Brian (Appendix Q, 2026-10-13): "I'll take the risk.  We aren't in production yet.  We will keep that in the future release.  Let' move to Track 3." Open inside K7: whether cancelling a proactive line can close Brian's capture. The cancel uses the outage-kill path. At 07:18 the capture opened and closed with no transcript (`P9-SPEAK_Progress.md`). The proactive phrase replaces the last-reply echo haystack. Push-to-talk during an in-flight `voice.tts` can let up to about 2 seconds of audio start. See the standalone VOICEPRE audit.
  **Phase 10: status unchanged.** Phase 10 does not answer latency, sentence gaps, timing, prosody, emotion, or the ordinary-reply echo. Listening after an unprompted line waits on this work (Appendix Q). Speech-work measurements are not used here.
  **SPEECH1 / SP1-LORE (2026-12-03): RESOLVED for ordinary-reply echo / premature listening (self-capture).** 0 self-admissions in every smoke T1–T4; `lead_echo` never ≥ 2 (MEASURED: T2 20×0; T3 none ≥2; T4 all 0). Owner `safe_to_listen` sole listen-release (SP-D17). Latency / prosody / emotion tightening may remain as later polish; they are not this echo class. Listening after an unprompted line remains limited by D7(a)/SP-D13 (separate open candidate).

- **S78 — TTS provider resilience.** Hermes has no automatic TTS fallback (`P9-FIX-TTS_Progress.md`: a command provider does not call the builtin engine). Edge has returned HTTP 403 since 2026-10-10 (`rany2/edge-tts` #490), recorded in the Track 1 maintenance note (`P9-SUPERVISE_Progress.md` closeout). `P9-FIX-TTS_Progress.md` does not record that date or that issue. The Voice row now shows the outage (P9-D12, Down). The voice Brian originally remembered (Cartesia) was not pursued (Appendix Q, the Thalia comparison).

- **S79 — Secrets and guard coverage.** `DEEPGRAM_API_KEY`-style names are not on Hermes's secret blocklist. The key lives in a file instead (`P9-FIX-TTS_Progress.md`). The P8 guard rows do not check `execute_code`: Google terminal, self-modification, and schedule (`P9-FIX-TTS_Progress.md` lore closeout). `execute_code` is off the live `cli` list. The `delegation` toolset's sub-agent tools against those guards is unexamined.

- **S80 — P9-FIX-ARM residuals.** A still-live ticket can be consumed by another turn in the same session whose hooked text hashes equal. Slash-command prompts, mid-turn steers, redirects, a merged busy-queue body, and an `@` expansion get no ticket. A command that does not name `state.db`, a copy of the database, SQL through a tool other than `terminal`, `write_file`, or `patch`, and a `prompt.submit` forged on the local socket are not blocked (`P9-FIX-ARM_Progress.md`).

- **S81 — Ranking throughput and cancellation.** Catch-up after an outage: claim order, the idle rate, code-labelled bulk mail, a separate model route, or a local model. An in-flight `complete_structured` call cannot be cancelled at the pin. It overlapped one live turn: Track 4 R4, turn 6 began while load 7's call was still running (`P9-RANK_Progress.md`).

- **S82 — Urgent unprompted speech.** Off by RK-G7 (c) and P9-D11. Speech reads `loop_matched` only. An approved-sender list would be required if Brian wants `urgent` to speak later.

- **S83 — Surfacing quality.** Confirmed notes are sometimes not spoken on a short greeting. The progress doc records a later candidate, count toward the cap only when the reply names the item, and does not quote a separate deferral sentence (`P9-SURFACE_Progress.md`). Twenty-two real items reached `inject_count` 2 during that smoke. The 24-hour bound uses `detected_at`, not the message's own received time. A bare "Got it" after a note cannot act, because the note has no handle (review fix F9). The phrase-checker collision is the accepted residual in Track 5 verdict 14.

- **S84 — Store hygiene.** No store function deletes a closed loop. `forget_subject` redacts, and does not delete, a row whose delivery is `claimed`, `speech_started`, or `delivery_uncertain` (`P9-SPEAK_Progress.md` closeout). The serve purge start swallows exceptions (`P9-SURFACE_Progress.md` closeout: `except Exception: pass` around `start_purge_thread`).
  **Phase 10 annotation. Not resolved.** Phase 10 built the same in-flight rule for phone rows: delivery `claimed`, `speech_started`, or `delivery_uncertain` is redacted and is not tombstoned (P10-D14, `P10-WATCH_Progress.md`). The rest of S84 is unchanged.

- **S85 — Watcher coverage.** Series-delete match has no `recurringEventId` (Track 3 verdict 2, a residual). Forget-by-person misses an address known only in Contacts (`P9-WATCH_Progress.md`). Brian's own sent mail is not watched, because it is not INBOX. A "Brian replied" signal is a possible later feature. Watcher "keeps failing" recovery is a client relaunch: a close and relaunch returned the watcher to `restarts=0` (`P9-WATCH_Progress.md`). Watching while the client is closed is deferred with P9-D03. Gmail Pub/Sub pull stays deferred; polling is what shipped. If Google ever rotates the refresh token, the store keeps the old one (P9-D04, verdict 8 (a), decided). The risk is low: Google normally does not rotate refresh tokens for this client type. Recovery is a re-run of setup, as on 2026-10-16.
  **Phase 10: partly.** Brian (Appendix Q, 2026-11-06): "Let's hardcode option a in the prompt." Option (a) closes the Contacts-only-address part, keeps the rest of S85 open, and files the identity gap as S96, pointed at Phase 11.
  Closed part, original wording: "Forget-by-person misses an address known only in Contacts (`P9-WATCH_Progress.md`)." That part is closed. Forget now reaches a person's numbers and emails through the contact index (P10-D14). Brian, before the code (`P10-WATCH_Progress.md`): "Redesign the candidate: when the name matches a contact, forget_memory returns one person candidate covering the contact's numbers and emails, any matching memory entity, and the episodes. One target, one yes, the person-forget reply." W6 stored state: phone items, email items, and watches for the test contact were removed or redacted.
  Still open, unchanged: series-delete match has no `recurringEventId`; Brian's own sent mail is not watched; watcher "keeps failing" recovery is a client relaunch; watching while the client is closed stays deferred with P9-D03; Gmail Pub/Sub pull stays deferred; if Google rotates the refresh token, the store keeps the old one.
  The Gmail watcher still commits then evaluates in a separate transaction (ST-G8, report only, `P10-STORE_Progress.md`). Track 1 did not change the watcher.

- **S86 — Privacy documents and logs.** Privacy-plan lines 327 and 352 were revised at the Phase 9 lore closeout to allow the trimmed ranking body (Brian approved, 2026-10-19). The plan's 'May use cloud processing' list was stale at the Phase 9 closeout. It named Gemini for reasoning and Gemini Live for voice, listed Deepgram for speech-to-text (speech-to-text is local, P2-D02; Deepgram is the reply voice, P9-D14), and did not list OpenAI for ranking. That list is corrected at this closeout. Brian (Appendix Q, 2026-10-19): "The privacy page has been updated." That is the Phase 9 paragraph. The Track 5 phone paragraph was published on 2026-11-06 (Last updated November 6, 2026). Hermes `agent.log` logs Brian's own words on every conversation turn (Track 6, `P10-WATCH_Progress.md`). `presence.log` is 272,639,188 bytes on 2026-11-06 and is still unrotated. The drafted chat-history privacy sentence (SF-G12) is not published. Hermes logs an 80-character preview of every user message to `agent.log` (`P9-SURFACE_Progress.md`). `auxiliary_client.py` can log a provider exception string at INFO (`P9-RANK_Progress.md`). `presence.log` is 177,214,171 bytes on 2026-10-19, up from 69,450,360 bytes on 2026-10-10. That is about 12 MB a day. The live file is still unrotated. The `.bak` copies are unchanged (`P9-SUPERVISE_Progress.md`).

- **S87 — Proactive speech UI.** The conversation bubble is not saved into the stored session. A resume rebuilds the list without it (`P9-SPEAK_Progress.md`). No Stop or Cancel during a proactive line. Brian (Appendix Q, Track 6 working chat, 2026-10-19): "I don't need this fix.  I'm good with them not being available.  It was an observation and Cursor explained.  We are good to closeout." At 900×640 the top-right VOICE / MIC lines overlap her hair. The chat panel shows markdown markers as characters (`P9-STORE_Progress.md`).

- **S88 — Live proof still owed.** Live `needs_reconnect` on the Systems panel was not produced. No live capture was attempted inside a proactive tail, so the echo refusal line was not produced live. K4's quiet hours, reviewed draft, locked PC, and serve-unreachable snapshot are harness-only (`P9-SPEAK_Progress.md`). The next natural occurrence is recorded. Nothing is induced.

- **S89 — Remaining Phase 9 deferrals.** Images and a redirected turn are not shown to be saved the same way as a plain prompt: `persist_user_message` is the prompt when the turn has no images (`P9-STORE_Progress.md`). Ranking quality has no later tuning decision after "the gists are accurate and neutral." Per-agent voices stay under S72. A bare section mark is a length-1 fact in `MEMORY.md`: the production parse keeps it, and a raw byte split on the delimiter does not (`P9-STORE_Progress.md`).
  **Phase 10: no status change.** Phase 10 progress docs do not answer images and redirected turns, ranking-quality tuning, per-agent voices, or the bare section mark.

- **S90 — Sending and replying to texts.** Deferred capability (P10-D17). Brian: "Let's kick this out of Phase 10. I want to research and scope a good way to send RCS and MMS." Appendix A: no public API for a third-party app to send RCS; a notification Reply action exists only while the notification exists. Approval would follow the email rules (`P8-D06`).

- **S91 — Notifications speaking and matching.** Temporary limit (P10-D15). `P10_NOTIF_NO_UNPROMPTED_SPEECH` stays true. A later decision may lift it.
  - Display-name matching is a guess. Notifications match the whole display name only, after spacing and case folding (`P10-WATCH_Progress.md`).
  - Messenger is excluded. Brian: "In reality, I don't really use Messenger much. I'm good with excluding it altogether." One shared key and no per-message timestamp were the reason it could not be forwarded safely (`P10-NOTIFY_Progress.md`).
  - F5, a Life360 same-content repost as a duplicate when `when` changes, is a unit test only. No identical re-post was observed on the phone.

- **S92 — Transport fallbacks and routes.**
  - W2, a Firebase wake when Android stops the held connection, is untested (P10-D07). It is a deferred capability.
  - A public route stays deferred (P10-D06). The intake rules stand: Tailscale only, no public bind.
  - One socket drop at 2026-10-16T22:24:02Z, 203 s after an accepted ping, was unexplained (`PHASE10_BUILD_PLAN.md`). Both sides log a reason code. Phase 5 reports, from those logs, whether an unexplained drop of that shape recurred. This draft does not answer that.
  - The 2026-10-23 pairing stall (`P10-COMPANION_Progress.md`, bench): a typed code while the phone was already paired did not stay on screen, and a typed code while a session was still connected did not start a new pairing, until two later fixes. The stall is recorded. Whether it can still happen on the installed build is a Phase 5 read of the live link, not a claim here.
  - Reconnect targets are qualification targets, not guarantees. Brian: "Android throttles while-idle alarms whenever the screen is off on battery, not only in deep Doze. Reconnect after a PC-side outage must happen within 60 seconds when the screen is on or the phone is charging, and within 15 minutes when the screen is off on battery. These are qualification targets, not guarantees."

- **S93 — Capture open items.**
  - `rcs_flag` stays `unknown` unless a content type proves RCS. With Google Messages as the default app, RCS can land in either provider. The 2026-10-20 probe stored a 1:1 RCS row in the SMS provider (`P10-COMPANION_Progress.md`).
  - Group RCS was not tested.
  - The RCS sender-shape probe did not run. No natural RCS arrived during Track 6 (`P10-WATCH_Progress.md`).
  - A blocked text was not sent. No spam row could be produced. Automatic spam filtering is unverified. Provider id reuse was observed only (`P10-COMPANION_Progress.md`).
  - Unplugged group MMS was proven: C10 stored one group MMS. That cell is real-phone evidence. It is not an open item.
  - Attachment content is deferred (P10-D01a). Phase 10 stores presence, count, and a coarse kind.

- **S94 — Code safety.**
  - A PC-side backstop for code-shaped content in history reads is not built. Masking is on the phone (P10-D04, R1).
  - Notification codes are reported as masked and are not readable through `read_code` (Track 4 verdict 11).
  - She may withhold unmasked code-looking text in a history read (`P10-WATCH_Progress.md`). A possible SOUL line, not applied: only items the phone masked are codes.
  - The synthetic value remains in `state.db` and in one `proactive.db` row (`P10-READ_Progress.md`).

- **S95 — Phone reads and surfacing.**
  - Texts have a two-injection limit (`P10-READ_Progress.md`).
  - A history read in Voice mode can wait in silence for up to 20 s (Track 5 verdict 3; the history-read bound).
  - A bare number spoken alone can be transcribed as words. A number spoken inside a sentence, in groups, is the path the watch and forget checks accept (`P10-WATCH_Progress.md`).
  - A number-owner lookup skips the 2-second cold-index wait. The name path waits. The number path returns the index already installed (`P10-WATCH_Progress.md`).

- **S96 — Identity across name forms.** Pointed at Phase 11. Brian's option (a) on S85 put this here, not under S85. Forget and watches reach a person by the current Contacts name only. Still outside the fold: an older name form, a one-token form, and a longer word that starts with the name (`P10-WATCH_Progress.md`). W6 returned four groups for one person (four episodes and one person). A possessive apostrophe-s was fixed before closeout and is no longer part of this residual. Appendix Q: "Zola should recognize the same person across Google Contacts, email addresses, phone numbers, conversations, and memory entities."

- **S97 — Forget completeness details.**
  - The notebook sweep removes a whole fact that names the person, even when the fact also names other people. Brian: "Keep it as is for now."
  - The reply may leave out the kinds removed. W6 conveyed the two `must_tell` facts and did not name every kind the tool said was removed (`P10-WATCH_Progress.md`).
  - Two blank close-reason rows and three 2026-10-13 reply rows were left as they are (`P10-WATCH_Progress.md`).
  - Hermes session histories stay the S86 residual. A forget does not erase them.

- **S98 — Hermes internals dependency.** Nine names. Pin tests fail if they are renamed. At run time she says she cannot read codes (`SENTENCE_HERMES`, `P10-READ_Progress.md`).
  - Track 5 (five): `tui_gateway.contracts.registry.SERVER_REQUESTS`, `registry.server_request`, `tui_gateway.server_requests.send`, `tui_gateway.server._sessions`, `tui_gateway.server._current_runtime_session_record`.
  - Track 6 (four): `tools.memory_tool.memory_tool`, `tools.memory_tool.load_on_disk_store`, `agent.inline_tool_executors.tool_hook_ids` (reached through `agent.tool_executor._pre_tool_block`, with `turn_id` from `agent._current_turn_id`, and dispatch `_resolve_sequential_dispatch` to `MemoryManager.handle_tool_call`), `provider._current_user_message`.

- **S99 — Judgment for phone items.** Code-only ranking is a temporary limit (P10-D11). Brian (Appendix Q): "Code-only phone-message ranking is temporary." The judgment slot is reserved and unused. Phase 12, per Appendix Q: "P12 | Proactive Intelligence and Engagement — contextual judgment, unsolicited conversational engagement, interruption policy, and suggested actions." The build plan's "Phase 11" for semantic ranking of texts is superseded by that 2026-10-19 re-sequence.

- **S100 — Phase 10 operations hygiene.**
  - A `zola-phone` (pid 36076) and a serve (pid 4364) each survived a client close. Check for orphans after every client close.
  - The phone mutex tests fail while the live client holds `Local\ZolaPhone`. Phase 1: 69 pass, 2 fail. After the client was closed, the rerun was 71 pass (`suite-phone-rerun.log`).
  - `ZOLA_PHONE_LISTEN_PORT` can point a process at a port other than the live contract. Scratch used 47822. The production listen stays 47821.
  - Phase 5: the live `fake_phone.py` matches the repo copy. The repo copy answers a notification read. Track 2's fake phone is the contract test double (`P10-NOTIFY_Progress.md`, `P10-INTAKE_Progress.md`).
  - Phase 5: `contracts/phone_test_keys.json` is in the live mirror and matches the repo fixture.
  - The companion's id and revision maps grow with device ids, provider ids, and revisions (R2, P10-D03). `deleted_seen` keeps 2000 newest hashes.
  - The pipe-name window: `FILE_FLAG_FIRST_PIPE_INSTANCE` and the mutex can disagree if a stranger owns the pipe name. Exit 2 plus the `pipe_held` log is the visible signal (`P10-INTAKE_Progress.md`).
  - `notification_queue_drops=2` is cumulative from the N9 overflow and was not reset (`P10-NOTIFY_Progress.md`).
  - The Kotlin suite needs `ANDROID_HOME` in the process environment. There is no `local.properties`, and this closeout does not write one. Phase 1's first Kotlin run failed for that reason. The rerun with `ANDROID_HOME` set passed 98.
  - The saved peer file keeps `link_open` false after a connection is accepted (the accept path does not rewrite it); the Companion row reads the health row, not this flag.

- **S101 — The old app's keys (AUD-07, AUD-08).** Kept by Brian's choice. Brian (2026-10-19, build plan Pre-work): "I'm not deleting those. That app is shelved for now, but not going away completely." Phase 10 uses neither key. Rotation or restriction remains open for him. No track opens, copies, logs, or builds with any file from the old repo's `assets/`, `gradle.properties`, `local.properties`, `google-services.json*`, or Firebase configuration.

- **S102 — Standing watches and group texts.** Direct texts only, until the group question is answered (P10-D13, `P10-WATCH_Progress.md`). History reads already include a group thread when the number is a participant, and each history item carries a thread id and a group flag. Stored rows still have an empty `thread_id` (known limit under P10-D01).

- **S103 — Does S51M explain all historical `0x3b1ff` / sqlite crashes?** Open by design until a quiet watch on `fix-s51m` (~to 2026-11-23) under the serve `child_pid` / faulthandler counting rule. Live stacks on old code fit the consolidator-in-SQLite + teardown shutdown race; history fit remains 6/3/1 and 0/2/1. Not claimed closed. See S51 update (2026-11-16) and `KNOWN_ISSUES` KI-S51-3B1FF / KI-S51-SQLITE.
  **SP1-LORE (2026-12-03): answered.** No other cause seen during the watch (live serve crashes **0**). History did not fully fit (`0x3b1ff` 6/3/1; sqlite 0/2/1). Early watch: trigger not exercised live (Claude review 2026-11-30: 0 `on_session_end`). Later re-count: session ends with `store_closed` occurred 2026-12-01 and 2026-12-03 with still 0 crashes — do not claim proven. Reopen if a non-fitting crash returns. Also annotated: capture moved out of serve to the speech owner (SPEECH1 T2+); stable still uses serve audio until promotion.

- **S104 — Cartesia voice withdrawal policy (SP-D09).** UNRESOLVED. No published withdrawal policy recorded; Brian to ask Cartesia. Outside the build (SOURCE: SP-D09 / SPEECH1 build plan deferrals).

- **S105 — Lift D7(a) (follow-up after unprompted lines).** Temporary limit (SP-D13). Separate step after promotion once exact end of speech proves itself (SOURCE: `SPEECH1_BUILD_PLAN.md`).

- **S106 — Per-turn spoken vs typed note.** The model cannot tell Voice from Text; out-loud SOUL rules also shape typed replies (T4 Apply (B), log gap / KI-SP1-VOICE-TEXT). Later conversation-layer or Hermes-supported note.

- **S107 — Phase 11 follow-ups after T7 (2026-12-30).** One ordered list. Not done in the T7 promotions. Highest first, in this order:
  1. Nicknames and the names Zola knows in contact lookup. `Bre` did not match Breanna; the first lookups returned `no_match`. Name resolve uses the Google display name only. `Bre` is 3 letters; fuzzy match needs both sides at least 4. The later read by number succeeded (`P11-T7-PROMOTE_Progress.md`).
  2. Whether group names are readable on this phone (MMS subject, thread data). On the 2026-12-30 check Brian said "she can't see group names" (`P11-T7-TEXTS-PROMOTE_Progress.md`).
  3. Groups identified by members, and split threads treated as one conversation. The older-style thread and the chat-mode thread of the same group (for example threads 61 and 1752) should be one conversation (`P11-T7-TEXTS-PROMOTE_Progress.md`).
  4. Phone clients verify the pipe server (`GetNamedPipeServerProcessId`) before sending the launch secret. A same-user process can still add an instance (`P11-T7-PROMOTE_Progress.md`).
  5. Move `phone/restricted_messages_told` out of the phone folder. The flag lives beside the pairing key (`P11-T7-TEXTS-PROMOTE_Progress.md`).
  6. Prepare's "Filename too long" worktree cleanup. Prepare has exited 1 on that cleanup after the prepare record was written; the leftover folder was removed and the prepared build stayed intact (`P11-T7-PROMOTE_Progress.md`, `P11-T7-TEXTS-PROMOTE_Progress.md`).
  7. Old sessions still on `gpt-5.6-terra`. Workaround, no Hermes source edit: reopen the conversation and run `/model gpt-6.1-terra`. New conversations already use config default `gpt-6.1-terra` (`P11-T7-PROMOTE_Progress.md`).
  8. Streaming speech-to-text for long turns.
  9. Known memory misses: hedges like N33 becoming facts; a sentence of his that echoes a text is not kept as his; the hall-light keep miss ("The hall light flickers at dusk."); she sometimes echoes his sentence (`KI-P11-T7-ECHO`).
  10. The Saturday summary that credited an unknown number's line to "the group" (`P11-T7-PROV_Progress.md`).

*S13 remains open. S16 resolved at Phase 8 lore closeout (P8-D01–P8-D12). S17, S21, S26 updated at Phase 4 lore closeout. S20, S22, S32 resolved (see DESIGN_DECISIONS Phase 4). S33–S41 added at Phase 4 lore closeout. S42 added at Phase 5 kickoff (2026-10-01). S41 resolved (see DESIGN_DECISIONS Phase 5). S42 and S43 resolved at Phase 6 lore closeout (episodes + ambient time). S35 arithmetic resolved by P6-CALC; session/always scopes remain. S14 annotated (foundation complete, not resolved). S28 annotated (episodes exist; retirement evaluable). S45 and S37 resolved at Phase 7 lore closeout (P7-VOICEAUTH / P7-D06). S44 partly resolved (quiet card); remainder → S57. S38 updated (not resolved); S34/S36 annotated. S51–S59 added at Phase 7 lore closeout. S51 annotated at Phase 8 (2026-10-08 process death and the interrupted-turn note). S54 annotated at Phase 8 (skill route removed; decision open). S57 partly answered at Phase 8 (Workspace sends); batch and command approvals stay open. S60–S70 added at Phase 8 lore closeout. S71–S76 added, and S13, S55, S56 and S66 annotated, at the Phase 9 kickoff (P9-KICKOFF, 2026-10-09: brainstorm intake; nothing decided). S51, S66, and S68 updated, and S25, S36, S56, S69, S70, and S72 annotated, at the Phase 9 lore closeout. S71 resolved. S77–S89 added. S86 records the Gemini names as they stood at the Phase 9 closeout; the cloud list is corrected at the Phase 10 closeout, and the Track 5 phone paragraph was published on 2026-11-06. S13 resolved at the Phase 10 lore closeout (the companion is the phone-side path). S51, S72, S73, S84, S85, and S86 annotated. S85 partly resolved (the Contacts-only-address part). S74, S77, and S89 unchanged. S90–S102 added. S51 annotated and S103 added at PROC1-LORE Phase 2 (2026-11-16). S17 and S77 (echo class) resolved, S36/S51/S103 annotated, and S104–S106 added at SP1-LORE Phase 2 (2026-12-03). S107 added at P11-T7-CLEANUP Phase B (2026-12-30). S1 and S5 remain unchanged in DESIGN_DECISIONS (not reopened here). S96 points at Phase 11 identity. S99 points at Phase 12. Not open questions (one line): question quiet window withdrawn (B38); gap "no Stop" closed by P4-D29; AUD-37 closed by P4-D18 (residual in S36); external dictation tool is test hygiene (A20). Resolved items stay in DESIGN_DECISIONS.md.*
