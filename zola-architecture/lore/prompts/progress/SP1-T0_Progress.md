# SP1-T0 — Progress

**Prompt:** v1.1 · SHA-256 `db32d4fb8c07771e1270dabb2325e2541f8df96a4117e22c027cde85475eb6e2` (verified 2026-11-23)  
**SOP:** v3.0 · full lane · SPEECH1 Track T0 (SP-D18)  
**Build plan:** `SPEECH1_BUILD_PLAN.md` v1.1 · blob SHA-256 `6129860ecfefbbf5600646c5e458ff2c1c6a10aa181ad341b33d831d522fcdcf`  
**Worktree:** `C:\Users\test\Dev\zola-windows-sp1-t0` · branch `sp1-t0`  
**Guardrails:** G-SCOPE · G-NOBEHAVIOR · G-NO-NEW-PATH · G-ONE-AUTHORITY · G-PRIVACY · G-NO-RESTART · G-GATE · G-PUSH · G-STOP · G-ARCH

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup + stage plan | done | Plan commit `5a325de` |
| 1b Plan merge | done | Merge `bbb8080` pushed to `origin/main`; `sp1-plan` deleted locally |
| 2 Inventory + seam design | in progress | |
| 3 Characterization checks | pending | STOP |
| 4 Implement seam | pending | STOP |
| 5 Review fixes | pending | STOP |
| 6 Dev smoke (Brian present) | pending | STOP |
| 7 Commit, merge, closeout | pending | On "proceed to commit and merge" |

---

## Phase 1 — Setup and stage the build plan (STOP)

### Baselines

| Item | Value |
|------|-------|
| Prompt SHA-256 | `db32d4fb8c07771e1270dabb2325e2541f8df96a4117e22c027cde85475eb6e2` — **match** (developer-supplied) |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `c504e64f508ead6c8aae08f06aedd58d62f7db1e` · clean · = `origin/main` |
| `origin/main` (after fetch) | `c504e64f508ead6c8aae08f06aedd58d62f7db1e` (≥ expected `c504e64…`) |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` @ `345cd2b057a452236de401d3534b8502a7465e8d` · clean · pin match |
| Worktree | created `C:\Users\test\Dev\zola-windows-sp1-t0` · branch `sp1-plan` from `origin/main` @ `c504e64` |
| Live checkout | **not modified** (no commits / merges / branch switches) |

### Build plan folder

`zola-architecture/lore/build-plans/` (existing: `PROC1_BUILD_PLAN.md`, `PHASE10_BUILD_PLAN.md`, …)

### Line-ending rules (recorded; config not changed)

| Setting | Value |
|---------|-------|
| `core.autocrlf` | `true` |
| `.gitattributes` for `*.md` | none (only `gradlew` eol=lf, `*.bat` eol=crlf, binaries) |
| Source file | LF only (CR count = 0, 497 LF, 32768 bytes) |

### Plan stage (SOP v3 Stage 3, no-bridge)

| Check | Result |
|-------|--------|
| Source SHA-256 | `6129860ecfefbbf5600646c5e458ff2c1c6a10aa181ad341b33d831d522fcdcf` — **match** |
| Copy method | `[System.IO.File]::Copy` byte-for-byte → `zola-architecture/lore/build-plans/SPEECH1_BUILD_PLAN.md` |
| Placed file SHA-256 | `6129860ecfefbbf5600646c5e458ff2c1c6a10aa181ad341b33d831d522fcdcf` — **match** |
| `git status --porcelain` before stage | only that untracked file |
| Staged blob (`git cat-file blob :… \| sha256sum`) | `6129860ecfefbbf5600646c5e458ff2c1c6a10aa181ad341b33d831d522fcdcf` — **match** |
| Note | `git add` warned LF→CRLF on next checkout (autocrlf); **blob remains LF / hash match** |
| Plan commit | `5a325de80aef63b51063ca866276ee0be13fd662` · `docs: SPEECH1 build plan v1.1 (speech track)` on `sp1-plan` |
| Committed blob SHA-256 | `6129860ecfefbbf5600646c5e458ff2c1c6a10aa181ad341b33d831d522fcdcf` — **match** |
| Merge / push | **not done** (awaiting go-ahead) |

### Guardrails summary (this track)

- **G-SCOPE:** inventory call sites + new speech interface/`HermesSpeechEngine` + `Zola.Client.Checks` + `floors.json` + plan + this progress doc; `*.csproj` only if new files need it.
- **G-NOBEHAVIOR:** same RPCs/args/order, timing, threading, cancellation, events, log names/fields, UI.
- **G-NO-NEW-PATH:** one implementation (`HermesSpeechEngine`); no owner/IPC/Cartesia/audio stubs beyond signatures.
- **G-ONE-AUTHORITY:** `TranscriptAdmission` stays sole admission; seam forwards; absorb/wrap `ChatSpeechGateway`.
- **G-PRIVACY:** logs/reports = event names, ids, lengths, reasons, times only.
- **G-NO-RESTART / G-GATE / G-PUSH / G-STOP / G-ARCH:** as prompt.

---

## Phase 1b — Merge the plan

| Item | Value |
|------|-------|
| `git fetch` | `origin/main` still `c504e64` (unchanged since Phase 1) |
| Detach | worktree `HEAD` @ `origin/main` (`c504e64`) |
| Merge | `git merge --no-ff sp1-plan` → `bbb80801a7f2accfc41c0d51835de2618ac0d571` |
| Parents | `c504e64` + `5a325de` |
| Push | `git push origin HEAD:main` → `c504e64..bbb8080` |
| `origin/main` after | `bbb80801a7f2accfc41c0d51835de2618ac0d571` |
| `sp1-plan` | deleted locally (never pushed) |
| Branch `sp1-t0` | created from merge commit in worktree |
| Live checkout | still `main` @ `c504e64` (not pulled; Phase 7 only) |

---

## Phase 2 — Inventory and seam design

*(filled below)*

