# P11PRE Phase 1 — Setup and readiness

*Audit phase of P11PRE (not Zola Phase 11). Prompt v1.2 SHA-256 verified:
`b6e45891a5f1c3703c023f1ee9c0fa772ef664be45bcfebe20436d998d395b54`.*

## Verdict

**readiness: PASS**

No open serious issue touches memory or the workspace store. Continue.

## Repository and pins

| Check | Result |
|---|---|
| `main` = `origin/main` | `226d9028b10edf30154fe8488fc5b783b714e343` |
| Working tree at start | clean |
| Branch | `p11pre-audit` created from that tip |
| hermes-agent HEAD | `345cd2b057a452236de401d3534b8502a7465e8d` (pin match) |
| hermes-agent tree | clean (detached at v2026.9.14) |
| Output folder | `zola-architecture/audit/p11pre/` |

## Input files (all present, read-only)

See progress doc for SHA-256 of the five files under
`C:\Users\test\Dev\zola-spikes\prompts\p11pre-inputs\`.

### Prompt vs approved scope

- Prompt folds the **2026-11-22 shared-memory** requirement into DQ-1 / DQ-8.
- `PHASE11_DECISIONS.md` notes scope v1.2 had not yet been updated for that requirement.
- Difference is **additive**. This audit covers shared memory as the prompt requires; all other scope §2–§6 checks remain binding.

## Android inventory (names + hashes)

- All **primary design documents** listed in scope §4: **PRESENT** (19 files).
- All **designed-vs-proven evidence** paths listed: **PRESENT** (MEM01, Deltas-v2 selected files, Master State Audit, listed audit folders, lore DESIGN_DECISIONS / OPEN_QUESTIONS).
- Matching `Deltas-v2/Zola_Audit_Findings_v2_*` present (12 files).
- Full SHA-256 inventory: `_android_hashes_phase1.txt` (125 lines). Re-check at closeout.
- Excluded paths not opened: `progress docs/PHASE0_TRACK_A_PROGRESS.md`, app `assets/`, Android source, Ava docs.
- Known missing referenced path (per scope, not substituted): `Zola_Agent_Architecture.md` (referenced by SMS architecture; `Zola_Agent_Map.md` may be successor — secondary / out of P11PRE read list).

## Open serious issues (`KNOWN_ISSUES.md`)

**None open.**

| ID | serious? | Status | Note |
|---|---|---|---|
| KI-S51-3B1FF | yes | resolved, watch quiet (2026-12-03) | Memory/serve shutdown race; 0 live serve crashes since 2026-11-16 |
| KI-S51-SQLITE | yes | resolved, watch quiet (2026-12-03) | sqlite AV during consolidate/shutdown; same watch |

Non-serious memory-adjacent opens carried into the audit (not a readiness STOP):

| ID | Status | Relevance |
|---|---|---|
| KI-S51M-LOCK | open, not serious | Forget / tool reads not serialized with consolidator transactions — transaction integrity (Q1) |
| KI-S51M-RETRIEVE | open, not serious | Retrieval sees only finished episodes |
| KI-S51M-CLOSE | open, not serious | Client close kills serve; skips graceful teardown |

## Experience log (memory / recall / forget / identity / save-phrase / surfacing / privacy)

| Key | One line |
|---|---|
| 2026-11-15 / S51M-FIX | Conversation end without crash; told facts persist next session |
| 2026-11-15 / S51M-FIX (dev smoke) | Recall of invented dev-smoke fact (G-PRIVACY noted in log) |
| 2026-11-13 / PROC1-DEV | Dev build uses made-up data; live data untouched |
| 2026-11-10 / PROC1-ID | Second start refused (process identity, not person identity) |

No experience-log entries found for forget, save-phrase, or surfacing.

## Scenarios to keep / gaps (`SCENARIO_LIBRARY.md`)

**In scope (keep passing):**

| ID | One line |
|---|---|
| SC-PROC1-DEV4 | Dev memory writes land only in dev stores |
| SC-S51M-ORPHAN | Invented fact → new conversation → recall; no serve crash |
| SC-S51M-EXP | End conversation; next time remembered; no crash |
| SC-PROC1-DEV1..DEV5 | Dev isolation / privacy (profile, synthetic memory, no phone, test Google account) |

**Coverage gap for Phase 11 acceptance:** no scenarios today for forget completeness, associative recall, save-phrase / injection negatives, surfacing provenance, or cross-name identity (S96). To be proposed at synthesis §7.

## Open questions carried

| ID | One line |
|---|---|
| S14 | Structured store foundation complete; fact-authority migration + measurements open |
| S46 | Associative recall 0/4 — minimum mechanism without new authority |
| S63 | Provenance-aware memory (deferred; enables attributed save) |
| S82 | Approved-sender list struck; urgent unprompted speech deferred |
| S96 | Identity across name forms — pointed at Phase 11 |
| S97 | Forget completeness details |
| S47–S50 | Forget clarification, consolidator "don't remember", skill-edit policy, tunables |
| S84–S86 | Loop delete, watcher coverage, privacy-page / log preview |
| S69 | Passphrase matcher fail-closed on Hermes-injected prefix |
| S98 | Hermes internals coupling (`memory_tool`) |

## ROADMAP note

- Phase 11 named "Memory and World Understanding"; P11PRE first (SP-D08).
- ROADMAP states Phase 11 clear under PR-D03 after SP1-LORE; S51 block lifted (0 live serve crashes since 2026-11-16).
- Internal lore drift: ROADMAP still mentions KI-SP1-PRETOOL as follow-up; `KNOWN_ISSUES.md` marks it resolved 2026-12-04. Treat dated KNOWN_ISSUES line as newer.

## Readiness STOP evaluation

STOP only if an open serious issue touches memory or the workspace store.

→ **No such open serious issue. PASS.**
