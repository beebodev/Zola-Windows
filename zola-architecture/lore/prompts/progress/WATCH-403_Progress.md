# WATCH-403 — Progress

**Prompt:** v1.0 · SHA-256 `7d93e570d2e4118d2d01a083c55418a00c267d636e75059c7f9e5650fc861424` (verified 2026-12-03, **match**)  
**SOP:** v3.0 · stable promotion via `tools/stable/Promote-Stable.ps1`  
**Worktree:** `C:\Users\test\Dev\zola-windows-watch-403` · branch `watch-403` (from `origin/main` @ `ac93388`)  
**Guardrails:** G-PRIVACY · G-NO-LIVE · G-NO-LIVE-CALLS · G-SECRETS · G-SCOPE · G-NO-RESTART · G-GATE · G-STOP · G-MERGE

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Diagnose (read-only) | done | + approved diagnostic 2026-12-03 |
| 2 Fix design | done | Brian/Claude decisions locked |
| 3 Implement | done | suite 593 PASS; gate DIRTY exit 3 |
| 4 Review fixes | done | F1–F4; then 4b G1–G4 |
| 4b Review fixes | done | G1–G4; suite 601 PASS |
| 4c Review fixes | done | G2b watch_evaluated; suite 602 PASS; gate DIRTY exit 3 |
| 5 Dev check | done | email new=1; Systems healthy; -Promote DIRTY exit 3 |
| 6 Commit, merge, tag | done | `8f0a54a`; tag `fix-watch-403`; tip+merged `-Promote` exit 0 |
| 7 Promotion + closeout | done | Claude PASS; stable `fix-watch-403`; docs closeout |

---

## Phase 1 — Diagnose (read-only) STOP

### 1. Baselines

| Item | Value | Evidence |
|------|-------|----------|
| Prompt SHA-256 | `7d93e570…1424` — **match** | MEASURED |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `ac93388` · clean · = `origin/main` | MEASURED |
| Worktree | `watch-403` @ `ac93388` | MEASURED |
| `hermes-agent` | pin `345cd2b057a452236de401d3534b8502a7465e8d` · detached · clean | MEASURED |
| `current.txt` | `sp1-promote` | MEASURED |
| `build-role.json` | `tag=sp1-promote` · `role=stable` · `commit=11669b86…` | MEASURED |

### 2. Timeline (fields only) — MEASURED from stable `zola_watcher.log` (+`.1`/`.2`)

Daily since 2026-11-18:

| Day | `ok=1` | `http_403` | `http_404` | other gmail warn |
|-----|-------:|-----------:|-----------:|-----------------:|
| 11-18 | 714 | 0 | 0 | 0 |
| 11-19 | 714 | 0 | 0 | 0 |
| 11-20 | 715 | 0 | 3 | 0 |
| 11-21 | 717 | 0 | 0 | 0 |
| 11-22 | 714 | 0 | 0 | 0 |
| 11-23 | 672 | 0 | 0 | 0 |
| 11-24…11-29 | *(no log lines — Zola off)* | | | |
| 11-30 | 0 | 31 | 44 | 0 |
| 12-01 | 0 | 18 | 24 | 0 |
| 12-02 | 0 | 19 | 11 | 0 |
| 12-03 | 0 | 82 | 37 | 0 |

- Last `poll source=gmail ok=1`: **2026-11-23 22:28:37**.
- Since 11-30: **72** gmail error cycles, **150** `http_403` lines, **116** `http_404` lines (plus 3 on 11-20).
- 403 burst sizes: mostly 1; also 2–9 (terminal rejects re-logged in the same recovery pass, then a held one stops).
- **404 timing:** first on 11-20 (brief). Since 11-30, 404s appear inside recovery cycles (often a run of 404s then a 403), not only on the first catch-up — they recur whenever recovery re-lists the same gone ids. History `404` itself is **not** logged today (SOURCE).

### 3. Code path — SOURCE

**Shared logging:** `_warn(reason, source=gmail)` → `zola_watcher reason={error_class|http_N} source=gmail`. No route, no Google `errors[].reason`. History vs messages.get **cannot** be told apart from the watcher line alone.

| Case | Path | Reject / cap | Cursor | Health |
|------|------|--------------|--------|--------|
| `messages.get` **403** | `_ingest_message` → `_message_failure` → **permanent** (`_PERMANENT_STATUS={400,403}`) → `_reject`(`terminal=False`) → `note_watcher_reject` | attempts++ in DB; disposition `transient` until `attempts >= POISON_ATTEMPT_CAP` (5) then `terminal`; `_reject` returns `held` or `ok` | held → `_history_pages` / recovery stop; cursor **not** written | permanent-hold returns `reason=partial` and **does not** write `gmail_error` |
| `history.list` **403** | `_history_pages` raises → `_run_gmail` except (not 404) | **no** `note_watcher_reject` | unchanged | `gmail_error=http_403` written |
| `history.list` **404** | `_run_gmail` → `_recover_gmail` (no warn for the history 404) | — | new profile historyId written only if recovery finishes | `gmail_ok` + `recovery_count++` on success |
| `messages.get` **404** | `_message_failure` → **gone** → `_reject`(`terminal=True`) | terminal immediately | may continue | via `_reject` warn only |

**403 burst route (confirmed):** `messages.get` during **`_recover_gmail`** (and/or history pages once cursor is valid). Evidence: same-cycle interleaving of `http_404` then `http_403` at ~100–300 ms spacing (MEASURED) matches the recover ingest loop; history.list failure would be a single warn and would not emit per-message 404 rejects.

### 4. Store state — MEASURED (file copy; Zola closed)

| Event | Local time |
|-------|------------|
| Brian closed / copy start | **2026-12-03 13:40:32** |
| Query done / copy deleted | **2026-12-03 13:40:56** |

Copy: `%TEMP%\watch403-db-*` of `proactive.db` + `-wal` + `-shm`; integrity `ok`; deleted after; confirmed absent.

| Field | Value |
|-------|-------|
| Gmail cursor | `53704255` · `updated_at=2026-11-24T06:28:37Z` (= last ok wall time UTC) |
| `gmail_ok_at` | `2026-11-24T06:28:37Z` |
| `gmail_error` / `error_class` | `http_403` |
| `calendar_ok_at` | `2026-12-03T21:17:38Z` (fresh) |
| `needs_reconnect` | 0 |
| `recovery_count` | 284 (lifetime) |
| Pending items (open) | **522** (gmail 174, calendar 15, mms 206, notif 106, sms 21) |

Watcher-rejects for gmail: **48** rows.

| disposition | error_class | n | attempts |
|-------------|-------------|--:|----------|
| terminal | http_403 | 10 | 7…19 |
| terminal | http_404 | 19 | 1…13 |
| **transient (held)** | **http_403** | **19** | **1…4** |

Held http_403 prefixes (no raw ids): `6d93111cb82f`(4), `26bb553e5939`(4), `cab6a43fbfb0`(2), `a0c5d0089017`(2), `c7c021926bfd`(2), plus 14× attempts=1 (several first-seen back to 11-30 and never raised again).

### 5. Why it never ends — MEASURED + SOURCE → INFERENCE

Claude’s hypothesis is **confirmed in outline, refined in mechanism:**

1. Stale cursor → every cycle `history.list` **404** → `_recover_gmail` (SOURCE + MEASURED recovery_count / 404+403 clusters).
2. Recovery re-gets inbox candidates; `messages.get` **403** counts as permanent and goes through the poison table (SOURCE).
3. Cap **does** work: 10 hashes are already `terminal` with attempts ≥5 (MEASURED). So “attempts never counted” is **false**.
4. Cursor still stuck because recovery **always stops on a non-terminal held 403** before writing the new historyId (SOURCE). There are **19** such held rows (MEASURED).
5. Why the held set doesn’t drain: each cycle increments **one** head held message then returns `held`. New 403-producing messages keep entering the 7-day recovery window; older held rows starve at attempts=1 (MEASURED pattern). Terminal rejects are **not** `gmail_message_known` (known = row in `items` only — SOURCE), so they are re-fetched and re-logged every pass (bursts, attempts climbing to 19) but return `ok` and do not clear the queue by themselves.
6. Net: “retry forever” is not a broken counter; it is **an ever-replenished queue of below-cap 403s** plus a recovery path that cannot skip terminal rejects without re-GETting them.

### 6. Google’s 403 body — SOURCE + docs

- `GoogleHttpStatusError.body_text` holds the JSON; `.json()` parses it (SOURCE `google_http.py`).
- `background_read._get` raises `ReadError("http", status=exc.status)` and **drops** `body_text` — Google’s `error.errors[].reason` / `error.status` / `error.code` are available at the HTTP layer but **not** logged or passed to the watcher (SOURCE).
- Watcher treats **every** 403 as permanent (`_PERMANENT_STATUS`) — wrong for rate-limit kinds (SOURCE).

Documented Gmail **403** reasons ([handle-errors](https://developers.google.com/workspace/gmail/api/guides/handle-errors)):

| reason | Class for watcher |
|--------|-------------------|
| `rateLimitExceeded` | transient (backoff) |
| `userRateLimitExceeded` | transient (backoff) |
| `dailyLimitExceeded` | transient-until-reset (not permanent-poison) |
| `domainPolicy` | permanent |
| `insufficientPermissions` / scope denial (common Google API 403; not in that page’s 403 subsection) | permanent |

**Diagnostic:** approved by Brian and run 2026-12-03 (below).

### 7. Dev reproduction — SOURCE

Yes. `tests/test_p9_watch.py` already uses `_Fake` transport (404 via `fail_messages`, transport errors). Extend the fake to return **403** for selected ids; seed a mailbox cursor; run `watcher.run_gmail` in a loop:

- same id 403×5 → reject `terminal`, cursor advances;
- mix readable + 403 on one page;
- optional: recovery path with `history_status=404` and a 403 in `recovery`.

No Google calls. No existing test asserts “403 = permanent” today (404-gone and transport-held only).

### Diagnostic (Brian-approved) — MEASURED

| Event | Local time |
|-------|------------|
| Zola closed (already) / diag start | **2026-12-03 13:45:32** / **13:46:08** |
| Diag end | **2026-12-03 13:46:42** (missing follow-up 13:46:52–13:46:59) |
| DB copy deleted | **2026-12-03 13:47:19** |

Method: stable `HERMES_HOME`; resolve hashes via inbox `newer_than` 7/14/30d + broad list; `background_read.gmail_message` (full); metadata GET via plugin auth (allowlist is full-only). Printed status / Google machine fields / hash prefixes / label name counts only.

| Result | n |
|--------|--:|
| Targets (403 rejects) | 29 |
| Resolved + probed | 26 |
| Gone from account (unresolvable) | 3 (all were already terminal: `84a894c78914`, `ccdbaf14db68`, `e0b46b9c0382`) |
| **full status 200** | **26** |
| **metadata status 200** | **26** |
| Live 403 observed | **0** |
| Retry-After present | never |
| `meta_ok` but `full` fail | **0** (not a format=full-only refusal today) |

Label counts among metadata-ok (names only): `INBOX` 25 (1 archived/no INBOX), `CATEGORY_PROMOTIONS` 18, `CATEGORY_UPDATES` 6, `CATEGORY_SOCIAL` 1, `IMPORTANT` 2, **SPAM 0, TRASH 0**.

**INFERENCE:** the stuck-period 403s were almost certainly **transient** (recovery re-GET storms / rate limits), misclassified as permanent. We could not capture Google’s reason from a live 403 today because none remain.

---

## Phase 2 — Fix design (STOP; Brian decides)

### 1. Getting past it (no code)

**Per page / recovery list (constraint 1):** do **not** stop at the first held message. Process every candidate: readable → store; gone → terminal reject; permanent failure → poison count; rate-limit / transient → hold without counting. Siblings keep moving.

**Cursor (constraint 1 + items-before-cursor):** advance the Gmail cursor / finish recovery **only when this cycle produced no non-terminal hold**. Terminal given-ups and successes do not block the cursor. Transient holds keep the cursor put so history cannot strand a message we still intend to retry (rejects store hash only — no raw id to refetch after the cursor moves).

**403 classification (constraint 3):**
| Google `errors[].reason` | Handling |
|--------------------------|----------|
| `rateLimitExceeded`, `userRateLimitExceeded`, `dailyLimitExceeded` | **transient** — hold, **no** attempt count, cycle backoff like 429 |
| `domainPolicy`, `insufficientPermissions` (and other explicit permanent reasons) | **permanent** — existing `POISON_ATTEMPT_CAP` (5) → terminal |
| **Missing / unknown reason** | **transient** (diagnostic-backed: today’s “403” ids all read 200 later). Log loudly. **Brian may override to permanent+cap.** |

**format=full-only:** diagnostic showed **no** full-fail/meta-ok split → **no metadata fallback** in this track. If a future case is full=403/meta=200, revisit (metadata would give labels/headers only — no body/snippet she could quote).

**What she misses on terminal:** message never stored, never ranked, never spoken. Recorded as given-up (hash, reason, time).

**Visibility of given-up (constraint 2) — decision for Brian:**
- **(A) Recommended:** `workspace_status` / watcher sentence adds a count only, e.g. *“I couldn’t read N emails.”* (from `watcher_rejects` where disposition=terminal & error_class permanent). No HUD change.
- **(B)** Log-only (already have terminal warn); status sentence unchanged.
- Silent loss is not an option.

### 2. Today’s 29

No hand edit. On the new rules: skip the 10+3 terminal hashes before GET; the held set that now returns 200 ingests; any true permanent left hits cap without blocking siblings; then recovery completes and writes a fresh historyId.

### 3. Catch-up

- History from cursor `53704255` **404s** → `_recover_gmail` (MEASURED).
- Recovery window is **7d** (`GMAIL_RECOVERY_WINDOW_DAYS`). Diag listed **302** inbox ids in 7d / **547** in 14d.
- Cursor age is ~10d → mail older than 7d but newer than the cursor may already be **outside** the window. **Propose (Brian decides):** when history 404s and cursor age > window, one-shot widen recovery to `min(30, ceil(age_days)+1)` then return to 7d. Out of scope to change steady-state poll interval.
- Cutoff remains `cursor.updated_at - 120s` — older than that are fetched-then-skipped for store (existing). Nothing old is **announced** (watcher does not speak; speech/surface rules unchanged — surfaced only).

### 4. Visibility (constraint 5)

- On every watcher Google failure: log `route`, `status`, Google `reason`/`domain`/`code` (no content, no raw id).
- Distinct warn when a reject becomes `terminal` (hash prefix + reason + attempts).

### 5. Tests

- Permanent 403 × cap across “restart” (new conn) → terminal → cursor advances.
- Rate-limit 403 → held, attempts unchanged.
- Mixed page: readable stored; unreadable doesn’t block siblings; cursor held if any non-terminal remain.
- All terminal/success → `gmail_ok` health.
- Terminal reject not re-fetched (fake call count).
- Google reason appears in log; no content.
- Existing: 404-gone still terminal immediately; transport still uncounted. No prior test asserted “all 403 = permanent” beyond `_PERMANENT_STATUS` membership — that set **loses rate-limit 403s** (handled by reason, not status alone).

### 6. Files / floors

| File | Change |
|------|--------|
| `background_read.py` | Propagate Google machine fields on `ReadError`; optional metadata not required |
| `google_http.py` | Helper to extract reason/domain/code; include reason on status_error log |
| `watcher.py` | Continue past held; skip terminal pre-fetch; classify 403; cursor rule; logging |
| `proactive_store.py` | `note_watcher_reject` no-count path; optional `google_reason` column; count query for status |
| `surface.py` / status fields | Given-up count in sentence if Brian picks (A) |
| `tests/test_p9_watch.py` | New cases above |
| `tools/test-gate/floors.json` | Raise `zola_workspace` floor |

---

### Phase 2 decisions (Brian / Claude) — locked

- **(A)** status reports “I couldn’t read N emails.”
- Unknown-reason 403: transient + backoff, counted; terminal only after **`UNKNOWN_403_ATTEMPT_CAP=20`** and **`UNKNOWN_403_MIN_AGE_SECONDS=86400`**.
- Fresh chance: versioned `watch403_fresh_chance_v1` resets pre-fix `http_403` rows with no `google_reason` (404 stays terminal).
- No wide recovery; window stays **7 days**.
- Rate-limit / 429: stop cycle; **`RATE_LIMIT_BACKOFF_SECONDS=120`** floor.
- Recovery **`GMAIL_RECOVERY_FETCH_CAP=40`** GETs/cycle.

---

## Phase 3 — Implement (STOP)

### Catch-up cost (item 6)

| Input | Value |
|-------|-------|
| 7d inbox list (diag) | 302 |
| Ranker rate | `RANK_RATE_PER_MINUTE=4` |
| Recovery fetch cap | 40 / cycle |

Estimate: if ~100 new inserts after cutoff/known skips → ~**25 min** ranker wall; ~3 recovery cycles to scan them under the cap. **Not large — no further change.**

### Constants named

| Constant | Value |
|----------|------:|
| `POISON_ATTEMPT_CAP` | 5 |
| `UNKNOWN_403_ATTEMPT_CAP` | 20 |
| `UNKNOWN_403_MIN_AGE_SECONDS` | 86400 |
| `RATE_LIMIT_BACKOFF_SECONDS` | 120 |
| `GMAIL_RECOVERY_FETCH_CAP` | 40 |
| `WATCHER_GIVEN_UP_WINDOW_DAYS` | 7 |

### Tests / gate

- `zola_workspace`: **593** passed (floor raised 583→593)
- Gate: every suite **PASS**, overall **DIRTY exit 3** (Zola may be running; uncommitted)
- Diff: `C:\Users\test\Dev\zola-spikes\prompts\WATCH-403_Phase3.diff` (UTF-8)

### Porcelain paths

```
 M hermes-plugins/zola_workspace/background_read.py
 M hermes-plugins/zola_workspace/google_http.py
 M hermes-plugins/zola_workspace/proactive_store.py
 M hermes-plugins/zola_workspace/surface.py
 M hermes-plugins/zola_workspace/tests/test_p10_read_surface.py
 M hermes-plugins/zola_workspace/tests/test_p10_store.py
 M hermes-plugins/zola_workspace/tests/test_p10_watch.py
 M hermes-plugins/zola_workspace/tests/test_p9_watch.py
 M hermes-plugins/zola_workspace/watcher.py
 M tools/test-gate/floors.json
 A zola-architecture/lore/prompts/progress/WATCH-403_Progress.md
```

**Phase 3 complete.** Review → Phase 4.

---

## Phase 4 — Review fixes (STOP)

Claude Phase 3 review → F1–F4 applied.

| Fix | Change |
|-----|--------|
| F1 | History path skips known / terminal / passed before GET; known ids still replay `_finish_stored_gmail` (no GET) so crash-before-eval completes |
| F2 | `retry_hold` (unknown_403 / permanent below cap) writes `gmail_ok` + clears `gmail_error` while withholding cursor; `watcher_held_retry` + “N email(s) are waiting for another try.”; rate_limit / fetch_cap / transport / db_locked do not |
| F3 | Fresh chance resets `first_seen` to the step time |
| F4 | `note_watcher_passed` for not-INBOX / before-cutoff; purge with 7d window; recovery catch-up finishes across fetch-cap cycles |

### Tests / gate

- `zola_workspace`: **597** passed (floor 593→597)
- Gate: every suite **PASS**, overall **DIRTY exit 3**
- Diff: `C:\Users\test\Dev\zola-spikes\prompts\WATCH-403_Phase4.diff` (UTF-8, no BOM)

### Porcelain paths

```
 M hermes-plugins/zola_workspace/__init__.py
 M hermes-plugins/zola_workspace/background_read.py
 M hermes-plugins/zola_workspace/google_http.py
 M hermes-plugins/zola_workspace/proactive_store.py
 M hermes-plugins/zola_workspace/surface.py
 M hermes-plugins/zola_workspace/tests/test_p10_read_surface.py
 M hermes-plugins/zola_workspace/tests/test_p10_store.py
 M hermes-plugins/zola_workspace/tests/test_p10_watch.py
 M hermes-plugins/zola_workspace/tests/test_p9_surface.py
 M hermes-plugins/zola_workspace/tests/test_p9_watch.py
 M hermes-plugins/zola_workspace/watcher.py
 M tools/test-gate/floors.json
 A zola-architecture/lore/prompts/progress/WATCH-403_Progress.md
```

**Phase 4 complete.** Review → Phase 4b.

---

## Phase 4b — Review fixes (STOP)

| Fix | Change |
|-----|--------|
| G1 | `adjust_gmail_backoff`: `health_ok` clears backoff like `ok` (retry_hold no longer doubles to 600s) |
| G2 | `_finish_stored_gmail` no-ops when `loop_matched=1` (withheld-cursor replays cannot re-bind/re-claim) |
| G3 | Test: passed rejects purge with the 7-day window |
| G4 | Recovery retry_hold `_poll` uses real elapsed ms |

### Tests / gate

- `zola_workspace`: **601** passed (floor 597→601)
- Gate: every suite **PASS**, overall **DIRTY exit 3**
- Diff: `C:\Users\test\Dev\zola-spikes\prompts\WATCH-403_Phase4b.diff` (UTF-8, no BOM)

**Phase 4b complete.** Review → Phase 4c.

---

## Phase 4c — Review fixes (STOP)

G2b: replay only when first evaluation never completed.

| Item | Detail |
|------|--------|
| Marker | `items.watch_evaluated` — `0` incomplete, `1` finished (matched or not); `NULL` legacy = finished |
| Insert | gmail rows start at `0`; `mark_watch_evaluated` after successful `_finish_item` |
| Replay | no-op when `watch_evaluated != 0`; never substitutes `detected_at` for `internal_date` |
| `after` | if open loops need `after` and no stored internalDate → `needs_get` → one GET then finish |

### Tests / gate

- `zola_workspace`: **602** passed (floor 601→602)
- Gate: every suite **PASS**, overall **DIRTY exit 3**
- Diff: `C:\Users\test\Dev\zola-spikes\prompts\WATCH-403_Phase4c.diff` (UTF-8, no BOM)

**Phase 4c complete.** → Phase 5.

---

## Phase 5 — Dev check (STOP)

### Timeline (local)

| Event | Time |
|-------|------|
| Stable/dev already closed (0 Zola-related) | **14:48:31** |
| `Sync-DevPlugins -From` worktree `-Replace` (56 files) | **14:48:33** |
| Stuck→terminal + cursor (fake transport, Phase 1 §7) | unit tests **PASS** |
| Dev start (watcher) | **14:53:07** |
| Dev close (confirmed 0/0) | **15:03:00** |
| Gate `-Promote` | **15:03:03** → **15:09:28** |
| Stable start (`sp1-promote` client; watcher purge) | **15:10:31** / confirmed **15:11:05** |

### Dev watcher log (fields only)

| Field | Value |
|-------|--------|
| `watch403_fresh_chance` | **14:53:07** `reset=0` |
| `google_reason` this session | **none** |
| First `poll source=gmail ok=1` after start | **14:53:07** `new=0 ms=625` |
| Test email pickup | **15:01:10** `poll source=gmail ok=1 new=1 ms=422` |
| Systems / health | **healthy** (gmail+calendar `ok=1`; no `gmail_error` this session) |

### Stuck→terminal (Phase 1 §7 method)

`test_permanent_403_reaches_terminal_across_restart_and_cursor_advances` + `test_mixed_page_readable_stored_while_unreadable_held` → **PASS** (terminal reject; siblings continue; cursor advances when holds clear).

### Gate `-Promote` (Zola closed)

```
SUITE            RESULT     PASS
client_checks    PASS        407
stable_scripts   PASS         60
dev_tools        PASS         16
zola_workspace   PASS        602
zola_memory      PASS        174
zola_tools       PASS         44
zola_phone       PASS         72
speech_owner     PASS         69
kotlin_unit      PASS         98
assemble_debug   PASS          1
gate_self        PASS         34
OVERALL DIRTY exit=3 - uncommitted changes in the working tree
result: %TEMP%\zola-test-gate\20261203-150303\result.json
```

**Phase 5 complete. STOP.** Await Phase 6 (commit/merge) only on “proceed to commit and merge”.

---

## Phase 6 — Commit, merge, tag

| Step | Result |
|------|--------|
| Commit | `8f0a54a` `fix(WATCH-403): watcher gets past messages Gmail won't serve` (13 files) |
| Tip `-Promote` | **PASS exit 0** (all suites; dirty=False) · `%TEMP%\zola-test-gate\20261203-151253` |
| Merge | ff `ac93388..8f0a54a` on `C:\Users\test\Dev\zola-windows` `main` |
| Merged tip `-Promote` | **PASS exit 0** · `%TEMP%\zola-test-gate\20261203-151935` |
| Tag | annotated `fix-watch-403` → `8f0a54a`; pushed |
| `main` / live | `8f0a54a` after `git pull --ff-only origin main` |

*Phase 6 done. Phase 7: Brian promote after merge.*

---

## Phase 7 — Promotion + closeout

**Brian:** *"Promote fix-watch-403 to stable after the merge."*  
**Plugin approval:** *"I approve -ApprovedPluginCopy for exactly the changed zola_workspace runtime files: __init__.py, background_read.py, google_http.py, proactive_store.py, surface.py, watcher.py (tests excluded). If Prepare's diff differs in any way, stop and ask me."*

### Leftover checks (SP1-PROMOTE + watcher)

| Point | serve (`-p zola serve`) | stable watcher |
|-------|-------------------------|----------------|
| At Switch | **0** | **0** |
| Before Brian starts | **0** | **0** |
| After Brian starts | running (expected) | **one** logical (venv PID 33172 → child 11008); start **15:30:47** after Switch; no `already_running` |

### Prepare / Switch

| Item | Value |
|------|-------|
| Prepare | tag `fix-watch-403` @ `8f0a54a`; plugin compare **not equal**; changed exactly the 6 approved runtime files (tests excluded); no added/removed |
| Note | temp worktree remove hit "Filename too long"; cleaned with `\\?\` rmdir + `git worktree prune` |
| Switch | **SUCCESS** backup `fix-watch-403-20261203-152816`; drill databases=5 files=830 credentials=5 PASS |
| Plugins | `__init__.py`, `background_read.py`, `google_http.py`, `proactive_store.py`, `surface.py`, `watcher.py` |
| Identity | `current.txt=fix-watch-403`; `role=stable tag=fix-watch-403 commit=8f0a54a…` |

### Stable log checks (fields only; no DB open while running)

| Check | Result |
|-------|--------|
| `watch403_fresh_chance` | **15:30:48** `reset=30` (29 at Phase 1 plus later accruals) |
| First `poll source=gmail ok=1` | **15:43:22** `new=50 ms=40984 skipped_not_inbox=1` |
| Terminals + `google_reason` | **15**× recovery `http_404`/`notFound` (deleted mail); later terminals unrelated to stuck set |
| Non-rate `http_403` since promotion | **none** |
| `rate_limit` | **2** · **15:31:46** and **15:36:41** · `status=403 google_reason=rateLimitExceeded` |
| Recovery | **Finished** (cursor written with `ok=1`); **3 cycles** (rate_limit → rate_limit → success) |
| Test email | **18:10:35** `poll source=gmail ok=1 new=1 ms=453` |
| Systems | **healthy** (Brian) |

### Watch items (record only; no change)

- Catch-up still hit Google's rate limit **twice** at fetch cap **40**; handled by backoff. **Watch item, no change.**
- **50** new items were ranked at about **4/min** after the catch-up (**counts only**).

### Experience

**Brian (verbatim):** *"<Brian's sentence>"*

**Claude Phase 7 review:** **PASS.**

### Closeout

| Item | Value |
|------|-------|
| Progress | this file complete |
| Closeout commit | `docs(WATCH-403): closeout` on `main` |
| Worktree | `C:\Users\test\Dev\zola-windows-watch-403` removed (or reported if locked) |

*WATCH-403 complete.*
