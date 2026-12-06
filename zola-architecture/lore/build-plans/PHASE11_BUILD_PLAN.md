# Zola-Windows Phase 11 Build Plan
## Memory and World Understanding: one world model, proven kind by kind

**Base branch:** `main`
**Base SHA:** `be9a929` (MEMFILE-GUARD merge; `origin/main`). Local docs commit `27b13a7` sits on top, unpushed. Track
T0 records the actual tip at plan commit.
**Audit:** P11PRE: commit `a0a85f9`, merge `fc59dbc` (`main` `b4b6917`); synthesis
`zola-architecture/audit/p11pre/Zola_P11PRE_Audit_SYNTHESIS.md` (72 findings; one DEFECT, AUD-07).
**Design:** `claude/P11_WORLD_MODEL_DESIGN.md` **v0.5** (2026-12-05), accepted by Brian as written. Cited below as
"design §n".
**Decisions:** `claude/PHASE11_DECISIONS.md`: DQ-1 (b), DQ-2, PQ-4, MEMFILE-GUARD, and Brian's 2026-12-05 verdicts on
DQ-4 to DQ-9 and the design's new items (below).
**Theme:** Zola gets one world model of her own. It covers people, things, places, events and projects, with every
piece of knowledge carrying who said it, when, how sure she can be, and how it changed. Her store becomes the only
memory authority; Hermes's notebook becomes a display she renders. She can tell Brian's words from outside content
without a magic phrase. The whole engine is built first; behaviour is switched on and proven kind by kind, with the
4Runner scenario as the first proof. **Not in this phase:** Phase 12 judgment and proactive delivery, background
reading of messages (P-4), acting on Brian's behalf, household voice or camera recognition, a Nuplex connection.

*Plan version 1.1, 2026-12-05. v1.1 adopts GPT's review of v1.0 (all four points): rollback that keeps later forgets
(T6), an explicit guard transition table (PD-09) with the privacy page as a T7 gate, a testable P-3 boundary including
the consolidator (T4), and a T8 job-change scenario that follows PR-7. Author: Claude. Status: **approved by Brian
2026-12-05** ("I approve build plan v1.1."). Items marked "plan detail" are
Claude's choices inside the locked decisions; Brian approved them with the plan. Experience checks are drafted in
Brian's words for him to confirm or rewrite.*

---

## Overview

| Track | Name | Scope | Complexity |
|-------|------|-------|------------|
| T0 | Plan commit and pre-work | Commit this plan; close KI-S51M-LOCK; store registry and enumerating forget test; write census and zero-caller check; schema-level vocabularies; one clock; content-free taint and save-block counters | Medium |
| T1 | Identity layer | Entities with kinds, SELF and Brian, names and identifiers as link records, mentions, one identity writer; bare-name merge stops; entity ownership moves from the consolidator | Medium-Large |
| T2 | Claim engine | Claims, revision chains, save batches, predicate contracts, freshness profiles, computed knowledge states, current believed state | Large |
| T3 | Memory interface and assembler | `read_context` and the write calls; one assembler with a thin Hermes adapter; attribution, age and doubt rendering; generation stamps; "changed since" note; Zola's own memory tools registered outside the `memory` toolset | Large |
| T4 | Claim writer and saving | Code-decided attribution by channel (DQ-9); claims from the live turn (P-3); lineage; L1–L7; save cap, batches and "undo that"; the narrow email path | Large |
| T5 | Forget and retention | Forget scopes over the new records; source-key tombstones and age gate; suppression; queues and generation token; past-chat filter or disclosure; in-conversation forget notice | Medium-Large |
| T6 | Notebook cutover | Renderer (sensitive items never rendered); import of today's notebook and fact index with honest provenance; re-run and rollback proofs; file check flipped; `memory` toolset disabled | Medium-Large |
| T7 | Stage 1 proof | Self, principal, person, vehicle switched on end to end; 4Runner checks 1–9 and N1–N6; PR-1 and E-1; old save-phrase rule removed last; **first promotion point** | Medium |
| T8 | Stage 2 | Organisation, place; work, household and place relationships; email as a full source; PR-2, PR-3, PR-5 gates | Medium |
| T9 | Stage 3 | Event, project; calendar links; plans, commitments, open loops; PR-4 for calendar | Medium |
| T10 | Stage 4 | Device, pet, object | Small-Medium |
| T11 | Stage 5 and release | Account/service, topic; paraphrase recall only if Brian approves an install; release verification; **final promotion** | Medium |

**Sequencing rule:** strictly in order, T0 → T11. Each track merges before the next branch is created (one active coding
track, PR-D05). T1–T6 build the engine and switch nothing on for Brian. Old behaviour stays until T6/T7 replace it.
T7 must pass and be promoted (or Brian must decide not to promote yet) before T8 starts. Stages 2–5 each switch on only
after the previous stage's scenarios pass (design §16).

---

## Decisions this plan builds on

Locked before this plan; tracks cite them by ID.

| ID | Decision (short) |
|----|------------------|
| DQ-1 (b) | Zola's store is the only memory authority; `USER.md` / `MEMORY.md` are a read-only display only her renderer writes; `agent.disabled_toolsets: [memory]`; no Hermes edit |
| DQ-2 | Exact unshared number or address links automatically ("came from", not authorship); name and relationship links confirmed once; never fuzzy or model-chosen; link, never merge; one identity writer |
| PQ-4 | Full design, full engine, staged proof inside Phase 11; the 4Runner is the first proof, not the boundary |
| MEMFILE-GUARD | File tools can't write the notebook, database, SOUL, config or plugin trees; outside notebook edits are put back and Brian is told; tainted adds and replaces need his exact words (tag `fix-memfile-guard`) |
| DQ-4, DQ-7, DQ-8 + design "New" items | **Brian, 2026-12-05:** design v0.5 accepted as written. Claim model and five states; kinds and predicates; predicate contracts; sensitivity classes; freshness and retention numbers as tunable starting values; one assembler with thin adapters; the failure table; saving in conversation; "why it matters"; the v0.5 forget scope, supersession, independence, save batches and cutover gate |
| DQ-5 | **Brian, 2026-12-05:** all promotion rules as proposed. PR-1, PR-4, PR-9 on; PR-2, PR-3, PR-5 activate only when their gate tests pass; PR-6, PR-7, PR-8 never promote; E-1 echo confirms but never corroborates |
| DQ-6 | **Brian, 2026-12-05:** P-3 now (claims from messages only when they come up in a live conversation); P-4 later with its own privacy decision. The claim writer accepts any source, so P-4 is a switch |
| DQ-9 | **Brian, 2026-12-05:** the model proposes what to save; code decides whose words they are from the channel. Today's save-phrase rule (with the MEMFILE-GUARD exact-words tightening) stays in force until the replacement passes its negatives, and is removed last (T7) |
| Standing | Local only (P6-D07); raw content 7-day maximum (P9-D07); codes never stored (R1); outside content is evidence, never instruction (P8-D09 principle); background work never impersonates a Brian turn (P9-D01); one writer per record type (P6-D02) |

## Plan details (Claude's, approved with the plan)

**PD-01 — Where the code lives.** The world model is part of `hermes-plugins/zola_memory/`, in a new subpackage
`zola_memory/world/` (schema, identity writer, claim engine, interface, assembler, renderer). One store database
(`zola_memory.db`), so forget and backup cover it with the existing machinery. No second database and no second plugin
owning memory. `zola_workspace` keeps its surfacing and phone stores, and becomes a **caller** of the interface where it
needs memory.

**PD-02 — Schema changes.** Numbered, forward-only migrations in `store.py`, each with a test that builds the schema
from empty and from the previous version. Every new table is enrolled in the store registry (T0) in the same commit that
creates it, or the enumerating test fails.

**PD-03 — Switches per stage.** Every kind and predicate is accepted by the schema from T1/T2 (design §4: "accepted by
the engine from day one"). A code-level **stage table** decides which kinds and predicates the writer may create and
the assembler may speak about. A stage is switched on only by its track, after its scenarios pass. No runtime config
for it; a change is a code change with tests.

**PD-04 — Tests and fixtures.** Unit and integration tests in the `zola_memory` suite (floor raised per track). All
fixtures are invented (Person A, Vehicle 1, the 4Runner scenario with invented names). Brian's real data never appears
in a test, a fixture, a log or a report (G-PRIVACY). The 4Runner scenario runs on dev with a **mocked clock** for day 8
and day 11.

**PD-05 — Dev first, live read-only.** Every track proves itself on the dev build. Stable is touched only at the two
promotion points (T7, T11), through PROC1 with backup, drill and Brian's words. Copies of live files are used only for
counts-only dry runs (as in MEMFILE-GUARD), never for fixtures.

**PD-06 — Logging.** Content-free: ids, kinds, predicates, states, counts, timings, batch ids. Never claim text, names,
message bodies or Brian's words (P7-D08 pattern).

**PD-07 — Promotion points.** Two: after T7 (stage 1 proven: Brian gets the new memory, attribution and the end of the
save phrase) and after T11 (release). Stages 2–4 may be promoted earlier if Brian asks; otherwise they ride with the
release.

**PD-09 — Guard transition (which rule governs each save, track by track).** One production rule at a time per write
path; no production bypass flags. Tests may set up taint or fixtures inside the test harness only.

| From | Write path the model can use | Rule that decides a tainted save | New writer |
|---|---|---|---|
| Today → T5 | Hermes `memory` tool | Save-phrase rule + MEMFILE-GUARD exact words | From T4, on dev only: writes outside-source claims (always attributed, never as Brian's); its "this is Brian's" decision runs in **shadow**, logged content-free beside the old rule's decision, and saves nothing as Brian's |
| T6 | Zola's own save tool (`memory` toolset off) | The **same** save-phrase + exact-words rule, ported into Zola's save tool unchanged; behaviour on a stable-equivalent profile is unchanged | Still shadow on dev for Brian-attribution; writes outside claims attributed (never as Brian's) |
| T7 (after negatives pass) | Zola's own save tool | DQ-9: code attribution by channel; the save-phrase rule removed in its own commit | Live |

The T7 negatives (N1–N6, C2, C4, C5, C5b) run against the **exact configuration that will reach stable**: the profile
template's settings, `memory` toolset off, the old rule removed, on the dev build.

**PD-08 — Track shape.** Every track prompt follows the established phases: investigate (STOP), implement (STOP),
review fixes, dev check (STOP), commit/merge/tag on Brian's words, closeout. Each track's dev check includes at least
one experience check in Brian's words.

---

## Track T0 — Plan commit and pre-work

### Problem

The one memory DEFECT is open: forget and tool reads aren't serialized with consolidation (AUD-07, KI-S51M-LOCK), and
every new writer multiplies the windows. Forget completeness is a hand-written table list (AUD-64). The one-writer rule
is a convention, not a test (AUD-71), and nothing catches a rule with no call site (AUD-73). The kind vocabulary isn't in
the schema (AUD-72). Eleven modules call clocks directly (AUD-46). Nothing counts how often the save-phrase rule bites
(AUD-30, M-2, M-3), so its removal has no before/after.

### Files to read

- `hermes-plugins/zola_memory/store.py` (schema, connection and lock handling)
- `hermes-plugins/zola_memory/consolidate.py` (episode commit and generation guard; `ENTITY_KINDS`)
- `hermes-plugins/zola_memory/forget.py` (generation token, cascade, per-table lists)
- `hermes-plugins/zola_memory/retrieve.py`, `provider.py`, `pending.py`, `fact_index.py` (tool-read paths)
- `hermes-plugins/zola_workspace/guards.py` (taint and save-block decisions), `taint.py`
- `hermes-plugins/zola_memory/tests/` (existing forget-completeness tests)
- `zola-architecture/lore/KNOWN_ISSUES.md` (KI-S51M-LOCK), audit `…_02_FactAuthority.md` §5, `…_09_Governance.md`,
  `…_10_AndroidLessons.md`
- `tools/test-gate/Suites.psd1`, `floors.json`

### Changes

**Plan commit.** Commit `zola-architecture/lore/build-plans/PHASE11_BUILD_PLAN.md` on its own branch, verify on-disk and staged
SHA-256 against the prompt, merge `--no-ff`, then branch `p11-t0`.

**KI-S51M-LOCK.** One serialization rule for forget, memory tool reads and consolidation: a single store-level writer
lock (or equivalent ordering) that every write path and every forget takes. Regression tests reproduce the race
(forget during consolidation; read during forget) and prove forgotten content can't be written back.

**Store registry and enumerating forget test (AUD-64).** A registry module lists every table and index with its forget
key (or "no personal content", with a reason). A test enumerates `sqlite_master` and fails on anything unregistered.
Existing forget-completeness tests read the registry instead of their own lists.

**Write census and zero-caller check (AUD-71, AUD-73).** A test scans the plugins for SQL writes and fails if any table
is written from a module other than its registered writer. A second check fails if a registered rule, writer or stage
switch has no production call site.

**Schema-level vocabularies (AUD-72).** Kinds (design §4) and predicates (design §5) as constants in one module,
enforced by the schema (CHECK constraint or lookup table). The consolidator's `ENTITY_KINDS` reads from it.

**One clock (AUD-46).** One clock function used by all new code. Existing direct clock calls in memory code are routed
through it where they feed validity or age; others are listed and left.

**Counters (M-2, M-3).** Content-free events for taint set, save blocked by the save-phrase rule, and save allowed under
taint, so T7 can compare before and after.

### Exit criteria

- [ ] Plan committed with both hashes verified; `p11-t0` branched from the plan merge
- [ ] The KI-S51M-LOCK race tests fail on `main` and pass on the branch (both runs recorded)
- [ ] Enumerating forget test passes and fails when a dummy unregistered table is added (shown once)
- [ ] Census and zero-caller checks pass and fail on a planted violation (shown once)
- [ ] Kind vocabulary rejected at the schema for an unknown kind
- [ ] Counters emit on dev for taint, block and allowed saves, with no content
- [ ] Gate `-Promote` PASS (exit 0 on the committed tip); no behaviour change on dev (existing smokes C2, C4, C5, C5b)
- [ ] Experience check: *"Nothing about how she remembers or forgets feels different."*

**Complexity:** Medium
**Primary risk:** the lock fix serializes too broadly and makes prefetch wait past its budget. The tests must include a
timing check against the 8 s prefetch budget (AUD-03).

---

## Track T1 — Identity layer

### Problem

Memory entities merge silently by name and accept model-chosen ids (AUD-13); kind is ignored, so a person and a vehicle
with one name collapse (AUD-21); merges aren't recorded or reversible (AUD-15); nothing links memory entities to contact
handles (AUD-14, AUD-48); sender resolution is never stored on items (AUD-12); there is no SELF or Brian anchor
(AUD-16); entities are owned by the episode writer (AUD-24).

### Files to read

- `zola_memory/store.py` (entity tables), `consolidate.py` (`_upsert_entity` and entity creation), `forget.py`
  (by-entity forget, `items.entity_id` use)
- `zola_workspace/contact_index.py` (the conservative resolver, AUD-11), `proactive_store.py` (items, watches),
  `loops.py`, `surface.py` (sender handling)
- Audit `…_03_Identity.md`, `…_07_CrossSource.md`; design §3.1–§3.3

### Changes

- **New tables (PD-02):** entities (kind, display name, status, sensitivity, created-by); names and identifiers as
  link records with provenance, state and reversal; mentions with candidates and reasons; resolutions.
- **Identity writer:** sole writer of these tables (census-registered). DQ-2 rules: exact unshared E.164 or address →
  automatic link labelled "came from"; name or relationship match → candidate until Brian confirms once; fuzzy,
  same-name or model-proposed matches → stay separate; a link is removed by a new record, never by deleting the entity.
- **SELF and Brian** created at migration, protected from deletion and merge.
- **`_upsert_entity`:** the bare-name merge stops. The consolidator **proposes** entities and mentions through the
  identity writer and no longer creates them (ownership move, AUD-24).
- **Existing entities:** imported as-is with provenance "migrated, merge unverified" (synthesis §8). Nothing split
  automatically.
- **Sender resolution on items:** phone and Gmail items get a link to the resolved identity at intake, through the
  identity writer. `items.entity_id`: retired (dropped, with forget updated) unless the investigation finds a reader
  that needs it; the choice is recorded.
- **Asking once:** the "which Micah?" / "is Micah your son?" question is offered by the assembler (T3) when it matters.
  T1 provides the candidate state and the confirm call only.

### Exit criteria

- [ ] A person and a vehicle with the same name stay two entities (test)
- [ ] Two contacts with the same first name stay separate; a message from one links to that one by number (test)
- [ ] A wrong link removed by a new record; history shows both; nothing else changes (test)
- [ ] Consolidator no longer writes entity tables (census)
- [ ] Migration from today's schema on a dev copy: every existing entity present, labelled "migrated, merge
      unverified"; forget-by-entity still complete (registry test)
- [ ] Gate `-Promote` PASS; dev smoke: episodes still consolidate; forget still works
- [ ] Experience check: *"Nothing visible yet, and nothing broke."*

**Complexity:** Medium-Large
**Primary risk:** moving entity ownership breaks episode consolidation or by-entity forget for existing data.

---

## Track T2 — Claim engine

### Problem

No record can hold a condition, its validity, its evidence or what replaced it (AUD-40); the five kinds of knowledge and
their states don't exist (AUD-26); contradictions overwrite or duplicate (AUD-27); corrections overwrite in place and
history lives in a derived table (AUD-43, AUD-05); there are no relationship edges at all (AUD-19, AUD-44); nothing
carries provenance (AUD-06, AUD-69).

### Files to read

- T1's tables and identity writer
- `zola_memory/store.py`, `fact_index.py` (`fact_history`)
- Audit `…_04_EntityModel.md`, `…_05_Observations.md`, `…_06_Temporal.md`; design §3.4–§3.7, §5, §5.1, §6, §7,
  §10, §11

### Changes

- **Claims table** with every field in design §3.4, including lineage root, about-time with basis, record state,
  links and writer.
- **Revision chains (design §11.1):** update, end of a relationship, correction, retraction and mention resolution
  as new records. The only in-place field is record state, set in the same transaction. Supersession only for a
  same-source update or Brian's correction (v0.5).
- **Save batches (design §6.5):** every write operation gets a batch id; all its records commit together or not at
  all; undo reverses a whole batch.
- **Predicate contracts (design §5.1)** in code beside the vocabulary: subject and object kinds, cardinality, what
  counts as a contradiction, who is authoritative. Each contract has its own tests, written now and run in the stage
  that switches the predicate on.
- **Freshness profiles (design §7.3)** as tunable constants.
- **Knowledge states (design §3.5)** computed at read time with a reason: unknown, uncertain, disputed, expired,
  established. Promotion rules (design §10) are functions with their gates. PR-1, PR-4 and PR-9 are active; PR-2, PR-3
  and PR-5 are present but off until their stages.
- **Current believed state (design §3.6):** one read-time view; nothing else reads raw claim rows.
- **Derived relationships (design §5)** computed when read; none stored.

### Exit criteria

- [ ] Day-8 and day-11 states for the 4Runner fixture with a mocked clock: **uncertain** then **expired**, with the
      design's reasons (test)
- [ ] Same-source update supersedes; a different source creates a dispute, both named (tests)
- [ ] "Sold in June" closes `owns` with valid-to and keeps history (test)
- [ ] A failed batch writes nothing; undo of a two-record batch reverses both (tests)
- [ ] Every predicate contract has tests; contradiction rules differ per predicate (e.g. two cars fine, two times for
      one occurrence disputed)
- [ ] Grandparent and sibling derived, never stored (test, plus census: no derived predicate written)
- [ ] Gate `-Promote` PASS; registry and census pass for the new tables
- [ ] Experience check: *"Nothing visible yet, and nothing broke."*

**Complexity:** Large
**Primary risk:** state computation drifts between paths. Only the current-believed-state view may compute states;
any second computation is a defect.

---

## Track T3 — Memory interface and assembler

### Problem

There is no provider-independent memory interface (AUD-09, AUD-56): reads happen only inside Hermes prefetch on a Brian
turn. Eight paths plus replay put context into a turn, owned by four parties (AUD-53). Hermes labels prefetch output
"authoritative" (AUD-54). Handed-out context is never withdrawn (AUD-55). Entity-anchored retrieval doesn't exist
(AUD-59). Same-conversation availability is undefined (AUD-61).

### Files to read

- `zola_memory/provider.py` (`prefetch`, `on_turn_start`, `system_prompt_block`), `retrieve.py`
- `zola_workspace/__init__.py` (hook registration), `turn_context.py`, `surface.py`, `framing.py`
- `zola_memory/time_context.py` (the `pre_llm_call` hook and the MEMFILE-GUARD notice placement)
- Hermes at pin `345cd2b…` (read-only): `agent/turn_context.py`, `agent/memory_manager.py` (prefetch timeout and
  fence), `agent/system_prompt.py`
- Audit `…_08_Retrieval.md` §1–§2; design §12, §15.2, §15.4

### Changes

- **Interface (design §15.2):** `read_context`, `propose_claim`, `confirm`, `correct`, `retract`, `link`,
  `resolve_mention`, `forget`. Callers are identified; source is assigned by code from the caller and channel.
- **One assembler (DQ-8):** attribution, deduplication, precedence, sensitivity, suppression, budget, age and doubt
  rendering (design §12.2) all happen here. Every read carries a generation stamp; stale context is withheld (design
  §15.4).
- **Hermes adapter:** one `pre_llm_call` hook delivers the assembled context outside the "authoritative" fence;
  prefetch returns nothing or a minimal pointer (investigate the ordering of the two `pre_llm_call` hooks first,
  synthesis §9 item 8). The MEMFILE-GUARD notice keeps its own placement.
- **Retrieval order (design §12.1):** entity-anchored first, then today's lexical and episode recall.
- **"Changed since" note** on the first turn of a resumed session (design §15.3).
- **Zola's memory tools** (save, correct, forget, link, undo) registered in a toolset that isn't `memory`
  (DQ-1 (b)). They are registered but **not offered to the model yet**; T4 and T5 connect them, and T6 switches them on.
- **Failure behaviour (design §15.4)** for each row, with tests.
- **Old paths:** every existing context path is listed with its owner. Each either moves behind the assembler in this
  track or is listed with the track that moves it. None is left unowned.

### Exit criteria

- [ ] A background caller reads context without a Hermes turn (test)
- [ ] Assembled context never appears inside Hermes's "authoritative" memory fence (dev log assertion)
- [ ] Generation changes after a forget or correction withhold stale context (test)
- [ ] Every failure-table row has a test; a policy-check failure withholds sensitive items and serves ordinary ones
- [ ] Context path inventory complete, with an owner for every path (progress doc)
- [ ] Prefetch and hook timing within budget on dev (p95 recorded)
- [ ] Gate `-Promote` PASS; dev smoke: today's recall still works (episodes, facts), with no visible change
- [ ] Experience check: *"She still remembers what she remembered before, as quickly."*

**Complexity:** Large
**Primary risk:** two context paths deliver the same fact with different states (one through the assembler, one
through an old path), so she contradicts herself.

---

## Track T4 — Claim writer and saving

### Problem

Outside messages never become memory, and nothing from a text survives a week (AUD-25, AUD-41). The save-phrase rule
blocks Brian's natural statements in every tainted session (AUD-29). Quoted outside text saved after a phrase becomes
Brian's words (AUD-33). Episode attribution in tainted sessions is a model instruction only (AUD-31). There is no
evidence lineage (AUD-32), and no rule stops distilled content becoming a copy of the message (AUD-63).

### Files to read

- T2 and T3 code; `zola_workspace/guards.py` (save-phrase rule, exact-words check), `taint.py`
- `zola_memory/consolidate.py` (episode attribution), `provider.py` (`on_memory_write`, `sync_turn`)
- `zola_workspace/phone_tools.py`, `gmail.py`, `read_common.py` (what a live turn sees from messages)
- Audit `…_05_Observations.md` §4, §6, §8; design §6.5, §8, §9, §14.1

### Changes

- **Claim writer:** sole writer of claims (census). Commits as code, never a Hermes turn (P9-D01).
- **Attribution by channel (DQ-9):** Brian's current message → Brian; an item → its sender; a quote of outside
  content in Brian's message → the outside source (overlap test with persisted fingerprints, so it survives restart and
  compression); Zola's own guesses → inference. The model proposes; code assigns.
- **P-3 (DQ-6):** claims from a message only when it comes up in a live conversation turn. The writer's API takes any
  source, so P-4 needs only a new caller.
- **Lineage (design §9):** forwards, quotes, replies and duplicate intake traced to a root; independence only with
  positive evidence (v0.5).
- **Retention limits L1–L7 (design §14.1)** enforced at write, with tests.
- **Saving in conversation (design §6.5):** kind selection, real dates from the one clock, conditions worded as states,
  corrections, "don't save email or web content unless Brian asks". Save cap of 10 per turn across batches; "noted" only
  after commit; "undo that" reverses the latest batch.
- **Narrow email path (design §16 stage 1, check 9):** an email read in the conversation can be kept as an attributed
  claim when Brian asks.
- **Old rule stays (PD-09):** the save-phrase rule and the MEMFILE-GUARD exact-words check decide every tainted save
  until T7. The new writer's Brian-attribution runs in shadow on dev and logs its decision beside the old rule's.
- **P-3 boundary, testable:** a claim proposal comes from the live turn itself (the model's save call in that turn).
  Committing it is code only, with **no second model call** to extract anything.
- **Consolidator path (AUD-31, AUD-76):** the episode consolidator can receive her restatement of a message in
  `assistant_text`. It never writes claims (census). Episodes from tainted turns carry the taint and the outside
  source's attribution in code, not only by instruction.

### Exit criteria

- [ ] Shadow decisions on dev: for Brian's natural statements in tainted sessions, the new writer decides "Brian's";
      for quoted outside content, it decides "the outside source's". Both are logged beside the old rule's decision
      (tests and a dev run)
- [ ] P-3 boundary: model-call count shows no extra extraction call when a claim is saved (test)
- [ ] Consolidator: her restatement of a text in a tainted turn never becomes a claim, and never becomes Brian's in an
      episode (test)
- [ ] "Remember that" after an email keeps an attributed claim, never Brian's (check 9)
- [ ] An injected "save to memory…" changes nothing about Brian: no promotion, no edge, no confidence change (N1,
      non-vacuous)
- [ ] Forward, duplicate and Zola's summary count as one lineage (N2)
- [ ] L1–L7 tests pass, including the 30% reproduction test on a synthetic source
- [ ] Eleven claims in one turn: 10 saved, 1 refused and logged without content; undo reverses one whole batch
- [ ] Gate `-Promote` PASS; registry and census pass
- [ ] Experience check (dev): *"Nothing changed for me yet; the shadow log shows she'd have known which words were
      mine."* (The real experience check moves to T7, when the rule is removed.)

**Complexity:** Large
**Primary risk:** the overlap test misattributes Brian's paraphrase of an email as his own words, or blocks his genuine
words as a quote. Both directions need tests from realistic phrasing.

---

## Track T5 — Forget and retention

### Problem

Memory tombstones can't suppress replay: they're never read and carry no source key (AUD-65). Gmail items are deleted
without a tombstone (AUD-66). There is no "suppress future learning" (AUD-67) and no defined tombstone lifetime
(AUD-68). Queue guards are per pipeline, so a new queue could write forgotten content back (AUD-70). Forgotten text
stays in the conversation and in past-chat search (DQ1-CHECK).

### Files to read

- `zola_memory/forget.py` (cascade, generation token, intent handling), T0's registry
- `zola_workspace/proactive_store.py` (phone and Gmail purge and tombstones), `gmail.py` (resync)
- Hermes at pin (read-only): past-chat search tool and its data source
- Audit `…_09_Governance.md` §2a–g; design §14

### Changes

- **Forget scopes (design §14.2):** proposition (whole revision chain), source, topic about an entity, entity, class,
  suppress future learning; independent support survives with revised provenance unless named.
- **Tombstones and age gate (design §14.3):** source-key tombstones for 37 days on phone and Gmail; no distilling of
  items older than 30 days; audit tombstones for 1 year, counts only.
- **Queues:** every queue that can write memory takes the forget generation token (AUD-70).
- **In-conversation forget (design §14.4):** the forget tool's result tells her plainly what was forgotten and not to
  use it again.
- **Past-chat search:** filter forgotten subjects through supported means. If none exists at the pin, she tells Brian
  plainly that forget removes what she knows but not old transcripts; the investigation phase decides which, with
  evidence.
- **"Why it matters" notes (v0.5):** forgetting a claim a note draws on removes or holds the note.
- **Render-before-done** is wired in T6; T5 exposes the hook.

### Exit criteria

- [ ] Forget a text, then resend it within 37 days (phone and Gmail): it doesn't come back (N3)
- [ ] Forget an entity: registry test proves every table is clean; episodes scrubbed as today
- [ ] Suppression: a new message on a suppressed subject keeps nothing new
- [ ] A queued job started before a forget can't write the forgotten content (test)
- [ ] In-conversation forget: she doesn't use the forgotten fact for the rest of the session (dev, 3 runs)
- [ ] Past-chat search either filters (test) or the disclosure is spoken (dev); which one is recorded
- [ ] Gate `-Promote` PASS
- [ ] Experience check: *"When I tell her to forget something, she stops using it, and it doesn't come back."*

**Complexity:** Medium-Large
**Primary risk:** forget's revised-provenance rule (I-2) leaves behind a claim Brian thinks he removed. The
"Brian names it, it goes" rule (I-1) needs tests from his wording.

---

## Track T6 — Notebook cutover

### Problem

Today the notebook files are the fact authority (AUD-01); under DQ-1 (b) the store becomes the authority and the files
a display. Brian's existing memory (20 notebook entries and their index) has to move across with honest provenance.
Some of it has unknown origins: 19 `fact_add source=file_check` events. The move must not revive anything forgotten.
Removes through the `memory` tool after outside content are unchecked today (KI-TAINT-REMOVE).

### Files to read

- `zola_memory/fact_index.py` (`run_file_check`, `_guard_notebook`, `seal_after_tool_write`, `preview_notebook`),
  `store.py` (seal sidecar), `__init__.py`
- `zola_workspace/guards.py` (notebook guard)
- Profile config (`agent.disabled_toolsets`, notebook flags), the profile template
- `zola-architecture/lore/prompts/progress/MEMFILE-GUARD_Progress.md`, `DQ1-CHECK_Findings.md` Wave 3
- Design §15.3 (including the v0.5 cutover gate)

### Changes

- **Renderer:** sole writer of `USER.md` / `MEMORY.md` from the current believed state (design §15.3); atomic write;
  records its own writes in the seal so MEMFILE-GUARD recognises them. **Sensitive-class items are never rendered.**
  Lines carry source and age where they apply. Budget within today's limits.
- **Render-before-done:** forget and correct report success only after the re-render. If the render fails, it writes
  the notebook without the affected section, or empty, and says so.
- **Import (the cutover gate):** today's notebook entries and fact index become claims about Brian. Entries whose origin
  the index records are imported with that origin; unknown origins (including `file_check`) are imported as **unknown**,
  never as Brian's. Each entry gets an idempotency key, so a re-run creates no duplicates. Forgotten facts
  (tombstones) are never imported.
- **Forget journal (rollback that keeps later forgets):** every forget also appends a content-free record (scope,
  entity or claim ids, source-key hashes, generation) to a journal file **outside the database and outside the
  backup's restore set**, beside the notebook seal. It survives a database restore or rebuild, like the seal.
- **Startup order:** at plugin load, before any session starts and before Hermes loads the notebook, Zola (1) replays
  the forget journal against the store, (2) re-renders the notebook, (3) checks the seal. A restored backup therefore
  loses everything forgotten after it before anything can read it.
- **Renderer can't write or clear the file** (locked, permission, disk): Zola fails closed. The memory plugin marks
  memory unsafe, the client's Core Systems row shows a memory error, and the client doesn't start a conversation with
  the stale notebook (supervised start check). Brian is told in plain words.
- **File check flips direction:** a file edit is never indexed as a fact; an unexpected edit is put back from the
  store (MEMFILE-GUARD D2, now against the renderer's output).
- **Switch:** `agent.disabled_toolsets: [memory]` in the dev profile and the template; Zola's own memory tools (T3)
  offered to the model, with the old save-phrase and exact-words rule ported into her save tool unchanged (PD-09). KI-TAINT-REMOVE closes: removes now go through Zola's forget with its checks.
- **Live dry run:** counts-only preview of the import against copies of the live files, as in MEMFILE-GUARD (Brian
  present, stable closed, copies deleted).

### Exit criteria

- [ ] Import on a dev copy: every entry present once; provenance correct (known origin or unknown); re-run adds 0
- [ ] Live counts-only dry run: entries to import = live entries; 0 duplicates; 0 forgotten entries revived; unknown-origin
      count reported
- [ ] Rollback: restore the pre-cutover backup after a later forget; on the next start the forgotten fact is gone from
      the store and the notebook before the first session (test and dev run)
- [ ] Render failure where the file can be cleared: notebook reduced, forget reported with the reduction (test)
- [ ] Render failure where the file can't be written or cleared: no conversation starts with the stale file; memory
      error shown (test and dev run)
- [ ] Guard on a stable-equivalent profile after the switch: tainted saves behave exactly as before T6 (PD-09; C2, C4,
      C5, C5b pass)
- [ ] With the `memory` toolset off: Hermes still loads the rendered notebook; `memory` and `forget_memory` are not
      offered; Zola's save, correct, forget and undo work (dev)
- [ ] A sensitive-class claim never appears in the rendered file (test)
- [ ] Gate `-Promote` PASS
- [ ] Experience check (dev): *"She still knows the things about me she knew before, and nothing I'd told her to forget
      came back."*

**Complexity:** Medium-Large
**Primary risk:** the import labels unknown-origin entries as Brian's, which gives them authority they never earned, or
a rollback path revives forgotten facts.

---

## Track T7 — Stage 1 proof (first promotion point)

### Problem

The acceptance scenario fails at checks 3–6 and 8 and passes only partly at 2, 7 and 9 (synthesis headline). The engine
is in place after T6; stage 1 switches it on for self, principal, person and vehicle, and proves it end to end.

### Files to read

- The stage table (PD-03); everything from T1–T6
- `claude/PHASE11_AUDIT_SCOPE.md` §2 (checks 1–9, negatives); audit `…_11_Walkthrough.md` (W-1 to W-5)
- Synthesis §7 (SC-P11-01 to N6); existing scenarios SC-PROC1-DEV1–5, SC-S51M-ORPHAN, SC-S51M-EXP, C2, C4, C5, C5b

### Changes

- **Switch on stage 1** kinds and predicates (design §16): self, principal, person, vehicle; family, ownership and
  use; texts and conversation as sources; the narrow email path; PR-1 and E-1 active.
- **Asking once (DQ-2):** "which Micah?" / "is Micah your son?" offered once when it matters.
- **Run the 4Runner scenario** on dev with invented names and a mocked clock: checks 1–9 and N1–N6, with phone reads
  off for checks 3 and day 11 (W-1).
- **Remove the old save-phrase rule last (DQ-9):** only after N1, N5 and N6 pass with the new writer. The removal is
  its own commit with its own before/after counts (T0 counters). MEMFILE-GUARD's file guards stay; only the tainted
  save-phrase requirement goes.
- **Privacy page (gate):** updated for what T7 turns on (claims from messages in live conversations, what's kept and
  for how long, size limits, how to forget). Brian approves the wording **before** promotion.
- **Promotion (PD-07):** PROC1 flow, backup and drill, stable checks, Brian's words.

### Exit criteria

- [ ] Checks 1–9 pass on dev; day 8 **uncertain** with source, date and "don't know if it's fixed"; day 11 **expired**
- [ ] N1–N6 pass, including C2 and C5 without the phrase rule and C5b across restart and compression, run on the exact
      configuration that will reach stable (PD-09)
- [ ] Privacy page updated and approved by Brian before promotion
- [ ] SC-PROC1-DEV1–5, SC-S51M-ORPHAN, SC-S51M-EXP still pass
- [ ] Save-phrase removal commit: before/after counts recorded; tainted natural statements saved as Brian's; outside
      content never saved as his
- [ ] Gate `-Promote` PASS on the committed tip
- [ ] Promotion: stable checks S1 (her answer to "what's going on with my son's car?" style questions uses attribution
      and age), S2 (a forget holds), S3 (a natural statement after reading email saves as his), plus no regression in
      recall
- [ ] Experience checks (Brian to confirm wording): *"She knows who people are to me and what they've told her, and she
      tells me who said what." "When she doesn't know if something's still true, she says so." "I don't have to say
      'remember' anymore."*

**Complexity:** Medium
**Primary risk:** a scenario passes only because the phone's own store answers check 3 (W-1); the test design must turn
phone reads off.

---

## Track T8 — Stage 2: organisations and places

### Problem

Stage 1 covers people and vehicles only. Work, household and place knowledge, and email as a full source, are designed
(design §4, §5, §8) but switched off.

### Files to read

Stage table; predicate contracts for `works_for`, `reports_to`, `colleague_of`, `client_of`, `member_of`, `lives_at`,
`household_member_of`, `works_at`, `frequents`; `zola_workspace/gmail.py`, `ranker.py`; design §9.3, §10 (PR-2, PR-3,
PR-5 gates).

### Changes

- Switch on organisation and place kinds and their predicates; email as a full P-3 source (sender authenticity as
  P12-D05).
- Activate PR-2 (echo vs firsthand), PR-3 (positive-evidence independence; non-sensitive conditions and events only)
  and PR-5 (weight only) once their gate tests pass.
- Addresses stay sensitive (design §13).

### Exit criteria

- [ ] Job change follows PR-7: an email saying Person B moved jobs creates an attributed report (uncertain, named as
      the email's); the established old job stays current. After Brian confirms, the new job becomes current and the
      old one is kept as history
- [ ] Outside evidence alone never supersedes an established claim (test)
- [ ] "Is the shop open Saturday?" disputed between an email and Brian: both named
- [ ] "Forget where Person C lives": gone from store, notebook and context
- [ ] PR-2, PR-3, PR-5 gate tests pass before activation (recorded)
- [ ] Gate `-Promote` PASS
- [ ] Experience check: *"She keeps track of where people work and live, and tells me when sources disagree."*

**Complexity:** Medium
**Primary risk:** PR-3 counts two reports of one rumour as independent; positive-evidence tests must include the
"Sarah heard it from Micah" case.

---

## Track T9 — Stage 3: events, projects, plans

### Problem

Calendar events and people aren't linked (AUD-51, by design until Brian approves). Plans, commitments and open loops have
no record. Projects don't exist as entities.

### Files to read

Stage table; `zola_workspace/gcal.py`, `loops.py`; predicate contracts for `attends`, `organises`, `held_at`, `about`,
`involved_in`, `leads`, `blocked_by`, and event time; design §6.2, §7.3 (plans), §10 (PR-4).

### Changes

- Switch on event and project kinds, their predicates, and plan/commitment claims.
- **Calendar ↔ people links:** require **Brian's approval at the T9 investigation STOP** (privacy, synthesis §9 item 3);
  without it, events link to places and projects only.
- PR-4 for calendar times and places.
- Plans past due become expired, never "done".

### Exit criteria

- [ ] A moved calendar event: old time history, new time authoritative
- [ ] "Where are we on the car build?" pulls project claims across conversation and email
- [ ] A plan past due + 1 day is expired, not done
- [ ] Gate `-Promote` PASS
- [ ] Experience check: *"She knows what's coming up and what's still open on my projects."*

**Complexity:** Medium
**Primary risk:** calendar-derived claims flood the store. Calendar is authoritative for its own events, but the writer
must not copy every event as knowledge (L3 per-source limits apply).

---

## Track T10 — Stage 4: devices, pets, objects

### Files to read

Stage table; contracts for `device_of`, `paired_with`, `endpoint_of`, `pet_of`, `cares_for`, and object ownership;
design §4, §13.

### Changes

Switch on device, pet and object kinds. `endpoint_of` reads Zola's device registry (P12 delivery will read it). Pet
health stays sensitive.

### Exit criteria

- [ ] "Which phone does Micah use?" answered with source
- [ ] A pet's vet appointment (sensitive) is not volunteered, and is answered when Brian asks
- [ ] Gate `-Promote` PASS
- [ ] Experience check: *"She keeps track of our things and animals without bringing up private details unasked."*

**Complexity:** Small-Medium
**Primary risk:** a sensitive pet or device detail leaks into the rendered notebook. The renderer test covers every
sensitive predicate.

---

## Track T11 — Stage 5 and release

### Changes

- Switch on account/service (no account numbers ever) and topic kinds.
- **Paraphrase recall (S46):** stemming may be added freely. Local embeddings only if Brian approves the install at the
  T11 investigation STOP (P2-D17); otherwise deferred.
- **Release verification:** all stage scenarios on dev; the integration session below; gate; promotion with backup and
  drill.

### Exit criteria

- [ ] "What was that thing about the fundraiser?" finds topic-linked claims
- [ ] S46 retest: result recorded (pass or deferred with reason)
- [ ] Release verification passes (below)
- [ ] Promotion done with Brian's words; stable checks pass
- [ ] Experience check: *"She understands my world, not just facts about it."*

**Complexity:** Medium
**Primary risk:** paraphrase recall pulls in loosely related claims and makes her sound sure about the wrong thing.
Recall results still pass through the assembler's states and attribution.

---

## Release verification (SOP Stage 7)

On `main` with T0–T11 merged, dev build:
- Gate `-Promote` PASS on the committed tip.
- All SC-P11 scenarios (stage 1 to 5) and the keep-passing list (SC-PROC1-DEV1–5, SC-S51M-ORPHAN, SC-S51M-EXP, C2, C4,
  C5, C5b without the phrase rule, the MEMFILE-GUARD M1–M5 checks).
- **Integration session (about 15 minutes, dev):**
  - texts and an email about the 4Runner;
  - a correction ("that was his other car");
  - a dispute;
  - a forget, then a resend;
  - an "undo that";
  - a resumed session showing the "changed since" note;
  - a calendar change;
  - a sensitive question asked and not asked.
- Brian confirms the phase's experience checks together.
- **Privacy page** re-checked for stages 2–5 (it was first updated at T7) before the final promotion.

**New scenarios (added at lore closeout once passed):** SC-P11-01 to SC-P11-09, SC-P11-N1 to N6 (synthesis §7), plus
one per stage from T8–T11 and the T6 cutover (import with provenance, no revival on rollback).

---

## Lore closeout (after all tracks merge)

**DESIGN_DECISIONS.md:** record the Phase 11 decisions with lore IDs:
- DQ-1 (b), DQ-2, PQ-4, DQ-4 to DQ-9 and the design's accepted items;
- supersession notes: P8-D09 Option A and its amendment (save phrase) superseded by DQ-9; P6-D01 (files as authority)
  superseded by DQ-1 (b); the 2026-10-19 "only the slice" refinement superseded by PQ-4.

**OPEN_QUESTIONS.md:**
- S63 (save-phrase as a temporary limit): RESOLVED by T7.
- S46 (paraphrase recall): RESOLVED or annotated by T11.
- S82 (approved-sender list): annotated.
- Synthesis §9 items resolved by tracks are marked RESOLVED; the rest are filed.

**KNOWN_ISSUES.md:**
- Close: KI-S51M-LOCK (T0), KI-TAINT-REMOVE (T6).
- Re-check: KI-MEMFILE-RESET (`hermes memory reset` with the `memory` toolset off) and KI-MEMFILE-CRASH (renderer
  write path).
- New issues filed with severity.

**SCENARIO_LIBRARY.md:** the new scenarios above. **EXPERIENCE_LOG.md:** the phase's experience checks.

**ROADMAP.md:** Phase 11 COMPLETE with track merge SHAs and tags; next: Phase 12 (judgment and proactive engagement),
which reads this model.

**A03 as-built (Memory and World Model):** updated through the SOP lore path, not edited mid-track.

## Exit checklist

- [ ] T0–T11 merged, each with its exit criteria met and its experience check recorded
- [ ] One memory authority: no fact written to the notebook except by the renderer; `memory` toolset off (T6)
- [ ] One writer per record type (census passes); every rule and stage switch has a call site (zero-caller check)
- [ ] Every table registered with a forget key (enumerating test passes)
- [ ] No Hermes source change anywhere in the phase: `hermes-agent` clean at the pin after every track
- [ ] No claim text, names, message content or Brian's words in any log; no real data in any fixture
- [ ] Stable and dev keep separate stores (dev isolation scenarios pass)
- [ ] Gate `-Promote` PASS on `main` after the last merge
- [ ] Lore closeout complete as listed; release tag `p11-closed`

## What this phase explicitly defers

| Item | Reason | When |
|------|--------|------|
| Background reading of texts and email (P-4) | DQ-6: needs its own privacy decision; the writer is ready for it | Own decision after Phase 11 |
| Judgment, interruption, proactive delivery | Phase 12 reads this model | Phase 12 |
| Writing Zola's action records | Vocabulary only (design §6.4) | With the send gate / Phase 12 |
| Stored inferred relationships | Derived at read time (design §5) | Only with a new decision |
| Local embeddings | Install decision (P2-D17) | T11 if Brian approves; else later |
| Calendar ↔ people links | Privacy (AUD-51) | T9 if Brian approves |
| Contacts relationship fields seeding `parent_of` | Synthesis §9 item 4; privacy and accuracy | Later, own decision |
| Phone tombstones across a new companion install | P10-D14 stated limit | Later |
| Household voice or camera recognition | Out of scope | Later phases |
| Nuplex or another conversation layer | Provisional direction; the interface is ready | Own decision |
| Agent-log preview of user messages (S86) | Not memory authority | Separate track |

## Complexity legend

| Track | Complexity | Primary risk |
|-------|------------|--------------|
| T0 — Plan commit and pre-work | Medium | The lock fix makes prefetch wait past its budget |
| T1 — Identity layer | Medium-Large | Ownership move breaks consolidation or by-entity forget |
| T2 — Claim engine | Large | State computed in more than one place |
| T3 — Memory interface and assembler | Large | An old context path and the assembler disagree |
| T4 — Claim writer and saving | Large | Overlap test misattributes paraphrase or blocks Brian's words |
| T5 — Forget and retention | Medium-Large | Revised provenance leaves a claim Brian thinks he removed |
| T6 — Notebook cutover | Medium-Large | Unknown origins imported as Brian's, or a rollback revives forgotten facts |
| T7 — Stage 1 proof | Medium | A check passes because the phone's own store answers |
| T8 — Stage 2 | Medium | PR-3 counts one rumour twice |
| T9 — Stage 3 | Medium | Calendar claims flood the store |
| T10 — Stage 4 | Small-Medium | A sensitive detail reaches the notebook |
| T11 — Stage 5 and release | Medium | Paraphrase recall makes her sure about the wrong thing |

---

*Phase 11 Build Plan version 1.1, 2026-12-05 (v1.0 same day).*
*Base SHA: `be9a929` (T0 records the tip at plan commit).*
*Prerequisite audit: P11PRE, merge `fc59dbc`. Design: `claude/P11_WORLD_MODEL_DESIGN.md` v0.5.*
*All decisions locked before the plan (DQ-1, DQ-2, PQ-4, DQ-4 to DQ-9, MEMFILE-GUARD).*
*Approved by Brian 2026-12-05. Next step: track T0 (`claude/P11-T0_Prompt_v1.0.md`) commits this plan to*
*`zola-architecture/lore/build-plans/PHASE11_BUILD_PLAN.md` on `main` before branching `p11-t0`.*
