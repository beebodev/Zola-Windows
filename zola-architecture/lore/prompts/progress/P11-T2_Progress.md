# P11-T2 — Progress

**Prompt:** v1.1 · SHA-256 `89cda0b978853c79f20e2f369eb477f0e3875ace7f8b1b976c31bab0e902fdfd` (verified 2026-12-08, matches the developer-supplied hash)
**Design:** `P11_WORLD_MODEL_DESIGN_v0.5.md` · SHA-256 `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` (verified 2026-12-08, matches; read-only, not committed by this track)
**Build plan:** `zola-architecture/lore/build-plans/PHASE11_BUILD_PLAN.md` v1.1 on `main` · Track T2
**SOP:** v3.0 · full lane · Phase 11 track T2 (third track)
**Worktree:** `C:\Users\test\Dev\zola-windows-p11-t2` · branch `p11-t2` · from `origin/main` `9534399`
**Previous track:** P11-T1 · merge `9534399` · tag `p11-t1`
**Guardrails:** G-SCOPE · G-ARCH · G-PATTERN · G-NOCHANGE · G-COMMENT · G-NOBEHAVIOR · G-NO-NEW-PATH · G-ONE-VIEW · G-NO-GUESS · G-NO-WEAKEN · G-PRIVACY · G-LIVE · G-DEV-LAUNCH · G-BASE-COMPARE · G-GUIDED · G-NO-RESTART · G-GATE · G-PUSH · G-STOP · G-CLOSEOUT · G-LORE-SCOPE · G-NO-CROSS-SCOPE

Phase 1 is recorded below. Later phases append to this file. Nothing is pushed in this commit. The live checkout is not modified by this track until the fast-forward pull after the merge.

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | This commit. Worktree `p11-t2` from `origin/main` `9534399` |
| 2 Investigate and propose | not started | |
| 3 Implement | not started | |
| 4 Review fixes | not started | |
| 5 Dev check | not started | |
| 6 Commit, merge, tag and closeout | not started | |

---

## Guardrails

- **G-SCOPE.** Code only in `hermes-plugins/zola_memory/` (claim tables, migration v5, claim engine, vocabulary and contracts, freshness, current-believed-state view, promotion, derived relationships, forget and registry, census and zero-caller, tests); `tools/test-gate/floors.json`; this progress doc. Nothing in `zola_workspace/`, `zola_phone/`, `hermes-agent`, the Windows client, the speech owner, `android-companion/`, the profile or its template, `tools/stable/`, `tools/dev/`, SOUL, lore files or architecture docs.
- **G-ARCH.** The build plan and the design are the truth. A disagreement that affects a task stops the track.
- **G-PATTERN.** Read every relevant file in full before changing it.
- **G-NOCHANGE.** Changes stay inside the files and blocks each task describes.
- **G-COMMENT.** One `# P11-T2:` rationale comment per logically distinct changed block.
- **G-NOBEHAVIOR.** Nothing Brian can notice. Same tools, descriptions, messages and guard decisions. Episodes still consolidate. Recall returns what it returned after T1. Forget removes at least everything it removed after T1. The fact store is not migrated or read by the claim engine.
- **G-NO-NEW-PATH.** No production caller of the claim engine. No `read_context`, no live-turn writer, no extra forget scopes, no stage switched on.
- **G-ONE-VIEW.** Only the current-believed-state view computes knowledge states and reads raw claim rows for meaning. Forget deletes and the registry are the exceptions.
- **G-NO-GUESS.** Source party and channel are required inputs. No attribution inference. Supersession only for a same-source update or Brian's correction. A different source is stored beside the other claim with a `disputes` link.
- **G-NO-WEAKEN.** T0 race, timing, registry, behavioural forget, census and zero-caller checks stay. T1 identity tests stay. The save-phrase rule stays. Every existing test stays. An exception list may only shrink.
- **G-PRIVACY.** Logs, tests and reports carry ids, kinds, predicates, states, reasons, counts, hashes and times. Never names, values, message text or Brian's words. Test data is invented.
- **G-LIVE.** No live database reads in this track, except the Phase 1 counts-only read of the dev store (dev stopped, copy, counts only, copy deleted).
- **G-DEV-LAUNCH.** Dev runs only through PROC1-DEV. Pre-flight evidence, then "Who is my wife?" first.
- **G-BASE-COMPARE.** An old-code comparison runs on a store at the old code's schema. Never run base plugins on a store this track has migrated.
- **G-GUIDED.** Hands-on steps one at a time.
- **G-NO-RESTART.** Stable is started and stopped only by Brian.
- **G-GATE.** Gates run in the worktree. The merge check is `-Promote`, Zola closed, exit 0, on the clean tip and on the merged commit.
- **G-PUSH.** Nothing is pushed before "proceed to commit and merge".
- **G-STOP.** Stop at the end of every phase marked STOP.
- **G-CLOSEOUT.** Commit, merge, tag and closeout begin only on "proceed to commit and merge".
- **G-LORE-SCOPE.** Lore files and architecture docs are not edited. Findings stay in this progress doc.
- **G-NO-CROSS-SCOPE.** Nuplex sandbox, the old Android repo and Ava are not read or cited.

---

## Phase 1 — Setup

### Hashes

| Item | SHA-256 | Result |
|------|---------|--------|
| Prompt v1.1 | `89cda0b978853c79f20e2f369eb477f0e3875ace7f8b1b976c31bab0e902fdfd` | match |
| Design v0.5 | `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` | match |

### Baselines (2026-12-08)

| Item | Value |
|------|-------|
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `95343995cb0b61d2476890ed3b7993cddbed52f2` · clean (`git status --porcelain` empty) · in sync with `origin/main` (0 ahead, 0 behind) |
| `origin/main` after `git fetch` | `95343995cb0b61d2476890ed3b7993cddbed52f2` · `Merge branch 'p11-t1'` |
| Expected base | `9534399` (P11-T1 merge, tag `p11-t1`) or later · actual is exactly `9534399` |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` · detached HEAD @ `345cd2b057a452236de401d3534b8502a7465e8d` · clean · tag `v2026.9.14` |
| Worktree | `C:\Users\test\Dev\zola-windows-p11-t2` · branch `p11-t2` · HEAD `95343995cb0b61d2476890ed3b7993cddbed52f2` |
| Live checkout after the worktree | Still `main` @ `9534399`, clean. No commit, merge, or branch switch there |

### Dev store (dev stopped)

No `Zola.Client` process and no process whose command line named `zola-dev`, `ZolaClient-dev`, or `Zola.Client`. Counts from a copy of `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev\zola_memory\zola_memory.db` (wal and shm copied with it). The copy was deleted (`SCRATCH_EXISTS False`).

| Item | Value |
|------|-------|
| Schema | 3 |
| Entity rows | 0 |

Expected after T1's restore: schema 3 and empty. Matches. Schema 3 has an `entities` table and does not have T1's identity tables; the two anchors appear only after migration v4. This read did not migrate the file.

---

## Brian's decisions

None yet.

## Claude's reviews

None yet.

## Discrepancies and flags

None yet.

## Known-issue candidates

None yet.

## Carried items

| Item | Owner |
|------|-------|
| Forget over-deletion (notebook text used as search terms) | T5 |
| Partial-name recall weakness | T3 |
| `read_context`, assembler, "which X?" | T3 |
| Attribution by channel, live-turn saving, save cap, undo tool | T4 |
| Fact and notebook import into claims | T6 |
| Switching a stage on; removing the save-phrase rule | T7 |
| Forget one of two same-name people by identifier, in production | T3/T5 |
