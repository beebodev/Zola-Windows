# P11-T7-TEXTSREAD-V12 Progress

Branch `p11-t7-textsread-v12` from `main` at `2aba936` (tag context: texts-read merge).
The review items in the request were binding.
Hermes stays at `345cd2b`. Stable was not touched during the fix.

## Remaining miss

After `READ_RESTRICTED_MESSAGES` allow, live reads returned today's direct rows. Today's group thread was not discovered: its `recipient_ids` holds a single group id, not member ids, so listed-recipient matching never saw the contact.

## Fix

Failing test first: a group thread whose `recipient_ids` is a single group id, with a recent message from the contact, is found and its rows returned.

Thread discovery is listed-recipient threads plus threads where the contact sent a recent MMS. Sender discovery uses `content://mms/addr` type 137 with the exact number variants, newest first, the newest 500 matching addr rows, then those thread ids. Exact-variant matching, `thread_id IN` + `date DESC` + LIMIT, ping/read thread split, `deadline_ms` with wake-lock release, and the 92k timing test stay.

Health and history results report `read_restricted_messages`. If the mode is not allow, Zola tells Brian once how to turn it back on.

Companion versionCode 12 / 1.1.3. Diagnostic logging stays counts-only. No dirty build.

Fix commit `7e37fc4513ca3a8afad3213c7ca5d11819029afb`.

## Promote gate

Committed tip `7e37fc4513ca3a8afad3213c7ca5d11819029afb`. One promote gate, Zola closed, first run `20261229-180604`: PASS, exit 0. `kotlin_unit` 108, floor 101. Logs: `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261229-180604`.

## Review accepted

Claude's review is accepted: v12 sender-based thread discovery, newest 500 addr rows; `read_restricted_messages` reported; gate PASS first run on `7e37fc4`. Commits after `7e37fc4` change only this progress doc, so that gate stands.
