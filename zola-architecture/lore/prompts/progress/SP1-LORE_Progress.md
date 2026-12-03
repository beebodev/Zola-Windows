# SP1-LORE — Progress

**Prompt:** v1.0 · SHA-256 `65bce839f481e6b1d5ae3f9240b22824cd2d30511661b3c96036a2793f1a7671` (verified 2026-12-03, **match**)  
**SOP:** v3.0 · lore closeout · SPEECH1  
**Build plan:** `SPEECH1_BUILD_PLAN.md` v1.1 · §Lore closeout · §Exit checklist  
**Worktree:** `C:\Users\test\Dev\zola-windows-sp1-lore` · branch `sp1-lore`  
**Previous:** SP1-T4 merge `61a904b` (tag `sp1-t4`); tip `f6dbd63`  
**Guardrails:** G-SCOPE · G-EVIDENCE · G-NO-DRIFT · G-PRIVACY · G-GATE · G-STOP · G-MERGE

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Inventory and proposals | done | approved 2026-12-03 |
| 2 Write | done | no review fixes |
| 3 Review fixes | skipped | no fixes |
| 4 Gate, commit, merge, tag | done | merge `4836e8b`; tags `sp1-lore`, `sp1-closed` |

---

## Phase 1 — Inventory and proposals (STOP)

### 1. Baselines

| Item | Value |
|------|-------|
| Prompt SHA-256 | `65bce839…7671` — **match** |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `f6dbd63` · clean · = `origin/main` |
| `hermes-agent` | pin `345cd2b` (read-only; no change this track) |
| Worktree | `C:\Users\test\Dev\zola-windows-sp1-lore` · `sp1-lore` from `origin/main` @ `f6dbd63` |
| Tag `sp1-t0` | `98a579d` |
| Tag `sp1-t1` | `e7f0ed9` |
| Tag `sp1-t2` | `d63b37d` |
| Tag `sp1-t3` | `342206e` |
| Tag `sp1-t4` | `61a904b` |
| Leftover folders (record only; do not delete) | `zola-windows-sp1-t1` · `zola-windows-sp1-t2` · `zola-windows-sp1-t4` exist. Prompt names t1 and t4; **t2 also present** (report). |
| A07 path (outside `lore/`) | `zola-architecture/A07_Voice_Listening_and_Speech.md` · §11 as-built dated 2026-10-29 (pre-speech) |

### 2. Lore inventory

**Root lore files:** `DESIGN_DECISIONS.md`, `OPEN_QUESTIONS.md`, `KNOWN_ISSUES.md`, `SCENARIO_LIBRARY.md`, `EXPERIENCE_LOG.md`, `ROADMAP.md`, `FAST_LANE_LOG.md`.

| File | Entry format |
|------|----------------|
| DESIGN_DECISIONS | Early: `- **ID — Title.**` · From Phase 9+: `### ID — Title` + prose / Brian verbatim / As locked |
| OPEN_QUESTIONS | `- **Snn — Title.**` + status annotations |
| KNOWN_ISSUES | Table row + `### Dated status lines` (`- **YYYY-MM-DD — ID.**`) |
| SCENARIO_LIBRARY | Table: id · area · setup · steps · expected · kind · last passed |
| EXPERIENCE_LOG | Table: date · track · Brian (verbatim) |
| ROADMAP | `## … COMPLETE` + process-track table |

**Already recorded (speech-related, not SP-D\*):** P2-D01, P2-D02, P2-D14, P4-D18, P4-D28, P7-D01, P7-D06, P7-D07, P9-D14, D7(a) inside P9-D11, R1/ARCH-36. **No** SP-D01–SP-D19 / VD-1 / VD-4 entries in DESIGN_DECISIONS yet (only build-plan table).

**Pending speech / deferred (phrase “pending the speech track” absent; equivalents):**
- S51F-D01 / S51F-D02 — spoken “let me check” / pre-tool acknowledgement → speech track (`DESIGN_DECISIONS.md`)
- P10 limits pointing at speech pipeline / S77
- OPEN_QUESTIONS S77 Phase 10 annotation
- ROADMAP “Listening after an unprompted line… speech pipeline (S77)”
- A07 §11 still Pandora / serve-owns-mic; speech qualification “approved, not yet run”

**Track records:** `SP1-T0`…`SP1-T4_Progress.md`; `sp1-t3-smoke/`; `sp1-t4-smoke/` (incl. T4 promotion checklist in `SP1-T4_Progress.md`); audit `zola-architecture/audit/speech-pre/`.

### 3. DESIGN_DECISIONS — proposed text

New section: `## SPEECH1 (SP1) — 2026-11-23 … 2026-12-03` with `### SP-Dnn — Title` entries. Brian verdict sentence **verbatim** from prompt appendix A in each. Summary of proposed IDs:

| ID | Title (short) | Brian verdict (verbatim fragment) |
|----|---------------|-----------------------------------|
| SP-D01 | Speech required for Zola-initiated conversation | "Let's fold it into P11 Scoping." (placement later superseded 2026-10-19) |
| SP-D02 | Speech qualification authorized | "Yes. The speech work can start now." |
| Naming 2026-11-12 | premature listening (self-capture after a pause) | full observation quote from appendix |
| SP-D03 | Voice open to change; audition | "I'm not stuck on Pandora…" → Cartesia/ElevenLabs/British |
| SP-D04 | One audio owner for speaking and listening | "I think one owner for both is probably more cohesive…" |
| SP-D05 | One natural baseline tone; situational → Phase 13 | "I agree, but this would probably be Phase 13…" |
| SP-D06 | British shortlist; Flux dropped | "Now I'm leaning heavily towards Cruella…" / "We can drop flux." |
| SP-D07 | Spike not a coding track; Android read first | "1. Confirmed" / "2. Let's look at Android…" |
| SP-D08 | No interim stable hotfix; speech before Phase 11 | "Yes. Let's bump it ahead of P11." |
| SP-D09 | Voice = Cartesia Julia (id + sonic pin); blind 7/7 | "Julia is her voice. There is no second." · withdrawal **UNRESOLVED** |
| SP-D10 | Spike-2 paused; talk-over parked; build for later port | "I agree. Let's go with option 1." |
| SP-D11–SP-D19 | After SPEECH-PRE audit | "Let's go with your suggestions." (+ SP-D15 Brian BT correction) |
| VD-1 | No Hermes voice patch | "Yes. I'm trying my best not to touch Hermes code." |
| VD-4 | STT stays local; ambient never cloud | "sounds good. Let's draft it." |

**In-track decisions (appendix B)** as dated `###` under T1–T4 subsections (wording cross-checked to progress docs at write time).

**Supersession notes** (annotate existing entries; do not rewrite):

| Existing | Note |
|----------|------|
| P4-D18, P7-D06 | Listen-release role superseded by SP-D17 + T3 (`safe_to_listen` sole authority) |
| P2-D01 | Mic/speaker move serve → owner (SP-D11/SP-D12) |
| P2-D02 | Extended by SP-D17 (Zipformer + Parakeet, VAD, pre-roll, endpoint; T2 as-built hold **1.8 s**) |
| P2-D14 / P7-D07 | Kept |
| P9-D14 | Pandora superseded by SP-D09/SP-D16; **stable still on Pandora until promotion** |
| D7(a) | Unchanged (SP-D13) |
| P4-D28 | Still off; talk-over parked (SP-D10) |
| T1 interrupted-reply never re-spoken | Amended by Brian’s T3 resume decision (**replies only**) |

**S51F-D01/D02:** annotate that T4/KI-SP1-PRETOOL addressed the pre-tool *intent* without a pass (commentary-phase gap remains).

### 4. OPEN_QUESTIONS — proposals

| ID | Proposal | Evidence |
|----|----------|----------|
| S17 | **RESOLVED by T1** | Owner `safe_to_listen` / playback outcome; precise end of playback from owner (SOURCE: T1 progress, SP-D17) |
| S77 | **RESOLVED** (ordinary-reply echo / self-capture) | 0 self-admissions every smoke T1–T4; `lead_echo` never ≥ 2 (MEASURED: T2 20×0; T3 0×7+1×1 none≥2; T4 all 0) |
| S36 | **Annotated** — talk-over parked (SP-D10); barge still off (P4-D28) | SOURCE |
| S103 | **Annotated** — capture moved out of serve (owner); not claimed closed as crash class | SOURCE T2/T3 |
| S19, S1, S5 | **Unchanged** + one line saying so | S1/S5 live in DESIGN_DECISIONS, not OPEN_QUESTIONS — annotate there or add pointer lines |
| VD-2, VD-3, VD-5 | **Still pending** | A07 / build plan |

**New open questions (candidates):**
1. Cartesia voice withdrawal policy (SP-D09 UNRESOLVED).
2. Lifting D7(a) (SP-D13) — after exact end of speech proves itself.
3. Per-turn spoken/typed note (model cannot tell Voice from Text; T4 Text-mode (B) gap).

### 5. KNOWN_ISSUES — proposals

Claude’s recommendation: **none of the new speech rows is PR-D03 serious** (none blocks Phase 11). **Brian decides at this STOP.**

| id | title | area | severity | serious? | proposed | status/evidence |
|----|-------|------|----------|----------|----------|-----------------|
| KI-S51F-CLIP | Clipped opening words | voice/TTS | medium | no | **CLOSE** | Opening word kept 10/10 T2; kept T3/T4 (MEASURED) |
| KI-S51F-ECHO | Self-echo / premature listening | voice | medium | no | **CLOSE** | 0 self-admissions T1–T4; lead_echo never ≥2 (MEASURED) |
| KI-S51F-STOP | Stop on unprompted lines | voice | medium | no | **KEEP OPEN** | Stop silent/`partial` on **replies** T1–T3 (MEASURED). **Unprompted+Stop never exercised live** (T4 Part B §5 skipped). Gap stated. |
| KI-S51F-MIC | Mic button does not interrupt | voice | medium | no | **ANNOTATE** | Stays; mic button unchanged (SP-D14) |
| KI-S51-PA | PortAudio serve crash | voice/audio | high | yes | **ANNOTATE** | Serve no longer opens audio devices (owner); relevant, not claimed as crash fix; still watching |
| KI-SP1-PRETOOL | She doesn't speak before a lookup | voice | medium | no | **NEW** | Cause (b) commentary → not `message.delta` (PHASE6_DIAGNOSIS); options later; Brian decides |
| KI-SP1-VOICE-TEXT | Spoken vs typed turns not distinguishable | voice/text | low | no | **NEW** | Out-loud rules shape typed replies (T4 Phase 2/3; Apply (B), log gap) |
| KI-SP1-LOOKUP-READ | Longer lookup answers can sound like reading | voice | low | no | **NEW** | Brian T4 experience |
| KI-SP1-HOLD-LAT | Worst clean-hold latency 3.2 s (S3 excess) | voice | low | no | **NEW** | T2/T3 records |
| KI-SP1-OWNER-RESTART | Owner restart ~12 s to listening | voice | low | no | **NEW** | T3 smoke |
| KI-SP1-STOP-WAKE | After Stop, wake waits until reply text finishes | voice | low | no | **NEW** | Brian: "Keep today's Stop" (T2) |
| KI-SP1-TOOL-CARDS | Tool approvals open as cards on voice turns | voice/UX | low | no | **NEW** | T2/T3 oos |
| KI-SP1-HEY-IN-FOLLOWUP | "Hey Zola" during open follow-up stays in transcript | voice | low | no | **NEW** | Track record |
| KI-SP1-DEFAULT-DEV | Default-device change only fake-tested | voice | low | no | **NEW** | T3 unverified |
| KI-SP1-NOISE-PEAK | Noise peak ≥ 0.95 watch item | voice | low | no | **NEW** | T2 |
| KI-SP1-CLARIFY-QUEUE | Clarify question queues behind a long reply | voice | low | no | **NEW** | T2 |
| KI-SP1-CLARIFY-IN-REPLY | Hermes sometimes asks inside the reply instead of clarify | voice | low | no | **NEW** | T4 Part B clarify=`none` |
| KI-SP1-STABLE-WAKE-DOWN | Stable Hermes wake detector silently down 2026-11-18→23 | historic | low | no | **NEW** | Historic; superseded by owner at promotion |
| KI-PROC1-WT | Leftover worktree folders | ops | low | no | **ANNOTATE** | Add sp1-t1, sp1-t2, sp1-t4 (and prior) |

### 6. SCENARIO_LIBRARY — proposed new rows

IDs `SC-SP1-*`, area voice / conversation continuity, kind scripted-manual, last passed `sp1-t4` (or track that proved it). Each: title · steps · expected · guards against.

| id | title | expected (short) | guards |
|----|-------|------------------|--------|
| SC-SP1-NO-SELF | No self-admission on long paused replies | 0 self-admissions; lead_echo &lt; 2 | premature listening |
| SC-SP1-OPEN-WORD | Opening word kept | First word of immediate answer kept (≥9/10) | KI-S51F-CLIP |
| SC-SP1-MID-THOUGHT | Mid-thought pause not split | Single wake/turn; not two admissions | endpoint hold |
| SC-SP1-SAFE-FOLLOW | Follow-up only after `safe_to_listen` | No capture before owner release | listen-release |
| SC-SP1-OWNER-DOWN | Owner down fails closed; one notice | Single text notice; quick restart → no line | SP-D11 |
| SC-SP1-OWNER-RESUME | Owner restart mid-reply resumes reply | Continues deliberate reply (T3 Brian) | T3 resume |
| SC-SP1-WAKE | Hey Zola idle / paused / one breath | Wake works; false wakes controlled | SP-D12 |
| SC-SP1-SEND-APPROVAL | Spoken send approval from owner STT | Approval from owner path | send gate |
| SC-SP1-STOP-REPLY | Stop cuts a reply | `partial`/stop; silent cut | SP-D14 |
| SC-SP1-STOP-UNPROMPTED | Stop cuts unprompted line | **Conditional / not yet live-verified** | KI-S51F-STOP gap |
| SC-SP1-CARTESIA-FAIL | Cartesia unreachable fails closed | No fallback voice; text notice | SP-D16 |
| SC-SP1-NOISE-VS-WORD | Silent noise submits nothing; one-word answers submit | noise_dropped vs short answer | T2 noise |
| SC-SP1-MIC-LOSS | Mic loss and recovery | Recovers without stuck state | capture lifecycle |
| SC-SP1-TEXT-ACCEPTING | Text mode during Accepting settles at once | No ~30 s recover wait | T2 P4 fix |
| SC-SP1-CLARIFY-VOICE | Clarify aloud; answer by voice | Bound capture answers | P7/T2 |
| SC-SP1-CLARIFY-MOUSE | Clarify answered by mouse | Stops owner line; settles | T2 N3 |
| SC-SP1-CLIP-LAPTOP | First/last-word clipping on laptop speakers | **Conditional** (SP-D15 still open) | SP-D15 |

### 7. EXPERIENCE_LOG — proposed rows (verbatim)

| date | track | Brian (verbatim) |
|------|-------|------------------|
| 2026-11-30 | SP1-T0 | There were no clipped responses this time. *(Recorded as not attributable to T0.)* |
| 2026-11-30 | SP1-T1 | Julia is the new voice. She doesn't interrupt herself. She starts responding as soon as text appears. |
| 2026-12-02 | SP1-T2 | Hey Zola is more responsive. She does not hear herself. I can answer right away and she gets my first word. She waits for pauses, but there is a limit. She picks up on background noises as words if I'm not actively speaking. |
| 2026-12-02 | SP1-T2 (7b) | The coughs passed in the final run. None of my coughs were picked up. *(Noise filter: Claude’s instruction on Brian’s behalf; this is result-based confirmation — not a stated decision.)* |
| 2026-12-02 | SP1-T3 | Nothing felt different from the T2 build except the owner kill continued after recovery. I don't have a problem with that. |
| 2026-12-03 | SP1-T4 / release | She sounds like she is speaking to me. Some longer answers from lookups seem a little more like reading, but that is normal I guess. *(All four phase statements confirmed.)* |

### 8. ROADMAP — proposal

**SPEECH1 COMPLETE** table:

| Track | Merge | Tag |
|-------|-------|-----|
| SP1-T0 | `98a579d` | `sp1-t0` |
| SP1-T1 | `e7f0ed9` | `sp1-t1` |
| SP1-T2 | `d63b37d` | `sp1-t2` |
| SP1-T3 | `342206e` | `sp1-t3` |
| SP1-T4 | `61a904b` | `sp1-t4` |
| SP1-LORE | *(this track)* | `sp1-lore` + release `sp1-closed` |

**Promotion to stable: pending Brian’s approval** — link `SP1-T4_Progress.md` promotion checklist.  
**Next:** promotion → small KI-SP1-PRETOOL follow-up (Brian’s call) → Phase 11 (P11PRE) per SP-D08.

**Phase 11 readiness:** Speech track does not add new PR-D03 serious blockers (Claude). Existing **watching serious** rows KI-S51-PA / KI-S51-3B1FF / KI-S51-SQLITE still listed as Phase 11 blockers in ROADMAP unless Brian accepts dated resolve notes or changes flags. Report: **blocked by those watching serious KIs** (unless Brian clears them at this STOP); speech closeout itself is not the blocker.

### 9. A07 §11 — proposed as-built text (mark as-built, not vision)

Replace the 2026-10-29 table with a **2026-12-03** as-built table reflecting:

| Capability | State | Evidence | Decisions |
|------------|-------|----------|-----------|
| Speech owner = supervised local process; one audio authority (speak + listen) | live-tested | T0–T3 | SP-D04, SP-D11, SP-D12 |
| IPC client ↔ owner; Hermes never synthesizes (fail-closed TTS stub) | live-tested | T1–T4 | SP-D16, VD-1 |
| Local streaming STT (Zipformer + Parakeet); ambient never to cloud | live-tested | T2 | SP-D17, VD-4 |
| `safe_to_listen` sole listen-release; echo matcher + 2 s tail kept | live-tested | T1–T3 | SP-D17; P2-D14/P7-D07 kept |
| Resume deliberate reply after owner restart | live-tested | T3 | Brian resume decision |
| Voice = Cartesia Julia (dev); stable still Pandora until promotion | live-tested / pending promote | T1, T4 | SP-D09, SP-D16 |
| Talk-over off; D7(a) unchanged | live-tested | — | P4-D28, SP-D10, SP-D13 |
| Pre-tool spoken line | **not yet** (KI-SP1-PRETOOL) | T4 | firm SOUL + flush shipped; commentary gap |

**G-SCOPE note:** A07 is outside `lore/`. Change **only §11**, and **only if approved** at this STOP.

---

## Repo vs appendix disagreements

1. **Leftover worktrees:** prompt lists `sp1-t1` and `sp1-t4`; disk also has **`zola-windows-sp1-t2`**.  
2. **T0/T2 progress tables** still say some phases “in progress” though merges/tags exist (G-NO-DRIFT: do not edit closed progress docs; ROADMAP uses merge SHAs).  
3. **KI-S51F-STOP vs build plan:** plan says close if scenarios pass; **unprompted Stop never live-tested** → propose keep open (stricter than plan’s “if pass”).  
4. No other appendix/repo Brian-quote conflicts found in Phase 1 scan; character check at Phase 2 write.

---

## STOP — awaiting approval on items 1–9

Approve / amend: DESIGN_DECISIONS text & supersessions · OPEN_QUESTIONS · KNOWN_ISSUES (esp. serious flags & KI-S51F-STOP keep-open) · scenarios · experience rows · ROADMAP / Phase 11 readiness · whether to update A07 §11.

---

## Phase 1 approvals (Brian, recorded verbatim)

- DESIGN_DECISIONS: approved as proposed.
- OPEN_QUESTIONS: approved (RESOLVE S17/S77; annotate S36/S103; S19/S1/S5 unchanged; VD-2/3/5 pending; three new candidates).
- KNOWN_ISSUES: approved. CLOSE CLIP+ECHO; KEEP OPEN STOP; annotate MIC+WT; 14 new rows. Serious: **"None are serious (Recommended)"**.
- Scenarios (16), experience, ROADMAP: approved.
- A07 §11: YES (outside lore/, §11 only).
- S51 fold-in: **"Fold into this lore closeout (Recommended)"**. Decision 2026-12-02: **"I've decided to proceed with the closeout of the S51F. If it pops up again, we can re-open."** KI-S51-PA: **"Mitigated, not serious (Recommended)"**.

**FAST_LANE_LOG:** not used. S51 closes inside this full-lane track (SP1-LORE).

---

## S51 re-count (2026-12-03)

Watch start: `fix-s51m` 2026-11-16 07:43:37. Rule: unexpected serve `child_pid` end in `supervisor.log`, or faulthandler in `serve-stderr`.

**Live serve crashes: 0.**

Serve starts since watch (child_pid): 2026-11-16 07:43:38 (25956); 09:14:48 (28008); 11-30 07:35:32 (1620); 08:03:17 (19440); 08:33:14 (21140); 14:58:20 (28244); 12-01 08:27:19 (20828); 13:32:41 (9344); 12-02 09:51:17 (16896); 14:07:26 (29844); 14:48:22 (24412); 12-03 08:29:18 (20280).  
2026-11-23 22:29:17 stale×3 + restart `child_pid=unknown` — Windows update reboot (Brian verbatim); not a crash. Zola off until 2026-11-30 07:35.

`serve-stderr`: 4 Windows fatal blocks (pre-fix consolidator/SQLite stacks; Claude review 2026-11-30). **Post-watch fatal blocks: 0.**

`zola_memory` after watch: `on_session_end` 2026-12-01 ×4 lines (2 sessions), 2026-12-03 ×2; `shutdown` ×3; `store_closed ok=true trigger=session_end` ×3 — still **0** crashes. (Claude 2026-11-30 early-watch caveat of 0 session ends is superseded by this re-count for the later dates; do not say proven fixed.)

---

## Phase 2 — Write (STOP)

Applied approved content to: `DESIGN_DECISIONS.md`, `OPEN_QUESTIONS.md`, `KNOWN_ISSUES.md`, `SCENARIO_LIBRARY.md`, `EXPERIENCE_LOG.md`, `ROADMAP.md`, `A07_Voice_Listening_and_Speech.md` §11, this progress doc. Diff: `C:\Users\test\Dev\zola-spikes\prompts\SP1-LORE_Phase2.diff`.

---

## Phase 4 — Gate, commit, merge, tag

**Brian go-ahead:** "Proceed to commit and merge." (Phase 2 reviewed; no fixes.)

| Step | Result |
|------|--------|
| Commit | `4daf7ac` `docs(SP1-LORE): speech track lore closeout — SP-D01–SP-D19, VD-1, VD-4` |
| Tip gate (Zola closed) | **PASS exit 0** — client_checks 407, stable_scripts 54, dev_tools 16, zola_workspace 583, zola_memory 174, zola_tools 44, zola_phone 72, speech_owner 69, kotlin_unit 98, gate_self 34 |
| Merge | `4836e8b` `Merge branch 'sp1-lore'` |
| Merged gate (Zola closed) | **PASS exit 0** — same suite counts |
| Push | `origin/main` = `4836e8b` |
| Tags | annotated `sp1-lore`, `sp1-closed` → `4836e8b` |
| Live pull | pending |
| Stable restart | pending |
| Worktree | pending |

**S51:** closed (count 0); KI-S51-PA mitigated, not serious. **Phase 11 readiness:** clear.

## Phase 4 complete