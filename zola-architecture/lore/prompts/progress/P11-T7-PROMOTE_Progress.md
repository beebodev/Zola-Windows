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

Database: last recorded schema 2; current `SCHEMA_VERSION` 15. Import keeps notes; conversions 0. Last T6 dry run: 20 entries, notify 8, unknown 12, duplicates 0, revived 0. Notebook sizes then USER 2320 / MEMORY 244. This promotion's dry run has not been run. Forget journal: `%LOCALAPPDATA%\hermes\forget-journal\zola.jsonl` (does not exist yet). Restore of a promotion backup puts `fix-memfile-guard` back; old code does not read the journal, so post-switch forgets come back. That stays on the privacy page.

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

The release tag `p11-t7-promote` goes on the `main` merge commit that includes this fix. Phase 4's docs merge will be tagged `p11-t7-promote-docs` later. Dry run has not been run.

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

Full suites `20261228-133037` PASS. Promote gate `20261228-134349` PASS on `1ec92c2`. Commits after `1ec92c2` change only this progress doc, so that gate stands. Dry run has not been run.
