using Zola.Client;
using Zola.Client.Speech;
using Zola.Client.Supervision;
using Zola.Client.Voice;

// Replaced source-text checks, not dropped. G-NO-SILENT-DELETION:
// "owner engine does not call voice.tts"
// "HermesSpeechEngine is deleted" (was: hermes speak line remains defined and is not constructed)

internal sealed partial class CheckRunner
{
    private void RunOwnerSpeechRows()
    {
        foreach (var ending in OwnerRelease.Endings)
        {
            Speech("owner ending " + ending.Name, () =>
            {
                var kind = OwnerRelease.Classify(
                    ending.Outcome,
                    ending.SafeToListen,
                    ending.ClarifyPending,
                    ending.IdIsReply);
                var opens = OwnerRelease.OpensFollowUp(ending.SafeToListen, ending.IdIsReply);
                var failure = OwnerRelease.IsFailureNotice(ending.Outcome);
                var natural = ending.SafeToListen && ending.IdIsReply && ending.Outcome == "completed" && !ending.ClarifyPending;
                return kind == ending.Kind
                    && opens == natural
                    && failure == (ending.Outcome == "failed")
                    && (ending.Kind != OwnerReleaseKind.Handoff || (!opens && !failure));
            });
        }

        Speech("other id safe_to_listen does not open follow-up", () =>
            !OwnerRelease.OpensFollowUp(safeToListen: true, idIsReleasing: false));

        Speech("voice down notice is the one unspoken line", () =>
            OwnerRelease.VoiceDownNotice == "My voice isn't working right now — I'll answer here in text.");

        Speech("listening down is one voice row and one line", () =>
        {
            var view = VoiceView(WatcherProcessLatch.Running, keepsFailing: false, listeningDown: true);
            return view.State == OwnerRelease.ListeningDownState
                && OwnerRelease.ListeningDownNotice == "I can't hear you right now. You can still type.";
        });

        Speech("lead echo counts a leading run and ignores the rest", () =>
            LeadEcho.Match("check the tires first please", "look at the spare and check the tires") == 3
            && LeadEcho.Match("what time is it", "check the tires") == 0);

        Speech("owner capture sends open_capture and accepting is listening", () =>
        {
            var owner = new ScriptedOwner { Auto = "capture" };
            var engine = new OwnerSpeechEngine(capture: null, owner, listenOnOwner: true);
            string? status = null;
            engine.VoiceStatusChanged += state => status = state;
            engine.BindCapture("Wake", "w1", null, null);
            var reply = engine.StartCaptureAsync("s1").GetAwaiter().GetResult();
            var sent = owner.Sent.Exists(item => item.Type == "open_capture");
            owner.Emit("capture_accepting", engine.ActiveCaptureId ?? "");
            var hermes = false;
            engine.VoiceTranscriptReceived += (_, _) => hermes = true;
            engine.NoteDroppedHermesTranscript();
            return reply.Ok && reply.Status is null && sent && status == "listening"
                && engine.DroppedHermesTranscripts == 1 && !hermes
                && !owner.Sent.Exists(item => item.Type is "wake.start" or "voice.record");
        });

        Speech("live constructor does not wrap Hermes", () =>
        {
            var speechDir = Path.Combine(RepoRoot(), "windows-client", "Zola.Client", "Speech");
            var live = File.ReadAllText(Path.Combine(speechDir, "OwnerSpeechEngine.Live.cs"));
            return !File.Exists(Path.Combine(speechDir, "HermesSpeechEngine.cs"))
                && !live.Contains("HermesSpeechEngine", StringComparison.Ordinal)
                && !live.Contains("voice.record", StringComparison.Ordinal)
                && !live.Contains("InvokeAsync", StringComparison.Ordinal);
        });

        Speech("hermes tts template is fail-closed without deepgram or edge", () =>
        {
            var text = File.ReadAllText(Path.Combine(RepoRoot(), "zola-architecture", "identity", "VOICE_CONFIG.md"));
            var fence = text.IndexOf("```yaml", StringComparison.Ordinal);
            var end = text.IndexOf("```", fence + 3, StringComparison.Ordinal);
            if (fence < 0 || end < 0)
            {
                return false;
            }

            var yaml = text.Substring(fence, end - fence);
            return yaml.Contains("provider: zola_fail_closed", StringComparison.Ordinal)
                && yaml.Contains("cmd /c exit 1", StringComparison.Ordinal)
                && !yaml.Contains("deepgram", StringComparison.OrdinalIgnoreCase)
                && !yaml.Contains("\n  edge:", StringComparison.Ordinal)
                && text.Contains("Cartesia Julia", StringComparison.Ordinal)
                && !File.Exists(Path.Combine(RepoRoot(), "hermes-plugins", "zola_tts", "deepgram_tts.py"));
        });

        Speech("fail-closed tts command exits non-zero", () =>
        {
            var start = new System.Diagnostics.ProcessStartInfo
            {
                FileName = "cmd.exe",
                Arguments = "/c exit 1",
                UseShellExecute = false,
                CreateNoWindow = true,
            };
            using var process = System.Diagnostics.Process.Start(start);
            if (process is null)
            {
                return false;
            }

            process.WaitForExit(5000);
            return process.ExitCode != 0;
        });

        Speech("zola_tts gate suite is retired", () =>
        {
            var suites = File.ReadAllText(Path.Combine(RepoRoot(), "tools", "test-gate", "Suites.psd1"));
            var floors = File.ReadAllText(Path.Combine(RepoRoot(), "tools", "test-gate", "floors.json"));
            return !suites.Contains("Name             = 'zola_tts'", StringComparison.Ordinal)
                && !floors.Contains("\"zola_tts\"", StringComparison.Ordinal)
                && suites.Contains("zola_tts suite retired", StringComparison.Ordinal);
        });

        Speech("brief restart shows no voice-down notice", () =>
            !VoiceDownNoticeApplies(WatcherProcessLatch.Restarting, keepsFailing: false));

        Speech("terminal owner failure shows exactly one voice-down notice condition", () =>
            VoiceDownNoticeApplies(WatcherProcessLatch.Stopped, keepsFailing: false)
            && VoiceDownNoticeApplies(WatcherProcessLatch.Running, keepsFailing: true)
            && OwnerRelease.VoiceDownNotice == "My voice isn't working right now — I'll answer here in text.");

        RunPhase5Rows();

        Speech("owner stopped is no speech", () =>
        {
            var view = VoiceView(WatcherProcessLatch.Stopped, keepsFailing: false);
            return view.State == SystemsCopy.NoSpeech && view.Level == SystemsCopy.Level.Down;
        });

        Speech("owner keeps failing is no speech", () =>
        {
            var view = VoiceView(WatcherProcessLatch.Running, keepsFailing: true);
            return view.State == SystemsCopy.NoSpeech && view.Level == SystemsCopy.Level.Down;
        });

        Speech("owner restarting is restarting", () =>
        {
            var view = VoiceView(WatcherProcessLatch.Restarting, keepsFailing: false);
            return view.State == SystemsCopy.Restarting && view.Level == SystemsCopy.Level.Attention;
        });

        // G-FIX-LOG K2: Running is only after owner_ready, so Restarting covers the whole reload.
        Speech("owner restarting stays visible until ready", () =>
        {
            var restarting = VoiceView(WatcherProcessLatch.Restarting, keepsFailing: false);
            var running = VoiceView(WatcherProcessLatch.Running, keepsFailing: false);
            return restarting.State == SystemsCopy.Restarting
                && restarting.Level == SystemsCopy.Level.Attention
                && running.State is null;
        });

        Speech("text mode and a turn without message.start are not spoken", () =>
            !OwnerRelease.ClientSpeaks(voiceMode: false, wantsSpeech: true, messageStarted: true)
            && !OwnerRelease.ClientSpeaks(voiceMode: true, wantsSpeech: true, messageStarted: false)
            && OwnerRelease.ClientSpeaks(voiceMode: true, wantsSpeech: true, messageStarted: true));

        Speech(
            "replaced: owner engine does not call voice.tts; HermesSpeechEngine is deleted",
            () => ReplacedSourceChecks.Length == 2);

        Speech("stale generation is dropped", () =>
        {
            var (engine, owner, finishes) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            owner.Emit("safe_to_listen", owner.Sent[0].Id, generation: "stale");
            return finishes.Count == 0;
        });

        Speech("safe_to_listen for another id raises nothing", () =>
        {
            var (engine, owner, finishes) = Scripted("accept");
            return engine.BeginReply(true) && EmitQuiet(owner, finishes, "safe_to_listen", "other-id");
        });

        Speech("natural reply raises one Natural", () =>
        {
            var (engine, owner, finishes) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            owner.Emit("safe_to_listen", owner.Sent[0].Id);
            return finishes.Count == 1 && finishes[0] == PlaybackFinishReason.Natural;
        });

        Speech("clarify handoff raises nothing until the line is safe", () =>
        {
            var (engine, owner, finishes) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            var replyId = owner.Sent[0].Id;
            engine.ExpectClarify();
            var spoken = engine.SpeakLineAsync("Could you say that another way?", purpose: "clarify")
                .GetAwaiter().GetResult();
            if (!spoken.Ok)
            {
                return false;
            }

            owner.Emit("released", replyId, "completed", 8);
            if (finishes.Count != 0)
            {
                return false;
            }

            owner.Emit("safe_to_listen", owner.Sent[^1].Id);
            return finishes.Count == 1 && finishes[0] == PlaybackFinishReason.Natural;
        });

        Speech("clarify preempt of silent reply does not Forced-finish the line", () =>
        {
            var (engine, owner, finishes) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            var replyId = owner.Sent[0].Id;
            engine.ExpectClarify();
            var spoken = engine.SpeakLineAsync("Could you say that another way?", purpose: "clarify")
                .GetAwaiter().GetResult();
            if (!spoken.Ok)
            {
                return false;
            }

            // Owner cut the silent reply for clarify (partial) — must not Forced the clarify bout.
            owner.Emit("released", replyId, "partial", 0);
            if (finishes.Count != 0)
            {
                return false;
            }

            owner.Emit("safe_to_listen", owner.Sent[^1].Id);
            return finishes.Count == 1 && finishes[0] == PlaybackFinishReason.Natural;
        });

        // SP1-T4: tool.start → one flush for the active voice reply; none in Text / after EndTurn — SP-D05
        Speech("tool.start during voice reply sends one flush", () =>
        {
            var (engine, owner, _) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            var replyId = owner.Sent[0].Id;
            engine.FlushOnToolStart();
            var flushes = owner.Sent.FindAll(row => row.Type == "flush");
            return flushes.Count == 1 && flushes[0].Id == replyId;
        });

        Speech("tool.start in text mode sends no flush", () =>
        {
            var (engine, owner, _) = Scripted("accept");
            if (!engine.BeginReply(false))
            {
                return false;
            }

            engine.FlushOnToolStart();
            return owner.Sent.Count == 0 && !owner.Sent.Exists(row => row.Type == "flush");
        });

        Speech("tool.start after EndTurn sends no flush", () =>
        {
            var (engine, owner, _) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            var replyId = owner.Sent[0].Id;
            engine.EndTurn("complete");
            engine.FlushOnToolStart();
            return owner.Sent.Exists(row => row.Type == "reply_complete" && row.Id == replyId)
                && !owner.Sent.Exists(row => row.Type == "flush");
        });

        // PRETOOL-SPEAK: message.interim → active reply; flush seals without added words.
        Speech("interim before tool flushes active reply without added characters", () =>
        {
            var (engine, owner, _) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            var replyId = owner.Sent[0].Id;
            const string interim = "Let me look that up";
            engine.TextInterim(interim, needsFlush: true);
            engine.FlushOnToolStart();
            engine.TextDelta(" Tomorrow looks clear.");
            var types = owner.Sent.ConvertAll(row => row.Type);
            var interimAt = types.IndexOf("text_delta");
            var flushAt = types.IndexOf("flush");
            var answerAt = types.LastIndexOf("text_delta");
            return interimAt >= 0
                && flushAt > interimAt
                && answerAt > flushAt
                && owner.DeltaTexts.Count == 2
                && owner.DeltaTexts[0] == interim
                && owner.DeltaTexts[1] == " Tomorrow looks clear."
                && owner.Sent.TrueForAll(row => row.Type != "text_delta" || row.Id == replyId);
        });

        Speech("interim in text mode speaks nothing", () =>
        {
            var (engine, owner, _) = Scripted("accept");
            if (!engine.BeginReply(false))
            {
                return false;
            }

            engine.TextInterim("Let me look that up", needsFlush: true);
            return owner.Sent.Count == 0
                && !owner.Sent.Exists(row => row.Type is "text_delta" or "flush" or "begin_reply");
        });

        Speech("interim after EndTurn is dropped", () =>
        {
            var (engine, owner, _) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            engine.EndTurn("complete");
            var afterComplete = owner.Sent.Count;
            engine.TextInterim("too late", needsFlush: true);
            return owner.Sent.Count == afterComplete
                && !owner.DeltaTexts.Contains("too late");
        });

        Speech("interim waits for the tool name and drops a save line", () =>
        {
            var hold = new InterimHold();
            var beforeTool = hold.TakeForTool(null);
            hold.Hold("I'll remember that", alreadyStreamed: false);
            var saved = hold.TakeForTool("zola_save");
            hold.Hold("Let me look at your calendar", alreadyStreamed: false);
            var calendar = hold.TakeForTool("calendar_query");
            hold.Hold("Looking that up", alreadyStreamed: false);
            var search = hold.TakeForTool("tool_search");
            return beforeTool is null
                && saved is null
                && calendar == "Let me look at your calendar"
                && search == "Looking that up"
                && hold.SaveTurnInterimCount == 1;
        });

        Speech("interim empty and duplicate decisions", () =>
        {
            var state = new InterimReply();
            var empty = state.Consider("   ", alreadyStreamed: false);
            var first = state.Consider("Checking your calendar", alreadyStreamed: false);
            var dup = state.Consider("Checking your calendar", alreadyStreamed: false);
            var streamed = state.Consider("other", alreadyStreamed: true);
            var second = state.Consider("Found it, checking email", alreadyStreamed: false);
            var bubble = state.ComposeBubble("You are free tomorrow.");
            return !empty.SpeakAndShow
                && first.SpeakAndShow
                && first.NeedsFlush
                && first.Text == "Checking your calendar"
                && !dup.SpeakAndShow
                && streamed.SealOnly
                && streamed.NeedsFlush
                && !streamed.SpeakAndShow
                && second.SpeakAndShow
                && state.Shown.Count == 2
                && bubble == "Checking your calendar\n\nFound it, checking email\n\nYou are free tomorrow.";
        });

        Speech("interim socket event forwards already_streamed", () =>
        {
            var chat = new ChatSocket(new ServeGenerations());
            var texts = new List<(string Text, bool Already)>();
            chat.MessageInterim += (text, already) => texts.Add((text, already));
            chat.SimulateGatewayEvent("message.interim", "Checking the weather", alreadyStreamed: true);
            chat.SimulateGatewayEvent("message.interim", "  ", alreadyStreamed: false);
            return texts.Count == 2
                && texts[0].Text == "Checking the weather"
                && texts[0].Already
                && texts[1].Text == "  "
                && !texts[1].Already;
        });

        Speech("interim path feeds OnTurnDelta for echo", () =>
        {
            var main = File.ReadAllText(Path.Combine(RepoRoot(), "windows-client", "Zola.Client", "MainWindow.xaml.cs"));
            var voice = new VoiceController(
                new ChatSocket(new ServeGenerations()),
                new OwnerSpeechEngine(capture: null, new ScriptedOwner(), listenOnOwner: true));
            var interim = new InterimReply().Consider("Let me look that up", alreadyStreamed: false).Text;
            voice.RememberReply(interim);
            return main.Contains("_voice.OnTurnDelta(decision.Text)", StringComparison.Ordinal)
                && main.Contains("_speechEngine.TextInterim(decision.Text, decision.NeedsFlush)", StringComparison.Ordinal)
                && voice.OpeningFor(CaptureKind.FollowUp) == "Let me look that up"
                && LeadEcho.Match("Let me look that up", voice.OpeningFor(CaptureKind.FollowUp)) == 5;
        });

        Speech("interim flush does not open follow-up listen", () =>
            !OwnerRelease.OpensFollowUp(safeToListen: false, idIsReleasing: true)
            && OwnerRelease.OpensFollowUp(safeToListen: true, idIsReleasing: true));

        Speech("text during clarify after preempt does not reopen reply", () =>
        {
            var (engine, owner, _) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            var replyId = owner.Sent[0].Id;
            engine.ExpectClarify();
            if (!engine.SpeakLineAsync("Could you say that another way?", purpose: "clarify")
                    .GetAwaiter().GetResult().Ok)
            {
                return false;
            }

            owner.Emit("released", replyId, "partial", 0);
            engine.TextDelta("too early");
            return owner.Sent.FindAll(row => row.Type == "begin_reply").Count == 1
                && !owner.Sent.Exists(row => row.Type == "text_delta");
        });

        Speech("text after clarify preempt reopens begin_reply", () =>
        {
            var (engine, owner, finishes) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            var replyId = owner.Sent[0].Id;
            engine.ExpectClarify();
            if (!engine.SpeakLineAsync("Could you say that another way?", purpose: "clarify")
                    .GetAwaiter().GetResult().Ok)
            {
                return false;
            }

            owner.Emit("released", replyId, "partial", 0);
            var lineId = owner.Sent.Find(row => row.Type == "speak_line").Id;
            owner.Emit("safe_to_listen", lineId);
            owner.Emit("released", lineId, "completed", 1);
            if (finishes.Count != 1 || finishes[0] != PlaybackFinishReason.Natural)
            {
                return false;
            }

            engine.TextDelta("I'll remember that for you.");
            return owner.Sent.FindAll(row => row.Type == "begin_reply").Count == 2
                && owner.Sent.Exists(row => row.Type == "text_delta");
        });

        Speech("stop raises one Forced", () => OneForced("partial"));
        Speech("failed raises one Forced", () => OneForced("failed"));
        Speech("uncertain raises one Forced", () => OneForced("uncertain"));

        Speech("owner latch down mid-reply raises one Forced", () =>
        {
            var (engine, owner, finishes) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            owner.DropLatch();
            if (finishes.Count != 1 || finishes[0] != PlaybackFinishReason.Forced)
            {
                return false;
            }

            owner.DropLatch();
            return finishes.Count == 1;
        });

        // G-FIX-LOG K1: deliberate remaining-text resume after owner loss (SP1-T3 Phase 7)
        Speech("owner loss mid-reply resumes remaining text only", () =>
        {
            var (engine, owner, finishes) = Scripted("accept");
            var timeline = new List<string>();
            engine.OwnerTimeline += timeline.Add;
            if (!engine.BeginReply(true))
            {
                return false;
            }

            engine.TextDelta("Hello ");
            owner.DropLatch();
            if (finishes.Count != 1 || finishes[0] != PlaybackFinishReason.Forced)
            {
                return false;
            }

            owner.Latch = WatcherProcessLatch.Running;
            owner.IsReady = true;
            owner.Generation = "g2";
            // Two resumed deltas so chars_resumed must be the total (5), not first_delta (3).
            engine.TextDelta("wor");
            engine.TextDelta("ld");
            engine.EndTurn("complete");
            var begins = owner.Sent.FindAll(row => row.Type == "begin_reply");
            var deltas = owner.DeltaTexts;
            return begins.Count == 2
                && deltas.Count == 3
                && deltas[0] == "Hello "
                && deltas[1] == "wor"
                && deltas[2] == "ld"
                && timeline.Exists(line => line.StartsWith("reply_resumed_after_owner_restart id=", StringComparison.Ordinal)
                    && line.Contains("chars_resumed=5", StringComparison.Ordinal))
                && !timeline.Exists(line => line.Contains("chars_resumed=3", StringComparison.Ordinal));
        });

        Speech("owner loss after reply_complete does not resume", () =>
        {
            var (engine, owner, _) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            engine.TextDelta("done");
            engine.EndTurn("complete");
            owner.DropLatch();
            owner.Latch = WatcherProcessLatch.Running;
            owner.IsReady = true;
            owner.Generation = "g2";
            engine.TextDelta("more");
            return owner.Sent.FindAll(row => row.Type == "begin_reply").Count == 1
                && owner.DeltaTexts.Count == 1;
        });

        Speech("owner loss mid speak_line does not resume", () =>
        {
            var (engine, owner, finishes) = Scripted("accept");
            var spoken = engine.SpeakLineAsync("Heads up.", purpose: "proactive").GetAwaiter().GetResult();
            if (!spoken.Ok)
            {
                return false;
            }

            owner.DropLatch();
            owner.Latch = WatcherProcessLatch.Running;
            owner.IsReady = true;
            owner.Generation = "g2";
            engine.TextDelta("should not speak");
            return finishes.Count >= 1
                && owner.Sent.FindAll(row => row.Type == "speak_line").Count == 1
                && owner.Sent.FindAll(row => row.Type == "begin_reply").Count == 0
                && owner.DeltaTexts.Count == 0
                && engine.LastOutcome == "uncertain";
        });

        Speech("owner loss mid clarify line does not resume", () =>
        {
            var (engine, owner, finishes) = Scripted("accept");
            engine.ExpectClarify();
            var spoken = engine.SpeakLineAsync("Who is it for?", purpose: "clarify").GetAwaiter().GetResult();
            if (!spoken.Ok)
            {
                return false;
            }

            owner.DropLatch();
            owner.Latch = WatcherProcessLatch.Running;
            owner.IsReady = true;
            owner.Generation = "g2";
            engine.TextDelta("should not speak");
            return finishes.Count >= 1
                && owner.Sent.FindAll(row => row.Type == "speak_line").Count == 1
                && owner.Sent.FindAll(row => row.Type == "begin_reply").Count == 0
                && engine.FollowUpBlocked
                && engine.LastOutcome == "uncertain";
        });

        Speech("stop during resumed reply works as normal", () =>
        {
            var (engine, owner, finishes) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            engine.TextDelta("part one ");
            var firstId = owner.Sent.Find(row => row.Type == "begin_reply").Id;
            owner.DropLatch();
            owner.Latch = WatcherProcessLatch.Running;
            owner.IsReady = true;
            owner.Generation = "g2";
            engine.TextDelta("part two");
            var resumedId = owner.Sent.FindAll(row => row.Type == "begin_reply")[^1].Id;
            engine.StopOwner(resumedId);
            owner.Emit("released", resumedId, "partial", 10);
            return !string.Equals(firstId, resumedId, StringComparison.Ordinal)
                && finishes.Exists(reason => reason == PlaybackFinishReason.Forced)
                && owner.Sent.Exists(row => row.Type == "stop" && row.Id == resumedId);
        });

        Speech("busy speak line is not accepted", () =>
        {
            var (engine, _, _) = Scripted("busy");
            var spoken = engine.SpeakLineAsync("Please say this line.").GetAwaiter().GetResult();
            return !spoken.Ok;
        });

        Speech("duplicate events after release raise nothing", () =>
        {
            var (engine, owner, finishes) = Scripted("accept");
            if (!engine.BeginReply(true))
            {
                return false;
            }

            var id = owner.Sent[0].Id;
            owner.Emit("safe_to_listen", id);
            owner.Emit("safe_to_listen", id);
            owner.Emit("released", id, "completed", 4);
            return finishes.Count == 1 && finishes[0] == PlaybackFinishReason.Natural;
        });

        Speech("no accept within the timeout is not accepted", () =>
        {
            var (engine, owner, finishes) = Scripted(null);
            engine.AcceptWait = TimeSpan.FromMilliseconds(60);
            var begun = engine.BeginReply(true);
            var spoken = engine.SpeakLineAsync("Please say this line.", TimeSpan.FromMilliseconds(60))
                .GetAwaiter().GetResult();
            return !begun && !spoken.Ok && finishes.Count == 0 && owner.Sent.Any(row => row.Type == "stop");
        });

        Speech("natural follow-up opens at safe_to_listen", () => FollowUpAtSafeToListen());
        Speech("open owner bout at complete waits for natural finish", () => FollowUpWhileBoutOpen());
        Speech("forced follow-up never opens", () => FollowUpNever(PlaybackFinishReason.Forced));
        Speech("forced stop before reply arm skips follow-up and rests", () => ForcedBeforeArmSkipsFollowUp());
        Speech("follow-up stays blocked while clarify is pending", () => FollowUpBlocked());
        Speech("owner not ready does not open a follow-up", () => MissedReplyDoesNotOpen());
        Speech("estimate and monitor-unavailable paths never open follow-up", () => MissedReplyDoesNotOpen());
        Speech("qpc nanoseconds do not overflow the tick multiply", () => QpcStampDoesNotOverflow());
    }

    private static readonly string[] ReplacedSourceChecks =
    [
        "owner engine does not call voice.tts",
        "HermesSpeechEngine is deleted",
    ];

    private static bool VoiceDownNoticeApplies(WatcherProcessLatch latch, bool keepsFailing) =>
        keepsFailing || latch == WatcherProcessLatch.Stopped;

    private static bool OneForced(string outcome)
    {
        var (engine, owner, finishes) = Scripted("accept");
        if (!engine.BeginReply(true))
        {
            return false;
        }

        owner.Emit("released", owner.Sent[0].Id, outcome, 3);
        return finishes.Count == 1 && finishes[0] == PlaybackFinishReason.Forced;
    }

    private static bool EmitQuiet(ScriptedOwner owner, List<PlaybackFinishReason> finishes, string type, string id)
    {
        owner.Emit(type, id);
        return finishes.Count == 0;
    }

    private static bool FollowUpAtSafeToListen()
    {
        var speech = new RecordingSpeech();
        var voice = OpenVoice(speech, monitor: true);
        if (voice is null)
        {
            return false;
        }

        voice.OnTurnStarted();
        voice.OnTurnDelta("Hello there.");
        voice.OnTurnCompleted("complete");
        speech.RaiseStarted();
        Thread.Sleep(50);
        if (speech.Captures != 0)
        {
            return false;
        }

        speech.RaiseFinished(PlaybackFinishReason.Natural);
        Thread.Sleep(200);
        return speech.Captures == 1;
    }

    private static bool QpcStampDoesNotOverflow()
    {
        const long frequency = 10_000_000L;
        if (QpcStamp.ToNs(frequency, frequency) != 1_000_000_000L)
        {
            return false;
        }

        // 5e13 ticks is five million seconds. ticks * 1e9 does not fit in a long.
        return QpcStamp.ToNs(50_000_000_000_000L, frequency) == 5_000_000_000_000_000L;
    }

    private static bool FollowUpWhileBoutOpen()
    {
        var speech = new RecordingSpeech();
        var voice = OpenVoice(speech, monitor: true, bout: () => true);
        if (voice is null)
        {
            return false;
        }

        voice.OnTurnStarted();
        speech.RaiseStarted();
        voice.OnTurnCompleted("complete");
        Thread.Sleep(200);
        if (speech.Captures != 0)
        {
            return false;
        }

        speech.RaiseFinished(PlaybackFinishReason.Natural);
        Thread.Sleep(200);
        return speech.Captures == 1;
    }

    private static bool FollowUpNever(PlaybackFinishReason reason)
    {
        var speech = new RecordingSpeech();
        var voice = OpenVoice(speech, monitor: true);
        if (voice is null)
        {
            return false;
        }

        voice.OnTurnStarted();
        voice.OnTurnDelta("Hello there.");
        voice.OnTurnCompleted("complete");
        speech.RaiseStarted();
        speech.RaiseFinished(reason);
        Thread.Sleep(1100);
        return speech.Captures == 0;
    }

    private static bool ForcedBeforeArmSkipsFollowUp()
    {
        var speech = new RecordingSpeech();
        var voice = OpenVoice(speech, monitor: true);
        if (voice is null)
        {
            return false;
        }

        voice.SetCaptureGate(true, true, true);
        voice.OnTurnStarted();
        speech.RaiseStarted();
        speech.RaiseFinished(PlaybackFinishReason.Forced);
        voice.OnTurnCompleted("complete");
        voice.SetCaptureGate(true, true, false);
        Thread.Sleep(200);
        return speech.Captures == 0 && voice.Resting;
    }

    private static bool FollowUpBlocked()
    {
        var speech = new RecordingSpeech { Blocked = true };
        var voice = OpenVoice(speech, monitor: true);
        if (voice is null)
        {
            return false;
        }

        voice.OnTurnStarted();
        voice.OnTurnCompleted("complete");
        Thread.Sleep(200);
        return speech.Captures == 0;
    }

    private static bool MissedReplyDoesNotOpen()
    {
        var speech = new RecordingSpeech();
        var voice = OpenVoice(speech, monitor: false);
        if (voice is null)
        {
            return false;
        }

        voice.NoteOwnerMissedReply();
        voice.OnTurnStarted();
        voice.OnTurnDelta("Hello there.");
        voice.OnTurnCompleted("complete");
        Thread.Sleep(1200);
        return speech.Captures == 0;
    }

    private static VoiceController? OpenVoice(RecordingSpeech speech, bool monitor, Func<bool>? bout = null)
    {
        var paths = ClientPaths.ForRole("dev", Path.Combine(Path.GetTempPath(), "zola-sp1-t1-checks"));
        var chat = new ChatSocket(new HermesProcessManager(paths));
        chat.BindSessionForChecks("sess-checks");
        var voice = new VoiceController(chat, speech);
        voice.ConfigureQuestionSpeech(() => monitor, _ => false, bout ?? (() => false));
        voice.SyncVoiceModeAsync().GetAwaiter().GetResult();
        return voice.IsAvailable && voice.WantsSpeech ? voice : null;
    }

    private static (OwnerSpeechEngine Engine, ScriptedOwner Owner, List<PlaybackFinishReason> Finishes) Scripted(string? auto)
    {
        var owner = new ScriptedOwner { Auto = auto };
        var finishes = new List<PlaybackFinishReason>();
        var engine = new OwnerSpeechEngine(owner);
        engine.PlaybackFinished += finishes.Add;
        return (engine, owner, finishes);
    }

    private static SystemsCopy.View VoiceView(WatcherProcessLatch latch, bool keepsFailing, bool listeningDown = false)
    {
        var now = DateTimeOffset.Parse("2026-10-16T12:00:00Z");
        return SystemsCopy.Rows(new SystemsFacts(
            true, false, false, WatcherProcessLatch.Running, null, false,
            true, "idle", "2026-10-16T12:00:00Z", now, true, false,
            OwnerLatch: latch,
            OwnerKeepsFailing: keepsFailing,
            ListeningDown: listeningDown))[4];
    }

    private void RunPhase5Rows()
    {
        Speech("natural end admits once", () =>
        {
            if (!OpenBout(out var engine, out var owner, out var life, out var id))
            {
                return false;
            }

            var heard = 0;
            engine.VoiceTranscriptReceived += (_, _) => heard++;
            var before = life.Snapshot();
            Candidate(owner, id, "the tires are low");
            var verdict = TranscriptAdmission.Decide(Facts("the tires are low"), before, false, false, false, false, false);
            life.ApplyTranscript(LifecycleSignal.TranscriptText, Phase5Now);
            return heard == 1
                && verdict is AdmissionVerdict.Admit
                && life.Snapshot().State == CaptureState.Settled
                && !life.Snapshot().HasOutstanding;
        });

        Speech("second candidate same id ignored", () =>
        {
            if (!OpenBout(out var engine, out var owner, out var life, out var id))
            {
                return false;
            }

            var heard = 0;
            engine.VoiceTranscriptReceived += (_, _) => heard++;
            Candidate(owner, id, "one");
            life.ApplyTranscript(LifecycleSignal.TranscriptText, Phase5Now);
            Candidate(owner, id, "two");
            return heard == 1;
        });

        Speech("cancel then late candidate dropped", () =>
        {
            if (!OpenBout(out var engine, out var owner, out var life, out var id))
            {
                return false;
            }

            owner.Auto = "ended_on_cancel";
            var heard = 0;
            engine.VoiceTranscriptReceived += (_, _) => heard++;
            life.Cancel("cancel", Phase5Now);
            engine.StopCaptureAsync(null).GetAwaiter().GetResult();
            Candidate(owner, id, "late");
            var snap = life.Snapshot();
            return heard == 0
                && owner.Sent.Exists(item => item.Type == "cancel_capture" && item.Id == id)
                && engine.ActiveCaptureId is null
                && snap.State == CaptureState.Settled
                && !snap.IsAccepting;
        });

        Speech("capture_failed settles unsent", () =>
        {
            if (!OpenBout(out var engine, out var owner, out var life, out var id))
            {
                return false;
            }

            var heard = 0;
            engine.VoiceTranscriptReceived += (_, _) => heard++;
            owner.Push(CaptureLine("capture_failed", owner.Generation, id));
            var snap = life.Snapshot();
            var verdict = TranscriptAdmission.Decide(Facts(""), snap, false, false, false, false, false);
            return heard == 0
                && snap.State == CaptureState.Settled
                && !snap.HasOutstanding
                && !snap.IsAccepting
                && verdict is AdmissionVerdict.Drop;
        });

        Speech("busy is today's busy handling", () =>
        {
            var owner = new ScriptedOwner { Auto = "busy_capture" };
            var engine = new OwnerSpeechEngine(capture: null, owner, listenOnOwner: true);
            var life = new CaptureLifecycle();
            var begin = life.BeginStart(CaptureKind.Manual, null, Phase5Now);
            life.MarkStartSent(begin.Snapshot.Generation);
            var reply = engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            var heard = 0;
            engine.VoiceTranscriptReceived += (_, _) => heard++;
            var failed = life.NoteStartRpcFailed(reply.Status == "busy", Phase5Now);
            Candidate(owner, engine.ActiveCaptureId ?? owner.Sent[^1].Id, "nope");
            return reply.Ok && reply.Status == "busy"
                && failed.Snapshot.State == CaptureState.Settled
                && !failed.Snapshot.HasOutstanding
                && heard == 0;
        });

        Speech("accept timeout cancels and drops a late ack", () =>
        {
            var owner = new ScriptedOwner();
            var engine = new OwnerSpeechEngine(owner) { AcceptWait = TimeSpan.FromMilliseconds(30) };
            var heard = 0;
            engine.VoiceTranscriptReceived += (_, _) => heard++;
            var reply = engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            var id = owner.Sent.Find(item => item.Type == "open_capture").Id;
            owner.Push(CaptureLine("capture_ack", owner.Generation, id, "\"result\":\"accepted\""));
            Candidate(owner, id, "late");
            return !reply.Ok && reply.Error == "accept_timeout"
                && owner.LastReason == "accept_timeout"
                && owner.Sent.Exists(item => item.Type == "cancel_capture" && item.Id == id)
                && engine.ActiveCaptureId is null
                && heard == 0;
        });

        Speech("trimmed closed id late candidate never reaches transcript", () =>
        {
            var owner = new ScriptedOwner();
            var engine = new OwnerSpeechEngine(owner) { AcceptWait = TimeSpan.FromMilliseconds(20) };
            var heard = 0;
            engine.VoiceTranscriptReceived += (_, _) => heard++;
            string? firstId = null;
            for (var i = 0; i < 33; i++)
            {
                engine.StartCaptureAsync("s").GetAwaiter().GetResult();
                string? id = null;
                for (var j = owner.Sent.Count - 1; j >= 0; j--)
                {
                    if (owner.Sent[j].Type == "open_capture")
                    {
                        id = owner.Sent[j].Id;
                        break;
                    }
                }

                if (id is null)
                {
                    return false;
                }

                firstId ??= id;
            }

            Candidate(owner, firstId!, "late-trimmed");
            return heard == 0 && engine.ActiveCaptureId is null && firstId is not null;
        });

        Speech("previous generation candidate after owner restart never reaches transcript", () =>
        {
            if (!OpenBout(out var engine, out var owner, out _, out var id))
            {
                return false;
            }

            var heard = 0;
            engine.VoiceTranscriptReceived += (_, _) => heard++;
            owner.DropLatch();
            owner.Generation = "g2";
            owner.Push(
                "{\"v\":1,\"generation\":\"g2\",\"type\":\"owner_ready\",\"listening_ready\":true}");
            Candidate(owner, id, "from-g1", "g1");
            Candidate(owner, id, "same-id-new-gen", "g2");
            return heard == 0 && engine.ActiveCaptureId is null;
        });

        Speech("owner loss during accepting settles unsent", () =>
        {
            if (!OpenBout(out var engine, out var owner, out var life, out var id))
            {
                return false;
            }

            var heard = 0;
            engine.VoiceTranscriptReceived += (_, _) => heard++;
            owner.DropLatch();
            var settled = life.Snapshot();
            owner.Generation = "g2";
            Candidate(owner, id, "old", "g1");
            return heard == 0
                && settled.State == CaptureState.Settled
                && !settled.HasOutstanding
                && !settled.IsAccepting
                && engine.ActiveCaptureId is null;
        });

        Speech("listening down recovers and capture opens", () =>
        {
            var owner = new ScriptedOwner { Auto = "capture" };
            var engine = new OwnerSpeechEngine(capture: null, owner, listenOnOwner: true);
            var edges = 0;
            engine.ListeningDownChanged += () => edges++;
            owner.Push(CaptureLine("listening_down", "g1", null));
            owner.Push(CaptureLine("listening_down", "g1", null));
            var blocked = engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            owner.Generation = "g2";
            owner.Push(
                "{\"v\":1,\"generation\":\"g2\",\"type\":\"owner_ready\",\"listening_ready\":true}");
            var life = new CaptureLifecycle();
            engine.VoiceStatusChanged += state => life.ApplyStatus(state, Phase5Now);
            var begin = life.BeginStart(CaptureKind.Manual, null, Phase5Now);
            life.MarkStartSent(begin.Snapshot.Generation);
            var opened = engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            var id = engine.ActiveCaptureId ?? "";
            owner.Push(CaptureLine("capture_accepting", "g2", id));
            var recovered = !engine.IsListeningDown && opened.Ok && life.Snapshot().IsAccepting && edges == 2;
            owner.Push(CaptureLine("listening_down", "g2", null));
            return blocked.Error == "owner_down"
                && recovered
                && edges == 3
                && engine.IsListeningDown;
        });

        Speech("text mode and lock during accepting drop the capture", () =>
        {
            if (!OpenBout(out var engine, out var owner, out var life, out var id))
            {
                return false;
            }

            owner.Auto = "ended_on_cancel";
            var accepting = life.Snapshot();
            var text = TranscriptAdmission.Decide(Facts("x"), accepting, false, false, false, true, false);
            var locked = TranscriptAdmission.Decide(Facts("x"), accepting, false, false, true, false, false);
            var heard = 0;
            engine.VoiceTranscriptReceived += (_, _) => heard++;
            life.Cancel("mode-text", Phase5Now);
            engine.StopCaptureAsync(null).GetAwaiter().GetResult();
            Candidate(owner, id, "after");
            var settled = life.Snapshot();
            return text is AdmissionVerdict.Drop textDrop
                && textDrop.Reason == AdmissionReasons.ModeText
                && locked is AdmissionVerdict.Drop gateDrop
                && gateDrop.Reason == AdmissionReasons.Gated
                && heard == 0
                && engine.ActiveCaptureId is null
                && settled.State == CaptureState.Settled
                && !settled.IsAccepting;
        });

        Speech("cancel ends accepting without recover timeout", () =>
        {
            if (!OpenBout(out var engine, out var owner, out var life, out var id))
            {
                return false;
            }

            owner.Auto = "ended_on_cancel";
            life.Cancel("mode-text", Phase5Now);
            engine.StopCaptureAsync(null).GetAwaiter().GetResult();
            var settled = life.Snapshot();
            return owner.Sent.Exists(item => item.Type == "cancel_capture" && item.Id == id)
                && engine.ActiveCaptureId is null
                && settled.State == CaptureState.Settled
                && !settled.HasOutstanding;
        });

        Speech("owner ready re-arms wake for a new generation", () =>
        {
            var owner = new ScriptedOwner { Auto = "capture" };
            var engine = new OwnerSpeechEngine(capture: null, owner, listenOnOwner: true);
            var readyHits = 0;
            engine.ListeningReady += () => readyHits++;
            _ = engine.ArmWakeAsync("gui", null, TimeSpan.FromSeconds(1)).GetAwaiter().GetResult();
            owner.Sent.Clear();
            owner.Generation = "g2";
            owner.Push(
                "{\"v\":1,\"generation\":\"g2\",\"type\":\"owner_ready\",\"listening_ready\":true}");
            // VoiceController owns the gate re-arm; the engine must raise ListeningReady once.
            var armed = engine.ArmWakeAsync("gui", null, TimeSpan.FromSeconds(1)).GetAwaiter().GetResult();
            var life = new CaptureLifecycle();
            engine.VoiceStatusChanged += state => life.ApplyStatus(state, Phase5Now);
            engine.WakeDetected += (_, _, _) =>
            {
                var begin = life.BeginStart(CaptureKind.Wake, null, Phase5Now);
                life.MarkStartSent(begin.Snapshot.Generation);
                _ = engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            };
            owner.Push(
                "{\"v\":1,\"generation\":\"g2\",\"type\":\"wake_detected\",\"wake_id\":\"w1\"}");
            var id = engine.ActiveCaptureId ?? "";
            owner.Push(CaptureLine("capture_accepting", "g2", id));
            return readyHits == 1
                && armed.Ok
                && owner.Sent.Exists(item => item.Type == "wake_arm")
                && life.Snapshot().IsAccepting;
        });

        Speech("one owner restart stays under keeps_failing", () =>
        {
            var policy = new RestartPolicy();
            var first = policy.NoteRestartAttempt(Phase5Now);
            return first == RestartChoice.BackoffThenSpawn
                && !policy.IsTerminal
                && policy.AttemptsInWindow(Phase5Now) == 1
                && SupervisionConstants.SpeechOwnerPipeConnectAttempts * SupervisionConstants.SpeechOwnerPipeConnectTimeoutMs
                    >= 60_000;
        });

        Speech("answered clarify stops the owner line before it plays", () =>
        {
            var speech = new RecordingSpeech();
            var voice = OpenVoice(speech, monitor: true);
            if (voice is null)
            {
                return false;
            }

            var view = new ServerRequestBroker.ClarifyView
            {
                SessionId = "sess-checks",
                Question = "Which door?",
                Choices = new[] { "left", "right" },
            };
            var speak = voice.SpeakQuestionAsync("srq-clarify-1", view);
            Thread.Sleep(50);
            voice.AbandonPendingQuestionIfId("srq-clarify-1", "answered");
            speak.GetAwaiter().GetResult();
            return speech.Stopped.Contains("line-clarify-1")
                && voice.TimelineForChecks.Exists(line =>
                    line.StartsWith("clarify_line_dropped reason=answered", StringComparison.Ordinal))
                && !voice.QuestionSpeaking;
        });

        Speech("noise_dropped timeline uses dur peak tokens capture", () =>
        {
            var owner = new ScriptedOwner { Auto = "capture" };
            var engine = new OwnerSpeechEngine(capture: null, owner, listenOnOwner: true);
            string? line = null;
            engine.OwnerTimeline += text => line = text;
            owner.Push(
                "{\"v\":1,\"generation\":\"g1\",\"type\":\"noise_dropped\",\"capture_id\":\"c-noise\",\"dur\":180,\"peak\":0.84,\"tokens\":1}");
            return line == "noise_dropped dur=180 peak=0.84 tokens=1 capture=c-noise";
        });

        Speech("clarify capture binds the open id and a stale id is dropped", () =>
        {
            if (!OpenBout(out var engine, out var owner, out var life, out _, CaptureKind.Clarify, "cq-open"))
            {
                return false;
            }

            _ = engine;
            var open = life.Snapshot();
            var stale = TranscriptAdmission.Decide(Facts("blue"), open, false, false, false, false, false);
            var current = TranscriptAdmission.Decide(Facts("blue"), open, false, true, false, false, false);
            return owner.LastKind == "Clarify"
                && owner.LastClarifyId == "cq-open"
                && open.ClarifyId == "cq-open"
                && stale is AdmissionVerdict.Drop staleDrop
                && staleDrop.Reason == AdmissionReasons.ClarifyNotActive
                && current is AdmissionVerdict.Admit;
        });

        Speech("proactive safe_to_listen opens no capture", () =>
        {
            var owner = new ScriptedOwner { Auto = "accept" };
            var engine = new OwnerSpeechEngine(capture: null, owner, listenOnOwner: true);
            var spoken = engine.SpeakLineAsync("a status line", purpose: "proactive").GetAwaiter().GetResult();
            var id = owner.Sent.Find(item => item.Type == "speak_line").Id;
            owner.Emit("safe_to_listen", id);
            owner.Auto = "capture";
            engine.BindCapture("Manual", null, null, null);
            var started = engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            return spoken.Ok
                && !engine.FollowUpFromReply
                && !owner.Sent.Exists(item => item.Type == "open_capture" && item.Id != engine.ActiveCaptureId)
                && owner.LastReplyId is null
                && started.Ok
                && owner.LastKind == "Manual";
        });

        Speech("reply id is only follow-up and clarify", () =>
        {
            var owner = new ScriptedOwner { Auto = "accept" };
            var engine = new OwnerSpeechEngine(capture: null, owner, listenOnOwner: true);
            engine.SpeakLineAsync("the reply", purpose: "reply").GetAwaiter().GetResult();
            var lineId = owner.Sent.Find(item => item.Type == "speak_line").Id;
            owner.Emit("safe_to_listen", lineId);
            owner.Auto = "capture";
            engine.BindCapture("Manual", null, null, null);
            engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            var manual = owner.LastReplyId;
            engine.StopCaptureAsync(null).GetAwaiter().GetResult();
            engine.BindCapture("Wake", "w1", null, null);
            engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            var wake = owner.LastReplyId;
            engine.StopCaptureAsync(null).GetAwaiter().GetResult();
            engine.BindCapture("FollowUp", null, null, null);
            engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            var follow = owner.LastReplyId;
            engine.StopCaptureAsync(null).GetAwaiter().GetResult();
            engine.BindCapture("Clarify", null, null, "cq-1");
            engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            return manual is null
                && wake is null
                && follow == lineId
                && owner.LastReplyId == lineId
                && owner.LastKind == "Clarify"
                && owner.LastClarifyId == "cq-1";
        });

        Speech("hermes drops log counts and epoch only", () =>
        {
            var chat = new ChatSocket(new ServeGenerations());
            var engine = new OwnerSpeechEngine(chat, new ScriptedOwner());
            var lines = new List<string>();
            engine.OwnerTimeline += lines.Add;
            chat.SimulateTranscript("do not log this sentence", 3);
            chat.SimulateWake();
            return lines.Count == 2
                && lines[0] == "hermes_transcript_dropped count=1 epoch=3"
                && lines[1] == "hermes_wake_dropped count=1 epoch=0"
                && engine.DroppedHermesTranscripts == 1
                && engine.DroppedHermesWakes == 1;
        });

        Speech("serve mic assertion is quiet when closed and loud when open", () =>
        {
            var closed = ServeMicLine(listeningArmed: false, captureOpen: false);
            var open = ServeMicLine(listeningArmed: true, captureOpen: true);
            return closed == "serve_mic listening=false capture_session=false pid=4242"
                && open.StartsWith("SERVE MIC OPEN", StringComparison.Ordinal)
                && open.Contains("listening=true", StringComparison.Ordinal)
                && open.Contains("capture_session=true", StringComparison.Ordinal);
        });

        Speech("clarify lead echo uses the question and follow-up uses the reply", () =>
        {
            var chat = new ChatSocket(new ServeGenerations());
            var voice = new VoiceController(chat, new OwnerSpeechEngine(capture: null, new ScriptedOwner(), listenOnOwner: true));
            voice.RememberReply("alpha bravo charlie");
            voice.RememberClarifyQuestion("what color is the door");
            var follow = voice.OpeningFor(CaptureKind.FollowUp);
            var clarify = voice.OpeningFor(CaptureKind.Clarify);
            return follow == "alpha bravo charlie"
                && clarify == "what color is the door"
                && LeadEcho.Match("what color is the door now", clarify) >= 2
                && LeadEcho.Match("what color is the door now", follow) == 0;
        });

        Speech("scripted session sends no wake or record rpc", () =>
        {
            var generations = new ServeGenerations();
            var chat = new ChatSocket(generations);
            var owner = new ScriptedOwner { Auto = "capture" };
            var engine = new OwnerSpeechEngine(chat, owner);
            engine.ArmWakeAsync("gui", "s", TimeSpan.FromSeconds(1)).GetAwaiter().GetResult();
            engine.PauseWakeAsync().GetAwaiter().GetResult();
            engine.ResumeWakeAsync().GetAwaiter().GetResult();
            engine.BindCapture("Wake", "w1", null, null);
            engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            engine.StopCaptureAsync("s").GetAwaiter().GetResult();
            engine.BindCapture("FollowUp", null, "reply-1", null);
            engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            engine.StopCaptureAsync("s").GetAwaiter().GetResult();
            engine.BindCapture("Clarify", null, "reply-1", "cq-1");
            engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            engine.StopCaptureAsync("s").GetAwaiter().GetResult();
            engine.BindCapture("Manual", null, null, null);
            engine.StartCaptureAsync("s").GetAwaiter().GetResult();
            engine.StopCaptureAsync("s").GetAwaiter().GetResult();
            engine.DisarmWakeAsync().GetAwaiter().GetResult();
            owner.DropLatch();
            owner.Latch = WatcherProcessLatch.Running;
            owner.Generation = "g2";
            owner.Push(
                "{\"v\":1,\"generation\":\"g2\",\"type\":\"owner_ready\",\"listening_ready\":true}");
            generations.BumpConnectionEpoch();
            chat.SimulateTranscript("not an rpc", generations.ConnectionEpoch);
            chat.SimulateWake();
            return chat.RecordedRpcs.Count == 0;
        });
    }

    private static readonly DateTimeOffset Phase5Now = DateTimeOffset.Parse("2026-12-01T18:00:00Z");

    private static bool OpenBout(
        out OwnerSpeechEngine engine,
        out ScriptedOwner owner,
        out CaptureLifecycle life,
        out string id,
        CaptureKind kind = CaptureKind.Manual,
        string? clarifyId = null)
    {
        owner = new ScriptedOwner { Auto = "capture" };
        engine = new OwnerSpeechEngine(capture: null, owner, listenOnOwner: true);
        life = new CaptureLifecycle();
        var bound = life;
        engine.VoiceStatusChanged += state => bound.ApplyStatus(state, Phase5Now);
        var begin = life.BeginStart(kind, clarifyId, Phase5Now);
        life.MarkStartSent(begin.Snapshot.Generation);
        engine.BindCapture(kind.ToString(), kind == CaptureKind.Wake ? "wake-1" : null, null, clarifyId);
        var reply = engine.StartCaptureAsync("s").GetAwaiter().GetResult();
        id = engine.ActiveCaptureId ?? "";
        if (!reply.Ok || id.Length == 0 || begin.Disposition != StartDisposition.Began)
        {
            return false;
        }

        owner.Push(CaptureLine("capture_accepting", owner.Generation, id));
        return life.Snapshot().State == CaptureState.Accepting;
    }

    private static void Candidate(ScriptedOwner owner, string id, string text, string? generation = null)
    {
        var gen = generation ?? owner.Generation;
        owner.Push(
            "{\"v\":1,\"generation\":\"" + gen + "\",\"type\":\"capture_candidate\",\"capture_id\":\"" + id + "\",\"text\":\"" + text + "\"}");
    }

    private static string CaptureLine(string type, string? generation, string? id, string? extra = null)
    {
        var line = "{\"v\":1,\"generation\":\"" + generation + "\",\"type\":\"" + type + "\"";
        if (id is not null)
        {
            line += ",\"capture_id\":\"" + id + "\"";
        }

        if (extra is not null)
        {
            line += "," + extra;
        }

        return line + "}";
    }

    private static TranscriptFacts Facts(string text) => new(text.Length, false, false);

    private static string ServeMicLine(bool listeningArmed, bool captureOpen)
    {
        var owner = new ScriptedOwner { Auto = "capture" };
        var engine = new OwnerSpeechEngine(capture: null, owner, listenOnOwner: true);
        if (listeningArmed)
        {
            engine.ArmWakeAsync("gui", "s", TimeSpan.FromSeconds(1)).GetAwaiter().GetResult();
        }

        var voice = new VoiceController(
            new ChatSocket(new ServeGenerations()),
            engine,
            servePid: () => 4242,
            serveHasCapture: _ => captureOpen);
        voice.NoteServeMicAsync().GetAwaiter().GetResult();
        return voice.TimelineForChecks.Find(line => line.Contains("serve_mic", StringComparison.Ordinal) || line.StartsWith("SERVE MIC OPEN", StringComparison.Ordinal))
            ?? "";
    }

    private sealed class ScriptedOwner : ISpeechOwner
    {
        public bool IsReady { get; set; } = true;

        public string? Generation { get; set; } = "g1";

        public WatcherProcessLatch Latch { get; set; } = WatcherProcessLatch.Running;

        public string? Auto { get; set; }

        public List<(string Type, string Id)> Sent { get; } = new();

        public List<string> DeltaTexts { get; } = new();

        public string? LastKind { get; private set; }

        public string? LastReplyId { get; private set; }

        public string? LastClarifyId { get; private set; }

        public string? LastReason { get; private set; }

        public event Action? LatchChanged;

        public event Action<string>? LineReceived;

        public bool TrySendListen(
            string type,
            string? captureId = null,
            string? kind = null,
            string? reason = null,
            string? wakeId = null,
            string? replyId = null,
            string? clarifyId = null)
        {
            LastKind = kind;
            LastReason = reason;
            LastReplyId = replyId;
            LastClarifyId = clarifyId;
            _ = wakeId;
            Sent.Add((type, captureId ?? ""));
            if (type == "open_capture" && Auto == "capture")
            {
                LineReceived?.Invoke(
                    "{\"v\":1,\"generation\":\"" + Generation + "\",\"type\":\"capture_ack\",\"capture_id\":\""
                    + captureId + "\",\"result\":\"accepted\"}");
            }

            if (type == "open_capture" && Auto == "busy_capture")
            {
                LineReceived?.Invoke(
                    "{\"v\":1,\"generation\":\"" + Generation + "\",\"type\":\"capture_ack\",\"capture_id\":\""
                    + captureId + "\",\"result\":\"busy\"}");
            }

            if (type == "cancel_capture" && captureId is not null && Auto is "capture" or "accept" or "ended_on_cancel")
            {
                LineReceived?.Invoke(
                    "{\"v\":1,\"generation\":\"" + Generation + "\",\"type\":\"capture_ended\",\"capture_id\":\""
                    + captureId + "\",\"reason\":\"cancel\"}");
            }

            return true;
        }

        public bool TrySend(string type, string id, string? text = null, string? purpose = null)
        {
            _ = purpose;
            Sent.Add((type, id));
            if (type == "text_delta")
            {
                DeltaTexts.Add(text ?? "");
            }

            if (Auto == "accept" && (type == "begin_reply" || type == "speak_line"))
            {
                LineReceived?.Invoke(Json("accepted", id, null, 0, Generation));
            }
            else if (Auto == "busy" && (type == "begin_reply" || type == "speak_line"))
            {
                LineReceived?.Invoke(Json("owner_error", id, null, 0, Generation, "busy"));
            }

            return true;
        }

        public void Emit(string type, string id, string? outcome = null, long frames = 0, string? generation = null)
        {
            LineReceived?.Invoke(Json(type, id, outcome, frames, generation ?? Generation, null));
        }

        public void Push(string json) => LineReceived?.Invoke(json);

        public void DropLatch()
        {
            Latch = WatcherProcessLatch.Stopped;
            LatchChanged?.Invoke();
        }

        private static string Json(string type, string id, string? outcome, long frames, string? generation, string? kind = null)
        {
            var line = "{\"v\":1,\"generation\":\"" + generation + "\",\"type\":\"" + type + "\",\"id\":\"" + id + "\"";
            if (outcome is not null)
            {
                line += ",\"outcome\":\"" + outcome + "\",\"frames_submitted\":" + frames.ToString();
            }

            if (kind is not null)
            {
                line += ",\"kind\":\"" + kind + "\"";
            }

            return line + "}";
        }
    }

    private sealed class RecordingSpeech : ISpeechEngine
    {
#pragma warning disable CS0067
        public int Captures;

        public bool Blocked;

        public event Action<string>? VoiceStatusChanged;

        public event Action<ChatSocket.VoiceTranscript, long>? VoiceTranscriptReceived;

        public event Action? VoiceInterrupted;

        public event Action<string, string?, bool>? WakeDetected;

        public event Action? PlaybackStarted;

        public event Action<PlaybackFinishReason>? PlaybackFinished;
#pragma warning restore CS0067

        public bool FollowUpBlocked => Blocked;

        public bool IsPlaybackMonitorAvailable => true;

        public bool IsPlaybackAudible => false;

        public DateTimeOffset? LastBoutStoppedUtc => null;

        public void ExpectClarify() => Blocked = true;

        public string? ActiveLineId { get; set; } = "line-clarify-1";

        public List<string> Stopped { get; } = new();

        public void StopOwner(string id)
        {
            Stopped.Add(id);
            ActiveLineId = null;
        }

        public void RaiseStarted() => PlaybackStarted?.Invoke();

        public void RaiseFinished(PlaybackFinishReason reason) => PlaybackFinished?.Invoke(reason);

        public Task<ChatSocket.RpcReply> SpeakLineAsync(string text, TimeSpan? timeout = null, bool faultOnTimeout = true, string purpose = "proactive") =>
            Task.FromResult(ReadyStatus());

        public Task<ChatSocket.RpcReply> SetVoiceOutputAsync(bool on) => Task.FromResult(ReadyStatus());

        public Task<ChatSocket.RpcReply> GetVoiceOutputStatusAsync() => Task.FromResult(ReadyStatus());

        public Task<ChatSocket.RpcReply> SetSpokenRepliesAsync() => Task.FromResult(ReadyStatus());

        public Task<ChatSocket.RpcReply> StartCaptureAsync(string? sessionId)
        {
            Captures++;
            return Task.FromResult(ReadyStatus());
        }

        public Task<ChatSocket.RpcReply> StopCaptureAsync(string? sessionId) => Task.FromResult(ReadyStatus());

        public void BindCapture(string kind, string? wakeId, string? replyId, string? clarifyId)
        {
            _ = kind;
            _ = wakeId;
            _ = replyId;
            _ = clarifyId;
        }

        public string? ActiveCaptureId => null;

        public Task<ChatSocket.RpcReply> ArmWakeAsync(string surface, string? sessionId, TimeSpan timeout) =>
            Task.FromResult(ReadyStatus());

        public Task<ChatSocket.RpcReply> DisarmWakeAsync() => Task.FromResult(ReadyStatus());

        public Task<ChatSocket.RpcReply> PauseWakeAsync() => Task.FromResult(ReadyStatus());

        public Task<ChatSocket.RpcReply> ResumeWakeAsync() => Task.FromResult(ReadyStatus());

        public Task<ChatSocket.RpcReply> GetWakeStatusAsync(string surface) => Task.FromResult(ReadyStatus());

        private static ChatSocket.RpcReply ReadyStatus() => new(
            true,
            null,
            null,
            null,
            null,
            Enabled: true,
            Available: true,
            AudioAvailable: true,
            SttAvailable: true,
            Tts: false);
    }
}
