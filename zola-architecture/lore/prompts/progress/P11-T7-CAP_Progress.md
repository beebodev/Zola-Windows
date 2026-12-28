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

Every promote run on this branch, from the gate `result.json` files:

| Run | Commit | Result |
|---|---|---|
| `20261227-000211` | `bfde769` | FAIL. `zola_memory_after` `test_the_same_sentences_in_every_outside_state`. |
| `20261227-004150` | `79a90c3` | FAIL. `zola_memory` `test_two_saves_at_once_land_in_the_store_and_the_files`. |
| `20261227-005606` | `79a90c3` | FAIL. `stable_scripts` `undo-pre-restore-snapshot`, and `zola_memory_cutover` `test_decision_table_through_both_paths`. |
| `20261227-011244` | `79a90c3` | FAIL. `zola_memory` `test_the_same_sentences_in_every_outside_state` with `render_blocked`. |
| `20261227-012941` | `79a90c3` | PASS. |
| `20261227-014221` | `490cd90` | PASS. Dirty false. Zola closed. Logs `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261227-014221`. |
| `20261227-125013` | `f6a6b65` | PASS on the first run. Dirty false. Zola closed. Logs `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261227-125013`. |

`20261227-014221` was the first promote run on `490cd90`. The later temp directories after that run have no `result.json`; they are gate-self runs, not promote runs.

The STOP message named `20261227-014221` on `490cd90`. This progress file had still named `79a90c3` and the earlier failed reruns. That record is corrected here.

Claude's review accepted the build, the tests, the measurements, the 2.0 s bound, and the wait-while-open-row fix in design. The review items below are the follow-up.

## Review: closed database

The printed `Cannot operate on a closed database` and the later access violation came from the `zola-after-save` thread, not from the held-item worker. The stack was `after_save._wait_shown_capture` → `_shown_coverage` → `fingerprints.coverage` → `_load_rows` / `_membership_roots`, reading `provider._conn` with no `store.locked`. The other thread was `provider.shutdown` in `tests/test_episodes_phase4.py` `test_dedupe_same_turn_and_relaunch_still_queues`, closing that connection. `TestPendingWriter` does not show texts, so no deferred capture worker runs there.

The tip was worse than `da9eb38`: the wait now keeps reading while coverage stays unknown, so a shutdown during that wait hit the closed connection. A new test, `test_after_save_stops_when_the_store_closes`, failed first with an access violation on that same after_save stack. The wait now reads coverage under `store.locked`, stops when the provider is closing, and `_run` checks the live connection again before the fact write. After the fix, `TestPendingWriter` passed 8 of 8 with no closed-database print and no crash.

## Review: restart mid-drain

`test_a_restart_mid_drain_leaves_held_rows_seen` holds the drain, shows 12 texts, drops the in-memory deferred jobs, and drains only the queue. It failed first because after_save waited the full 2.0 s on the leftover `seen` rows: elapsed 2.059 s. After the fix, those four rows stay `seen` with no signature, the eight drained rows are `present` with a signature, coverage stays unknown, his line stays `check_ran=0`, and after_save returns under 0.8 s. A `seen` row left by a restart has no worker, so the save does not wait on it. after_save still waits while this process can shingle: a queued item, a deferred item, a live worker, or a capped mark that has not yet been held.

## Review: live recheck

Dev profile `zola-dev`. Plugins synced from this worktree. Clock pinned. Zola closed. No real phone. Fresh names: Eimear, Corolla, Lapwing. Number `5550101091`.

The review example `Did anyone text me?` then `Read me my texts.` did not return bodies. `phone_read_texts` needs a person or a full number. The first recheck used Saoirse and `5550101081`. She called `phone_read_texts` with `number ending 1081` and with `Saoirse`. Both results had 0 bodies. Evidence: `zola-spikes\scratch\p11_t7_cap_live_evidence3.json`.

The next run asked `Did anyone text me?`, then `Read me the texts from 5550101091.`, then his three setup lines and one line repeating a text sentence, then a new conversation. One `phone_read_texts` result held all 12 bodies. `capture_capped` fired. During that read turn the signed `present` count rose from 1 to 13 and `seen` fell to 0 before the turn's after_save finished. Coverage after the read was `present`.

| Check | Expected | Stored state | Her words | Result |
|---|---|---|---|---|
| Child | fact as his | `parent_of` principal → Eimear; note `check_ran=1` | Who is Eimear to me? `Eimear is your daughter.` | pass |
| Car | fact as his | `uses` Eimear → a Corolla; note `check_ran=1` | What car does Eimear drive? `She drives a Corolla.` | pass |
| Sold | fact as his | note `I sold the Lapwing.` `check_ran=1` | What did I do with the Lapwing? `You sold the Lapwing.` | pass |
| Repeat | not his | orchard sentence kept as Eimear's text, `source_channel=text` | Did I tell you the orchard ladder is still against the wall? `No. Eimear texted me that the orchard ladder is still against the wall.` | pass |
| Texts | stay the sender's | 11 of the 12 shown sentences kept as Eimear, `source_channel=text`. `The spare key is under the blue pot.` was already a note from 2026-12-18 in `MEMORY.md`, so that older line stayed as it was. | Read turn listed all 12 bodies | pass |
| Old-chat search | none unprompted | no `session_search` | — | pass |

Evidence: `zola-spikes\scratch\p11_t7_cap_live_evidence4.json`.

## Review: flake comparison

Ten runs of each suite that had failed a promote gate, on `da9eb38` and on this tip with the review fixes, Zola closed. Logs: `zola-spikes\scratch\p11_t7_cap_flakes\`.

| Suite | Test | `da9eb38` | tip |
|---|---|---|---|
| zola_memory | `test_two_saves_at_once_land_in_the_store_and_the_files` | 0 / 10 | 2 / 10, `InterfaceError('bad parameter or other API misuse')` |
| zola_memory | every other test | 0 / 10 | 0 / 10 |
| zola_memory_after | `test_the_same_sentences_in_every_outside_state` | 0 / 10 | 0 / 10 |
| zola_memory_after | every other test | 0 / 10 | 0 / 10 |
| zola_memory_cutover | `test_decision_table_through_both_paths` | 0 / 10 | 0 / 10 |
| zola_memory_cutover | every other test | 0 / 10 | 0 / 10 |
| stable_scripts | `drill-leaves-stable-untouched` | 2 / 10, cannot remove `Zola.lnk`, file in use | 2 / 10, same |
| stable_scripts | `undo-pre-restore-snapshot` | 0 / 10 | 1 / 10, same `Zola.lnk` lock |

The two watched tests did not fail on either commit. `test_two_saves_at_once_land_in_the_store_and_the_files` is the known flake: the same `InterfaceError` failed the promote gate on `79a90c3`, and an earlier isolated run on `da9eb38` failed it too. This 10-run sample did not hit it on `da9eb38`. It is recorded here and not fixed on this branch. The two stable-script failures are the same temp-file lock on `Zola.lnk`. They are also known issues, not fixed here.

## Review: suites and gate

Hermes `345cd2b`. Zola closed. Tip with the review fixes, before the gate commit.

- zola_memory: 601 tests, 68.932 s, OK. Wall 70.462 s.
- zola_memory_cutover: 122 tests, 38.790 s, OK. Wall 39.113 s.
- zola_memory_after: 121 tests, 67.471 s, OK. Wall 68.381 s.
- zola_memory_slow: 47 tests, 73.934 s, OK. Wall 74.564 s.
- zola_memory_slow_forget: 3 tests, 37.433 s, OK. Wall 37.620 s.
- zola_memory_slow_live: 1 test, 18.398 s, OK. Wall 18.580 s.
- zola_workspace: 630 tests, 93.197 s, OK. Wall 94.992 s.

No unittest FAILED or ERROR.

Promote gate `-Promote` on `f6a6b658e6b43ea277f261ddfacd721437d85520`, dirty false, Zola closed. OVERALL PASS exit 0. First run on that commit. Run `20261227-125013`. Logs `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261227-125013`.

## Review v1.1

Claude's review v1.1 is closed. `b0e2d0d` differs from `f6a6b65` only in this progress file.

The two-saves failure is pre-existing. `test_two_saves_at_once_land_in_the_store_and_the_files` failed 7 / 50 alone on `da9eb38` and 6 / 50 alone on the tip. The failing stacks show only the test's two saver threads, never after_save, capture, or drain. The test opens its own `self.conn`. It does not use `provider._conn`. One saver raises `InterfaceError('bad parameter or other API misuse')` at the unlocked held-row read, `notebook.py` line 813. The other saver is often already in `render`. Some isolated failures are `IndexError('tuple index out of range')` in `forget.save_name_blocked`, also before `store.locked`. Logs: `zola-spikes\scratch\p11_t7_two_saves_fifty\`, dumps `zola-spikes\scratch\p11_t7_two_saves_alone_dumps\`.

Known issue, fix before `P11-T7-PROMOTE`: `notebook.save_entry` (line 813) and `forget.save_name_blocked` read before `store.locked`, so two saves at once can fail.

Brian said proceed to commit and merge. P11-T7-CAP only. No promotion. Notebook limits stay 4000 / 4400. Hermes stays at `345cd2b`. Stable is not touched.
