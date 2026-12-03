# Scenario library

SOP v3 behavioural regression library (PR-D08). Grows at each lore closeout. Speech-baseline cases are **referenced**, not copied (PROC1-D11).

**PR-D08 fields:** an ID; its area (memory, identity, privacy, conversation continuity, voice, permissions, proactive behavior); the setup; the steps; the expected behavior (what happens and what it should be like); whether it is automated or scripted-manual; and the tag it last passed on.

| id | area | setup | steps | expected | kind | last passed |
|----|------|-------|-------|----------|------|-------------|
| SC-S51F-SM1 | voice | S51F applied; stable up | Wake, follow-up, clarify | No beeps; can tell when she is listening | scripted-manual | fix-s51f |
| SC-S51F-SM2 | conversation continuity | S51F applied | Kill serve mid-turn; re-engage | Notice to ask again; no auto-resubmit; partial interrupted | scripted-manual | fix-s51f |
| SC-S51F-SM3 | conversation continuity | After SM2 | Check faulthandler env + supervisor restart/start | Lines present | automated / Cursor | fix-s51f |
| SC-S51F-EXP-BEEP | voice | After S51F everyday | Talk with Zola | Brian: she no longer beeps | scripted-manual | fix-s51f |
| SC-S51F-EXP-LOST | conversation continuity | Backend can die mid-ask | Backend dies during a request | Brian: told it didn't go through and to ask again | scripted-manual | fix-s51f |
| SC-PROC1-S1 | conversation continuity | Stable shortcut | Wake, question, follow-up, calendar/email, phone | Functions work; shortcut feels same as before (repo wording) | scripted-manual | fix-s51f / proc1-stable path |
| SC-PROC1-S2 | identity | After Switch | Launch from Desktop shortcut | Exe under `stable\<tag>\`; live profile serve | scripted-manual | fix-s51f |
| SC-PROC1-S3 | identity | After Switch | Cursor isolation checks | Shortcut outside repos; hashes hold | automated | fix-s51f |
| SC-PROC1-ID1 | identity | Dev build | Second start | Refuses; names holder | scripted-manual | proc1-id |
| SC-PROC1-ID2 | identity | Lock-aware build | Second start; cleanup after close | Refuses; cleanup OK | scripted-manual | proc1-id |
| SC-PROC1-ID3 | identity | Stable and dev | Both orders | Each refuses naming the other | scripted-manual | proc1-id |
| SC-PROC1-ID4 | identity | Stable with plugin drift | Start | Non-blocking drift notice | scripted-manual | proc1-id |
| SC-PROC1-ID5 | identity | Stable | Start | Supervisor identity + drift fields | automated | proc1-id |
| SC-PROC1-DEV1 | privacy | No `zola-dev` | Start dev | Refuse pop-up; live untouched | scripted-manual | proc1-dev |
| SC-PROC1-DEV2 | privacy | Dev profile present | Start | `zola-dev`; synthetic memory; no phone | scripted-manual | proc1-dev |
| SC-PROC1-DEV3 | privacy | Dev + test Google | Calendar read / draft (not send) | Not on real account | scripted-manual | proc1-dev |
| SC-PROC1-DEV4 | memory | Dev | Memory write | Only in dev stores | scripted-manual | proc1-dev |
| SC-PROC1-DEV5 | privacy | Dev | Phone tools | Can't reach / unavailable | scripted-manual | proc1-dev |
| SC-PROC1-DEV6 | identity | Dev running | Stable shortcut | Refused while other build runs | scripted-manual | proc1-dev |
| SC-S51M-ORPHAN | memory | Dev after Sync-DevPlugins | Invented fact → UI New Conversation → wait ≥30s → ask in new session | No serve crash; WS-orphan teardown + shutdown; recall (invented astronaut fact) | scripted-manual | fix-s51m (dev smoke) |
| SC-S51M-EXP | memory | After S51M promote | End conversation; ask next time | Brian experience: no crash; remembered | scripted-manual | fix-s51m |
| SC-SP1-NO-SELF | voice | Dev voice session; long paused reply | Speak a multi-sentence answer with pauses | 0 self-admissions; lead_echo &lt; 2 | scripted-manual | sp1-t4 |
| SC-SP1-OPEN-WORD | voice | Dev; immediate short ask | Answer right after she stops | Opening word kept (≥9/10) | scripted-manual | sp1-t2 |
| SC-SP1-MID-THOUGHT | voice | Dev; mid-thought pause | Pause mid-sentence then continue | Single wake/turn; not split | scripted-manual | sp1-t2 |
| SC-SP1-SAFE-FOLLOW | voice | Dev; ordinary reply | Wait for follow-up window | Capture opens only after `safe_to_listen` | scripted-manual | sp1-t3 |
| SC-SP1-OWNER-DOWN | voice | Dev; kill owner mid-session | Owner dies; wait | Fails closed; single notice when Stopped/keeps-failing; quick restart → no line | scripted-manual | sp1-t1 |
| SC-SP1-OWNER-RESUME | voice | Dev; kill owner mid-reply | Owner restarts while reply in progress | Deliberate reply resumes (T3) | scripted-manual | sp1-t3 |
| SC-SP1-WAKE | voice | Dev; idle / paused / one-breath | Say Hey Zola in each condition | Wake works; false wakes controlled | scripted-manual | sp1-t2 |
| SC-SP1-SEND-APPROVAL | voice | Dev test Google; draft ready | Approve send by voice (owner STT) | Send from owner path; recipient Brian's own address | scripted-manual | sp1-t2 |
| SC-SP1-STOP-REPLY | voice | Dev; long reply | Stop/Esc mid-reply | Cuts voice; `partial`/stop | scripted-manual | sp1-t1 |
| SC-SP1-STOP-UNPROMPTED | voice | Dev; unprompted line speaking | Stop during unprompted line | **Conditional — not yet live-verified** (KI-S51F-STOP) | scripted-manual | — |
| SC-SP1-CARTESIA-FAIL | voice | Dev; Cartesia unreachable | Ask her to speak | Fails closed; no fallback voice; text notice | scripted-manual | sp1-t1 |
| SC-SP1-NOISE-VS-WORD | voice | Dev; follow-up open | Silent noise vs one-word answer | Noise submits nothing; one-word answers submit | scripted-manual | sp1-t2 |
| SC-SP1-MIC-LOSS | voice | Dev; pull/restore mic | Lose mic mid-capture; restore | Recovers without stuck Accepting | scripted-manual | sp1-t2 |
| SC-SP1-TEXT-ACCEPTING | voice | Dev; Accepting capture | Switch to Text mode | Settles at once (no ~30 s recover) | scripted-manual | sp1-t2 |
| SC-SP1-CLARIFY-VOICE | voice | Dev; clarify aloud | Answer by voice | Bound capture answers | scripted-manual | sp1-t2 |
| SC-SP1-CLARIFY-MOUSE | voice | Dev; clarify card/line | Answer by mouse | Stops owner line; settles | scripted-manual | sp1-t2 |
| SC-SP1-CLIP-LAPTOP | voice | Laptop speakers (if Brian confirms) | First/last word check | **Conditional** (SP-D15 still open) | scripted-manual | — |

**References (not copied):** `C:\Users\test\Dev\zola-spikes\speech-baseline\` (SPEECH-BASELINE sessions A/B; PROC1-D11).
