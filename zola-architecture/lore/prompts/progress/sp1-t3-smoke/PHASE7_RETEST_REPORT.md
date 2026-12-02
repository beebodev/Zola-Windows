# SP1-T3 Phase 7 — Targeted re-test report

**Tip (uncommitted):** worktree Release with K1/K2 · **When:** 2026-12-02 ~14:23–14:29 local · Brian present

## Experience (dev) — recorded
> Nothing felt different from the T2 build except the owner kill continued after recovery. I don't have a problem with that.

## Kill 1 (too late — K1b)
- Kill at 14:24:41, **after** `message.complete` (14:24:39)
- `systems_voice state=RESTARTING` ×2
- No `reply_resumed_*` — correct per K1(b)
- No conversation / voice-down notice

## Kill 2 (mid-stream — pass)
| Check | Result |
|-------|--------|
| Brief pause then continue same reply | **pass** — idle/Thinking, then Speaking |
| Voice row Restarting then normal | **pass** — `systems_voice state=RESTARTING` 14:26:15–17; then Speaking |
| No conversation line | **pass** — no voice-down notice |
| `reply_resumed_after_owner_restart` | **pass** — `id=094f57c9-… chars_resumed=7` at 14:26:28 |
| After finish, follow-up opens | **pass** — FollowUp gen=3 at 14:29:13 on `safe_to_listen` / monitor |
| Hey Zola, are you back? | **pass** — admitted on open FollowUp (len=23); reply completed; no mode toggle |

Resumed bout released `outcome=completed` chars=2683 (remaining stream after resume).

## K3 (unchanged)
No clarify `srq` on Phase 6 line 5 — Hermes behaviour; no code change.
