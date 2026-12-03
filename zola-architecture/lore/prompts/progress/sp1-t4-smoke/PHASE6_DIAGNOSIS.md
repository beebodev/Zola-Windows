# SP1-T4 Phase 6 — log-only diagnosis (re-test stopped after Q4)

**Session:** `20261203_075132_e2ebd7` · system_prompt_hash `5312eab1…` (firm (A) present) · generation `a279552f47a09b3f`  
**Brian:** re-test stopped after Q4 — *"I've gotten through Q4 and still no speech. I don't want to continue the testing if we know it isn't working."*  
**Part A re-test:** **0/4** (Q5 not run). Firm wording. No further Brian testing.

Hermes pin (read-only): `345cd2b`.

---

## 1. Four re-test turns (fields only)

| Q | first tool-round msg id | state.db `content_len` | `message.delta` before first `tool.start` | owner `text_in` bytes before tool | flush held | speak before wait | tool→sound ms |
|---|-------------------------|------------------------|-------------------------------------------|-----------------------------------|------------|-------------------|---------------|
| 1 calendar | 676 | **0** | **0** | 0 | 0 | n | 8609 |
| 2 email | 684 | **0** | **0** | 0 | 0 | n | 11419 |
| 3 weather (tool turn) | 694 | **0** | **0** | 0 | 0 | n | 3358 |
| 4 dentist | 698 | **0** | **0** | 0 | 0 | n | 3775 |

`message.delta` before `tool.start` inferred from: empty `content`, owner `text_in` pre-tool = 0, and client `submit_to_first_delta_ms` aligning with post-tool speech (not pre-tool).

---

## 2. Hermes model path (pin `345cd2b`) — commentary before `function_call`

When the Responses API returns a `message` with `output_text` **before** a `function_call` in the same response:

- If `phase` is **`commentary`** (or `analysis`): text is **not** streamed as `message.delta` and is **not** stored in `messages.content`. It is routed to the reasoning channel; the raw item is kept in `codex_message_items` (`agent/codex_responses_adapter.py:967-982`; stream path `agent/codex_runtime.py:637-658`, commentary → `on_reasoning_delta` when no commentary consumer, else `on_commentary_message` at item done `:698-701`).
- Unphased / `final_answer` text before a call **would** be `message.delta` and `content` (`codex_runtime.py:650-658`; adapter `:977`).
- `display.show_commentary` (default **true**, `hermes_cli/config_defaults.py:854-856`; applied `agent/agent_init.py:1159-1161`; gate `codex_runtime.py:976-978`) only chooses **`message.interim`** vs `reasoning.delta` for commentary. It does **not** promote commentary to `message.delta` / `content`. Dev `config.yaml` has no override (defaults).
- Windows client handles `message.delta` only (`ChatSocket.cs:751`); no `message.interim` speech path (same gap noted Phase 2).

**Raw item-type log:** Hermes does **not** log a raw Responses item-type dump (`codex_runtime.py:732-737` ignores unknown events with no type list).

**Stored type order per first tool-round** (from `codex_reasoning_items` + `codex_message_items` + `tool_calls` — types only):

| Q | types |
|---|-------|
| 1 | `reasoning`, `message(phase=commentary)`, `function_call:tool_search` |
| 2 | `reasoning`, `message(phase=commentary)`, `function_call:tool_search` |
| 3 | `reasoning`, `message(phase=commentary)`, `function_call:web_search` |
| 4 | `reasoning`, `message(phase=commentary)`, `function_call:tool_call` |

---

## 3. Conclusion

**(b)** — the model writes pre-tool text (`output_text` on `message` with `phase=commentary`); Hermes does not put it on `content` / `message.delta` (commentary routing). Flush emptied correctly on empty spoken buffer.

**Not (a)** at the API/item layer: each of the four first tool-rounds has a commentary `output_text` in `codex_message_items` while `content_len=0`.

### KI-SP1-PRETOOL options (no hard-coded / injected phrase)

- **(a)-style later:** prompt/model so the line is unphased / `final_answer` content (not `commentary`).
- **(b):** no Hermes setting promotes commentary → `message.delta`/`content`; `display.show_commentary` only toggles interim vs reasoning. **Later conversation layer:** speak or forward `message.interim` (or equivalent) into the owner before `tool.start`. Brian decides later.
