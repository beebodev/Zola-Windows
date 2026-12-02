# SP1-T3 Phase 6 — Dev smoke report

**Tip:** `4a0fccf` · **When:** 2026-12-02 13:49–14:10 local · **Brian present**

## Startup
- One-build: none (Local\ZolaClient / ZolaPhone free) before start
- Dev from worktree Release; role=`dev` why=missing; pipe=`\\.\pipe\Zola.SpeechOwner.dev`
- Wake models present; mic_open; UI listening for Hey Zola
- Watch-ServeMic: serve child 33412; capture_session hits=0 for whole run (poll-only; capability-access not a pass)

## Scripted lines
| Line | Result |
|------|--------|
| 1 calendar→Monday | Wake+2 FollowUps admitted (lens 48/27/13). Short "Monday works." submitted |
| 2 turbo→super→No | Wake+2 FollowUps (45/26/3). "No." submitted |
| 3 dinner + silent noise | Wake admitted; FollowUp noise_dropped; **nothing submitted** |
| 4 mid-thought oil | Single Wake admit len=65; **not split** |
| 5 clarify/draft | Wake+answer admitted; tools=3 approval=0. Capture kind=**FollowUp** not Clarify (same T2 note) |
| 6 Stop 240SX | `released outcome=partial reason=stop`; turn `interrupted`; Stop silent |
| 7 Text then date | Typed turn (mic off); wake after; date Wake admit len=16 |
| 8 unprompted | None played — skipped |

## Owner-kill
- Kill at 14:05:28 (pids 32452/29372); supervisor restart +2s; pipe+mic ~12s
- Brief quiet (Thinking), then **new owner resumed the long reply** (`estimated-speech=631.8s`) — not fully quiet until Stop/natural end
- Voice row: Restarting label **not** seen in display-state; **no conversation notice** (T1 quick-restart rule held)
- After idle: `Hey Zola, are you back?` Wake admit len=13; reply ok; **no mode toggle**

## Metrics
- Self-admissions: **0** (no self-admit log lines)
- lead_echo_match: 0×7, 1×1 — **none ≥2**
- noise_dropped: 4 (silent follow-ups / ambient); step-3 silent: **0 submits**
- Short answers submitted: Monday works / No / It's for Brian… — **3/3**
- safe_to_listen→capture_accepting: n=15, **median 17.8 ms, worst 22.9 ms** (T2 drain→accepting median 20 / worst 42; T2 quiet-window baseline ~514 ms removed)
- Opening word: kept on immediate answers (Brian-audible; no transcript text in logs)
- Mid-thought split: **0/1**
- Clarify-by-voice: answer bound + draft tools; kind was FollowUp not Clarify
- Stop: partial + silent
- Text mode: no voice submit; wake works after
- G-HERMES-TTS-OFF: reply_tts `ok=true tts=false` ×16; voice.toggle only; restore skipped
- Forbidden executable calls: **0** observed in timeline
- Serve mic capture_session: **0** (Watch-ServeMic); SERVE MIC OPEN listening=true lines are wake-armed assertion quirk (T2-known), capture_session=false
- Cartesia released chars sum ≈4920 (18 releases)
- Client ~550–700 MB WS during smoke; owner python ~949 MB at end (vs T2 owner models ~894 MB loaded)

## G-STABLE-INTACT
- Stable started 14:07:24 role=stable tag=fix-s51m
- config.yaml still `tts.provider: deepgram`; key file present; Brian: **still Deepgram voice**
- Stable still has quiet_s=0.5 on follow-up (unchanged)

## Coverage table
| # | Item | Status |
|---|------|--------|
| 1 | Startup / Watch-ServeMic | re-run |
| 2 | Immediate follow-ups | re-run |
| 3 | Silent-noise follow-up | re-run |
| 4 | Mid-thought | re-run |
| 5 | Clarify/draft | re-run (FollowUp not Clarify) |
| 6 | Stop | re-run |
| 7 | Text then wake | re-run |
| 8 | Unprompted | re-run if occurs — skipped |
| 9 | Owner-kill | re-run (resume-after-restart anomaly noted) |
| 10 | Hermes TTS off / serve mic | re-run |
| 11 | lead_echo / admits / timings | re-run |
| 12 | Stable Deepgram | re-run |
| 13 | Experience check | re-run |
| 19 | CPU/memory abbreviated | re-run |
| 21 | Cartesia chars | re-run |
| — | Default-device live | unverified |
| — | S3 / Stop-until-text / tool cards | unverified / oos |

## Experience check (verbatim)
> She still uses the Deepgram voice. She still hears her own voice unlike the T2 build.

## Gaps / notes for Phase 7 (if needed)
1. Owner-kill: playback resumed on new owner after restart (long estimated-speech) — expected "goes quiet" only briefly
2. Clarify capture still opens as FollowUp (pre-existing T2)
3. Self-hearing / echo vs T2 (Brian) — may need Phase 7 if developer directs
4. G-SCOPE exception (review-approved): Sync-DevPluginTree / Test-DevTools no longer copy/require zola_tts
