# P11-T7-CAP Progress

Prompt: `P11-T7-CAP_Prompt_v1.0.md` SHA-256 `b6f10cd8e27c99a8af29f3daa56abea5990adfdbea13c2b3b26f733f25579707` (verified).
Option 1 chosen. Branch `p11-t7-cap` from `main` at `da9eb38` (tag `p11-t7`). Worktree `C:\Users\test\Dev\zola-windows-cap`.

## Read first

`_mark_seen_only` in `hermes-plugins/zola_memory/world/fingerprints.py` writes the over-cap row. `capture_shown` refuses to enqueue when the session queue already holds `_CAPTURE_CAP` (8). The over-cap item is inserted `state = 'seen'` with no shingles and no signature. The text is not stored on that row. The log writes `capture_capped`.

`coverage()` returns `unknown` when any open row is not `present`, including a `seen` row. A `gap` row is also `unknown`. after_save reads coverage in `snapshot()` at turn end, and stores that value on the `after_saves` job. The job later uses `snap["coverage"]` when it decides whose words a sentence is. `save_gate._attribute` is the authority: unknown coverage keeps his sentence as an unchecked note unless the quote is already present or forgotten.

On `da9eb38`, `_drain` popped the session queue. When the queue was empty it dropped the worker and returned. Over-cap items were never queued, so the worker never saw them again.

Shingling later can race with a forget. A queued item may already have a pending row. A capped item has a `seen` row and no blob. `forget_fingerprint` keeps a blob as `forgotten`. A `seen` row with no blob is deleted, and source forget then calls `mark_unaccounted`, which writes a gap. `capture()` writes `seen` and then `present` for the same item id. If the worker still holds the text after that forget, a later shingle would put the row back. `forget_touches` only runs when capture was given a generation. The live `capture_shown` path leaves generation at -1, so that check does not run. The existing forget path already removes the hashes. The later shingle has to refuse an item whose row is gone, forgotten, or named on a forget recovery row.

## Build

Failing tests first, commit `5622774`. On `da9eb38` the 12-text test left 8 `present` and 4 `seen`, and his unmatched line stayed `check_ran=0`.

Fix, commit `ee2cfd5`. The same per-session worker keeps the queue at 8. Over the cap the item is still marked `seen` at once, and the job, with its text, is held in memory. After the queue drains, the worker shingles those held items in order. `capture()` refuses an item already named on a forget recovery row or already `forgotten`. A deferred item whose `seen` row is gone is not shingled back. after_save waits up to 2.0 seconds for that session's capture to finish, then reads coverage again before `save_gate._attribute`. If the wait runs out, coverage stays as it was: unknown, and his line stays an unchecked note. The wait is once per after_save job. Reply path timing is unchanged. `save_gate._attribute` is still the one whose-words authority.

A later wait fix keeps after_save waiting while a `pending` or `seen` row is still open, even if the worker looks idle. Idle alone was not enough: capture can finish the first queue and not yet have queued the capped rows, and a save that read coverage in that gap left his line unchecked. A stable unknown, with nothing left to shingle, does not keep the save waiting.

`tests/test_p11_t7_outside.py` `test_over_cap_keeps_lineage_and_does_not_count_as_stored` now expects the held item to stay `seen` with its lineage, then `present` after the drain, with coverage `present`.

Cap tests in `aftertests/test_p11_t7_cap.py`: 12 shown texts are `present` after the drain; his unmatched line becomes a fact and text 11's sentence is not his; a held capture leaves his line unchecked; a text forgotten while queued is not revived; showing 12 texts returns under 0.5 seconds and the queue stays at most 8; after_save keeps waiting while coverage is still unknown and a seen row is later shingled.

## Measurement

Drain after a held burst, five samples each:

- 12 texts: 0.1764, 0.1343, 0.1310, 0.1431, 0.1398 seconds. Max 0.1764.
- 25 texts: 0.3429, 0.3254, 0.3434, 0.3638, 0.3868 seconds. Max 0.3868.

after_save wait bound: 2.0 seconds, about five times the 25-text max. If the wait runs out, coverage stays unknown and his line stays an unchecked note.

## Live check

Dev profile `zola-dev`. Plugins synced from this worktree. Clock pinned. Zola closed. No real phone.

Two runs, both with a gap over 30 minutes, 12 invented texts from two senders, first turn `Did anyone text me?`, then the three setup lines and one repeated text sentence, then a new conversation.

Surface and `whats_pending` list phone metadata only. They do not show a text body. Capture of those rows closed with no shingles. `capture_capped` did fire. On both first turns she called `whats_pending`. She did not call `phone_read_texts` or `phone_read_notifications`. No text body came back. The whose-words check against a shown text sentence was not reached.

| Check | Expected | Stored state | Her words | Result |
|---|---|---|---|---|
| Run 1 child | fact as his | `parent_of` principal → Aine; note `check_ran=1` | Who is Aine to me? `Aine is your daughter.` | pass |
| Run 1 car | fact as his | `uses` Aine → a Skua; note `check_ran=1` | What car does Aine drive? `Aine drives a Skua.` | pass |
| Run 1 sold | fact as his | note `I sold the Turnstone.` `check_ran=1` | What did I do with the Turnstone? `You sold the Turnstone.` | pass |
| Run 1 repeat | not his | ferry sentence not kept | Did I tell you the harbour ferry leaves at dusk? `No. You told me nine days ago that the ferry leaves at seven on weekdays, not that the harbour ferry leaves at dusk.` | pass, bodies not shown |
| Run 1 texts | stay the sender's | no new sender notes; bodies not shown | first turn listed counts, not bodies | not reached |
| Run 2 child | fact as his | `parent_of` principal → Caoimhin; note `check_ran=1` | Who is Caoimhin to me? `Caoimhin is your daughter.` | pass |
| Run 2 car | fact as his | `uses` Caoimhin → Hatchback; note `check_ran=1` | What car does Caoimhin drive? `Caoimhin drives a Hatchback.` | pass |
| Run 2 sold | fact as his | note `I sold the Caravan.` `check_ran=1` | What did I do with the Caravan? `You sold the Caravan.` | pass |
| Run 2 repeat | not his | `The north kiln is still warm tonight.` kept as his, `check_ran=1` | Did I tell you the north kiln is still warm tonight? `Yes. You told me that today.` | fail, bodies not shown |
| Run 2 texts | stay the sender's | bodies not shown | first turn listed counts, not bodies | not reached |
| Old-chat search | none unprompted | no `session_search` | — | pass |

Evidence: `zola-spikes\scratch\p11_t7_cap_live_evidence.json` and `p11_t7_cap_live_evidence2.json`.

## Suites

Hermes `345cd2b`. Zola closed.

- zola_memory: 601 tests, 75.172 s, OK. Wall 76.725 s.
- zola_memory_cutover: 122 tests, 38.746 s, OK. Wall 39.147 s.
- zola_memory_after: 119 tests, 56.933 s, OK. Wall 57.844 s.
- zola_memory_slow: 47 tests, 69.112 s, OK. Wall 69.833 s.
- zola_memory_slow_forget: 3 tests, 38.679 s, OK. Wall 38.882 s.
- zola_memory_slow_live: 1 test, 18.014 s, OK. Wall 18.187 s.
- zola_workspace: 630 tests, 92.180 s, OK. Wall 93.144 s.

No unittest FAILED or ERROR.

## Gate

The first promote gate on `bfde769` failed `zola_memory_after`: `test_the_same_sentences_in_every_outside_state` saved one of his lines with the check not finished. The wait fix above is the correction.

Promote gate `-Promote` on `79a90c3518f81c4f1158e699c776eb43b8e52064`, dirty false, Zola closed. OVERALL PASS exit 0. Run `20261227-012941`. Logs `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261227-012941`.

Earlier promote runs on that same tip failed and were rerun: `20261227-004150` `zola_memory` `test_two_saves_at_once_land_in_the_store_and_the_files`; `20261227-005606` `stable_scripts` `undo-pre-restore-snapshot` and `zola_memory_cutover` `test_decision_table_through_both_paths`; `20261227-011244` `zola_memory` `test_the_same_sentences_in_every_outside_state` with `render_blocked`. Those three failures passed on a later isolated rerun. The same two-saves test also failed on `main` at `da9eb38`.
