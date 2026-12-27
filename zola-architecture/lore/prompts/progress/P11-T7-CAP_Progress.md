# P11-T7-CAP Progress

Prompt: `P11-T7-CAP_Prompt_v1.0.md` SHA-256 `b6f10cd8e27c99a8af29f3daa56abea5990adfdbea13c2b3b26f733f25579707` (verified).
Brian chose option 1. Branch `p11-t7-cap` from `main` at `da9eb38` (tag `p11-t7`). Worktree `C:\Users\test\Dev\zola-windows-cap`.

## Read first

`_mark_seen_only` in `hermes-plugins/zola_memory/world/fingerprints.py` lines 1307–1347 writes the over-cap row. `capture_shown` lines 1410–1436 refuses to enqueue when the session queue already holds `_CAPTURE_CAP` (8). The over-cap item is inserted `state = 'seen'` with no shingles and no signature. The text is not stored. The log writes `capture_capped`.

`coverage()` lines 1545–1588 returns `unknown` when any open row is not `present`, including a `seen` row. A `gap` row is also `unknown`. after_save reads coverage in `snapshot()` (`after_save.py` 122–157) at turn end, and stores that value on the `after_saves` job. The job later uses `snap["coverage"]` when it decides whose words a sentence is (`after_save.py` 412, 484, 580). `save_gate._attribute` (`save_gate.py` 361–422) is the authority: unknown coverage keeps his sentence as an unchecked note unless the quote is already present or forgotten.

`_drain` lines 1350–1373 pops the session queue. When the queue is empty it drops the worker and returns. Over-cap items were never queued, so the worker never sees them again.

Shingling later can race with a forget. A queued item may already have a pending row. A capped item has a `seen` row and no blob. `forget_fingerprint` keeps a blob as `forgotten`. A `seen` row with no blob is deleted, and source forget then calls `mark_unaccounted`, which writes a gap. `capture()` writes `seen` and then `present` for the same item id. If the worker still holds the text after that forget, a later shingle would put the row back. `forget_touches` only runs when capture was given a generation. The live `capture_shown` path leaves generation at -1, so that check does not run. The existing forget path already removes the hashes. The later shingle has to refuse an item whose row is gone, forgotten, or named on a forget recovery row.

## Work

Failing tests first. Build, live check, measurement, suites, and the gate follow.
