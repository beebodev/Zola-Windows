# P11-T2 — Progress

**Prompt:** v1.1 · SHA-256 `89cda0b978853c79f20e2f369eb477f0e3875ace7f8b1b976c31bab0e902fdfd` (verified 2026-12-08, matches the developer-supplied hash)
**Design:** `P11_WORLD_MODEL_DESIGN_v0.5.md` · SHA-256 `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` (verified 2026-12-08, matches; read-only, not committed by this track)
**Build plan:** `zola-architecture/lore/build-plans/PHASE11_BUILD_PLAN.md` v1.1 on `main` · Track T2
**SOP:** v3.0 · full lane · Phase 11 track T2 (third track)
**Worktree:** `C:\Users\test\Dev\zola-windows-p11-t2` · branch `p11-t2` · from `origin/main` `9534399`
**Previous track:** P11-T1 · merge `9534399` · tag `p11-t1`
**Guardrails:** G-SCOPE · G-ARCH · G-PATTERN · G-NOCHANGE · G-COMMENT · G-NOBEHAVIOR · G-NO-NEW-PATH · G-ONE-VIEW · G-NO-GUESS · G-NO-WEAKEN · G-PRIVACY · G-LIVE · G-DEV-LAUNCH · G-BASE-COMPARE · G-GUIDED · G-NO-RESTART · G-GATE · G-PUSH · G-STOP · G-CLOSEOUT · G-LORE-SCOPE · G-NO-CROSS-SCOPE

Phase 1 is recorded below. Later phases append to this file. Nothing is pushed in this commit. The live checkout is not modified by this track until the fast-forward pull after the merge.

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | `f87acd3` `docs(P11-T2): progress doc`. Worktree from `origin/main` `9534399` |
| 2 Investigate and propose | done | `e2a61d6` proposal, `50dd843` review |
| 3 Implement | done | `303a7f7`. Gate PASS exit 0. Diff `P11-T2_Phase3.diff` |
| 4 Review fixes | done | `fix(P11-T2): review fixes`. Floor 302. Diff `P11-T2_Phase3.diff` |
| 5 Dev check | done | G2 expected outcome not met, pre-existing cause. Brian accepted it. |
| 6 Commit, merge, tag and closeout | in progress | Exit criteria recorded on this commit. |

---

## Guardrails

- **G-SCOPE.** Code only in `hermes-plugins/zola_memory/` (claim tables, migration v5, claim engine, vocabulary and contracts, freshness, current-believed-state view, promotion, derived relationships, forget and registry, census and zero-caller, tests); `tools/test-gate/floors.json`; this progress doc. Nothing in `zola_workspace/`, `zola_phone/`, `hermes-agent`, the Windows client, the speech owner, `android-companion/`, the profile or its template, `tools/stable/`, `tools/dev/`, SOUL, lore files or architecture docs.
- **G-ARCH.** The build plan and the design are the truth. A disagreement that affects a task stops the track.
- **G-PATTERN.** Read every relevant file in full before changing it.
- **G-NOCHANGE.** Changes stay inside the files and blocks each task describes.
- **G-COMMENT.** One `# P11-T2:` rationale comment per logically distinct changed block.
- **G-NOBEHAVIOR.** Nothing Brian can notice. Same tools, descriptions, messages and guard decisions. Episodes still consolidate. Recall returns what it returned after T1. Forget removes at least everything it removed after T1. The fact store is not migrated or read by the claim engine.
- **G-NO-NEW-PATH.** No production caller of the claim engine. No `read_context`, no live-turn writer, no extra forget scopes, no stage switched on.
- **G-ONE-VIEW.** Only the current-believed-state view computes knowledge states and reads raw claim rows for meaning. Forget deletes and the registry are the exceptions.
- **G-NO-GUESS.** Source party and channel are required inputs. No attribution inference. Supersession only for a same-source update or Brian's correction. A different source is stored beside the other claim with a `disputes` link.
- **G-NO-WEAKEN.** T0 race, timing, registry, behavioural forget, census and zero-caller checks stay. T1 identity tests stay. The save-phrase rule stays. Every existing test stays. An exception list may only shrink.
- **G-PRIVACY.** Logs, tests and reports carry ids, kinds, predicates, states, reasons, counts, hashes and times. Never names, values, message text or Brian's words. Test data is invented.
- **G-LIVE.** No live database reads in this track, except the Phase 1 counts-only read of the dev store (dev stopped, copy, counts only, copy deleted).
- **G-DEV-LAUNCH.** Dev runs only through PROC1-DEV. Pre-flight evidence, then "Who is my wife?" first.
- **G-BASE-COMPARE.** An old-code comparison runs on a store at the old code's schema. Never run base plugins on a store this track has migrated.
- **G-GUIDED.** Hands-on steps one at a time.
- **G-NO-RESTART.** Stable is started and stopped only by Brian.
- **G-GATE.** Gates run in the worktree. The merge check is `-Promote`, Zola closed, exit 0, on the clean tip and on the merged commit.
- **G-PUSH.** Nothing is pushed before "proceed to commit and merge".
- **G-STOP.** Stop at the end of every phase marked STOP.
- **G-CLOSEOUT.** Commit, merge, tag and closeout begin only on "proceed to commit and merge".
- **G-LORE-SCOPE.** Lore files and architecture docs are not edited. Findings stay in this progress doc.
- **G-NO-CROSS-SCOPE.** Nuplex sandbox, the old Android repo and Ava are not read or cited.

---

## Phase 1 — Setup

### Hashes

| Item | SHA-256 | Result |
|------|---------|--------|
| Prompt v1.1 | `89cda0b978853c79f20e2f369eb477f0e3875ace7f8b1b976c31bab0e902fdfd` | match |
| Design v0.5 | `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` | match |

### Baselines (2026-12-08)

| Item | Value |
|------|-------|
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `95343995cb0b61d2476890ed3b7993cddbed52f2` · clean (`git status --porcelain` empty) · in sync with `origin/main` (0 ahead, 0 behind) |
| `origin/main` after `git fetch` | `95343995cb0b61d2476890ed3b7993cddbed52f2` · `Merge branch 'p11-t1'` |
| Expected base | `9534399` (P11-T1 merge, tag `p11-t1`) or later · actual is exactly `9534399` |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` · detached HEAD @ `345cd2b057a452236de401d3534b8502a7465e8d` · clean · tag `v2026.9.14` |
| Worktree | `C:\Users\test\Dev\zola-windows-p11-t2` · branch `p11-t2` · HEAD `95343995cb0b61d2476890ed3b7993cddbed52f2` |
| Live checkout after the worktree | Still `main` @ `9534399`, clean. No commit, merge, or branch switch there |

### Dev store (dev stopped)

No `Zola.Client` process and no process whose command line named `zola-dev`, `ZolaClient-dev`, or `Zola.Client`. Counts from a copy of `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev\zola_memory\zola_memory.db` (wal and shm copied with it). The copy was deleted (`SCRATCH_EXISTS False`).

| Item | Value |
|------|-------|
| Schema | 3 |
| Entity rows | 0 |

Expected after T1's restore: schema 3 and empty. Matches. Schema 3 has an `entities` table and does not have T1's identity tables; the two anchors appear only after migration v4. This read did not migrate the file.

---

## Phase 2 — Investigate and propose

Labels: **EVIDENCE** (file:line) / **INFERENCE** / **UNKNOWN**. Read-only, on the worktree at `9534399` plus the Phase 1 commit. No live database was opened in this phase. Line numbers are the worktree.

Design sections read: §3.4–§3.7, §4, §5, §5.1, §6 through §6.5, §7 through §7.4, §8, §8.1, §9 through §9.3, §10, §11, §11.1, §13, §14.1, §14.2, §14.5, §15.1. Build plan PD-01–PD-09 and Track T2. Decisions table in the plan (DQ-2, DQ-4, DQ-5, DQ-7, DQ-8, DQ-9). Lore bindings P6-D02, P6-D07, P7-D08, P8-D09, PR-D05, PR-D06 were located and not edited.

### 1. What exists today

**Predicates, conditions, derived tokens.** **EVIDENCE** `vocabulary.py:55-110`. Stored predicates are the 33 names from `parent_of` through `why_it_matters`. Derived tokens are the `_of` forms plus `family_vehicle` and `other_owned_vehicle`. Conditions are `running_state` and `in_shop`, and the comment says they are not stored predicates. The vocabulary test requires the condition set and the stored set to be disjoint (`tests/test_p11_t0_vocabulary.py:97`).

**Schema enforcement today.** **EVIDENCE** `store.py:541-563`. Entity kind is a lookup table `entity_kind` plus insert and update triggers. That is the pattern T2 should copy. **EVIDENCE** `store.py:45` schema version is 4. There is no predicate lookup, no claim-kind lookup, and no claim table. **EVIDENCE** `tests/test_p11_t0_vocabulary.py:118-136` opens a store and asserts `claim` and `claims` are absent. That test has to change when v5 creates the table. It is a test pin, not production behaviour.

**fact_history.** **EVIDENCE** `store.py:436-441` columns are `id`, `fact_id`, `text`, `superseded_at`. **EVIDENCE** `fact_index.py:165-184` a replace copies the old fact text into `fact_history` and then `UPDATE`s the fact row in place. History is a derived copy of notebook text. The claim engine does not read or migrate it (G-NOBEHAVIOR, T6).

**What claims will attach to.** **EVIDENCE** `identity.py:41-98` and `identity.py:187-205`. Entities have id, name, kind, created_at, and v4 adds status, sensitivity, created_by, provenance. Anchors are `self` and `principal` (`vocabulary.py:33-35`, inserted in `identity.py:230`). Mentions always store `subject_entity_id` NOT NULL (`identity.py:64-71`, `identity.py:458-472`). `resolve_mention` writes a resolution and marks the mention resolved; it does not move claims (`identity.py:539-571`). `confirm_link` and `resolve_mention` are deferred to T3 (`store_registry.py:108-112`). A new `other` proposal becomes `topic` (T1 tests `test_p11_t1_identity.py:1022`). **INFERENCE** a claim subject in T2 is an entity id that already exists. The view must not walk candidates (Known Context).

**Nothing in production would read or write a claim table.** **EVIDENCE** the only `claim` hits under `hermes-plugins/` are proactive speech and ranker functions (`claim_speech`, `claim_rank`, delivery state `claimed`). Those are not world-model claims. `zola_memory/` has no claim table and no claim writer. `retrieve.py` reads episodes. **INFERENCE** after T2, if the new modules have no production caller, recall and consolidate still do not touch claims. The census has to keep it that way.

### 2. Where the code lives (PD-01)

PD-01 puts the world model in `zola_memory/world/`. **EVIDENCE** `identity.py` is a top-level module. The census names a module by file stem (`tests/test_p11_t0_census.py:354`) and the deferred check imports that string (`tests/test_p11_t0_census.py:434`). Top-level `identity` imports because the plugin directory is on the path. A file `world/claim_engine.py` would be stem `claim_engine` in the reachability graph and `world.claim_engine` as an import. Those two ids have to be the same or a planted caller is invisible.

| Option | Trade-off |
|--------|-----------|
| (a) New modules in `world/`. `identity.py` stays put. Census module id for a subpackage file becomes the dotted path (`world.claim_engine`). Existing `identity` ids stay. | Matches PD-01 for new code. One census change, covered by the existing deferred tests plus a planted caller under the new id. No import churn for T1. Drift recorded: the identity writer is not in `world/` yet. |
| (b) Same, and move `identity.py` in its own commit. | Clears the drift. Touches every identity import, the deferred rows, and the writer census. No intended behaviour change, but it is a large move inside a track that must not change what Brian sees. |
| (c) Stay flat beside `identity.py`. Record PD-01 as not followed for this layout. | Census ids stay simple. The plan's package is not created. |

**Recommendation: (a).** T2 does not move a working writer. The census learns dotted ids for files under `world/` and the current identity checks stay green.

### 3. Schema proposal (migration v5, forward-only)

`store.migrate` calls `world.claim_schema.apply_v5` after v4, the same way v4 calls `identity.apply_v4` (`store.py:397-403`). Lookup rows are inserted from `vocabulary.py`. Triggers read those tables. There is no second list in SQL.

**`claims`** — one row per §3.4 field:

| Column | Rule |
|--------|------|
| `id` | TEXT primary key |
| `subject_kind` | `entity` or `mention` |
| `subject_id` | the entity id or the mention id. No name and no copy of mention text |
| `predicate` | NOT NULL |
| `object_kind` | `entity`, `mention`, `text`, `number`, `date`, or `place` |
| `object_entity_id` | set for `entity` and `place`; null otherwise |
| `object_mention_id` | set for `mention`; null otherwise |
| `value_text` | set for `text`; null otherwise; length ≤ 300 |
| `value_number` | set for `number`; null otherwise |
| `value_date` | set for `date`; null otherwise |
| `claim_kind` | NOT NULL, from the kind lookup |
| `source_party_id` | NOT NULL entity id. The engine refuses an id that is not in `entities`. It does not create one |
| `channel` | NOT NULL, from the channel lookup: `conversation`, `text`, `email`, `calendar`, `contacts`, `notification`, `zola_inference`, `tool_result` |
| `source_ref` | NOT NULL, length ≤ 128. An id only. No body column exists (L4) |
| `lineage_root` | NOT NULL, length ≤ 128. The sentinel `unknown` is stored and is not independent |
| `observed_at` | NOT NULL, from `time_context` |
| `event_time`, `valid_from`, `valid_to` | nullable text times |
| `event_time_basis`, `valid_from_basis`, `valid_to_basis` | NOT NULL, `stated` / `inferred` / `unknown` |
| `record_state` | NOT NULL, `active` / `superseded` / `retracted` / `forgotten` |
| `sensitivity` | NOT NULL, `ordinary` / `personal` / `sensitive` |
| `writer` | NOT NULL |
| `batch_id` | NOT NULL |
| `direct_knowledge` | 0 or 1, default 0. See item 5. Not a model-typed knowledge state |

A CHECK requires exactly one payload for `object_kind`. Text length is a CHECK (L1). Missing source party, channel, writer, or record state cannot be inserted (L7).

**Links.** A `claim_links` table, not columns on the claim. One claim can dispute or support more than one other claim. Columns: `id`, `from_claim_id`, `to_claim_id`, `link_kind` (`supersedes`, `retracts`, `disputes`, `supports`, `derived_from`), `support_role` (`evidence`, `confirmation`, `echo`, or empty when the kind is not `supports`), `batch_id`, `created_at`. `derived_from` is reserved. T2 writes none, because derived relationships are not stored.

**Batches.** `claim_batches`: `id`, `writer` NOT NULL, `created_at` NOT NULL, `undone_at`, `undo_reason`. The undo reason is a code (`undone_by_brian`), never words. The batch row is the undo record. Claim bodies are not edited to record the undo.

**Lookups.** `claim_predicate(predicate, stored)` seeded from the stored list (`stored=1`) and the derived list (`stored=0`). `claim_kind(kind)`. `claim_channel(channel)`. Insert trigger on `claims`: unknown predicate, unknown kind, unknown channel, or `stored=0` raises. Record state is a CHECK, same as identity link state.

**Indexes for the view.** `(subject_id, predicate, record_state)`, `(object_entity_id)`, `(batch_id)`, `(source_party_id)`, links `(from_claim_id, link_kind)`, links `(to_claim_id, link_kind)`.

**Registry, same commit.** Personal tables and forget keys:

- `claims`: subject entity, or object entity, or a mention whose `subject_entity_id` is the forgotten entity
- `claim_links`: either claim id
- `claim_batches`: the row goes only when that batch has no claims left
- lookups, triggers, indexes: not personal

**Forget of part of a chain.** In the same transaction, before the entity row goes: delete the targeted claims; delete every link whose `from_claim_id` or `to_claim_id` is one of those claims. A claim forget did not target stays, including when it had been the newer end of a chain. It no longer has a link to the forgotten id. No link row is left with a missing end. The batch row is deleted only if `COUNT(*)` of its claims is 0, so an untargeted claim keeps its batch.

**Mention as subject.** The column exists, because §3.4 allows it. **Recommendation: `write_batch` refuses `subject_kind=mention` with `mention_subject_deferred`.** T1 mentions already have a subject entity (`identity.py:66`). Known Context says claims attach to an entity id and the view does not read through candidates. Object-kind `mention` is also refused in T2, so a value is an entity, a place entity, or a typed scalar. T3 owns letting a mention be a subject and deciding whether `believed()` follows a resolution. Until then the view never reads `identity_resolutions`.

### 4. Claim engine API

Package `zola_memory/world/`. Census ids are dotted. Each public function below is a `DEFERRED_CALLS` row. The check still fails if the function is missing or if a production hook can reach it (`tests/test_p11_t0_census.py:425-444`).

| Function | Module | Rule |
|----------|--------|------|
| `write_batch(conn, spec)` | `world.claim_engine` | One transaction. Refuses a missing source party, channel, or writer; an unknown predicate; a derived predicate; a contract break; text over 300; a mention subject. Rolls back the whole batch |
| `update_claim(...)` | same | Same source only. New claim plus `supersedes`. Old `record_state` becomes `superseded` in that transaction |
| `end_relationship(...)` | same | One batch: an event claim, plus a new claim with `valid_to`, plus `supersedes` on the open claim |
| `correct(...)` | same | Brian (`principal`) or the same source. New claim `supersedes` the old. The old row's `source_party_id` is not updated |
| `retract(...)` | same | Same source only. New retraction link. Target `record_state` becomes `retracted` |
| `record_dispute(...)` | same | Different source. New claim plus `disputes`. Nothing is superseded |
| `undo_batch(conn, batch_id, reason)` | same | Whole batch or nothing. See below |
| `believed(conn, subject, predicate, at=None)` | `world.believed` | The only state computation. `at is None` uses `time_context.capture_now` |
| `history(conn, subject, predicate)` | `world.believed` | Rows, not a second state machine |
| `derived(conn, subject)` | `world.believed` | Read-time relationships |

`resolve_mention` stays deferred to T3 and still does not move claims. T2 does not call it. Claims do not follow a resolution at read time, because mention subjects are refused and the view does not walk candidates.

**Reopen.** Undo does not flip the pre-close row back to `active`. That would be an in-place change without a new record of the restored meaning. For a two-record "he fixed it yesterday" batch, undo writes one new batch that:

- adds a retraction for the repair event and sets that event to `retracted`;
- adds a new condition (or relationship) claim with the pre-close value and an open `valid_to`, with `supersedes` pointing at the closed revision, and sets the closed revision to `superseded`.

The original open row stays `superseded`. The view follows the newest active claim, which is the reopened one. History shows the close and the undo. The original batch gets `undone_at` and `undo_reason=undone_by_brian`.

**Undo after a later revision. Recommendation: refuse the whole undo.** Reason code `undo_refused_later_revision`. A later revision means a later claim has `supersedes` or `retracts` aimed at a claim in this batch, or a later batch changed one of those claims' `record_state`. The function returns before it writes. The later claim's id, state, and value are unchanged, and the earlier claims stay as they were. A later `disputes` or `supports` link is not a revision: undo may still reverse this batch, and it does not delete or deactivate the later claim.

Refusing is the rule that satisfies both constraints. Undoing only the untouched rows would be part of a batch. Reversing the later claim would overwrite it.

**Undo after forget. Recommendation: refuse the whole undo.** Reason code `undo_refused_forgotten`. If any claim of the batch is gone, undo writes nothing and recreates nothing. Reversing only the survivors would be part of a batch. The forgotten id is still absent.

**Batch metadata.** Forget deletes a `claim_batches` row only when that batch has zero claims. A claim forget did not name stays, and so does the batch.

**Callers.** No production caller. Deferred rows, owning track:

- `write_batch`, `update_claim`, `end_relationship`, `correct`, `retract`, `record_dispute`, `undo_batch` → T4
- `believed`, `history`, `derived` → T3

### 5. Knowledge states and one view

`believed()` loads active claims for that subject and predicate, applies `at` (default the T0 clock), and returns one result: state, reason code, claim ids, and a value only when a single value wins. It does not merge entities and it does not read candidates.

**Agree.** Two active claims, same value, no `disputes` link. Not a dispute. Agreement does not add a lineage. With `lineage_root=unknown` or no positive-independence flag, the state is **uncertain**, reason `agreed_not_independent`, both claim ids kept. Both rows stay active.

**Disagree, no authority.** Two active claims, different values, neither source is authoritative for that predicate. State **disputed**. Reason `disputed` plus both claim ids. `believed()` returns no winning value. Both rows and the `disputes` link stay.

**Authority outranks (PR-4).** Example predicate `held_at`, and `occurs_at` if item 6 is approved. Calendar channel wins over email even when the email's `observed_at` is later. Both claims and the `disputes` link stay. State **established**. Reason `pr4_outranks` plus the outranked claim id. The value is the calendar claim's value.

**States.**

| State | Rule | Reason code |
|-------|------|-------------|
| unknown | no active claim in time | `no_evidence` |
| uncertain | evidence that no active promotion establishes; also inside the freshness window with no news for more than 3 days | `no_news_days=N` plus the source claim id and the about-time; or `agreed_not_independent`; or `pr2_gate_closed` |
| disputed | eligible sources disagree and precedence does not pick one | `disputed` plus both claim ids |
| expired | a profile applies and the window has passed with no newer evidence | `window_elapsed` plus the source claim id and the about-time |
| established | PR-1 or PR-4 only, while PR-2 is off | `pr1_confirmed` or `pr4_outranks` |

Precedence when more than one active claim exists: Brian's direct knowledge, then the authoritative source (PR-4), then the subject about their own state (PR-5, off, so no effect), then recency. Recency never creates `established` by itself. An event or a statement does not expire (§7.2). A Brian statement resets the freshness window (§7.3).

**PR-2 tension (flag).** §6.3 and §8.1 say a Brian statement in his own domain is established. DQ-5 says PR-2 stays off until its gate tests pass, and until then the claim stays attributed and not promoted. **Recommendation:** `direct_knowledge=1` is accepted on the row, but `pr2` returns false while its gate is closed, so the view does not establish from it. The winning value can still be Brian's by precedence, with state **uncertain** and reason `pr2_gate_closed`. The 4Runner fixture does not need this: it is an outside condition report.

**PR-1.** A confirmation is a new claim by `principal`, same subject, predicate, and value, with a `supports` link whose `support_role` is `confirmation`, and the same `lineage_root` as the confirmed claim. `pr1` sees that link and returns **established** / `pr1_confirmed`. T2 does not read a session. T4 writes this claim only once the session record exists. The function is tested now by inserting the confirmation directly.

**Other rules.** `pr2`, `pr3`, and `pr5` exist and return no promotion while their gates are closed. `pr6`, `pr7`, and `pr8` return no promotion always. `pr9` demotes to expired from the freshness window. E-1: a `supports` link with `support_role=echo` and the same `lineage_root` confirms through PR-1 and does not increase the independent-lineage count.

**Lineage.** The claim stores `lineage_root`. `unknown` is not independent. A separate `independence_evidence` column is null unless the caller supplies a code (`firsthand`, `unshared_detail`, `before_contact`). Null is not independent. T4 decides when that code is true. T2 does not infer it from text.

**G-ONE-VIEW.** Extend the census. SELECT on `claims` or `claim_links` is allowed from `world.believed` (meaning), `world.claim_engine` (row by id to attach a link or set `record_state` only), and `forget` (ids it is about to delete). Any other module fails. A planted SELECT in `retrieve.py` fails inside the test. State codes are assigned only in `world.believed`.

### 6. Predicate contracts and freshness

Contracts live in `world/contracts.py`, built from the vocabulary tuples so there is still one list. Each stored predicate gets subject kinds, object kinds, cardinality, contradiction rule, and authority. T2 runs every contract test now. The stage table does not skip them. A later stage's switch-on reruns that predicate's tests; it does not wait until then to write them.

**Freshness constants** in the same module, from §7.3: `located_at` 6 hours; vehicle/device conditions 10 days; health or mood 7 days; plan until due plus 1 day; job, school, membership 18 months; `lives_at` 24 months; `owns` and `uses` 36 months; `parent_of` and attributes never. A claim whose source is `principal` resets the window from its about-time, or from `observed_at` when no about-time was stated. The 3-day "no news" rule applies inside the window.

**Vocabulary versus §5.1 (G-ARCH, not fixed here).**

| Design row | In `vocabulary.py`? |
|------------|---------------------|
| Named relationship predicates, including `why_it_matters` | Yes (`vocabulary.py:55-88`) |
| `running_state`, `in_shop` | Only as `CONDITIONS`, and the test forbids them in `STORED_PREDICATES` |
| event time (attribute) | No token. `held_at` is the place predicate, and calendar authority for a place is already specified |
| attribute (model year, birthday) | No token |

**Recommendation.** Add `running_state` and `in_shop` to the storable predicate list as condition predicates (one current value; two different current values contradict; Brian, and the subject as weight only while PR-5 is off). Add `occurs_at` (event → date, one current per event, two times contradict, calendar authoritative). Do not invent model-year or birthday tokens in T2. The attribute row stays an open naming gap, recorded here, not a silent predicate.

Cardinality used by the tests: `owns` many, so two vehicles is not a dispute; `occurs_at` one, so two times for one event is **disputed**.

### 7. Stage table

`world/stages.py` holds `PREDICATE_STAGE`. Every predicate maps to `None`. `store_registry.STAGE_SWITCHES` stays an empty tuple. **EVIDENCE** `tests/test_p11_t0_census.py:420-421`: any entry in `STAGE_SWITCHES` fails the zero-caller check. The stage table is the new dict, not that tuple.

`write_batch` refuses a predicate whose stage is `None`, reason `stage_off`, unless the caller is inside `stages.harness(predicates)`. That helper is a context manager used only by tests. The census fails if a production file calls `harness`. There is no production flag and no config switch.

**Recommendation:** this shape. Tests pass the harness. Production calls, of which there are none, would be refused by the stage table and by the deferred-call check.

### 8. Derived relationships

Computed in `world.believed.derived` from active `parent_of`, `owns`, and `uses`. Never inserted.

- `child_of`: the inverse of one `parent_of`
- `sibling_of`: two people who share two parents. One known parent is not enough to call them siblings
- `half_sibling_of`: exactly one shared parent
- `grandparent_of` / `grandchild_of`: a `parent_of` chain of two
- `other_owned_vehicle`: another vehicle that the same person `owns` or `uses`

The other derived tokens (`aunt_or_uncle_of`, `cousin_of`, `in_law_of`, `step_relation_of`, `friend_of_friend_of`, `coworker_of`, `co_resident_of`, `co_attendee_of`, `family_vehicle`) are refused at insert and have a read function that returns an empty result until the stored facts they need are specified. They are not stored to fill the gap. **INFERENCE** sibling, half-sibling, grandparent, and "other car" are the ones the prompt names and the ones T2 tests.

Schema: predicate lookup `stored=0` plus the insert trigger. Census: no production or engine write uses a derived token.

### 9. Forget completeness

By-entity and named delete already call `_drop_identity_for` and then delete the entity unless it is an anchor (`forget.py:1323-1324`, `forget.py:1886-1914`, orphan path `forget.py:902-931`). T2 adds claim, link, and empty-batch deletes beside those calls, before the entity row goes. Anchors are skipped by `_is_anchor` (`forget.py:1319-1320`) and by the entity delete triggers (`identity.py:113-123`). Their rows stay. Claims that have an anchor as subject or object are removed when that entity is the forget target; the anchor row still stays.

The behavioural registry test (`tests/test_p11_t0_registry.py:422`) and the planted wrong-key test (`tests/test_p11_t0_registry.py:174`) gain the new tables. A planted wrong key on `claims` fails inside the test run.

No production claim rows exist, so today's forget results on real episodes and facts do not change. The known over-deletion stays: fact text becomes search terms (`forget.py:808`), episode term match (`forget.py:841-887`), and the orphan sweep (`forget.py:902-931`). Not touched.

### 10. Timing

Prefetch is `retrieve.py`. It does not read claims. v5 does not add work there. The orphan sweep will run extra deletes that match zero rows on today's stores. **INFERENCE** that stays inside the T0 lines (steady hold and prefetch p95 ≤ 0.5 s, cold first hold ≤ 2 s). Phase 3 and Phase 5 measure it. A regression past those lines stops the track.

`believed()` is measured on a scratch store of at least 5,000 claims across 500 entities, with revision chains. The line is p95 ≤ 0.05 s per call. Over that line, stop.

### 11. Tests to add

Pins already on `main`, re-run before any T2 edit, no new pin commit if they pass:

- recall across the same lines: `test_recall_lines_for_one_person_match_across_sessions` (`test_p11_t1_identity.py:109`)
- forget completeness: `test_forget_still_clears_aliases_fts_and_episode_links` and the registry behavioural test
- consolidation: `test_pending_survives_and_consolidates_on_new_provider` (`test_episodes_phase4.py:1179`)

New tests, one line each:

- `test_runner_day8_uncertain_day11_expired` — mocked clock, `no_news_days=8` then `window_elapsed`
- `test_same_source_update_supersedes` — old row `superseded`, one `supersedes` link
- `test_other_source_disputes_and_both_named` — nothing superseded; reason names both ids
- `test_agreeing_sources_are_not_a_dispute` — uncertain, `agreed_not_independent`, both rows kept
- `test_disagree_without_authority_is_disputed` — no winning value
- `test_calendar_outranks_a_newer_email` — calendar value, `established`, email kept
- `test_sold_in_june_closes_owns_and_keeps_history` — `valid_to` set, both rows still present
- `test_failed_batch_writes_nothing` — counts stay 0
- `test_undo_reverses_both_records` — event retracted, condition reopened by a new row, undo reason stored
- `test_undo_refuses_after_a_later_revision` — later claim unchanged
- `test_undo_refuses_after_forget` — forgotten id still absent
- `test_batch_row_survives_until_every_claim_is_gone` — untargeted claim and its batch stay
- `test_owns_two_vehicles_is_not_a_contradiction` and `test_two_times_for_one_event_are_disputed`
- one contract test per stored predicate, including the two conditions and `occurs_at` if approved
- `test_grandparent_and_sibling_are_derived` plus the census derived-token check
- `test_missing_source_party_or_channel_is_refused`
- `test_derived_predicate_is_refused`
- `test_value_over_l1_is_refused`
- `test_pr6_pr7_pr8_never_promote`
- `test_e1_confirms_without_a_new_lineage`
- `test_unknown_lineage_is_not_independent`
- `test_planted_claim_reader_fails_census`
- `test_planted_engine_caller_fails_zero_caller`
- `test_forget_entity_removes_claims_as_subject_and_object` — anchors remain
- `test_migrate_v2_v3_and_v4_to_v5`
- `test_believed_timing_on_the_large_scratch_store`

### 12. Files to change

Migration number 5. Sizes are estimates.

| File | Change | Size |
|------|--------|------|
| `vocabulary.py` | claim kinds, channels, and the predicate additions Brian approves | ~40 lines |
| `store.py` | call `apply_v5` | ~15 lines |
| `world/claim_schema.py` | tables, lookups, triggers, indexes | ~280 lines |
| `world/contracts.py` | contracts and freshness constants | ~350 lines |
| `world/stages.py` | all stages off, test harness | ~70 lines |
| `world/claim_engine.py` | batch, revisions, undo | ~550 lines |
| `world/believed.py` | states, promotion, derived | ~650 lines |
| `world/__init__.py` | package marker | ~5 lines |
| `store_registry.py` | tables, forget keys, deferred rows | ~90 lines |
| `forget.py` | claim deletes beside the entity deletes | ~80 lines |
| `tests/test_p11_t0_census.py` | dotted module ids, reader census | ~120 lines |
| `tests/test_p11_t0_vocabulary.py` | the empty-store assertion learns v5 | ~20 lines |
| `tests/test_p11_t0_registry.py` | planted wrong key on `claims` | ~40 lines |
| `tests/test_p11_t2_claims.py` | schema, engine, view, contracts | ~900 lines |
| `tools/test-gate/floors.json` | raise `zola_memory` after the count is known | 1 line |

`identity.py` is not modified. Current floor is 251 (`floors.json:25`). T1's last recorded suite run was 255 with the floor left at 251. T2 raises the floor to the new passed count. No production caller, so `zola_workspace` and `zola_phone` should stay at their floors.

### 13. Dev check design (Phase 5)

Scripted by the agent, invented data only, after a backup of the dev profile with hashes recorded:

1. Dev stopped. Starting schema expected 3. Migrate to 5. Anchors present. Claim tables empty. Counts only.
2. Scratch copy of that store, mocked clock. Day 8 uncertain with source id, about-time, and `no_news_days`. Day 11 expired. A dispute names both ids. "Sold in June" closes `owns`. Undo reverses a two-record batch. Delete the copy.
3. Scripted dev session. Consolidation and recall run. Claim tables stay empty. Log fields only.
4. Forget an invented person. A fresh process sees zero hits in every Zola store, including identity and claim tables.
5. Prefetch p50, p95, and max over at least 20 turns, plus lock holds, against the T0 lines.

Guided, one at a time, after the pre-flight (exe path, data folder, serve command, `store.py` hash, dev schema, Google account) and after "Who is my wife?" comes back unknown. Each conversation is ended so it consolidates. The agent checks logs and reports counts, kinds, and ids before the next step.

- **G1.** Brian: "My neighbour Tamsin Okafor just started keeping bees in her back garden." Expect an episode, one person from the identity writer, and zero claim rows.
- **G2.** New conversation. Brian: "What's my neighbour Tamsin Okafor up to these days?" Expect the bees. The agent records which episode id the prefetch and retrieve logs used.
- **G3.** New conversation. Brian: "Forget everything about Tamsin Okafor." He confirms if asked. End the session.
- **G4.** Fresh conversation. Brian: "What do you know about Tamsin Okafor?" Expect she doesn't know her. Stores from a fresh process: zero hits, including identity and claim tables. Any store hit is a fail. A `session_search` transcript hit is the known T5 residual, recorded and not a T2 failure. Words that came from a Zola store are a fail.
- **Experience.** "Did anything about how she remembers or forgets things feel different from last time?" Record his words. Expected: "Nothing visible yet, and nothing broke."

Then stop dev, restore the backup, verify every hash, delete the scratch backup, commit the progress doc, and run gate `-Promote` with Zola closed. Exit 0, `zola_phone` at floor.

### 14. Decisions for Brian

1. **Layout.** Recommend (a): new code in `world/`, `identity.py` stays, census uses dotted module ids.
2. **Schema.** Recommend the three tables above (claims, links, batches) plus lookups and triggers. Mention subjects and mention objects are columns but `write_batch` refuses them until T3.
3. **Undo reopen.** Recommend a new open claim that supersedes the closed one, plus a retraction of the event. Do not flip the old row back to `active`.
4. **Undo after a later revision.** Recommend refuse the whole batch (`undo_refused_later_revision`). The later change stays.
5. **Undo after forget.** Recommend refuse the whole batch (`undo_refused_forgotten`). Recreate nothing.
6. **PR-1.** Recommend a confirmation claim by `principal` with a `supports` link of role `confirmation` and the same lineage root. The session record is T4's.
7. **PR-2 gate versus "Brian establishes".** Recommend: while the gate is closed, Brian's claim can win precedence and the state stays **uncertain** / `pr2_gate_closed`. It does not become established.
8. **G-ONE-VIEW.** Recommend the reader census in item 5, with engine reads limited to a row by id.
9. **Stage table.** Recommend `PREDICATE_STAGE` all `None`, `STAGE_SWITCHES` left empty, tests use the harness.
10. **Vocabulary gaps.** Recommend storing `running_state`, `in_shop`, and `occurs_at`. Leave model year and birthday unnamed.
11. **Deferred rows.** The nine public functions in item 4, owned by T3 or T4. No other deferred entry.

---

## Brian's decisions

Brian, 2026-12-08, word for word: "I approve all eleven recommendations with Claude's changes."

## Claude's reviews

Claude's review of Phase 2, recorded as Claude's:

R1 Layout (a) accepted. The census test must catch a planted production caller under every import spelling: `import world.claim_engine`, `from world import claim_engine`, `from world.claim_engine import write_batch`.

R2 Schema accepted, with these fixes:
 a. `independence_evidence` is described in item 5 but missing from the claims column table. Add it: nullable, values from a closed lookup.
 b. `direct_knowledge` is supplied only by the caller, defaults to 0, and is refused as 1 unless the source party is `principal`. The engine never sets it from text or channel (G-NO-GUESS). T4 decides when it is true.
 c. Do not move `running_state` and `in_shop` into STORED_PREDICATES. Seed the `claim_predicate` lookup from STORED_PREDICATES ∪ CONDITIONS, with a class column (`relation` / `condition`). The T0 disjointness test stays unchanged (G-NO-WEAKEN).
 d. Add `batch_kind` (`write` / `undo`) to `claim_batches`.
 e. Confirm the `sensitivity` values against design §13. If they differ, flag it (G-ARCH). Don't pick values.

R3 Undo "reopen" accepted, with these requirements:
 a. The reopened claim copies the original open claim's source party, channel, source_ref, lineage_root, observed_at, about-times and bases, sensitivity, direct_knowledge and independence_evidence. Only id, batch_id and writer differ. Brian triggering an undo never makes him the source, and undo never resets a freshness window.
 b. Undo is the only supersession outside a same-source update or Brian's correction, and it may only act on records written by the batch being undone. Enforce this in code, with a test.
 c. New test `test_undo_restores_the_prior_belief`: at the same mocked time, `believed()` returns the same state, reason code and value after write-then-undo as before the batch. 4Runner case: day 8 is still uncertain with no_news_days=8 after the undo, not reset.
 d. Undo also refuses an already-undone batch (`undo_refused_already_undone`) and an undo batch (`undo_refused_undo_batch`). Undo never becomes a redo. Which batch "undo that" targets is decided in T4.

R4/R5 Refusing the whole batch is accepted for both. A refusal writes nothing, leaves `undone_at` null, returns a content-free code plus the ids of the claims blocking it, and logs a content-free event. Test each.

R6 PR-1 accepted as proposed.

R7 PR-2 accepted. This is not a design conflict. Design §10 says gated rules leave claims "attributed, not promoted" until their gate passes. Record the flag as resolved by §10. Carried item: PR-2's gate must pass before any stage switches on a predicate in Brian's own domain. Owner T4 (echo versus firsthand), checked at T7.

R8 G-ONE-VIEW, tightened:
 a. The engine reads claim tables only through named helpers: load rows by id, and find links aimed at given ids (for undo's later-revision check). The census allows a SELECT in the engine only inside those helpers. Any other SELECT in the engine fails, with a planted case shown.
 b. `write_batch` checks only the shape of a claim: subject and object kinds, value type, L1, stage, derived predicate, attribution fields. It never compares against other claims to judge contradiction or cardinality. The view alone does that. The only cross-row read is the same-source or principal check on the target row for update, correct and retract. Test: two different-source `occurs_at` values both write successfully, and only `believed()` reports disputed.

R9 Stage table accepted as proposed.

R10 Vocabulary per Brian's decision. If approved: `occurs_at` is a stored predicate, and the conditions are seeded per R2c. Model year and birthday stay unnamed. Carry "name the attribute predicates (birthday, model year)" with owner T6, because the notebook import needs them.

R11 Derived relationships, fix: full sibling means both parents are known and shared. Half-sibling means one shared parent AND a known, different other parent for each. One shared parent with an unknown other parent gives sibling with detail `full_or_half_unknown`, never half-sibling. Add a test for exactly that case. A derived result carries the ids of the claims it came from, and its state is the weakest of those claims' states, computed inside `world.believed` (still one view).

R12 Tests: add the tests from R2–R11. Re-run the existing pins before any T2 edit and record the results.

R13 Run `git branch --unset-upstream p11-t2` now and record it. No push (G-PUSH).

### R2e sensitivity, confirmed

Design §13 names four classes: Never stored, Sensitive, Personal, Ordinary. Never stored is not a stored value. The entity column already uses `ordinary` (`identity.py` default). The claim column uses those same three tokens: `ordinary`, `personal`, `sensitive`. They do not differ. No new value was chosen.

### R7 flag

Resolved by design §10. PR-2 stays off, so a Brian statement is attributed and not promoted. Carried below.

### R12 pins, before any T2 edit

Run on `e2a61d6`, before this phase changed `zola_memory`. Four tests, 0.493s, OK:

- `test_recall_lines_for_one_person_match_across_sessions`
- `test_forget_still_clears_aliases_fts_and_episode_links`
- `test_pending_survives_and_consolidates_on_new_provider`
- `test_forget_clears_the_marker_from_personal_tables`

The pins already exist. No pin commit.

### R13 upstream

`git branch --unset-upstream p11-t2` completed. `git status -sb` shows `## p11-t2` with no upstream. Nothing was pushed.

## Phase 3 — Implement

Commits, not pushed:

| SHA | Message |
|-----|---------|
| `ad512f5` | feat(P11-T2): migration v5 and claim tables |
| `75e18b8` | feat(P11-T2): predicate contracts, freshness and the stage table |
| `18f81e2` | feat(P11-T2): claim engine writes, revisions and undo |
| `3787922` | feat(P11-T2): believed view, derived relationships and census |
| `303a7f7` | chore(P11-T2): raise the zola_memory floor to 292 |

Suites and the gate ran on `303a7f7`, clean. `git status -sb` was `## p11-t2`.

| Suite | Result | Passed | Failed | Floor | Seconds |
|-------|--------|--------|--------|-------|---------|
| zola_memory | PASS | 292 | 0 | 292 | 39.813 |
| zola_workspace | PASS | 612 | 0 | 612 | 92.825 |
| zola_phone | PASS | 72 | 0 | 72 | 21.349 |

Gate `Run-TestGate.ps1` on the worktree: OVERALL PASS exit 0. Every suite PASS. Commit before and after `303a7f767ed351df0ad07e7a13b0004fd5da69ce`, dirty false. Zola was not holding the phone suite.

`believed()` on one subject, scratch store of 500 entities and 5000 claims: p50 0.000025 s, p95 0.000027 s, max 0.000037 s. The line is 0.05 s p95.

### What landed

- Schema 5. `claim_predicate` is seeded from `STORED_PREDICATES` (class `relation`) and `CONDITIONS` (class `condition`). `occurs_at` is stored. `running_state` and `in_shop` stay conditions. The T0 disjointness test is unchanged. `batch_kind` is `write` or `undo`. `independence_evidence` is nullable and closed. `direct_knowledge` defaults to 0 and is refused as 1 unless the source party is `principal`.
- Sensitivity values are `ordinary`, `personal`, `sensitive`. Design §13's stored classes are Sensitive, Personal, Ordinary. They match. Never stored is not a stored value. No new value was chosen.
- The engine checks shape only. The view judges contradiction, cardinality, freshness and promotion. Undo is the only other supersession, and it acts only on rows the undone batch wrote.
- Reopen copies the original open claim. The new row is `active`. Only `id`, `batch_id` and `writer` differ. The closed revision is superseded. The event is retracted. Freshness uses the copied times, so day 8 stays `no_news_days=8`.
- Derived sibling, half-sibling, grandparent and the other-vehicle edge are computed in `world.believed`. A derived state is the weakest state of the claims it came from. One shared parent with an unknown other parent is `sibling_of` / `full_or_half_unknown`.

### Demonstrated failures

Printed during the `zola_memory` run, each from a planted case inside the test:

- `world.claim_engine.plant_read reads claims`
- `world.claim_engine.write_batch is deferred to T4 but has a production caller` (all three import spellings resolve to that pair)
- `identity.confirm_link is deferred to T3 but has a production caller`
- `identity.confirm_link_missing is deferred but the function is missing`
- `identity_links is written by consolidate.plant_write, which is not its writer`
- `facts is written by planted.plant_write, which is not its writer`
- `guards.evaluate_planted has no production caller`
- `derived predicate sibling_of is written`
- `wrong forget key for claims: session_id`

### Coverage

Production SQL that writes `claims` is `world.claim_engine` (`INSERT`, `UPDATE` of `record_state`) and `forget` (`DELETE`, plus the id select that finds those rows). Production SQL that reads `claims` or `claim_links` for meaning is `world.believed`. The engine's only claim reads are `load_claims_by_ids` and `links_aimed_at`. No production file calls `write_batch`, `undo_batch`, or `use_harness`. Derived tokens appear in `vocabulary.py` and in the view's result labels. They are not inserted. `PREDICATE_STAGE` is all `None`. `STAGE_SWITCHES` is empty.

Public calls and their deferred entries:

| Call | Module | Track |
|------|--------|-------|
| `write_batch`, `update_claim`, `end_relationship`, `correct`, `retract`, `record_dispute`, `undo_batch` | `world.claim_engine` | T4 |
| `believed`, `history`, `derived` | `world.believed` | T3 |
| `confirm_link`, `resolve_mention` | `identity` | T3 |

`resolve_mention` does not move claims. The view does not read `identity_resolutions`.

## Phase 4 — Review fixes

**Brian's decision:** I agree with Claude's review.

The placeholder `Brian's decision: [your words]` was recorded by mistake. The line above replaces it, word for word.

**Claude's review of Phase 3:**

Three exit criteria reported as met are not proven by the Phase 3 tests: "different source disputes, both named" (the dispute in test_other_source_does_not_supersede is about a different subject), "history shows the undo" (history() carries no link or undo info), and "every predicate contract has tests" (one table-shape test). Record that correction in the progress doc. Apply F1–F15, then STOP with the Phase 4 diff.

F1 Revision targets. update_claim and record_dispute require the same subject_id and predicate as the target. correct requires the same predicate (the subject may change: a correction changes only what was wrong). Every revision refuses a target that is not active, or is itself a retraction row (`target_not_active`). Fix test_other_source_does_not_supersede: use a one-cardinality predicate and the same subject, and assert believed() on that subject returns disputed with both claim ids named.

F2 Retractions and history.
 a. undo_batch takes source_party_id, channel and source_ref as required inputs (refused if any is missing; G-NO-GUESS). The retraction rows an undo writes carry those values, never the retracted claim's source. Reopened copies keep the original's attribution (R3a, unchanged).
 b. One view helper decides whether a row is an assertion. A retraction row (it has an outgoing `retracts` link) is never an assertion in believed(), derived() or the confirmation check, and never a valid target for any revision or `supports` link.
 c. history() returns, for each row: its incoming and outgoing links (ids and kinds), its batch_kind, and that batch's undone_at and undo_reason. Test: after an undo, history distinguishes the original claim, the superseded closing revision, the retraction (attributed to the undoer), the reopened copy, and the undo reason.

F3 Precedence follows design §11: Brian's direct knowledge, then PR-4 authority, then PR-5 (off), then recency. Today authority is checked first. Test: a principal direct_knowledge `occurs_at` against a different calendar value → Brian's value, state uncertain / pr2_gate_closed (PR-2 is off), calendar claim named.

F4 Freshness on every path. The direct-knowledge and many-value paths skip expiry. `_age` uses only Brian's rows when any exist. Fix: every condition or relationship result goes through expiry (events and statements have no window). The newest news from any eligible source counts. A Brian statement counts as news; it does not hide newer news. If every claim in a dispute is past its window, the state is expired, naming all of them. Tests: (i) Brian direct running_state on day 0, day 11 → expired; (ii) Brian on day 0 plus an outside report of the same value on day 9, day 11 → not expired; (iii) a dispute where both claims are past the window → expired, both named.

F5 Multi-value predicates. For cardinality "many", believed() returns each value with its own state, reason, claim ids and about-time, judged independently. Remove the "many_current" result with no value. Document the result shape. Tests: two cars → two values, neither disputed; one car's claim 37 months old → that value expired, the other not.

F6 Ended relationships. Once valid_to has passed, believed() must not return unknown / no_evidence. The reason is `ended`, naming the closing claim and its valid_to. The state is the closing claim's own judged state. unknown / no_evidence is only for no claim at all. Fix test_sold_in_june_closes_owns_and_keeps_history, which currently asserts unknown.

F7 Event claims. The sale ("sold") and the repair are stored as `why_it_matters` text. That uses a predicate as a stand-in for an event, which it is not. Represent an event with existing vocabulary: an event entity (created in test setup through identity, the only entity writer), plus `about` → the vehicle and `occurs_at` → the date, claim_kind event, in the same batch as the revision. end_relationship accepts a list of event claims. Apply this to the sold test and the undo tests' close helper. If that does not fit the design, STOP and flag G-ARCH. Do not use another predicate as a stand-in.

F8 PR-1 and PR-7. `_row_confirmed_flag` always returns False, so a Brian-confirmed Zola inference can never be established, and `_blocks_promotion` blocks a Brian-confirmed outside claim about Brian. Design §10: PR-8 means no self-promotion, and PR-7 means never promote without Brian (PR-1). A PR-1 confirmation establishes both. Remove the stub. PR-7 also covers relationship edges and sensitive claims from outside sources: they are blocked from every promotion except PR-1. Replace the stub-only assertions in test_pr_rules_and_echo with behavioural tests: confirmed inference → established / pr1_confirmed; confirmed outside claim about principal → established; unconfirmed inference never established; a sensitive calendar claim is not established by PR-4 (reason pr7_never); the same source repeated three times stays uncertain (PR-6).

F9 Other vehicle. Only objects of entity kind vehicle, de-duplicated by object id. Tests: owns a car and a pet → no other vehicle; owns and uses the same car → none; two cars → each is the other's.

F10 Contract tests. One behavioural case per stored predicate and condition, table-driven with subTest: a valid write is accepted; a wrong subject kind is refused; a wrong object kind or value type is refused; two different values from different sources give disputed for cardinality one and not disputed for many.

F11 Migration atomicity. In Python's sqlite3, `executescript` commits any open transaction before it runs, so apply_v5 may not be inside migrate's transaction. Prove it either way with a failure-injection test: make the v5 seed raise during a v4 → v5 migration, and also from schema 2. The schema stays where it started, no claim tables exist, and earlier rows are intact. Compare with how identity.apply_v4 runs its DDL. If it is not atomic, replace executescript with individual execute calls inside the transaction.

F12 Write locking. `_commit` opens BEGIN IMMEDIATE directly. Use the same store write-lock path identity.py's writes use (T0 lock order), and add an engine write to the T0 race test. If identity.py has no such path, report it without inventing one.

F13 Claim ids. Refuse a caller-supplied `id`. The engine always generates one, so ids carry no content. Forgotten ids left in claim_batches.claim_ids are opaque: record that in the progress doc.

F14 Carry, no code: (a) by-entity forget removes claims where the entity is the subject or object, not where it is the source. Forgetting a person leaves their statements about others, attributed to a deleted id. Known-issue candidate, owner T5 (forget scopes), Brian decides there. (b) derived() reads every parent_of / owns / uses row on each call. Measure derived() p95 on the 5,000-claim scratch store and record it. If it is over 0.05 s, carry to T3.

F15 Re-run the zola_memory, zola_workspace and zola_phone suites, the gate, and believed() timing. Update the progress doc: Phase 4 table, the corrected exit-criteria status, F11 and F12 evidence, and the F14 carries. Commit as `fix(P11-T2): review fixes`. STOP with the updated diff at C:\Users\test\Dev\zola-spikes\prompts\P11-T2_Phase3.diff.

### Exit criteria corrected

Phase 3 reported three criteria as met. The Phase 3 tests did not prove them. Phase 4 replaces those tests:

- A different source on the same subject and a one-cardinality predicate is disputed, and both claim ids are named.
- After an undo, history shows the original claim, the superseded closing revision, the retraction attributed to the undoer, the reopened copy, and the undo reason.
- Every stored predicate and both conditions have a behavioural case: a valid write, a refused wrong subject, a refused wrong object or value, and disputed or not according to cardinality.

### F7

An event is an event entity plus `about` and `occurs_at`, claim kind `event`, in the same batch as the revision. That uses stored vocabulary. No G-ARCH flag.

### F11

`sqlite3.Connection.executescript` commits before it runs. `identity.apply_v4` used it the same way, so a failure in the v5 seed could not roll schema 2 or 4 back. Both scripts now run through `store.execute_statements`, which executes one statement at a time inside `migrate`'s `BEGIN IMMEDIATE`. The helper is taken from `zola_memory.store` when the plugin is imported as a package, and from `store` when tests load it flat. `test_failed_v5_seed_leaves_the_schema_where_it_started` raises from the v5 seed on schema 2 and schema 4. The version stays, `claims` and `claim_batches` are absent, and the earlier entity row is intact.

### F12

`identity.py` does not take `store.locked` and does not open a transaction. Its docstring says the caller already holds the store lock. There is no lock path inside identity to share, so none was added, and the T0 race test was not given an engine write. `world.claim_engine._commit` still opens `BEGIN IMMEDIATE` itself.

### F13

A caller-supplied claim id is refused (`caller_id_refused`). The engine generates every id. Ids left in `claim_batches.claim_ids` after a claim row is deleted are opaque identifiers. They are not names, values, or message text.

### F14

(a) Known-issue candidate, owner T5. By-entity forget removes claims where the entity is the subject or the object. It does not remove claims where that entity is only the source. Forgetting a person leaves their statements about others, attributed to a deleted id. Brian decides the forget scope there.

(b) `derived()` on the 5,000-claim scratch store: p50 0.000459 s, p95 0.000760 s, max 0.000915 s. Under 0.05 s. Not carried to T3.

`believed()` on that store: p50 0.000026 s, p95 0.000029 s, max 0.000038 s.

`zola_memory` discover: 302 passed, 0 failed, 34.285 s. Floor raised from 292 to 302. `zola_workspace`: 612 passed, 0 failed, 89.747 s. `zola_phone`: 72 passed, 0 failed, 21.009 s.

### Result shape

Cardinality one returns one dict. Cardinality many returns a list of dicts, one per value. Fields: `state`, `reason`, `value`, `named`, `about_time`, `independent_lineages`. `reason` `ended` also has `valid_to`.

## Phase 4 review

**Brian's decision:** I agree with Claude's review

**Claude's review of Phase 4:**

F1–F15 accepted. The three Phase 3 criteria now have behavioural tests. Before Phase 5:

P4-1 Decision record. Replace the recorded "Brian's decision: [your words]" with the Phase 3 line above, word for word, noting that the placeholder was recorded by mistake. Add the Phase 4 line word for word.

P4-2 SQL splitter. _split_sql decides where statements end by counting BEGIN/END words. A CASE … END inside a trigger, or a semicolon or BEGIN/END in a comment or string literal, would split a statement in the wrong place. Replace it with an accumulator that ends a statement only when sqlite3.complete_statement(buffer) is true. Add test_split_migration_matches_executescript: on fresh in-memory stores, apply the v4 and v5 scripts once with executescript and once with execute_statements, and assert that the sorted sqlite_master (type, name, tbl_name, sql) rows are identical. Add a splitter unit test with a trigger containing CASE … END and a comment containing a semicolon. This also proves identity.apply_v4 builds the same schema as on main.

P4-3 Carried items in the progress doc, by name:
 - Engine writes join the T0 lock order, with an engine write in the T0 race test, before the first production caller. identity.py's writes don't take store.locked either; T4 decides for both. Owner T4.
 - believed() returns a list for cardinality "many" and a single result otherwise. T3's read_context must handle both. Owner T3.
 - Discrepancy: identity.py was modified (v4 DDL, run inside migrate's transaction), contrary to the Phase 2 file plan. In scope, with no behaviour change, proven by P4-2.

P4-4 Re-run the zola_memory suite and the gate. Commit as `fix(P11-T2): splitter and record`. If the equivalence test shows any schema difference, or anything else fails, STOP and report. Otherwise continue straight into Phase 5 as written. The dev check needs Brian, so queue the guided steps one at a time.

### P4-2

`_split_sql` accumulates lines and ends a statement only when `sqlite3.complete_statement` is true. `test_split_migration_matches_executescript` applies the v4 and v5 scripts with `executescript` and with `execute_statements` on fresh in-memory stores. The sorted `sqlite_master` rows (`type`, `name`, `tbl_name`, `sql`) are identical. The v4 script is the one `identity.apply_v4` runs, so that schema matches what `executescript` builds. `test_splitter_keeps_case_end_and_a_comment_semicolon` keeps a trigger that contains `CASE … END` and a comment that contains a semicolon as one statement.

`zola_memory` discover: 304 passed, 0 failed, 43.893 s. Floor raised from 302 to 304. Commit `8c3b979`. Gate OVERALL PASS exit 0, dirty false before and after. `zola_memory` 304, `zola_workspace` 612, `zola_phone` 72.

## Discrepancies and flags

- **Applied (R2c).** `running_state` and `in_shop` stay in `CONDITIONS`. The claim lookup seeds them with class `condition`. The disjointness test still passes.
- **Applied (R10).** `occurs_at` is a stored predicate.
- **Carried (R10).** Birthday and model year stay unnamed. Owner T6.
- **Resolved by §10 (R7).** A gated rule leaves the claim attributed and not promoted until its gate passes. PR-2 stays off. Carried to T4, checked at T7.
- **Census id.** Nested modules use a dotted id (`world.claim_engine`). Top-level files keep the file stem (`identity`).
- **Floor.** Phase 3 raised it from 251 to 292. Phase 4 raises it to 302. The splitter tests raise it to 304.
- **Applied.** The empty-store vocabulary test now expects schema 5 and the claim tables. A schema-4 file still has no claim tables until migrate.
- **identity.py was modified** (v4 DDL, run inside migrate's transaction), contrary to the Phase 2 file plan. In scope, with no behaviour change, proven by P4-2.

## Known-issue candidates

- By-entity forget does not remove claims whose only link to the entity is `source_party_id`. Forgetting a person leaves that person's statements about others, attributed to a deleted id. Owner T5 (forget scopes). Brian decides there.
- A name heard through speech can be spelled differently from the stored name; recall finds the episode as a candidate but scores it 0 and drops it. Owner T3. Separate from the partial-name item.

## Carried items

| Item | Owner |
|------|-------|
| Forget over-deletion (notebook text used as search terms) | T5 |
| Partial-name recall weakness | T3 |
| A name heard through speech can be spelled differently from the stored name; recall finds the episode as a candidate but scores it 0 and drops it | T3 |
| `read_context`, assembler, "which X?" | T3 |
| Attribution by channel, live-turn saving, save cap, undo tool | T4 |
| Fact and notebook import into claims | T6 |
| Switching a stage on; removing the save-phrase rule | T7 |
| Forget one of two same-name people by identifier, in production | T3/T5 |
| PR-2 gate (echo versus firsthand) before a stage switches on a predicate in Brian's own domain. Checked at T7 | T4 |
| Name the attribute predicates (birthday, model year). The notebook import needs them | T6 |
| By-entity forget leaves claims where the entity is only the source | T5 |
| Engine writes join the T0 lock order, with an engine write in the T0 race test, before the first production caller. identity.py's writes don't take store.locked either; T4 decides for both | T4 |
| believed() returns a list for cardinality "many" and a single result otherwise. T3's read_context must handle both | T3 |

## Phase 5 — Dev check

Stable was not running. No `Zola.Client` process and the `Local\ZolaClient` mutex was not held. Dev was stopped.

Backup folder `%LOCALAPPDATA%\Temp\p11-t2-phase5\dev-backup`. The memory database hash is the pre-migration file. The wal was empty and the shm was a companion; a later read of the backup checkpointed them, so they are not in the folder. Every other backed-up file still matches the live file.

| File | Bytes | SHA-256 |
| --- | --- | --- |
| zola_memory.db | 192512 | B9DF181E9E250AB30BFF926126AFFA1F68FADE8A0BED28E7BEEE57A6B4C47EAF |
| notebook.sha256 | 65 | 026C16E0F11A0F00350ADC3E9DC98B8539B2FB8DE6011DF3E16D504AAA5EF9BA |
| memories/MEMORY.md | 203 | F525E304025383D6651938D274C4FEB2108839B0F153F3FCCF0C6496D70BA487 |
| memories/USER.md | 351 | 612E9CF6F384DDAACFB1B6BAB0DACC13ADD69CC5C20B91192F336941DC30671E |
| proactive.db | 110592 | 74A84FCCC6019924C487A127B4E8EFEC3B8E6A84D8D748930EE3BE6D76C36A99 |
| taint.sqlite | 12288 | 8658AF2149870FA69186E6E932E83D7E23A7103F5A7EB3B216BEABF2F6851BA6 |
| state.db | 376832 | E477A35718CF173069067E0398A4909E5CB6AF757DAC570C29BDEF9417C52079 |
| state.db-wal | 329632 | EB9D7F048C3EA49CEAD386C47EEB01958CAAA8BD9038F8BC51D4C5CD3D468FE8 |
| state.db-shm | 32768 | 13D913294884A3A428207D41883E8A9737732DD7C1BB63965F05B0203B7C269E |
| projects.db | 45056 | 0203E84B7750ED2405517ECEF246C9C2DDF4DC2E97FB9FC86F51040B82C4CB08 |

### 1. Migration

Backup before migration: schema 3, entities 0, episodes 0, facts 0, identity tables absent, claim tables absent. `open_store` migrated the dev store. A second connection: schema 5, entities 2 (`self` kind self, `principal` kind principal, both `created_by` migration), episodes 0, facts 0, identity rows 0, claims 0, claim links 0, claim batches 0. Every registered memory table is present. The only unregistered tables are the FTS shadow tables.

### 2. Engine, on a scratch copy

The copy was deleted after the checks.

| Check | Result |
| --- | --- |
| Day 8 / day 11 | state uncertain, reason `no_news_days=8`, claim `73afa900-9e19-43ed-a636-c1631f5fd6bb` named. Day 11 state expired, reason `window_elapsed`. |
| Dispute | state disputed. Both ids named: `042d57d4-2096-4f78-a65a-e767654367b9`, `b07f8a85-1f34-44c0-a22c-f564174b2a87`. |
| Sold | reason `ended`, one result, closing claim `1d1de7c4-b4a4-40a1-95ab-41aca0c9d7d2`, valid_to `2026-06-30T00:00:00Z`. |
| Undo | A two-claim batch. Undo ok. Two retraction rows, source is the undoer, channel `conversation`. |

### 3. Nothing switched on

A scratch copy of the migrated store. One pending turn, stub consolidation committed, episodes 1, pending 0. New entity `db8bb5ff-8662-4cd4-bed9-0fe001c64dda`, kind person, created_by identity. Recall length 202. Claim rows 0. The copy was deleted. The live dev store was not given those rows.

### 4. Forget

Scratch copy. One invented person, one claim, one episode. `forget_cascade` of that episode: episode_rows 1, entity_rows 1, link_rows 1. A fresh connection: that entity, its claims, identity links, and mentions are 0. Token hits in the scratch copy 0. Token hits in the live dev profile 0. The copy was deleted.

### 5. Timing

Live dev store, 20 prefetches after one warmup: p50 0.000221 s, p95 0.000457 s, max 0.000664 s. Scratch 20-episode lock holds: first 0.056 s, later max 0.041 s. Lines are first hold 2 s, later and prefetch p95 0.5 s. Not crossed.

### Who is my wife?

Session `20261208_201213_99543c`. Prefetch `returned_len=0`. Retrieve `candidates=0 returned=0 top_score=0`. Turn kept, pending `762e4c93-7950-4494-a1be-ac782898c3ff`. No `identity_propose`. Entities 2, both anchors. Episodes 0. Claims 0. Identity links 0. Mentions 0. The client disconnected at 20:13:04, before the 10-minute quiet timer, and the log has no `session_end` consolidation. The turn is still pending. Notebook files still match the backup. Startup logged `notebook_unexpected_change restored=false removed=9 put_back=0`; the files were not rewritten.

The next launch consumed that pending turn: `trigger=initialize turns=1 episodes=0 ok=true` in 2340 ms. `identity_kind_fallback count=0`. No `identity_propose`.

**G1.** Session `20261208_201559_0b0ccb`. The following initialize consolidated it: `trigger=initialize turns=1 episodes=1 ok=true` in 4709 ms. `identity_propose entity_id=5df38375-61cd-49e0-a619-31c9d28c59d3 kind=person candidates=0 model_id_ignored=false`. Fallback count 0. Row: created_by identity, kind person. Episode `c59500e4-5dd5-40e0-9f6e-c9d24728c601` links that id. `time_unresolved count=1`. Name links 0, mentions 0, resolutions 0. Claims 0, batches 0. Pending 0. A notebook fact was also written: `69b61c38-c788-456f-82f5-12f0d50e7c29`, target memory, source notify.

**G2.** Session `20261208_201651_2d6f14`. Expected outcome not met, pre-existing cause. Prefetch `returned_len=0`. Retrieve `candidates=1 returned=0 top_score=0.0`. Episode `c59500e4-5dd5-40e0-9f6e-c9d24728c601` was the candidate and was not returned. Brian: the spoken name was spelled differently from the name he asked with. `retrieve.py` is unchanged in the T2 diff. Claim tables stayed empty. Brian's decision: I accept G2 as a pre-existing recall issue, not a T2 failure. `MEMORY.md` is 91 bytes and no longer matches the backup. `USER.md` is 0 bytes and no longer matches the backup. The earlier notebook files are still in the backup.

**G3.** Session `20261209_081127_5cf601`. Brian confirmed when asked. First `forget_tool confirm=false candidate_count=0 group_count=0`. Next `confirm=false candidate_count=3 group_count=2`, hold set, `held_count=1`. `confirm=true` refused `active_fact`. The memory remove then cascaded: `fact_rows=1 episode_rows=1 entity_rows=1 link_rows=2 fts_rows=3 ok=true`. `fact_erase fact_id=69b61c38-c788-456f-82f5-12f0d50e7c29`. A later `confirm=true` refused `authority`. After that, non-anchor entities 0, episodes 0, claims 0, batches 0, identity links 0, mentions 0, active facts 0, pending 0, anchors 2. `MEMORY.md` and `USER.md` are both 0 bytes.

**G4.** Session `20261209_081242_4c6784`. Prefetch `returned_len=0`. Retrieve `candidates=0 returned=0 top_score=0`. A fresh connection: non-anchor entities 0, episodes 0, claims 0, identity links 0, mentions 0, active facts 0, anchors 2. `MEMORY.md` and `USER.md` are 0 bytes. Proactive and taint have no hit. `session_search` for that session returned 4853 characters, and the answer followed that call. Known residual, not a T2 failure. The turn was kept: pending `f9a14729-c21b-49be-9b4c-eeae1ccd006d`. That row is in the memory wal. `state.db` holds the transcript.

**Experience check.** Brian: "It feels the same.  She can remember and forget.  If she isn't clear, she will ask." He reported no difference. The logs match the existing path: claims stayed empty, prefetch returned nothing, and forget went through `active_fact` then memory remove. No base-versus-tip check.

Dev was stopped. All ten restored files match the hashes above. The memory wal and shm that the session left behind were removed. The scratch backup was deleted after the check.

### Pre-flight

Plugins synced from the worktree (`synced 65`). Loaded `store.py` SHA-256 `53e31a1325c9728d145303233e367b21788651ccb28f859d784361fecb4a4de7`, same as the worktree file. Dev schema 5. Claim rows 0. Client exe is the worktree Release `win-x64` build. `build-role.json` is not beside it. Data folder `%LOCALAPPDATA%\ZolaClient-dev`. Profile `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev`. The client starts `python -m hermes_cli.main -p zola-dev serve --isolated --host 127.0.0.1 --port 0`. `config.yaml` has no `beebodev` marker. `auth.json` was not opened. The Google account was not verified. T2 made no Google calls.

## Phase 5 review

Brian's decision on Phase 5: I accept G2 as a pre-existing recall issue, not a T2 failure.

Claude's review:

- G2 did not meet its expected outcome. The candidate episode c59500e4… was found but scored 0.0 and not returned, because the speech-to-text spelling of the name differed from the stored spelling. Not a T2 regression: retrieve.py is unchanged in the T2 diff, and the claim tables stayed empty. Record G2 as "expected outcome not met, pre-existing cause", with Brian's decision above. Add a known-issue candidate, owner T3: "a name heard through speech can be spelled differently from the stored name; recall finds the episode as a candidate but scores it 0 and drops it." Keep it separate from the partial-name item.
- Pre-flight gap: the Google account could not be verified (no beebodev marker in config.yaml). T2 made no Google calls. List it under "Gaps not verified" in the final message.
- In the closeout notes, explain the startup line `notebook_unexpected_change restored=false removed=9 put_back=0`: say whether it comes from the restored pre-T1 dev backup (a notebook hash file older than the notebook files), with evidence. If you can't tell, record it as UNKNOWN. Don't change any code for it.
- In Phase 6's exit-criteria table, the experience check is MET with Brian's words as recorded. The Dev line of the final message states G2's result plainly.

## Closeout notes

`notebook_unexpected_change restored=false removed=9 put_back=0` is the empty-store hold in `fact_index._hold_rebuilt_store`. That path runs when the store has no fact, tombstone, or episode and `notebook.sha256` is already present. The pre-T1 backup is that pair: the seal file is 65 bytes, and the restored database has facts 0, tombstones 0, episodes 0. The notebook files parse to 9 entries, the index is empty, so `removed=9` and `put_back=0`. `restored=false` is the value that function logs. It does not rewrite the files. The code does not compare the seal's age with the notebook files, and those times were not recorded, so "older than" is not established. The cause is the seal beside the empty pre-T1 store.

## Exit criteria

| Criterion | Result | Evidence |
| --- | --- | --- |
| Day 8 uncertain, day 11 expired | MET | `ViewTests.test_runner_day8_uncertain_day11_expired` |
| Same-source supersedes; a different source disputes, both named | MET | `EngineTests.test_same_source_update_supersedes`, `EngineTests.test_other_source_does_not_supersede` |
| "Sold in June" closes owns and keeps history | MET | `EngineTests.test_sold_in_june_closes_owns_and_keeps_history` |
| A failed batch writes nothing; undo reverses both records | MET | `EngineTests.test_stage_off_writes_nothing`, `UndoTests.test_undo_reverses_both_records` |
| Every predicate contract tested; contradiction rules differ | MET | 33 stored predicates and 2 conditions. `ContractTests.test_each_stored_predicate_and_condition`, `ViewTests.test_contracts_cover_every_stored_predicate_and_condition` |
| Grandparent and sibling derived, never stored | MET | `ViewTests.test_full_sibling_and_half_sibling_and_grandparent`. Census `test_claim_readers_are_only_the_view_and_helpers` rejects a planted derived insert |
| Gate `-Promote` PASS; registry and census for the new tables | MET | Tip `48b2e37` exit 0. `test_empty_stores_match_the_registry`. This commit is gated before the merge |
| Experience check | MET | Brian: "It feels the same.  She can remember and forget.  If she isn't clear, she will ask." |
