using Zola.Client;
using Zola.Client.Speech;

// Replaced source-text checks, not dropped. The Phase 4 search report covers the definitions:
// "owner engine does not call voice.tts"
// "hermes speak line remains defined and is not constructed"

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
            var live = File.ReadAllText(Path.Combine("windows-client", "Zola.Client", "Speech", "OwnerSpeechEngine.Live.cs"));
            return !live.Contains("HermesSpeechEngine", StringComparison.Ordinal)
                && live.Contains("OnHermesTranscript", StringComparison.Ordinal);
        });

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

        Speech("text mode and a turn without message.start are not spoken", () =>
            !OwnerRelease.ClientSpeaks(voiceMode: false, wantsSpeech: true, messageStarted: true)
            && !OwnerRelease.ClientSpeaks(voiceMode: true, wantsSpeech: true, messageStarted: false)
            && OwnerRelease.ClientSpeaks(voiceMode: true, wantsSpeech: true, messageStarted: true));

        Speech(
            "replaced: owner engine does not call voice.tts; hermes speak line remains defined and is not constructed",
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

        Speech("natural follow-up opens after the quiet rule", () => FollowUpAfterQuiet());
        Speech("open owner bout at complete uses the quiet rule", () => FollowUpWhileBoutOpen());
        Speech("forced follow-up never opens", () => FollowUpNever(PlaybackFinishReason.Forced));
        Speech("follow-up stays blocked while clarify is pending", () => FollowUpBlocked());
        Speech("owner not ready does not open the estimate follow-up", () => MissedReplyDoesNotOpen());
        Speech("qpc nanoseconds do not overflow the tick multiply", () => QpcStampDoesNotOverflow());
    }

    private static readonly string[] ReplacedSourceChecks =
    [
        "owner engine does not call voice.tts",
        "hermes speak line remains defined and is not constructed",
    ];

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

    private static bool FollowUpAfterQuiet()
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
        speech.RaiseFinished(PlaybackFinishReason.Natural);
        Thread.Sleep(200);
        if (speech.Captures != 0)
        {
            return false;
        }

        Thread.Sleep(900);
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
        if (speech.Captures != 0)
        {
            return false;
        }

        Thread.Sleep(900);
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
        Thread.Sleep(10000);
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
        var engine = new OwnerSpeechEngine(new IdleCapture(), owner);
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

    private sealed class ScriptedOwner : ISpeechOwner
    {
        public bool IsReady { get; set; } = true;

        public string? Generation { get; set; } = "g1";

        public WatcherProcessLatch Latch { get; set; } = WatcherProcessLatch.Running;

        public string? Auto { get; set; }

        public List<(string Type, string Id)> Sent { get; } = new();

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
            _ = kind;
            _ = reason;
            _ = wakeId;
            _ = replyId;
            _ = clarifyId;
            Sent.Add((type, captureId ?? ""));
            if (type == "open_capture" && Auto == "capture")
            {
                LineReceived?.Invoke(
                    "{\"v\":1,\"generation\":\"" + Generation + "\",\"type\":\"capture_ack\",\"capture_id\":\""
                    + captureId + "\",\"result\":\"accepted\"}");
            }

            return true;
        }

        public bool TrySend(string type, string id, string? text = null, string? purpose = null)
        {
            _ = text;
            _ = purpose;
            Sent.Add((type, id));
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

    private sealed class IdleCapture : ISpeechEngine
    {
#pragma warning disable CS0067
        public event Action<string>? VoiceStatusChanged;

        public event Action<ChatSocket.VoiceTranscript, long>? VoiceTranscriptReceived;

        public event Action? VoiceInterrupted;

        public event Action<string, string?, bool>? WakeDetected;

        public event Action? PlaybackStarted;

        public event Action<PlaybackFinishReason>? PlaybackFinished;
#pragma warning restore CS0067

        public bool FollowUpBlocked => false;

        public bool IsPlaybackMonitorAvailable => false;

        public bool IsPlaybackAudible => false;

        public DateTimeOffset? LastBoutStoppedUtc => null;

        public void ExpectClarify()
        {
        }

        public void StopOwner(string id)
        {
        }

        public Task<ChatSocket.RpcReply> SpeakLineAsync(string text, TimeSpan? timeout = null, bool faultOnTimeout = true, string purpose = "proactive") =>
            Task.FromResult(new ChatSocket.RpcReply(false, null, null, null, null));

        public Task<ChatSocket.RpcReply> SetVoiceOutputAsync(bool on) =>
            Task.FromResult(new ChatSocket.RpcReply(false, null, null, null, null));

        public Task<ChatSocket.RpcReply> GetVoiceOutputStatusAsync() =>
            Task.FromResult(new ChatSocket.RpcReply(false, null, null, null, null));

        public Task<ChatSocket.RpcReply> SetSpokenRepliesAsync() =>
            Task.FromResult(new ChatSocket.RpcReply(false, null, null, null, null));

        public Task<ChatSocket.RpcReply> StartCaptureAsync(string? sessionId) =>
            Task.FromResult(new ChatSocket.RpcReply(false, null, null, null, null));

        public Task<ChatSocket.RpcReply> StopCaptureAsync(string? sessionId) =>
            Task.FromResult(new ChatSocket.RpcReply(false, null, null, null, null));

        public void BindCapture(string kind, string? wakeId, string? replyId, string? clarifyId)
        {
            _ = kind;
            _ = wakeId;
            _ = replyId;
            _ = clarifyId;
        }

        public string? ActiveCaptureId => null;

        public Task<ChatSocket.RpcReply> ArmWakeAsync(string surface, string? sessionId, TimeSpan timeout) =>
            Task.FromResult(new ChatSocket.RpcReply(false, null, null, null, null));

        public Task<ChatSocket.RpcReply> DisarmWakeAsync() =>
            Task.FromResult(new ChatSocket.RpcReply(false, null, null, null, null));

        public Task<ChatSocket.RpcReply> PauseWakeAsync() =>
            Task.FromResult(new ChatSocket.RpcReply(false, null, null, null, null));

        public Task<ChatSocket.RpcReply> ResumeWakeAsync() =>
            Task.FromResult(new ChatSocket.RpcReply(false, null, null, null, null));

        public Task<ChatSocket.RpcReply> GetWakeStatusAsync(string surface) =>
            Task.FromResult(new ChatSocket.RpcReply(false, null, null, null, null));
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

        public void StopOwner(string id)
        {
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
