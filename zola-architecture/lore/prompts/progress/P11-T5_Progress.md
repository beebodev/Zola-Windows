# P11-T5 — Progress

**Prompt:** v1.1 · SHA-256 `496638b05bab5ffbfeb0332fee5ee09b291b2765ba2338d2d419a02465ba8d1c` (verified 2026-12-11, matches the developer-supplied hash)
**Design:** `P11_WORLD_MODEL_DESIGN_v0.5.md` · SHA-256 `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` (verified 2026-12-11, matches; read-only, not committed by this track)
**Build plan:** `zola-architecture/lore/build-plans/PHASE11_BUILD_PLAN.md` v1.1 on `main` · Track T5 · PD-09
**SOP:** v3.0 · full lane · Phase 11 track T5 (sixth track)
**Worktree:** `C:\Users\test\Dev\zola-windows-p11-t5` · branch `p11-t5` · from `origin/main` `116050d`
**Previous track:** P11-T4 · merge `116050d` · tag `p11-t4`
**Guardrails:** G-STOP-ABSOLUTE · G-SCOPE · G-ARCH · G-PATTERN · G-NOCHANGE · G-COMMENT · G-ONE-FORGET · G-NARROW · G-I1-I2 · G-LOCK-GEN · G-FORGET-RECOVERY · G-SERVE-NAME · G-NO-SILENT · G-ASSERT · G-PROD-PATH · G-OLD-RULE · G-NO-NEW-PATH · G-NO-WEAKEN · G-SAME-CONTENT · G-PRIVACY · G-LIVE · G-DEV-LAUNCH · G-PREFLIGHT · G-BASE-COMPARE · G-GUIDED · G-NO-RESTART · G-GATE · G-COMMIT-STEPS · G-PUSH · G-STOP · G-CLOSEOUT · G-RECORD · G-LORE-SCOPE · G-NO-CROSS-SCOPE

Phase 1 is recorded below. Later phases append to this file. Nothing is pushed before "proceed to commit and merge".

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | this commit · `docs(P11-T5): progress doc` |
| 2 Investigate and propose | not started | STOP for Brian's decisions |
| 3 Implement | not started | |
| 4 Review fixes | not started | |
| 5 Dev check | not started | |
| 6 Commit, merge, tag and closeout | not started | only on "proceed to commit and merge" |

---

## Guardrails

(Summary aligned with prompt — full list in prompt §Guardrails.)

- **G-SCOPE.** Code only in `hermes-plugins/zola_memory/` (forget scopes, the over-deletion fix, suppression, tombstones, the notice, the render-before-done hook, claim-writer suppression and generation checks, `write_forget` and the forget-tool handler still not offered, queue generation checks, the adapter only for the approved replay and notice behaviour, migrations if Phase 2 approves one, registry, census, zero-caller, tests); `hermes-plugins/zola_workspace/` only what Phase 2 names and Brian approves; `tools/test-gate/floors.json`; this progress doc.
- **G-ONE-FORGET (P6-D02).** Forget is the only production writer of deletions, suppression records, tombstones and forget journal or audit rows. New scopes extend `forget.py`. `write_forget`, the forget tool's handler, the `memory` tool's remove and `forget_memory` all reach the same module.
- **G-NARROW.** A forget removes exactly what its scope names. Full-text search may find candidates, never decide deletion. Orphan cleanup never removes SELF, Brian, or an entity with any remaining reference.
- **G-I1-I2.** Independent support survives a source forget with revised provenance. Naming the conclusion removes it whatever supports it.
- **G-LOCK-GEN.** Every forget takes the T0 lock and bumps the read generation in the same transaction as its deletions. A rollback leaves the generation unchanged.
- **G-FORGET-RECOVERY.** A cross-store forget has a durable content-free record before the first commit, a source-key tombstone in force no later than the purge, and idempotent retry until done. States are nothing committed, committed with steps pending, or complete.
- **G-NO-NEW-PATH.** Every stage stays off. Memory tools stay registered and not offered. No production caller writes Brian-attributed claims.
- **G-OLD-RULE (PD-09).** The save-phrase rule and the MEMFILE-GUARD exact-words check keep deciding every tainted save.
- **G-SAME-CONTENT.** Brian should notice no change on dev except the approved forget behaviour.
- **Stable.** No hotfix. Brian, 2026-12-11: "We can hold off on the over-deletion fix until T7."

---

## Phase 1 — Setup

### Hashes

| Item | SHA-256 | Result |
|------|---------|--------|
| Prompt v1.1 | `496638b05bab5ffbfeb0332fee5ee09b291b2765ba2338d2d419a02465ba8d1c` | match |
| Design v0.5 | `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` | match |

### Baselines (2026-12-11)

| Item | Value |
|------|-------|
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `116050d9d7ed332cbd58c32bef1fead4c3087a5e` · clean (`git status --porcelain` empty; `## main...origin/main`) |
| `origin/main` after `git fetch` | `116050d9d7ed332cbd58c32bef1fead4c3087a5e` · `merge(P11-T4): claim writer and saving` |
| Expected base | `116050d` or later · actual is `116050d` |
| Commits between `116050d` and the fetched base | none |
| Ancestor check | `git merge-base --is-ancestor 116050d9d7ed332cbd58c32bef1fead4c3087a5e origin/main` exit 0 |
| Tag `p11-t4` | lightweight tag (object type `commit`, not an annotated tag object); `git rev-parse p11-t4^{commit}` = `116050d9d7ed332cbd58c32bef1fead4c3087a5e` · matches the required commit |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` @ `345cd2b057a452236de401d3534b8502a7465e8d` · detached HEAD · clean (`git status --porcelain` empty) |
| Worktrees before this phase | only `C:/Users/test/Dev/zola-windows` at `116050d` `[main]`. None removed. None pruned. |
| Worktree | `C:\Users\test\Dev\zola-windows-p11-t5` · branch `p11-t5` · HEAD `116050d9d7ed332cbd58c32bef1fead4c3087a5e` · upstream unset (`git branch --unset-upstream p11-t5`; `git branch -vv` shows no tracking remote; `git status -sb` is `## p11-t5`) |

### Dev store (dev stopped)

No `Zola.Client` process. Python processes present were `mcp-for-blender`, not a `zola` or `hermes` serve. Counts from a copy of `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev\zola_memory\zola_memory.db`. No `-wal` or `-shm` file was present beside it. Copy deleted after read (`SCRATCH_EXISTS False`).

| Item | Value |
|------|-------|
| Schema (`meta.schema_version`) | 3 |
| `PRAGMA user_version` | 0 (schema lives in `meta`, not the SQLite user version) |
| Entity rows (`entities`) | 0 |
| Claim rows | table absent (no `claim` or `claims` in `sqlite_master`) |
| Episode rows (`episodes`) | 0 |
| Fingerprint rows | tables absent (no `fingerprint_seen` or `fingerprint_shingles`) |
| Tombstone rows (`tombstones`) | 0 |

Expected after the T4 restore: schema 3. Matches. The first dev launch migrates to 6, or to T5's version if Phase 2 approves a migration. The live store is at schema 2; every migration test includes a schema-2 start (not read in this phase; G-LIVE).

---

## Brian's decisions

(none yet)

Brian, 2026-12-11, word for word, from the prompt: "We can hold off on the over-deletion fix until T7."

Brian, 2026-12-11, word for word, from the prompt: "Beebodev is the gmail account used in Dev. That should no longer be in question."

## Claude's reviews

(none yet)

## Assertion table (G-ASSERT)

(none yet — Phase 2 proposes tests; assertions land in Phase 3)

## Discrepancies and flags

- Tag `p11-t4` is a lightweight tag, not annotated. The commit it points to is `116050d`, which is the required commit, so Phase 1 is not blocked.

## Known-issue candidates

(none yet)

## Carried items

(from the prompt; owning track filled in Phase 2)

- Over-deletion fix reaches stable only with the T7 promotion.
- Phrase-to-scope step, offering the forget tool, render-before-done wired, the forget journal → T6.
- Hermes web tools set no taint and capture no fingerprints → T7, blocking.
- Paraphrase C23–C26, false refusals, coverage unknown, mention subjects, the PR-2 session record → T7.
- `episode_attribution` can include items seen after the episode's turns (T4 closeout) → T5 or T6, Phase 2 item 15.
