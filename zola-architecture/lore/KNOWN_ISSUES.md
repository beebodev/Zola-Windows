# Known issues

SOP v3 Stage 0 input. The next phase does not start while an open serious issue exists (PR-D03); unrelated minor bugs never block a phase. Each row has a dated status line.

**PR-D03 serious** means: a crash or hang of a core process; data loss or memory corruption; a privacy or security leak; a safety-gate bypass (e.g. send approval, verification-code masking, voice privacy); a break in the core conversation loop (can't talk to the assistant); or any issue in the area the next phase builds on. Historical serious failures get a time-boxed investigation, not an automatic indefinite block. A serious issue becomes a blocker only if it still reproduces or its cause is still present in current code.

Counting rule for serve crashes (S51M, 2026-11-16): faulting PID is a `supervisor` serve `child_pid`, or a faulthandler block for that crash is in `ZolaClient\logs\serve-stderr\`.

| id | title | area | severity | serious? | status | evidence |
|----|-------|------|----------|----------|--------|----------|
| KI-S51-PA | PortAudio / Group A serve crash | voice/audio | high | no | mitigated, watching | Quiet since 2026-11-09 13:23:08 (MEASURED). Cause (stream direction) never determined. SPEECH1 moves capture out of serve; stable still records through serve until promotion. Resolve after promotion if still quiet. Brian (2026-12-03): "Mitigated, not serious (Recommended)". |
| KI-S51-3B1FF | `python312.dll+0x3b1ff` shutdown race | memory/serve | critical | yes | resolved — watch quiet, reopen if seen | Live serve crashes since 2026-11-16 07:43:37: **0** (MEASURED 2026-12-03). Watch on `fix-s51m`. See dated status. |
| KI-S51-SQLITE | sqlite AV during consolidate/shutdown | memory/serve | critical | yes | resolved — watch quiet, reopen if seen | Same watch; count **0**. See dated status. |
| KI-S51-UI | `Zola.Client.exe` UI crash class | client | medium | no | open | **2026-11-10 08:10–08:11 (4 AEs):** PROC1-STABLE first-switch crash — `dotnet publish` staging omitted `.xbf`/`.pri`; fault `Microsoft.UI.Xaml.dll` / `0xc000027b`. Fixed by `dotnet build -o` plus the WinUI resource gate (`PROC1-STABLE_Progress.md`). **Original Sep–Oct class (S51 audit):** last occurrence **2026-10-13 15:34:04** (`CoreMessagingXP.dll` / `0xc000027b`, timeline row 20); no recurrence identified since. serious=no. |
| KI-S51F-ADMIT | Admit→submit gap | voice | low | no | open | ~22 ms median measured in S51F-FIX. |
| KI-S51F-ECHO | Self-echo / premature listening | voice | medium | no | closed | 0 self-admissions T1–T4; `lead_echo` never ≥ 2 (MEASURED: T2 20×0; T3 none ≥2; T4 all 0). Closed at SP1-LORE 2026-12-03. |
| KI-S51F-MIC | Mic button does not interrupt a reply | voice | medium | no | open | Stays; mic button unchanged (SP-D14). Annotate SP1-LORE 2026-12-03. |
| KI-S51F-STOP | Stop Speaking unavailable on unprompted lines | voice | medium | no | open | Stop silent/`partial` on replies T1–T3 (MEASURED). **Unprompted line + Stop never live-tested** (T4 Part B §5 skipped). Keep open with that gap. |
| KI-S51F-CLIP | Clipped opening words | voice/TTS | medium | no | closed | Opening word kept 10/10 T2; kept T3/T4 (MEASURED). Closed at SP1-LORE 2026-12-03. |
| KI-S51F-HERMESROOT | Release build outside Dev can't find Hermes | launch | high | no | fixed | Fixed by PROC1-STABLE User env `ZOLA_HERMES_ROOT`. |
| KI-PROC1-PRESENCE | `presence.log` unbounded growth | ops | medium | no | open | SOURCE: `PresenceView.WriteLog` → `ClientPaths.LogsDirectory` / `presence.log`. MEASURED 2026-11-16: stable presence.log large, unrotated. |
| KI-PROC1-WT | Leftover worktree folders | ops | low | no | open | 2026-11-16: `zola-windows-proc1-gate`, `proc1-id`, `proc1-stable`, `C:\Users\test\Zola\stable\_failed`. **2026-12-03:** also `zola-windows-sp1-t1`, `zola-windows-sp1-t2`, `zola-windows-sp1-t4` (record only; do not delete). |
| KI-PROC1-BACKUP | Stable backups never pruned | ops | low | no | open | 2026-11-16: 5 folders under `stable\backups`. |
| KI-PROC1-WATCHER | Watcher `job_assigned` missing on one launch | supervision | low | no | open | 2026-11-10 09:19 fix-s51f launch: watcher processes live, no `job_assigned` line (PROC1-STABLE). |
| KI-PROC1-AUTH | `hermes auth add openai-codex` reports Added without persisting | auth | medium | no | open | PROC1 track record. |
| KI-S51M-LOCK | Forget/tool reads not serialized with consolidator transactions | memory | medium | no | open | S51M known issue (not fixed). |
| KI-S51M-RETRIEVE | Retrieval sees only finished episodes | memory | medium | no | open | Catch-up after reopening; S51M known. |
| KI-S51M-CLOSE | Client close kills serve; graceful teardown skipped | session | medium | no | open | S51M Phase 5 SOURCE. |
| KI-S100 | Phase 10 operations hygiene | phone/ops | low–medium | no | open | See OPEN_QUESTIONS **S100** (pointer only; do not duplicate the ten bullets). |
| KI-FEAT-GAUTH | Google sign-in from inside the app | auth/UX | feature | no | requested | Brian: "We have to make a note to add google auth to the app UI." |
| KI-SP1-PRETOOL | She doesn't speak before a lookup | voice | medium | no | resolved | Client now speaks/shows `message.interim` before the wait (`pretool-speak`). Dev smoke 5/5; tool.start→first sound median **0 ms** worst **897 ms** (was ~3.4 s / ~6.3 s); interim→first sound median **239 ms** worst **1231 ms**; dupes 0; self-admissions 0. Promoted 2026-12-04. serious=no. |
| KI-SP1-INTERIM-RELOAD | Reloaded conversations omit interim lines | voice/UX | low | no | open | Hermes does not store commentary in `content`; `SessionCatalog` reload shows final answer only (PRETOOL-SPEAK Phase 1; record only). serious=no. |
| KI-SP1-VOICE-TEXT | Spoken vs typed turns not distinguishable | voice/text | low | no | open | Out-loud rules shape typed replies (T4 Apply (B), log gap). serious=no. |
| KI-SP1-LOOKUP-READ | Longer lookup answers can sound like reading | voice | low | no | open | Brian T4 experience. serious=no. |
| KI-SP1-HOLD-LAT | Worst clean-hold latency 3.2 s (S3 excess) | voice | low | no | open | T2/T3 records. serious=no. |
| KI-SP1-OWNER-RESTART | Owner restart ~12 s to listening | voice | low | no | open | T3 smoke. serious=no. |
| KI-SP1-STOP-WAKE | After Stop, wake waits until reply text finishes | voice | low | no | open | Brian: "Keep today's Stop" (T2). serious=no. |
| KI-SP1-TOOL-CARDS | Tool approvals open as cards on voice turns | voice/UX | low | no | open | T2/T3 oos. serious=no. |
| KI-SP1-HEY-IN-FOLLOWUP | "Hey Zola" during open follow-up stays in transcript | voice | low | no | open | Track record. serious=no. |
| KI-SP1-DEFAULT-DEV | Default-device change only fake-tested | voice | low | no | open | T3 unverified. serious=no. |
| KI-SP1-NOISE-PEAK | Noise peak ≥ 0.95 watch item | voice | low | no | open | T2. serious=no. |
| KI-SP1-CLARIFY-QUEUE | Clarify question queues behind a long reply | voice | low | no | open | T2. serious=no. |
| KI-SP1-CLARIFY-IN-REPLY | Hermes sometimes asks inside the reply instead of a clarify request | voice | low | no | open | T4 Part B clarify=`none`. serious=no. |
| KI-SP1-STABLE-WAKE-DOWN | Stable Hermes wake detector silently down 2026-11-18→23 | historic | low | no | open | Historic; superseded by owner at promotion. serious=no. |
| KI-MEMFILE-CRASH | A kill between the notebook write and the seal loses the save | memory | low | no | candidate | Hermes writes `USER.md` / `MEMORY.md`, then the seal runs. A kill in between is not closed. The next check restores the index and the one content-free notice is set. serious=no. |
| KI-MEMFILE-RESET | `hermes memory reset` and the dashboard reset are restored | memory | low | no | candidate | Those commands unlink the files and do not load this plugin, so `on_memory_write` does not run. The next Zola check puts the index back. Forget should go through Zola. serious=no. |
| KI-MEMFILE-TERMINAL | A terminal command can build the notebook name at run time | memory | low | no | candidate | The terminal guard blocks when the command text names `USER.md` or `MEMORY.md`. A command that builds the name at run time is not blocked. The next check puts the file back and does not index the outside text. serious=no. |
| KI-TAINT-REMOVE | After outside content, a memory remove has no check | memory | low | no | candidate | `_memory_ops_to_check` (`guards.py` 494–513) returns nothing for a remove, and `evaluate_memory_taint` (705–709) returns None. Closes in Phase 11 when the memory toolset is disabled and forget goes only through Zola. No code change. serious=no. |
| KI-P11-T7-SUITE | `zola_memory` takes 105–111 s against 120 s | memory/tests | medium | no | open | After the `zola_memory_after` split, `zola_memory` still takes 105–111 s against TimeoutSec 120. Split further first thing in Part 2. serious=no. |
| KI-P11-T7-ECHO | She sometimes echoes what he told her | speech/presence | low | no | open | Owner: the speech and presence track. When he tells her something, she sometimes echoes it instead of responding naturally. On the 2026-12-23 dev check she did this twice. serious=no. |

### Dated status lines

- **2026-11-16 — KI-S51-PA.** Status: mitigated, watching (S51F). Review ~2026-11-23; resolve by dated note if watch quiet under the counting rule.
- **2026-11-16 — KI-S51-3B1FF / KI-S51-SQLITE.** Status: fix shipped (`fix-s51m`), watching. Review ~2026-11-23; resolve by dated note if watch quiet. Do not claim the historical class closed.
- **2026-11-16 — KI-S51-UI.** Nov-10 cluster = PROC1-STABLE publish miss (fixed). Original Sep–Oct class: last at 2026-10-13 15:34:04; no recurrence identified since. serious=no.
- **2026-11-16 — KI-PROC1-PRESENCE.** Path is client logs (`ZolaClient` / `ZolaClient-dev`), not the Hermes profile. Stable file large, unrotated; dev smaller.
- **2026-11-16 — KI-S51F-HERMESROOT.** Status: fixed (PROC1-STABLE).
- **2026-12-03 — KI-S51-3B1FF / KI-S51-SQLITE.** Status: **resolved — watch quiet, reopen if seen.** Live serve crashes since 2026-11-16 07:43:37: **0** (S51M rule: unexpected serve `child_pid` end in `supervisor.log`, or faulthandler in `serve-stderr`). Four faulthandler blocks in `serve-stderr` are the known pre-fix crashes (Claude review 2026-11-30; re-count 2026-12-03: no post-watch fatal block). 2026-11-23 22:29:17 stale+restart `child_pid=unknown` was a Windows-update reboot — Brian (verbatim): "A Windows update ran that rebooted the machine. I was away for the holidays, so Zola was closed." Not a crash. Caveat: Claude review 2026-11-30 recorded 0 `on_session_end` / `shutdown` / `store_closed` in the early watch (trigger not exercised). Re-count 2026-12-03: session ends **did** occur later (2026-12-01 ×2, 2026-12-03 ×1) with `store_closed ok=true trigger=session_end` and still **0** crashes — still do not say "proven fixed"; evidence also includes S51M dev smoke and stress test 9 → 0 (N=69). Brian (2026-12-02): "I've decided to proceed with the closeout of the S51F. If it pops up again, we can re-open."
- **2026-12-03 — KI-S51-PA.** Status: **mitigated, not serious** under PR-D03. Quiet since 2026-11-09 13:23:08; cause never determined. SPEECH1 moves all capture out of serve; stable still records through serve until promotion. Resolve after promotion if still quiet. Brian (verbatim): "Mitigated, not serious (Recommended)".
- **2026-12-03 — KI-S51F-CLIP.** Status: **closed** (opening word kept T2–T4).
- **2026-12-03 — KI-S51F-ECHO.** Status: **closed** (0 self-admissions T1–T4; lead_echo never ≥ 2).
- **2026-12-03 — KI-S51F-STOP.** Status: remains **open** (unprompted+Stop never live-tested).
- **2026-12-03 — KI-S51F-MIC.** Annotated: stays open; mic button unchanged (SP-D14).
- **2026-12-03 — KI-PROC1-WT.** Annotated: add leftover `zola-windows-sp1-t1`, `sp1-t2`, `sp1-t4`.
- **2026-12-03 — KI-SP1-*.** Fourteen new rows filed; Brian (verbatim): "None are serious (Recommended)".
- **2026-12-04 — KI-SP1-PRETOOL.** Status: **resolved** on stable `pretool-speak` (`a4f951e`). Client delivers Hermes `message.interim` (speak + bubble above answer). MEASURED Phase 4: speaks-before-wait **5/5**; tool.start→first sound median **0 ms** / worst **897 ms** (baseline ~3.4 s / ~6.3 s); interim→first sound median **239 ms** / worst **1231 ms**; varied wording; Text shown+silent; Stop ok; dupes 0; self-admissions 0. Brian (verbatim, Phase 4): "In each case, she told me first before providing the response. The text showed in the bubble on top of the response. The response felt natural and broke up the time needed for the lookup."
- **2026-12-04 — KI-SP1-INTERIM-RELOAD.** Opened (low): past-conversation reload does not show interim lines (Hermes commentary not in `content`).
- **2026-12-04 — KI-PROC1-WT.** Annotated: leftover folder `zola-windows-pretool-speak` (git worktree pruned; disk folder Permission denied — Cursor lock).
- **2026-12-04 — KI-MEMFILE-CRASH / KI-MEMFILE-RESET / KI-MEMFILE-TERMINAL.** Status: **candidate**. Recorded from MEMFILE-GUARD Phase 3 and Phase 4. Not serious. Forget of the notebook should go through Zola, not `hermes memory reset` or the dashboard reset.
- **2026-12-05 — KI-TAINT-REMOVE.** Status: **candidate**. Brian: leave until Phase 11. A tainted memory remove is allowed with no check (`guards.py` 494–513, 705–709). Not serious.
- **2026-12-21 — KI-P11-T7-SUITE.** Status: **open**. `zola_memory` ran 735 tests in 103.351 s, against the 105 s idle line. Plan `zola_memory_after` for the after-reply tests before Part 2 adds tests. Floor for that suite is the count it moves. Do not move them into `zola_memory_slow`. TimeoutSec stays 120.
- **2026-12-22 — KI-P11-T7-SUITE.** Status: **open**. After the split, `zola_memory` takes 105–111 s against 120 s. Split further first thing in Part 2.
- **2026-12-23 — KI-P11-T7-ECHO.** Status: **open**. Owner: the speech and presence track. When he tells her something, she sometimes echoes it instead of responding naturally. serious=no.
