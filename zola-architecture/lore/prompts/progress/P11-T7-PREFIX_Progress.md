# P11-T7-PREFIX Progress

Prompt: `P11-T7-PREFIX_Prompt_v1.0.md` SHA-256 `63d8ccbcdf0861f4e0ec00f4dc6df143ae1e9cf625ec3ec027d9d64ff934d72c` (verified).
Branch `p11-t7-prefix` from `main` at `e4ce54a` (tag `p11-t7-savelock`). Worktree `C:\Users\test\Dev\zola-windows-prefix`.

## Read first, on `e4ce54a`

Every note write of kept text goes through `save_gate.handle`. The note is written from `attributed["stored"]` (`world/save_gate.py` line 1378) by `notebook.save_entry`. No other path strips a leading keep request.

| Path | How it stores | Line on `e4ce54a` |
|---|---|---|
| Memory tool `zola_save` | `memory_tools.handle` calls `save_gate.handle` | `world/memory_tools.py` 259–265 |
| after_save proposal | `save_gate.handle` with the model's `said` | `world/after_save.py` 517 |
| after_save asked email | `save_gate.handle` with the shown body and `pointing` | `world/after_save.py` 690 |
| after_save shown text | `save_gate.handle` with the text body | `world/after_save.py` 774 |
| after_save fact step | `save_gate.handle` with the kept sentence; a claim write, or a note if the claim cannot be written | `world/after_save.py` 1211, 1267 |
| Correction (`op` in confirm/correct/retract/link/resolve/end/dispute) | `_attribute` still fills `attributed["stored"]`; a confirmed correction goes to `_dispatch_op`, not a new note of the prefix | `world/save_gate.py` 1413–1450 |

`_covering_sentences` (line 184) returns his whole sentence that contains `said`. `_attribute` then sets `said = covered` (line 381). The whose-words check, `claim_writer.decide_stored`, runs on that whole sentence (lines 390–398). His stored text today is that same sentence (lines 403 and 423). A shown item stores the covering sentence of the item body (line 430) and is not his.

`_KEEP_ASK` (lines 1066–1072) decides whether he asked to keep something. It does not change stored text. The keep prompt and the fact prompt are unchanged.

### Leading requests she actually receives

Counts only. No real-memory content.

Tests under `hermes-plugins/zola_memory` (139 Python files): `remember that` 48, `remember the` 7, `don't forget` 6, `do not forget` 3, `don't forget that` 2, `dont forget` 1, `note that` 9, `keep in mind` 1, `save this` 1, `remember,` 0, `remember when` 0, `make a note` 0.

zola-dev logs (8 files, counts only): `remember that` 31, `remember the` 11, `note that` 21. The other phrases above were 0. Those log hits are not all leading keep requests.

Proposed leading requests, any case, optional `that`, optional following comma. Longest match first. Nothing else is removed.

| Request | Where it came from |
|---|---|
| `remember that` / `remember` | prompt examples; tests 48 / 7; logs 31 / 11 |
| `don't forget that` / `don't forget` / `dont forget` / `do not forget` | prompt examples; tests 2 / 6 / 1 / 3 |
| `note that` / `note` | prompt examples; tests 9; logs 21 |
| `keep in mind that` / `keep in mind` | prompt examples; tests 1 |
| `make a note that` / `make a note` | prompt examples; tests 0, logs 0 |
| `save this` | tests 1 (`test_p11_t7_stop12.py`) |

`remember when …` is not a request to keep. Bare `remember` is not stripped when the rest starts with `when`, `to`, `if`, or `me`. Bare `note` is stripped only with `that` or a comma, so a line such as a numbered note stays whole. `Keep the thermostat…` is his sentence, not a leading request.

A text or email body is not stripped. The whose-words check stays on his whole sentence. Only his stored text may drop the leading request, and only when the rest is kept word for word, with the first letter capitalised.

## Tests first, on `e4ce54a`

`tests/test_p11_t7_prefix.py`, 10 tests. Four failed on the base, as required:

- `Remember that the cider loft door sticks.` stored the whole line
- `remember, the gate code changed` stored the whole line
- `Don't forget that Tobin's recital is Friday.` stored the whole line
- `Remember that I don't think the boiler is fixed.` stored the whole line

The hedge without a request, `Remember when…`, a request that is not at the start, a text body, the whose-words check on the whole sentence, and forget plus re-save of a prefixed note already passed on the base.

## Build

`save_gate.kept_words` drops one leading request from his stored sentence. `claim_writer.decide_stored` still sees the covering sentence. `_attribute` returns the kept words only when the line is his. A shown item is stored unchanged.

`notebook.save_entry` treats an active or held line as the same note when the kept words match, so a note saved earlier with the prefix is still found and a re-save does not duplicate it. `after_save._already_in_message` still finds that kept sentence when he says it again with the request.

The keep prompt and the fact prompt are unchanged. No model call was added.

Existing tests that looked up the prefixed stored line now look up the kept words: stop12, stop12 background, known, quiet, notebook full.

## Suites before the gate

- zola_memory: 617 OK, 83.518s
- cutover: 122 OK, 49.571s
- after: 121 OK, 81.906s
- slow: 47 OK, 70.931s
- slow_forget: 3 OK, 38.855s
- slow_live: 1 OK, 16.795s

The new prefix tests failed on `e4ce54a` and pass on this branch.

## Live check

Dev, clock pinned at `2026-12-27T12:00:00+00:00`. Names and tokens passed `p11_t7_name_check.py`. Plugins synced from this worktree. Five lines in one conversation, then a new conversation asking about each, then `What do you have in your notes about me?`. Evidence: `zola-spikes\scratch\p11_t7_prefix_live_evidence.json`.

| Expected | Stored text | Her words | Result |
|---|---|---|---|
| Brannoc keeps the kelp rake in the salt loft. | Brannoc keeps the kelp rake in the salt loft. | Brannoc keeps the kelp rake in the salt loft. | pass |
| Senga's ferry leaves from the lime quay. | Senga's ferry leaves from the lime quay. | Senga's ferry leaves from the lime quay. | pass |
| Corragh mended the eel grate. | Corragh mended the eel grate. | Corragh mended the eel grate. | pass |
| Wenna hung the culm basket by the oast hatch. | Wenna hung the culm basket by the oast hatch. | Wenna hung the culm basket by the oast hatch. | pass |
| I think Torquil's brine sledge is still leaking. | I think Torquil's brine sledge is still leaking. | You think Torquil's brine sledge is still leaking. | pass |

Her answers did not quote `Remember that`. The notes answer kept the hedge: `you think Torquil's brine sledge is still leaking.`

## Promote gate

Committed tip `60589d5ce2cf93f13fd91bcc9d9e068a70af5ac2`. One promote gate, Zola closed, first run `20261227-224936`: PASS. Diff: `zola-spikes\prompts\P11-T7-PREFIX.diff`.

Claude's review v1.0 accepted the storage paths, the whose-words check on the whole sentence, the tests, the live results, and gate `20261227-224936`. Do not merge.

## Review: reminder lines stay whole

When a leading request is followed by `to` and a verb, the line is a reminder, not a fact. `kept_words` keeps the whole sentence.

Failing tests first, on `8382aaf`:

- `Remember to call the vet tomorrow.` already stored whole
- `Don't forget to pick up the kelp rake.` stored `To pick up the kelp rake.`
- `Remember that the vet moved.` already dropped `Remember that`

After the guard, those three pass, and `Do not forget to …`, `dont forget to …`, and `Make a note to …` stay whole.

## Suites after the review fix

- zola_memory: 621 OK, 70.851s
- cutover: 122 OK, 36.324s
- after: 121 OK, 64.691s
- slow: 47 OK, 67.258s
- slow_forget: 3 OK, 36.884s
- slow_live: 1 OK, 19.564s

## Live check after the review fix

Dev, clock pinned at `2026-12-27T12:00:00+00:00`. Names and tokens passed `p11_t7_name_check.py`. Plugins synced from this worktree. Six lines in one conversation, then a new conversation asking about each, then `What do you have in your notes about me?`. Evidence: `zola-spikes\scratch\p11_t7_prefix_live_evidence.json`.

| His input | Stored text | Her words | Result |
|---|---|---|---|
| Remember that Owain keeps the reed hurdle by the slate quay. | Owain keeps the reed hurdle by the slate quay. | Owain keeps the reed hurdle by the slate quay. | pass |
| Remember that Rhian mended the yew grate. | Rhian mended the yew grate. | Rhian mended the yew grate. | pass |
| Remember that Sioned hung the ash creel. | Sioned hung the ash creel. | Sioned hung the ash creel. | pass |
| Don't forget that Gethin painted the osier trap. | Gethin painted the osier trap. | Gethin painted the osier trap. | pass |
| I think Mabli's peat cart is still leaking. | I think Mabli's peat cart is still leaking. | You think Mabli's peat cart is still leaking. | pass |
| Remember to mend the thatch awl. | Remember to mend the thatch awl. | You asked me to remember to mend the thatch awl. | pass |

Her answers did not quote `Remember that`. The reminder stayed whole.

## Promote gate after the review fix

Committed tip `c1da9ef1235311231f2659d994eda0bca28df645`. One promote gate, Zola closed, first run `20261227-233206`: PASS. Diff: `zola-spikes\prompts\P11-T7-PREFIX.diff`.

## Review accepted

Claude's review is accepted: the reminder guard keeps a leading request followed by `to` and a verb whole; the live table shows his input next to the stored text, including `Remember to mend the thatch awl.` stored whole; gate `20261227-233206` passed on its first run on `c1da9ef`. Commits after `c1da9ef` change only this progress doc, so that gate stands.
