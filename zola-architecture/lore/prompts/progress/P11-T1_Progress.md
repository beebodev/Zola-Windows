# P11-T1 — Progress

**Prompt:** v1.1 · SHA-256 `78b1bd343fa517f896db2a3c4b5ce2d55ea6ecc2fb4344438b4639c6350143aa` (verified 2026-12-07, matches the developer-supplied hash)
**Design:** `P11_WORLD_MODEL_DESIGN_v0.5.md` · SHA-256 `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` (verified 2026-12-07, matches; read-only, not committed by this track)
**Build plan:** `zola-architecture/lore/build-plans/PHASE11_BUILD_PLAN.md` v1.1 on `main` · Track T1
**SOP:** v3.0 · full lane · Phase 11 track T1 (second track)
**Worktree:** `C:\Users\test\Dev\zola-windows-p11-t1` · branch `p11-t1` · from `origin/main` `3a8503e`
**Previous track:** P11-T0 · merge `3a8503e` · tag `p11-t0`
**Guardrails:** G-SCOPE · G-NOBEHAVIOR · G-NO-NEW-PATH · G-NO-WEAKEN · G-NO-GUESS · G-PRIVACY · G-LIVE · G-DEV-LAUNCH · G-BASE-COMPARE · G-GUIDED · G-NO-RESTART · G-GATE · G-PUSH · G-STOP · G-ARCH

Phase 1 is done. Nothing is pushed. The live checkout was not modified.

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | This commit. Worktree `p11-t1` from `origin/main` `3a8503e` |
| 2 Investigate and propose | not started | STOP; Brian decides |
| 3 Implement | not started | |
| 4 Review fixes | not started | |
| 5 Dev check | not started | |
| 6 Commit, merge, tag and closeout | not started | Only on "proceed to commit and merge" |

---

## Guardrails

- **G-SCOPE.** Code only in `hermes-plugins/zola_memory/` (identity tables, migration v4, identity writer, consolidator change, forget and registry updates, tests); `hermes-plugins/zola_workspace/` only for calling the identity writer where the approved design says (sender resolution), `forget_subject` changes the design requires, registry routing, and tests; `tools/test-gate/floors.json`; this progress doc. Nothing in `hermes-agent`, the Windows client, the speech owner, `android-companion/`, `zola_phone` code, the profile or its template, `tools/stable/`, `tools/dev/`, SOUL, lore files or architecture docs.
- **G-NOBEHAVIOR.** No change Brian can notice. Same tools, tool descriptions and messages; same guard decisions; episodes still consolidate; past-conversation recall about people and things returns what it returned before; forget removes at least everything it removed before. New log events are allowed; existing events keep their names and fields.
- **G-NO-NEW-PATH.** No claims (T2), no memory interface or assembler (T3), no "which Micah?" question (T3/T7). T1 provides the candidate state and the confirm call only. No stage switched on.
- **G-NO-WEAKEN.** T0 race tests, timing lines, registry, behavioural forget test, census and zero-caller checks, the save-phrase rule and every existing test stay as they are or get stricter. An exception list may only shrink (the T1 entity exception is removed by this track).
- **G-NO-GUESS (DQ-2).** No code path links or merges by bare name, fuzzy match or a model-proposed id. A model may propose; only the identity writer decides, by the DQ-2 rules.
- **G-PRIVACY.** Logs, tests and reports carry ids, kinds, link types, states, counts, hashes and times. Never names, numbers, addresses, message text or Brian's words. Test data is invented. Number and email identifiers are stored as hashes, as `contact_index` does today.
- **G-LIVE.** No live database reads, except the counts-only snapshot (Phase 2 item 7) and the migration rehearsal (Phase 3 step 2b). Each needs Brian present and stable closed, runs on a copy, reports counts only, and deletes the copy.
- **G-DEV-LAUNCH.** Dev runs only through PROC1-DEV. Before handing dev to Brian, show the pre-flight evidence and have him ask "Who is my wife?" first.
- **G-BASE-COMPARE.** An old-code comparison runs on a store at the old code's schema. Never run base plugins on a store this track has migrated.
- **G-GUIDED.** Every hands-on step is queued one at a time. Wait; check the logs; record the result; tell him the result in one line; then queue the next.
- **G-NO-RESTART.** Stable is started and stopped only by Brian.
- **G-GATE.** Gates run in the worktree. Each report records the commit and dirty state. The merge check is `-Promote`, Zola closed, exit 0, on the clean tip and on the merged commit.
- **G-PUSH.** Nothing is pushed before "proceed to commit and merge".
- **G-STOP.** Stop at the end of every phase marked STOP.
- **G-ARCH.** A new decision point, or a disagreement between the design and the code, stops the track.

---

## Phase 1 — Setup

### Hashes

| Item | SHA-256 | Result |
|------|---------|--------|
| Prompt v1.1 | `78b1bd343fa517f896db2a3c4b5ce2d55ea6ecc2fb4344438b4639c6350143aa` | match |
| Design v0.5 | `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` | match |

### Baselines (2026-12-07)

| Item | Value |
|------|-------|
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `3a8503e55b8eee94ce5c8e13543a996d64b50ff7` · clean (`git status --porcelain` empty) · in sync with `origin/main` (0 ahead, 0 behind) |
| `origin/main` after `git fetch` | `3a8503e55b8eee94ce5c8e13543a996d64b50ff7` · `Merge branch 'p11-t0'` |
| Expected base | `3a8503e` (P11-T0 merge, tag `p11-t0`) or later · actual is exactly `3a8503e` |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` · detached HEAD @ `345cd2b057a452236de401d3534b8502a7465e8d` · clean · tag `v2026.9.14` |
| `zola-windows-p11-t0` | Still present at `C:\Users\test\Dev\zola-windows-p11-t0` (last write 2026-12-07 14:42). Not a git repository. Not used |
| Worktree | `C:\Users\test\Dev\zola-windows-p11-t1` · branch `p11-t1` · HEAD `3a8503e55b8eee94ce5c8e13543a996d64b50ff7` |
| Live checkout after the worktree | Still `main` @ `3a8503e`, clean. No commit, merge, or branch switch there |

T0 decisions that bind this track (from `P11-T0_Progress.md`, "Brian's decisions", 2026-12-05): `org` and `other` stay accepted on today's `entities` table only and are not renamed in T0; T1 decides the legacy mapping when it imports entities. The cold first orphan-entity `DELETE` is a T1 finding, not a T0 fix.
