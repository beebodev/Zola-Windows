# P11-T4 — Progress

**Prompt:** v1.1 · SHA-256 `b48d7f71f1c66d4bd27cfe8e8d7ec2dfc3fbde8388d8566fa8146bd243c26b00` (verified 2026-12-10, matches the developer-supplied hash)
**Design:** `P11_WORLD_MODEL_DESIGN_v0.5.md` · SHA-256 `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` (verified 2026-12-10, matches; read-only, not committed by this track)
**Build plan:** `zola-architecture/lore/build-plans/PHASE11_BUILD_PLAN.md` v1.1 on `main` · Track T4 · PD-09
**SOP:** v3.0 · full lane · Phase 11 track T4 (fifth track)
**Worktree:** `C:\Users\test\Dev\zola-windows-p11-t4` · branch `p11-t4` · from `origin/main` `04afb24`
**Previous track:** P11-T3 · merge `0e3c2ed` · tag `p11-t3`
**Guardrails:** G-STOP-ABSOLUTE · G-SCOPE · G-ARCH · G-PATTERN · G-NOCHANGE · G-COMMENT · G-OLD-RULE · G-NO-GUESS · G-ONE-WRITER · G-P3 · G-ONE-VIEW · G-NO-REPLAY-WIDEN · G-NO-NEW-PATH · G-NO-WEAKEN · G-SAME-CONTENT · G-PRIVACY · G-LIVE · G-DEV-LAUNCH · G-PREFLIGHT · G-BASE-COMPARE · G-GUIDED · G-NO-RESTART · G-GATE · G-COMMIT-STEPS · G-PUSH · G-STOP · G-CLOSEOUT · G-RECORD · G-LORE-SCOPE · G-NO-CROSS-SCOPE

Phase 1 is recorded below. Later phases append to this file. Nothing is pushed before "proceed to commit and merge".

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | this commit · `docs(P11-T4): progress doc` |
| 2 Investigate and propose | not started | |
| 3 Implement | not started | |
| 4 Review fixes | not started | |
| 5 Dev check | not started | |
| 6 Commit, merge, tag and closeout | not started | |

---

## Guardrails

(Summary aligned with prompt — full list in prompt §Guardrails.)

- **G-SCOPE.** Code only in `hermes-plugins/zola_memory/` (claim writer, attribution, fingerprints, overlap, lineage, L1–L7, batches, cap, undo, interface write calls, memory-tool handlers still not offered, lock order, generation, consolidator attribution-in-code, migrations if approved, registry, census, zero-caller, tests); `hermes-plugins/zola_workspace/` only what Phase 2 names and Brian approves; `tools/test-gate/floors.json`; this progress doc.
- **G-OLD-RULE (PD-09).** The save-phrase rule and the MEMFILE-GUARD exact-words check keep deciding every tainted save. The shadow observes and logs. It never feeds the decision. A slow, failing, or raising shadow leaves the old decision, the tool result, and the save unchanged.
- **G-NO-GUESS (DQ-9).** Source party and channel are set by code from the caller and channel. When code can't tell, the claim is not Brian's.
- **G-ONE-WRITER.** The claim writer is the only production writer of claim, claim-link, and batch rows.
- **G-P3 (DQ-6).** A claim proposal comes only from the live turn. Committing is code. No second model call to extract.
- **G-ONE-VIEW.** The writer never computes, sets, or caches a knowledge state.
- **G-NO-NEW-PATH.** Every stage stays off. Memory tools stay registered and not offered. No production caller writes Brian-attributed claims.
- **G-SAME-CONTENT.** Brian should notice no change in what Zola knows, says, or saves on dev, except approved attribution fields on tainted episodes.

---

## Phase 1 — Setup

### Hashes

| Item | SHA-256 | Result |
|------|---------|--------|
| Prompt v1.1 | `b48d7f71f1c66d4bd27cfe8e8d7ec2dfc3fbde8388d8566fa8146bd243c26b00` | match |
| Design v0.5 | `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` | match |

### Baselines (2026-12-10)

| Item | Value |
|------|-------|
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `04afb24645598d1bb0d4d74d890c818a7f709307` · clean (`git status --porcelain` empty) |
| `origin/main` after `git fetch` | `04afb24645598d1bb0d4d74d890c818a7f709307` · `docs(P11-T3): Phase 6 exit criteria, known issues, Claude closeout` |
| Expected base | `04afb24` or later · actual matches |
| Commits after `0e3c2ed` through the base | `77fd707` `docs(P11-T3): Phase 6 merge, tag, and closeout`; `04afb24` `docs(P11-T3): Phase 6 exit criteria, known issues, Claude closeout` |
| Ancestors of the fetched base | `0e3c2ed`, `77fd707`, and `04afb24` — `git merge-base --is-ancestor` exit 0 for each |
| Tag `p11-t3` | annotated tag object `73ff977caef4a25e093fe5960c3a76c7c69f0905` (tagger 2026-12-10 11:30:01 -0800, subject `P11-T3: single memory adapter path (track T3)`); `git rev-parse p11-t3^{commit}` = `0e3c2ed20baea1efd678b4f5534cc755d8df5667` · matches the required commit |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` @ `345cd2b057a452236de401d3534b8502a7465e8d` · detached HEAD · clean |
| Worktree | `C:\Users\test\Dev\zola-windows-p11-t4` · branch `p11-t4` · HEAD `04afb24645598d1bb0d4d74d890c818a7f709307` · upstream unset (`git branch --unset-upstream p11-t4`; `rev-parse @{upstream}` reports no upstream) |

### Leftover worktree

| Item | Value |
|------|-------|
| Registration before this phase | `C:/Users/test/Dev/zola-windows-eb86152` · detached HEAD `eb86152ce791dc1963db7b5fbf45eecf481ae472` |
| Folder | existed |
| Dirty state | clean (`git status --porcelain` empty; `## HEAD (no branch)`) |
| Action | `git worktree remove` exit 0, then `git worktree prune` |
| After | `git worktree list` shows only the live checkout and `zola-windows-p11-t4` |

### Dev store (dev stopped)

No `Zola.Client` process and no process whose command line named `zola` or `hermes`. Counts from a copy of `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev\zola_memory\zola_memory.db`. No `-wal` or `-shm` file was present beside it. Copy deleted after read (`SCRATCH_EXISTS False`).

| Item | Value |
|------|-------|
| Schema (`meta.schema_version`) | 3 |
| Entity rows (`entities`) | 0 |
| Claim rows | table absent (`claim` and `claims` not in `sqlite_master`) |
| Episode rows (`episodes`) | 0 |

Expected after the pre-T3-Phase-5 restore: schema 3. Matches. The first dev launch migrates to 5, or to T4's version if Phase 2 approves a migration.

---

## Brian's decisions

None yet this track.

## Claude's reviews

None yet this track.

## Discrepancies and flags

None yet.

## Known-issue candidates

None yet.

## Carried items

| Item | Owning track |
|------|----------------|
| Replay of hook context in `api_content`; past-chat filter; in-conversation forget notice | T5 |
| Forget scopes, tombstones, suppression, forget over-deletion (notebook fact text used as search terms) | T5 |
| Offering Zola's memory tools; `memory` toolset off; notebook renderer and import | T6 |
| Stages on; old save-phrase rule removed; real experience check | T7 |
| PR-2 gate | T7 |
| Background reading of texts or email (P-4) | later, with its own privacy decision |
| T2 engine re-raises on a mid-batch DB failure | T4 writer decides what she is told; engine unchanged unless Phase 2 makes the case and Brian approves |
