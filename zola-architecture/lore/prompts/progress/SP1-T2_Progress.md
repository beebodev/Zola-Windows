# SP1-T2 — Progress

**Prompt:** v1.1 · SHA-256 `47971e9af918c8017f013a50f45af140734d7c431834ad37259b92d85977bbf4` (verified 2026-12-01)  
**SOP:** v3.0 · full lane · SPEECH1 Track T2  
**Build plan:** `SPEECH1_BUILD_PLAN.md` v1.1 · §Track T2 · PD-01 to PD-07  
**Worktree:** `C:\Users\test\Dev\zola-windows-sp1-t2` · branch `sp1-t2`  
**Fixtures:** spike recordings approved (local-only)  
**Guardrails:** G-SCOPE · G-ONE-EAR · G-ONE-ADMISSION · G-SPEAK-UNCHANGED · G-PRIVACY · G-VD4 · G-EVIDENCE · G-SECRETS · G-IPC · G-BACKPRESSURE · G-CLOCK · G-DISCONTINUITY · G-ISOLATION · G-INSTALL · G-COST · G-NO-RESTART · G-FIX-LOG · G-GATE · G-PUSH · G-STOP · G-ARCH

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | Progress-doc commit on `sp1-t2` from `origin/main` @ `e7f0ed9` |
| 2 Design and install plan | not started | STOP. Item 8 left open. |
| 3 Install and owner listening | not started | |
| 4 Client wiring and Hermes disarm | not started | |
| 5 Review fixes | not started | |
| 6 Dev smoke, run 1 | not started | Brian present |
| 7 Smoke fixes and targeted rerun | not started | |
| 8 Commit, merge and closeout | not started | Only on "proceed to commit and merge" |

---

## Phase 1 — Setup

### Baselines

| Item | Value |
|------|-------|
| Prompt SHA-256 | `47971e9af918c8017f013a50f45af140734d7c431834ad37259b92d85977bbf4` — **match** (developer-supplied, verified before Phase 1) |
| Fixture choice | `spike recordings approved (local-only)` — verbatim from the developer's second message |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `e7f0ed9a7658fa397dc5aeeb59ae1b6a5ee05c01` · clean · = `origin/main` before the worktree |
| `git fetch` | done before the worktree |
| `origin/main` (after fetch) | `e7f0ed9a7658fa397dc5aeeb59ae1b6a5ee05c01` · `e7f0ed9 Merge branch 'sp1-t1' — owner speaks` (≥ expected `e7f0ed9`) |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` · detached HEAD @ `345cd2b057a452236de401d3534b8502a7465e8d` · `git status --porcelain` empty · pin match · tag `v2026.9.14` |
| Worktree | `C:\Users\test\Dev\zola-windows-sp1-t2` · branch `sp1-t2` from `origin/main` @ `e7f0ed9a7658fa397dc5aeeb59ae1b6a5ee05c01` |
| Upstream | `sp1-t2` tracks `origin/main` (created by `git worktree add -b`). Nothing is pushed from this branch. Merges use a detached HEAD and `git push origin HEAD:main`, as in T1. |
| Live checkout after worktree | still `main` @ `e7f0ed9` · clean · not modified |
| Old T1 folder | `C:\Users\test\Dev\zola-windows-sp1-t1` is unregistered leftover. Not used. Not deleted. |

### Spike folder listing (must not change)

`C:\Users\test\Dev\zola-spikes\speech-spike-2`

Method for this track: Python `os.walk`, every file, line `relative-path|byte-length` with backslash separators, sorted by full path (ordinal), UTF-8, LF between lines, no trailing newline. SHA-256 of that byte string.

| Item | Value |
|------|-------|
| File count (recursive, all files) | 6595 |
| Listing fingerprint | SHA-256 `018c69e8a11d3dd8f2fa9a3902686499988135f696c5d7a0542e81dbece0d018` |
| Source files outside `__pycache__`, `.venv`, `runs` | 171 |
| Source-only fingerprint (same method, those three path components excluded) | SHA-256 `e68424f5d9394f3cf113a6a7e10896dfe0181e3fe08b4f5f203f0ea56774578f` |

T1 recorded file count 6595, source count 171, and a different full-listing fingerprint (`55a89ca2c304a765f0b7449975895e07630eb009b12c8009ee1fba666144f335`). That script was not in the progress doc. This track does not treat the two fingerprints as the same measurement. The T1 named source hashes below still match, so those files are the same bytes T1 recorded.

Named sources (SHA-256, size, path under the spike). Listener files are the T2 port sources. T1-named files are rechecked so a later change is visible.

| SHA-256 | Bytes | Path | Against T1 |
|---------|------:|------|------------|
| `60fc0638ec971937c72d94eb7368a425dd6fada44153c8abbb4cffcd9fc09ad5` | 50256 | `owner.py` | match |
| `6bc35749ae62800b996be6b0151f7a2b84e084e63a26981911c16b3d3f72a233` | 14182 | `wasapi\render.py` | match |
| `c3ec1dd4c4b1c65a6481a129958f9dd93ee050052bf79ffd7d86837ce671b3b7` | 2780 | `wasapi\mmcss.py` | match |
| `4b1c12e740927f555944204e701f95c519e662449c94596050515199cb90a174` | 16143 | `wasapi\comdefs.py` | not in T1 table; hashed now |
| `f6010bd9307d2ea674382ed4a33968cb476a36a673d79b88ada82c715e11ae9c` | 18716 | `wasapi\capture.py` | T2 port source |
| `c28e5280ecf3770c26ca03aeb194aba0c3d6f6af1b223906871153efef41b1c2` | 10391 | `listener\__init__.py` | T2 port source |
| `f1b7d5915448d37ebec073293126d3a58f5e06c224db549b95d3f5b5dc27d601` | 8823 | `listener\gate.py` | T2 port source |
| `b1e495e0122022702fd817993e39ba6d1a66a7a0d64d69bb4ee611e0172c4e1b` | 4353 | `listener\vad.py` | T2 port source |
| `47fc070c625852d99cd9029d8434d2ac531febd6d7f4dd7ebab9a6e22a08bacf` | 11909 | `listener\boundary.py` | T2 port source |
| `d41bb1dec83ddff4b4d287a2594ad755c7aeacd77de06bb13aa100bac7bc2f21` | 7151 | `listener\continuation.py` | T2 port source |
| `899c2cf1f5e8403afca974e51658824e5c16490c608538c97a3467091716eef1` | 17667 | `listener\stt.py` | T2 port source |
| `ed1f86b82e1b812b4a71a8d5375090f00cb36e4ff8fcd4b9abf87f88650a5b02` | 1209 | `runs\phase2_eval\freeze_code_bind.json` | no root copy; this is the file on disk |
| `775074e36fd32323031ee8714ace3e10c5459aa0cef9ba27a1732623535faf2e` | 10196 | `runs\phase2_eval\config_frozen.json` | match |
| `ba1b339de6645b482ccdf2086ca3b21f318ae11e826adc24f6a545d30e0f62a7` | 4915 | `models\sha256.json` | T2 model manifest source |
| `227b9af1eb722217b8856fe118e14c0c422c559e9cbeb7fa97e0cd3587c5008d` | 34549 | `SPEECH-SPIKE-2_Progress.md` | match |
| `96f4bb6f9e2335f1d8a426a3120508361aae8796bb03ba72fae89e78ea52a49c` | 9800 | `adapters\base.py` | match |
| `6dd4f2df491dfac907738dd6e72358e350066a980be708a55dc2b0dc7cb4caec` | 4214 | `adapters\cartesia.py` | match |
| `3444cbffe6c1e57770ba521246fef2d7e0bdeaf6af0eb2dad86e44e47df6e293` | 1751 | `common\clock.py` | match |
| `eb6924d3d26afa094601256766267ee2c2a32aa446bdaa52862b376627726679` | 1485 | `common\events.py` | match |
| `5d17b6aadc9b51c6ddef78ce1c0b2cf0468d5c520d29dc4046a0731f8c062d31` | 9376 | `common\device_gate.py` | match |

Top-level entries: `.venv`, `adapters`, `Claude outputs`, `common`, `docs`, `listener`, `models`, `offline_nonblocking`, `runs`, `schedules`, `scripts`, `wasapi`, `__pycache__`, plus the root scripts (`owner.py`, `talkover.py`, and the rest covered by the listing fingerprint).

Spike recordings, if used later, stay in place, read-only, referenced by path and SHA-256. They are not copied into the repo and not quoted.

### Cartesia characters sent

0 (no synthesis this phase).

### Key-string search

Not yet run (no new logs or command output that could contain a key). Phase 1 reads no key file.
