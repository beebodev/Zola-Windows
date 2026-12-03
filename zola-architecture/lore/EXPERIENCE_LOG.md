# Experience log

SOP v3 (PR-D04). Brian's lived experience with Zola, in his words. Required input to the next audit. Brian (PR-D04): "No fixed minimum. I can decide when I've used a feature enough to judge it."

| date | track | Brian (verbatim) |
|------|-------|------------------|
| 2026-11-09 | S51F-FIX | she no longer beeps at me. |
| 2026-11-09 | S51F-FIX | If her backend dies while I'm asking something, I'm told it didn't go through and to ask again |
| 2026-11-10 | PROC1-STABLE | SM-S1 is passed.  All functions worked and starting the app from the shortcut feels teh same as before. |
| 2026-11-10 | PROC1-ID | If I start Zola twice, the second one tells me which Zola is already running and leaves her alone. |
| 2026-11-13 | PROC1-DEV | I can try things in a dev Zola with made-up data and my test Google account, and my real Zola, data and phone aren't touched. |
| 2026-11-13 | PROC1-GATE | Works as expected |
| 2026-11-15 | S51M-FIX | When a conversation ends, Zola doesn't crash, and what I told her is still remembered next time. |
| 2026-11-15 | S51M-FIX (dev smoke) | She recalled that I used to be an astronaut. |
| 2026-11-30 | SP1-T0 | There were no clipped responses this time. |
| 2026-11-30 | SP1-T1 | Julia is the new voice. She doesn't interrupt herself. She starts responding as soon as text appears. |
| 2026-12-02 | SP1-T2 | Hey Zola is more responsive. She does not hear herself. I can answer right away and she gets my first word. She waits for pauses, but there is a limit. She picks up on background noises as words if I'm not actively speaking. |
| 2026-12-02 | SP1-T2 (7b) | The coughs passed in the final run. None of my coughs were picked up. |
| 2026-12-02 | SP1-T3 | Nothing felt different from the T2 build except the owner kill continued after recovery. I don't have a problem with that. |
| 2026-12-03 | SP1-T4 / release | She sounds like she is speaking to me. Some longer answers from lookups seem a little more like reading, but that is normal I guess. |

Notes:
- STABLE row uses the **repo** wording from `PROC1-STABLE_Progress.md` (appendix paraphrase differs).
- Dev-smoke astronaut fact is invented (G-PRIVACY).
- T0 clipped-responses line recorded as **not attributable to T0** (SOURCE: SP1-LORE appendix C / T0 progress).
- T2 (7b) coughs: noise filter switched on Claude's instruction on Brian's behalf; this row is **result-based confirmation**, not a stated decision (G-EVIDENCE).
- T4: all four phase statements confirmed (talking-with-me; T1 no self-answering; T2 first word; Hey Zola).
