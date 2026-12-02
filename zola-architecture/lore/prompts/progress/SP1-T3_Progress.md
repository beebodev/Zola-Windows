# SP1-T3 — Progress

**Prompt:** v1.1 · SHA-256 `1195b942ca55769b4cefdfccda81c1e9da62bcd4f44503bfe707a3fbdba1f3e7` (verified 2026-12-02)  
**SOP:** v3.0 · full lane · SPEECH1 Track T3  
**Build plan:** `SPEECH1_BUILD_PLAN.md` v1.1 · §Track T3 · SP-D13, SP-D16, SP-D17, SP-D18, SP-D19, VD-1, P7-D01, P7-D07, R1  
**Worktree:** `C:\Users\test\Dev\zola-windows-sp1-t3` · branch `sp1-t3`  
**Previous:** SP1-T2 merged at `d63b37d`, tag `sp1-t2`  
**Guardrails:** G-SCOPE · G-NO-NEW-BEHAVIOUR · G-ONE-PATH · G-STALE · G-NO-SILENT-DELETION · G-SECRETS · G-HERMES-TTS-OFF · G-STABLE-INTACT · G-PRIVACY · G-ISOLATION · G-GATE · G-PUSH · G-STOP · G-NO-RESTART · G-FIX-LOG · G-COST

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | Progress-doc commit on `sp1-t3` from `origin/main` @ `d63b37d` |
| 2 Inventory and removal plan | in progress | Continues after this commit |
| 3 Client removals | not started | STOP after Phase 2 approval |
| 4 Deepgram, profile and identity | not started | |
| 5 Review fixes | not started | |
| 6 Dev smoke | not started | Brian present |
| 7 Smoke fixes | not started | |
| 8 Commit, merge and closeout | not started | Only on "proceed to commit and merge" |

---

## Phase 1 — Setup

### Baselines

| Item | Value |
|------|-------|
| Prompt SHA-256 | `1195b942ca55769b4cefdfccda81c1e9da62bcd4f44503bfe707a3fbdba1f3e7` — **match** (developer-supplied, verified before Phase 1) |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `d63b37dcf766154ca7487c7ce1c3b16505a8e104` · clean · = `origin/main` before the worktree |
| `git fetch` | done before the worktree |
| `origin/main` (after fetch) | `d63b37dcf766154ca7487c7ce1c3b16505a8e104` · `d63b37d Merge branch 'sp1-t2'` (≥ expected `d63b37d`) |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` · detached HEAD @ `345cd2b057a452236de401d3534b8502a7465e8d` · `git status --porcelain` empty · pin match · tag `v2026.9.14` |
| Worktree | `C:\Users\test\Dev\zola-windows-sp1-t3` · branch `sp1-t3` from `origin/main` @ `d63b37dcf766154ca7487c7ce1c3b16505a8e104` |
| Upstream | `sp1-t3` tracks `origin/main` (created by `git worktree add -b`). Nothing is pushed from this branch. Merges use a detached HEAD and `git push origin HEAD:main`, as in T1/T2. |
| Live checkout after worktree | still `main` @ `d63b37d` · clean · not modified |
| Closeouts cited by prompt | `claude/SP1_T1_CLOSED.md` and `claude/SP1_T2_CLOSED.md` not found under Dev; T1/T2 progress docs used as records |

### Cartesia characters sent

0 (no synthesis this phase).

### Key-string search

Phase 1 opened no key file.

---

## Phase 2 — Inventory and removal plan (STOP)

*(filling next)*
