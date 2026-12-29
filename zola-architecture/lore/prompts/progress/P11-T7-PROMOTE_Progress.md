# P11-T7-PROMOTE Progress

Prompt: `P11-T7-PROMOTE_Prompt_v1.1.md` SHA-256 `3a367d3a99c791b46fd940874f807963f370511d0c2a62d2146ff9b7026faee3` (verified).
`p11-t7-cap`, `p11-t7-savelock`, and `p11-t7-prefix` are on `main` at `2650333`.
Prep branch `p11-t7-promote-prep` from `main` at `2650333`. Worktree `C:\Users\test\Dev\zola-windows-prep`.
Stable was not touched. No dry run yet. Notebook limits stay 4000 / 4400. Hermes pin `345cd2b`. No Hermes edits.

Brian's decisions, verbatim: test files "Skip them (Recommended)"; agent.log "Disclose and keep less (Recommended)". Timeout: "Split the group (Recommended)".

## Phase 1 checklist

Config keys only, not applied:

| Key | Before | After |
|---|---|---|
| `agent.disabled_toolsets` | key absent | `[memory]` |
| `plugins.enabled` | `[zola_tools, zola_workspace]` | `[zola_tools, zola_workspace, zola_memory]` |
| `platform_toolsets.cli` | contains `memory`; no `zola_memory_cmds` | `memory` replaced by `zola_memory_cmds` |
| `logging.max_size_mb` | key absent; Hermes default 5 | `1` |
| `logging.backup_count` | key absent; Hermes default 3 | `1` |

Both logging keys are supported at pin `345cd2b`: `hermes_cli/config_defaults.py` lines 1854–1855; `hermes_logging.py` lines 185–186 and 624.

SOUL: approved text SHA-256 `8CC1CCCA4B708AEBED07292C3C43FE33D0AAA6853E315C94641D7486A1F8A985`. Stable SOUL is a different hash. Nothing else in SOUL changes. Not applied.

Database: last recorded schema 2; current `SCHEMA_VERSION` 15. Import keeps notes; conversions 0. Last T6 dry run: 20 entries, notify 8, unknown 12, duplicates 0, revived 0. Notebook sizes then USER 2320 / MEMORY 244. This promotion's dry run is recorded below. Forget journal: `%LOCALAPPDATA%\hermes\forget-journal\zola.jsonl`. Restore of a promotion backup puts `fix-memfile-guard` back; old code does not read the journal, so post-switch forgets come back. That stays on the privacy page.

## Test folders

`-Prepare` and `-Switch` skip `tests`, `aftertests`, `cutovertests`, `slowforget`, `slowlive`, `slowtests`, and `hold`.

`hold/` is test-only: `meaning_corpus.py` (60 invented sentences; the production checker does not import it), `measure_meaning.py` (not a suite test), `test_p11_t7_claims_live.py` (live test). Production checker is `world/meaning.py`.

Script test `test-folders-excluded-from-plugin-diff` failed first, then passed. `stable_scripts` 61 / 0.

Expected plugin diff against live stable after the exclude: added 35, changed 22, removed 0. `zola_tools` and `zola_phone` unchanged. No test-folder paths.

Added: `plugins/zola_memory/command_forward.py`, `identity.py`, `plugin.yaml`, `store_registry.py`, `vocabulary.py`, and `world/` (`__init__.py`, `after_save.py`, `assembler.py`, `believed.py`, `bound.py`, `callers.py`, `claim_engine.py`, `claim_schema.py`, `claim_writer.py`, `contracts.py`, `cross_plugin.py`, `fingerprints.py`, `generation.py`, `heard.py`, `hermes_adapter.py`, `identifier_lookup.py`, `interface.py`, `journal.py`, `meaning.py`, `memory_tools.py`, `notebook.py`, `notebook_import.py`, `outside.py`, `phrase_scope.py`, `save_gate.py`, `sensitivity.py`, `shadow.py`, `stages.py`, `startup.py`, `writes.py`).

Changed: `zola_memory` `__init__.py`, `consolidate.py`, `fact_index.py`, `forget.py`, `log.py`, `provider.py`, `registry.py`, `retrieve.py`, `store.py`, `time_context.py`; `zola_workspace` `__init__.py`, `background_read.py`, `guards.py`, `log.py`, `phone_tools.py`, `proactive_store.py`, `read_common.py`, `send_gate.py`, `surface.py`, `taint.py`, `turn_context.py`, `watcher.py`.

Commit `81451c7`. First promote gate on that tip, run `20261228-075518`, OVERALL INFRA exit 2: `zola_memory` timed out after 120.099 s. Every other suite passed.

## Privacy page draft

You publish this. It is a draft.

She can keep what comes up while you are talking: who people are to you, what they drive, and what is wrong with it. She also keeps ordinary notes that are not about a person or a vehicle. What she learned stays until you forget it. Each kept line is short. She will not keep a code or a secret.

Words from a text or an email stay that person's words. A name printed on an email, when no contact matches, is stored as the name shown on the message and is not linked to a person. A web page is not anyone's word about you. If she is not sure whose words they are, she does not keep them.

The message text itself is not kept past 7 days. The words of a message she has just read stay in memory for the rest of that conversation, and they are never written down. The hashes that tell a quote from your words stay while that conversation can still be reopened. Turning those checks into a keyed blob makes recovering the words much harder. It is not impossible for someone who has both the database and the key. A full backup holds both.

When you ask her to forget something, she sets it aside. It does not come up again from her notebook, and old-chat search hides it. The chat transcripts stay on disk. Forgotten words also stay in that same conversation's replayed history. She can bring set-aside things back only when you ask. If a name could mean more than one person, she asks which one first.

Hermes' `agent.log` keeps an 80-character preview of each of your messages. After this change, that log keeps at most about 2 MB: the current file up to 1 MB, and one backup up to 1 MB.

A restore to the backup taken at the switch puts yesterday's Zola back, including anything you asked her to forget after the switch.

## zola_memory split

`zola_memory` keeps 23 modules and 346 tests. `zola_memory_b` has 25 modules and 275 tests. 346 + 275 = 621. Discover still finds 621 tests in 48 modules. No module is in both halves or neither. Both suites keep `TimeoutSec` 120. Floors 346 and 275 add up to 621, above the old floor 529.

Three runs, unittest seconds:

| Half | Tests | Run 1 | Run 2 | Run 3 |
|---|---|---|---|---|
| `zola_memory` | 346 | 43.747 | 44.007 | 47.620 |
| `zola_memory_b` | 275 | 45.695 | 44.627 | 44.622 |

`gate_self` 38, floor 38. A missing `zola_memory_b` half is INFRA. A failing half fails the gate.

## Promote gate

Committed tip `b70fcc646c1c0b90d4845e6af3c7bda154e2ac1c`. One promote gate, Zola closed, first run `20261228-085227`: PASS, exit 0. `zola_memory` 346 in 43.389 s. `zola_memory_b` 275 in 43.75 s.

## Review accepted

Claude's review is accepted: test-folder exclusion including `hold/`; plugin diff 35 added / 22 changed / 0 removed; logging keys `logging.max_size_mb` 1 and `logging.backup_count` 1; the privacy text, including the `agent.log` disclosure of 80-character previews and about 2 MB kept at most; `zola_memory` split 346 + 275 = 621; gate `20261228-085227` passed on its first run on `b70fcc6`. Commits after `b70fcc6` change only this progress doc, so that gate stands.

The release tag `p11-t7-promote` goes on the `main` merge commit that includes this fix. Phase 4's docs merge will be tagged `p11-t7-promote-docs` later.

## Shortcut retry review accepted

Claude's review of the `Zola.lnk` lock is accepted. Merge gate `20261228-091252` failed `undo-pre-restore-snapshot` because the restore path failed on a held Desktop shortcut: `Restore-Stable.ps1` line 308 via `Remove-ShortcutIfExists`. That unpushed merge was discarded.

Commit `4d869ab` gives every shortcut file operation in the stable scripts a bounded retry when the file is in use: up to 10 attempts over about 5 seconds, then a clear `shortcut file in use` failure. Put-back rules are unchanged. Two script tests cover it: `shortcut-hold-released-after-1s-succeeds` and `shortcut-hold-past-bound-fails-and-putback`.

`stable_scripts` passed 10/10 on `4d869ab` at floor 63. Full suites `20261228-103807` PASS. Promote gate `20261228-105956` PASS on its first run. Commits after `4d869ab` change only this progress doc, so that gate stands.

## Later reviews accepted

Claude's reviews of the following are accepted.

- Shortcut retry `4d869ab`, recorded above.
- Phone pipe race fix `f70f422` and `05ab0b3`, including the forced-gap test and `zola_phone` 20/20. Merge gate `20261228-112027` on `3ef9acd` had failed `test_pipe_secret`; that unpushed merge was discarded. `serve_pipe` now creates the next pipe instance before the worker can close the current one.
- Surface timing and gate parser fixes `963ffbf`, including floors `zola_workspace` 631 and `gate_self` 40. The no-gap test uses the median of 7 turns. The gate summary reads the status after the last `Ran` line, so a failing suite's failure count matches its log and exit code.
- `gate_self` drift fix `a52cc57`. The fake unittest repo stays clean during the gate self-test.
- Shutdown joins background workers `1ec92c2`. Promote gate `20261228-125016` on `a52cc57` failed in `test_remember_that_keeps_the_email_as_the_senders` tearDown because the capture worker still held its own store connection. The last provider on a store now stops and joins its background workers, within a 2 second bound, before closing the store.

Later task: the `zola_phone` client should verify the server process (`GetNamedPipeServerProcessId`) before sending the launch secret, since a same-user process can still add an instance.

Gate `20261228-121914` does not count; another heavy test was running on the PC at the same time.

Full suites `20261228-133037` PASS. Promote gate `20261228-134349` PASS on `1ec92c2`. Commits after `1ec92c2` change only this progress doc, so that gate stands.

Prep merge `11586437e625e056fdebcd61816ad06007e10638`. Merge gate `20261228-140451` PASS. Tag `p11-t7-promote` is on that merge commit. The approved plugin list for the switch is 35 added, 23 changed (including `plugins/zola_phone/serve.py`), 0 removed.

## Phase 1 dry run

The dry-run request said Brian was present and stable Zola was closed. Detector confirmed closed.

Detector `Get-ZolaRunningStatus` reported `Running=False`. Counts-only dry run on copies, `main` `1158643`, tag `p11-t7-promote`. Schema 2 → 15. Entries 20 (USER 18, MEMORY 2). Conversions 0. Unknown origins 12. Notify 8. Duplicates 0. Revived forgotten 0. Claims created 0. Rendered USER 2311/4000, MEMORY 296/4400. A second import added 0. Copies deleted; `Test-Path` false; 0 `p11t7-dryrun-*` folders left in Temp. Stable's original file hashes were unchanged. Forget journal `%LOCALAPPDATA%\hermes\forget-journal\zola.jsonl` was absent at the dry run. After the stable checks the file exists. Its contents were not read.

## Phase 1 approvals

Brian's approvals, verbatim:

1. Config diff — approved as listed (5 keys: agent.disabled_toolsets [memory]; plugins.enabled + zola_memory; platform_toolsets.cli memory → zola_memory_cmds; logging.max_size_mb 1; logging.backup_count 1).
2. SOUL diff — approved: stable SOUL 49AA3464… becomes 8CC1CCCA…, only the lines shown.
3. Plugin list — approved: 35 added, 23 changed (including plugins/zola_phone/serve.py), 0 removed, exactly as listed.
4. Dry-run counts — approved: schema 2 → 15; 20 entries, 0 conversions, 12 unknown origins, 8 notify, 0 duplicates, 0 revived forgotten.
5. Privacy page — approved as written, and it is published.

## Phase 2 switch

`-Prepare -Tag p11-t7-promote` at 2026-12-28 14:35, commit `1158643`, client build hash `4899b5d525c68c3e0735b2e1cf2e29d031ea1d6af3c2469af12e1e3e122f0708`. Plugin diff matched the approved 35 added / 23 changed / 0 removed. Prepare exited 1 on temporary worktree cleanup ("Filename too long") after the prepare record was written. The leftover folder was removed. The prepared build stayed intact.

Brian, verbatim: "Zola is closed". Detector confirmed closed.

Backup `p11-t7-promote-20261228-144707` at `C:\Users\test\Zola\stable\backups\p11-t7-promote-20261228-144707`. Restore drill PASS: databases 5, files 833, credentials 5, hash-checked. Plugins copied 58, removed 0. `current.txt` `p11-t7-promote`. Desktop and Start menu shortcuts point to `C:\Users\test\Zola\stable\p11-t7-promote\Zola.Client.exe`.

Profile edits, per-file backups in `C:\Users\test\Zola\stable\_promotions\p11-t7-promote\profile-edit-backups`:

| File | Before SHA-256 | After SHA-256 |
|---|---|---|
| `config.yaml` | `664666E8E765F8D9F69C08A136DF0EFCA7A650724B51E00B0177E1232EBFAE82` | `E036BC0D166582D8ECF7B5F9BAF296F9F043837D8176ACD9B92A0DDEC5F5B52F` |
| `SOUL.md` | `49AA3464862B881B0F861155E09B420316743E40E1AD0D8F6C3921D2A8ADC31D` | `8CC1CCCA4B708AEBED07292C3C43FE33D0AAA6853E315C94641D7486A1F8A985` |

Config keys changed, and nothing else: `agent.disabled_toolsets` `[memory]`; `plugins.enabled` adds `zola_memory`; `platform_toolsets.cli` replaces `memory` with `zola_memory_cmds`; `logging.max_size_mb` `1`; `logging.backup_count` `1`.

Live upgrade and import matched the dry run: schema 2 → 15; 20 entries; 0 conversions; 12 unknown; 8 notify; 0 duplicates; 0 revived. Read-only verify passed: config parses; memory toolset disabled; `zola_memory` enabled; SOUL hash equals the approved text; schema 15; notebook USER 2311/4000, MEMORY 296/4400.

Brian, verbatim: "zola started at 2:53".

Restore command, if needed, with Zola closed: `C:\Users\test\Dev\zola-windows\tools\stable\Restore-Stable.ps1 -Backup p11-t7-promote-20261228-144707`.

## Model retirement

After the 2:53 start, every stable turn failed: "HTTP 400: The 'gpt-5.6-terra' model is not supported when using Codex with a ChatGPT account." Session `f604ed15`, `20261228_145343`. `model.default` and `model.provider` were not in the approved diff. Stable was not restored. Dev gave the same error; provider reason `model_not_in_accessible_catalog`.

Hermes' own listing, fetched with `client_version=0.0.0`, showed `gpt-6-astra` and `gpt-5.6-luna`. The same endpoint with `client_version=0.200.0` or `1.0.0` returned the fuller list, including `gpt-6.1-terra` at 500K context. No token files were opened.

Brian, verbatim: "test before choosing."

Dev probes, invented content, reasoning effort `medium` accepted:

| Model | Result | Reply time |
|---|---|---|
| `gpt-6.1-terra` | works | 2.6 s |
| `gpt-6.2-sol` | works | 1.5 s |
| `gpt-6-astra` | works | 2.2 s |

Hermes does not check the catalog at startup or per turn. `/model` validation soft-accepts an unlisted `gpt-` name (`hermes_cli/models_validate.py` lines 325–329). `model.context_length` is read at `agent/agent_init.py` line 1682. For a window under 512000, compaction starts at 75% (`agent/context_compressor.py` lines 988–989), so 500000 starts compaction at 375000.

Dev was set to `gpt-6.1-terra` and `model.context_length: 500000`. Measurements used the same harnesses as the `gpt-5.6-terra` baseline. Results are in `C:\Users\test\Dev\zola-spikes\scratch\p11_t7_model61`.

| Measure | `gpt-5.6-terra` | `gpt-6.1-terra` |
|---|---|---|
| Private kept | 22/22 | 22/22 |
| Private drops kept | 0/20 | 0/20 |
| Exam kept | 10/10 | 10/10 |
| Exam drops kept | 0/5 | 0/5 |
| Facts accepted, 122 rows | 67 | 66 |
| Clear facts | 65/72 | 63/72 |
| Wrong facts | N27, N33 | N27, N28, N33 |
| Heard facts kept as Brian's | 0 | 0 |
| Claude exam facts | 14 rows | 13 rows |

N28 "They drive the van." resolved to "the van uses the van", and the `gpt-6.1-terra` check said yes. E10 was the lost exam fact; the check said unsure.

Brian's approval, verbatim: set stable's model.default to gpt-6.1-terra and add model.context_length: 500000. Nothing else changes.

Brian, verbatim: "stable zola is closed". Detector confirmed closed. `config.yaml` backup `config.before-model.yaml`, SHA-256 `E036BC0D166582D8ECF7B5F9BAF296F9F043837D8176ACD9B92A0DDEC5F5B52F`. After the two key changes, SHA-256 `51080F46857519F410F6D50395857636BF4EEA159C9FE300CCE83BC9FFDBEF93`. Config parsed. Line diff: only `model.default` and `model.context_length`.

## Phase 3 stable checks

Brian's stable checks and experience, verbatim: "Everything worked great. When I asked about Friday plans, she didn't recall the coffee place, but instead checked my calendar for Friday. There was a problem looking for Bre's texts because she couldn't find the contact as Bre. She was able to look it up by number." And: "the text she brought up was from a group text. She mentioned that she couldn't tell who the actual sender was from the group."

Log and store check, fields and counts only. From 18:09:30, every logged model field was `gpt-6.1-terra` (127 lines). Sessions `20261228_181006_e4ebb8` and `20261228_181232_f7bb3d`. No `session_search`.

- `zola_memory` started ready, schema 15. The memory toolset was gated off.
- `after_save` finished for both sessions: 6 with coverage `present`, 2 with coverage `unknown`. Those two are the group-text saves.
- S2 note: 1 row, `record_state` `forgotten`, `in_file` 1, empty channel. Absent from `USER.md` and `MEMORY.md`. The new conversation assembled 0 items. Not revived.
- Group text: 21 active notes, `origin_class` `save`, `source_channel` `text`, `source_label` `text`, `in_file` 0, `source_party_id` empty, `subject_entity_id` empty. Claims 0. None recorded as Brian's. The save path does not write `source_party_id` on notes. Credit is the channel label `text`, with no person.
- Notebook after the checks: 41 active, 1 forgotten.
- `capture_capped count=8` fired 22 times, 18:14:13 to 18:14:14, during the 50-message read. Text fingerprints for that session: 26 `present`, 26 `closed`, 1 `pending`.
- `zola_memory`, `zola_workspace`, and `zola_phone` logged no errors. `errors.log` in that window has browser, image, and connector `check_fn` warnings, and "Stored system prompt is null" rebuild warnings. Turns finished complete.
- Friday-plans turn called `calendar_query`, state `complete`, count 4. No separate later calendar turn appears in that window.

Bre lookup: `phone_read_texts`, not `contacts_lookup`. Three reads `no_match`, count 0, legs 0, so the phone was not asked. Name resolve uses the Google display name only. `Bre` is 3 letters; fuzzy match needs both sides at least 4. Nicknames and the names Zola knows for a person are not in that index. The later read by number succeeded. The contact list was not opened, so the saved display name is not confirmed here.

Group text: the phone companion sends `sender_raw` (SMS `address`, MMS FROM address type 137). RCS is flagged from content types when the row is in the SMS or MMS table. `is_group` is set when there are more than 2 participants. `phone_read_texts` receives `sender_raw` and does not put it in the result. For a group it also omits `from`.

S3 asked that a kept note be the sender's. The 21 notes were kept with channel `text` and no person. That is against SOUL: "If I can't tell whose words something is, I don't keep it, and I say so."

## Follow-ups

Not fixed in this promotion. Highest priority first.

- **(e) Highest priority.** Notes from texts carry no sender. The stable check kept 21 group-text notes with channel `text` and no person, against SOUL's "If I can't tell whose words something is, I don't keep it, and I say so."
- **(a)** A claim whose subject and object are the same entity is rejected by code ("the van uses the van").
- **(b)** Reopened conversations started on `gpt-5.6-terra` still request that model. Supported move, no Hermes source edit: reopen the conversation and run `/model gpt-6.1-terra --session`. A plain `/model gpt-6.1-terra` is already session-scoped while `model.persist_switch_by_default` is off. That writes the session model, and the next resume uses it. New conversations already use config default `gpt-6.1-terra`.
- **(c)** Contact lookup also uses the names Zola knows for a person: nickname, and how Brian refers to them.
- **(d)** Group texts carry the individual sender. The phone side already provides `sender_raw`.

## Phase 4

Brian, verbatim: "Proceed to commit and merge". Docs only. Stable is not touched. This progress doc is the only change. Merge `--no-ff` into `main`. Tag `p11-t7-promote-docs` on the merge commit. No gate: the merge changes only this progress doc.
