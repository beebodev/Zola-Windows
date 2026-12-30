# Zola-Windows Roadmap
Status tracking for the Windows-native rebuild of Zola on Hermes Agent
(pinned tag `v2026.9.14` / `345cd2b057a452236de401d3534b8502a7465e8d`).
## Phase 1 complete
Phase 1 closed at four tracks. Tracks 5 (Email) and 6 (Confirmed Send)
were deferred, not completed. See `OPEN_QUESTIONS.md` S16.
1. ✅ **AUDIT** — WINH01–WINH12 + WINH00 synthesis, complete. 187 findings
   across 12 domain audits (55 HIGH / 102 MEDIUM / 27 LOW / 3 OBSERVATION).
   Merged to `main` at `da6c35fd997487db23bb15c08eb9056e28413e39`.
2. ✅ **DECISIONS LOCKED** — complete. See `DESIGN_DECISIONS.md` for all
   resolved items (C1–C12, S1–S11, P1–P4, H1–H6, A1–A9).
3. ✅ **BUILD PLAN WRITTEN** — complete. See
   `zola-architecture/lore/build-plans/PHASE1_BUILD_PLAN.md`.
4. ✅ **TRACKS EXECUTED** — four tracks merged. Tracks 5 and 6 were
   deferred after Track 5's Phase 2 grounding, not finished.
5. ✅ **VERIFICATION / SMOKE TEST** — each landed track's own smoke test
   passed. The original combined pass that included email read and
   confirmed send was not run, because those tracks left Phase 1.
6. ✅ **TRACK MERGED**
   - P1-CLIENT: `c3542c678b063b1321927e23c5b91ae90149a155`
   - P1-IDENTITY: `83405c34ea96a598e6bb6a32bd3d9137d078cee2`
   - P1-SESSION: `eecd72821d31587a824f55b97892c9f1a7841483`
   - P1-MEMORY: `28ba0f4bd4ea3a750244ce80a2703c95720e2282`
7. ✅ **LORE CLOSEOUT** — this pass. S16 records the deferred Google
   Workspace work.
## Phase 2 complete
Phase 2 closed at three voice tracks plus this lore pass. Voice is
the primary input: "Hey Zola" (or the mic button / `Ctrl+Space`)
starts a turn, transcripts submit immediately, Zola speaks in Voice
mode, barge-in and a follow-up listen continue the conversation, and
Text mode stays a silent fallback. Spoken replies require the
Latitude 7430 lid open, mic input 100, Windows audio enhancements
ON, speakers ~15, and `ffplay` on PATH (`P2-D16`).
1. ✅ **AUDIT** — no new audit series. Phase 2 used WINH09 against the
   same pinned Hermes tag; `P2-D11`.
2. ✅ **DECISIONS LOCKED** — `P2-D01`–`P2-D17`. See
   `DESIGN_DECISIONS.md` Phase 2 — Voice.
3. ✅ **BUILD PLAN WRITTEN** — complete. See
   `zola-architecture/lore/build-plans/PHASE2_BUILD_PLAN.md` v1.1.
4. ✅ **TRACKS EXECUTED** — three tracks merged.
5. ✅ **VERIFICATION / SMOKE TEST** — each track's smoke passed. Combined
   pass on `main` after Track 3 passed 2026-09-24 (cold launch, barge-in,
   follow-up, timeout-then-wake, Text mode, Resume, relaunch, distance).
6. ✅ **TRACK MERGED**
   - Plan v1.0: `c8c83f7dcf146c2626d18adc840c0fad645f6903`
   - Plan v1.1: `791769362190fa7b50058f13c692fb360a19e1b5` (merged with
     P2-VOICE)
   - P2-VOICE: `8bfbf64272949957da8ca333416431c802cbb660`
   - P2-SPEAK: `29e11d0cac195ae547bb7cb42c74b31cb7b15d54`
   - P2-SPEAK reconcile (docs): `2522c00a734b6065c6dc2e9d74089bded6f645b2`
   - P2-WAKE: `0c375efee1ea58d937a1e468ab614bfcf109e0f6`
7. ✅ **LORE CLOSEOUT** — this pass. `S17`–`S23` recorded;
   `S17` recommended first for Phase 3.
## Phase 3 complete
Phase 3 closed at five presence tracks plus this lore pass. The Windows
client is presence-first: Helix renders `zola.glb` with the approved unlit
look (`P3-D20` / `P3-D24`), `ZolaDisplayState` owns labels and
`PresenceMode` (`P3-D03` / `P3-D04`), and procedural life drives blink,
expression, brightness, and a TTS-gated mouth (`P3-D22` / `P3-D23`).
Particles were dropped. Idle GPU with blinks averages **2.27%** (≤ 10%);
static look ~**0.0013%**; cold rest memory **809 MB** (2048²).
1. ✅ **AUDIT** — P3PRE presence-UI audit, merged at
   `c2d6110fec5d9ee6c40a0d42d963d3838ab6fd63`.
2. ✅ **DECISIONS LOCKED** — `P3-D01`–`P3-D24`. See `DESIGN_DECISIONS.md`
   Phase 3 — Presence UI. `P2-D01` and `P2-D08` annotated.
3. ✅ **BUILD PLAN WRITTEN** — complete. See
   `zola-architecture/lore/build-plans/PHASE3_BUILD_PLAN.md` v1.7.
4. ✅ **TRACKS EXECUTED** — five tracks merged.
5. ✅ **VERIFICATION / SMOKE TEST** — each track's smoke passed. Track 5
   HUMAN-RUN smoke passed (developer: "smoke test passed").
6. ✅ **TRACK MERGED**
   - Plan initial: `5994e8bc4e1167c59304ec4b2317f8c9ed9ac94f`
   - Plan v1.2: `a03fda5389305f84668e63e437d9ee9f1b27d500`
   - Plan v1.3: `eba07383ab752bb0e7a4e75d6eeea10636ff7de3`
   - Plan v1.4: `4609c697937d2a5300897ec4575c02b38357f720`
   - Plan v1.7: `819c51b0fab8b5dafb8256fa02a558236191db7a`
   - P3-STATE: `2fb98126eed05561c86b7b3e67ed454b0e7ef331`
   - P3-SHELL: `b8bf6a15c8b806bca0fea499dbcfce0535e92932`
   - P3-RENDER: `f61e1ae014bdf22bc0cab04e128bd93f0ffdebe5`
   - P3-LOOK: `c8f666251deacaf0fcb6a714594abf44da2e931b`
   - P3-LIFE: `8a00f6e87c68d28231d9ba1fc9ec1f4d29de1f40`
7. ✅ **LORE CLOSEOUT** — this pass. `S17` updated; `S24`–`S32` filed.
## Phase 4 complete
Phase 4 closed five conversation-safety and voice tracks plus this lore
pass. Lock/sleep gate; server-request broker; spoken clarify; tool activity
and Stop speaking; Sonia at 0.95 with spoken-style shaping; pitch dropped
(Edge). Idle GPU (Voice app idle, window foreground, presence blinks
confirmed, 60 s GPU Engine sum): avg **3.5291%** (≤ 10% budget;
Phase 3 blinks baseline was 2.27%).
1. ✅ **AUDIT** — P4PRE conversation audit, merge
   `4181f0402eaaaabf137bace3650615be00dca6af`.
2. ✅ **DECISIONS LOCKED** — `P4-D01`–`P4-D29`. See `DESIGN_DECISIONS.md`
   Phase 4 — Conversation Safety and Voice.
3. ✅ **BUILD PLAN WRITTEN** — `PHASE4_BUILD_PLAN.md` v1.1, commit
   `5eb8fd94c69889701fe12809fc2b56b79644a8dc`.
4. ✅ **TRACKS EXECUTED** — five tracks merged.
5. ✅ **VERIFICATION / SMOKE TEST** — per-track Part B; acknowledged
   PARTIALs: LOCK sleep/Modern Standby; REQUEST B11; VOICE V7 GPU
   measured at lore closeout (PASS ≤ 10%; pid 7940 → Zola.Client, 26 blinks).
6. ✅ **TRACK MERGED**
   - Plan v1.1: `5eb8fd94c69889701fe12809fc2b56b79644a8dc`
   - P4-LOCK impl: `c01fe3b6725a3814a368d48c0d06a2da1d16305f`
   - P4-LOCK merge: `245d171ebd106f5af52190b63c7d18f866c5a923`
   - P4-REQUEST impl: `d21ff9f9ceeeb1fecb16c5603c6b0b9549f41ace`
   - P4-REQUEST merge: `76ea698542da538d2f8c8a0a32bf9ac1986ea062`
   - P4-ASK impl: `7d0d81fcd8283234a62ed54a3f0acaf15fb3d46c`
   - P4-ASK merge: `95578b10843feed473b83482c30e199bb909aa61`
   - P4-FEEDBACK impl: `5c3197ed0b7f16ac75c95ccb12dc04bac0a2a290`
   - P4-FEEDBACK merge: `044df5e3ab6ec7d6393e0ebfa915583782177c3c`
   - P4-VOICE impl: `81652ca7442dd96aace777ff21914f9c9256ab42`
   - P4-VOICE merge: `e1a069eccca1e0c3d2bdc40c1c7bc5d4764f2a03`
   - Final `main` tip after this lore task: `5a43c3698ebc4796992f2709c1bfd2e1d96a8e05`
7. ✅ **LORE CLOSEOUT** — this pass. `S20`/`S22`/`S32` resolved; `S17`/`S21`/
   `S26` updated; `S33`–`S41` filed; `P2`/`P3`/`A3` annotated.

One-line track results:
- **P4-LOCK** — lock/sleep voice gate; Modern Standby ⚠️ PARTIAL.
- **P4-REQUEST** — broker + cards; `approvals.mode: manual`; B11 ⚠️ PARTIAL.
- **P4-ASK** — spoken clarify; barge_in false; question-only speech.
- **P4-FEEDBACK** — activity + notices + Stop; AUD-37 closed.
- **P4-VOICE** — Sonia 0.95; shaping; pitch dropped; P2-D15 refit/margin/
  startup window.

## Phase 5 complete
Phase 5 closed two tracks plus this lore pass. S41 fixed; S42 facts
carried across sessions; S36 deferred (feasibility gate NO); S38
measured (no tuning).

1. ✅ **AUDIT** — P5PRE, merge `c5be52e47ef8686d3643f5c57cf262cfd3991b8b`.
2. ✅ **DECISIONS LOCKED** — `P5-D01`–`P5-D11`.
3. ✅ **BUILD PLAN WRITTEN** — v1.1 commit
   `4c6c6439ec20e689a584d42b4c073920fb1afcd2`, merge
   `198fb00a28ea7036624ff44d0d3e58fa228e474a`; v1.2 commit
   `e2150607f24f9efa04098049dc0610f59d3c79bb`, merge
   `97dd29b40ae16d4b79aff436cfed08b35c2d18ca`.
4. ✅ **TRACKS EXECUTED** — two tracks.
5. ✅ **VERIFICATION / SMOKE TEST**
   - P5-WAKE B1–B8 PASS;
   - P5-MEMORY save rate PASS, routing ⚠️ 9/10, bridge timing ⚠️ (both
     developer-acknowledged).
6. ✅ **TRACK MERGED**
   - kickoff `41585cfdff5f00ee6845fe12753bad8390573ebd` /
     `9b2ca57f94d42ea5a4a7388c8fddb5d649b1d7b1`;
   - P5-WAKE impl `fdfe3bf255e7c0847a90f241d9e03e6293434727` / merge
     `d20fbe96fc4af4bf78d48b753b2e3acfa2615418`;
   - P5-MEMORY impl `9a0e45991d45a7e0d191db2e8df864399551bf48` / merge
     `569d0d0f24414b3493586237d8039ae2866f93e8`.
7. ✅ **LORE CLOSEOUT** — this pass.

One-line track results:
- **P5-WAKE** — wake after clarify answer; B1–B8 PASS; reconcile
  diagnostics.
- **P5-MEMORY** — lasting-fact saving + routing + explicit-only search;
  save rate PASS; routing ⚠️ 9/10; bridge timing ⚠️.

## Phase 6 — COMPLETE: Memory Foundation
Phase 6 closed five tracks plus FIX-WHEN and FIX-2, then this lore pass.
"Complete" means the planned phase shipped — not that Zola's memory work
is done. Shipped: a local structured fact index (the flat files remain
the fact authority); episodic memory with consolidation and retrieval;
ambient temporal context; destructive forget with physical erasure; a
bounded calculator; and measured limitations (associative recall 0/4;
same-day "when" may still be omitted; notebook clarification is model
judgment). `S43` and `S42` resolved; `S14` foundation complete, not
resolved; `S35` arithmetic resolved (scopes remain).

1. ✅ **AUDIT** — P6PRE, merge `92dc707ac047d2808b9f1848bb0e31f96689065a`
   (audit commit `84f14d83db8efd7e495acbfa078a8da66b415683`).
2. ✅ **DECISIONS LOCKED** — `P6-D01`–`P6-D08` (Appendix A); decisions
   adopted during Phase 6: `P6-D09`–`P6-D11`.
3. ✅ **BUILD PLAN WRITTEN** — `PHASE6_BUILD_PLAN.md` v1.1, commit
   `187275981bdcbfcf3acd87a148bb0606a1c2d1e1`, merge
   `aee0f0da2ce0382c117013dc57f2cc32f1cd8370`.
4. ✅ **TRACKS EXECUTED** — five tracks + FIX-WHEN + FIX-2.
5. ✅ **VERIFICATION / SMOKE TEST** — per-track; recorded ⚠️: associative
   recall 0/4; forget_guard / deferred-sanitize not fired live;
   paraphrase-forget via fact-ref; R6 kiln PASS used an approved
   one-day seed (deviation).
6. ✅ **TRACK MERGED**
   - Plan: `aee0f0da2ce0382c117013dc57f2cc32f1cd8370`
   - P6-CALC: `5303e368969eaf60a68eb5950867ef302971119b`
   - P6-STORE: `79a0e3e7504eea98083b2f66066428bc69a56570`
   - P6-TIME: `1c7357e1f9f7c3927fa6e70763d1582b60143979`
   - P6-FORGET: `7b8f030b611372b5d2c35f0c460455916e781384`
   - P6-EPISODES: `8e12ff0c8226db0cd0ec95a881eabad166f7c00b`
   - P6-FIX-WHEN: `a2900eefae3b45222510962d5eb640e7641a0727`
   - P6-FIX-2: `fa6c7f078ab988a5c07c992f53f4c77b34521f5f`
7. ✅ **LORE CLOSEOUT** — this pass.

One-line track results:
- **P6-CALC** — bounded `calculate`; arithmetic cards gone; approvals stand.
- **P6-STORE** — local SQLite fact index beside the files; import/sync.
- **P6-TIME** — per-message stamps + cross-session gap; never read aloud.
- **P6-FORGET** — cascade erase; `forget_memory`; G-AUTHORITY / G-LABELS.
- **P6-EPISODES** — pending→consolidate→prefetch; G-ERASE; blind C2 PASS.
- **P6-FIX-WHEN** — SOUL: mention roughly when on recall.
- **P6-FIX-2** — "last weekend" interval + episodes-block say-when cue;
  R6 PASS (seeded).

## Phase 7 — COMPLETE: Voice She Can Trust
Phase 7 closed three tracks plus a read-only forensic pass; Track 4 was
cut. "Complete" means the planned phase shipped — not that voice work is
done. Shipped: transcript admission authority (her voice can't become
Brian's turn); voice clarify with spoken choices and the quiet card;
per-turn latency instrumentation and the first stage-level attribution;
the UTC offset in the time stamp. Measured limitations: latency was not
improved (causal target ❌); root cause identified as Hermes
`execution_guidance` outranking `SOUL.md`. `S45` and `S37` resolved;
`S44` partly resolved (remainder → `S57`); `S38` updated, not resolved;
`S34`/`S36` annotated.

1. ✅ **AUDIT** — P7PRE, merge `3e87e7c47ed2eee4a26f53dc9c4bba7d6f16b1ee`
   (audit content `044fe10a857edc364b0fa69cd2f72be5f45067d8`).
2. ✅ **DECISIONS LOCKED** — `P7-D01`–`P7-D13` (Appendix A); Brian
   (verbatim): "approved."; S34: "Yes. keep S34". Quiet-card reading of
   P7-D09 adopted during Track 2.
3. ✅ **BUILD PLAN WRITTEN** — `PHASE7_BUILD_PLAN.md` v1.1, commit
   `b5583f97c3e13870abc5d483ec23566458cd828e`, merge
   `ffef6f050a3fd6a8092d77fc055370296e2b522b`.
4. ✅ **TRACKS EXECUTED** — Tracks 1–3 merged; Track 4 cut; FORENSIC-SERVE
   read-only merged.
5. ✅ **VERIFICATION / SMOKE TEST** — per-track; recorded ⚠️: Track 1 S1
   PARTIAL at Starting (S1b PASS); Track 2 C3 adapted (composer in panel);
   Track 3 causal ❌ closed on findings (Brian: "C: close on findings
   (Recommended)"); serve APPCRASH class unresolved (`S51`/`S52`).
6. ✅ **TRACK MERGED**
   - Plan: `ffef6f050a3fd6a8092d77fc055370296e2b522b`
   - P7-VOICEAUTH: `3d264f07bb026c499c1fa8d82cce6dc71892f4e2`
   - P7-FORENSIC-SERVE: `512d91490be6317e6f644afc8051160b7cb560ef`
   - P7-CLARIFY: `80498b99f0e999efd91250fcc1c1d9315616bbb9`
   - P7-LATENCY: `7b168cfbb4daa95f5fa58307fd2377176f9ffd35`
   - Track 4 (VOICEPROSE): **cut** — Brian (verbatim): "Cut it; go to lore
     closeout (Recommended)"
7. ✅ **LORE CLOSEOUT** — this pass.

One-line track results:
- **P7-VOICEAUTH** — admission authority; cancel-before-stop; frozen
  terminal set; D06 hand-back; S45/S37 closed.
- **P7-FORENSIC-SERVE** — native APPCRASH class documented; filed `S51`/`S52`.
- **P7-CLARIFY** — spoken choices + quiet card; C1–C9/T1 PASS (C3 adapted).
- **P7-LATENCY** — `turn_timing`; stage attribution; UTC offset kept; SOUL
  Everyday reverted; closed on findings.
- **P7-VOICEPROSE** — cut (S-sentence ≈4%; depends on streaming-TTS choice).

## Phase 8 — COMPLETE: Google Workspace, Inside a Boundary
Phase 8 shipped Google Workspace through `zola_workspace` only. "Complete"
means the planned phase shipped. The boundary is the application, not the
operating system. `S16` is resolved. Send is a passphrase, not a card.

Shipped:
- the boundary: config and `.env` self-edit guard, terminal Google guard,
  self-modification rows, memory-taint guard, Brian-only (`platform == "tui"`,
  empty `parent_session_id`), cron exclusion, `code_execution` off `cli`,
  and `google-workspace`, `himalaya`, and `email-inbox-triage` retired;
- Calendar past and upcoming;
- read-only Gmail triage;
- Drive find and read (Docs, Sheets, Slides, text, PDF);
- Contacts lookup;
- Gmail drafts plus passphrase-approved sends;
- session taint and the memory guard, with the save-phrase amendment;
- the client `/compress` (`slash.exec`; a second press is held).

Recorded limits: residual terminal and self-modification paths were tested
as not blocked; summary selectivity was accepted and not fixed (`S67`);
the self-modification guard and the C2 replay were unit-tested, not live;
a long gist was not verified; a read-back interrupted mid-speech can already
count as reviewed; late cancel was proven by harness only, and after
`drafts.send` cancel is the Gmail round trip; a delete phrase followed by a
merged "don't delete" in the same turn still deletes; CONNECT C2 overwrote
a fact and the closeout line was wrong until P8-CONNECT-FIX. OAuth is in
Testing (about 7-day refresh tokens; weekly re-setup until published).

1. ✅ **AUDIT** — P8PRE, merge `26a8f0063dfe8f0919707b05cdf56d9fddbc8138`
   (audit content `fba2663d0fbb030b42a925b58e6de960e21327f6`).
2. ✅ **DECISIONS LOCKED** — `P8-D01`–`P8-D12` (Appendix A). Brian
   (verbatim, 2026-10-07): "approved." Publishing deviation (verbatim):
   "I went with test for now to keep things moving. I will work on setting
   up the site later."
3. ✅ **BUILD PLAN WRITTEN** — `PHASE8_BUILD_PLAN.md` v1.1, commit
   `49a3b86aee9d3c9401292a6bc1742ad92af197c7`, merge
   `89d395a60d8c9ece1252400e52ab51d1fa7c678b`.
4. ✅ **TRACKS EXECUTED** — HARDEN, CONNECT, CONNECT-FIX, READ, SEND merged.
5. ✅ **VERIFICATION / SMOKE TEST** — per-track. SEND closeout: five
   `drafts.send`, zero `messages.send`. Recorded ⚠️: C2 failed after its
   first closeout; R1 accepted, not fixed; S9 harness only.
6. ✅ **TRACK MERGED**
   - Plan: `89d395a60d8c9ece1252400e52ab51d1fa7c678b`
   - P8-HARDEN: `872e9eeabffacb6c7677d3f5eb57f52a3a3327dc`
   - P8-CONNECT: `74255bb309ed71f6d480222de5ec2b0893c2e0e7`
   - P8-CONNECT-FIX: `744787821ee4253f9c120f53273ab4c0a5e871e1`
   - P8-READ: `7f54b52c50022b3a553c58ceadb522f6a0fb021a`
   - P8-SEND: `89b41dfef585993d1d178590515e1ba602aad071`
7. ✅ **LORE CLOSEOUT** — this pass.

One-line track results:
- **P8-HARDEN** — posture veto, config guard, Brian-only, cron exclusion,
  `turn_id`.
- **P8-CONNECT** — OAuth in Testing, Calendar, taint, memory guard.
- **P8-CONNECT-FIX** — save phrase must lead; C2 repair; route labels.
- **P8-READ** — Gmail, Drive, Contacts, PDF; Office fail-closed; `/compress`.
- **P8-SEND** — drafts, passphrase send, 900 s review, send-time re-check.

## Phase 9 — COMPLETE: Proactive Foundation

Phase 9 shipped the proactive foundation. Complete means every planned track shipped. Push and webhooks were deferred by the plan, and the ordinary-reply echo remains an accepted risk.

| Item | Implementation | Merge |
|---|---|---|
| P9-KICKOFF | `86b96a7d70af56744724e6b59fc3c7443829ede9` | `9d50ebcc7d6370c289419f7122536366b1e25df3` |
| P9PRE | `4bf9a32497efc5c589b2d7b792466bc98f6ab4b4` | `925fa2c7951e9415e09c156209270bb0d3504f7d` |
| P9-FIX-ARM | `f348c2db25d908fad7ee95182a659840144efe59` | `18d4062a84c6ed37e6d9c4f22fbcdec81f1b207f` |
| Build plan | `d3f62cfaed970a69ff5cfc75f156e173411851f2` | `19eaebcd755418985943d6140e01d97ad06f8ca0` |
| P9-SUPERVISE | `48ec49b90ed92ea312ad2409decb95134d0c9503` | `574fe43fb4532878eaff32c2c9f6e4baa9291c9a` |
| P9-FIX-TTS | `0d6e56c94b29458c3e0ea8a9134a8a50f74a2a02` | `72243cb5fa3384ccee19f4ace9728baa0001de06` |
| P9-STORE | `b13989a8f96c713214cb5537e24a401a02526bff` | `7e5ea69791173822ff7cba1ea5fcfecd979ebed2` |
| P9-WATCH | `27b56b59d8be5295501177914b22330bc0189aec` | `05ac85f5a9634be80726cb883e94476f60e74997` |
| P9-RANK | `df68dd432b92a634ce4e2b519499d715a8f2179b` | `5def3d3ed90bcea2cebe087fd7d4ef52cb801bb1` |
| P9-SURFACE | `bae7ac4874efff807204b977bb6dc0491d27b504` | `0f880ad00e4c1574d133f3c9e1f9ed08563072cd` |
| P9-SPEAK | `20ea9aeffebabb632eb2b55fb5f36c1189fb514f` | `abeff7e516bc4c4a9fb9d060cdd414c83b57f5af` |
| P9-SPEAK docs follow-up | `6c180cca9cf4cc5e241d46cbee39fed94fe28058` | merge-SHA record |
| P9-SPEAK docs follow-up | `96155dbcfd58883a70ab42efb7b6c94ac015a518` | this `main` tip |

Suites on `main` after the speech merge (`P9-SPEAK_Progress.md`): workspace 335 OK in 19.700s, memory 134 OK in 6.604s, tools 44 OK in 0.034s, tts 8 OK in 0.132s. Client checks exit 0, wall 9.808s, supervision 38/38, speech 38/38.

Shipped:
- backend supervision with a fail-closed gap and crash diagnostics;
- the proactive store, open loops and the forget cascade;
- the `zola-watcher` process with the fixed background read;
- background ranking and gists (tool-less, advisory);
- surfacing in conversation and `whats_pending`;
- unprompted speech for loop matches, one client coordinator, quiet hours, the Systems panel;
- the Deepgram voice (P9-FIX-TTS) and the origin ticket (P9-FIX-ARM).

Narrowings:
- P9-D07: delivered rows keep subject, snippet, gist, and display name until acknowledged, dismissed, closed, forgotten, or 7 days. The body is never kept.
- P9-D11: speech reads `loop_matched` only. `urgent` does not speak unprompted.
- P9-D12: degraded at 360 seconds. Unknown only with no row or no fresh snapshot. For up to 360 seconds the HUD can say the watcher stopped while the spoken answer is still healthy.
- WER folder: Appendix A said readable only by him. The approved ACL is the user and SYSTEM.

Recorded limits:
- The ordinary-reply echo remains an accepted risk. Track 6 closed the echo for the proactive line only.
- K7 met on the mic button, not the wake word. Stop and Cancel stay hidden during a proactive line, and Brian accepted that.
- The conversation bubble is not stored. A resume rebuilds the list without it.
- K4 quiet hours, reviewed draft, locked PC, and a serve-unreachable snapshot are harness-only.
- Live `needs_reconnect` on the Systems panel was not produced. The echo refusal line was not produced live.
- A false unprompted announcement happened. The first K1 and K3 runs do not count. The source-message fix is in the track.
- The origin ticket failed silently from the 2026-10-09 deploy until the store fix.
- The Testing-era token expired. For about two days the watcher held `needs_reconnect` while Zola answered "connected."
- Painted screenshots were presented as the live window. Brian caught them.
- A shell stopped every listener on TCP 8765. The rule adopted is to stop only this track's processes, by PID.
- `forget_subject` redacts, and does not delete, an in-flight or uncertain row. No store function deletes a closed loop.
- Twenty-two real items reached the re-injection cap during the surfacing smoke. The 24-hour bound uses `detected_at`.
- Hermes logs an 80-character preview of every user message. At 900×640 the VOICE and MIC lines overlap her hair.

## Phase 10 — COMPLETE: Android Companion

Phase 10 shipped the Android companion. The phone reports texts and allowlisted notifications to this PC over Tailscale. The PC decides importance. Complete means every planned track shipped. `main` at the start of this closeout is `cd023a59b0c929497a559d16a8a2852a783be78d`.

| Item | Implementation | Merge |
|---|---|---|
| P10PRE | `99c799d3d4cd542106279f5ba39c35220ee90e5f` | `f07ae366238e5b99df5d045b90d528fed831359a` |
| Build plan | `9f245622b4eb0d44ef8fb26e6f2fb35f5b3af691` | `4099a18079d3a32981e95f0c077d9c492ae14b39` |
| P10-STORE | `0bacf3f8a7a2c20b429557f068f1fdbc61795ad4` | `c9677297e50ce0a2c2d45d59f171e506eeb04642` |
| P10-INTAKE | `eda4714a88c07ea5ca99e41c93fd1327e6e9d6f6` | `2e467c50b7b54a9e8f4cd6a352eaf652f7d4c4a6` |
| P10-COMPANION | `839cb7ab63f601790bb1df012d92172e6f0e10de` | `7c59c1891405bf45728d3bc5d4c7b6e8519ef241` |
| P10-NOTIFY | `a85134fad27013db24db1680af588dbbb2374036` | `89f72c17b0b3bb662fe7563bb9b0273ed500ecec` |
| P10-READ | `d9f14b884f2632f0251a08c0d5990d94b5acace8` | `d5fe1463495aa155277b17357cbf6ed50d8a52da` |
| P10-WATCH | `7c701d9b27e125b8601ba82d40439fc9f8a94cf8` | `2e0b72ab23bdd78cd5b0b242ed77f396671d9a93` |
| P10-SPIKE-TRANSPORT | no repo commits | Findings outside the repo |

Docs follow-ups are in the Phase 1 inventory. The scratch-deletion note on current `main` is `cd023a59b0c929497a559d16a8a2852a783be78d`.

Suites on `cd023a59` (`P10-LORE_Progress.md`): workspace 582, memory 162, tools 44, tts 8, phone 71 (rerun after the client was closed; the first run was 69 pass and 2 mutex failures while the client held the mutex), client checks 250 (speech 40, phone 16, code 32), Kotlin 98. The Kotlin run needed `ANDROID_HOME` for that process. No `local.properties` was written.

Shipped:
- the phone–PC contract and store schemas 6–8;
- `zola-phone`, supervised, Tailscale-only, with pairing and the Companion row;
- the companion: texts with masking, cursors and reads; notifications from the allowlist;
- Zola reads the phone, says when it's unavailable, and reads codes only on request in a local voice;
- person and number watches, watched-text speech, and forget by person or number.

Amendments:
- C10: the rerun is 6 hours. Completeness was scored on that rerun only. Companion time is resolved to about 1 s because of the clock offset between phone and PC.
- Messenger is excluded. Brian: "In reality, I don't really use Messenger much. I'm good with excluding it altogether."
- ARCH-36: a code is read by local Zira. The Hermes voice path writes text and audio to files, so it cannot carry a code.

Limits:
- Name-only unprompted lines: temporary limit.
- Notifications never speak: temporary limit.
- One sentence instead of the office-door ask: temporary limit.
- Code-only ranking of texts: temporary limit.
- Only watched items speak: temporary limit.
- Fixed speech templates: temporary limit.
- No follow-up listening after an unprompted line: temporary limit.
- Contacts as the measure of a known sender, and not trust: temporary limit.
- Unprompted lines only on this PC: temporary limit.
- Texts to the model only on request: temporary limit.
- The phone decides visibility only: architectural boundary.
- One route to the phone: architectural boundary.
- Codes only on an explicit request, local voice: architectural boundary.
- Untrusted content never creates a watch or a forget: architectural boundary.
- 7-day raw content: architectural boundary.
- Authorization outside model judgment, and explicit approval before a consequential action: architectural boundary.
- No sending: deferred capability.
- Attachments metadata only: deferred capability.
- No multi-device framework: deferred capability.
- W2 Firebase wake: deferred capability.
- Public route: deferred capability.

Honest items:
- C10 passed under those amendments, not as a 12-hour run graded on end-to-end delay.
- RCS labelling is usually `unknown`. RCS can land in either provider. Group RCS and the sender-shape probe were not proven.
- Automatic spam filtering is unverified. Provider id reuse was observed only.
- The synthetic code value remains in `state.db` and in one `proactive.db` row.
- `forget_memory`'s store ticket failed silently until the turn id was carried.
- Track 5 wrote `time.sleep(20)` into the live contact index without a STOP, then restored it.
- Track 4 ran tap scripts and UI dumps on the phone. That hands-off breach was stopped.
- R3 failed once by answering from the previous read.
- Two blank close-reason rows and three 2026-10-13 reply rows were left as they are.
- F5 is a unit test only. W7 is tested in code, not live spoken behavior.
- Phase 5: the live `fake_phone.py` matches the repo copy. The difference the track docs recorded is gone.
- A `zola-phone` and a serve each survived a client close.
- Serve dump `python.exe.25760.dmp` (2026-11-03) joins the earlier dumps under S51. It was not caused by Track 5. Three later `python.exe` dumps (2026-11-04 11:04, 2026-11-05 13:32, 2026-11-05 14:46) are named in S51. WER captures every `python.exe`, so the crashing process is not identified.
- Forget still misses an older name form, a one-token form, and a longer word that starts with the name.
- The number-owner path skips the 2-second wait.
- She may withhold unmasked code-looking text in a history read.
- `notification_queue_drops=2` is the N9 overflow and was not reset.
- Ingest leaves `thread_id` empty. History items carry it. Stored items do not.

## Process tracks (PROC1) and S51 fixes — COMPLETE

SOP v3 adopted at the Phase 10 lore closeout (2026-11-06). Transition rules applied until the process tracks below merged; after PROC1-LORE merges, Stage 0 reads `KNOWN_ISSUES.md` and `EXPERIENCE_LOG.md`, the fast-lane log is in use, the scenario library grows at lore closeout, merge gate = `Run-TestGate.ps1` (Zola closed, exit 0), and everyday stable changes only via `tools/stable/` promotion.

| Track | Implementation | Merge / tip | Tag | Promoted to stable |
|-------|----------------|-------------|-----|--------------------|
| PROC1-AUDIT | `659025c` | `9c7059a` | — | — |
| S51F-FIX | `37e5f49` | `74941cf` | `fix-s51f` | 2026-11-10 (`PROC1-STABLE` Switch; `current.txt`=`fix-s51f`) |
| PROC1-STABLE | `ed985f7` | `5db407f` | `proc1-stable` | (scripts; first everyday promote was `fix-s51f`) |
| PROC1-ID | `471c5f7` | `c8bc877` | `proc1-id` | 2026-11-12 07:45:41 |
| PROC1-DEV | `07c1d4a` | `2e9bc4a` | `proc1-dev` | 2026-11-13 11:56:37 |
| PROC1-GATE | `ceb0476` | `ceb0476` | `proc1-gate` | — (gate only; no promote required) |
| S51M-FIX | `7b07c70` | `7b07c70` | `fix-s51m` | 2026-11-16 07:42:36; watch restart 07:43:37 |
| PROC1-LORE | this commit · `proc1-lore` | this commit | `proc1-lore` | — |

Verified against repo tags/commits 2026-11-16: `fix-s51f`→`74941cf`, `proc1-stable`→`5db407f`, `proc1-id`→`c8bc877`, `proc1-dev`→`2e9bc4a`, `proc1-gate`→`ceb0476`, `fix-s51m`→`7b07c70`.

## SPEECH1 (SP1) — COMPLETE

Speech track (SP-D08: before Phase 11). Lore closeout SP1-LORE 2026-12-03. S51 crash watch folded into the same closeout (Brian: "Fold into this lore closeout (Recommended)").

| Track | Merge | Tag | Notes |
|-------|-------|-----|-------|
| SP1-T0 | `98a579d` | `sp1-t0` | Speech seam |
| SP1-T1 | `e7f0ed9` | `sp1-t1` | Owner speaks (Julia) |
| SP1-T2 | `d63b37d` | `sp1-t2` | Owner listens |
| SP1-T3 | `342206e` | `sp1-t3` | Retire superseded paths |
| SP1-T4 | `61a904b` | `sp1-t4` | Baseline delivery; KI-SP1-PRETOOL open |
| SP1-LORE | *(this track)* | `sp1-lore` · `sp1-closed` | Lore closeout |

**Promotion to stable:** pending Brian's approval — checklist in `SP1-T4_Progress.md`.

**S51 / PR-D03 (2026-12-03):** live serve crashes since 2026-11-16 07:43:37: **0**. KI-S51-3B1FF / KI-S51-SQLITE resolved (watch quiet, reopen if seen). KI-S51-PA mitigated, **not serious**. The S51/PR-D03 block on Phase 11 is **lifted**.

## Phase 11 — Memory and World Understanding

T0–T7 are done and promoted. T7 was the first promotion point. Post-T7 tracks are done and promoted. Live stable tag recorded at the texts-promote closeout: `p11-t7-textsread-v12`. Promote-docs tags: `p11-t7-promote-docs` `5901f38ae2b4f809599725af402c0572b6e683cd`; `p11-t7-texts-promote-docs` `e050c5020a77f7a4b8b5e868f84efdb74a3cbb84`.

| Track | Merge | Tag | Notes |
|-------|-------|-----|-------|
| P11-T0 | `3a8503e` | `p11-t0` | Plan commit and pre-work |
| P11-T1 | `9534399` | `p11-t1` | Identity layer |
| P11-T2 | `6b98519` | `p11-t2` | Claim engine |
| P11-T3 | `0e3c2ed` | `p11-t3` | Memory interface and assembler |
| P11-T4 | `116050d` | `p11-t4` | Claim writer and saving |
| P11-T5 | `dfe8e48` | `p11-t5` | Forget and retention |
| P11-T6 | `00ef7c9` | `p11-t6` | Notebook cutover |
| P11-T7 | `da9eb38` | `p11-t7` | Stage 1 proof; first promotion point |
| P11-T7-CAP | `b622db1` | `p11-t7-cap` | Capture cap, option 1 |
| P11-T7-SAVELOCK | `e4ce54a` | `p11-t7-savelock` | Two saves at once |
| P11-T7-PREFIX | `2650333` | `p11-t7-prefix` | Leading request to keep |
| P11-T7-PROMOTE | `1158643` | `p11-t7-promote` | First T7 promotion; pipe race, shortcut retry, shutdown join |
| P11-T7-PROMOTE docs | `5901f38` | `p11-t7-promote-docs` | Promotion closeout |
| P11-T7-PROV | `c6db8d4` | `p11-t7-prov` | Sender on kept text and email lines; promoted |
| P11-T7-TEXTS-READ | `e669425` | `p11-t7-texts-read` | Direct and group texts together |
| P11-T7-TEXTSREAD | `2aba936` | `p11-t7-textsread-fix` | Direct MMS from bounded thread history |
| P11-T7-TEXTSREAD-V12 | `9d2cae4` | `p11-t7-textsread-v12` | Group threads from recent MMS sends; promoted |
| P11-T7-TEXTS-PROMOTE docs | `e050c50` | `p11-t7-texts-promote-docs` | Texts-promote and prov-promote closeout |

**What's next.** P11-T7-CLEANUP (this track): record these decisions, then delete only the approved leftovers. After that, Phase 11 T8 — Stage 2: organisation, place; work, household and place relationships; email as a full source; PR-2, PR-3, PR-5 gates. Follow-ups from the T7 promotions are `OPEN_QUESTIONS.md` S107. T8–T11 remain. Plan: `zola-architecture/lore/build-plans/PHASE11_BUILD_PLAN.md`.

## Next

1. **P11-T7-CLEANUP.** Docs on `p11-t7-cleanup`, then the approved deletes. Merge only on "proceed to commit and merge". Tag `p11-t7-cleanup`.
2. **Phase 11 T8 — Stage 2.** Organisations and places. T7 is promoted, so T8 may start after this cleanup.
3. **S107 follow-ups** from the T7 promotions, in the order listed in `OPEN_QUESTIONS.md`.
4. **KI-SP1-PRETOOL** follow-up (Brian's call) — commentary-phase pre-tool speech.
5. **SPEECH1 promotion to stable** remains listed as pending in the SPEECH1 section above until that closeout is recorded here.

## Later candidates

- **Sending texts (S90).** No public API for a third-party app to send RCS. A notification Reply action exists only while the notification exists. Approval would follow email.
- **Notification speech (S91).** Notifications do not speak. Display-name matching is a guess.
- **Listening after an unprompted line.** Temporary limit D7(a)/SP-D13; candidate S105.
- **Phase 12 — Proactive Intelligence and Engagement.** Code-only ranking of texts is a temporary limit. The build plan's "Phase 11" for that ranking is superseded by the 2026-10-19 re-sequence.
- **Transport fallbacks (S92).** W2 is untested. A public route stays deferred. Reconnect targets are qualification targets, not guarantees.

Phase 9 later candidates, carried with SPEECH1 notes:

- **Speech pipeline (S77).** Ordinary-reply echo / premature listening **resolved** at SP1-LORE (0 self-admissions T1–T4). Latency/prosody/emotion may remain as polish.
- **Barge-in (S36).** Talk-over parked (SP-D10); still off.
- **Voice I/O ownership (S56).** Largely superseded by SPEECH1 owner (SP-D11/SP-D12); leftover Hermes voice items historical.
- **`agent.execution_guidance` (S54).** The largest measured latency lever remains (tool rounds about +8–12 s/turn; 17.8 s vs 5.4 s submit to audio). The Gmail skill route is gone. The decision stays open.
- **Backend crash cause (S51).** Supervision and crash diagnostics shipped in P9-SUPERVISE. Dumps from 2026-10-17, 2026-10-20 and 2026-11-03 are not analyzed (see S51). Brian chose to diagnose later. The cause stays open.
- **Phase 7 voice, still open.** `S52` stop-vs-silence race. `S55` streaming TTS bake-off. `S57` no cards in voice; Workspace sends are done, and batch and command approvals are not. `S58` smaller Whisper models. `S59` `silence_duration`, data only.
- **Carried from Phase 8.** `S35` session and always approvals. `S40` UI polish. `S28` session UI retirement (episodes exist; evaluate).
- **Autonomy.** Re-sequenced on 2026-10-19: proactive judgment and engagement is Phase 12 (above).
- **Memory round two (S46–S50, S63).** Associative recall and fact-authority migration were left for measured evidence. An attributed save was not chosen.
- **Workspace expansions (S60, S61, S62, S64).** Mark read, archive, and label; calendar writes; attachment bytes; Office extraction. Each was deferred on purpose.
- **Summary selectivity (S67).** Triage summaries and one gist omitted addresses. Brian accepted the smoke and did not ask for a fix.
- **OS credential boundary (S65).** Still open if the application boundary proves insufficient.
- **Phone escalation (S74).** A late rung. A phone line is a weaker channel than a spoken passphrase in the room, and it needs its own decision.
- **Per-agent voices and direct agent conversations (S72 remainder).** The Systems panel and spoken watcher status shipped. Talking to each agent, and a voice of its own, did not.
- **Recognition (S75).** Speaker identification, then face, as signals. Neither is authentication.
- **Kasa (S76).** Lights only. A small local tool, and an install decision if it needs one.
- **Store and watcher coverage (S84, S85).** A closed loop is not deleted. Series delete, sent mail, and watching while the client is closed remain (the Contacts-only-address part closed at the Phase 10 closeout).
- **Privacy and logs (S86).** The chat-history sentence is still unpublished. The Phase 9 privacy paragraph was published on 2026-10-19. The Track 5 phone paragraph was published on 2026-11-06 (Last updated November 6, 2026). The privacy plan's cloud list is corrected at this closeout. `presence.log` is 272,639,188 bytes on 2026-11-06 and unrotated.

## Source documents
- Audit series: `zola-architecture/audit/winh-hermes-gap/`
- Master synthesis: `zola-architecture/audit/winh-hermes-gap/Zola_WINH00_MasterSynthesis.md`
- Companion strawman (v0.1, proposals only): `zola-architecture/Zola_Architecture_Distributed_Presence_Device_Capabilities.md`
