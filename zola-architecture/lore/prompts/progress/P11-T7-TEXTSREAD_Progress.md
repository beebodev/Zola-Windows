# P11-T7-TEXTSREAD Progress

Branch `p11-t7-textsread` from `main` at `e669425` (tag `p11-t7-texts-read`).
Review file `claude/P11-T7-TEXTSREAD_Review_v1.0.md` was not on disk. The review items in the request were binding.
Hermes stays at `345cd2b`. Stable was not touched during the fix. Notebook limits stay 4000 / 4400.

## Installed history miss

Installed rollback companion `c6db8d4` returned group MMS and old SMS for this contact. Direct 2-participant MMS with the exact `+1` address are in `content://mms`. Number format was not the cause.

Shell replay of the installed MMS path, counts only:

- Addr lookup `Inbox.kt` 151–167: 190093 addr rows. Types 137 = 73101, 151 = 53103, 130 = 63889, others = 0. Unique MMS ids 129594.
- First 200 unique ids by `msg_id DESC`: 154 direct, 46 group.
- MMS read `_id IN (...)` `Inbox.kt` 55: 200 found. Direct 154 and group 46 survive. Direct threads 1, the SMS thread. Group threads 5.
- Date-sorted top 50 `Inbox.kt` 57: 32 direct, 18 group. Newest direct 2026-12-29.
- Live reads returned 50 items. The earlier counted result was 46 group MMS plus 4 old SMS, matching the 46 group rows in that window.
- `onHistory` marks `is_group` from participant count and does not drop 2-person rows. The direct rows are absent from the MMS result of `Inbox.history` at lines 51–57.

## Fix

Failing test first: a direct 2-participant MMS from the contact, newer than the group rows, must be returned.

The digit-scan is reversed. History uses exact-variant matching. MMS lookup uses the contact's threads, with selections, `date DESC`, and a LIMIT. No unfiltered scan. Timing test at 92,000 matching MMS rows. Pings are answered on their own thread while a read runs. Reads honour `deadline_ms` and release the wake lock on timeout. PC-side local time and capped handling stay.

Fix commit `ef7fab65ad4a7906232b5ad1692c6dba0b38b42b`.

## Promote gate

Committed tip `ef7fab65ad4a7906232b5ad1692c6dba0b38b42b`. One promote gate, Zola closed, first run `20261229-132615`: PASS, exit 0. `kotlin_unit` 106, floor 101. Logs: `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261229-132615`.

## Review accepted

Claude's review is accepted: MMS lookup by contact threads with selections, `date DESC` + LIMIT; digit scan reversed; 92k timing test; ping answered during a slow read; `deadline_ms` honoured; gate PASS first run on `ef7fab6`. Commits after `ef7fab6` change only this progress doc, so that gate stands.
