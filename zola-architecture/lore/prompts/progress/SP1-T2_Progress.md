# SP1-T2 — Progress

**Prompt:** v1.1 · SHA-256 `47971e9af918c8017f013a50f45af140734d7c431834ad37259b92d85977bbf4` (verified 2026-12-01)  
**SOP:** v3.0 · full lane · SPEECH1 Track T2  
**Build plan:** `SPEECH1_BUILD_PLAN.md` v1.1 · §Track T2 · PD-01 to PD-07  
**Worktree:** `C:\Users\test\Dev\zola-windows-sp1-t2` · branch `sp1-t2`  
**Fixtures:** spike recordings approved (local-only)  
**Guardrails:** G-SCOPE · G-ONE-EAR · G-ONE-ADMISSION · G-SPEAK-UNCHANGED · G-PRIVACY · G-VD4 · G-EVIDENCE · G-SECRETS · G-IPC · G-BACKPRESSURE · G-CLOCK · G-DISCONTINUITY · G-ISOLATION · G-INSTALL · G-COST · G-NO-RESTART · G-FIX-LOG · G-GATE · G-PUSH · G-STOP · G-ARCH

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | Progress-doc commit `326045c` on `sp1-t2` from `origin/main` @ `e7f0ed9` |
| 2 Design and install plan | done | Verdicts recorded. Commit message `docs(SP1-T2): Phase 2 design and verdicts` |
| 3 Install and owner listening | not started | |
| 4 Client wiring and Hermes disarm | not started | |
| 5 Review fixes | not started | |
| 6 Dev smoke, run 1 | not started | Brian present |
| 7 Smoke fixes and targeted rerun | not started | |
| 8 Commit, merge and closeout | not started | Only on "proceed to commit and merge" |

---

## Phase 1 — Setup

### Baselines

| Item | Value |
|------|-------|
| Prompt SHA-256 | `47971e9af918c8017f013a50f45af140734d7c431834ad37259b92d85977bbf4` — **match** (developer-supplied, verified before Phase 1) |
| Fixture choice | `spike recordings approved (local-only)` — verbatim from the developer's second message |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `e7f0ed9a7658fa397dc5aeeb59ae1b6a5ee05c01` · clean · = `origin/main` before the worktree |
| `git fetch` | done before the worktree |
| `origin/main` (after fetch) | `e7f0ed9a7658fa397dc5aeeb59ae1b6a5ee05c01` · `e7f0ed9 Merge branch 'sp1-t1' — owner speaks` (≥ expected `e7f0ed9`) |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` · detached HEAD @ `345cd2b057a452236de401d3534b8502a7465e8d` · `git status --porcelain` empty · pin match · tag `v2026.9.14` |
| Worktree | `C:\Users\test\Dev\zola-windows-sp1-t2` · branch `sp1-t2` from `origin/main` @ `e7f0ed9a7658fa397dc5aeeb59ae1b6a5ee05c01` |
| Upstream | `sp1-t2` tracks `origin/main` (created by `git worktree add -b`). Nothing is pushed from this branch. Merges use a detached HEAD and `git push origin HEAD:main`, as in T1. |
| Live checkout after worktree | still `main` @ `e7f0ed9` · clean · not modified |
| Old T1 folder | `C:\Users\test\Dev\zola-windows-sp1-t1` is unregistered leftover. Not used. Not deleted. |

### Spike folder listing (must not change)

`C:\Users\test\Dev\zola-spikes\speech-spike-2`

Method for this track: Python `os.walk`, every file, line `relative-path|byte-length` with backslash separators, sorted by full path (ordinal), UTF-8, LF between lines, no trailing newline. SHA-256 of that byte string.

| Item | Value |
|------|-------|
| File count (recursive, all files) | 6595 |
| Listing fingerprint | SHA-256 `018c69e8a11d3dd8f2fa9a3902686499988135f696c5d7a0542e81dbece0d018` |
| Source files outside `__pycache__`, `.venv`, `runs` | 171 |
| Source-only fingerprint (same method, those three path components excluded) | SHA-256 `e68424f5d9394f3cf113a6a7e10896dfe0181e3fe08b4f5f203f0ea56774578f` |

T1 recorded file count 6595, source count 171, and a different full-listing fingerprint (`55a89ca2c304a765f0b7449975895e07630eb009b12c8009ee1fba666144f335`). That script was not in the progress doc. This track does not treat the two fingerprints as the same measurement. The T1 named source hashes below still match, so those files are the same bytes T1 recorded.

Named sources (SHA-256, size, path under the spike). Listener files are the T2 port sources. T1-named files are rechecked so a later change is visible.

| SHA-256 | Bytes | Path | Against T1 |
|---------|------:|------|------------|
| `60fc0638ec971937c72d94eb7368a425dd6fada44153c8abbb4cffcd9fc09ad5` | 50256 | `owner.py` | match |
| `6bc35749ae62800b996be6b0151f7a2b84e084e63a26981911c16b3d3f72a233` | 14182 | `wasapi\render.py` | match |
| `c3ec1dd4c4b1c65a6481a129958f9dd93ee050052bf79ffd7d86837ce671b3b7` | 2780 | `wasapi\mmcss.py` | match |
| `4b1c12e740927f555944204e701f95c519e662449c94596050515199cb90a174` | 16143 | `wasapi\comdefs.py` | not in T1 table; hashed now |
| `f6010bd9307d2ea674382ed4a33968cb476a36a673d79b88ada82c715e11ae9c` | 18716 | `wasapi\capture.py` | T2 port source |
| `c28e5280ecf3770c26ca03aeb194aba0c3d6f6af1b223906871153efef41b1c2` | 10391 | `listener\__init__.py` | T2 port source |
| `f1b7d5915448d37ebec073293126d3a58f5e06c224db549b95d3f5b5dc27d601` | 8823 | `listener\gate.py` | T2 port source |
| `b1e495e0122022702fd817993e39ba6d1a66a7a0d64d69bb4ee611e0172c4e1b` | 4353 | `listener\vad.py` | T2 port source |
| `47fc070c625852d99cd9029d8434d2ac531febd6d7f4dd7ebab9a6e22a08bacf` | 11909 | `listener\boundary.py` | T2 port source |
| `d41bb1dec83ddff4b4d287a2594ad755c7aeacd77de06bb13aa100bac7bc2f21` | 7151 | `listener\continuation.py` | T2 port source |
| `899c2cf1f5e8403afca974e51658824e5c16490c608538c97a3467091716eef1` | 17667 | `listener\stt.py` | T2 port source |
| `ed1f86b82e1b812b4a71a8d5375090f00cb36e4ff8fcd4b9abf87f88650a5b02` | 1209 | `runs\phase2_eval\freeze_code_bind.json` | no root copy; this is the file on disk |
| `775074e36fd32323031ee8714ace3e10c5459aa0cef9ba27a1732623535faf2e` | 10196 | `runs\phase2_eval\config_frozen.json` | match |
| `ba1b339de6645b482ccdf2086ca3b21f318ae11e826adc24f6a545d30e0f62a7` | 4915 | `models\sha256.json` | T2 model manifest source |
| `227b9af1eb722217b8856fe118e14c0c422c559e9cbeb7fa97e0cd3587c5008d` | 34549 | `SPEECH-SPIKE-2_Progress.md` | match |
| `96f4bb6f9e2335f1d8a426a3120508361aae8796bb03ba72fae89e78ea52a49c` | 9800 | `adapters\base.py` | match |
| `6dd4f2df491dfac907738dd6e72358e350066a980be708a55dc2b0dc7cb4caec` | 4214 | `adapters\cartesia.py` | match |
| `3444cbffe6c1e57770ba521246fef2d7e0bdeaf6af0eb2dad86e44e47df6e293` | 1751 | `common\clock.py` | match |
| `eb6924d3d26afa094601256766267ee2c2a32aa446bdaa52862b376627726679` | 1485 | `common\events.py` | match |
| `5d17b6aadc9b51c6ddef78ce1c0b2cf0468d5c520d29dc4046a0731f8c062d31` | 9376 | `common\device_gate.py` | match |

Top-level entries: `.venv`, `adapters`, `Claude outputs`, `common`, `docs`, `listener`, `models`, `offline_nonblocking`, `runs`, `schedules`, `scripts`, `wasapi`, `__pycache__`, plus the root scripts (`owner.py`, `talkover.py`, and the rest covered by the listing fingerprint).

Spike recordings, if used later, stay in place, read-only, referenced by path and SHA-256. They are not copied into the repo and not quoted.

### Cartesia characters sent

0 (no synthesis this phase).

### Key-string search

Phase 1 opened no key file. The Phase 2 search is at the end of this document.

---

## Phase 2 — Design and install plan (STOP)

Worktree tip at the Phase 1 commit: `326045c` `docs(SP1-T2): progress doc`. This section is uncommitted.
Nothing installed. Cartesia characters sent: **0**. No key file was opened.
Item 8 is unresolved. The wake start rule is proposed and not approved. The install list is proposed and not run.

### 1. Today's listening, exactly

The live engine is `OwnerSpeechEngine`, and its capture and wake calls still go to `HermesSpeechEngine` (`OwnerSpeechEngine.Live.cs:5-7`, `OwnerSpeechEngine.cs:202-215`). `VoiceController` starts every capture through `StartCaptureAsync` (`VoiceController.cs:2113-2191`), which calls `voice.record` start via `SendRecordStartAsync` (`2194-2296`) after `wake.pause` (`2203-2204`). There is no client interim or partial transcript. `voice.transcript` is one final event (`OnVoiceTranscript`, `2459-2616`). Hermes writes a WAV and transcribes it after the recorder stops (`hermes_cli/voice.py:260-272`). The client shows no live words.

Silence and caps, from the recorder and the profile:

| Knob | Value | Where |
|------|-------|-------|
| Silence after confirmed speech | **1.5 s** | Profile `voice.silence_duration: 1.5` (`VOICE_CONFIG.md:29`). `voice.record` passes that number, and the Hermes default if the key is missing is 3.0 (`methods_voice.py:751`). |
| Speech confirmation | 0.3 s above the RMS threshold, dips under 0.3 s ignored | `tools/voice_mode.py:618-619`, `637-656` |
| No speech at all | **15 s**, then stop with an empty transcript | `voice_mode.py:620`, `684-686` |
| Maximum length | **120 s** when the profile omits `max_recording_seconds` | `methods_voice.py:739`, `752`; stop at `voice_mode.py:687-688` |
| Three empty captures | `no_speech_limit` | `hermes_cli/voice.py:257`, `283-297`; emitted by `methods_voice.py:749` |
| Pre-roll | none | The recorder appends blocks from `start()` (`voice_mode.py:707`). |

One silent follow-up ends the window on idle with an empty result. It does not show "No speech heard". That notice is the three-strike `no_speech_limit` (`VoiceController.cs:2430-2435`, `2539-2542`, notice string at `41`).

| Kind | Who starts it | Hermes calls | How it ends |
|------|---------------|--------------|-------------|
| Wake | `wake.detected` while `Resting` (`4407-4443`) | Detector already paused. Client sends `voice.record` start (`2203-2232`). | 1.5 s silence after speech, 15 s with no speech, 120 s cap, mic toggle, cancel, or stop phrase. Final `voice.transcript` or idle. |
| Manual | Mic button and Ctrl+Space (`MainWindow.xaml.cs:647-670`) call `ToggleCaptureAsync` (`1924-1938`) | `wake.pause`, then `voice.record` start | Same end rules. A second press stops, unless the state is already `transcribing`, which is left to finish (`1941-1948`). |
| FollowUp | Reply `safe_to_listen` becomes `PlaybackFinished` natural (`OwnerSpeechEngine.cs:454-479`). The release wait is the bout stop plus **0.5 s** quiet (`VoiceController.cs:67`, `3356-3402`), then `StartCaptureAsync(FollowUp)` (`2755-2778`). | Same record start, bound to the follow-up generation | Same end rules. Idle with no transcript cancels the follow-up (`2430-2435`). |
| EchoReopen | An admitted echo on a follow-up, up to 3 times, after **0.5 s** (`113-114`, `2515-2536`, `2692-2715`) | Same record start | Same. A clarify echo does not reopen (`2519-2522`). |
| Clarify | After the question's playback release, `OpenClarifyAnswerCaptureAsync` (`1104-1152`) | Same record start, with the clarify id | Admission requires that id still open (`TranscriptAdmission.cs:98-103`). Echo does not reopen. |

`safe_to_listen` is the listen-release for a reply whose id is the current reply or clarify line (`OwnerRelease.cs:44-45`, `OwnerSpeechEngine.cs:552-566`). A proactive line uses `speak_line` and does not arm a follow-up. D7(a) stays: an unprompted line does not open a capture.

**"Hey Zola" in each state.** `Resting` requires Voice mode, session up, no turn, no speaking bout, no capture, and no armed follow-up (`VoiceController.cs:497-511`). Outside that, `HandleWakeDetectedAsync` logs `wake ignored` and does not start a capture (`4431-4435`). Lock and sleep refuse `wake.detected` (`4425-4428`). Text mode disarms wake (`1868-1885`). While she speaks, or while a capture is open, the detector is reconciled out of Resting, so it is paused. A second wake while one capture is outstanding is not a second capture: Wake and Manual are rejected while busy (`CaptureLifecycle.cs:560-562`).

**Mic button while she speaks (KI-S51F-MIC).** `CanStartCapture` is false while `Speaking` is true (`514-521`). `Speaking` is the owner bout (`449`). The button is disabled from that flag (`ZolaDisplayState.cs:450`) and the click and hotkey return immediately (`MainWindow.xaml.cs:663-665`). The button does not cut her reply. During an open capture, if she is not in a bout and no turn is running, the button is enabled and the second press stops the capture, except in `transcribing` (`1941-1948`).

**Proactive line while a capture is open.** The coordinator's local gate returns `capture` and does not speak (`ProactiveDeliveryCoordinator.cs:502-504`, `SpeechConstants.cs:45`). The open capture is left running. Playback and a turn and a clarify also hold the line (`507-519`). Push-to-talk is the path that stops a proactive line, and only when `CanStartCapture` is already true (`VoiceController.cs:1934-1937`).

**Echo and tail, unchanged.** Admission still runs `IsEchoOfLastReply` (`3574-3601`) and drops with reason `echo` (`TranscriptAdmission.cs:110-112`). The proactive and code tails are 2 s (`SpeechConstants.cs:11`, `SpeechEchoGuard.cs:48`). The 0.5 s quiet before a follow-up stays until T3.

The owner path reproduces each row above. Named differences, for approval, are in items 6, 7, 8, and 9.

### 2. What Hermes voice mode still does

`voice.toggle on` sets `HERMES_VOICE=1` and does not open the mic (`methods_voice.py:627-648`). `voice.toggle off` stops a continuous recorder if one is running and turns TTS off (`640-648`). Action `tts` flips TTS (`660-664`). T1 already forces TTS off. Profile `thinking_sound` and `beep_enabled` are false (`VOICE_CONFIG.md:32-33`). Stop-phrase handling and `voice.status` / `voice.transcript` events exist only on the record path (`methods_voice.py:685-700`). The toggle handler does not rewrite the model prompt. Heartbeat and other turns still use the same `prompt.submit` path T1 described. With TTS off they are not a second voice.

After this track the client still needs `voice.toggle` `on` / `off` / `status`, and `tts` only to force Hermes TTS off. It does not need `wake.*` or `voice.record`.

**Paths that open a capture device today**

| Path | What opens the mic | Client caller |
|------|--------------------|---------------|
| `wake.start` (`methods_voice.py:449`) | `WakeWordDetector.start` opens the input stream (`wake_word.py:503-519`) | Arm on voice entry, gate open, reconnect (`SyncVoiceAndWakeAsync` at `VoiceController.cs:1696`, `OpenGateAsync` at `1496`) |
| `wake.resume` (`538`) | `start()` again (`wake_word.py:525-526`) | Resting resume |
| `voice.record` start (`703`) | `AudioRecorder` input stream (`voice_mode.py:718` area, blocks at `707`) | Every capture kind |
| `wake.feed` (`585`) | No local mic. Zola does not send it. `capture: local` is the profile (`VOICE_CONFIG.md:42`). | none |

`wake_word.enabled: false` stops `wake.start` from being the configured listener. It does not stop `voice.record`. Both are required: the profile key, and no client call.

**Profile change, for approval.** Template `zola-architecture/identity/VOICE_CONFIG.md` line 39, `enabled: true` → `false`. One key. Stable's live profile is not edited (promotion later). The dev profile is `%LOCALAPPDATA%\hermes\profiles\zola-dev\config.yaml`. `New-DevProfile.ps1` rebuilds the dev tree from the stable config. That is the wrong tool for one key on a profile that already has the test account. There is no existing one-key sync. **Flag:** approve a one-key edit of the dev profile's `wake_word.enabled`, done with Zola's dev serve closed, and not `New-DevProfile -Replace`.

**Evidence serve opened no capture device**

| Method | What it sees | What it misses |
|--------|----------------|----------------|
| Capture-endpoint audio session whose pid is serve's `python.exe` | A session that is open at the moment of the check | A session that opened and closed between polls |
| Hermes log lines `wake word: opening microphone` and `Silence detected` | Those log points if logging is on | A path that opens a stream and logs neither line |
| `wake.status` field `listening` (`methods_voice.py:573-574`) | The detector's own flag at the status call | A `voice.record` stream, which is a different object |
| Windows microphone capability-access times, per executable path | Start and stop recorded for that exe path. Serve's Hermes venv `python.exe` and the owner's venv `python.exe` are different paths | A use the consent store has not written yet, and any open that Windows does not record. The report treats a missing row as "not recorded", not as proof of absence |

Startup assertion: after voice sync, `wake.status` `listening=false`, and no capture session on serve's pid. The smoke keeps the capability-access record for the whole run and polls sessions on a short interval. A poll-only result is not a pass. A gap stays a gap.

### 3. Port list (PD-01)

No talk-over, barge-in, or AEC is ported. `pass_aec` and `pass` are not ported. Each ported file's header carries the source path and the SHA-256 below.

| Spike source | SHA-256 | Becomes | Left behind |
|--------------|---------|---------|-------------|
| `wasapi/capture.py` | `f6010bd9307d2ea674382ed4a33968cb476a36a673d79b88ada82c715e11ae9c` | `speech-owner/wasapi/capture.py` | Loopback mode. Filling timeline gaps with zeros (`capture.py:20-21`, `358`). A gap on audio the capture keeps is `capture_failed(reason=discontinuity)`. |
| `listener/__init__.py` | `c28e5280ecf3770c26ca03aeb194aba0c3d6f6af1b223906871153efef41b1c2` | `speech-owner/listener/__init__.py` | AEC arguments, `during_speech`, replay. |
| `listener/gate.py` | `f1b7d5915448d37ebec073293126d3a58f5e06c224db549b95d3f5b5dc27d601` | `speech-owner/listener/gate.py` | Modes `pass_aec` and `pass`. Only the fail-closed block remains, and the pre-roll rule in item 7 is the one that decides the first kept sample. |
| `listener/vad.py` | `b1e495e0122022702fd817993e39ba6d1a66a7a0d64d69bb4ee611e0172c4e1b` | `speech-owner/listener/vad.py` | — |
| `listener/boundary.py` | `47fc070c625852d99cd9029d8434d2ac531febd6d7f4dd7ebab9a6e22a08bacf` | `speech-owner/listener/boundary.py` | The 800 ms dataclass default. The frozen silence is 300 ms (`config_frozen.json` `vad_min_silence_ms` and `split_silence_ms`). |
| `listener/continuation.py` | `d41bb1dec83ddff4b4d287a2594ad755c7aeacd77de06bb13aa100bac7bc2f21` | `speech-owner/listener/continuation.py` | Scoring clocks. The commit action waits for the item 8 decision. |
| `listener/stt.py` | `899c2cf1f5e8403afca974e51658824e5c16490c608538c97a3467091716eef1` | `speech-owner/listener/stt.py` | B0, S2, faster-whisper, `--fetch`, Hugging Face. S1 and S3 only. |

Not ported: `listener/aec.py`, `listener/late_handoff.py`, `talkover.py`, harness, replay, scoring, `common/connection_guard.py`. `wasapi/comdefs.py` is already in the owner from T1.

The freeze file `runs/phase2_eval/freeze_code_bind.json` records a listener-set SHA `0db39de6…`. That is the set hash at PHASE3-3, not the current per-file hashes. Headers use the current file hashes above.

### 4. Models and packages (PD-03, G-INSTALL)

**Source proposed: copy, no network.** STT and VAD from `speech-spike-2\models\`. Wake model from the Hermes cache already on this PC. The developer chooses. Nothing is copied or installed until this STOP is approved.

Runtime files, matched to `models\sha256.json` or hashed from the cache in this phase:

| Role | File | Bytes | SHA-256 |
|------|------|------:|---------|
| VAD | `silero_vad.onnx` | 643854 | `9e2449e1087496d8d4caba907f23e0bd3f78d91fa552479bb9c23ac09cbb1fd6` |
| S1 Zipformer | `encoder-epoch-99-avg-1-chunk-16-left-128.int8.onnx` | 70108816 | `5022b2eca5b19d1bc104fcf33e26bc32604b7df553cd2e1f62e31dc7b05e9c87` |
| S1 | decoder fp32 (S1 keeps the decoder fp32, `stt.py:179`) | 2093080 | `85914f840b71110487ece7a30ebd0bd4b8fb5c2623215bba3aa5ab4c138fc591` |
| S1 | joiner int8 | 259416 | `abd5e30f3f16fc510605c6029dba33f10e4386bd75c5bdc30cf94076864db10d` |
| S1 | `tokens.txt` | 5048 | `49e3c2646595fd907228b3c6787069658f67b17377c60aeb8619c4551b2316fb` |
| S3 Parakeet | `encoder.int8.onnx` | 652282309 | `92a10bd9c23936ea0566c29f963bc57c2a5df4261b6a8921c39abea66557ca8b` |
| S3 | `decoder.int8.onnx` | 7257753 | `4d097bae3bac5c96018d5293ba39f1b657296102b142affda40378f38b020f41` |
| S3 | `joiner.int8.onnx` | 1739080 | `77a29f3e5ac7d37074e0af465391b80f314015d5b97f0f90c6c7767f1d56f428` |
| S3 | `tokens.txt` | 9384 | `ec182b70dd42113aff6c5372c75cac58c952443eb22322f57bbd7f53977d497d` |

Archives, READMEs, test wavs, and the faster-whisper bins are not copied. Hashes are the `sha256.json` rows for those files.

**Wake model.** Hermes loads the non-int8 encoder, decoder, and joiner (`wake_word_engines.py:210-218` glob `{part}-*[!8].onnx`), plus `tokens.txt` and `bpe.model`. The phrase is tokenized at runtime (`191-203`). `keywords.txt` in the cache is not the file the engine uses. Sensitivity 0.6 becomes `keywords_threshold` `0.05 + 0.4 * 0.6 = 0.29` (`208`). Phrase `hey zola`, `profile_routing: false` (`VOICE_CONFIG.md:41-46`).

Copy from `%LOCALAPPDATA%\hermes\profiles\zola\cache\wakewords\sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01\`:

| File | Bytes | SHA-256 |
|------|------:|---------|
| `encoder-epoch-12-avg-2-chunk-16-left-64.onnx` | 12174219 | `063fbc1aeae8a9b574607a331a00e60371846ef9eaa3c1d9ea48176665dfc693` |
| `decoder-epoch-12-avg-2-chunk-16-left-64.onnx` | 1063189 | `f61ebd3eed3773a44d088d53dfae92dbb6aec4839f4dcaee2d402414741663a3` |
| `joiner-epoch-12-avg-2-chunk-16-left-64.onnx` | 642462 | `0d7a37e749d8055223029318d6ffae82db1dae2d315d0892a68ba5dad17c1d2d` |
| `tokens.txt` | 5006 | `fd2ded4050a55d2b1578870ba8697d02371980217806b7558bd0a5cc60f3ba53` |
| `bpe.model` | 244837 | `c8a2a0129c4ab8e463164c142f82d25649661b122c8cd0b7aab5c9e80b90ad24` |

The owner builds the keywords file in memory from those two text files and the phrase. It does not read the Hermes tree at runtime.

**Models folder.** `%LOCALAPPDATA%\ZolaSpeechModels\`. Outside the repo and outside both `ZolaClient` and `ZolaClient-dev` data roots. After the copy, the setup script sets the files read-only. Both roles run as the same user, so the share is this folder plus the manifest, not a second ACL identity. Manifest file `manifest.json`: array of `{path, bytes, sha256}` for the files above. Owner start hashes each file. A missing file or a mismatch sets listening down and does not download.

**Packages, added to the existing owner venv** (`setup.ps1`, `%LOCALAPPDATA%\ZolaSpeechOwner\venv`). Not the Hermes venv. Not system Python.

| Package | Version | Why |
|---------|---------|-----|
| `sherpa-onnx` | 2.0.1 | KWS, Silero VAD, Zipformer, Parakeet. Spike lock. |
| `sherpa-onnx-core` | 2.0.1 | Wheel the spike lock pulled in with sherpa. |
| `onnxruntime` | 1.32.0 | Spike lock. Confirm at install whether sherpa already embeds it. If the install pulls a different onnxruntime, stop and report it. Do not take a newer version to make it resolve. |

`numpy==2.5.5` and `comtypes==1.5.0` are already in the owner. Not added: `faster-whisper`, `ctranslate2`, `pywebrtc-audio`, `torch`, `silero-vad`. Wheel byte sizes are recorded when the approved install runs.

**Failure wording for Brian.** Voice row: `Listening is down`. One conversation line: `I can't hear you right now. You can still type.` Speaking continues. The owner log carries `listening_down reason=model_manifest` and the path. No transcript and no audio.

**Test failure when the folder is missing or mismatched:** `model manifest mismatch or missing: %LOCALAPPDATA%\ZolaSpeechModels`. The model-backed tests fail. They do not skip.

### 5. IPC additions

Same pipe, same `v: 1`, same 65536-byte line cap, same current-user ACL (`speech-owner/ipc.py:11`). Ids are `(generation, id)` with the owner generation from `owner_ready`. The client never blocks the pipe read. Malformed or oversize: reject, log `kind`, `bytes`, and `id` only.

Client → owner:

| Message | Fields | Limit and order |
|---------|--------|-----------------|
| `open_capture` | `capture_id`, `kind` (`Wake`, `Manual`, `FollowUp`, `EchoReopen`, `Clarify`), optional `clarify_id`, `wake_id`, `reply_id` | Ids only. `reply_id` is the reply or clarify line whose `safe_to_listen` opened a FollowUp or Clarify, so the timeline can join them. One outstanding capture. A second `open_capture` gets `busy` or `refused`. |
| `cancel_capture` | `capture_id`, `reason` | Reason is a short token, not text. |
| `wake_arm` / `wake_disarm` / `wake_pause` / `wake_resume` | generation only | Matches the T0 names. Pause while not Resting, including her playback. |

Owner → client:

| Message | Fields | Notes |
|---------|--------|-------|
| `capture_ack` | `capture_id`, `result` = `accepted` \| `busy` \| `refused`, `reason` | Sent for every `open_capture`. The client waits for this, not a timer. |
| `wake_detected` | `wake_id`, `t_keyword_end` as raw QPC ticks | No phrase text. |
| `capture_accepting` | `capture_id`, `t_audio_start` ticks | This is the Accepting signal. |
| `capture_candidate` | `capture_id`, `text`, `timings`, `stt_info` | `text` max 8000 characters. `stt_info` is engine id (`s1` or `s3`), durations, and counts. One candidate per capture id. |
| `capture_ended` | `capture_id`, `reason` | Reasons in item 9. |
| `capture_failed` | `capture_id` or `none`, `kind` | `kind` is the failure token. |
| `mic_state` | `state` = `open` \| `lost` \| `reopened`, `device_ref` | `device_ref` is an endpoint id, not a friendly name that could be confused with speech. |

Partials stay in the owner. The HUD has no live transcript (`ZolaDisplayState.cs` shows Listening, not words).

Ordering for one capture: `capture_ack` `accepted`, then `capture_accepting`, then at most one `capture_candidate`, then `capture_ended`. A failure sends `capture_failed` and no candidate. A message for another generation or another id is dropped and logged.

### 6. Wake flow

The owner detects the keyword and sends `wake_detected`. It keeps audio after `t_keyword_end` for **2.0 s**. The client applies today's rules (lock, Text mode, Resting, one capture). If it wants the capture, it sends `open_capture(kind=Wake, wake_id)`. If it sends nothing, the owner discards the hold at 2.0 s. KWS pauses for that hold, with the same **2.0 s** retrigger cooldown as `_FIRE_COOLDOWN_SECONDS` (`wake_word.py:32`). A second keyword during the hold does not create a second hold.

**Start rule, not yet measured.** Too early includes the end of the wake phrase. Too late drops the next word. The spike artifacts do not label the acoustic end of the wake phrase, and this phase does not transcribe the recordings. The measurement waits until the model copy is approved, then runs on the local files in item 15. It reports the detector's end against a forced-alignment boundary of the wake phrase and the next word: offset, median, worst, paused and continuous separately. No transcript text goes into the doc.

**Proposed rule until that measurement is approved:** the first kept sample for a Wake capture is the detector's reported end, combined with the pre-roll formula in item 7. No fixed offset. The smoke counts both failure modes separately. Any offset or "Zola"-trim after the measurement needs approval.

During playback and during an open capture, KWS stays paused, matching Resting. The client still ignores a `wake_detected` that arrives anyway.

### 7. Pre-roll

The first kept sample's capture time is

`max(request_time − 500 ms, end_of_last_playback_bout + 220 ms + clock_margin, wake_start_rule for Wake)`

`end_of_last_playback_bout` is the render stream's last played frame on the device clock (T1 drain), not the client event. `clock_margin` is the measured render-to-capture uncertainty from item 12. It is not known yet. The tests take the measured bound as an input. They do not use a made-up constant as if it had been measured.

Worked case: a FollowUp request at `safe_to_listen` + 0.5 s is drain + 0.72 s, so `request_time − 500 ms` is drain + 0.22 s. That sits on the 220 ms tail. The test drives fake-mic and playback timestamps, including jitter up to the measured bound, and asserts no kept sample has a capture time before `end_of_last_bout + 220 ms`.

The endpoint's own onset pad is a different number: `EndpointConfig.pre_roll_ms` defaults to 300 (`boundary.py:41`). The capture rule above is the 500 ms one. Both stay, and the capture rule wins on the first sample. **Flag** if those two pads should be one number.

**Manual during playback.** The button does nothing while `Speaking` is true (item 1). A manual capture just after the bout uses the same formula. There is no wake term.

**Playback that starts after Accepting.** Today a proactive line waits: the gate returns `capture` and the capture continues (item 1). The owner keeps that. On top of it, if any of her frames are submitted to the render stream while a capture is Accepting, the owner ends it with `capture_failed(reason=playback_overlap)`, discards the buffer, and emits no candidate. A candidate already in flight for that id is stale and the client drops it.

### 8. Endpoint and merge — unresolved

The spike's commit is not a Hermes submit.

`continuation.py` emits `would_submit_provisional` when an utterance ends (`132-134`). `poll` emits `would_submit_commit` only after `merge_s` (2.5 s) from `speech_end_ns`, and it does not commit while a resume is in progress (`148-156`). A resume within the window cancels the provisional and merges the text (`87-116`). `_commit_provisional` copies `t_commit_s` from `t_provisional_s` (`142`). The logged commit time is the provisional time. The commit event itself waits out the window.

PHASE3-3 recorded endpoint median **0.32 s** on `t_provisional`, and U9 cut-offs **0/3** after the hold-on-`speech_start` fix (`SPEECH-SPIKE-2_Progress.md` around the PHASE3-3 table). That 0.32 s is the provisional. It is not a turn submitted to Hermes.

Three terms, kept apart:

- **provisional:** the owner thinks Brian may have finished (0.3 s of silence).
- **committed:** `TranscriptAdmission` admitted it and the client submitted it to Hermes.
- **acted on:** Hermes has started generating, she has started speaking, a tool has started, or the turn is in history.

| Option | What Brian gets | stopped → committed | Mid-thought 1.5 s pauses | What cannot be undone |
|--------|-----------------|---------------------|--------------------------|------------------------|
| (a) Commit at the provisional end. On resume, `session.interrupt`, then commit the merged text. | A reply can start at about 0.3 s plus the final STT, then get cut off and replaced if he continues. | About 0.3 s plus S3 time. This is the option that can meet ≤ 1.2 s. | The scripted pauses split unless the interrupt lands before she acts. PHASE3-1 split 3/3 when the commit was not held. | The user message is staged at the start of the turn (`turn_context.py:543-565`). `session.interrupt` cancels the live turn and denies pending approvals (`methods_session.py:1995-2023`, `session_lifecycle.py:403-432`). It does not remove that user message. A tool that already ran is not rolled back. An email send is in that set. She may already be speaking. A merged resubmit is a second user message. "Approved. Send it." and then more words is the bad case. |
| (b) Hold until the 2.5 s window closes. This is what the spike's `poll` does. | She waits the window after he stops. A pause inside 2.5 s stays one turn. | About 2.5 s plus S3 time. The ≤ 1.2 s mark does not apply. The spike's 0.32 s was the provisional. | 0/3 on the PHASE3-3 rule, if resume is taken at speech start and the commit waits. | Nothing is submitted during the window, so nothing from that turn has been acted on. |
| (c) Shorter hold when silence simply continues, and the 2.5 s window only after speech starts inside it. | A clean stop is faster than 2.5 s. A real pause is protected only up to the short hold. | A 1.8 s hold plus S3 misses 1.2 s and still covers a 1.5 s pause. A hold under 1.2 s splits those pauses. | Depends on the hold. The smoke pause is about 1.5 s. A hold at or under 1.5 s splits it. | Same as (a) for whatever was committed before he resumed. |

**Recommendation, not a decision:** (b). It is the spike's real commit, it is the option that kept mid-thought pauses in one turn, and a committed turn can already have been spoken, stored, or sent. The plan's ≤ 1.2 s figure stays on the provisional measurement unless the approved option can meet it for a real submit.

Items 9–15 are written so each option can be dropped in. The resume-within-2.5 s test is written after the verdict.

### 9. Every way a capture ends

Default for a failure: no candidate, nothing admitted, no half utterance. When the mic is open again, wake and the mic button work. Only a natural end of the **current** capture id and generation can become `TranscriptReady`.

| End | Owner emits | Client does |
|-----|-------------|-------------|
| Natural end | `capture_candidate` then `capture_ended(reason=endpoint)`. (a) sends the candidate at the provisional end and a replacement only after interrupt. (b) and (c) send the candidate when the hold expires. | `CaptureLifecycle` → `TranscriptAdmission.Decide` → `TranscriptReady` on Admit. |
| No speech before 15 s | `capture_ended(reason=no_speech)` | Same as today's idle follow-up: cancel the window, no notice. The third in a row still shows "No speech heard". |
| Maximum length 120 s | `capture_candidate` of the audio up to the cap, then `capture_ended(reason=max_length)` | Today's recorder transcribes on the cap (`voice_mode.py:687-688`). One candidate. **Flag** if this should fail closed instead. |
| Client cancel | `capture_ended(reason=cancelled)` after discarding audio. No candidate. | Lifecycle Cancelled. A late candidate for that id is dropped (`TranscriptAdmission.cs:83-85`). |
| Stop speaking | `cancel_capture` if one is open. Her playback stops as today. | Follow-up is not armed (`2032-2039`). |
| Mic button | Second press is `cancel_capture`, except while transcribing, which finishes (`1941-1944`). | Same as today. |
| New turn, typed or otherwise | `cancel_capture(reason=turn_start` or `typed_submit)` | `OnTurnStarted` / `OnTypedSubmit` (`1951-1963`, `2085-2090`). |
| Wake during capture | No new capture. KWS is paused. | `wake ignored` when not Resting (`4431-4435`). Busy Wake is rejected (`CaptureLifecycle.cs:560-562`). |
| Proactive line | The line waits. The capture is not cancelled (item 1). | Gate reason `capture`. |
| Her audio submitted while Accepting | `capture_failed(reason=playback_overlap)` | Drop any in-flight candidate for that id. No admit. |
| Text mode | `cancel_capture`, `wake_disarm` | `EnterTextModeAsync` (`1868-1885`). |
| Lock (S32) | `cancel_capture`, `wake_disarm` | `CloseGateAsync` (`1409-1463`). |
| Clarify expired or cancelled | `cancel_capture` if that clarify id is current | No admit (`TranscriptAdmission.cs:98-103`). No echo reopen. |
| STT or model failure | `capture_failed(reason=stt` or `model)` | Fail closed. Listening-down notice if the model stays bad. |
| Buffer overrun | `capture_failed(reason=overrun)` | No candidate. |
| Discontinuity or timestamp error on kept audio | `capture_failed(reason=discontinuity)` | Missing span logged as a gap. Not filled, not treated as silence. `AUDCLNT_BUFFERFLAGS_SILENT` is logged separately (`capture.py:295-300`). |
| Mic loss | `capture_failed(reason=mic_lost)`, then `mic_state(lost)` and `mic_state(reopened)` | No half utterance. Wake or capture restored to the gate's current state. |
| Default-device change | Same shape, `reason=device_change` | Reopen on the new default. |
| Owner crash or pipe loss | No candidate. The client sees the pipe drop. | Voice row and one line. Fail closed. |
| Owner restart, new generation | Messages with the old generation are ignored. | No admit. |
| Client reconnect to serve | `cancel_capture(reason=session_ready)` | `OnSessionReady` (`2093-2098`). |
| Late candidate after cancel | Owner should already have emitted none. If one arrives, the client drops it. | Logged, not `TranscriptReady`. |
| Duplicate or reordered event | Second candidate for the same id ignored. `capture_accepting` before `capture_ack` is logged and not applied. | Fail closed for that id. |

A Hermes `voice.transcript` that still arrives is logged and dropped. It does not enter `Decide`.

### 10. Client wiring

`capture_accepting` is the signal that today is Hermes `voice.status` `listening`. That is when the lifecycle becomes Accepting (`CaptureLifecycle.cs:336-338`, `689`). The HUD "Listening" label and presence mode stay on `CaptureOpen`, which is Accepting (`VoiceController.cs:451-460`, `ZolaDisplayState.cs:387-389`, `451`, `470-484`).

`capture_candidate` calls the same `OnVoiceTranscript` path into `TranscriptAdmission.Decide` (`TranscriptAdmission.cs:57-118`). Clarify id, Text mode, lock, echo, and the one-capture rule stay in that function and in `CaptureLifecycle`. The mic button and hotkey stay on `CanStartCapture` and `ToggleCaptureAsync`.

T0 capture and wake members on `ISpeechEngine` (`StartCaptureAsync`, `StopCaptureAsync`, `ArmWakeAsync`, `DisarmWakeAsync`, `PauseWakeAsync`, `ResumeWakeAsync`) are implemented by sending the item 5 messages. `HermesSpeechEngine` stays in the file for T3. The live constructor stops wrapping it (`OwnerSpeechEngine.Live.cs:5-7` changes). Proof it is unreachable: the live constructor no longer references it, and a check fails if `wake.start`, `wake.stop`, `wake.pause`, `wake.resume`, or `voice.record` appears in the built client outside `HermesSpeechEngine.cs`.

Listening down uses the Voice row and the one line in item 4.

### 11. Devices (SP-D15)

Capture on the default input, shared mode, RAW when `IAudioClient2.SetClientProperties` accepts it (`capture.py:117-134`). The spike's Part 1 probe on this Realtek array got an empty effects list in RAW (`SPEECH-SPIKE-2_Progress.md` around the RAW + Communications note). Phase 3 records whether RAW succeeded on that open (`raw_error` empty or the HRESULT). One failure does not silently continue as processed audio and call it RAW (`capture.py:184`).

Mic loss or a default-device change, mid-capture or while idle: discard, `capture_failed`, reopen on the current default into wake-armed or capture-open as the gate is now. Mic missing at start: listening down, the same sentence as a bad manifest, `reason=no_mic`. This PC has one input device, so the smoke cannot move the default. Those paths are fake-only. That is a smoke gap.

### 12. Timeline per capture

One clock. Owner and client each log `QueryPerformanceFrequency` at start. On Windows, `time.perf_counter_ns` and `Stopwatch.GetTimestamp` both read QPC (`speech-owner/common/clock.py:6-10`, `VoiceController.cs:3748-3750`). The smoke prints both frequencies and they must match.

Capture packets carry `IAudioCaptureClient` device position and QPC (`capture.py:9-18`). Render time stays `IAudioClock.GetPosition` (`wasapi/render.py:13`, `275-296`). After a reopen, the next packet's QPC is the new origin. The mapping uncertainty is the spread of (arrival QPC minus packet QPC) after subtracting the packet duration, measured on a short tone. Rules that compare render and capture add that spread as `clock_margin`.

Logged ticks, not milliseconds: keyword end, `wake_detected` received, `open_capture` sent, `capture_ack`, `capture_accepting`, first kept sample, VAD speech start, VAD speech end, provisional end, final, candidate sent, candidate received, `TranscriptReady`, turn submitted. Also dropped-frame count and STT time for partials and the final. The smoke reports Brian stopped → turn submitted (median, worst) and drain → capture accepting for follow-ups. Milliseconds appear only in the report.

### 13. Tests

Fakes: a mic with QPC timestamps, frame size, jitter, gaps, device loss, default change, and overrun; a playback timeline with played-sample times. Checks call the real owner code and the real `CaptureLifecycle` and `TranscriptAdmission`.

Owner suite floor is 31 (`tools/test-gate/floors.json`). It rises by the new tests. The new tests:

- pre-roll on the item 7 edge, with jitter up to the measured bound
- playback during Accepting → `playback_overlap`, no candidate
- discontinuity or a position jump on kept audio → `capture_failed(reason=discontinuity)`, gap logged as missing
- wake start rule, once approved, on paused and continuous fixtures: no leading wake-word residue and no missing first word
- one candidate per capture
- cancel → no candidate
- resume within 2.5 s, written for the approved item 8 option
- mic loss → `capture_failed`, then the right armed or open state
- overrun → `capture_failed`, no candidate
- 120 s cap → the item 9 outcome
- stale generation or wrong id ignored
- malformed and oversize messages rejected
- logs have no transcript text
- listener imports and calls no socket API
- manifest mismatch fails closed
- wake on synthetic gate audio with the real models. Missing models fail the test with the item 4 message. Brian's wavs are a separate local-only mark, not a gate input

Client checks, scripted `ISpeechOwner`:

- every item 9 row
- same `Decide`
- late candidate after cancel never reaches `TranscriptReady`
- a Hermes `voice.transcript` is dropped and logged
- clarify binding
- lock and Text mode drop the capture
- D7(a): a proactive `safe_to_listen` does not open a follow-up
- no `wake.*` or `voice.record` on the live path
- listening down → one notice, no capture

Existing checks that assert capture behaviour are the lifecycle and admission names in `Zola.Client.Checks/Program.cs`: `Starting+listening→Accepting`, `Starting+transcribing→Starting`, `Starting+idle→stay_Starting`, `Starting+cancel→Settled_unsent`, `Starting+late_tick→listening_timeout_first`, `Starting+start_busy→Settled`, `Starting+transcript→Settled_failclosed`, the Accepting, Cancelled, and Settled rows through `Settled+idle→Settled`, `cancel_then_forced_transcript_not_accepting`, `stop_nothing_then_next_admits`, and the Admission rows from `gated→drop` through `kinds_wake_manual_echoreopen_admit` (`Program.cs:116-366`, `922`, `933`). They drive `CaptureLifecycle` with the status string `listening`. They stay, with the same assertions. `capture_accepting` has to produce that same transition. None of them call Hermes. No check is deleted or weakened.

`client_checks` floor is 360. It rises by the new checks.

### 14. Files to change

| File | Expected change | Risk to T1 speech |
|------|-----------------|-------------------|
| `speech-owner/wasapi/capture.py` | new, from the spike | Shares COM with render. The capture callback must not take the render lock. |
| `speech-owner/listener/*` | new | None if it does not import the speaking engine. |
| `speech-owner/ipc.py` | new message types | A parse change can drop speech messages. Speech types stay as they are. |
| `speech-owner/owner.py`, `engine.py` | capture thread, wake, pre-roll | This is the speaking process. The callback must not wait on STT, VAD, the pipe, or a lock those hold. |
| `speech-owner/tests/test_owner.py` and new listener tests | the item 13 cases | — |
| `speech-owner/setup.ps1`, `requirements.lock`, `README.md` | approved pins and the model copy | — |
| `OwnerSpeechEngine.cs`, `OwnerSpeechEngine.Live.cs` | listening messages; stop wrapping `HermesSpeechEngine` | `safe_to_listen` and `stop` stay. |
| `VoiceController.cs` | `open_capture` / cancel instead of `voice.record`; `capture_accepting` instead of the listening status | Follow-up, Stop, echo, clarify, and the 0.5 s quiet stay. |
| `ISpeechOwner.cs` | capture and wake send helpers | — |
| `ZolaDisplayState.cs` | listening-down line only if the Voice row needs a new string | HUD Listening stays on Accepting. |
| `Zola.Client.Checks/Program.cs` and a new owner-fake check file | item 13 | Existing names stay. |
| `tools/test-gate/floors.json` | raised floors | — |
| `zola-architecture/identity/VOICE_CONFIG.md` | `wake_word.enabled: false` only | — |
| this progress doc | — | — |

Dev profile one-key edit is outside the repo and waits for approval (item 2). No `hermes-agent` edit. No stable profile edit.

### 15. Readiness

**Fixtures.** `spike recordings approved (local-only)`. Read in place. Not copied into the repo. Not quoted. The gate uses synthetic audio only. These files are the local-only set:

| SHA-256 | Duration | Path under `speech-spike-2\runs` |
|---------|----------|----------------------------------|
| `78895a803f9dafafeaf67a87e4dd1abb6080964d8d2fa5bf8471a0a507c27240` | 123.088 s | `LINES-1\mic_raw.wav` |
| `1262b5047e428b0e87ffa47ccba8408f804d7be4e6b5d77b43df9c5885a4e354` | 123.070 s | `LINES-1\mic.wav` |
| `bafdf9f6bbcad54378a6c9c0ca915b268b46794e715c00fab138b0e32334f51a` | 223.158 s | `LINES-2\mic_raw.wav` |
| `0c8663785e639162eec72eaacc5df2dd89e7123ec77a9c866becc385666070b1` | 223.130 s | `LINES-2\mic.wav` |
| `ca513bdc6210ff343ee02bf99b0d382383023fcf7d0cefb3582e1bcb6217b744` | 793.148 s | `PHASE3-1\mic_raw.wav` |
| `09c555969f87e481c51456d31e1b394c5dbc8354a67d1c9ec87be1d8c951246f` | 292.118 s | `PHASE3-2\mic_raw.wav` |
| `534553098bf6740ae48e022d47d44aa42265ca2c8b809520b279b28fe56c5e47` | 291.958 s | `PHASE3-3\mic_raw.wav` |

Other run wavs, including `played.wav` and `loopback.wav`, are not in this set.

**Models.** Dev smoke and the gate both read `%LOCALAPPDATA%\ZolaSpeechModels\manifest.json`. The copy in item 4 is how they get there. Missing or mismatched: `model manifest mismatch or missing: %LOCALAPPDATA%\ZolaSpeechModels`.

**Live email.** Brian, verbatim: the dev Zola test account is "Bebo" — that is the SENDER. The recipient is Brian: bkbailey76@gmail.com. Step 5 is confirmed. It is not a gap. The clarify answer in step 4 is "It's for Brian. Tell him the smoke test went well." Draft only. Step 5 says the recipient address, and "Approved. Send it." only if she reads that recipient back exactly.

**Smoke pass marks.** Scripted lines. Paused and continuous wake are separate.

- wake ≥ 9 of 10 at the seat, paused and continuous reported separately
- 0 false wakes in 10 minutes of room sound plus one long reply that says "Zola" many times
- opening word kept on ≥ 9 of 10 immediate answers
- mid-thought splits 0 of 3 at the scripted ~1.5 s pauses
- Brian stopped → turn submitted, median ≤ 2.0 s and worst ≤ 2.6 s
- 0 dropped frames, overruns, and discontinuities
- client under the 900 MB cold-rest gate

### Phase 2 verdicts (Brian, 2026-12-01)

Recorded verbatim, then the build rule that follows.

**1. Item 8.** Brian: "(c) ~1.8 s hold (Recommended)".

Build rule:

- Provisional end at 0.3 s of silence (frozen config). Nothing leaves the owner at provisional.
- First hold: commit when silence continues 1.8 s after speech end.
- If speech starts inside the hold: cancel the provisional, merge, keep listening. After any resume in the same capture, later holds are 2.5 s.
- Run the S3 final at the provisional end, in the owner, so the text is ready when the hold expires. On resume, discard it and re-run on the merged audio. The candidate is sent at hold expiry. If S3 isn't finished by then, send when done and log the excess (ticks).
- Exactly one `capture_candidate` per capture, sent only at commit. Hold values live in one config place, logged at owner start, and are tunable after the smoke.
- The "resume within 2.5 s" test is these semantics: resume inside 1.8 s → merge; second pause → 2.5 s hold; clean stop → commit at 1.8 s; no candidate before commit.

**2. Wake start rule.** Approved for building only: detector-reported end, no offset. Phase 3 measures it on the approved local recordings with S1/S3 token timestamps in memory. No forced-alignment package. No new install. Offsets and counts only, never text. Paused and continuous are reported separately at the Phase 3 STOP. The rule is final only after approval there.

**3. Install.** Approved as listed. Copy only, no download, to `%LOCALAPPDATA%\ZolaSpeechModels` with `manifest.json`. Packages `sherpa-onnx==2.0.1`, `sherpa-onnx-core==2.0.1`, `onnxruntime==1.32.0` into the owner venv only. If the resolver pulls a different onnxruntime, stop and report. The wake model is copied once, read-only, from the stable profile's wakewords cache. Read nothing else in that profile.

**4. Profile.** Template `wake_word.enabled: false` approved. The one-key dev-profile edit is approved with dev Zola closed. Save a timestamped backup of `config.yaml` beside it first, and show the before/after diff of that single key. Do not run `New-DevProfile -Replace`. Stable profile untouched.

**5. Max length.** Approved: one candidate at the 120 s cap, matching today.

**6. Pads.** Keep both (capture pre-roll 500 ms, endpoint onset pad 300 ms). STT input for any segment never starts before the capture's first kept sample. A test covers the case where the 300 ms pad would cross the item 7 boundary and must be clamped.

**7. clock_margin.** Measure end to end in Phase 3 before the pre-roll tests take a bound. The owner harness, not Zola, plays a short tone burst through the owner's render stream at about 25% volume and captures with the mic, at least 20 bursts. For each burst, render drain time versus the last capture sample where the tone is above the noise floor. Report median and worst. Also report each side's QPC pairing spread. `clock_margin` is the measured end-to-end overshoot past the 220 ms tail (0 if none) plus the pairing spread. If any burst is still audible past drain + 220 ms, stop and report. That is a T1 tail finding. Tone only, no Cartesia. Tell Brian before the beeps start.

**8. Item 10.** Keep the built-client search. Add a behaviour check: the live engine with a recording fake `ChatSocket` goes through a scripted session (wake, follow-up, clarify, Text mode, lock, reconnect, owner restart) and sends zero `wake.*` and `voice.record` RPCs. The behaviour check is client wiring, so it lands in Phase 4. Phase 3 records the requirement.

**9. Item 13.** Mapping `capture_accepting` onto the existing "listening" transition inside the client is accepted for T2 (T0's known limitation). Note it for T3.

**10. Live email.** Brian: the dev Zola test account is "Bebo" — that is the SENDER. The recipient is Brian: bkbailey76@gmail.com.

- Smoke step 5: "Hey Zola, draft an email to Brian at bkbailey76@gmail.com saying the listening test worked." She reads it back, including the recipient. Only if the recipient is exactly right: "Approved. Send it." If the recipient is wrong: "Don't send it," and record it.
- Brian confirms it arrived, and that the From is the Bebo test account, not his own.
- Smoke step 4 clarify answer: "It's for Brian. Tell him the smoke test went well." Draft only.
- Step 5 is confirmed. It is no longer a gap.

Phase 3 STOP also reports the tone-burst results, the wake-offset measurement, owner memory with all models loaded (RSS, idle and while transcribing), and the S3 time per final on the local recordings.

### Approval asked at this STOP

Superseded by the verdicts above.

### Cartesia characters sent

0.

### Key-string search

Searched this progress doc and the Phase 2 command output for key-like tokens (a provider key prefix, a bearer header, and the Cartesia key filename). **0 hits.** No key file was opened.

### Spike folder listing at the end of Phase 2

Recomputed with the Phase 1 method after this section was written. File count **6595**. Fingerprint `018c69e8a11d3dd8f2fa9a3902686499988135f696c5d7a0542e81dbece0d018`. **Unchanged.** `hermes-agent` still detached at `345cd2b057a452236de401d3534b8502a7465e8d`, porcelain empty. Live checkout still `main` @ `e7f0ed9`, porcelain empty.
