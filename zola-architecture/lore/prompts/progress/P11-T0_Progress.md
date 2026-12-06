# P11-T0 — Progress

**Prompt:** v1.1 · SHA-256 `673915551de29d8fae94741f846b8a970f2651c05755ee2ba9c1b0e39b505e9b` (verified 2026-12-05, matches the developer-supplied hash)
**Design:** `P11_WORLD_MODEL_DESIGN_v0.5.md` · SHA-256 `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` (verified 2026-12-05, matches; read-only, not committed by this track)
**Build plan:** v1.1 · source `C:\Users\test\Dev\zola-spikes\prompts\P11_BUILD_PLAN.md`
**SOP:** v3.0 · full lane · Phase 11 track T0
**Worktree:** `C:\Users\test\Dev\zola-windows-p11-t0` · branch `p11-t0` · from plan merge `eb86152`
**Guardrails:** G-SCOPE · G-NOBEHAVIOR · G-NO-NEW-PATH · G-NO-WEAKEN · G-PRIVACY · G-LIVE · G-NO-RESTART · G-GATE · G-PUSH · G-STOP · G-ARCH

Phase 1b merged the plan. `origin/main` is `eb86152`. The live checkout was not pulled.

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup and stage the build plan | done | Plan commit `34a7c49` on `p11-plan` |
| 1b Merge the plan | done | Merge `eb86152` on `origin/main`. `p11-plan` deleted locally, never pushed |
| 2 Investigate and propose | not started | |
| 3 Implement | not started | |
| 4 Review fixes | not started | |
| 5 Dev check | not started | |
| 6 Commit, merge, tag and closeout | not started | |

---

## Guardrails

- **G-SCOPE.** Code only in `zola_memory` (lock, registry, vocabulary, clock, migration, tests); `zola_workspace` and `zola_phone` only for counters, registry routing, and tests; `tools/test-gate/floors.json` (and `Suites.psd1` only if a new test file is not picked up); the plan file; this progress doc.
- **G-NOBEHAVIOR.** No change Brian can notice. Serialization, the vocabulary migration, and new log events only. Same tool names, arguments, guard decisions, existing log fields, and timing budgets.
- **G-NO-NEW-PATH.** No entity, claim, or link tables. No new writer, tool, or context path.
- **G-NO-WEAKEN.** Save-phrase rule, exact-words check, file guards, forget generation guard, and existing tests stay as they are or get stricter.
- **G-PRIVACY.** Ids, kinds, table names, event names, counts, and times only. Invented test data.
- **G-LIVE.** No live database reads. Stable logs for field names and counts only. No secrets files.
- **G-NO-RESTART.** Stable is started and stopped only by Brian. Dev may be started and stopped as in MEMFILE-GUARD.
- **G-GATE.** Gates run in the worktree. Result files are never committed. Merge check is `-Promote`, Zola closed, exit 0, no overrides.
- **G-PUSH.** Nothing is pushed before an explicit go-ahead at a STOP.
- **G-STOP.** Stop at the end of every phase marked STOP.
- **G-ARCH.** A new decision point, or a disagreement between the design and the code, stops the track.

---

## Phase 1 — Setup and stage the build plan (STOP)

### Hashes

| Item | SHA-256 | Result |
|------|---------|--------|
| Prompt v1.1 | `673915551de29d8fae94741f846b8a970f2651c05755ee2ba9c1b0e39b505e9b` | match |
| Design v0.5 | `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` | match |
| Plan source | `3a53dd5a976e5385077f521148d169b73a802c2188c0026b72b8bf34b801abbc` | match; 50,337 bytes; UTF-8; LF |
| Plan placed in the worktree | `3a53dd5a976e5385077f521148d169b73a802c2188c0026b72b8bf34b801abbc` | byte copy; match |
| Plan staged blob (`git cat-file blob :path \| sha256sum`) | `3a53dd5a976e5385077f521148d169b73a802c2188c0026b72b8bf34b801abbc` | match |
| Plan committed blob (`HEAD:…PHASE11_BUILD_PLAN.md`) | `3a53dd5a976e5385077f521148d169b73a802c2188c0026b72b8bf34b801abbc` | match |

### Line endings

`.gitattributes` has no rule for `*.md`. It marks `*.ttf`, `*.glb`, and `*.jar` binary, `gradlew` as `text eol=lf`, and `*.bat` as `text eol=crlf`. `core.autocrlf` is `true` (from `C:/Program Files/Git/etc/gitconfig`). `core.eol` and `core.safecrlf` are unset. Git config was not changed. `git add` warned that LF will be replaced by CRLF the next time Git touches the working copy. The staged and committed blobs stayed the original LF bytes.

### Baselines (live checkout, read-only)

| Item | Value |
|------|-------|
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `27b13a75e1978b7c1280cd7c614b6001f133cc7c` · clean |
| `origin/main` after `git fetch` | `be9a92958e9dd7825f7f113799f6818f7abcd36d` |
| `origin/main..main` | `27b13a7` only |
| `main..origin/main` | empty |
| `27b13a7` files | `zola-architecture/lore/prompts/progress/MEMFILE-GUARD_Progress.md` only (85 insertions, 3 deletions). Docs only |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` · detached HEAD @ `345cd2b057a452236de401d3534b8502a7465e8d` · clean · tag `v2026.9.14` |
| Plan folder | `zola-architecture/lore/build-plans/` exists and holds `PHASE10_BUILD_PLAN.md` and `SPEECH1_BUILD_PLAN.md` (and the earlier phase plans) |

Live checkout after the worktree was created: still `main` @ `27b13a7`, clean, ahead of `origin/main` by 1. No commit, merge, or branch switch there.

### Worktree and plan commit

Worktree `C:\Users\test\Dev\zola-windows-p11-t0` on new branch `p11-plan` from local `main` `27b13a7`.

`git status --porcelain` before the commit showed only `zola-architecture/lore/build-plans/PHASE11_BUILD_PLAN.md`. That file alone was staged.

Plan commit on `p11-plan` (not merged, not pushed):

`34a7c490b405c862e1c2a7c0272461348012a186` · `docs: Phase 11 build plan v1.1 (memory and world understanding)`

Parent is `27b13a7`. One file, 798 insertions.

This progress doc was uncommitted at the Phase 1 stop.

### Phase 1b — Merge the plan

`git fetch` left `origin/main` at `be9a92958e9dd7825f7f113799f6818f7abcd36d`. The worktree detached at local `main` `27b13a75e1978b7c1280cd7c614b6001f133cc7c` (it did not check out `main`) and ran `git merge --no-ff p11-plan`.

| Item | Value |
|------|-------|
| Merge commit | `eb86152ce791dc1963db7b5fbf45eecf481ae472` · `Merge branch 'p11-plan'` |
| Parents | `27b13a75e1978b7c1280cd7c614b6001f133cc7c` and `34a7c490b405c862e1c2a7c0272461348012a186` |
| Commits added on origin | `27b13a7`, `34a7c49`, `eb86152` (fast-forward from `be9a929`) |
| Push | `git push origin HEAD:main` · `be9a929..eb86152` |
| `origin/main` after fetch | `eb86152ce791dc1963db7b5fbf45eecf481ae472` |
| Plan blob on the merge | `3a53dd5a976e5385077f521148d169b73a802c2188c0026b72b8bf34b801abbc` |
| `p11-plan` | deleted locally at `34a7c49`; the branch name was never pushed |
| `p11-t0` | created from `eb86152` in the worktree |
| Live checkout | left on `main` @ `27b13a7`, now behind `origin/main` by 2. Not pulled (Phase 6) |

The merge diff is `PHASE11_BUILD_PLAN.md` only (798 insertions).
