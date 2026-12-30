# P11-T7-PROV-PROMOTE Progress

Prompt: `P11-T7-PROV-PROMOTE_Prompt_v1.0.md` SHA-256 `25b218045821fde2cda55b052e9f790323418323d70a006aae5613ea9dbdd775` (verified).
Tag `p11-t7-prov` is on `main` at `c6db8d4b316e2561682ff1de248c3792475a28e0`.
The leftover local branch named `p11-t7-prov` was renamed to `p11-t7-prov-merged-tip` so Prepare could peel the tag.
Hermes pin `345cd2b`. No Hermes edits. No config or SOUL change on this promotion.
Phase 4 of this promotion did not run on 2026-12-29. This doc is written at the P11-T7-TEXTS-PROMOTE closeout.

## Phase 1

Phase 1 plugin compare against live `p11-t7-promote`: **0 added, 11 changed, 0 removed.** 99 comparison files. `zola_tools` and `zola_phone` unchanged.

Changed: `plugins/zola_memory/forget.py`, `plugins/zola_memory/store.py`, `plugins/zola_memory/world/after_save.py`, `plugins/zola_memory/world/assembler.py`, `plugins/zola_memory/world/claim_engine.py`, `plugins/zola_memory/world/claim_writer.py`, `plugins/zola_memory/world/notebook.py`, `plugins/zola_memory/world/outside.py`, `plugins/zola_memory/world/phrase_scope.py`, `plugins/zola_memory/world/save_gate.py`, `plugins/zola_workspace/phone_tools.py`.

No schema change. Copy opened at schema 15. Supported version 15.

Brian, verbatim: "Zola is closed". Detector confirmed closed. Counts-only dry run on copies through the shipped code. Copies deleted. Live file hashes unchanged.

| Item | Count |
|---|---|
| Active text notes | 21 |
| Active text notes with no sender | 21 |
| Active email / sms / mms notes | 0 |
| Active text notes with a sender label | 0 |
| Text claims, all states | 0 |
| Text claims whose party can't be confirmed, or differs | 0 |
| Same-entity claims | 0 |

Set-aside on the copy used the shipped forget path, name key from `senderless kept message lines`.

| | Before | After |
|---|---|---|
| Active notes | 41 | 20 |
| Set-aside notes | 0 | 21 |
| Forgotten notes | 1 | 1 |
| Those 21 still active | 21 | 0 |

A second set-aside changed 0 notes. Bring-back on the copy restored all 21. Claims stayed 0.

Brian's approvals, verbatim:

1. Plugin list approved: 0 added, 11 changed, 0 removed, exactly as listed.
2. Dry-run counts approved: schema 15, no change; 21 active text notes, all with no sender; 0 text claims; 0 same-entity claims.
3. Set-aside approved: the 21 sender-less text notes, through the normal forget path, reversible.
4. Text claims whose party can't be confirmed: none found; nothing to do.

## Phase 2

`-Prepare -Tag p11-t7-prov` at 2026-12-29 07:39, commit `c6db8d4`, client build hash `6fee9b29d1a25117e602f653740809de607c44bcb5525bcded516c3f728dddcc`. Plugin diff matched the approved 0 added / 11 changed / 0 removed. Prepare hit the temporary worktree cleanup error (`Filename too long`). The leftover folder was removed.

Brian, verbatim: "Zola is closed". Detector confirmed closed.

Backup `p11-t7-prov-20261229-074101` at `C:\Users\test\Zola\stable\backups\p11-t7-prov-20261229-074101`. Restore drill PASS: databases 5, files 907, credentials 5, hash-checked. Plugins matched the prepared tag set. `current.txt` `p11-t7-prov`. Desktop and Start menu shortcuts pointed to `C:\Users\test\Zola\stable\p11-t7-prov\Zola.Client.exe`. Config and SOUL hashes unchanged.

Live set-aside matched the dry run. Schema stayed 15.

| | Before | After |
|---|---|---|
| Active notes | 41 | 20 |
| Set-aside notes | 0 | 21 |
| Forgotten notes | 1 | 1 |
| Active text notes with no sender | 21 | 0 |
| Text claims | 0 | 0 |
| Same-entity claims | 0 | 0 |

The 21 lines were set aside through the shipped forget path. They no longer recalled or rendered. Read-only verify: config parsed; memory toolset disabled; `zola_memory` enabled; notebook USER 2311/4000, MEMORY 296/4400; schema 15.

Restore command, if needed, with Zola closed: `C:\Users\test\Dev\zola-windows\tools\stable\Restore-Stable.ps1 -Backup p11-t7-prov-20261229-074101`.

## Phase 3

Brian's Phase 3 checks, verbatim: "When I asked if Breanna texted me today, she said no and mentioned texts from last night that were in a group text. However, Bree did text me directly this morning at 4am. It seems she can only grab one or the other, but not check for both group and direct texts." And: "When checking text messages, it requires approval for the python command. I noticed this yesterday as well." Everything else worked fine. Don't restore.

Brian's experience words for that promotion, verbatim: "Everything else worked fine."

No separate verbatim line was recorded for "What do you remember about me?"

Later 2026-12-29 re-check words, verbatim: "Done. She brought up the group texts, but not the direct texts." And: "Done. It brought up the direct texts this time. It didn't seem to catch the group texts though."

Those misses led to the texts-read companion work, then `p11-t7-textsread-v12`. That later work is recorded in `P11-T7-TEXTSREAD_Progress.md`, `P11-T7-TEXTSREAD-V12_Progress.md`, and `P11-T7-TEXTS-PROMOTE_Progress.md`.

## Phase 4

Brian, verbatim: "Proceed to commit and merge". This progress doc is created with the P11-T7-TEXTS-PROMOTE docs closeout. Merge `--no-ff` into `main`. Tag `p11-t7-texts-promote-docs`. The earlier planned tag `p11-t7-prov-promote-docs` was not created.
