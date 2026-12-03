# SP1-T4 Phase 5 — Part A failure diagnosis

**Tip:** `2673373` · Session `20261202_154208_abd9a3` · Started after SOUL copy  
**Brian (verbatim):** "She never spoke before lookup." · **0/5** speaks-before-wait  
**No fixes applied.**

## D1 summary

All five lookup turns classify as **(1) no pre-tool text from the model.**

- Client: `text_in` before first `tool.start` = 0 bytes on every turn.
- Flush: sent on each voice `tool.start` (empty buffer → nothing synthesized).
- Serve `state.db`: tool-round assistant `content_len=0` for every lookup tool call; text only on the post-tool final message.
- speaking_started always after tools (tool→sound median ~3378 ms, worst 6262 ms).

## D2

SOUL (A)+(B) are in the built system prompt (hash `084f9082…`).  
Hermes `TOOL_USE_ENFORCEMENT_GUIDANCE` (`prompt_builder.py:317-326`) is also in that prompt and pushes immediate tool calls.  
**Recommend:** per-turn spoken note (option A). Brian decides.

## D3

N/A (not classes 2–4).

## Also

- Rundown: no unread; not a list.
- Text mode: normal (Brian).
- Experience checklist + stable start/speak: pending at this STOP.
