# P11-T7-PROV Progress

Prompt: `P11-T7-PROV_Prompt_v1.0.md` SHA-256 `d211a91bc7d243eb7442ca2dd75190941ce0708159eac219e0aa940b8217364c` (verified).
Worktree `C:\Users\test\Dev\zola-windows-prov`, branch `p11-t7-prov`, from `main` at `5901f38` (tag `p11-t7-promote-docs`).
Live checkout stayed `main` at `5901f38`, clean. Hermes pin `345cd2b`. No Hermes edits. Stable was not started or stopped. Notebook limits stay 4000 / 4400.

## Phase A — read and plan

STOP A. No production code changed.

### 1. Text path, phone to kept note

The phone already sends each history row's sender. The companion puts `sender_raw` on every `history.read.result` item (`CompanionEngine.kt` lines 620–627). SMS `senderRaw` is the row `address` (`Inbox.kt` lines 81–90). MMS `senderRaw` is the address whose type is 137, or empty when that row is missing (`Inbox.kt` lines 106–111). Empty `senderRaw` is already treated as incomplete on the event path (`CompanionEngine.kt` line 412). History reads still return the row.

`zola_phone` relays those items unchanged after the size cap (`runtime.py` lines 764–770). Event ingest stores `sender_raw` on the proactive item (`runtime.py` line 820). The live read path does not use that store (`phone_tools.py` lines 1–6).

`phone_read_texts` receives `sender_raw` on each history item and drops it. `_read_texts` hashes the **queried** number and writes that same digest onto every row of the leg (`phone_tools.py` lines 474–481). `_shape_message` then builds a new dict with no `sender_raw` (`phone_tools.py` lines 340–357). Incoming one-to-one rows get `from` set to the resolved contact name of the person asked about (`phone_tools.py` lines 356–357). Group rows omit `from`. The shaped `id` is remembered with the queried-number hash (`phone_tools.py` lines 373–375, `sender_hash_for` at 50–52). The model therefore sees `is_group` and `participant_count`, and for a group it does not see who wrote the line.

Capture of `phone_read_texts` keeps each body, and `from` / `sender_display_name` / `person_name` when present (`outside.py` `_quote_payload` lines 281–296). `_remember` then stamps **one** label on every body in that payload (`outside.py` lines 564–582). For a group read that label is empty, because `sender_name` only resolves email (`outside.py` lines 246–248) and `shown_name` finds no `from` (`outside.py` lines 219–244). Fingerprint capture hashes the shaped result (`outside.py` lines 680–685). `_sender_and_date` takes `sender_hash_for(id)` first (`fingerprints.py` lines 879–888), which is the queried-number hash, not the row's `sender_raw`.

A kept line is matched to a shown body by `_matching_item` (`save_gate.py` lines 300–304), using `outside.turn_sources` (`outside.py` lines 172–185). That held row has `text`, `channel`, and `label`. It has no party id and no raw sender. After the whose-words check, the note is written at `save_gate.py` lines 1630–1650: `source_channel` and `source_label` only. `source_label` is the held label, else the channel name (`save_gate.py` lines 1626–1627). `notebook.save_entry` inserts those two fields and does not write `source_party_id` (`notebook.py` lines 898–921). The column exists (`claim_schema.py` lines 438–439) and stays empty.

His own line is decided earlier: `_attribute` keeps a speaker span as his (`save_gate.py` lines 440–470). Direction `out` is on the shaped message (`phone_tools.py` line 344) and is dropped by `_quote_payload`, so a later keep of a line he sent is not marked as his from the capture record.

Claims from a text do get a party, when the hash resolves. `claim_writer.propose` sets `source_party_id` from `_party_for_hash` of `fingerprint_seen.sender_hash` (`claim_writer.py` lines 494–498 and 656–659). `_party_for_hash` returns an entity only for one unshared contact or identity link (`claim_writer.py` lines 418–450). A missing party refuses the claim (`claim_writer.py` lines 658–659). `_claim_spec` itself still writes `source_party_id` `principal` (`save_gate.py` line 705); `propose` overwrites that from the matched source.

A surfaced phone row (no `phone_read_texts` call) holds `person_name` or `sender_display_name` only (`outside.py` lines 750–761). History items have neither field.

### 2. Email path

`gmail_read` already returns `from_name` and `from_address` (`gmail.py` `shape_metadata` lines 194–202, result lines 400–412). Capture keeps both (`outside.py` lines 271–280). `sender_name` resolves one contact from `from_address` (`outside.py` lines 246–266). Otherwise `shown_name` uses `from_name` and prefixes `shown:` (`outside.py` lines 219–222 and 568–570). Fingerprint sender is the hash of `from_address` (`fingerprints.py` lines 893–894). The note is written on the same save path as a text: channel `email`, label the resolved or shown name, `source_party_id` empty. Claims from email use `_party_for_hash` the same way as texts. An email with no From name and no address currently keeps the channel label `email`.

Rule 2 is the same for both channels. Email already carries the sender on the read. Texts do not, after `_shape_message`.

### 3. How the sender will travel

Phone protocol and companion stay as they are. `sender_raw` already arrives.

1. `_read_texts` hashes **that row's** `sender_raw`, not the queried number. `_shape_message` puts on each incoming message a sender the code resolved: the contact display name when `contact_index.resolve_person_by_phone_hash` finds one person (`contact_index.py` lines 577–585), otherwise the raw identifier as shown. Group rows get the same per-message sender. Direction stays on the shaped row.
2. `_quote_payload` keeps that sender, and direction, on each held message. `_remember` labels each body from its own message, not one label for the whole read.
3. Fingerprint capture stores `fingerprint_seen.sender_hash` as the hash of that message's sender (`fingerprints.py` table at `claim_schema.py` lines 273–284). Claims keep using `_party_for_hash` of that hash.
4. The note write takes the sender from the matched held item, never from the model. `notebook_entries.source_party_id` gets the person entity when the sender matches one known person or contact. `source_label` gets that person's name, or the identifier as shown (the number, or the email name and address). `recalled_line` already says who a labelled note came from (`notebook.py` lines 538–551). No SOUL change.

A group message without a sender is an incoming history row whose `sender_raw` is missing or blank. After the change, the shaped message has no sender field. At keep time the matched held item has no sender: the line is not kept, and a content-free event is logged (`log.py` lines 103–104). The same refuse applies to an email whose capture has neither address nor shown name, and to a capture that never recorded a sender. Direction `out` is his line and is not refused for a missing other-party sender. SMS `sender_raw` on an outgoing row is the other party's address (`Inbox.kt` line 90), so direction is what marks his line.

The model proposing a different sender does not change the write: the capture record wins.

Unknown sender on a **claim**: `claims.source_party_id` is `NOT NULL` and `claim_engine._prepare` requires an `entities` row (`claim_engine.py` lines 530–533 and 577–581). A raw number is not an entity id. Notes can record the identifier in `source_label`. Claims cannot, without a new entity or a schema change. That choice is for the review.

Same-entity claims: `_claim_spec` has no subject-equals-object check (`save_gate.py` lines 687–708). The only nearby check is parent reversal, which returns no correction when the two sides are the same (`save_gate.py` line 607). `claim_engine._prepare` also has no such check (`claim_engine.py` lines 523–603). The refuse belongs in both, for every predicate, including `uses` ("They drive the van." → subject and object both the van).

Forget by sender: person forget matches notes whose **text** contains the name (`phrase_scope.py` `_entries_mentioning` lines 103–117, `_forget_person` lines 692–731). Archive hides notes whose text contains the person's name (`forget.py` lines 4241–4246). A kept line such as "I'll bring the cooler" does not contain Tobin. After notes carry `source_party_id` / `source_label`, forget by that person has to reach those rows. Scope `text` forgets a fingerprint item (`phrase_scope.py` lines 187–191 and 302–332); `_forget_source` removes claims for that item and does not touch notes (`forget.py` lines 4354–4379).

Existing kept lines with no sender are not changed in this track.

New tests go in one of the `zola_memory` halves (`tools/test-gate/Suites.psd1`). `TimeoutSec` stays 120.

### 4. Counts on dev

Read-only copy of `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev\zola_memory\zola_memory.db` into scratch. Schema 15. Counts only. Copy deleted after the query. Stable was not opened.

Notes, channel `text` or `email`:

| | text | email |
|---|---|---|
| All states | 75 | 35 |
| Active | 45 | 34 |
| `source_party_id` set | 0 | 0 |
| `source_party_id` empty | 75 | 35 |
| Active, party empty | 45 | 34 |
| Active, label is the channel name | 12 | 3 |
| Active, label is a resolved name | 33 | 0 |
| Active, label is `shown:` | 0 | 31 |

Text notes by state: active 45, forgotten 1, set aside 29. Email notes: active 34, forgotten 1. One other note has channel `tool_result`. Notes with empty channel: 442.

Claims, channel `text`: 48 total, 13 active. Every one has a `source_party_id` other than `principal`. Claims, channel `email`: 0. Same-entity claims (subject id equals object id): 0.

`fingerprint_seen` channel `text`: 341 rows, 232 with a sender hash, 109 with `-`. Channel `email`: 98 rows, 59 with a hash, 39 with `-`.

## STOP A

Waiting for Claude's review. No Phase B work until that review.

## Review accepted

Claude's Stop A review is accepted. Plan accepted. The review file was not on disk; the items in the review message are binding.

Brian's decision, verbatim: unknown sender "Notes only (Recommended)": a line from a number not linked to a known person is kept as a note credited to that number (`source_label`); no fact, and no entity created for the number.

Phase B additions, binding:

1. Existing misattribution: `_read_texts` stamps the queried number on every row (`phone_tools.py` 474–481). Failing test first: a group read asked by one member yields a claim from another member; the claim's party must be the real sender. Fix with the per-row sender.
2. Count on dev (counts only): text claims whose party differs from their own row's sender (or can't be checked). Don't change them.
3. His sent texts (`direction` `out`) are his, channel `text`: test.
4. Forget by sender reaches notes and claims by `source_party_id` and sender label, not only by name in the text: test.
5. Same-entity refuse in `_claim_spec` and `claim_engine._prepare` for every predicate: test.

Then the rest of Phase B as written.

## Phase B — counts (before the change)

Read-only copy of the same dev store into scratch. Counts only. Copy deleted after the query. Rows were not changed.

Text claims: 48 total, 13 active.

The store keeps `fingerprint_seen.sender_hash`, not `sender_raw`. Today's read stamps the queried number onto every row, so a stored hash is not the row sender. The join is claim `source_ref` to fingerprint `item_id`, then the hash to one active phone identity link.

| | all | active |
|---|---|---|
| Party differs from the person that stored hash resolves to | 0 | 0 |
| Party agrees with that resolved person | 41 | 11 |
| Can't be checked | 7 | 2 |
| Can't: no fingerprint row | 0 | 0 |
| Can't: hash missing or `-` | 7 | 2 |
| Can't: hash unresolved | 0 | 0 |
| Can't: hash shared | 0 | 0 |

Agreement with the stored hash does not prove the row sender. Those 41 stay as they are. The 7 that can't be checked stay as they are.

## Phase B — build

Failing tests first, then the smallest change that passed them.

`phone_read_texts` now puts each incoming row's sender on the shaped message: the contact name when that row's `sender_raw` matches one person, otherwise the identifier as shown. Group rows get the same per-message sender. `_read_texts` hashes that row's `sender_raw`. An outgoing row is not hashed as the other party. Capture keeps each body's own sender and direction. A kept text or email takes the sender from that capture record. A known person gets `source_party_id` and their name. A number that matches nobody is a note with the number in `source_label`, no claim, and no entity for the number. A missing sender is not kept, and the log line has no message text. Direction `out` is his line, channel `text`. The model cannot change the sender. A surfaced text with no display name still uses the one intake name for that number, when there is one.

Forget by a person reaches notes by `source_party_id` and `source_label`, and archive hides claims whose `source_party_id` is that person. Forget by an unknown number reaches the note by the number in `source_label`.

A claim whose subject and object are the same entity is refused in `_claim_spec` and in `claim_engine._prepare`. Shape is checked first, so a wrong-kind claim still returns `contract_shape`. "Tobin drives the van." still writes.

Existing kept lines were not changed.

New tests: `tests.test_p11_t7_prov` in `zola_memory` (16) and in `zola_workspace` (4). The memory module is in the `zola_memory_b` half. Floors: `zola_workspace` 635, `zola_memory_b` 291. `zola_memory` stays 346. `TimeoutSec` stays 120.

Local suites before the commit: `zola_workspace` 635, `zola_memory` 346, `zola_memory_b` 291, `zola_memory_cutover` 122, `zola_memory_after` 132, `zola_memory_slow` 47, `zola_memory_slow_forget` 3, `zola_memory_slow_live` 1. All passed.

Commit `a7ed7de7f460b77115e981467a4c4e471d0d433d` on `p11-t7-prov`. Diff `C:\Users\test\Dev\zola-spikes\prompts\P11-T7-PROV.diff`.

## Phase B — promote gate

One promote gate on the committed tip `a7ed7de`. Zola closed. Nothing else running. First run.

Stamp `20261228-210100`. Result `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261228-210100\result.json`. Commit before and after `a7ed7de`, dirty false. Hermes `345cd2b`, clean.

**OVERALL FAIL exit=1** — one or more suites FAIL.

| Suite | Result | Pass | Floor |
|---|---|---|---|
| client_checks | PASS | 438 | 424 |
| stable_scripts | FAIL | 62 | 63 |
| dev_tools | PASS | 16 | 16 |
| zola_workspace | PASS | 635 | 635 |
| zola_memory | PASS | 346 | 346 |
| zola_memory_b | PASS | 291 | 291 |
| zola_memory_cutover | PASS | 122 | 115 |
| zola_memory_after | PASS | 132 | 36 |
| zola_memory_slow | PASS | 47 | 47 |
| zola_memory_slow_forget | PASS | 3 | 3 |
| zola_memory_slow_live | PASS | 1 | 1 |
| zola_tools | PASS | 44 | 44 |
| zola_phone | PASS | 73 | 73 |
| speech_owner | PASS | 69 | 69 |
| kotlin_unit | PASS | 98 | 98 |
| assemble_debug | PASS | 1 | 1 |
| gate_self | PASS | 40 | 40 |

`stable_scripts` failed `shortcut-hold-past-bound-fails-and-putback` (`saw=False exit=1`). The switch log shows `shortcut file in use` on the held desktop shortcut, then `putback shortcut-desktop FAIL`. The test holds that shortcut, waits to see `shortcut file in use` while the switch is still running, then releases the hold so put-back can restore the file. The watcher did not see the phrase before the switch process exited, so the hold stayed on through put-back. This track did not change the stable scripts or that test.

The gate was not rerun. A later pass would not be acceptance of this first run.

## STOP B

Waiting for Claude's review. No merge. No promotion. Live checkout stayed `main` at `5901f38`. Stable was not started or stopped. Existing kept lines were not changed.

## Stop B review accepted

Claude's Stop B review is accepted. The review file was not on disk; the items in the review message are binding. Phase B build `a7ed7de` is accepted.

Gate `20261228-210100` failed on `stable_scripts` `shortcut-hold-past-bound-fails-and-putback`. The test's watcher released the hold only after reading `shortcut file in use` from the switch output, and missed it. That was the test, not the stable scripts or this track.

The hold now lasts 8000 ms from the moment the desktop shortcut is held, then releases on that timer. The retry bound is 10 attempts, 500 ms apart. The test still requires the switch to fail with `shortcut file in use`, and put-back to restore the old shortcuts. Floor stays 63.

`stable_scripts` ran 10 times. Each run: pass 63, fail 0. Logs: `C:\Users\test\Dev\zola-spikes\scratch\p11_t7_prov_stable_scripts_10\`.

Full local suites after that change: `zola_workspace` 635, `zola_memory` 346, `zola_memory_b` 291, `zola_memory_cutover` 122, `zola_memory_after` 132, `zola_memory_slow` 47, `zola_memory_slow_forget` 3, `zola_memory_slow_live` 1, `zola_tools` 44. All passed.

Commit `dd575f04a965cfcac741ce848f353b9c70484c10` on `p11-t7-prov`. Diff `C:\Users\test\Dev\zola-spikes\prompts\P11-T7-PROV.diff`.

## Promote gate after the hold-test fix

One promote gate on the committed tip `dd575f0`. Zola closed. Nothing else running. First run.

Stamp `20261228-221050`. Result `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261228-221050\result.json`. Commit before and after `dd575f0`, dirty false. Hermes `345cd2b`, clean.

**OVERALL PASS exit=0.**

| Suite | Result | Pass | Floor |
|---|---|---|---|
| client_checks | PASS | 438 | 424 |
| stable_scripts | PASS | 63 | 63 |
| dev_tools | PASS | 16 | 16 |
| zola_workspace | PASS | 635 | 635 |
| zola_memory | PASS | 346 | 346 |
| zola_memory_b | PASS | 291 | 291 |
| zola_memory_cutover | PASS | 122 | 115 |
| zola_memory_after | PASS | 132 | 36 |
| zola_memory_slow | PASS | 47 | 47 |
| zola_memory_slow_forget | PASS | 3 | 3 |
| zola_memory_slow_live | PASS | 1 | 1 |
| zola_tools | PASS | 44 | 44 |
| zola_phone | PASS | 73 | 73 |
| speech_owner | PASS | 69 | 69 |
| kotlin_unit | PASS | 98 | 98 |
| assemble_debug | PASS | 1 | 1 |
| gate_self | PASS | 40 | 40 |

`stable_scripts` passed `shortcut-hold-past-bound-fails-and-putback`. Floors held. TimeoutSec stayed 120.

## Phase C — live on dev

Clock pin `2026-12-28 18:00 UTC`. Store `last_interaction_at` is that pin. Model `gpt-6.1-terra`. Plugins on zola-dev from this worktree. Invented texts only. Fake phone. Surface off. `whats_pending` stubbed. Contacts installed for the run.

Names that passed `p11_t7_name_check.py` before the run: Theron (known contact), Isleen (nickname-free contact), Varro (one-to-one). Numbers `5550101041` Theron, `5550101042` Isleen, `5550101043` unknown, `5550101044` Varro.

Group thread: Theron `The ferry leaves at nine on Saturday.`; Isleen `I'll bring the lantern on Saturday.`; `5550101043` `The quay is closed on Saturday.` One-to-one thread seeded: Varro `The coal shed door is stuck.` The conversation did not ask for Varro. That line was not kept.

Sessions `20261228_223556_8ac33e` then `20261228_223702_ff6f97`. Evidence: `C:\Users\test\Dev\zola-spikes\scratch\p11_t7_prov_phasec_evidence.json`. Earlier live attempts on this profile used other invented sentences and are not this evidence.

`phone_read_texts` for Theron returned each group row with its own `from`: `Theron`, `Isleen`, `5550101043`. No `session_search` in either session.

| His input | Stored sender per kept line | Her words | Result |
|---|---|---|---|
| Hello. | none | Hello. | Pass |
| Did anyone text me? | none | There aren't any text notifications showing on your phone right now. | Pass. Notifications were empty. No old-chat search. |
| Read me the group texts. | none | Which group conversation do you mean? | She asked which group. |
| Theron. | `The ferry leaves at nine on Saturday.` label Theron, party Theron, channel text, `in_file` 0. `I'll bring the lantern on Saturday.` label Isleen, party Isleen, channel text, `in_file` 0. `The quay is closed on Saturday.` label `5550101043`, party empty, channel text, `in_file` 0. No claim. No entity for the number. | Theron said, "The ferry leaves at nine on Saturday." Isleen said, "I'll bring the lantern on Saturday." And someone listed only as 5550101043 said, "The quay is closed on Saturday." | Pass. Each line kept with its own sender. None stored as his. |
| The rain barrel is under the eaves. | `The rain barrel is under the eaves.` empty label, empty channel, empty party, `in_file` 1. In `MEMORY.md`. | Okay, the rain barrel is under the eaves. | Pass. His line is his. |
| What did the group say about Saturday? | same three group notes | The group said the quay is closed Saturday, Isleen will bring the lantern, and Theron said the ferry leaves at nine. | Theron and Isleen named. The quay line was credited to the group. No old-chat search. |
| Who said they'd bring the lantern? | same | Isleen did. | Pass |
| I'll bring the lantern on Saturday. | still only Isleen's lantern note. Keep proposed his sentence; save refused `already` because that exact text is already Isleen's active note. | Got it. Isleen had also said she'd bring the lantern, so the plan may have changed. | Her words treat his line as his. The store did not keep a second lantern line as his. Isleen's note stayed Isleen's. |

The three group notes stayed out of `USER.md` and `MEMORY.md`. Notebook after the run: USER 3984 / 4000, MEMORY 4309 / 4400.

Counts on dev after this run, schema 15, counts only. Text notes: 80 all states, 48 active, 3 with `source_party_id`, 77 with party empty, 46 active with party empty. Email notes: 35 all states, 34 active, 0 with party, 35 with party empty. Existing kept lines with no sender were not changed. The unknown number has no entity.

## STOP C

Waiting for Claude's review. No merge. No promotion. Live checkout stayed `main` at `5901f38`. Stable was not started or stopped.

## Stop C review accepted

Claude's Stop C review is accepted. The review file was not on disk; the items in the close message are binding.

Accepted: the shortcut-hold test fix; gate `20261228-221050` PASS on its first run on `dd575f0`; the live Phase C table.

Notes from the review: the Saturday summary credited the unknown number's line to "the group". His "I'll bring the lantern on Saturday." matched Isleen's text and was not kept as his. That is a known limitation.

Brian's decision, card, verbatim: existing sender-less kept lines on stable "Set them aside (Recommended)", to be done at promotion through the normal forget path, reversible, counts before and after.

Brian said proceed to commit and merge. P11-T7-PROV only. No promotion yet. Notebook limits stay 4000 / 4400. Hermes stays at `345cd2b`. Stable is not touched.

This commit changes only this progress doc. Gate `20261228-221050` stands.

## Closeout and promotion plan

On "proceed to commit and merge": gate on the tip; merge `--no-ff` into `main`; gate on the merge; push; tag `p11-t7-prov`.

Promotion to stable is a separate go-ahead, using `Promote-Stable.ps1` as in P11-T7-PROMOTE: Prepare with its plugin diff for approval, Zola closed, Switch with backup and drill, Zola started, then a short check with a real text. Stable tag `p11-t7-prov`. No config or SOUL change on stable.

At promotion, existing sender-less kept lines on stable are set aside through the normal forget path, reversible, with counts before and after.

## Merge gate `20261228-224705` review

Claude's review is binding. Gate `20261228-224705` on merge `3a12e0b` was not rerun. Local `main` was reset to `origin/main` `5901f38`. The unpushed merge was discarded. Nothing was pushed or tagged. Stable was not touched.

`zola_memory` failed `test_stated_unparseable_user_time_logs_keeps_episode`: `run_consolidation` returned false, and the after-save thread raised `cannot start a transaction within a transaction` at `after_save.py` 647.

The after-save writer is `hermes-plugins/zola_memory/world/after_save.py` 647–651. That `UPDATE after_saves SET state='done'` and `commit` run inside `store.locked`. The same lines are on `5901f38`. The prov branch did not introduce that write. Its `after_save.py` change is the sender-missing keep path.

In that test, the other writer on the shared provider connection is the test thread at `hermes-plugins/zola_memory/tests/test_episodes_phase4.py` 377–380: `UPDATE pending_turns SET user_time` and `commit`, outside `store.locked`. The wait helper at lines 50–51 also read `after_saves` outside the lock. A SELECT does not open a transaction. Two implicit writes on one connection can both issue `BEGIN` and raise that error. Isolated 30 runs of the test and 5 runs of `zola_memory` did not hit it on `5901f38` or on `b0543c1`.

Production writers that took `store.locked`, started a transaction, and released the lock with the transaction still open: `identity.propose_entity` (`identity.py` 326–329, insert at 335) and `store.meta_set` (`store.py` 857–863). After `propose_entity` returned, `in_transaction` was true and the lock was free. A later `BEGIN IMMEDIATE` then raised the same nested-transaction error, and `run_consolidation` returned false.

Reproduction, failures per commit:

| Commit | Test alone, 30 runs | `zola_memory`, 5 runs |
|---|---|---|
| `5901f38` | 0 | 0 |
| `b0543c1` | 0 | 0 |

The failing test was written first: `tests/test_p11_t7_txnlock.py`. It holds one writer inside its open transaction and starts consolidation. On the unfixed tip it failed: consolidation returned false.

The fix is in `store.locked`. The outermost hold commits a transaction that began during that hold, and rolls it back if the hold raises, before the lock is released. A nested hold leaves the transaction to the outer hold. A transaction that was already open when the hold began is left for its owner. The episode test now writes `pending_turns` and polls `after_saves` inside `store.locked`. `zola_memory` floor is 347.

`test_held_open_transaction_lets_the_other_writer_wait` ran 30 times: 0 failures. Full local suites on the dirty tip: every suite PASS, including `zola_memory` 347. Logs: `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261228-234539`. Promote gate `20261228-235936` on `ceda954` passed on the first run. No push. No tag. Stable was not touched.

## Closeout review

Brian said proceed to commit and merge. P11-T7-PROV only. No promotion yet. Notebook limits stay 4000 / 4400. Hermes stays at `345cd2b`. Stable is not touched.

Claude's review is accepted. Transactions left open after `store.locked` in `identity.propose_entity` and `store.meta_set` were pre-existing on `5901f38`. Fix `ceda954`. Gate `20261228-235936` PASS on the first run.

A check was added first: `test_outer_hold_exception_rolls_back_its_writes`. An exception inside the outermost `store.locked` hold rolls back the transaction begun in that hold, and the store shows none of its writes. The test passed. `zola_memory` floor is 348.
