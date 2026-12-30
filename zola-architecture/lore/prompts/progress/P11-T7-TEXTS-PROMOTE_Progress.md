# P11-T7-TEXTS-PROMOTE Progress

Prompt: `P11-T7-TEXTS-PROMOTE_Prompt_v1.0.md` SHA-256 `e443179bfe4c4d3f1ba5e4078c2594ff97a0a30c1e6331b73f42b42a63c0b652` (verified).
Tag `p11-t7-textsread-v12` is on `main` at `9d2cae47b3f026fc61fe14ca84dbab6c5ccbb164`, and that commit is also `origin/main`.
The leftover local branch named `p11-t7-textsread-v12` was renamed to `p11-t7-textsread-v12-merged-tip` so Prepare could peel the tag.
Hermes pin `345cd2b`. No Hermes edits. No config or SOUL change. No phone change. Companion v12 was already on the phone.
Docs branch `p11-t7-texts-promote` from `main` at `9d2cae4`.

## Phase 1

Phase 1 was read-only. `-Prepare` was not run then. Live stable was `p11-t7-prov`. Live plugins matched that tag: 99 files.

Expected plugin diff against live `p11-t7-prov`: **0 added, 3 changed, 0 removed.**

Changed:

- `plugins/zola_phone/runtime.py` live `984b69150a13d5e9af4f6ccd0f79d8cde7d8e4ee2a71b75400d26f95aef2a458` → tag `241c480d0b6e6f30c5ef503d274ed7b3ad9e79bb64df14136e5c47a757463770`
- `plugins/zola_workspace/contracts/phone_protocol.json` live `f75cc83a1f4c8426508fdab4ece365dff9881a268df3692a9167d2a96b68cf72` → tag `9038f4296cb65fd12807cbfdb54a8b6f7dd3e9f3fa660b50eb1d88ed41786f01`
- `plugins/zola_workspace/phone_tools.py` live `5b12423d261b2323c2b6092fc738987a491ebd5cb04b9b2184579a9984ad49dd` → tag `2e7f52cdd421fd0b862988cac8091ed41337716931da3230dabe4c977f5d7d0b`

`zola_memory` is identical on both tags. `SCHEMA_VERSION` stays 15. No memory-store data change. The permission notice can write or delete `phone/restricted_messages_told`. That flag was absent. Config SHA-256 `51080F46857519F410F6D50395857636BF4EEA159C9FE300CCE83BC9FFDBEF93`. SOUL SHA-256 `8CC1CCCA4B708AEBED07292C3C43FE33D0AAA6853E315C94641D7486A1F8A985`.

P11-T7-PROV-PROMOTE Phase 4 had never run. That progress doc did not exist. This closeout creates it.

Brian's approval, verbatim: plugin list approved: 0 added, 3 changed (plugins/zola_phone/runtime.py, plugins/zola_workspace/contracts/phone_protocol.json, plugins/zola_workspace/phone_tools.py), 0 removed, exactly as listed.

## Phase 2

`-Prepare -Tag p11-t7-textsread-v12` at 2026-12-30 07:48, commit `9d2cae4`, client build hash `49aea9500c37cb460405ade041ea49306e3c8c101c9cddfbf913b6c76e89cec9`. Plugin diff matched the approved 0 added / 3 changed / 0 removed. The first Prepare attempt stopped on the ambiguous tag name. Prepare then hit the same temporary worktree cleanup error as the last promotion (`Filename too long`). The leftover folder was removed. The prepared build stayed intact.

Brian, verbatim: "Zola is closed". Detector confirmed closed.

Backup `p11-t7-textsread-v12-20261230-075227` at `C:\Users\test\Zola\stable\backups\p11-t7-textsread-v12-20261230-075227`. Restore drill PASS: databases 5, files 907, credentials 5, hash-checked. Plugins now match the prepared tag set: 99 files. `current.txt` `p11-t7-textsread-v12`. Desktop and Start menu shortcuts point to `C:\Users\test\Zola\stable\p11-t7-textsread-v12\Zola.Client.exe`. Config and SOUL hashes unchanged.

Restore command, if needed, with Zola closed: `C:\Users\test\Dev\zola-windows\tools\stable\Restore-Stable.ps1 -Backup p11-t7-textsread-v12-20261230-075227`.

## Phase 3

Brian's checks and experience, verbatim: "Direct and group messages are working fine." "No python pop up this time." And: "she can't see group names" — her reply ended "The phone doesn't show me the group's name, though, so I can't confirm every message was in the same chat."

Log check, fields only. Session `20261230_075901_35055b`. Model `gpt-6.1-terra`. No `session_search`. No `terminal` tool in that session. Earlier text-read sessions on 2026-12-28, 2026-12-29, and 2026-12-30 07:31 did call `terminal`.

Successful `phone_read_texts` reads:

| Time | count | capped | ms |
|---|---|---|---|
| 07:59:44 | 50 | true | 6500 |
| 08:01:31 | 50 | true | 4094 |
| 08:02:36 | 20 | true | 3858 |

Phone history: three reads, each `capped=1` `kept=50`. Health frames from 07:59:00 through 08:05:27: `read_restricted_messages=allow`.

Logs do not carry message fields, so local `when` is not in the logs. The live store was not opened. Live `phone_tools.py` hash equals the tag, and that file writes `when` from `_local_when`. Brian said times were said naturally, and no python popup appeared.

`zola_phone`, `zola_workspace`, and `zola_memory` logged no errors in that window. `errors.log` has the usual browser, image, and connector `check_fn` warnings, and "Stored system prompt is null" rebuild warnings. Turns finished complete.

## Follow-ups

Not done in this promotion.

- The `phone/restricted_messages_told` flag lives in the `phone/` folder beside the pairing key. Move it out of that folder later.
- Check whether group names are readable on this phone (MMS subject, thread data).
- She identifies a group by its members, and treats the older-style thread and the chat-mode thread of the same group (for example threads 61 and 1752) as one conversation.

## Phase 4

Brian, verbatim: "Proceed to commit and merge". Docs only. Stable is not touched. This progress doc and `P11-T7-PROV-PROMOTE_Progress.md` are the only changes. Merge `--no-ff` into `main`. Tag `p11-t7-texts-promote-docs` on the merge commit. No gate: the merge changes only these two progress docs.
