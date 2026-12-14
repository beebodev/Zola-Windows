# P11-T6 Phase 3 — Claude's review (v1.0, 2026-12-14)

Reviewed: Cursor's Phase 3 STOP report, and the diff `C:\Users\test\Dev\zola-spikes\prompts\P11-T6_Phase3.diff`
(`git diff abfd5a9`, tip `9319894`, 230,015 bytes). I read the code and tests named below myself; the findings cite the
diff.

## Verdict

**Phase 3 is not met.** The storage half is largely sound: schema 8, the renderer with one header and no silent drops,
the journal written first with cancel markers, the import, the startup order and the Memory row. But the part Brian talks
to doesn't work as approved, and several tests don't prove what their names say. Three findings block on their own:

1. **Her new tools aren't offered.** `test_dev_tool_names_unchanged_base_vs_tip` (`test_p11_t3_phase4.py` ~725) asserts
   `added == set()`: the dev list loses `memory` and `forget_memory` and gains nothing. After the switch, dev Zola has
   **no way to save or forget at all.** Item 9's approved table offers `zola_save`, `zola_undo` and `zola_forget_scope`.
   The report's "the tool name-and-description hash is equal on both" is consistent with this defect; it isn't evidence
   that nothing is wrong.
2. **The old save rule fails open.** `notebook.save_entry` imports `hermes_plugins.zola_workspace.guards`, then
   `guards`, and on `ImportError` sets `evaluate_memory_taint = None` and **saves without the check**. Under serve's
   module names, that import is exactly the kind of path T4 found silently missing. The rule that decides every tainted
   save (PD-09, G-OLD-RULE) can switch off without anyone seeing it. It also breaks "no plugin imports another plugin's
   module except through the approved resolver" (G-COLD-LOAD).
3. **Phrase-to-scope matches the whole sentence against fixed strings.** `phrase_scope.handle` compares the model's
   `phrase` to exact strings: `"forget that email"`, `"forget the last two emails"`, `"bring … back"`, then falls back to
   treating everything after "forget " as a name. Consequences:
   - any paraphrase ("forget the email I just read") is `unparsed`;
   - "Forget that the north window latch sticks in winter" (G2's own line) becomes a "name" of seven words, and
     `run_keys` only covers 1–4-word runs, so the result is `not_in_store`. G2 fails as designed;
   - topic and class scopes ("forget Micah's car trouble", "forget health stuff about Micah") aren't reachable;
   - the wording-table tests pass because they type the table's exact strings, so they prove the switch statement, not
     the behaviour.

## Other findings

4. **G-NARROW broken in `_forget_name`.** With no matching entity, "forget Nia" forgets **every active notebook entry
   whose text contains the name**, without asking. That's T5's over-deletion pattern again (shared words decide
   deletion), and it contradicts worked case A and C9 (ask first).
5. **Confirmations trust the model.** `_answer_pending` treats `confirm is True` from the tool arguments as a yes, and
   accepts the legacy `confirmed` argument. G-BOUND-CONFIRM: "the model's word that Brian confirmed is never enough."
   Revalidation checks only one row's `notebook_entries.generation` ("if current is not None … and generation"). It
   doesn't recheck that the target ids still exist, aren't archived, forgotten or merged, or that the store's read
   generation hasn't moved.
6. **The save path skips the lock and the generation.** `save_entry` runs `INSERT` and `commit` outside `store.locked`
   and doesn't bump the read generation (G-LOCK-GEN). Its duplicate check ignores `record_state`, so re-saving something
   that was forgotten returns "Say you already have it." That's a false statement (G-PROMISE).
7. **Which file a save goes to depends on sensitivity.** `ordinary` → `USER.md`, anything else → `MEMORY.md`. Approved
   item 3: the file comes from a tool argument (about Brian and his people → `USER.md`; the world → `MEMORY.md`).
8. **Planted-writer tests are fake.** `test_planted_second_writers_fail` and
   `test_census_fails_on_planted_journal_writer` append a function to a string and then count it in that same string.
   That's exactly T4's lesson ("a string they had just appended"). The report admits they "do not parse that string
   through the SQL census." G-ONE-RENDERER and G-ONE-FORGET for the journal are therefore unproven.
9. **Vacuous and weak tests.**
   - `test_journal_unmatched_does_not_block`: `assertTrue(started["ok"] or again["ok"] or True)` can't fail.
   - `test_session_boundary_fresh_and_resume` checks only the status file's fields. Nothing proves that create, resume or
     submit is refused, and the client gate has no check of its own.
   - Row 28: `assertIn(two["state"], {"complete", "ask"})` accepts either outcome, so the label isn't fixed.
   - `test_rollback_pre_cutover_backup` restores a store that already has `notebook_entries`. A real pre-cutover backup
     has the old notebook files and a schema-3 or schema-7 store, and the forgotten entry must then be skipped by the
     **import** at startup. That path is untested.
10. **The client gate fails open when the status file is missing.** `MemoryGate.Allows` returns true when there's no
    status file ("stable and tests keep working"). On a profile that has already cut over, a plugin that dies before
    writing the file lets a session start with a stale notebook. Also, `RequireMemoryReady` throws
    `InvalidOperationException`, and nothing shows that Brian is told in plain words rather than seeing an error or a
    crash.
11. **C2–C5b aren't run through the production path.** `test_c2_c4_c5_c5b_stable_equivalent` compares `_live_decisions()`
    rows C02, C04, C05 and C09 with the capture, and asserts `cutover_enabled` is false. Phase 4 must show that the
    decisions are reached through the `zola_save` handler on the dev setting, and through the `memory` tool on the stable
    setting, and must name which row is C5b.

## Accepted

- The schema 8 tables and registry entries.
- The renderer's header, its no-drop behaviour and its `notebook_full` refusal.
- Sensitive entries are kept out of the files.
- The journal-first order with intent, committed and cancelled markers (`test_journal_crash_points_and_cancel_failure`,
  and the four crash tests, which do restore and replay).
- The import and the origin table.
- The startup sequence and the startup id = serve pid.
- The Memory row.
- The episode attribution bound.
- The boolean account check.
- The file-check flip test with both settings.
- The recorded deviations: pins captured after the fact on `abfd5a9`, and the single commit with its file-to-step map.
- The verified SOUL hashes, and the pre-track copy for Phase 5's restore.

The gate passing on `9319894` is real, but it can't be read as "Phase 3 met" while findings 1–3 stand.

## Phase 4 fixes (Claude's; Brian approves)

F1. **Offer the tools.** On the dev setting, offer `zola_save`, `zola_undo` and `zola_forget_scope`. The tool-list test
asserts exactly: removed `{memory, forget_memory}`, added `{zola_save, zola_undo, zola_forget_scope}`, everything else
unchanged by name and description hash. Record the three description hashes, and add them to G-PREFLIGHT's approved
list.

F2. **The save rule fails closed.** Reach `zola_workspace.guards` only through the approved cross-plugin resolver. If the
guard can't be reached, the save is refused (`save_rule_unavailable`) with one content-free event. It never saves.
Test in a fresh interpreter, with both plugins loaded under their serve module names: a tainted save without Brian's
words is refused through the registered `zola_save` handler. A second test makes the guard unreachable and asserts the
refusal.

F3. **Run the old rule through the production path.** The decision table and C2, C4, C5 and C5b go through the
`zola_save` handler (dev setting) and through the `memory` tool path (stable setting). Name the C5b row.

F4. **Fix the save path.** Run it under `store.locked`, with the read generation bumped in the same transaction. The
duplicate check counts only `active` rows; re-saving something forgotten is a new save unless suppression or archive
refuses it. The file comes from a required tool argument `about` (`brian_or_people` → `USER.md`, `world` →
`MEMORY.md`), not from sensitivity.

F5. **Rebuild phrase-to-scope around a scope the model chooses and targets code resolves.** No whole-sentence string
matching. Schema:
- `scope`: an enum the model picks: `fact`, `email`, `text`, `person_or_thing`, `topic`, `health`, `bring_back`,
  `erase_all`;
- `about`: Brian's words for the target;
- `count`: for emails and texts;
- `keep_nothing_new`: a boolean;
- `choice`: when answering an ask-which.

Code resolves:
- `fact`: active notebook entries and claims ranked by word-run overlap with `about`. One clear match → forget it.
  Several → ask-which. None → `not_in_store`;
- `email` / `text`: items seen this session on that channel, newest first, as now;
- `person_or_thing`: the entity by name. With older notes → the C9 question. With no entity → the F6 question;
- `topic` and `health`: T5's scopes;
- `keep_nothing_new`: T5's suppression, or an archive for a whole person or thing, or the name key when nothing is
  stored.

The model only chooses the kind of forget. What gets removed is decided by code and bound by G-BOUND-CONFIRM and
G-NARROW, so a wrong choice can only lead to a question or a refusal, never to removing something else. Tests: T5's rows
1–22 and rows 26–37 go through the handler. Each live line (G2, G7, G9, G10) also passes in at least two paraphrases.
Row 28 gets two fixed tests, one per outcome.

F6. **G-NARROW in a name forget.** With no entity, notes that mention the name are never forgotten silently. She asks
through the bound confirm ("I have N notes that mention Nia. Forget those?"). Nothing is removed before that answer.

F7. **Confirmations come from Brian's own turn.** A choice, a yes or an erase confirm is checked against the text of
Brian's latest user turn, read in plugin code the way Phase 8's send approval is. `confirm` and `confirmed` in the tool
arguments are never enough on their own. Before anything is removed, revalidate under the lock: the target ids still
exist, aren't archived, forgotten or merged, the source-key hash is unchanged, the store's read generation hasn't moved
for those targets, and the session matches. Tests: the model passes `confirm=true` while Brian's turn says something
else → nothing removed. A target archived or forgotten while pending → `binding_changed`.

F8. **Real tests.**
- The planted notebook writer and planted journal writer go into a temporary copy of the plugin tree that the real
  census scans, and the census fails.
- `test_journal_unmatched_does_not_block` asserts that startup is ready and that one `journal_unmatched` event is
  logged.
- A pre-cutover rollback test: the old notebook files plus a schema-3 or schema-7 store, the journal from a
  post-cutover forget, then startup (migrate, replay, import). The entry isn't imported and isn't in the file.

F9. **The client fails closed.** The plugin writes a persistent cutover marker in `zola_memory/` at the first import.
When the marker exists and the status file is missing or doesn't match, the client refuses create, resume and submit.
Profiles without the marker (stable) are unchanged. On a refusal, the conversation shows plain words, for example "My
memory isn't ready yet, so I can't start a conversation.", and the Memory row shows ERROR. No unhandled exception
reaches the user. Add client checks for: a ready file with the current pid; a stale pid; marker present with the status
file missing; no marker; create, resume and submit each refused when not ready.

F10. **Re-run the gate on an idle machine**, with the memory suite's time recorded. It's now at 77 s, and
`test_bounded_stress_no_access_violation` hit 120 s twice under load. Don't change `TimeoutSec`.

After F1–F10: the full suites, the gate, the updated UTF-8 diff at the same path, and the assertion table with every
row's file:line. Rows that were fake or weak (F8, F9 and row 28) are shown failing on a real planted break.
