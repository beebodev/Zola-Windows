# P11-T7-SAVELOCK Progress

Prompt: `P11-T7-SAVELOCK_Prompt_v1.0.md` SHA-256 `a23bdcaa17a7d5ebaac9de73cb7f68089e1560fd1f772a7fad667889bcefed95` (verified).
Branch `p11-t7-savelock` from `main` at `b622db1` (tag `p11-t7-cap`). Worktree `C:\Users\test\Dev\zola-windows-savelock`.

## Audit on `b622db1`

`store.open_store` shares one connection (`check_same_thread=False`). `store.locked` takes the process `RLock`, then that connection's `RLock`. Both are re-entrant. `render` already says so: a caller that holds the lock can call `render`.

The provider connection is the shared one. Threads that can reach it: the memory tool (save, kept-today, undo, forget), `zola-after-save`, startup, and a capture worker when tests bind `_CAPTURE_CONN`. Live capture sets a home and opens its own connection, so those touches are a different connection. A second connection is still the same database file; the crash in the two-saves test is two threads on one connection object.

Sites below touch that shared connection and can run while the calling thread does not hold `store.locked`. Helpers that run only under a caller that already holds the lock are marked that way. Line numbers are `b622db1`.

### Save

| File | Line | What | Threads |
|---|---|---|---|
| `forget.py` | 4742, 4746 | `save_name_blocked` reads suppression and archived names | memory tool, after_save |
| `notebook.py` | 795 | `save_entry` calls `save_name_blocked` before the lock at 837 | memory tool, after_save |
| `notebook.py` | 813 | held-row SELECT before the lock | memory tool, after_save |
| `save_gate.py` | 245, 440, 448, 455, 507, 550, 556, 575, 668, 747, 836, 859, 873, 899, 907, 928, 955, 1008, 1492 | claim and name reads, generation reads, `resolve_spoken` | memory tool, after_save |
| `save_gate.py` | 475, 478, 480, 492, 494 | `meta_get` / `meta_set` for the pending ask, then commit | memory tool, after_save |
| `identity.py` | 745, 758, 771 | `resolve_spoken` | memory tool, after_save |
| `identity.py` | 322, 328, 344 | `propose_entity` writes; `save_entry` calls it under the write lock, `save_gate._entity` calls it unlocked | memory tool, after_save |
| `forget.py` | 663 | `get_consolidation_generation` | memory tool, after_save, forget |
| `store.py` | 851, 856 | `meta_get`, `meta_set` | every path that reads or writes meta |
| `after_save.py` | 907, 962, 975, 1008, 1056, 1065, 1080, 1095, 1109, 1124, 1137, 1161, 1261 | job reads and some writes (`_link_shown_name` commits) outside the later lock | after_save |
| `after_save.py` | 506, 769 | `_already` is called while after_save already holds the lock | after_save |
| `claim_writer.py` | 221, 227, 270, 278, 288, 429, 450, 456, 858, 867, 880, 889 | coverage, counts, undo reads | memory tool, after_save |
| `notebook.py` | 955, 991, 1013 | `latest_note_stamp`, `drop_session_text`, `undo_last` read before their write lock | memory tool, after_save |
| `notebook.py` | 448 | `kept_on` | memory tool |

after_save note writes take `store.locked` around `save_gate.handle` (line 496). `save_entry` then calls `render`, which takes the same lock again. That nest already works because the lock is re-entrant. `_keep_asked_email` calls `save_gate.handle` at line 690 with no lock.

### Forget

| File | Line | What | Threads |
|---|---|---|---|
| `forget.py` | 3807 | `resume_recovery` SELECT; fold and purge take the lock, this read does not | forget, startup |
| `forget.py` | 3983, 1843 | erase reads the entity name and alias hashes before the write lock | forget |
| `forget.py` | 2172 | `apply_entity_proactive_forget` reads the entity name after the write lock is released | forget |
| `forget.py` | 4762, 4766 | `active_claim_texts`, `claim_is_active` | forget, memory tool |
| `forget.py` | 605, 611 | `_load_pending` | forget, consolidation |
| `forget.py` | 707, 721 | `begin_consolidation`, `can_commit` | consolidation |
| `phrase_scope.py` | 32, 59, 62, 70, 102, 430, 437, 450, 502, 518, 537, 565, 567, 574, 588, 674, 744, 751, 836 | forget-tool reads before `journaled_apply` | memory tool |
| `forget.py` | 4042 onward | `_apply_scope_locked` and the scope writers run under `apply_scope`'s lock | forget |
| `fingerprints.py` | 1192 onward | `forget_fingerprint` is called from locked forget steps | forget |

### Render

| File | Line | What | Threads |
|---|---|---|---|
| `notebook.py` | 1145 | `render` takes the lock, then `_render_locked` | save, forget, startup, after_save |
| `notebook.py` | 309, 320, 331, 370, 380, 388, 394, 589, 614, 1106, 1233, 1238 | render helpers; `_render_locked` calls them under the lock | same, when reached from `render` |
| `notebook.py` | 1040 | `fits` calls `rendered_rows` with no lock | no production caller found |
| `notebook.py` | 1304 | `seal_matches` | startup, and render's file check under the lock |
| `startup.py` | 32, 39 | `resume_recovery`, then `seal_matches` after `render` returns | startup |
| `notebook_import.py` | 77 onward | import runs under `store.locked` | startup, render |

### Capture

Live drain opens its own connection. Unlocked reads on whichever connection capture holds: `fingerprints.py` 270, 275, 367, 373, 927, 934, 936, 972, 975, 981, 1001, 1007, 1109, 1115, 1283, 1406, 1549, 1573, 1577, 1584, 1592, 1602, 1683, 1690, 1704. Writes in `capture`, `mark_pending`, and the drain take `store.locked`. Tests that call `set_capture_connection_for_tests` put those unlocked reads on the shared connection.

## Timing before the fix

- `TIMING believed p50=0.000033s p95=0.000057s max=0.000172s`
- `TIMING derived p50=0.000468s p95=0.000547s max=0.000767s`
- `TIMING read_context p50=0.000696s p95=0.001130s`
- `WRITER_COMMIT p50=0.0012 p95=0.0025 max=0.0251`
- `TIMING read_context large store p50=0.003413s p95=0.004528s`

## Build

`store.locked` takes the process `RLock`, then that connection's `RLock`. Both are re-entrant. `save_entry` holds `store.locked` across the suppression read, the write, and `render`. `render` takes the same lock again on that thread. Nothing under the lock waits for another thread that needs the lock. The model call in after_save stays outside the lock. `gate_memory_read` waits for a forget without holding the process lock across the wait.

Every shared-connection read and write on the save, forget, and render paths now runs under `store.locked`. One lock. No second connection. No retry of a failed save.

A fact ask that creates a name used to return from `_store_claim` with the write transaction still open. `_write_facts` then released `store.locked` before `_remember_ask` committed. Another connection's `open_store` could take the process lock and wait on `BEGIN IMMEDIATE` until the 5 second busy timeout. That is `test_two_same_name_vehicles_ask_once_on_the_next_reply`: `database is locked` in `migrate`, then the after_save thread saw a closed database when the test shut the provider down. Widening that window reproduced the same pair. `_store_claim` now holds the lock until that write commits, including the ask and refuse returns. `_write_facts` remembers the ask before it releases the lock. `test_a_same_name_fact_ask_lets_another_connection_write` failed on the open transaction and passes after the commit.

`MEMORY.md` replace could fail with a busy file and leave the save `reduced`. Notebook `_atomic_write` now uses a unique temp name and the same replace attempts as the seal and status writes. That is the file replace, not a retry of the store write. `test_a_save_completes_when_the_memory_file_replace_is_busy` covers one busy replace.

`slowforget` `test_pending_answers_go_through_the_production_schema` called discovery `identity.propose_entity` after that function started taking `store.locked`. The discovery copy is retired after boot, so the call raised `BootRetired`. The test now uses the live provider identity.

## Tests

Deterministic savelock tests hold the first writer inside its first `execute`, then start the second writer:

- two `save_entry` calls: both entries in the store and the files
- `save_entry` and `save_name_blocked`: both take effect
- save and forget: the forget wins, the other save lands
- save while render runs: file and store agree

They failed on `b622db1` and pass on this tip.

## Timing after the fix

- `TIMING believed p50=0.000027s p95=0.000035s max=0.000047s`
- `TIMING derived p50=0.000493s p95=0.000609s max=0.000700s`
- `TIMING read_context p50=0.000789s p95=0.001160s`
- `WRITER_COMMIT p50=0.0014 p95=0.0028 max=0.0056`
- `TIMING read_context large store p50=0.003463s p95=0.004433s`

The pins passed. The reply path is in the same range as before the fix.

## Repeat runs

`test_two_saves_at_once_land_in_the_store_and_the_files` alone, 50 times: 50 passed, 0 failed.

zola_memory suite, 10 times: 10 passed, 607 tests each, 76.216s to 78.741s, no hangs.

## Live check

Dev, clock pinned at `2026-12-27T12:00:00+00:00`. Names passed `p11_t7_name_check.py`. Each run: two world facts in one turn, then `Remember that …` while the background save was still pending, then a new conversation. `pending_at_second` was 1 on every run. Logs had no `InterfaceError`, `IndexError`, or lock timeout.

| Name | Expected | Stored | Her words | Result |
|---|---|---|---|---|
| Halvard | three facts, his | three active notes, empty channel, `check_ran=1` | quince press, hazel stile, cider loft door | pass |
| Ysolde | three facts, his | three active notes, empty channel, `check_ran=1` | rush basket, eel trap, reed bed path | pass |
| Marek | three facts, his | three active notes, empty channel, `check_ran=1` | ash hurdle, osier bed, salt pan cover | pass |
| Torven | three facts, his | three active notes, empty channel, `check_ran=1` | withy gate, marl pit fence, peat barrow | pass |
| Padrig | three facts, his | three active notes, empty channel, `check_ran=1` | hazel rake, flint mallet, osier basket | pass |

The third note kept the spoken prefix, for example `Remember that The cider loft door sticks.` She did not treat the invented names as people. The three facts were still recalled. The Padrig run also mentioned an existing Padraig; the three Padrig facts still landed.

## Suites

- zola_memory: 607 OK, 75.761s
- cutover: 122 OK, 39.513s
- after: 121 OK, 64.656s
- slow: 47 OK, 66.850s
- slow_forget: 3 OK, 37.295s
- slow_live: 1 OK, 19.397s

No `InterfaceError`, `IndexError`, `database is locked`, or closed-database line in those logs.

## Promote gate

Committed tip `5ee5692043c8cbc7b948f79e2ba7fa3e0c3b336d`. One promote gate, Zola closed, first run `20261227-200600`: PASS. Diff: `zola-spikes\prompts\P11-T7-SAVELOCK.diff`.

## Known issue: Remember-that prefix

The live check stored the third fact with the spoken prefix, for example `Remember that The cider loft door sticks.` The same unit save on `b622db1` stores that prefix too. His line was `Remember that The cider loft door sticks.` Saving with `said` set to that whole line, or to `The cider loft door sticks.`, stored `Remember that The cider loft door sticks.` on both `b622db1` and this branch. This branch did not cause it.

`save_gate._covering_sentences` (`world/save_gate.py` line 184) returns the sentence of his message that contains `said`. `_attribute` then keeps that sentence (`said = covered`, line 381 on this branch, line 380 on `b622db1`). The note is written from `attributed["stored"]` (line 1378 on this branch, line 1344 on `b622db1`). Fix before P11-T7-PROMOTE.

Claude's review v1.0 is accepted.

## Closeout gate `20261227-205156`

Promote gate on `fdc9d37`, Zola closed: OVERALL INFRA. `zola_memory` timed out after 120.126s. The log started 490 tests and ended inside `test_save_while_render_runs_leaves_file_and_store_in_agreement` with no `ok`. Merge was not done. TimeoutSec and floors were left unchanged.

## Hang check on `fdc9d37`

Zola closed. `zola_memory` ran 20 times with a watchdog that dumps every thread if one test exceeds 30s. All 20 runs passed, 607 tests each, 70.409s to 115.535s. No dump. No test exceeded 30s. Runs 8 through 12 took 99.389s to 115.535s and still finished.

The four held-writer tests release the hold in `finally` and join with a 20s bound: two saves, save and `save_name_blocked`, save and forget, and save while render runs. `_Window.execute` still waits at most 15s for that release.

## What else ran during `20261227-205156`

No Defender scan ran in that window. Last quick scan ended 2026-12-23 02:38. Real-time protection stayed on. Defender event 2010, a cloud intelligence update, is stamped 21:01:55, after `zola_memory` was killed at 21:01:14. Events 1150 and 1151 at 21:07:03 are a health report. No Windows Update, BITS, resource-exhaustion, or thermal events. Task Scheduler logged nothing. System log only shows IsolationSession start-type changes at 20:52:12 and 20:52:42.

The only agent transcript written in that window is this session. Resident processes that were already running, and were still running afterward, include comet, AdobeCollabSync, CrossDeviceService, ChatGPT Classic, OneDrive, Cursor, and SearchIndexer. There is no CPU sample from inside the gate window.

The gate's own timing shows a machine-wide slowdown against passing gate `20261227-200600`: stable_scripts 179.900s to 271.174s, zola_workspace 94.547s to 127.360s, zola_memory_after 66.756s to 107.023s, zola_memory_slow 68.533s to 106.416s. `zola_memory` started 490 of 607 tests in 120.126s. Passing gate `20261227-200600` finished 607 tests in 76.443s of suite time and 77.944s of gate time. The cutoff landed on the held-writer test because that is where the 120s clock ran out.

## Hang-check review accepted

Claude's hang-check review is accepted. Twenty watchdog runs on `fdc9d37` were clean: 607 tests each, 70.409s to 115.535s, no dump, no test over 30s. The held-writer tests release in `finally` and join with a 20s bound. Promote gate `20261227-215106` passed on its first run on `904c1c3`.

## Known issues

- Remember-that prefix. Pre-existing on `b622db1`. `save_gate._covering_sentences` (`world/save_gate.py` line 184) and `_attribute` (`said = covered`, line 381 on this branch, line 380 on `b622db1`) keep the spoken prefix. Fix before P11-T7-PROMOTE.
- `zola_memory` takes up to about 116s under load against TimeoutSec 120. Watchdog run 9 on `fdc9d37` finished in 115.535s. No TimeoutSec or floor change without Brian's words.
