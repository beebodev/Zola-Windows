# SP1-T1 — Progress

**Prompt:** v1.1 · SHA-256 `2d9908900d8ef2ea0c2299ce048909d1570d01f6560d8a1133ed7c51b5450258` (verified 2026-11-30)  
**SOP:** v3.0 · full lane · SPEECH1 Track T1  
**Build plan:** `SPEECH1_BUILD_PLAN.md` v1.1 · §Track T1 · PD-01 to PD-07  
**Worktree:** `C:\Users\test\Dev\zola-windows-sp1-t1` · branch `sp1-t1`  
**Guardrails:** G-SCOPE · G-LISTEN-UNCHANGED · G-ONE-VOICE · G-NO-FALLBACK · G-SECRETS · G-PRIVACY · G-IPC · G-ISOLATION · G-INSTALL · G-COST · G-NO-RESTART · G-GATE · G-PUSH · G-STOP · G-ARCH

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | Progress-doc commit on `sp1-t1` from `origin/main` @ `98a579d` |
| 2 Design and install plan | in progress | STOP for Claude's review and install approval |
| 3 Owner process | not started | |
| 4 Client wiring | not started | |
| 5 Review fixes | not started | |
| 6 Dev smoke (Brian present) | not started | |
| 7 Commit, merge, closeout | not started | only on "proceed to commit and merge" |

---

## Phase 1 — Setup

### Baselines

| Item | Value |
|------|-------|
| Prompt SHA-256 | `2d9908900d8ef2ea0c2299ce048909d1570d01f6560d8a1133ed7c51b5450258` — **match** (developer-supplied, same message) |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `98a579da42ae5f2e632283b416c7a77d796e5e67` · clean · = `origin/main` |
| `git fetch` | done before the worktree |
| `origin/main` (after fetch) | `98a579da42ae5f2e632283b416c7a77d796e5e67` · `98a579d Merge branch 'sp1-t0' — SP-D18 speech seam` (≥ expected `98a579d`) |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` · detached HEAD @ `345cd2b057a452236de401d3534b8502a7465e8d` · `git status --porcelain` empty · pin match · tag `v2026.9.14` |
| Worktree | `C:\Users\test\Dev\zola-windows-sp1-t1` · branch `sp1-t1` from `origin/main` @ `98a579da42ae5f2e632283b416c7a77d796e5e67` |
| Upstream | `sp1-t1` tracks `origin/main` (created by `git worktree add -b`). Nothing is pushed from this branch. Merges use a detached HEAD and `git push origin HEAD:main`, as in T0. |
| Live checkout after worktree | still `main` @ `98a579d` · clean · not modified |

### Spike folder listing (must not change)

`C:\Users\test\Dev\zola-spikes\speech-spike-2`

| Item | Value |
|------|-------|
| File count (recursive, all files) | 6595 |
| Listing fingerprint | SHA-256 `55a89ca2c304a765f0b7449975895e07630eb009b12c8009ee1fba666144f335` over UTF-8 lines `relative-path\|length`, sorted by full path |
| Source files outside `__pycache__`, `.venv`, `runs` | 171 |
| Part 1 synthesis | `C:\Users\test\Dev\zola-spikes\speech-spike\SPEECH-SPIKE-1_SYNTHESIS.md` · SHA-256 `c15835e777ecb9be725b9c3344c84a3a13adaa255111414bdb29c65fb9fa392e` · 13719 bytes |

Named sources (SHA-256, size, path under the spike):

| SHA-256 | Bytes | Path |
|---------|------:|------|
| `60fc0638ec971937c72d94eb7368a425dd6fada44153c8abbb4cffcd9fc09ad5` | 50256 | `owner.py` |
| `6bc35749ae62800b996be6b0151f7a2b84e084e63a26981911c16b3d3f72a233` | 14182 | `wasapi\render.py` |
| `c3ec1dd4c4b1c65a6481a129958f9dd93ee050052bf79ffd7d86837ce671b3b7` | 2780 | `wasapi\mmcss.py` |
| `96f4bb6f9e2335f1d8a426a3120508361aae8796bb03ba72fae89e78ea52a49c` | 9800 | `adapters\base.py` |
| `6dd4f2df491dfac907738dd6e72358e350066a980be708a55dc2b0dc7cb4caec` | 4214 | `adapters\cartesia.py` |
| `3444cbffe6c1e57770ba521246fef2d7e0bdeaf6af0eb2dad86e44e47df6e293` | 1751 | `common\clock.py` |
| `eb6924d3d26afa094601256766267ee2c2a32aa446bdaa52862b376627726679` | 1485 | `common\events.py` |
| `5d17b6aadc9b51c6ddef78ce1c0b2cf0468d5c520d29dc4046a0731f8c062d31` | 9376 | `common\device_gate.py` |
| `775074e36fd32323031ee8714ace3e10c5459aa0cef9ba27a1732623535faf2e` | 10196 | `runs\phase2_eval\config_frozen.json` |
| `227b9af1eb722217b8856fe118e14c0c422c559e9cbeb7fa97e0cd3587c5008d` | 34549 | `SPEECH-SPIKE-2_Progress.md` |

Top-level entries: `.venv`, `adapters`, `Claude outputs`, `common`, `docs`, `listener`, `models`, `offline_nonblocking`, `runs`, `schedules`, `scripts`, `wasapi`, `__pycache__`, plus the root scripts (`owner.py`, `talkover.py`, and the rest recorded in the listing fingerprint).

### Cartesia characters sent

0 (no synthesis this phase).

### Key-string search

Not yet run (no new logs or command output that could contain a key). Phase 2 reads code and docs only; keys are not opened.

---

## Phase 2 — Design and install plan

In progress. Written after the Phase 1 commit. Not installed. Not committed until review.
