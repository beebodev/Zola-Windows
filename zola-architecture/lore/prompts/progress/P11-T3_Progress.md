# P11-T3 — Progress

**Prompt:** v1.1 · SHA-256 `e742c39d1c764809607427854753b0f79b05d3e3104d77f33723bbbcf1aaab43` (verified 2026-12-09, matches the developer-supplied hash)
**Design:** `P11_WORLD_MODEL_DESIGN_v0.5.md` · SHA-256 `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` (verified 2026-12-09, matches; read-only, not committed by this track)
**Build plan:** `zola-architecture/lore/build-plans/PHASE11_BUILD_PLAN.md` v1.1 on `main` · Track T3
**SOP:** v3.0 · full lane · Phase 11 track T3 (fourth track)
**Worktree:** `C:\Users\test\Dev\zola-windows-p11-t3` · branch `p11-t3` · from `origin/main` `6b98519`
**Previous track:** P11-T2 · merge `6b98519` · tag `p11-t2`
**Guardrails:** G-SCOPE · G-ARCH · G-PATTERN · G-NOCHANGE · G-COMMENT · G-SAME-CONTENT · G-ONE-VIEW · G-ONE-WAY-IN · G-NO-GUESS · G-READ-ONLY-READS · G-NO-NEW-PATH · G-NO-WEAKEN · G-PRIVACY · G-LIVE · G-DEV-LAUNCH · G-BASE-COMPARE · G-GUIDED · G-NO-RESTART · G-GATE · G-PUSH · G-STOP · G-CLOSEOUT · G-RECORD · G-LORE-SCOPE · G-NO-CROSS-SCOPE

Phase 1 is recorded below. Later phases append to this file. Nothing is pushed before "proceed to commit and merge".

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | (commit SHA recorded after commit) |
| 2 Investigate and propose | in progress | |
| 3 Implement | pending | |
| 4 Review fixes | pending | |
| 5 Dev check | pending | |
| 6 Commit, merge, tag and closeout | pending | |

---

## Guardrails

(Summary aligned with prompt — full list in prompt §Guardrails.)

- **G-SCOPE.** Code only in `hermes-plugins/zola_memory/` (interface, assembler, Hermes adapter, generation stamps, identifier lookup, retrieval order, changed-since note, tool registration, failure handling, registry, census, tests); `hermes-plugins/zola_workspace/` only files Phase 2 names and Brian approves; `tools/test-gate/floors.json`; this progress doc.
- **G-SAME-CONTENT.** Brian should notice no change in what Zola knows or how fast she answers, except approved differences.
- **G-ONE-WAY-IN.** Memory content reaches a Hermes turn through one adapter after T3; every other path moves behind the assembler or is listed with owner track.
- **G-READ-ONLY-READS.** Reads write no store rows; census proves zero writes from every read path.

---

## Phase 1 — Setup

### Hashes

| Item | SHA-256 | Result |
|------|---------|--------|
| Prompt v1.1 | `e742c39d1c764809607427854753b0f79b05d3e3104d77f33723bbbcf1aaab43` | match |
| Design v0.5 | `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` | match |

### Baselines (2026-12-09)

| Item | Value |
|------|-------|
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `6b98519c913a3ebec241e000c8ac00f39ae77065` · clean |
| `origin/main` after `git fetch` | `6b98519c913a3ebec241e000c8ac00f39ae77065` · `Merge branch 'p11-t2'` |
| Expected base | `6b98519` (P11-T2 merge, tag `p11-t2`) or later · actual matches |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` @ `345cd2b057a452236de401d3534b8502a7465e8d` · clean |
| Worktree | `C:\Users\test\Dev\zola-windows-p11-t3` · branch `p11-t3` · HEAD `6b98519` · upstream unset (`git branch --unset-upstream p11-t3`) |

### Dev store (dev stopped)

Counts from a copy of `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev\zola_memory\zola_memory.db` (wal and shm copied). Copy deleted after read.

| Item | Value |
|------|-------|
| Schema (`meta.schema_version`) | 3 |
| Entity rows | 0 |

Expected after T2 restore: schema 3 and empty. Matches.

---

## Brian's decisions

(Recorded verbatim when provided.)

---

## Claude's reviews

(Recorded when provided.)

---

## Discrepancies and flags

---

## Known-issue candidates

---

## Carried items (owning track)