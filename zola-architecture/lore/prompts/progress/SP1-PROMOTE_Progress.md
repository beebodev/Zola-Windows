# SP1-PROMOTE — Progress

**Prompt:** v1.0 · SHA-256 `4017389c2d5f210f1845dccf04f0bffa33f72a8ae16b63215bc981644f701b88` (verified 2026-12-03, **match**)  
**SOP:** v3.0 · stable promotion via `tools/stable/Promote-Stable.ps1`  
**Worktree:** `C:\Users\test\Dev\zola-windows-sp1-promote` · branch renamed `sp1-promote-work` (tag `sp1-promote` kept)  
**Previous:** SP1-LORE merge `4836e8b` (tags `sp1-lore`, `sp1-closed`); tip before this track `9f0e8bd`  
**Guardrails:** G-SCOPE · G-SECRETS · G-PRIVACY · G-NO-LIVE · G-NO-RESTART · G-GATE · G-STOP · G-MERGE · VD-1

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Preflight and proposals | done | D1=(A); item 6 approved 2026-12-03 |
| 2 Implement the fix | done | D1(A); review F1 |
| 3 Review fixes | done | F1 approved 2026-12-03 |
| 4 Bundled-owner check (dev role) | done | Claude PASS |
| 5 Commit, merge, tag | done | merge `11669b8`; tag `sp1-promote` |
| 6 Promotion | done | Claude PASS 2026-12-03 |
| 7 Closeout | done | progress committed on `main` |

---

## Phase 1 — Preflight and proposals (STOP)

### 1. Baselines

| Item | Value | Evidence |
|------|-------|----------|
| Prompt SHA-256 | `4017389c…1b88` — **match** | MEASURED |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `9f0e8bd` · clean · = `origin/main` | MEASURED |
| Worktree | `sp1-promote` @ `9f0e8bd` (from `origin/main`) | MEASURED |
| Tag `sp1-closed` | annotated → commit `4836e8b` (Merge branch `sp1-lore`) | MEASURED |
| Tag `fix-s51m` | annotated → commit `7b07c70` | MEASURED |
| `hermes-agent` | pin `345cd2b057a452236de401d3534b8502a7465e8d` · detached · clean | MEASURED |
| `current.txt` | `fix-s51m` | MEASURED |
| `build-role.json` | `tag=fix-s51m` · `role=stable` · `commit=7b07c70…` | MEASURED |
| Leftovers (do not delete) | `zola-windows-sp1-t1`, `-sp1-t2`, `-sp1-t4` exist | MEASURED |

### 2. Owner resolution on stable — blocker **confirmed**

**`FindScript`** (`SpeechOwnerProcess.cs:555–568`) walks up to 8 parents from `AppContext.BaseDirectory` for `speech-owner\owner.py`. **SOURCE**

**`Spawn`** (`:181–216`): `FileName` = `SpeechOwnerPython` (`%LOCALAPPDATA%\ZolaSpeechOwner\venv\Scripts\python.exe`); `Arguments` = `"<script>" --role {Role} --data-root "{ClientDataRoot}"`; no working-directory set (inherits client cwd). **SOURCE**

**`Zola.Client.csproj`:** Content copies are Fonts / Assets only — **no** `speech-owner`. **SOURCE**

**`Promote-Stable.ps1` Prepare:** `dotnet build … -o _staging\<tag>\` then WinUI assert + plugin comparison copy — **no** `speech-owner` copy. **SOURCE**

**Under `C:\Users\test\Zola\stable\`:** no `speech-owner` in any tag folder (fix-s51m, fix-s51f, proc1-*, backups, `_staging`, `_promotions`, `_failed`). **MEASURED**

**Walk from** `C:\Users\test\Zola\stable\fix-s51m\` (exe dir): levels 0–5 all miss `speech-owner\owner.py`. **MEASURED**

**What a stable build of `sp1-closed` would do at start (INFERENCE from SOURCE):**
1. `FindScript` → null → `FailResolve` → supervisor `proc=speech-owner event=resolve_failed`.
2. `KeepsFailing=true`, latch `Stopped` → Systems Voice row **"NO SPEECH"** (`SystemsCopy.NoSpeech`).
3. Conversation System bubble: *"My voice isn't working right now — I'll answer here in text."* (`OwnerRelease.VoiceDownNotice`).
4. No owner process → no Julia TTS, no owner listening / "Hey Zola" via owner.

Blocker matches the prompt hypothesis. Rest of prompt stands.

### 3. Fix options (D1)

#### (A) Build carries the owner — Claude's recommendation

- **Change:** `Zola.Client.csproj` copies runtime files to `<output>\speech-owner\` (exclude `tests/`, `harness/`, `fixtures/`, `__pycache__/`, `*.pyc`, `setup.ps1`, `requirements.lock`). `FindScript` already checks exe folder first — **no C# change**.
- **Prepare:** refuse if staging lacks `speech-owner\owner.py` (same pattern as `.xbf`); script test in `Test-StableScripts.ps1`.
- **File list that lands (26 files):**  
  `owner.py`, `engine.py`, `ipc.py`, `listen_config.py`, `README.md`, `spoken.py`, `spoken_text.py`,  
  `adapters\base.py`, `adapters\cartesia.py`, `adapters\__init__.py`,  
  `common\clock.py`, `common\events.py`, `common\__init__.py`,  
  `listener\kws.py`, `listener\models.py`, `listener\runtime.py`, `listener\session.py`, `listener\stt.py`, `listener\vad.py`, `listener\__init__.py`,  
  `wasapi\capture.py`, `wasapi\comdefs.py`, `wasapi\mmcss.py`, `wasapi\notify.py`, `wasapi\render.py`, `wasapi\__init__.py`
- **Dev effect:** `dotnet run` resolves the **copy under `bin\…`** (rebuilt each run), not the live repo tree. Editing `speech-owner\` without rebuilding means the client keeps the stale copy. Gate `speech_owner` / pytest still use the repo path. No T1–T3 check depends on the repo path for the live client process (**INFERENCE** from checks using fakes / suite cwd).
- **`__pycache__`:** Owner may write `__pycache__` after Switch. Staging is hashed **before** the owner runs; DriftChecker does not hash the stable client folder. **Decision (Claude #2): no pyc hash excludes, no `-B`.**
- **Tests:** csproj/content presence in Release output; Prepare refuses missing `owner.py`; `Test-StableScripts` refusal + synthetic cases.

#### (B) Prepare copies the owner

- Same file list, copied from temp worktree into staging after `dotnet build`.
- Client/dev unchanged; stable folder holds code the build didn't produce.
- Same `__pycache__` notes; same Prepare refuse + script test.

#### Other

- None recommended. Rewriting `FindScript` to a fixed AppData path would move owner code out of the promoted tree (worse for PR-D09 / restore story).

### 4. Since `fix-s51m` (`fix-s51m`..`sp1-closed`, 66 commits)

| Group | Commits (approx) | Plain words |
|-------|------------------|-------------|
| S51 / S51M notes | 3 | Post-closeout docs; crash-class notes (fix already on stable) |
| PROC1-LORE | 3 | Process lore closeout docs |
| SPEECH-PRE | 4 | Pre-build audit of speak/listen/owner placement |
| SP1-PLAN | 2 | SPEECH1 build plan v1.1 |
| T0 | 10 | Speech seam in front of Hermes voice |
| T1 | 12 | Owner speaks (Cartesia Julia); client through owner; `safe_to_listen` |
| T2 | 13 | Owner listens (wake, VAD, local STT); Hermes mic/wake disarmed |
| T3 | 8 | Deepgram TTS retired from dev/template; Hermes speech engine retired; deliberate resume |
| T4 | 8 | Speak-before-wait / speech-shaped delivery; KI-SP1-PRETOOL |
| SP1-LORE | 3 | SP-D01–19, VD-1/4, lore closeout |

**Stable behaviour beyond speech:** runtime-affecting commits in this range are the SPEECH1 client/owner/plugin/gate stack (voice + listen path). PROC1-LORE/S51 notes are docs. `tools/dev` loses Deepgram TTS sync. No unrelated feature track merged in this range. **SOURCE** (log) / **INFERENCE** (behaviour scope).

### 5. Expected plugin diff (live profile vs tag/`hermes-plugins`)

`Compare-PluginSets` / `Get-LivePluginHashMap` semantics. **MEASURED** `equal=False`.

| Kind | Path | One line |
|------|------|----------|
| **Removed** (live only) | `zola-tts/deepgram_tts.py` | T3 deleted repo `hermes-plugins/zola_tts`; Switch removes AppData Deepgram script |
| **Changed** | `plugins/zola_workspace/guards.py` | Cartesia + `zolaclient-dev\secrets` added to key-block regex (T1) |
| Added | *(none)* | |

### 6. Stable profile changes — **proposed, not applied**

#### `config.yaml` — proposed vs current (speech fields only)

Unified diff (CRLF preserved in file; shown LF-normalized):

```diff
--- stable/config.yaml
+++ proposed/config.yaml
@@ -8,18 +8,12 @@
 browser:
   backend: browser-use
 tts:
-  provider: deepgram
-  edge:
-    voice: en-GB-SoniaNeural
-    speed: 0.95
+  provider: zola_fail_closed
   providers:
-    deepgram:
+    zola_fail_closed:
       type: command
-      command: '"C:\Users\test\Dev\hermes-agent\.venv\Scripts\python.exe" "C:\Users\test\AppData\Local\hermes\profiles\zola\zola-tts\deepgram_tts.py"
-        "{input_path}" "{output_path}" "{model}" "{speed}"'
+      command: 'cmd /c exit 1'
       output_format: mp3
-      model: aura-2-pandora-en
-      speed: 0.95
 stt:
   local:
     model: base
@@ -32,7 +26,7 @@
   stop_phrases:
     - stop
 wake_word:
-  enabled: true
+  enabled: false
   surface: auto
   capture: local
   provider: sherpa
```

**Other stable≠dev differences left alone:** `browser.backend: browser-use`; `computer_use.backend: cua`; larger `known_plugin_toolsets.cli` / `known_builtin_toolsets.cli` blocks present on stable only. **MEASURED**

SHA-256 current stable config: `d795d432…ec1a`.

#### Identity files

| File | Hermes reads? | Stable SHA-256 | Repo/tag SHA-256 | Action |
|------|---------------|----------------|------------------|--------|
| `SOUL.md` | Yes — `HERMES_HOME/SOUL.md` (`prompt_builder.load_soul_identity`) | `11e84261…ac5` | `49aa3464…c31d` (=dev) | **Replace** with repo (T4 firm A+B) |
| `VOICE_CONFIG.md` | **No** profile copy; not read from profile | n/a | repo identity only | **No profile edit** |
| Other identity | None in profile | | | |

**SOUL unified diff (speech-track only; no other hunks):**

```diff
--- stable/SOUL.md
+++ repo/SOUL.md
@@ -50,11 +50,15 @@
 …
-If something will take me a moment, like looking it up, a few words to say so is enough.
+Before I use any tool or look anything up, I first say one short sentence to Brian in my own words,
+so he knows I'm on it, and only then make the call. I don't skip it when he's waiting on me, I don't
+use the same line every time, and I don't walk him through the steps; I come back with the answer.
 …
+When there are several things to tell him, I don't read them out like a list. I say how many there
+are or lead with the one that matters most, and keep the rest brief.
```

**Non-speech SOUL differences:** none beyond that hunk. **MEASURED**

#### Edit method

Per-file backup `<file>.bak-SP1-PROMOTE-<stamp>` beside the file → write → before/after diff → SHA-256 after. Applies to `config.yaml` and `SOUL.md` only under this proposal.

**Switch backup:** whole-profile via `Get-ProfileFilesForBackup` — includes `config.yaml`, `SOUL.md`, and `zola-tts/deepgram_tts.py` (confirmed present in live profile backup set). One `Restore-Stable.ps1` on that backup returns profile + plugins + shortcut + `current.txt` to `fix-s51m`. **MEASURED** / **SOURCE**

#### `config_yaml_sha256`

Written into the stable manifest at Switch from the **pre-edit** `config.yaml`. `DriftChecker` does **not** read this field (hermes digests + plugins only). After Phase 6 profile edits the field is a historical pre-edit snapshot — note in closeout; do not treat as live drift. **SOURCE**

### 7. Stable role readiness

| Check | Result | Evidence |
|-------|--------|----------|
| Owner venv | Exists · Python **3.12.14** | MEASURED |
| `pip freeze` vs lock | `python -m pip` missing in venv; package versions via `*.dist-info` **MATCH** all 13 lock rows | MEASURED |
| `check_manifest` | **PASS** · models root `%LOCALAPPDATA%\ZolaSpeechModels` · **14** model files (+ manifest) | MEASURED |
| Cartesia key | `%LOCALAPPDATA%\ZolaClient\secrets\cartesia_api_key.txt` · exists **yes** · size non-zero **yes** (29) | MEASURED (G-SECRETS: not opened) |
| Deepgram key file | Phase 1 checked `deepgram_api_key.txt` → absent (**wrong filename**). Re-check: extensionless `deepgram_api_key` exists, size 40. See §Phase 1 decisions. | MEASURED |
| Pipe | `Zola.SpeechOwner.stable` (`ipc.py` / client `Zola.SpeechOwner.` + Role) | SOURCE |
| Log | `ZolaClient\logs\speech-owner.jsonl` | SOURCE (README / owner) |
| `check_role` | `stable` → data-root name must be `ZolaClient` (`owner.py:25,43–45`) | SOURCE |
| Guard rows | `_DEEPGRAM_KEY_RE` includes `zolaclient[/\\]+secrets`, `zolaclient-dev[/\\]+secrets`, `deepgram_api_key`, `cartesia_api_key\.txt` — tools terminal/read/write/patch via `evaluate_deepgram_key` | SOURCE |

**KI candidates (low; record only, no fix this track):**
- Shared owner venv (`ZolaSpeechOwner`) is role-free and **not** covered by stable drift check (PD-02).
- Manifest `config_yaml_sha256` is written at Switch **before** Phase 6 profile edits; `DriftChecker` ignores that field.

### 8. Privacy page

- URL `…/privacy/` → **404**. Working page: `https://beebodev.github.io/zola-app/privacy.html` (Last updated: November 6, 2026). **MEASURED**
- **Names Cartesia:** yes. Speech paragraph: *"When voice replies are on, the text of Zola's spoken replies is sent to Cartesia to be turned into audio."* Also: listening is local; voice recordings not sent. **MEASURED**

### 9. Post-promotion check plan (fields only)

After Brian's spoken lines and text-mode check:

| Proof | How |
|-------|-----|
| Owner `role=stable` | `ZolaClient\logs\speech-owner.jsonl` / supervisor: ready/start fields with `role=stable` |
| Models OK + `listening_ready` | owner log events (no transcript text) |
| Hermes TTS off | serve/reply log fields `tts=false` on every reply (T3/T4 pattern) |
| Serve mic closed | `tools/speech/Watch-ServeMic.ps1` against stable serve child + timeline `serve_mic … capture_session=false`; capture_session hits **0** |
| No Deepgram | no `deepgram_tts.py` process/script; profile path absent after Switch remove |
| Drift | client drift check completed, no plugin/packages drift |
| Identity | `build-role.json` / status: `role=stable tag=sp1-promote` |
| Owner restarts | supervisor restart count **0** for speech-owner after ready |
| Cartesia cost | owner log character counts where present |

---

## Phase 1 decisions (2026-12-03)

**Brian (verbatim):** *"D1 = (A). Item 6 approved as listed: the config.yaml edits (TTS zola_fail_closed / cmd /c exit 1, Deepgram and Edge out, wake_word.enabled: false, stable-only blocks left alone) and SOUL.md to the repo version 49aa3464…."*

**Claude:**
1. D1 (A): copy only the 26 runtime files; Prepare refuses if `speech-owner\owner.py` missing; Test-StableScripts case; no C# change.
2. **No .pyc handling:** do **not** exclude pyc from staging hashes and do **not** add `-B`. Staging is hashed before the owner ever runs; nothing hashes the stable folder after Switch.
3. Phase 2 STOP lists the 26 Release output files and confirms `dotnet run` resolves the bin copy (path only).
4. Key-check discrepancy (resolve before Phase 6; record only).
5. Record KI candidates: `config_yaml_sha256` pre-edit / drift ignores it; shared venv not in drift.

### Key-check discrepancy (item 7 vs Explorer)

**Phase 1 mistake:** Deepgram existence used path  
`%LOCALAPPDATA%\ZolaClient\secrets\deepgram_api_key.txt` → **absent**.  
The live Deepgram script uses **no extension**:

```text
KEY_PATH = Path(r"C:\Users\test\AppData\Local\ZolaClient\secrets\deepgram_api_key")
```

(`zola-tts\deepgram_tts.py` line 24; env override `ZOLA_DEEPGRAM_KEY_PATH`.)

**Cartesia check** used exactly `%LOCALAPPDATA%\ZolaClient\secrets\cartesia_api_key.txt` — correct (owner `read_key`). Explorer “Text Document” hides `.txt`.

**Re-run (names and sizes only, G-SECRETS):**

| NAME | LENGTH |
|------|--------|
| `cartesia_api_key.txt` | 29 |
| `deepgram_api_key` | 40 |

| Path tested | exists | size>0 |
|-------------|--------|--------|
| `...\secrets\cartesia_api_key.txt` | yes | yes |
| `...\secrets\cartesia_api_key` | no | — |
| `...\secrets\deepgram_api_key.txt` | no | — |
| `...\secrets\deepgram_api_key` | yes | yes |

*End Phase 1.*

---

## Phase 2 — Implement the fix (STOP)

**D1 (A) implemented:**
- `Zola.Client.csproj` — 26 `Content` links → `speech-owner\…` · `CopyToOutputDirectory=PreserveNewest`
- `Assert-StagingHasSpeechOwner` in `StableCommon.psm1`; called from Prepare (real + synthetic)
- Synthetic Prepare plants `speech-owner\owner.py`
- `Test-StableScripts`: `refuse-missing-speech-owner`, `accept-speech-owner-present`, `synthetic-prepare-includes-speech-owner`
- `floors.json` `stable_scripts` **54 → 57**
- No C# change; no `-B`; no pyc hash excludes (Claude #2)

**Release output** (`%TEMP%\sp1-promote-phase2-release\speech-owner\`, 26 files, no extras): listed in Phase 2 STOP report.

**`dotnet run` bin copy (worktree Debug):**  
`C:\Users\test\Dev\zola-windows-sp1-promote\windows-client\Zola.Client\bin\Debug\net9.0-windows10.0.19041.0\speech-owner\owner.py`  
(`FindScript` level 0 from BaseDirectory.)

**Tests:** `Test-StableScripts` SUMMARY pass=57 fail=0.  
**Gate** (no `-Promote`): OVERALL **DIRTY** exit=3 — all listed suites PASS; `stable_scripts` 57/57; result `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261203-112349\`.  
**Diff:** `C:\Users\test\Dev\zola-spikes\prompts\SP1-PROMOTE_Phase2.diff`.

*Phase 2 reviewed — F1 only.*

---

## Phase 3 — Review fixes (STOP)

**F1:** csproj wildcard `**\*.py` + `README.md` with excludes; `Assert-StagingHasSpeechOwner` derives expected set from tag `speech-owner\` (missing + unexpected named); three new script cases; floor **57 → 60**.

**Release output:** still exactly 26 files (same list as Phase 2).

**Tests:** `Test-StableScripts` pass=60 fail=0. Gate DIRTY exit 3 — see STOP / `SP1-PROMOTE_Phase3.diff`.

**Phase 3 approved (Claude).** Notes (record only, no change):
- csproj excludes `tests`/`harness`/`fixtures` only at the **top** level; Prepare excludes them at **any** depth. A future nested folder would make Prepare refuse and name the file (fails closed).
- Synthetic Prepare leaves `_staging\<tag>-speech-owner-src` under the scratch StableRoot; TestMode only.

---

## Phase 4 — Bundled-owner check, dev role (Brian present)

**Scratch build:** `%TEMP%\sp1-promote-check\` Release · no `build-role.json` · `speech-owner\owner.py` present. Built ~12:09.

### Close / start times

| Event | Local time | Notes |
|-------|------------|-------|
| Stable closed (for scratch) | ~12:11 | Brian: "stable is closed, scratch is open" |
| Scratch start | **12:11:45** | identity `role=dev`; owner `job_assigned` 12:11:46 |
| Scratch smoke | ~12:12–12:13 | Brian asked the time; she answered |
| Scratch closed | ~12:14 | Brian: "scratch is closed" |
| Scratch folder deleted | **12:14:15** | `Test-Path` after → False |
| Stable started (shortcut) | ~12:28 | exe `...\stable\fix-s51m\Zola.Client.exe` pid 31052 |
| Stable closed (for gate) | ~12:28 | Brian: "closed" |
| Orphan `-p zola` serves cleared | ~12:30 | Brian; detector `running=False` @ 12:30:56 |
| Gate `-Promote` | **12:30:56**–**12:37:25** | DIRTY exit 3 |

### Scratch evidence (fields only)

| Check | Result |
|-------|--------|
| Owner script path | `C:\Users\test\AppData\Local\Temp\sp1-promote-check\speech-owner\owner.py` (child cmdline; `--role dev`) |
| Identity | `role=dev why=missing tag=` |
| Owner | `job_assigned` restarts=0 generation=1 launcher_pid=6396 child_pid=32204 |
| Listening | `listen_config` + `mic_open` / `mic_state=open`; no `listening_down` in session; see §ready fields |
| Voice row | Brian did not name the Systems row; owner reached ready and spoke (Running inferred) |
| Brian (verbatim) | *"I asked what time is it and she replied the the time and date"* |
| Scratch deleted | yes |

### Gate `-Promote` (Phase 4 dirty)

Result dir: `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261203-123056\`  
**OVERALL DIRTY exit=3** — every suite PASS including `assemble_debug` 1/1; `stable_scripts` 60/60. No overrides.

### Before Phase 6 — orphans after stable closed (~12:28–12:30)

After Brian closed the stable client, `Get-ZolaRunningStatus` still reported running because of **two leftover Hermes serve processes** (stable profile). No `Zola.Client.exe`, no speech-owner python, no watcher/phone mutex alone as the sole reason.

| PID | Process | Parent (at discovery) | What it was |
|-----|---------|----------------------|-------------|
| 18892 | `python.exe` | not captured | Hermes **serve**: `hermes_cli.main -p zola serve --isolated` (stable profile) |
| 20280 | `python.exe` | not captured | Hermes **serve**: same `-p zola serve --isolated` (second interpreter/path) |

**Not** speech owner (scratch owner was `--role dev` / `ZolaClient-dev`; these were `-p zola`). **Not** watcher/phone client processes as the named leftovers.

**How cleared:** Brian ended them (~12:30); agent did not kill them (G-NO-RESTART). Detector then `running=False` @ 12:30:56.

**Normal on fix-s51m close?** These were **serve outliving the client** — Hermes serve kept running after `Zola.Client.exe` exited. That is not a clean one-build close; Switch/`-Promote` need Zola **fully** closed (no leftover serve cmdline). Record as operational caution for Phase 6 Switch.

### Before Phase 6 — `owner_ready` / `listening_ready` vs `speech-owner.jsonl`

**SOURCE:** `owner_ready` (with `role`, `generation`, `listening_ready`) is sent on the **pipe** via `ipc.ready_line` → `_kernel_write` in `owner.py`. It is **not** written to `speech-owner.jsonl`. A scan of the scratch session jsonl for `owner_ready` / `listening_ready` / `"role"` returned **0 hits**.

Pipe schema (not a log line):  
`{"v":1,"type":"owner_ready","generation":…,"pid":…,"role":"dev","listening_ready":true|false}`

**Quoted jsonl field lines from the scratch run** (listening path; no content fields):

```
event=listen_config provisional_silence_s=0.3 first_hold_s=1.8 … noise_filter_mode=enforce …
event=mic_open … buffer_ms=1000.0 position_rate=48000 mmcss=Pro Audio
event=mic_state generation=d88db6fb6a3a34a3 state=open …
```

No `listening_down` event in that session. `shutdown chars=38` at scratch close. Role on the wire/process: cmdline `--role dev`; supervisor `identity role=dev`; owner generation on mic_state `d88db6fb6a3a34a3`.

*Phase 4 approved (Claude). Proceed to Phase 5.*

---

## Phase 5 — Commit, merge, tag

| Item | Value |
|------|-------|
| Commit | `acb10d9` `fix(SP1-PROMOTE): build carries the speech owner so stable can start it` |
| Tip gate `-Promote` | **PASS exit 0** · `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261203-124158\` · Zola closed |
| Merge | `11669b8` `Merge branch 'sp1-promote'` (`--no-ff` from detached `origin/main`) |
| Merge diff | 6 allowed paths only (csproj, StableCommon, Promote-Stable, Test-StableScripts, floors, progress) |
| Merge gate `-Promote` | **PASS exit 0** · `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261203-124845\` |
| Tag | `sp1-promote` → `11669b8` (annotated; pushed) |
| `main` / live | `11669b8` after `git pull --ff-only` on `C:\Users\test\Dev\zola-windows` |

*Phase 5 done. Phase 6 decision: promote.*

---

## Phase 6 — Promotion

**Brian:** *"Promote sp1-promote to stable."*  
**Plugin approval:** *"I approve -ApprovedPluginCopy for exactly these two: removed zola-tts/deepgram_tts.py, changed plugins/zola_workspace/guards.py. If Prepare's diff differs in any way, stop and ask me."*

### Item 0 — leftover serve forensics (KI candidate)

Stable `supervisor.log` today: **no** `proc=serve event=stop` on any client close (11:13, 12:28, 12:41 — only phone/watcher `stop`).  
`2026-12-03T08:29:18` `serve event=start launcher_pid=18892 child_pid=20280` — **one launcher + child**, not two serves. That pair survived the ~12:11 close. The ~12:26 start had **no** new serve start → **attached** to the 08:29 serve. After Brian cleared orphans (~12:30), `12:39:43` started a **new** serve.  
**KI candidate:** Hermes serve can outlive the stable client; Switch needs a serve-free machine. Do not fix this track.

### Serve-free gate A

| Point | Result |
|-------|--------|
| A(i) before Switch | **0** (`-p zola serve`) |
| A(ii) after Switch / before edits | **0** |
| A(iii) after edits / before start | **0** |

### Prepare / Switch

| Item | Value |
|------|-------|
| Prepare | tag `sp1-promote` @ `11669b8`; staging has `speech-owner\owner.py` (26 files); plugin diff **exact** match to approval |
| Note | Renamed local branch `sp1-promote` → `sp1-promote-work` so tag was unambiguous; temp worktree cleanup needed `\\?\` rmdir |
| Switch | **SUCCESS** backup `sp1-promote-20261203-131402`; drill databases=5 files=829 credentials=5 PASS |
| Plugins | removed `zola-tts/deepgram_tts.py`; changed `guards.py` |

### Profile edits (stamp `20261203-131500`)

| File | Backup | After SHA-256 | Verify |
|------|--------|---------------|--------|
| `config.yaml` | `.bak-SP1-PROMOTE-20261203-131500` | `664666e8…ae82` | `tts.provider=zola_fail_closed`; `wake_word.enabled=false`; no deepgram under tts |
| `SOUL.md` | same stamp | `49aa3464…c31d` (=repo) | approved T4 firm A+B hunk only |

### Check B / start

| Item | Value |
|------|-------|
| Start | **13:16:33** `...\stable\sp1-promote\Zola.Client.exe` |
| Identity | `role=stable tag=sp1-promote` |
| Serve | one start **13:16:52** launcher=26296 child=25888 (after edits) |
| Owner | `job_assigned` restarts=0; no `resolve_failed` |
| Drift | `completed=true components=none` |

### Post-promotion (fields + Brian)

| Check | Result |
|-------|--------|
| Owner | `job_assigned` restarts=0; `mic_open`; `listening_down=0` |
| Hermes TTS | `reply_tts ok=true tts=false` ×4 |
| Stop | `stop_speaking` @ 13:20:12; owner `released` outcome=`partial` |
| Serve mic (timeline) | `capture_session=false` (SERVE MIC OPEN listening=true is T2-known wake assertion quirk) |
| Serve mic (`Watch-ServeMic.ps1`) | serve child **25888**; **20 s**; polls=76; **`serve_capture_hits=0`** (poll-only note: script says poll-only is not a pass by itself; capability_access row present) |
| Text mode | **Ran** — timeline `turn_timing turn=5 kind=typed` @ **13:20:48** (Brian did not spell out the typed line in chat; log confirms typed turn) |
| Deepgram | processes 0; script absent |
| Cartesia characters | **693** sum of `released.chars` in the post-check session (37+564+11+81; last outcome `partial`) |
| Brian (verbatim) | *"Done. Everything worked as it should. Julia's voice, not clipping of her own voice and no cutoff of my responses."* |

### Known-issue candidates (next lore pass — do not fix here)

| ID / title | Severity (proposed) | Note |
|------------|---------------------|------|
| **KI-SERVE-OUTLIVES-CLIENT** | medium (Brian decides if serious) | On client close the stable serve (launcher + child) can survive with **no** `serve event=stop` logged; next start can **attach**, so config/plugin/SOUL changes may silently not apply. Seen 2026-12-03: child **20280** from **08:29:18** outlived ~12:11 and ~12:28 closes; attached ~12:26. Contradicts S51M note that closing the client kills serve. Today's promotion protected only by A/B checks. |
| manifest `config_yaml_sha256` pre-edit | low | Drift check ignores the field. |
| Shared owner venv | low | `ZolaSpeechOwner` shared by roles; not in stable drift. |
| Deepgram key file still on disk | low | `%LOCALAPPDATA%\ZolaClient\secrets\deepgram_api_key` (no extension); Brian deletes the file; guard rows stay until a follow-up removes them. |

*Phase 6 approved (Claude).*

---

## Phase 7 — Closeout

| Item | Value |
|------|-------|
| Progress | this file complete |
| Closeout commit | `docs(SP1-PROMOTE): promotion closeout` on `main` |
| Leftovers (do not delete) | `zola-windows-sp1-t1`, `-sp1-t2`, `-sp1-t4` |
| Worktree | see closeout commands / result |

*SP1-PROMOTE complete.*
