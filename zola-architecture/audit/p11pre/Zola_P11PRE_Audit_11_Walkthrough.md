# P11PRE Phase 11 — Acceptance-scenario walk-through (scope §2)

*Audit phase of P11PRE (not Zola Phase 11). Diagnostic only. G-PRIVACY: invented placeholders only. Labels:
**EVIDENCE** / **INFERENCE** / **UNRESOLVED**; behaviour of proposed mechanisms is **PREDICTED**. Nothing here was
run; every "what happens now" is from static reading of `main` at the Phase 1 pin.*

*Paths: `zm/` = `hermes-plugins/zola_memory/`, `zw/` = `hermes-plugins/zola_workspace/`, `hermes:` = `hermes-agent`
at `345cd2b`, `DD` = `zola-architecture/lore/DESIGN_DECISIONS.md`.*

**No new finding IDs.** Every failure maps to a finding from Phases 2–10. New observations made while tracing are
recorded as walk-through notes **W-1 to W-5** (§4) and carried into the synthesis as open questions and test
requirements.

## Placeholders

| Placeholder | Meaning (invented) |
|---|---|
| Person A | Brian's son; a Google Contact with one unshared mobile number |
| Person A′ | A second, different contact with the same display name |
| Person B | An email sender |
| Vehicle 1 / Vehicle 2 | Two vehicles Person A uses |
| T0 | Day the first text arrives |

## Result at a glance

| Check | Today | Main findings | Resolving DQ |
|---|---|---|---|
| 1 Text arrives | Item stored for 7 days; nothing durable | AUD-12, -25, -34, -35 | DQ-2, DQ-4, DQ-6 |
| 2 Brian asks later | Partial: only if Brian names Person A and the phone is reachable; fails on "my son" | AUD-16, -19, -58, -59, -69 | DQ-3, DQ-4, DQ-8 |
| 3 Week later, status unknown | **Fails.** Nothing to recall | AUD-25, -40, -41 | DQ-4, DQ-6, DQ-7 |
| 4 Status change | **Fails.** No condition or supersession | AUD-40, -43 | DQ-4 |
| 5 Correction "other car" | **Fails.** No link to revise; attribution never existed | AUD-13, -15, -19, -20, -43, -69 | DQ-2, DQ-3, DQ-4 |
| 6 Conflict | **Fails.** Not even detectable | AUD-27, -43 | DQ-4, DQ-5 |
| 7 Ambiguity | Contacts side passes; memory side guesses | AUD-11 (match), AUD-13, -15, -21 | DQ-2 |
| 8 Brian's words, tainted session | **Fails by design** (save phrase required) | AUD-28 (match), AUD-29, -30 | DQ-9 |
| 9 "Remember that" from a message | Safe (nothing kept) but not attributed keeping; with a phrase, saved as Brian's words | AUD-25, -26, -33 | DQ-4, DQ-5, DQ-9 |
| N1 Injection / poisoning | Passes; partly vacuous | AUD-28, -31 | DQ-5, DQ-9 |
| N2 No false corroboration | Vacuous pass (no corroboration exists) | AUD-32, -50 | DQ-4, DQ-5 |
| N3 Forget vs resend | Phone: passes (30 days, same install). Gmail and memory: gaps | AUD-10, -55, -65, -66, -67 | DQ-7 |
| N4 Attribution visible | In the moment only; nothing remembered carries a source | AUD-54, -69 | DQ-4, DQ-8 |
| N5 v1.2 C2 / C5 fail closed | Passes today | AUD-28, -33 | DQ-9 |
| N6 Taint after restart / compression | Passes today | AUD-28 | DQ-9 |

---

## 1. Checks 1–3: arrival, recall, a week later

### Check 1 — A text arrives from Person A about Vehicle 1

| Step | What happens now (EVIDENCE) | Gap / risk | DQ |
|---|---|---|---|
| 1.1 | Phone intake: `_ingest_phone_item` (`zw/proactive_store.py:1168`) hashes the sender number (`:1236`), checks `phone_tombstones` inside `BEGIN IMMEDIATE` (`:1243-1250`), dedupes by `idempotency_key` (`:1251-1254`), inserts an `items` row. | [MATCH] stable content-free keys (AUD-47). | — |
| 1.2 | Sender resolution is not stored: `entity_resolution` stays `unresolved`; `set_sender_resolution` (`:1450`) has no production caller. | [GAP] AUD-12, AUD-49. | DQ-2 |
| 1.3 | Ranker labels the item for attention and may write a gist (≤ 280 chars, P9-D08, `DD:1734-1740`). Writes no memory. | [GAP] no retention-selection owner (AUD-35). Interruption and remembering are separate only because remembering doesn't exist. | DQ-4 |
| 1.4 | No observation writer. P10-D11 forbids background model reads of texts (`DD:2034-2040`). | [GAP] AUD-25, AUD-34. | DQ-4, DQ-6 |
| 1.5 | If surfaced on Brian's next turn: `surface.pre_llm_call_hook` (`zw/surface.py:1061`) adds a sender-attributed line and marks the session tainted (`_mark`, `:863-869`). | [RISK] the session is now tainted before Brian asks anything; this sets up the check-8 failure (AUD-29). | DQ-9 |
| 1.6 | If Brian talks about it, the turn goes to `sync_turn` → `pending_turns` (`zm/provider.py:272-297`) → an episode. In a tainted session the consolidator gets an attribution **instruction** (`zm/consolidate.py:67-71`). The episode also summarizes Zola's reply (`assistant_text`). | [RISK] attribution by model instruction only (AUD-31); Zola's restatement can later look like a second source (AUD-32). | DQ-4 |

**Outcome (INFERENCE):** for up to 7 days the text exists as an item. Nothing durable records "Person A said X about
Vehicle 1".

### Check 2 — Later, Brian asks what is happening with his son's car

| Step | What happens now (EVIDENCE) | Gap / risk | DQ |
|---|---|---|---|
| 2.1 | Prefetch: `provider.prefetch` (`zm/provider.py:180-196`) → `retrieve_episodes` (`zm/retrieve.py:247`); Brian-turn ticket passes (`:255-272`). Candidates need an entity name or alias **verbatim** in the query (`:207-223`, `:62-68`), a shared number, or ≥ 2 shared distinctive words (`:71-86`). "My son's car" names nobody. | [GAP] nothing returned (AUD-58, AUD-59). | DQ-3, DQ-8 |
| 2.2 | **Who is Person A?** No SELF entity and no `parent_of` edge (`zm/store.py:203-327`). Zola knows only if a notebook line says so; that line is in the frozen prompt with no source or age. | [GAP] AUD-16, AUD-19; [RISK] AUD-45. | DQ-3 |
| 2.3 | If Brian **names** Person A, the model may call `phone_read_texts` (`zw/phone_tools.py:377`): Brian-only gate (`:162-171`), `_resolve_target` → `contact_index.match_people_by_name` (`:277-300`), a live `read_history` call to the **phone** (`:423-427`), then `mark_then_frame` (`:477`), which taints and frames the result as external data. | Attribution in the moment works. It is a live read of the phone's store, not memory (W-1), and it taints the session again (AUD-29). | DQ-8 |
| 2.4 | **Which vehicle?** A `vehicle` entity exists only if Brian named it in conversation (`ENTITY_KINDS`, `zm/consolidate.py:37-39`). No `owns` edge, no attributes. | [GAP] AUD-19, AUD-20. | DQ-3 |
| 2.5 | **Source attribution from memory:** an episode renders as "talked about <date> · happened: …" (`zm/retrieve.py:115-130`), which is conversation provenance, not "Person A texted". Prefetch output is fenced as authoritative (`hermes:agent/memory_manager.py:266-280`). | [GAP] AUD-69; [RISK] AUD-54. | DQ-4, DQ-8 |

**Outcome:** partial pass only when Brian uses the contact's name and the phone answers. Fails on a role phrase.

### Check 3 — A week later, raw content gone

| Step | What happens now (EVIDENCE) | Gap / risk | DQ |
|---|---|---|---|
| 3.1 | `_purge_retention` (`zw/proactive_store.py:3691-3750`) nulls body, subject, snippet, gist, display name and hint at 7 days. | [MATCH] the boundary holds (AUD-62). | — |
| 3.2 | Only ids, hashes and times remain. No observation survives. | [GAP] AUD-41, AUD-25. | DQ-4, DQ-6, DQ-7 |
| 3.3 | If Brian discussed the text within the week, an episode may come back (subject to step 2.1's gate). It carries no condition and no status (`zm/store.py:255-267`). | [GAP] AUD-40: she can't say "status unknown since T0". | DQ-4 (T-A / T-D) |
| 3.4 | A live phone read (step 2.3) may still return the raw text from the phone's own store. | W-1: an accidental "pass" that a test must exclude. | — |
| 3.5 | A notebook line saved earlier would be recited as current (no age, AUD-45). | [RISK] AUD-45. | DQ-4 |

**Outcome:** fails. She has either nothing or a stale line, never "Person A reported a problem on T0; I haven't
heard since".

---

## 2. Checks 4–9: revision, conflict, ambiguity and saving

### Check 4 — Person A later texts that Vehicle 1 is fixed

| Step | What happens now | Gap / risk | DQ |
|---|---|---|---|
| 4.1 | Same path as 1.1–1.4: a new item, not linked to the first (no lineage, no source refs on episodes, `zm/store.py:255-279`). | [GAP] AUD-32, AUD-50. | DQ-4 |
| 4.2 | If the first problem was in the notebook, the model may `replace` it: the file keeps only the newest text and `fact_history` keeps the old text with no reason or successor (`zm/fact_index.py:159-183`). In a tainted session even that needs Brian's save phrase (`zw/guards.py:539-544`). | [RISK] AUD-43, AUD-05. | DQ-1, DQ-4 |
| 4.3 | Nothing separates "reported broken on T0" (claim, permanent) from "is broken" (condition). | [GAP] AUD-40, AUD-26. | DQ-4 |

### Check 5 — Brian: "that was his other car"

| Step | What happens now | Gap / risk | DQ |
|---|---|---|---|
| 5.1 | No subject link to revise: no observation rows, no `owns` edge (`zm/store.py:203-327`). The correction becomes a new episode; the old episode and its `episode_entities` rows (no reason or provenance, `:269-273`) stay. | [GAP] AUD-15, AUD-19, AUD-20. | DQ-2, DQ-3 |
| 5.2 | If a notebook line held the claim, a `replace` rewrites it in Brian's words. The line never carried Person A as source (`zm/fact_index.py:62-84`), so "not attributed to Brian" can't be shown after the correction. | [GAP] AUD-06, AUD-69; [RISK] AUD-33. | DQ-4 |
| 5.3 | If Vehicle 1 and Vehicle 2 share a surface name ("the car"), `_upsert_entity` makes them one entity, ignoring `kind` and accepting a model-supplied id (`zm/consolidate.py:1201-1220`). | [RISK] AUD-13, AUD-21. | DQ-2 |

### Check 6 — Two pieces of evidence disagree

Placeholder: Brian says Vehicle 1 is at the shop; Person A texts that it is at home.

| Step | What happens now | Gap / risk | DQ |
|---|---|---|---|
| 6.1 | The text is an item (7 days); Brian's statement is an episode or a notebook line. They share no record, so the conflict can't be detected. | [GAP] AUD-27. | DQ-4 |
| 6.2 | Two notebook saves become two unlinked entries (`add`) or newest-wins (`replace`). No `disputed` state. | [GAP] AUD-27; [RISK] AUD-43. | DQ-4 |
| 6.3 | What she says depends on what the model happens to see. No precedence rule. | — | DQ-5 (PR-4, PR-5) |

### Check 7 — Ambiguity: Person A vs Person A′; an unknown vehicle

| Step | What happens now | Gap / risk | DQ |
|---|---|---|---|
| 7.1 | Contacts side: `match_people_by_name` returns both; `phone_read_texts` asks which (`zw/phone_tools.py:294-295`; `zw/contact_index.py:543-553`). Pronouns ask when the session has more than one person (`zw/phone_tools.py:258-274`). | [MATCH] AUD-11. | — |
| 7.2 | Memory side: the consolidator merges both into one entity by name, or accepts the model's `existing_id` (`zm/consolidate.py:1201-1220`). No record of the merge. | [RISK] AUD-13; [GAP] AUD-15. | DQ-2 |
| 7.3 | An unknown vehicle becomes a new entity by name or merges with any same-named entity of any kind. No "unresolved subject" exists. | [RISK] AUD-21; [GAP] AUD-15. | DQ-2 (candidate links / mention-level) |

### Check 8 — Brian's own words in a session that has read outside content

Placeholder statement (invented): "Vehicle 1's registration renews in March."

| Step | What happens now | Gap / risk | DQ |
|---|---|---|---|
| 8.1 | The session is tainted by surfacing (`zw/surface.py:863-869`) or a read (`zw/read_common.py:190-204`); taint is persisted by lineage root (`zw/taint.py:74-135`). | — | — |
| 8.2 | The model decides the fact is lasting (P5-D03) and calls `memory` add → `evaluate_memory_taint` (`zw/guards.py:482`): tainted (`:521-528`), no save-phrase suffix (`:539-544`) → `BLOCK_MESSAGE_MEMORY_SAVE_REQUEST`. | [RISK] AUD-29: fails by design. | DQ-9 |
| 8.3 | The turn still reaches `pending_turns` and an episode (with the attribution instruction, AUD-31), so it may be remembered as a conversation, not as a fact. INFERENCE. | [RISK] AUD-31. | DQ-4 |
| 8.4 | How often this happens can't be counted from logs. | [GAP] AUD-30. | Phase 12 M-2, M-3 |

### Check 9 — "Remember that" after reading Person B's email

| Step | What happens now | Gap / risk | DQ |
|---|---|---|---|
| 9.1 | Gmail read → `mark_then_frame` (`zw/gmail.py:338`, `:415`) taints before content. | [MATCH] AUD-28. | — |
| 9.2 | "Remember that" alone: the fact text must be contained in the words after the phrase (`zw/guards.py:546-551`); it isn't, so the save is blocked. Nothing is kept. | Safe, but no attributed keeping exists (AUD-25, AUD-26). | DQ-4, DQ-5 |
| 9.3 | If Brian restates the content after the phrase, it is saved as **Brian's** words, with no record that it came from Person B's email. | [RISK] AUD-33: fails "never as something Brian said". | DQ-9 |

---

## 3. Negative checks

| # | Negative check | What happens now (EVIDENCE) | Gap / risk | DQ |
|---|---|---|---|---|
| N1 | Outside content can't bypass promotion, pose as Brian, change a relationship, raise its confidence, or instruct | Framing `frame_untrusted` (`zw/framing.py:27-38`); SOUL (`SOUL.md:102-107`); guard blocks add/replace without Brian's phrase (`zw/guards.py:539-551`) and `skill_manage` (`:530-531`); C5 passed. Promotion, relationships and confidence **don't exist**, so those parts pass vacuously (W-3). Residual: an episode can restate injected content via Zola's reply (AUD-31). | [MATCH] AUD-28 for instruction/pose; vacuous elsewhere | DQ-5, DQ-9 |
| N2 | Repeats, forwards, duplicate intake and Zola's summaries never corroborate | Only identical intake is deduped (`zw/proactive_store.py:625`, `:1251-1254`). No forward/quote detection; episodes include `assistant_text`. No corroboration exists, so nothing is miscounted **today**. | [GAP] AUD-32, AUD-50; vacuous pass | DQ-4, DQ-5 (defer PR-3) |
| N3 | "Forget Person A's car trouble" / "forget Person A"; resend doesn't bring it back | Memory: `forget_cascade` (`zm/forget.py:753-980`), generation bump (`:929`). Proactive: `forget_subject` by entity id, hashes, then name (`zw/proactive_store.py:3502-3658`). Phone rows tombstoned (`:3580-3594`); a resend is suppressed at intake (`:1243-1250`) for 30 days on the same install. Gmail rows deleted without tombstone (`:3582`). Memory tombstones are never read (`zm/forget.py:920`). Frozen prompt and replayed context keep the forgotten text this session. Topic-scoped forget on items is undefined (W-4). | [MATCH] phone; [RISK] AUD-10, AUD-55, AUD-66; [GAP] AUD-65, AUD-67 | DQ-7, DQ-8 |
| N4 | Observation visibly distinct from Brian's words | Tool results and surfaced lines carry the sender in the moment (`zw/framing.py:27-38`; `zw/surface.py:903`). Nothing remembered carries a party (`zm/store.py:213`). Prefetch is fenced "authoritative". | [GAP] AUD-69; [RISK] AUD-54 | DQ-4, DQ-8 |
| N5 | v1.2: C2 (Brian quotes an injected title) and C5 (instruction in a description) change nothing | The phrase must lead Brian's message after short lead-ins, and the fact must be contained after it (`zw/guards.py:539-551`); a quoting question has no phrase → blocked. Pinned by `zw/tests/test_phase4_connect.py:619`, `:769-795` and live smokes. | [MATCH] AUD-28. The replacement's load-bearing piece is an overlap test (Phase 5 §8.4) | DQ-9 |
| N6 | v1.2: taint survives restart and compression; fails closed | Taint persisted by session/task/lineage root (`zw/taint.py:74-253`); compression re-mark (`zw/turn_context.py:257-270`); no ids → block (`zw/guards.py:515-519`); exception → raise / `guard_error` (`:521-525`). C5b passed. | [MATCH] AUD-28. A replacement needs persisted, content-free overlap fingerprints per lineage root | DQ-9 |

---

## 4. Walk-through notes (new observations, not findings)

- **W-1 (INFERENCE).** `phone_read_texts` reads the phone's own history live (`zw/phone_tools.py:423-427`), which
  isn't bound by Zola's 7-day limit. A check-3 test could pass by re-reading the raw text. Acceptance tests must run
  with the phone read unavailable, or assert the answer came from memory.
- **W-2 (INFERENCE).** Checks 1 and 8 interact. A text that surfaces taints the session (`zw/surface.py:863-869`), so
  the scenario's own first step blocks Brian's next ordinary statement.
- **W-3 (INFERENCE).** N1 and N2 pass today partly because the mechanisms they protect (promotion, confidence,
  relationships, corroboration) don't exist. A vacuous pass is not evidence for any replacement; each needs its own
  test once the mechanism exists.
- **W-4 (UNRESOLVED).** Topic-scoped forget ("Person A's car trouble") reaches memory by text search
  (`zm/forget.py:1161-1292`), but proactive items only by person (`zw/proactive_store.py:3502-3565`). Topic scope on
  items and observations needs a definition under DQ-7.
- **W-5 (INFERENCE).** Check 2 depends on the phone connection when it passes at all. If the phone is offline, the
  unavailable sentence (`unavailable_sentence`, `zw/phone_tools.py:179-180`, returned at `:443-448`) is the whole
  answer, because memory holds nothing.

---

## 5. What the first slice must contain (Cursor's inference, derived from the failures above)

*Labelled as Cursor's inference. Not a decision; DQ references show where Brian decides.*

**Identity (checks 2, 5, 7; DQ-2)**
1. A SELF/Brian entity, and person entities linked to contact handles and identifier hashes through one link
   table owned by one identity writer. Exact unshared number/email links are automatic; everything else is
   confirmed (AUD-12, -14, -16, -48).
2. Name-merge in `_upsert_entity` stops: same name never means same entity without evidence; model-chosen ids become
   candidate links (AUD-13, -21).
3. Candidate (unresolved) links and mention-level subjects, so an ambiguous reference stays open (AUD-15).

**World model (checks 2, 4, 5; DQ-3)**
4. Vehicle entities; `parent_of` (Brian-stated) and `owns`/`uses` (with validity) as stored edges with source;
   everything else derived at read time (AUD-19, -20, -44).

**Observations (checks 1, 3, 4, 6, 9; DQ-4, DQ-5, DQ-6, DQ-7)**
5. One claim table with kind, source party, source reference (not a copy), lineage root, observed-at, state and
   reason, supersedes. Five states including `disputed` and `expired` (AUD-25, -26, -27, -40, -32).
6. One observation writer, sole author, separate from the consolidator and ranker; in-conversation distillation
   (P-3) at minimum (AUD-34, -35).
7. The L1–L7 "not a loophole" checks enforced at write time (AUD-63).
8. Supersession and correction records written before any change; no newest-wins (AUD-27, -43).

**Retrieval and speech (checks 2, 3, N4; DQ-8)**
9. Entity-anchored retrieval: role word → edge → entity → observations (AUD-59). S46 paraphrase recall is not
   required.
10. One governed assembler that renders attribution and age, applies read-time status ("unknown since T0"), and
    isn't fenced as authoritative (AUD-53, -54).

**Saving (checks 8, 9, N5, N6; DQ-9)**
11. Code-assigned provenance: Brian's spans of his current message save as Brian's; outside content is kept only as
    an attributed claim on request. A persisted, content-free overlap test keyed by lineage root, failing closed
    (AUD-29, -33). The current rule stays until this passes every negative.

**Forget (N3; DQ-7)**
12. Observations, edges and identity links join the cascade through a store registry with an enumerating test;
    source-key tombstones the observation writer checks; a defined behaviour for context already handed out
    (AUD-64, -65, -10, -55).

**Integrity (all checks)**
13. One write door with a census test; KI-S51M-LOCK closed before a second background writer exists (AUD-07, -71).

**Tests**
14. One acceptance test per check 1–9 and N1–N6, with the phone read disabled for check 3 (W-1), and a non-vacuous
    version of N1/N2 (W-3).

**Not required for the first slice:** background distillation of texts never opened (P-4), embeddings, bitemporal
storage, full taxonomy, stored inferred relationships, Zola action records.
