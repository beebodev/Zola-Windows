# SERVE-CLOSE — Progress

**Prompt:** v1.0 · SHA-256 `ea665efeabb84106e40944e221304f5bc26fdb82f8bf58399d7019c08613e805` (verified 2026-12-04, **match**)  
**SOP:** v3.0 · stable promotion via `tools/stable/Promote-Stable.ps1`  
**Worktree:** `C:\Users\test\Dev\zola-windows-serve-close` · branch `serve-close` (from `origin/main` @ `c079de3`)  
**Guardrails:** G-SCOPE · G-NO-RESTART · G-ROLE · G-PRIVACY · G-GATE · G-STOP · G-MERGE · VD-1

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Diagnose and propose (read-only) | done | Brian D1=(A) D2=yes; Claude additions locked |
| 2 Implement | done | Claude review → H1/H2 |
| 3 Review fixes | done | H1/H2 + TryRead chunk; checks 415; gate DIRTY exit 3 |
| 3b H3/H4 fixes | done | restart fail-closed; scan_failed log; checks 417; gate DIRTY 3 |
| 4 Dev check | done | K1–K4 PASS; Brian Q→pong; stable start/close; -Promote DIRTY exit 3 |
| 5 Commit, merge, tag | done | `4acf1dd`; tip+merged `-Promote` exit 0; tag `fix-serve-close` |
| 6 Promotion + closeout | done | Prepare equal; Switch SUCCESS; stable check; docs commit |

---

## Decisions (locked)

| Id | Brian (verbatim) |
|----|------------------|
| D1 | `(A) replace an own-profile leftover serve at start` |
| D2 | `yes, put serve in a kill-on-close job object` |

Claude Phase 1 accepted + design adds: job covers interpreter (fail closed); leftover = `-p` **and** `HERMES_HOME`; durable log fields; keep 5 s wait; tests for 1–3.

---

## Phase 2 — Implement (STOP)

### What landed

- **D1:** `StartAsync` calls `ReplaceOwnLeftovers()` (never `AttachAsync`). Match via `ServeLeftoverMatcher` (`-p` + `HERMES_HOME` == `ProfileDirectory`). Scratch same `-p`/different home → untouched. Log `serve_orphan_replaced pid= started= launcher= child=`.
- **D2:** `ServeJobBinder.TryBind` after spawn: assign launcher, resolve child, `IsProcessInJob` both; assign child if needed; else `serve_job_unbound pid=` + fail closed. Log `serve_job_bound launcher= child=`.
- **Shutdown:** still Kill+WaitForExit(5000); `release_after_wait` gains `pid=`; then dispose job.
- **Watcher/phone/owner gap (record only):** still assign-after-`Start` with no child re-check / no fail-closed. Same launcher→interpreter race possible. **Not fixed** (Brian approval required).

### Tests

5 new supervision checks (floors `client_checks` 407→412). Suite **412/412 PASS**.

### Gate (Zola running, G-NO-RESTART)

| Suite | Result |
|-------|--------|
| client_checks … gate_self (except phone) | PASS |
| zola_phone | **INFRA** — `stable Zola is running; close Zola for a clean run` |
| **OVERALL** | **INFRA exit=2** (dirty tree). Prompt expected DIRTY exit 3; phone INFRA dominates while stable is up. |

Diff: `C:\Users\test\Dev\zola-spikes\prompts\SERVE-CLOSE_Phase2.diff`

---

## Phase 3 — Review fixes (STOP)

### H1 / H2

- **H1:** `ServeLeftoverKind` Replace / Scratch / Unverified. Unverified → log `serve_leftover_unverified pid=` and Fail (no second spawn).
- **H2:** after replace kills, `ServeOrphanWait.WaitUntilGone` ≤5 s; survivor → `serve_orphan_still_alive pid=` + Fail.
- **TryRead fix:** chunked `ReadProcessMemory` (64 KB single read failed across unmapped pages). Live check: scratch venv `python.exe` with `HERMES_HOME` set → `TryRead` **ok=True**, home matched (pid recorded in session).

### KI (record only)

Watcher / phone / owner: assign-after-Start, no child re-check — same launcher→child race; died correctly on 12-03. Brian decides later.

### Tests / gate

- Client checks **415/415 PASS** (floors 412→415).
- Gate **DIRTY exit 3** — all suites PASS including `zola_phone` 72 (stable was not holding the phone mutex this run).

### ProcessEnvironment live read (Phase 3)

Scratch: `hermes-agent\.venv\Scripts\python.exe` (64-bit), same-user, non-elevated, `HERMES_HOME=<temp>`; `TryRead` → **ok=True**, home matched. Root cause of earlier false negatives: single 64 KB `ReadProcessMemory` crossing unmapped pages — fixed with 4 KB chunks.

Diff: `C:\Users\test\Dev\zola-spikes\prompts\SERVE-CLOSE_Phase3.diff`

---

## Phase 3b — H3/H4 (then Phase 4)

### H3 / H4

- **H3:** `KillGenerationForRestart` returns `false` on `serve_orphan_still_alive`; `StartAsync` / restart loop do not spawn; latch keeps-failing. Stubborn-pid check: PASS.
- **H4:** `NoteServeScanFailed` once per start → `serve_scan_failed class=<ExceptionType>`; start still proceeds. Check writes exact line: PASS.

### Tests / gate (pre–Phase 4)

- Client checks **417/417 PASS** (floors 415→417). Supervision **69/69**. H3/H4 checks: `orphan wait: stubborn…`, `restart path: stubborn…`, `serve scan failed logs…`.
- Gate **DIRTY exit 3** (all suites PASS; Zola not holding phone).

Diff: `C:\Users\test\Dev\zola-spikes\prompts\SERVE-CLOSE_Phase3b.diff`

---

## Phase 4 — Dev check (STOP)

Stable closed for K1–K3. Counts = dedicated isolated serves (`-p zola` / `-p zola-dev`).

| Step | Time | Result | zola | zola-dev |
|------|------|--------|------|----------|
| K1 start | 09:22:34 | `serve_job_bound launcher=1956 child=31268` | 0 | 1→2 |
| K1 close | 09:22:45 | CloseMainWindow (force after 10s wait) → gone by 09:22:55 | 0 | 0 |
| K2 start | 09:22:57 | `serve_job_bound launcher=17476 child=31844` | 0 | 1→2 |
| K2 kill | 09:23:09 | `Stop-Process` client → serves gone | 0 | 0 |
| K3 stray | 09:23:11 | hand-start; pids 6388,5072 | 0 | 2 |
| K3 start | 09:23:12 | `serve_orphan_replaced` ×2 + `serve_job_bound launcher=18208 child=34484` | 0 | 2 |
| K3 close | 09:23:44 | CloseMainWindow exited; serves gone | 0 | 0 |
| K4 | — | `-p zola` stayed **0** across K1–K3 | 0 | — |
| Stable start | 09:31:56 | `identity role=stable why=ok tag=fix-watch-403`; serves up | 2 | 0 |
| Stable close | 09:32:17 | force CloseMainWindow; serves 0 by 09:32:30 | 0 | 0 |
| K3 Q (Brian) | 09:32:47→09:36:09 | stray+replace+bound; Q “Reply with exactly one word: pong” → **pong** | 0 | 2→0 |
| -Promote | 09:36:12 | **DIRTY exit 3** — all suites PASS (client_checks 417) | 0 | 0 |

`serve_scan_failed`: none observed (WMI scans succeeded). No `serve_orphan_still_alive` in live K-path.

---

## Phase 1 — Diagnose and propose (STOP)

### 1. Baselines

| Item | Value | Evidence |
|------|-------|----------|
| Prompt SHA-256 | `ea665efe…e805` — **match** | MEASURED |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `c079de3` · clean · = `origin/main` | MEASURED |
| Worktree | `serve-close` @ `c079de3` | MEASURED |
| Stable `current.txt` | `fix-watch-403` | MEASURED |
| `build-role.json` | `tag=fix-watch-403` · `role=stable` · `commit=8f0a54a1…` | MEASURED |
| Promote record | `client_build_hash=f0a8b237…` · `hermes_head=345cd2b057…` · promoted 2026-12-03T15:29 | MEASURED |
| `hermes-agent` | `345cd2b057a452236de401d3534b8502a7465e8d` · `chore(release): v0.21.3 (v2026.9.14)` | MEASURED |
| Progress doc | this file (worktree) | MEASURED |

### 2. The 2026-12-03 orphan (fields only)

**Note on PIDs.** SP1-PROMOTE / the prompt said “pid 20280, venv launcher + child 18892”. Supervisor says the opposite: **`launcher_pid=18892 child_pid=20280`**. ChildPidLookup walks launcher → deepest python leaf. **MEASURED** (`supervisor.log`).

#### Spawn at 08:29:18 — not an attach

| Time | Line | Label |
|------|------|-------|
| 08:29:16 | `identity role=stable why=ok tag=fix-s51m` | MEASURED |
| 08:29:18 | `supervisor proc=serve event=start … launcher_pid=18892 child_pid=20280` | MEASURED |
| 08:29:22 | gui `Mounted plugin API routes` (fresh serve) | MEASURED |

Phone/watcher got `job_assigned` at the same second; **serve has no `job_assigned`** (never put in a job). **SOURCE** + **MEASURED**.

#### Client starts / exits 08:29–12:30

| Time | Event | Serve? | Exit shape | Evidence |
|------|-------|--------|------------|----------|
| 08:29:16 | start stable `fix-s51m` | **spawn** start | — | supervisor + gui Mounted |
| ~08:29→09:00 | exit | serve **survives** | **unclean**: no `phone`/`watcher` `event=stop` | MEASURED; WER/Application: **no** Zola.Client crash 08:20–09:10; no System 6008/41 |
| 09:00:19 | start | **attach** (no `serve event=start`; gui only `ws accepted` / `wake.start`, **no** Mounted) | — | MEASURED |
| ~09:00→10:26 | exit | serve survives | **unclean** (no child_stop) | MEASURED |
| 10:26:29 | start | **attach** (same signature) | — | MEASURED |
| 11:13:24 | exit | serve survives | **clean for phone/watcher** (`event=stop`); serve not stopped (`OwnsProcess=false` after attach) | MEASURED + SOURCE |
| 12:26:35 | start | **attach** (SP1’s noted attach) | — | MEASURED |
| 12:28:13 | exit | serve survives | clean phone/watcher stop; serve left | MEASURED |
| ~12:30 | Brian cleared orphans by hand | — | SP1-PROMOTE record | LORE |
| 12:39:41 | start | **spawn** new (`launcher_pid=2736 child_pid=31528`); gui Mounted again | — | MEASURED |

**Attach UI string** `"Attached to an already-running hermes serve…"` is StatusText only — **not** written to `supervisor.log` / display-state. Attach is inferred from missing `serve event=start` + missing gui `Mounted` on reconnect. **SOURCE** / **MEASURED**.

**`LastShutdownChildAlive` / `release_after_wait`:** **zero** lines in stable `supervisor.log` since logging began. When attached, `Shutdown` returns without kill (`OwnsProcess=false`), so the flag never arms. **MEASURED** + **SOURCE**.

#### Launcher / child shape

Yes: client starts venv `python.exe` (`-m hermes_cli.main …`); ChildPidLookup resolves a distinct interpreter child. Tree-kill on the `Process` handle targets the launcher with `Kill(entireProcessTree: true)`. **SOURCE**. Whether every unclean death leaves the child is the gap (no job object).

#### Most likely origin of the first orphan

**Unclean client death after the 08:29 spawn (task kill / End Task / crash without WER), before 09:00.**  
Phone/watcher died via kill-on-close job (no `event=stop` logged). Serve was not in a job → survived → 09:00 attached → self-perpetuating until Brian cleared.  
**Labels:** MEASURED (supervisor gaps + attach signatures) · SOURCE (no serve job; Shutdown skips when `!OwnsProcess`) · no WER for Zola.Client (MEASURED). Exact kill mechanism unknown.

#### Attach frequency since 2026-11-10

Method: identity start with no `serve event=start` within 90s, then confirm with gui `Mounted` (fresh) vs reconnect-only.

| Day | Confirmed attaches (no Mounted) | Notes |
|-----|--------------------------------:|-------|
| 2026-11-12 | 0 confirmed | 08:23:43 missing `serve event=start` but gui **Mounted** 4s later → spawn/log anomaly, not a silent attach |
| 2026-12-03 | **3** | 09:00, 10:26, 12:26 — all reconnect-only in gui |
| other days | 0 | |

**Confirmed attach events since 11-10: 3 (all on 12-03).**  
Literal log string `"Attached to an already-running"`: **0** durable lines (UI-only).  
`release_after_wait`: **0**.

### 3. Binding today (SOURCE)

| Child | Kill-on-close job object? | Quote / locus |
|-------|---------------------------|---------------|
| **Watcher** | **Yes** | `SupervisedPython` → `_job ??= WatcherJob.CreateKillOnClose(); WatcherJob.TryAssign(_job, child.Handle)` after `Start()` |
| **Phone** | **Yes** | same `SupervisedPython` path |
| **Speech owner** | **Yes** | `SpeechOwnerProcess.Spawn`: `_job ??= WatcherJob.CreateKillOnClose(); WatcherJob.TryAssign(_job!, process.Handle)` |
| **Serve** | **No** | `HermesProcessManager.SpawnAsync` starts process, sets `OwnsProcess=true`, logs `event=start` via ChildPidLookup — **never** calls `WatcherJob` |

`WatcherJob.KillOnJobClose = 0x2000` (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`). Comment: *"a crashed client closes this handle and the job kills the watcher"*. **Serve is the outlier.** Grep of client sources: no other job-object use around serve. **SOURCE** (confirms Claude).

Assign-after-Start race exists for watcher/phone/owner too (child can fork before assign); in practice job inheritance covers later children. Same caveat if serve gets a job.

### 4. Every client exit path → serve today

| Exit path | What happens to serve today |
|-----------|-----------------------------|
| **Window.Closed** | Phone/watcher/speech-owner `StopDeliberate` (Kill+≤5s). Then `Shutdown()`: if `OwnsProcess`, tree-kill + `WaitForExit(5000)`; if still alive → `LastShutdownChildAlive` + `release_after_wait child=serve`. If **attached** (`OwnsProcess=false`), **returns without killing**. |
| **Single-instance refuse** | `Environment.Exit(0)` **before** backend constructed — **never touches serve**. |
| **Dev-profile refuse** | Same: `Environment.Exit(0)` before serve start — no touch. |
| **Unhandled exception / crash** | No dedicated handler. Job-bound children die with the client; **serve survives**. |
| **Task kill / End Task** | Same as crash: jobs close → watcher/phone/owner die; **serve survives**. |
| **Logoff / shutdown** | OS tears down processes; job children die; serve without job may outlive briefly / until session end (OS-dependent). Not specially handled. |
| **`Dispose` on manager** | Calls `Shutdown()` (same OwnsProcess gate). |

### 5. Proposals (Brian decides)

#### D1 — start finds dedicated serve for **own** profile

**(A) Replace (recommended).** With single-instance lock held, a dedicated own-profile serve has no living owner → orphan by definition under PROC1-D7. Tree-kill via existing `FindDedicatedServePids` / `TryKillPid` (same as `KillGenerationForRestart`), log one field line `serve_orphan_replaced pid=… started=` (or launcher+child if known), then spawn fresh. Supersedes P1-D01 “attach and never kill” for dedicated serves.

- **Risks:** kills a hand-started `… -p zola serve --isolated` (or `zola-dev`) used for debugging; also a serve left from a crashed `dotnet run` of the **same** role. Mitigate by logging clearly; optional Brian opt-out env later (out of scope unless asked).
- **Role/profile safety:** `ServeProfileMatcher` + `AcceptServe` already refuse other `-p` values; DevChecks pin this. Stable never kills `zola-dev` and vice versa. **SOURCE** + existing tests.

**(B) Attach + warn.** Persists today’s orphan; only adds visibility. Does not meet the goal.

**(C) hybrid (optional):** replace on start always; keep attach only behind an explicit debug env. Not needed if (A)+(D2).

#### D2 — make orphan impossible (job object)

Put serve’s launcher in a client-owned kill-on-close job **immediately after Start** (same `WatcherJob` helper as the others), before waiting on ready. Interpreter children created after assign inherit the job → crash/task-kill ends serve.

**Fit with P9-D02:**
- Deliberate stop: today’s `Shutdown` / `NoteDeliberateStop` / `_ignoreExitGeneration` stay; job can be disposed after tree-kill or left to close with process.
- Restart (`KillGenerationForRestart`): still tree-kills dedicated PIDs; job assignment on the **new** spawn only. Do not let job kill during intentional restart mid-flight without bumping ignore generation (already done).
- `UnexpectedExit` / generations: unchanged; job death looks like process exit.

**Watcher/phone/owner:** already have jobs. No fold-in. (Record only: assign-after-Start race is shared.)

#### Shutdown wait

5s has never logged `release_after_wait` on stable. When `LastShutdownChildAlive` is true today, next start can still **attach** (D1 gap). Smallest improvement with D1(A): even if wait expires, next start replaces. Optional: log `pid=` on `release_after_wait` (today the line is only `child=serve alive=true`). Prefer D1+D2 over lengthening the wait.

### 6. Tests

| Case | Approach |
|------|----------|
| Own-profile dedicated serve at start → replace (A) or warn (B) | Fake process layer / injectable finder+killer (new seam on `FindDedicatedServe*` / kill), assert replace log + spawn path; or source+behavior hybrid like ChildPidLookup fakes |
| Other profile never touched | Existing DevChecks matcher pins + extend: replace/kill list must call `AcceptServe` / matcher (already gated in `FindDedicatedServePids`) |
| Job assign before child can escape | Assert `WatcherJob.TryAssign` on serve spawn path (source order after `Start`, before ready wait); optionally fake assign called |
| Deliberate-stop + restart unchanged | Keep IdentityChecks Closed→Shutdown order; SupervisionChecks restart/deliberate counters; ensure replace≠attach doesn’t break `KillGenerationForRestart` |
| Single-instance refuse never touches serve | Existing IdentityChecks refuse block has no Hermes/Shutdown — keep |

**What pins today’s attach:** P1-D01 comment + `AttachAsync` / `OwnsProcess=false` path in source. **No check asserts attach-on-find.** Closest: DevChecks *“the other profile is not attached or killed”* (matcher + AcceptServe). Changing D1(A) means replacing AttachAsync call site in `StartAsync` when `!replace`; update any source-order check that requires the attach string if added later. Floors `client_checks.min_passed` bumps with new rows.

### 7. Dev check design (Phase 4)

Stable closed (G-NO-RESTART). Dev role only (`-p zola-dev`).

1. **K1 normal close:** start dev → Brian closes window → within 10s no process matching dedicated `zola-dev` serve (`ServeProfileMatcher` cmdline).
2. **K2 hard kill:** start dev → on Brian’s go, Cursor `Stop-Process -Id <dev Zola.Client pid>` → within 10s no `zola-dev` serve (proves D2 job).
3. **K3 stray serve:** hand-start a `zola-dev` isolated serve → start dev client → expect replace log once + fresh spawn; Brian asks one question, gets answer.
4. **K4 other role:** during K1–K3, process listing shows **zero** `-p zola` dedicated serves; counts unchanged for stable profile.

Then Brian may start stable; with Zola closed, gate `-Promote` (expect DIRTY exit 3 on dirty worktree). Record all timestamps.

---

## Phase 5 — Commit, merge, tag

| Step | Result |
|------|--------|
| Commit | `4acf1dd` `fix(SERVE-CLOSE): one owned serve per client; no orphan survives` (18 files) |
| Tip `-Promote` | **PASS exit 0** · `%TEMP%\zola-test-gate\20261204-095005` |
| Merge | ff `c079de3..4acf1dd` on `C:\Users\test\Dev\zola-windows` `main` |
| Merged tip `-Promote` | **PASS exit 0** · `%TEMP%\zola-test-gate\20261204-095647` |
| Tag | annotated `fix-serve-close` → `4acf1dd`; pushed |
| `main` / live | `4acf1dd` after `git pull --ff-only origin main` |

---

## Phase 6 — Promotion + closeout

**Brian:** *"Promote fix-serve-close to stable after the merge."*  
**Plugin (Brian):** *"No plugin changes expected. If Prepare shows any plugin difference, stop and ask me."*

### Leftover checks (last promotion by hand)

| Point | serve (`-p zola` isolated) | stable watcher |
|-------|----------------------------|----------------|
| At Switch | **0** | **0** |
| Before Brian starts | **0** | **0** |
| After first start | **one** logical (launcher 18832 → child 30472) | **one** logical (2 PIDs listed) |

**Record only:** these leftover checks can become a script check in `Promote-Stable.ps1` later.

### Prepare / Switch

| Item | Value |
|------|-------|
| Prepare | tag `fix-serve-close` @ `4acf1dd`; plugin compare **equal=True** (added/removed/changed empty) |
| Note | temp worktree remove hit "Filename too long"; cleaned with `\\?\` rmdir + `git worktree prune` (same as WATCH-403) |
| Switch | **SUCCESS** backup `fix-serve-close-20261204-101734`; drill databases=5 files=830 credentials=5 PASS |
| Plugins | none applied (equal) |
| Identity | `current.txt=fix-serve-close`; shortcut → `C:\Users\test\Zola\stable\fix-serve-close\Zola.Client.exe` |

### Stable check (fields)

| Step | Result |
|------|--------|
| Start 1 | **10:25:16** → `serve_job_bound launcher=18832 child=30472`; **no** `serve_orphan_replaced`; `proc=serve event=start` |
| Question | “Reply with exactly one word: hello” → **hello** |
| Close (WM_CLOSE / CloseMainWindow; cua MCP unavailable) | **10:28:30** → serves **0** by **10:28:30** (~0.5 s); **no** `release_after_wait` |
| Start 2 | **10:28:33** → fresh `event=start` + `serve_job_bound launcher=29520 child=29260`; no orphan/attach |
| Brian start (shortcut) | **10:45:23** → `serve_job_bound launcher=34692 child=30084`; **no** `serve_orphan_replaced`; `event=start` |
| Brian title-bar X | **10:49:05** phone+watcher `event=stop` (deliberate); serve/owner gone via job (no serve `event=stop`); **no** `release_after_wait`. At **10:49:14** (~9 s later): serve=0 watcher=0 phone=0 owner=0 client=0 |
| Brian start after X | **10:49:50** → `serve_job_bound launcher=34020 child=34292`; **no** `serve_orphan_replaced`; `event=start` 10:50:09 |

### Known-issue candidate (record only)

Watcher / phone / owner: assign-after-`Start`, no child re-check / no fail-closed — same launcher→interpreter race as serve had before D2. **Not fixed** (Brian approval required).

### Experience

**Brian (verbatim):** *"Close out and restart was successful. Experience was good. She responded normally."*

---

*SERVE-CLOSE complete.*
