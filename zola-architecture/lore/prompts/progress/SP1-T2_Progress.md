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
| 3 Install and owner listening | STOP | Clean rerun worst contiguous decay 1.441 s, above 400 ms. No pre-roll floor proposed. Tail not changed. Feat commit not made. |
| 4 Client wiring and Hermes disarm | not started | |
| 5 Review fixes | not started | |
| 6 Dev smoke, run 1 | not started | Brian present |
| 7 Smoke fixes and targeted rerun | not started | |
| 8 Commit, merge and closeout | in progress | Proceed after 7b items 1–3 |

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

## Phase 3 review — not a pass (Brian, 2026-12-01)

NOTE FOR THE RECORD (Brian, verbatim in substance): during the first tone run he didn't know it was running and was not quiet. Stable Zola was also running. Run 1's two outliers are unexplained. They are not evidence for or against the tail.

The listening feat commit stays unmade until the STOP after the rerun below.

## Phase 3 — STOP on the tone measurement

The listening code is in the worktree and the owner suite passed. The acoustic measurement did not clear the 220 ms tail, so `CLOCK_MARGIN_NS` is still unset and the feat commit was not made. The 220 ms tail was not lengthened.

### Install

Owner venv only. Resolver result: `sherpa-onnx==2.0.1`, `sherpa-onnx-core==2.0.1`, `onnxruntime==1.32.0`. Transitive packages that came with those pins: `flatbuffers==25.12.19`, `protobuf==7.36.2`. `sentencepiece` was not installed. The keyword line is the BPE token sequence Hermes already produces for the configured phrase, written into the spotter at runtime.

Models were copied, not downloaded, to `%LOCALAPPDATA%\ZolaSpeechModels` with `manifest.json`. 14 files, hashes checked after the copy, then marked read-only. The wake files came from the stable profile's wakewords cache and nothing else in that profile was read. The manifest test hashes the real folder and fails if it does not match.

### Profile

`zola-architecture/identity/VOICE_CONFIG.md` `wake_word.enabled` is now `false`. The first look used `%LOCALAPPDATA%\hermes\profiles\zola-dev\config.yaml`, which is not the dev profile. The dev build's profile is `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev`. See the review section for the one-key edit. `New-DevProfile -Replace` was not run. The stable profile was not opened.

### Owner suite

54 tests passed, 0 failed, 2.606 s. `tools/test-gate/floors.json` `speech_owner.min_passed` is 54. The full gate was not run. The pre-roll test uses an injected margin. It does not treat the room measurement as a bound.

### Tone bursts

Owner harness, not Zola, not Cartesia. 24 bursts of a 40 ms 1 kHz tone on the owner render stream. Session volume set to 0.25. System master volume was not changed. Capture was the default mic, RAW accepted, 16 kHz. Stable Zola was running, so the room was not isolated.

The detector is energy in a 1 kHz band, threshold 8 times the preamble median. A burst counts as past the tail when the last window above that threshold is later than drain + 220 ms.

| Item | Value |
|------|-------|
| Bursts heard | 24 of 24 |
| Median gap, drain to last above-band window | 200.836 ms |
| Worst gap | 870.677 ms |
| Median overshoot past drain + 220 ms | −19.164 ms |
| Worst overshoot | 650.677 ms |
| Bursts still above the band after drain + 220 ms | 2 |
| Capture QPC pairing spread | 26.754 ms (3192 packets) |
| Render QPC pairing spread | 0.087 ms (552 reads) |

Two bursts are past the tail. That is the T1 tail finding from the Phase 2 verdict. `clock_margin` was not filled in.

### Wake offset

KWS on the seven approved local recordings, hashes checked before the run. Detections: 0 on every file. Paused: 0. Continuous: 0. The paused cut is a gap of 400 ms or more from the phrase-token end to the next token start. No detection reached that comparison. Offsets were not invented. The detector-end start rule stays provisional until a later approval.

### Memory and S3 time

Recording process, Silero + KWS + S3 held, S1 not loaded in that process:

| Item | Bytes |
|------|------:|
| RSS after load, before the files | 783351808 |
| RSS peak while the finals ran | 949608448 |
| RSS after the files | 937349120 |

A second process held Silero, KWS, S1, and S3 and slept 3 s. RSS 894455808. Process CPU over that sleep was 0.198 of one core.

S3 time is per VAD segment (0.3 s silence, 0.16 s minimum speech), not per file. Times only.

| File | Seconds | Finals | Median s | Worst s | Sum s |
|------|--------:|-------:|---------:|--------:|------:|
| LINES-1 mic_raw | 123.088 | 18 | 0.215 | 0.490 | 3.938 |
| LINES-1 mic | 123.070 | 19 | 0.169 | 0.466 | 3.885 |
| LINES-2 mic_raw | 223.158 | 36 | 0.132 | 0.370 | 5.778 |
| LINES-2 mic | 223.130 | 35 | 0.171 | 0.354 | 6.588 |
| PHASE3-1 mic_raw | 793.148 | 38 | 0.279 | 0.575 | 11.086 |
| PHASE3-2 mic_raw | 292.118 | 60 | 0.250 | 0.925 | 19.278 |
| PHASE3-3 mic_raw | 291.958 | 45 | 0.217 | 0.901 | 12.707 |

### What is not in this phase

The client behaviour check (scripted session, zero `wake.*` and `voice.record`) is still Phase 4. Mapping `capture_accepting` onto the existing listening transition is accepted for T2 and is not wired yet. It is noted for T3.

### Spike folder and other trees

Recomputed after the tone run and the recording measurement. File count 6595. Fingerprint `018c69e8a11d3dd8f2fa9a3902686499988135f696c5d7a0542e81dbece0d018`. Unchanged. `hermes-agent` still `345cd2b057a452236de401d3534b8502a7465e8d`, porcelain empty. Live checkout still `main` @ `e7f0ed9`, porcelain empty.

### Key-string search

Searched this progress doc for key-like tokens. 0 hits. No key file was opened. Cartesia characters sent: 0.

## Phase 3 review measurements (2026-12-01)

The feat commit is still unmade. T1's 220 ms tail and `safe_to_listen` were not changed. No pre-roll floor is proposed.

### Tone rerun

Brian was told on screen before any beep, and asked to close stable Zola and stay silent. `Test-ZolaRunningForGate` then reported none. Owner harness only. 50 bursts at session volume 0.25, then 20 at 0.40. 40 ms, 1 kHz, at least 1.5 s apart. System master volume was not changed. Capture RAW, 16 kHz.

Contiguous decay is the end of the above-threshold run that starts at the burst, allowing gaps under 20 ms. Later runs are isolated events. Window 10 ms, hop 5 ms.

| Volume | Heard | Isolated events | Median s | p90 s | Worst s |
|--------|------:|----------------:|---------:|------:|--------:|
| 0.25 | 50 of 50 | 62 | 1.421200 | 1.431269 | 1.440957 |
| 0.40 | 20 of 20 | 0 | 1.421078 | 1.421283 | 1.431207 |

Worst contiguous decay is 1.441 s, which is past 400 ms. Stop. No floor value is proposed. `CLOCK_MARGIN_NS` stays unset. `_first_kept` is unchanged.

The 1.42 s figure sits on the 1.5 s spacing. Three extra bursts, same volume 0.25, locate the energy. Drain is 58–59 ms after the write. The mic peak is 112–122 ms after that drain. After the peak, one burst was still above the threshold at 1.2 s, and the other two had loud returns at 0.4–1.2 s. Those returns are the isolated events. This rerun does not repeat run 1's ~200 ms median.

Delay split, from the driver and from those three bursts. The 40 ms tone is not part of decay minus drain, because drain is the clock time of the last tone frame. `GetStreamLatency` reported 0. Device period is 10 ms (minimum 3 ms). The client buffer is 48000 frames, 2.0 s at 24 kHz. That is the buffer size requested, not the measured delay. Write-to-drain is ~59 ms, so about 19 ms of that is after the 40 ms tone, in line with two device periods. The mic peak is ~120 ms after the clock. That remainder is the path the stream-latency call did not report: hardware buffer, any APO, the speaker, the air, and capture. The analysis window can add up to 10 ms. The render endpoint property that disables enhancements is absent (type empty). It was read and not changed, so enhancements are not marked disabled.

### Which time the pre-roll compares

`_first_kept` compares the engine's `request_ns` and `playback_end_ns` with the capture packet's `t0_ns`. Both engine times are `now_ns()` (perf_counter). `playback_end_ns` is stamped in `engine.py` when drain is observed. Packet `t0_ns` is the device QPC from `GetBuffer`, except a timestamp-error packet, which uses arrival minus duration. Arrival jitter is `mapping_lag_ns`. It is not an input to `_first_kept`. The spread of perf_counter against QPC on this run was 10.4 µs (min −9800 ns, max 600 ns). That is the uncertainty of the clocks the rule actually compares. The 26.8 ms arrival spread is not part of it.

### Wake audio

On the seven approved recordings, every file is already 16 kHz. S3 over each file's VAD segments found the phrase in 0 segments (18, 19, 36, 35, 38, 60, 45 segments). After `read_wav` stopped resampling and the spotter was given the file's own rate, keyword detections were 0 on every file. The earlier miss was not linear interpolation.

New recording, outside the repo, not committed. `%LOCALAPPDATA%\ZolaSpeechFixtures\wake_brian_2026-12-01.wav`. SHA-256 `f05aee38c36ec6935637cb60772d7b3ca9fca05664ce61f60e4295b464c73d09`. Duration 86.998 s. Owner capture, 16 kHz, RAW. No transcript was written.

| Set | Detections | Leading name after the detector cut | Following word lost | Detector minus phrase-token time | Next-word time minus detector |
|-----|------------:|-------------------------------------:|--------------------:|----------------------------------:|------------------------------:|
| Paused | 9 of 10 | 0 of 9 | 0 of 9 (2 too short to score) | median 0.480 s, worst 0.500 s | median −0.240 s, worst −0.260 s |
| Continuous | 3 of 10 | 0 of 3 | 3 of 3 | median 0.500 s, worst 0.580 s | median −0.340 s, worst −0.420 s |

The detector-end cut did not leave a leading name. On the continuous detections it dropped the following word every time. The next word's token time is a median 340 ms before the detector end (worst 420 ms). Proposed for approval, not applied: start about 450 ms before the detector end, then drop a leading name if the first tokens are the name. The detector-end rule stays provisional until that approval.

### Dev profile

Dev serve does not use the stable profile. `ClientPaths` sets the dev profile name to `zola-dev` and the folder to `hermes-dev`, so the directory is `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev` (`ClientPaths.cs` lines 28–37). `HermesProcessManager` passes that name as `-p` and sets `HERMES_HOME` to that directory (lines 244–245 and 253). No dev process was running. The one-key edit was applied there. Before: `wake_word.enabled` true. After: false. One line differed (line 33). Backup beside the file: `config.yaml.20261201-102309.bak`. The stable profile was not opened.

### Idle CPU

Owner process, keyword spotter only, 60 s at the live 16 kHz rate. Silence fed to the spotter: 0.109 of one core. Room audio from the owner capture path: 0.886 of one core. Hermes serve was not running (one-build detector none, no serve process). No earlier serve CPU figure was found in the client logs, so there is no comparison. The spotter is constructed with `num_threads=1` and provider `cpu`. The constructor has no intra-op spinning argument. Nothing was changed.

### Owner suite

54 tests passed, 0 failed, 2.183 s. The pre-roll test is unchanged because no floor was proposed.

### Spike folder

Same method as Phase 1. File count 6595. Fingerprint `018c69e8a11d3dd8f2fa9a3902686499988135f696c5d7a0542e81dbece0d018`. Unchanged.

### Key-string search

Searched this progress doc again after this section. 0 hits. No key file was opened. Cartesia characters sent: 0.

## Wake bar (Brian, 2026-12-01)

Brian, verbatim: "in most cases, I have to use the wake word more than once in the current set up. This can't be worse than that."

That sets the T2 wake bar. The owner must be at least as good as today on every measure. The item 3 stop still stands: no pre-roll floor was proposed, and the 220 ms tail is unchanged. The live target is still at least 9 of 10. Matching today's misses is not a pass.

### Why a repeat shows up in today's logs

Read-only. Stable client `voice-timeline.log` and stable serve `agent.log` (profile `zola`). Window: 2026-11-17 10:53 local through the last client line, 2026-12-01 10:20 local. Fields only. No transcript text.

Serve logged `wake.detected: emitting` 8 times. The client logged `wake.detected` 8 times. Each pair is the same event: the clocks differ by 0.003–0.012 s. All 8 client detections were followed by a Wake capture `Settled → Starting`. None was `wake ignored`. None was `gate refuse: wake.detected`. No second `wake.detected` followed within 10 s, on the client or on the serve. Accepted 8. Ignored by client state 0.

A true acoustic miss writes no event. These logs cannot count those. That half is the recording measurement: the seven approved files had 0 detections, and the new recording was 9 of 10 paused and 3 of 10 continuous.

Client-state ignores are not a large share of this window, so this is not an item-9 stop and no state was changed. The ignore line, when it happens, is `VoiceController.cs` 4431–4435, and the state word comes from `DescribeBusyState` at 4478–4505 (`text`, `capture`, `turn`, `speaking`, `follow-up`, `not-resting`). Lock and sleep refuse earlier at 4426–4428 (`gate refuse: wake.detected`, written at 1627). `Resting` is 497–511. None of those ignore lines are in this window.

### Was the detector listening during Resting?

Same window. Counts and times only. Resting is the client snapshot (`mode=voice`, available, session, backend, and not turn, speaking, capture, or follow-up). A Resting snapshot is held until the next snapshot. If that next snapshot is still Voice mode, the hold counts. If the next snapshot is text mode, the hold is not counted, because the log does not say when Voice mode ended. Holds are clipped to times the presence view was presenting (gaps up to 60 s).

The client UI was presenting for 530989 s. Confirmed Resting in Voice mode was 64523 s. The detector was confirmed listening for 64469 s of that. The other 54 s are below.

Confirmed listening is a serve `wake word: listening` line, or a start/resume reply that follows one. The client logged no `wake.status` line in this window. In-window calls, client and serve agreeing: `wake.start` started 10, `wake.resume` resumed 10, `wake.pause` paused 4. Serve also logged opening the microphone 58 times, listening 58 times, and stream closed 53 times. No client `wake.stop` line. Serve process start or restart: 6.

Six gaps are longer than 5 s where Resting was confirmed and the detector was not listening. Together they are 36.9 s. Nothing was changed.

| Start (local) | Length s | Detector | Last wake call |
|---|---:|---|---|
| 2026-11-18 12:39:55 | 6.5 | stopped | client `wake.resume` resumed, 16786 s earlier |
| 2026-11-18 12:40:26 | 5.7 | paused | serve `wake.pause` paused, at the gap start |
| 2026-11-18 12:40:37 | 7.4 | stopped | client `wake.resume` resumed, 5.3 s earlier |
| 2026-11-30 07:35:34 | 5.8 | stopped | serve process restart, 1.8 s earlier |
| 2026-12-01 08:27:20 | 5.4 | stopped | serve process restart, 1.5 s earlier |
| 2026-12-01 09:54:12 | 6.0 | stopped | client `wake.start` started, 5.0 s earlier |

One stretch is not in the Resting total. At 2026-11-18 12:42:12 the listener thread logged `stream closed` with no pause reply, and the last voice snapshot was Resting. The next voice line is 161742 s later and is text mode, so the moment Voice mode ended is not in the log. The presence view kept presenting for 160509 s of that stretch. The next serve `wake word: listening` line is 2026-11-23 08:15:36. That is a detector-down stretch whose Resting time cannot be scored. It is not one of the six gaps above.

During the Resting time that can be scored, the detector was listening except for those 54 s. A miss in that time is a miss while the detector was listening. That half is the recording measurement.

### Item 9 accepted (Brian, 2026-12-01)

Conclusion, accepted: during scored Resting the detector was listening 99.9% of the time (64469 s of 64523 s). Today's repeats are acoustic misses. Items 3–5 are the deciding measurements: the tone rerun, the wake recording, and the dev profile. No pre-roll floor was proposed. The wake start rule stays the proposal from the recording. The dev profile key is already false.

The stretch 2026-11-18 12:42:12 → 2026-11-23 08:15:36 is recorded as evidence for the owner's explicit `mic_state` / reopen design. The listener thread logged `stream closed` with no pause reply, and the next `wake word: listening` line is about 4.5 days later. Nothing in the client timeline marked the detector down. Nothing was changed for this stretch.

## Phase 3c measurements (2026-12-01)

New measurements. No listening commit. Nothing from this section was applied to the endpoint, the wake start, or the spotter threshold.

### Where the tone returns come from

Brian was told first. The one-build detector reported nothing running. Ten 40 ms 1 kHz bursts at session volume 0.25. Loopback of the render endpoint and the mic ran together. Band level is a 50 ms window at 1 kHz, every 10 ms, in dB relative to that burst's mic peak. A return is a later run above the threshold after the beep has fallen. The threshold is the higher of that channel's own noise floor + 10 dB and that channel's own peak − 40 dB. Noise was measured with the render stream open and playing silence. `raw_applied` 1. Both streams opened at 16 kHz.

The beep is in the loopback on all 10 bursts, and in the mic on all 10. Loopback returns: 0. Mic returns: one burst, three short crossings at 980, 1050 and 1110 ms, about 25 dB below that burst's mic peak, while the loopback at those times was −74 to −81 dB. The returns are capture-side. They are not a render-path replay. Brian had already said each beep was one clean beep in the room.

Median level, dB relative to the mic peak:

| ms after drain | Loopback | Mic |
|---------------:|---------:|----:|
| 0 | 11.1 | −61.0 |
| 100 | −54.1 | −7.8 |
| 200 | −77.8 | −20.9 |
| 400 | −79.1 | −55.6 |
| 800 | −85.8 | −58.2 |
| 1200 | −78.0 | −63.0 |

The tone has left the render path by 100 ms. The mic hears it then, and the median mic level is 56 dB down by 400 ms. The full series is `C:\Users\test\Dev\zola-spikes\sp1-t2-measure\loopback_levels.txt`.

### Functional leak

Zira only, no Cartesia, session volume 0.25. The detector stayed on through each line and the 1.5 s after drain. A pass that reset the detector at drain is discarded: it never saw the start of the line. Trailing synthesizer silence was removed so drain is the end of the rendered speech.

| Line | Play s | VAD end after drain s | Tokens after drain + 220 ms |
|-----:|-------:|----------------------:|----------------------------:|
| 0 | 1.51 | 0.167 | 0 |
| 1 | 1.21 | 0 | 0 |
| 2 | 1.26 | 0.928 | 3 |
| 3 | 1.31 | 0.692 | 2 |
| 4 | 1.08 | 0 | 0 |
| 5 | 1.49 | 0 | 0 |
| 6 | 1.21 | 0 | 0 |
| 7 | 1.29 | 0 | 0 |
| 8 | 1.28 | 0 | 0 |
| 9 | 1.69 | 0 | 0 |
| 10 | 1.23 | 0 | 0 |
| 11 | 1.29 | 0 | 0 |
| 12 | 1.37 | 0 | 0 |
| 13 | 1.34 | 0 | 0 |
| 14 | 1.45 | 0 | 0 |
| 15 | 1.52 | 0 | 0 |
| 16 | 1.36 | 0 | 0 |
| 17 | 1.40 | 0 | 0 |
| 18 | 1.29 | 0 | 0 |
| 19 | 1.08 | 0 | 0 |

Median 0.000 s. p90 0.167 s (nearest rank). Worst 0.928 s. Worst is past 400 ms, so no `PREROLL_FLOOR` is proposed. Two lines produced tokens after drain + 220 ms (3 and 2). No token text was written.

### Today's wake word, and the sweep

Hermes's own sherpa engine, from the Hermes venv, read-only. Nothing was written under hermes-agent. Same model files as the owner, same keyword line, sensitivity 0.6 (threshold 0.29). Paused 9 of 10, continuous 3 of 10, at both an 80 ms frame and a 100 ms frame. The owner at 0.29 is the same 9 of 10 and 3 of 10. The owner is not worse on either set.

Lowering the owner threshold does not recover the misses. False fires on the seven approved files are 0 at every threshold. False fires in 10 minutes of live room audio (not saved) are 0 at every threshold. The room pass captured 600.0 s and decoded it in 69.4 s with nothing left queued.

| Threshold | Paused | Continuous | False, seven files | False, 10 min room |
|----------:|-------:|-----------:|-------------------:|-------------------:|
| 0.29 | 9 of 10 | 3 of 10 | 0 | 0 |
| 0.25 | 9 of 10 | 3 of 10 | 0 | 0 |
| 0.20 | 9 of 10 | 3 of 10 | 0 | 0 |
| 0.15 | 9 of 10 | 3 of 10 | 0 | 0 |

### Wake start, simulated

No floor was available, and this recording has no playback, so the floor did not move any cut. Counts are scored detections only (a following word of at least 3 letters). "Absent" means that word is not in the result. "Not first" means it is in the result but not at the start. Nothing was applied.

| Threshold | Rule | Paused residue | Paused not first | Paused absent | Continuous residue | Continuous not first | Continuous absent | Wrong trim |
|----------:|------|---------------:|-----------------:|--------------:|-------------------:|---------------------:|------------------:|-----------:|
| 0.29 | a, −450 ms + trim | 0 of 7 | 0 of 7 | 0 | 0 of 3 | 0 of 3 | 0 | 0 |
| 0.29 | b, −1.0 s + trim | 0 of 7 | 7 of 7 | 0 | 0 of 3 | 3 of 3 | 0 | 0 |
| 0.29 | c, −1.0 s, no trim | 7 of 7 | 7 of 7 | 0 | 3 of 3 | 3 of 3 | 0 | 0 |

The 0.25, 0.20 and 0.15 rows are the same counts. Rule a leaves no name and keeps the next word first. Rule b still contains the next word, but audio from before the phrase is now in front of it. Rule c leaves the name on every scored detection.

Recommendation, not applied: rule a with threshold 0.29. It matches Hermes on both sets, and a lower threshold adds no detections. The seven missed continuous lines and the one missed paused line are not a threshold problem down to 0.15.

### CPU

S1 does not run while idle. The streaming partial is fed only after a capture is confirmed (`session.py` 162–163). Idle listening feeds the keyword spotter only.

The earlier 0.886 of one core was not faster-than-real-time decode. On a 20 s file the spotter's decode time is 0.019 of the audio. The room pass above is the same shape. The old room loop did not sleep when it was due audio and the queue was empty, so the process time includes that spin (`measure_idle.py` 27–33 and 62–71).

Live feed, real time, owner process only. Quiet room: 0.072 of one core, decode 0.047 of the audio, 60.0 s of audio in 60.0 s of wall. Normal room: 0.091 of one core, decode 0.045 of the audio, again 60.0 s in 60.0 s. A packet or two was still queued at the end of each minute. That is not faster-than-real-time feeding.

Stable serve, wake armed, measured while that Zola was up: 0.052 of one core on the running serve process. Its parent launcher used 0.000. The log line at the handoff was `listening` at 2026-12-01 13:32:49. The first lookup missed the process id; this minute is the measurement.

| Process | CPU / wall | Decode per audio second |
|---|---:|---:|
| Owner, quiet, live mic | 0.072 | 0.047 |
| Owner, normal room, live mic | 0.091 | 0.045 |
| Stable serve, wake armed | 0.052 | — |
| Earlier owner room figure | 0.886 | spin, not decode |

## Implement and tune (Brian, 2026-12-01)

Brian, verbatim: "Maybe we just need to implement and tune from there."

The 3d measurement block is dropped. The values below are provisional, unvalidated, and tunable. The live smoke is what validates them. This overrides the 400 ms stop for Phase 3 only, on Brian's direction. The functional-leak result stays an open question for the smoke: 2 of 20 Zira lines were heard 0.69–0.93 s after drain.

| Constant | Value | Where |
|---|---|---|
| `PREROLL_FLOOR_NS` | 220 ms + 10.4 µs (`220_010_400`) | `listen_config.py`, used by `_first_kept`. The margin is inside the floor and is not added again. |
| `WAKE_START_BEFORE_NS` | 450 ms | Wake captures start at the detector end minus this, and not earlier than the floor. A leading hey/zola is dropped from the wake final only. |
| `KEYWORDS_THRESHOLD` | 0.29 | Today's mapping of sensitivity 0.6. |

Each is logged at owner start in `listen_config`.

Owner suite after these constants: 55 passed, 0 failed. The suite floor is 55. The gate, run on this dirty tree, passed every suite it runs (client checks 360, stable scripts 54, dev tools 16, workspace 583, memory 174, tools 44, tts 9, phone 72, owner 55, kotlin 98, gate self 34). Overall was DIRTY because the tree was not committed yet. `assemble_debug` is promote-only and did not run. No G-FIX-LOG entry. The capture path does not spin.

The owner's capture-to-keyword path does not spin. The mic callback only queues (`runtime.py` `offer_packet`). The pump sleeps 5 ms between passes (`owner.py` `_pump`). On an empty queue, `ListenRuntime._drain` returns (`get_nowait`, then `queue.Empty`). The keyword spotter runs only for a packet that was queued. No fix. No G-FIX-LOG entry.

### Key-string search

Searched this progress doc after this section. 0 hits. No key file was opened. Cartesia characters sent: 0.

## Phase 4 — client listens through the owner

The live engine no longer constructs `HermesSpeechEngine`. Capture and wake go to the owner: `open_capture`, `cancel_capture`, `wake_arm`, `wake_disarm`, `wake_pause`, `wake_resume`. `capture_accepting` is the listening status the lifecycle already turns into Accepting. `capture_candidate` uses the existing transcript path. A Hermes `voice.transcript` or wake event is counted and dropped.

Listening down, while the owner process is up: Voice row `Listening is down`, and one line, `I can't hear you right now. You can still type.`

For every FollowUp and Clarify candidate the client logs `lead_echo_match=<n> capture=<id>`. `n` is how many of the candidate's first 5 words match, in order, inside the last 8 words of the reply or line whose `safe_to_listen` opened that capture. The log has no text. Admission is unchanged. The smoke report lists captures with n ≥ 2.

Client checks 364 passed, floor 364. Owner suite 55 passed. Release build succeeded. Gate on this dirty tree: every suite it runs passed, overall DIRTY because the commit had not been made. No G-FIX-LOG entry.

Search, three groups:

- Executable calls. `wake.start`, `wake.stop`, `wake.pause`, `wake.resume`, and `voice.record` are sent only from `HermesSpeechEngine.cs`. The live constructor does not construct that class.
- Retained for T3. `HermesSpeechEngine` itself, the socket's event names, and timeline words in `VoiceController` that still name the old RPCs. Those words are not calls.
- Tests, comments, and docs. They name the old RPCs so the retired path stays readable. They do not send them.

## Phase 5 — review fixes

Brian, verbatim: "Boost 3.0 (Recommended)".

That row is now the owner setting. `KEYWORDS_SCORE` 3.0, `MAX_ACTIVE_PATHS` 8, `KEYWORDS_THRESHOLD` 0.29, `NUM_TRAILING_BLANKS` 1 (sherpa's own default, passed explicitly so the log shows it), and today's single keyword line. Each is a named constant. `listen_config` is logged at owner start. Start rule (a) stays: detector end minus 450 ms, then the leading-phrase trim. It is still the simulated rule on this row, not a new measurement. Phase 7 fallback if the smoke shows false wakes: score 2.0, paths 8. That fallback is not applied.

### G-FIX-LOG

**W. Wake setting.** The owner was still on sherpa's score 1.0 and 4 paths. Before the constants existed, `test_wake_knobs_are_the_boost_row` failed: `config_fields` had no `keywords_score`, `max_active_paths`, or `num_trailing_blanks`. The constants are passed into the spotter and logged. The same test now also locks the 450 ms start. Owner suite 56 passed. Floor 56.

**F1. Owner loss mid-capture.** An owner exit, a pipe loss, or a new generation left the capture id and an Accepting lifecycle, so a late candidate could still be admitted and the HUD could stay Listening. `LoseCapture` now clears the active id, the accepted flag, the emitted flag, and a queued accepting; a pending ack completes as refused. It raises status `idle` only when a capture or an ack was actually open. `VoiceController` applies that status, and `CaptureLifecycle.ApplyIdle` (`CaptureLifecycle.cs:727-729`) calls `ForceSettle(SignalIdle)` for Accepting or Cancelled. That settles with nothing admitted. HUD Listening is Accepting, so it is no longer Listening. A capture line whose generation is not the owner's current generation returns at `OwnerSpeechEngine.cs:629`, before the switch that reaches the capture handlers. `SpeechOwnerProcess.AcceptLine` stores the new generation (`SpeechOwnerProcess.cs:330`) before it forwards `owner_ready`. Check: `owner loss during accepting settles unsent`.

**F2. Listening down recovers.** `IsListeningDown` used to stay set, and the notice flag was once per app run. Recovery is a `listening_ready` field on `owner_ready`, not a separate event. True clears the flag. `ShowListeningDown` clears its notice flag when listening is up, so the next down shows the line again. The engine raises `ListeningDownChanged` only on the edge, so a second down in the same episode does not add a notice. Check: `listening down recovers and capture opens` (down, a repeat down, restart, ready, capture opens, then the next down is a new edge).

**F3. Accept timeout.** The wait used to leave the id open. On timeout the engine closes that id, sends `cancel_capture` with reason `accept_timeout`, and a late ack or candidate for the id is dropped. Check: `accept timeout cancels and drops a late ack`.

**F4. Cancel in the engine.** `StopCaptureAsync` marks that id closed locally before the candidate handler. A candidate already in flight is dropped in `OwnerSpeechEngine` as well as by the lifecycle, so it never reaches the transcript event. Check: `cancel then late candidate dropped`.

**F5. Hermes drops logged.** Each drop writes one timeline line, `hermes_transcript_dropped` or `hermes_wake_dropped`, with the count and the epoch only. No text. The smoke reports the totals. Check: `hermes drops log counts and epoch only`.

**F6. Serve never opens the mic.** After voice sync, both arms call the startup assertion. `wake.status` `listening=false` and no capture session on serve's pid writes `serve_mic listening=false capture_session=false`. If either is open, or the status call throws, it writes `SERVE MIC OPEN` and does not crash the client. The capture probe uses the capture device (data flow 1). The TTS monitor still uses the render device (data flow 0). The Phase 6 smoke script is `tools/speech/Watch-ServeMic.ps1`: the capability-access record, then a short-interval capture-session poll. A missing store row is "not recorded", not proof of absence. A poll-only result is not a pass. The script is not run in this phase. Check: `serve mic assertion is quiet when closed and loud when open`. The loud-line check failed once before the values were written in lowercase, then passed.

**F7. Client checks are behaviour.** They drive `OwnerSpeechEngine`, `CaptureLifecycle`, and `TranscriptAdmission` with the scripted owner. The source-text check that the live file does not wrap Hermes stays as an extra, not as the evidence. New checks, 16, floor was 364 and is now 380:

- `natural end admits once`
- `second candidate same id ignored`
- `capture_failed settles unsent`
- `busy is today's busy handling`
- `text mode and lock during accepting drop the capture`
- `clarify capture binds the open id and a stale id is dropped`
- `proactive safe_to_listen opens no capture`
- `reply id is only follow-up and clarify`
- `clarify lead echo uses the question and follow-up uses the reply`
- `scripted session sends no wake or record rpc`

plus the F1, F2, F3, F4, F5, and F6 checks named above. Client checks 380 passed, 0 failed.

**F8. Clarify lead echo.** Clarify now compares against the clarify question, the `speak_line` text that opened that capture. FollowUp still compares against the accumulated reply. Check: `clarify lead echo uses the question and follow-up uses the reply`.

**F9. reply_id.** `open_capture` carries `reply_id` only for FollowUp and Clarify, the reply or line whose `safe_to_listen` opened it. Manual and Wake do not reuse a stale id. A proactive line's `safe_to_listen` does not set that id and does not open a capture. Checks: `reply id is only follow-up and clarify` and `proactive safe_to_listen opens no capture`.

### Phase 6 report additions

Recorded here so the smoke report includes them. Not run in this phase.

- Owner idle CPU with `max_active_paths` 8, set next to the earlier quiet 0.072 and room 0.091 (those were paths 4).
- Every `lead_echo_match` of 2 or more.
- The Hermes drop totals from the F5 lines.
- Wake detections split into paused and one-breath, and every false wake with its time.

### This run

Release build succeeded. The only warning is the pre-existing CS8604 at `VoiceController.DropPendingTranscriptForOutage` (`VoiceController.cs:1809`), printed twice. No new warning. Owner suite 56 passed, floor 56. Client checks 380 passed, floor 380.

### Key-string search

Searched this progress doc after this section. 0 hits. No key file was opened. Cartesia characters sent: 0.

## Note for T3

`_closedCaptureIds` grows without bound. Each closed capture adds one id. The set is tiny per capture. Trim old ids later. No change in T2.

## Phase 6 — dev smoke, run 1

Started. The one-build detector reports none (`Local\ZolaClient` and `Local\ZolaPhone` are free). Live email remains confirmed: sender Bebo, recipient bkbailey76@gmail.com. Step 4 answer stays "It's for Brian. Tell him the smoke test went well." Draft only.

Dev build started from the worktree. Owner role dev, pipe `\\.\pipe\Zola.SpeechOwner.dev`, data root `ZolaClient-dev`, key file present. Logged knobs: score 3.0, paths 8, threshold 0.29, trailing blanks 1. Mic opened. The first owner generation restarted once during model load; the live generation opened the mic. Both QPC frequencies are 10,000,000. Serve pids 29960 and 21296 had no capture session. The probe did see the owner's session. Startup timeline line: `SERVE MIC OPEN listening=true capture_session=false pid=29960`. That `listening=true` is the owner's wake armed flag.

**Step 2 try 1, stopped.** Brian, 2026-12-02: "It seems to hear me say Hey Zola, but it never starts listening." Five wakes in that attempt. Each one was accepted, reached Accepting, then `capture_failed` reason `discontinuity`, `dropped=0`, `gap_len=160` (one 10 ms packet). Keyword end to `capture_accepting`: 57, 38, 41, 38, 40 ms. Accepting then settled on idle within a few milliseconds, and wake resumed. No candidate, nothing submitted, no remote connection. The spoken steps after this are not run until this is reviewed. No fix in this phase.

### G-FIX-LOG — capture read thread and gap rule

**What broke.** Every wake in step 1 failed the capture on the second live packet: `capture_failed` reason `discontinuity`, `dropped=0`, `gap_len=160`. The log collapses a WASAPI flag, a timestamp hole, and a device-position jump into that one reason.

**Evidence, before the change.** The smoke log cannot name the flag. A 2-minute idle harness on the live mic, wake armed, no capture, counted the flags separately: 0 `DATA_DISCONTINUITY`, 0 `TIMESTAMP_ERROR`, 0 queue drops, 12,000 packets of 160 frames. The device granted the requested 1.0 s buffer (16,000 frames at 16 kHz). The engine period is 10 ms, which is why `gap_len` is 160. Holding the GIL for 1.2 s still produced 0 flags (the queue did overrun). A wake-shaped open on the same mic then failed immediately with `gap_len=160` while both WASAPI flags stayed 0. The device position advances 480 frames per 10 ms packet. That is the 48 kHz mix rate. The check added the 16 kHz packet size, 160, so the second packet of every capture looked like a jump. `test_gap_before_speech_is_not_a_failed_capture` failed first: 0 `gap_before_speech` events, because a flag before speech already failed the capture.

**Change.** Device position is scaled from the mix rate into stream frames before the session sees it (`position_rate` 48000 on this machine). The read thread does GetBuffer, copies the packet bytes, ReleaseBuffer, and queues the copy. Sample conversion, KWS, VAD, S1, S3, logging, and IPC stay off that thread. The once-a-second default-device check moved to the owner pump. The shared-mode buffer request is 200 ms. MMCSS is taken on the read thread; this run joined `Pro Audio`. S1 builds its stream and a spare at owner start, and capture open swaps in the spare. A discontinuity, timestamp error, or position jump before the capture's first VAD speech start logs `gap_before_speech len=<n>` with `preroll_lost`, drops the pre-roll on the far side of the hole, and keeps going. A gap at or after the first speech window still fails with `capture_failed` reason `discontinuity` and is not stitched.

**Test.** `test_gap_before_speech_is_not_a_failed_capture` (timestamp error before speech, discontinuity inside speech), `test_mix_rate_position_step_is_contiguous`, `test_consumer_stall_at_open_is_not_a_discontinuity` (150 ms stall at open), `test_s1_reset_builds_the_spare_off_the_caller`. Owner suite 60 passed. Floor 60.

**After the change, live mic, room quiet.** Buffer requested 2,000,000 hns (200 ms), granted 3,200 frames, 200.0 ms, mix rate 48,000, MMCSS `Pro Audio`. Idle 2 minutes, wake armed, no capture: 1 `DATA_DISCONTINUITY`, 0 `TIMESTAMP_ERROR`, 0 drops. That one flag was during idle, so no capture was open and it did not fail one. Twenty wake-shaped opens, 3 s each: 0 discontinuity flags, 0 timestamp errors, 0 drops, 0 `capture_failed`, 0 `gap_before_speech`.

## Phase 6 — dev smoke, run 1, resumed after the capture fix

The spoken smoke was run again from step 1 on the fixed dev build, Brian present. The smoke was not re-run after R1 and R2 below. Dev Zola closed at 9:51:09. Stable was up at 9:51:15, role `stable`, tag `fix-s51m`.

**R1.** The gap rule is approved. Brian, verbatim: "Approve (Recommended)". A discontinuity, a timestamp error, or a position jump before the first VAD speech window logs `gap_before_speech`, drops the pre-roll, and keeps the capture. A gap at or after that window still fails with `capture_failed` reason `discontinuity` and is not stitched.

**R2.** The shared-mode buffer request is 1.0 s (`CAPTURE_BUFFER_S`). The smoke below ran at the 200 ms request. That grant was 3,200 frames, 200.0 ms. The 1.0 s request was not measured again.

Owner generations in this resumed run: `75ee479c68f6ba28` (steps 1–7 and the first mic loss), `8c98ed17cb770338` (mic loss during a capture, after a restart), `631ae177a7e7cd87` (false-wake check, mic button, owner kill), `e7440613567e6580` (the owner the supervisor started after the kill). Knobs on each start: score 3.0, paths 8, threshold 0.29, trailing blanks 1, `capture_buffer_s` 0.2. QPC was 10,000,000 on both clocks earlier the same morning and was not measured again after the restarts. `clock_margin_ns` logged 10400.

### Serve

Two methods, both from `tools/speech/Watch-ServeMic.ps1`.

The capability-access store has one Python row, the owner interpreter (`cpython-3.12.14`). Serve's interpreter (`cpython-3.12`) has no row. A missing row is not recorded, not proof the mic stayed closed. The owner's row can also keep a stop time from an earlier session while a live poll still sees the session.

The capture-session poll, about four times a second, was `capture_session=false` on every watched serve process (launcher and the real Python, across the restarts). The same poll on the owner Python was `capture_session=true`, which is the positive control. A poll by itself is not a pass. The script was restarted onto the new serve pids after each dev restart. The owner started by the kill was not in a watcher.

The timeline line `SERVE MIC OPEN listening=true capture_session=false` is the owner's wake-armed flag written against the serve launcher pid. `listening=true` there is not a serve capture.

### Owner network, and the listener-socket check

The connection log is `netstat` every 500 ms for a named set of pids. It has no DNS names. This PC's own address in those lines is `10.0.2.157`.

On the speaking owner, the remote addresses were `18.172.170.7`, `18.172.170.11`, `18.172.170.46`, and `18.172.170.49`. The short generation that died on mic loss had no remote address in the log, which matches a capture that failed before a reply. Serve's Python also reached `104.18.14.59`, `104.18.15.59`, `104.18.32.47`, `104.18.6.160`, `172.217.114.4`, `172.217.115.4`, `172.217.116.4`, `172.64.155.209`, `34.107.249.55`, and `35.245.250.27`. The log cannot say which of the owner's addresses is the speech service by name.

Listener sockets, separately: the `listener` package imports and calls no socket API. The connection log is per process, so it cannot show that the listener thread opened nothing.

### Admission

Every transcript admit in the timeline for this run came from a capture that settled on `signal=transcript` (Wake, FollowUp, or Manual). There is no `voice.transcript` admission line. The cancels that were watched (Text mode, the mic-button stop before one restart, and the owner kill) produced no candidate and no admit. Hermes drop lines: `hermes_transcript_dropped` 0, `hermes_wake_dropped` 0.

`lead_echo_match` was logged 20 times, from 8:35:46 through 9:10:02. Each value was 0. None was 2 or more.

### Step 1 — wake from idle

10 of 10. Paused, then the time question: 5 of 5. One breath, the date question: 5 of 5.

Keyword end to `capture_accepting`, paused: 50.2, 63.3, 41.2, 29.7, 47.8 ms. One breath: 36.4, 51.5, 31.7, 44.0, 33.3 ms.

Leading wake-word residue: 0 paused, 0 one-breath. First word after the phrase lost: 0 paused, 0 one-breath. The first one-breath capture was 16 characters against a 20-character script; the first word was kept. The other four were 20 characters.

No false wake in this step.

### Step 2 — immediate answers

Opening word kept: 10 of 10. No miss, so no heard word is recorded.

Drain rule fired to follow-up `capture_accepting`, 46 follow-ups in the run: median 20 ms, worst 42 ms. Brian stopped (capture stop) to turn submitted, 48 turns: median 470 ms, worst 1015 ms. The bar was 2.0 s median and 2.6 s worst.

One pair also admitted two short follow-ups. Brian, verbatim: "The two extra lines were actually chair squeeks that Zola picked up as words."

### Step 3 — mid-thought pauses

Splits: 0 of 3. Each pause stayed one capture and ended on an endpoint. The pause length was not logged. The hold covered it, so there is no VAD-gap measurement for any of the three. The third line missed its first word. Heard word: "Can't".

### Step 4 — clarify

Gap. Hermes did not ask. No Clarify capture opened on the first try or the second. The second try was heard as follow-ups, Brian answered, and the turn after that used 4 tools with `approval=0` and produced a draft. Nothing was sent.

### Step 5 — spoken send

Run. The stored approval is three words, "Approved", "send", "it". One email left the dev test account. Brian confirmed it arrived and that the From address is the test account. The turn log stayed `approval=0`; the send went through the spoken follow-up, `gmail_send_draft`.

### Step 6 — stop, then wake

Stop cut the speech at 9:01:49. The release is `partial`, reason `stop`, 2341 characters, 463166 of 511440 frames played. The text turn finished at 9:02:07. No wake landed between the stop and that finish. The next wake worked at 9:02:16.

Brian, verbatim: "After stopping, I cannot wake her again unless she has finished the previous response in text. She stops speaking right away when I hit stop, but if the previous response is still generating text, it must finish before I can use the wake word again."

A second `partial` / `stop` on the same generation released 84 characters, 120215 of 134400 frames played.

### Step 7 — text mode during listening

The first switch was too early. Brian, verbatim: "I accidentally hit text before she finished speaking." That switch was at 9:06:47, while speech was still playing, and the follow-up never opened. Nothing from that stretch was submitted.

The redo opened the follow-up at 9:08:59 and cancelled it at 9:09:00, reason `mode-text`. The spoken line was not submitted. The wake at 9:09:10 was rejected, reason `busy`. The cancelled capture settled on `recover_timeout` at 9:09:30. The wake after that, at 9:09:44, worked.

### Step 8 — mic loss

First attempt, mic lost while idle, around 9:12:44. Three `mic_state` `lost` lines, no capture open, so no `capture_failed`. The owner did not open the mic again. Brian, verbatim: "I adjusted the mic settings, but Zola doesn't seem to be hearing the wake command now."

After a restart, the story capture failed with `capture_failed` reason `mic_lost`, `dropped=0`. No candidate. The mic stayed `lost` for another 27 seconds (28 lines) and did not reopen, while Windows showed the same array allowed. The following wake was not heard. There was no client hang. Recovery time: no recovery. Brian, verbatim: "She seems to not be able to recover when the mic is lost."

### Step 9 — false wakes

The scripted wake for the long reply was 9:26:49. The follow-up closed idle at 9:28:44. The next capture was the mic button at 9:39:35. False wakes in the long reply: 0. False wakes in the quiet after it: 0. Brian, verbatim: "No wakes." No other `wake.detected` in this run falls outside a scripted line. The 9:09:10 detection is the step 7 wake that was rejected busy, not a false wake.

### Step 10 — mic button

Manual capture, no wake, endpoint, 28 characters, submitted, follow-up then idle. A clarify panel opened during the turn (`srq-bec0e543fe17`). The follow-up after the answer was an ordinary follow-up, not a Clarify capture.

### Step 11 — unprompted line

None played. No capture opened for one.

### Owner kill

The dev owner was killed while the capture was Accepting (opened 9:41:10). No candidate, and the last stored user turn was still the mic-button line. The client noticed at 9:41:26, settled that capture idle, and logged wake status `listening=False` `available=False`. The supervisor logged `restart` at 9:41:26 (`restarts=1`) and `job_assigned` at 9:41:28, inside the 2 second backoff and the 10 minute window. The new owner opened the mic. Wake was not armed again.

Brian, verbatim: "Voice shows unavailable in the systems row. Wake Word shows as unavailable." The recovery line was not heard. The voice-down sentence is shown when the owner stays stopped. This latch returned to running, and the row stayed unavailable because the wake status was unavailable.

### Drops, clock, CPU, memory

`gap_before_speech`: 0 in this run. No times. `capture_failed` reason `discontinuity`: 0 after the fix. The only `capture_failed` in the resumed run is the step 8 `mic_lost`. No `overrun` event in the owner log.

The `dropped` field on `capture_ended` is the cumulative queue counter, added again on every packet. Early captures in the run show 0. Later values in the tens of millions are not a sample count. Per-capture sample drops were not logged separately.

STT time is not tabulated per final. The stopped-to-submitted figure above includes it. Clock-mapping uncertainty stays the measured 10.4 µs (`clock_margin_ns` 10400). It was not measured again this smoke.

Owner idle CPU at paths 8 was not measured. The mic was open for the whole smoke. Set next to the earlier live-mic figures, which were paths 4: quiet 0.072 of one core, normal room 0.091. Owner and client CPU during conversation, and client memory against the 900 MB gate, were not measured.

### Gaps

Default-device change was not tested. This PC has one active input in use. That path can only be tested with fakes. The 1.0 s buffer grant was not measured, because R2 was applied after the smoke. Post-kill owner traffic was outside the connection watcher.

### Experience

Brian, verbatim: "Hey Zola is more responsive. She does not hear herself. I can answer right away and she gets my first word. She waits for pauses, but there is a limit. She picks up on background noises as words if I'm not actively speaking."

Cartesia characters on released replies in this resumed run: 12044. That sum includes the two `partial` / `stop` releases.

### Key-string search

Searched this progress doc after the Phase 6 report. 0 hits. No key file was opened.

## Phase 6 run-1 review

Brian's experience words (verbatim): "Hey Zola is more responsive. She does not hear herself. I can answer right away and she gets my first word. She waits for pauses, but there is a limit. She picks up on background noises as words if I'm not actively speaking."

**PASSED:** wake 10/10 (5 paused, 5 one-breath), 0 false wakes; opening word 10/10; mid-thought splits 0/3; lead_echo all 0; serve never opened a capture (within the stated method limits); spoken send approval worked, email from the dev test account.

**BRIAN'S DECISION — Stop.** Keep today's behaviour (cuts her voice only; the wake word waits until the reply text finishes). Verbatim: "Keep today's Stop". Known issue for later: "After Stop, the wake word is unavailable until the reply finishes generating."

## Phase 7 — smoke fixes

### P6 — clarify on the mic-button turn (srq-bec0e543fe17) — known issue

Fields only. Not a T2 listening regression. Not fixed here. Out of T2 scope.

- The open request was `method=approval`, not `clarify` (`server-requests.log`). The owner spoke the ordinary reply. No `speak_line` with `purpose=clarify`.
- No Clarify capture opened. The reply's `safe_to_listen` opened a FollowUp (`voice-timeline` gen=4). Cause: approval routing, not an id mismatch and not a missing purpose on a clarify line.
- Brian's action was the broker approval choice `once`. Final state: `Answered`. No spoken answer was admitted as a clarify response.
- Stable and T1 already split approval (card) from clarify (spoken + Clarify capture). The clarify path in `VoiceController.SpeakQuestionAsync` / `OpenClarifyAnswerCaptureAsync` is unchanged. Dev logs show a working clarify on 2026-11-30. Stable `voice-timeline` has no clarify since 2026-11-18; stable `server-requests` ends 2026-11-09.

**Known issue (pre-existing):** "On a voice turn, a Hermes tool approval (method=approval) opens as a card instead of being asked by voice." Brian prefers voice approvals over cards. The live clarify path stays an open gap.

### G-FIX-LOG

**P1. Mic loss recovery (owner).** Before this fix, `mic_lost` only failed the active capture and logged forever. The only open was `start_listening` → `session.mic_open` (`listener/runtime.py` at 41af3ed lines 136 and 185). There was no reopen path and no `IMMNotificationClient`. Now: `DeviceWatcher` (`wasapi/notify.py`) watches `OnDeviceStateChanged` / `OnDefaultDeviceChanged`; `_maybe_reopen` retries at least every `MIC_REOPEN_S` (2.0 s); reopen sends `mic_state(reopened)` and keeps the session arm/pause flags. Tests: `test_mic_loss_reopens_when_default_returns`, `test_mic_loss_mid_capture_fails_then_reopens` (fail-first on the fake device).

**P2. Wake re-arm after owner restart (client).** Before: `OnOwnerReady` called `LoseCapture` and `NoteListeningReady` but never told the gate to re-arm (`OwnerSpeechEngine.OnOwnerReady` at 41af3ed ~852–857). Wake status stayed `available=False`, so Voice/Wake rows stayed unavailable. Now: a new generation with `listening_ready` raises `ListeningReady`; `VoiceController.OnOwnerListeningReadyAsync` sends `wake_arm` (and `wake_pause` when not Resting) and refreshes the rows. Test: `owner ready re-arms wake for a new generation`.

**P3. Noise as words — measure and shadow only.** Brian, verbatim: "She picks up on background noises as words if I'm not actively speaking." Chair squeaks in run-1 (gen `75ee479c68f6ba28`):

| Class | capture | n_chars | first word | VAD speech | peak VAD | S3 | tokens | capture wall |
|---|---|---:|---|---|---|---|---|---:|
| chair squeak | `9568863c…` | 4 | Yes. | — | — | — | — | 4.934 s |
| chair squeak | `2d20b0e7…` | 16 | It's | — | — | — | — | 4.131 s |
| short real | `d6c4dc8c…` | 5 | Bebo. | — | — | — | — | 3.163 s |
| short real | `3563976a…` | 17 | No, | — | — | — | — | 3.425 s |
| short real | `60ef71cf…` | 18 | Approved, | — | — | — | — | 4.320 s |

Run-1 did not log VAD speech duration, peak probability, S3 duration, or token count (owner stripped `text` and discarded S3 seconds). Capture wall includes the endpoint hold, so it cannot separate a squeak from "Bebo." A bare "No." / intentional "Yes." one-word duration is not available as VAD speech in this run; the only 4-char "Yes." was the squeak.

**P3 proposal (STOP — do not enforce yet):**

```
NOISE_FILTER_MODE = "shadow"          # flip to "enforce" only after approval
NOISE_MIN_VAD_SPEECH_S = 0.300        # ≥ 300 ms continuous VAD (Hermes confirm 0.3 s)
NOISE_WEAK_SPEECH_S = 0.192           # six 32 ms windows
NOISE_MAX_TOKENS_WEAK = 1             # weak + ≤1 token → noise_dropped
```

Rule when enforced: drop if `vad_speech < NOISE_MIN_VAD_SPEECH_S`, or if `vad_speech < NOISE_WEAK_SPEECH_S` and `tokens ≤ NOISE_MAX_TOKENS_WEAK`. Discarded candidates log `noise_dropped dur=<ms> tokens=<n>`. Mechanism is built with those named constants; mode stays `shadow` so run-1-class one-word answers still admit while the re-test collects `vad_speech_ms` / `token_count` / `t_speech_end`.

**P4. Text-mode cancel settles now.** Root: `StopCaptureAsync` called `CloseCapture(id)` before `cancel_capture` (41af3ed `OwnerSpeechEngine.cs` line 300), so the owner's `capture_ended(reason=cancel)` was ignored and `CaptureLifecycle` waited for `recover_timeout` (~30 s; smoke 09:09:00 → 09:09:30). Wake at 09:09:10 was `busy`. Fix: keep the id until `capture_ended`, set `_cancelPendingId`, settle on idle immediately; drop late candidates. Same path for lock and the mic button. Tests: `cancel ends accepting without recover timeout`, `text mode and lock during accepting drop the capture`, `cancel then late candidate dropped`.

**P5. Measure properly.** `capture_candidate` / `capture_ended` now carry `t_speech_end` and `vad_speech_ms`. Run-1 lacked those stamps, so stopped→submitted from final VAD speech end cannot be re-computed yet — use the re-test. Idle CPU at paths 8 (60 s mic hold) and client memory vs the 900 MB cold-rest gate: not measured in run-1; measure on the re-test.

**R2.** `CAPTURE_BUFFER_S = 1.0`. Grant and `gap_before_speech` / discontinuity counts: report from the re-test (run-1 smoked at 0.200 s).

Suites on this tree: speech_owner 63/63; client checks coverage 382/382 (speech 100/100), floor 382.

### Phase 7 STOP — before the targeted re-test

1. P3 thresholds stay shadow until Brian approves final values from the re-test.
2. P6 recorded as a pre-existing known issue (approval card vs voice). Out of T2 scope.
3. Known issue (Stop): "After Stop, the wake word is unavailable until the reply finishes generating." Brian: "Keep today's Stop".
4. Re-test measurement fields: `vad_speech_ms`, `peak_vad`, `token_count`, `n_chars`, `would_drop`, `noise_rule` on candidates; `t_speech_end` for stopped→submitted. Brian opens the Phase 7 worktree build (G-NO-RESTART).

## Phase 7 — targeted re-test a–g

Dev build from the worktree, Brian present. Commits under test: `9bb1663` / `f13a745`. Owner gens: `e322c515090eb2c5`, then after kill/restart `6c0334598e5e04c8`. `NOISE_FILTER_MODE=shadow` throughout. Diff: `C:\Users\test\Dev\zola-spikes\prompts\SP1-T2_Phase7.diff`.

### R2 / gaps / measures

| Item | Result |
|---|---|
| Buffer grant | **16000 frames / 1000.0 ms** (requested 1.0 s) |
| `gap_before_speech` | **0** |
| `capture_failed` discontinuity | **0** |
| Idle CPU paths 8 (60 s) | **0.094** of one core |
| Client memory | cold-rest WS **681.7 MB**; later **498 MB** (gate **900 MB**) |
| speech_end → submit (15 turns) | median **1884 ms**, worst **3161 ms** |

### a–g

| Step | Verdict | Notes |
|---|---|---|
| **a** | Pass (wake) | App mic toggle cancelled Manual immediately; wake admitted. No `mic_lost` on this try (button, not Windows mute). |
| **b** | **Pass (P1)** | Mid-capture `mic_lost` → `capture_failed` → `mic_state=reopened` → recovery wake admitted. |
| **c** | Recovered w/ caveat | Kill mid-capture OK; supervisor hit `keeps_failing` (dual-owner race). Client restart required. Wake stayed down until **Voice→Text→Voice**; recovery line admitted as **Manual**, not Wake. |
| **d** | 3 coughs admitted | Chair/keyboard: `no_speech` (not heard). Brian: only coughs picked up. |
| **e** | **Pass** | Yes / No / Bebo all submitted; all `would_drop=0`. |
| **f** | **Pass (P4)** | `mode-text` cancel → Settled in **~19 ms**; wake **~4.4 s** after voice re-arm. |
| **g** | Card-only answer | `srq-0bebaf926f03` **method=clarify**; `question_spoken` 51 chars; UI `clarify quiet shape=single choices=4`. **0** Clarify captures. Answered via card (`answered` len=4); `question_abandoned` `request_closed`. Brian: cannot answer verbally. |

### d — noise captures (shadow)

| Class | id | chars | vad_ms | peak | tokens | would_drop | rule |
|---|---|---:|---:|---:|---:|---|---|
| cough | `b7196fd4` | 7 | 320 | 0.825 | 2 | no | none |
| cough | `1adea285` | 2 | 480 | 0.842 | 1 | no | none |
| cough | `e0e18978` | 5 | 832 | 0.900 | 1 | no | none |

### e — one-word answers (shadow)

| Word | id | chars | vad_ms | peak | tokens | would_drop |
|---|---|---:|---:|---:|---:|---|
| Yes. | `c8406455` | 4 | 544 | 0.9985 | 1 | **no** |
| No. | `659118a0` | 3 | 608 | 0.9942 | 1 | **no** |
| Bebo. | `62f15e43` | 5 | 416 | 0.9987 | 1 | **no** |

### Final NOISE_* proposal (do **not** enforce yet)

Today’s duration rules **cannot** separate this run: Bebo is **416 ms** VAD, inside the cough band (320–832 ms). All six had `would_drop=0` under current shadow constants.

Peak VAD **does** separate them: coughs ≤ **0.900**, answers ≥ **0.994**.

```
NOISE_FILTER_MODE = "shadow"     # leave shadow until approved
NOISE_MIN_PEAK_VAD = 0.95        # drop if peak_vad < this
# keep for logging / optional secondary:
NOISE_MIN_VAD_SPEECH_S = 0.300
NOISE_WEAK_SPEECH_S = 0.192
NOISE_MAX_TOKENS_WEAK = 1
```

Proposed enforce rule when approved: drop if `peak_vad < NOISE_MIN_PEAK_VAD`. That would mark would_drop on all three coughs and none of Yes/No/Bebo in this run. Duration-only values that drop every cough and keep every real answer: **none**.

### Known issues (unchanged)

- Stop: wake unavailable until reply text finishes. Brian: "Keep today's Stop".
- P6: "On a voice turn, a Hermes tool approval (method=approval) opens as a card instead of being asked by voice."
- Clarify answer path: even when `method=clarify` and the question is spoken, choices can be card-only with no Clarify capture (g this run).
- After owner kill → `keeps_failing`, wake re-arm may need Voice↔Text toggle (c).

### Phase 7 STOP

Re-test complete. Noise filter stays **shadow**. Awaiting Brian on `NOISE_MIN_PEAK_VAD = 0.95` (or another peak floor) before any enforce.

## Phase 7b — N1–N4 fixes (pre re-test)

### N2 root cause (cite)

One Brian kill became `keeps_failing` because the 10 s pipe-connect budget killed slow model-load restarts inside the 10 min / 4-attempt window:

- `RestartPolicy.NoteRestartAttempt`: attempt count `> RestartLimit(3)` → terminal (`RestartPolicy.cs` 99–105).
- `SpeechOwnerProcess.ConnectAndReadAsync`: was `50 × Connect(200)` ≈ **10 s**, then `KillChild` if still loading (`SpeechOwnerProcess.cs` 221–252).
- Supervisor log 10:28–10:33: `restart` 1→2→3 then `keeps_failing restarts=4 generation=4`.
- Wake did not re-arm: no successful `owner_ready` / `listening_ready` before terminal, so `OnOwnerListeningReadyAsync` → `ArmWakeAsync` never ran (`VoiceController.cs` 4047–4056). Path itself is fine when listening_ready arrives.

### N3 root cause (cite) — bug, not a deliberate product rule

`srq-0bebaf926f03` (2026-12-02 ~10:43):

| Wall | What |
|---|---|
| 10:43:14.722 | `received` / `shown` clarify (`server-requests.log`) |
| 10:43:14.751 | card `clarify quiet` |
| 10:43:14.783 | `question_spoken` (accept only — not audible yet) |
| ~same | owner: reply `0bbed7fb` accepted, clarify `b3fa1a02` accepted **queued** behind reply |
| ~+67 s | reply `speaking_started` → released |
| then | clarify `speaking_started` → `safe_to_listen` → released (51 chars / 97920 frames) |
| 10:44:08.455 | mouse `answered` len=4 |
| 10:44:08.461 | `question_abandoned reason=request_closed` — **no** owner `stop` |

What held speech: deliberate owner queue behind an active reply (`engine.py` `_speak_line` 441–449). What let it speak after answer: `AbandonPendingQuestionIfId` cleared the client token but never `StopOwner` on the queued/playing line (`VoiceController.cs` Abandon path). 0 Clarify captures because capture opens only after question release, and abandon cancelled before that.

Stable last 14 days: **no** clarify requests (`server-requests.log` last clarify 2026-11-09). Older stable clarifies show timely `question_spoken` + release; the queue-behind-reply rule is shared; the missing stop-on-answer was the bug.

### N4 timing split (re-test window)

speech_end → submit = (candidate `t_ns` − `t_speech_end`) + `transcript_to_submit_ms`.

| Cohort | n | median | worst |
|---|---:|---:|---:|
| Clean hold (1.8 s) | 11 | **1877 ms** | **3161 ms** |
| Resume hold (2.5 s) | 2 | **2611 ms** | **2662 ms** |

**3161 ms** = Wake `4255a375` (84 chars): clean 1.8 s hold + **~1.16 s STT excess** (`stt_excess_ticks=1.12e9`) → event lag 2964 ms + client submit **197 ms**.

### G-FIX-LOG

- **N1.** `NOISE_FILTER_MODE="enforce"`, `NOISE_MIN_PEAK_VAD=0.95`. Peak is the only drop gate. `NOISE_MIN_VAD_SPEECH_S` kept as a named constant — **not needed** alongside peak for cough vs Yes/No/Bebo. Drops log `noise_dropped dur=<ms> peak=<p> tokens=<n> capture=<id>` (owner JSONL + client timeline). Tests: three cough peaks dropped; Yes/No/Bebo kept.
- **N2.** `SpeechOwnerPipeConnectAttempts=300` / `TimeoutMs=200` (60 s). Behaviour check: `one owner restart stays under keeps_failing`. Existing `owner ready re-arms wake` kept.
- **N3.** Track clarify line id; on answer/cancel/expire `StopOwner` + `clarify_line_dropped reason=…`. Race after accept also drops. Capture still opens on question release / safe_to_listen; mouse answer cuts line + capture. Tests: `answered clarify stops the owner line before it plays`; owner `test_stop_drops_queued_clarify_before_it_plays`.
- **N3 follow-on (g2 re-test).** Mouse-cut clarify before reply-release arm left `_followUpArmed` wait with no bout-seen → wake stayed paused → `Mic: off`. Fix: `_forcedStopBeforeArm` → skip follow-up on complete and resume wake (`forced-before-arm-complete`). Silent post-answer: clarify preempt Handoff cleared `_replyId`, so later deltas no-op’d; `TextDelta` reopens `begin_reply` once clarify line is gone. Tests: `forced stop before reply arm skips follow-up and rests`; `text during clarify after preempt does not reopen reply`; `text after clarify preempt reopens begin_reply`.

`live constructor does not wrap Hermes` now reads `OwnerSpeechEngine.Live.cs` via `RepoRoot()` (same as other source checks), not the process cwd.

### Phase 7b short re-test

| Item | Result |
|---|---|
| **a** mic Don’t allow / Allow + wake | pass |
| **c** owner kill + wake, no Voice↔Text | pass (60 s pipe). Kill→`restart` 11:06:45.55 → `job_assigned` restarts=1 → `wake.start` ok 11:06:56.81 ≈ **11.3 s** to wake armed; Brian woke without Voice↔Text |
| **g** voice clarify answer | pass (ask → Clarify capture → admit; post-answer speak after reopen fix) |
| **g2** mouse while asking | pass (stop + `clarify_line_dropped`; post-answer speak; `wake.resume` → Hey Zola) |
| coughs + Yes | Brian verbatim: **"The coughs passed in the final run. None of my coughs were picked up."** Enforce drops: peak **0.8262** / **0.566**, `mode=enforce`. **0** coughs admitted. Yes-class admit `len=4` kept (`peak_vad` 0.9988 on clarify). |

### Noise / timing / design — known issues for lore closeout

| KI | Record |
|---|---|
| Noise gate watch | A noise whose peak VAD is ≥ **0.95** would not be dropped by this gate; none seen so far. Tune `NOISE_MIN_PEAK_VAD` if one appears. |
| speech_end → submit | Worst clean-hold **3161 ms** (> 2.6 s mark) from ~1.16 s S3 excess on a long capture; median **1877 ms** meets the mark. Tune later (e.g. incremental S3). |
| Clarify behind reply | A clarify question queues behind the reply in progress and is spoken only after it drains (by design, N3(a)); on a long reply that is a long wait. |
| Already filed | After Stop, wake waits until the reply finishes generating; tool approvals open as cards on voice turns; `_closedCaptureIds` grows (T3). |

### Experience check (T2 / run 1)

Brian, verbatim: "Hey Zola is more responsive. She does not hear herself. I can answer right away and she gets my first word. She waits for pauses, but there is a limit. She picks up on background noises as words if I'm not actively speaking."

### Phase 7b STOP → Phase 8

N1–N4 + follow-ons verified. Diff: `C:\Users\test\Dev\zola-spikes\prompts\SP1-T2_Phase7b.diff`. Proceed to commit and merge per Brian 2026-12-02.


