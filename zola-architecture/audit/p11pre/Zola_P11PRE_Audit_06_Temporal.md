# P11PRE Phase 6 — Temporal understanding (Q5)

*Audit phase of P11PRE (not Zola Phase 11). Diagnostic only. G-PRIVACY: every example uses invented
placeholders (Person A, Vehicle 1, Vehicle 2). Every claim is labelled **EVIDENCE**, **INFERENCE** or
**UNRESOLVED**; behaviour of proposed mechanisms is **PREDICTED**, never verified. Findings P11PRE-AUD-40 to 46.*

## Summary

- **Ambient time works as locked (P6-D05).** Every Brian turn gets a `[Time: …]` stamp, a `[Gap: …]` line after
  30 minutes, and episodes carry an event time only when Brian stated one. **[MATCH]**
- **Nothing in Windows can hold a condition that ages.** Facts have no kind (event / claim / condition), no validity
  window, no last-evidence time and no superseded-by link. Outside messages leave no durable trace after 7 days, so
  the scenario "Person A reported a problem with Vehicle 1; status now unknown" cannot be produced. She would have
  nothing to say, not "status unknown". **[GAP] NOT-BUILT**
- **Relationships have no representation at all**, so "owns", "previously owned", "sold" and "ownership unknown" are
  not expressible except as free text in a notebook line that is overwritten on correction. **[GAP] NOT-BUILT**
- **Corrections overwrite the authority in place.** History survives only as text in the derived index. **[RISK]
  DESIGN-RISK**

---

## 1. Event and claim vs condition

The test case (placeholders): Person A texts that Vehicle 1 won't start.

| Kind | Example | Truth over time |
|---|---|---|
| Event | Person A sent a text on day D | Stays true forever |
| Claim (by a source) | Person A said Vehicle 1 won't start | Stays true forever (it was said) |
| Condition (believed current) | Vehicle 1 is broken | True when reported; becomes **unknown** without new evidence |

### Windows reality (EVIDENCE)

**What a text becomes today.**
1. The phone item lands in `proactive.db` `items` (`proactive_store.py` `_ingest_phone_item` 1168ff; schema
   `items` 398–436 plus v6 rebuild 618ff).
2. Purge nulls the body at 7 days (`BODY_MAX_AGE_DAYS` / `TEXT_MAX_AGE_DAYS` = 7, `proactive_store.py:73–74`;
   `_purge_retention` 3691–3750). Subject, snippet, gist, display name and hint are nulled in the same pass
   (3737–3750).
3. No code path turns an item into memory. P10-D11 keeps phone text away from any background model
   (`DESIGN_DECISIONS.md:2034–2040`).

So after 7 days neither the event nor the claim exists in a form Zola can recall. Only content-free ids, hashes and
times remain until the row ages out.

**What a conversation becomes today.**
- `episodes` columns (`store.py:255–267`): `summary`, `significance`, `event_time`, `event_time_basis`,
  `event_time_evidence`, `open_items_json`, `source_session_id`, `source_turn_start/end`, `recorded_at`, plus
  `source_user_time` (`store.py:310–311`).
- The consolidator prompt sets `event_time` only when Brian used a time phrase (basis `stated`, evidence = his
  phrase), and never infers from send time (`consolidate.py:63`).
- An episode is an event record ("we talked about X on day D"). Its `summary` is free text. A condition Brian
  mentioned ("Vehicle 1 is broken") lives inside that text with no kind or status.

**What a notebook fact becomes today.**
- `facts` columns (`store.py:203–214`): `id, target, text, tag, state, learned_at, indexed_at, updated_at,
  superseded_at, source`.
- There is no field for knowledge kind, source party, last-evidence time, validity, or a superseded-by pointer.
- The file format is a tag plus one sentence (`SOUL.md:85–87`). No date is written into the authority file.

**How old knowledge is shown.**
- Episodes are rendered as `talked about <date> (<relative>) · happened: <date or "date unknown"> · <summary>`
  (`retrieve.py:115–130`, `_format_happened` 140–165). The conversation's age is visible. A condition's age is not.
- Notebook facts reach the model through Hermes's `USER.md` / `MEMORY.md` system-prompt blocks
  (`hermes-agent/agent/system_prompt.py:461–467`), with no age at all.

### What would make "reported" stay true while "broken" becomes "unknown"

**INFERENCE.** It needs four things that don't exist:
1. A record that keeps the claim separate from the condition.
2. An observed-at time and source on the claim.
3. A per-kind expectation of how long a condition stays believable.
4. A read-time rule that renders an aged condition as "unknown since <date>" instead of either repeating it as
   current or dropping it.

Each item is listed under §3 options.

### Three-way view

| | |
|---|---|
| **Android intent** | Perception Memory: "observations are not facts"; certainty drift and read-time confidence aging (**designed-only**, P29-SMA found no `currentConfidence` / `lastReinforcedAt` fields). Temporal Reasoning Architecture: "time is meaning, not metadata" (**built** Phase 30: session boundaries, thread arcs). `FUTURE_DATED` handling on summaries (**built**). No claim / condition split (digest §3: "no claim/condition split"). |
| **Windows reality** | Ambient time and stated event times (EVIDENCE above). No condition records. Messages never become memory. |
| **Future need** | 4Runner checks 3–4 (status unknown; later "fixed" kept distinct from the earlier report). P12 situations need to know what is *currently* believed and how fresh it is (direction §4 "Situational intelligence"). |
| **Gap** | Condition model, validity and last-evidence time: all NOT-BUILT. |

---

## 2. What Phase 6 time awareness provides today

| Capability | Where | Status |
|---|---|---|
| Per-turn stamp `[Time: Fri Oct 2, 3:45 PM PDT (UTC−07:00)]` | `time_context.py` `format_stamp` 165–167, `format_stamp_body` 146–162 | EVIDENCE, MATCH P6-D05 |
| Cross-session gap line `[Gap: Brian's last message to me was …]` when ≥ 30 min | `MEANINGFUL_GAP_MINUTES = 30` (22); `build_turn_time_context` 205–219 | EVIDENCE, MATCH |
| `last_interaction_at` marker, content-free, Brian TUI turns only | `store.py:30`; persisted `time_context.py:294–303`; allow-list `is_user_turn` 103–109 | EVIDENCE, MATCH |
| Relative wording at read time (never stored) | `format_relative` 170–202; `retrieve.format_calendar_relative` 96–112 | EVIDENCE, MATCH ("relative ages at read time", P6-D05) |
| Episode `event_time` only when stated or from an authoritative system source | `consolidate.py:63`, 858–939; basis values `stated` / `system` / `unknown` (tests `test_episodes_phase4.py:368–403`) | EVIDENCE, MATCH P6-D04 |
| "Date unknown" shown, not invented | `retrieve._format_happened` 140–165 | EVIDENCE, MATCH |
| SOUL guidance to use relative time and never read stamps aloud | `SOUL.md:62–64`, 98–100 | EVIDENCE |

**Limits relevant to Phase 11 (EVIDENCE):**
- The only "last evidence" time in the system is one global marker for Brian's last message. There is no per-entity
  or per-topic last-evidence time.
- `event_time` belongs to the whole episode, not to any condition inside its summary.

---

## 3. What conditions need, and options

**Required properties** (scope Q5, prompt Phase 6 §3):
- a **validity** notion: when the condition was believed to start, and when it stopped being reliably current;
- a **last-evidence time**: the most recent supporting or refreshing evidence;
- a **superseded-by** link: which later record replaced it, and why (a new report, a correction or a retraction).

### Android temporal design (labelled)

| Concept | Android label | Note |
|---|---|---|
| Temporal reasoning: session boundary resolver, thread arcs, temporal context | **built** (Phase 30) | Conversation-time, not world-condition time |
| Certainty drift, confidence aging at read time, drift floors that surface for confirmation | **designed-only** | Digest §2.8. Floors and multipliers are historical Android values (§2.14); none is a Windows default |
| `FUTURE_DATED` on summaries | **built** | Guards against stating a future plan as past |
| `[TEMPORAL]` brief section | **built-and-proven** (per the Android evidence summary) | Shaped context, not a condition model |
| One clock authority | Designed; an earlier Android audit found about 150 timestamp sites | Lesson only |
| General condition validity | **designed-only** (never specified for conditions) | Digest §2.8: Android drift "does not cover" the 4Runner case |

### Options for conditions (Windows)

All options assume the observation / claim record from Phase 5 (DQ-4). None is chosen here.

| Option | Shape | Strengths | Costs and risks |
|---|---|---|---|
| **T-A: read-time status** | Store claims and events with `observed_at`, source and the condition they assert. Store nothing about "currently true". At read time, compute status from the newest evidence and a per-kind freshness expectation (for example a breakdown goes stale faster than an ownership). | No stored state to drift. Matches P6-D05's "relative ages at read time". Nothing to purge when time passes. Forget only removes evidence. | Needs a per-kind expectation table (a tunable, Brian's decision). Every read path must apply the same rule. Android's lesson is that a filter that is skipped on one path leaks (see `…_10_AndroidLessons.md`). |
| **T-B: stored validity window** | The condition record holds `valid_from`, `valid_to` (nullable) and `last_evidence_at`. A maintenance pass or the writer closes windows. | Simple queries. Explicit history. | Stored "valid until" is a guess for most conditions. A maintenance writer is a second writer unless it is the same one (P6-D02). Expiry of a stored window is a write that forget and migration must cover. |
| **T-C: bitemporal** | Separate "when it was true in the world" from "when Zola learned / recorded it", with supersession links. | Most expressive. Handles back-dated corrections ("that was actually last month"). | Heaviest for the first slice. Likely oversized for the 4Runner test (Brian's refinement: avoid oversized). |
| **T-D: unknown by default** | A condition is never presented as current. Retrieval always renders it as "Person A said on day D that Vehicle 1 won't start; I haven't heard since", unless evidence is newer than the kind's freshness. | Safest speech. Directly yields the 4Runner check-3 sentence. | On its own, can sound evasive for stable facts. Needs T-A's per-kind expectation to know when "current" is fair. |

**Supersession (all options):** a later record links to the one it replaces, with a reason (`new_report`,
`correction`, `retraction`), and the earlier record stays. This keeps check 4 ("earlier reported problem vs newly
reported fixed") and P6-D02 rule 6 ("correction preserves history").

**Cursor's recommendation (labelled; Brian decides under DQ-4):**
- Use **T-A computation with T-D speech**:
  - store evidence with `observed_at`, source and superseded-by links;
  - derive "current / stale / unknown / disputed" at read time from a small per-kind expectation table;
  - always attribute and date a condition when speaking.
- Defer T-C.

**Trade-offs:**
- This adds a per-kind tunable that has to be chosen without Windows data. Don't copy Android's numbers.
- It puts the rule in the read path, so the governed assembly path (DQ-8, `…_08_Retrieval.md`) must be the only
  place it runs.
- It cannot produce "status unknown" for anything that was never retained, so it depends on DQ-4 / DQ-6 deciding
  that the claim is kept at all after the 7-day raw-content limit.

---

## 4. Relationships change too

### Windows reality (EVIDENCE)

- The memory store has `entities (id, name, kind, created_at)`, `entity_aliases`, `episode_entities` and
  `episode_fact_refs` (`store.py:233–279`). **There is no relationship or edge table.** `kind` is free text with no
  vocabulary (`store.py:236`).
- Ownership, employment, marriage, project membership and residence can only be written as a notebook sentence (for
  example a `[car]` line) by the memory tool.
- On correction, SOUL tells her to "update the existing fact instead of keeping both versions" (`SOUL.md:89–90`).
- The index mirror copies the old text into `fact_history` and updates the same `facts` row in place
  (`fact_index.py:159–183`). `fact_history` holds `(fact_id, text, superseded_at)` only (`store.py:225–230`): no
  reason, no successor and no evidence.

### How an option must tell the ownership states apart

The table below uses placeholders. It is a representability check, not a design.

| State | What it is | Needs |
|---|---|---|
| Brian **owns** Vehicle 1 | A relationship edge, currently believed | Edge `owner → asset`, `valid_from` (or "since at least"), source, last evidence |
| Brian **previously owned** Vehicle 2 | The same edge type, ended | `valid_to` set, `end_reason`, end evidence reference. **The edge stays.** |
| Brian **sold** Vehicle 2 to Person A | An **event** that ends one edge and may start another | Event record linked to both edges. The event is permanent. The edges change state. |
| **Current ownership unknown** | Edge exists, evidence stale or contradicted | Derived at read time (T-A), or an explicit `disputed` state when a newer claim conflicts and is unresolved |

**Ending a relationship without deleting history (INFERENCE, PREDICTED for any option):**
- Close the edge (`valid_to`, reason, evidence reference).
- Keep it queryable as "previously".
- Never delete it except through forget (P6-D06).
- "Sold" belongs to the event layer and "owns" to the relationship layer, so a later "that was his other car"
  correction (check 5) re-points the event's link without rewriting the event.

### Options for relationship time

| Option | Shape | Note |
|---|---|---|
| **R-A: edges with validity** | Stored direct edges with `valid_from`, `valid_to`, `end_reason`, provenance | Matches Android Relationship Inference's "stored direct edges" (**built** in Android per digest §2.5). Windows would add validity, which Android documents only partly. |
| **R-B: edges derived from events** | Only events are stored ("bought", "sold", "moved"). Current edges are derived at read time. | Cleanest history. Derivation logic is on every read, and needs complete event capture, which Windows lacks. |
| **R-C: hybrid** | Stated edges stored, with validity. Events stored and linked. Inferred relationships derived at read time (project principle). | Matches the prompt's "stored vs derived" principle (Phase 4). Likely the general model. The first slice needs only ownership and parent edges. |

**Cursor's recommendation (labelled):**
- **R-C**, with only `owns` and `parent_of` edges plus validity fields in the first slice (DQ-3).
- Keep "sold" as an event record linked to the ended edge.

**Trade-offs:**
- R-C commits the schema to validity columns on every edge from day one. That is cheap now and costly to add later.
- R-B would be purer but can't be fed reliably from today's sources.

---

## Findings

| ID | Label | Sev | Kind | Summary | Evidence |
|---|---|---|---|---|---|
| P11PRE-AUD-40 | [GAP] | HIGH | NOT-BUILT | No record can hold a **condition**: no knowledge kind, validity, last-evidence time or superseded-by link on facts or episodes. | `store.py:203–214`, 255–267 (EVIDENCE) |
| P11PRE-AUD-41 | [GAP] | HIGH | NOT-BUILT | Outside messages never become memory. After the 7-day purge the **event and claim are gone**, so "status unknown, no further evidence" can't be said (4Runner check 3). | `proactive_store.py:73–74`, 3691–3750; P10-D11 (EVIDENCE) |
| P11PRE-AUD-42 | [MATCH] | — | — | Ambient time, gap line, `last_interaction_at`, stated-only `event_time`, read-time relative ages and "date unknown" all match P6-D04 / P6-D05. | `time_context.py:22`, 165–219, 294–303; `consolidate.py:63`; `retrieve.py:140–165` (EVIDENCE) |
| P11PRE-AUD-43 | [RISK] | MEDIUM | DESIGN-RISK | **Corrections overwrite the authority in place.** The file keeps only the newest text (`SOUL.md:89–90`). History survives only in the derived `fact_history` (text and time, no reason or successor), so a contradiction can't be held beside the original. Partly meets P6-D02 rule 6. Conflicts with 4Runner checks 5–6 and Android's overwrite lesson. | `fact_index.py:159–183`; `store.py:225–230` (EVIDENCE). Whether `fact_history` survives a full index rebuild from files: **UNRESOLVED** (INFERENCE: it can't be regenerated from files) |
| P11PRE-AUD-44 | [GAP] | HIGH | NOT-BUILT | **No relationship edges**, so no temporal relationships: owns, previously owned, sold and unknown are not representable; `entities.kind` is free text. | `store.py:233–279` (EVIDENCE) |
| P11PRE-AUD-45 | [RISK] | MEDIUM | DESIGN-RISK | A condition saved as a notebook fact is injected into **every** session's system prompt **without any age**, so it reads as current indefinitely. | `hermes-agent/agent/system_prompt.py:461–467`; `SOUL.md:85–87` (EVIDENCE); "reads as current" is INFERENCE |
| P11PRE-AUD-46 | [RISK] | LOW | DESIGN-RISK | No **single clock**: the turn instant comes from `hermes_time.now` via `time_context.capture_now`, while the proactive store and other modules take their own `_now()` / `datetime.now()` / `time.time()` (direct clock calls in 11 non-test plugin modules, not counting the fake-phone tool). Harmless today. A validity model needs one clock (Android lesson). | `time_context.py:76–82`; `proactive_store.py:239`; count via `rg -c` (EVIDENCE) |

## Questions this phase passes on

- **DQ-4:** the knowledge kinds (event / claim / condition / established / inference) and whether T-A + T-D is the
  condition rule.
- **DQ-3:** whether R-C with `owns` and `parent_of` (with validity) is the first-slice edge set.
- **DQ-7 / DQ-6:** whether a claim survives the 7-day raw-content limit at all (without that, AUD-41 can't close).
- **Not a decision (open question):** per-kind freshness expectations; there is no Windows data to set them.
