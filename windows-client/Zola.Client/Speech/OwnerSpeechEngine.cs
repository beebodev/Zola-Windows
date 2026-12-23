using System.Text.Json;
using Zola.Client.Supervision;

namespace Zola.Client.Speech;

// SP1-T3: one conversational path — owner speaks and listens; HermesSpeechEngine removed — SP-D17
internal sealed partial class OwnerSpeechEngine : ISpeechEngine
{
    internal static readonly TimeSpan DefaultAcceptWait = TimeSpan.FromSeconds(2);
    private const int ClosedCaptureIdBound = 32;

    private readonly ISpeechOwner? _owner;
    private ChatSocket? _chat;
    private readonly SynchronizationContext? _sync;
    private readonly object _gate = new();
    private string? _replyId;
    private string? _lineId;
    private bool _clarifyPending;
    private bool _replyWanted;
    private bool _replyResumePending;
    private int _replyCharsSent;
    private int _resumedCharsSent;
    private bool _resumeLogPending;
    private bool _safeSeenForReply;
    private bool _boutOpen;
    private bool _audible;
    private DateTimeOffset? _lastStopped;
    private TaskCompletionSource<bool>? _decision;
    private string? _decisionId;
    private TaskCompletionSource<string>? _captureAck;
    private string? _captureAckId;
    private string? _activeCaptureId;
    private string? _cancelPendingId;
    private bool _captureAccepted;
    private bool _acceptingQueued;
    private bool _candidateEmitted;
    private string? _bindKind;
    private string? _bindWakeId;
    private string? _bindReplyId;
    private string? _bindClarifyId;
    private string? _lastWakeId;
    private string? _openedById;
    private bool _wakeArmed;
    private bool _wakePaused;
    private string? _linePurpose;
    private string? _seenGeneration;
    private readonly HashSet<string> _closedCaptureIds = new(StringComparer.Ordinal);
    private readonly Queue<string> _closedCaptureIdOrder = new();

    internal OwnerSpeechEngine(ChatSocket chat, ISpeechOwner? owner)
        : this(owner)
    {
        _chat = chat;
        chat.VoiceTranscriptReceived += OnHermesTranscript;
        chat.WakeDetected += OnHermesWake;
        chat.VoiceInterrupted += () => VoiceInterrupted?.Invoke();
    }

    private void OnHermesTranscript(ChatSocket.VoiceTranscript transcript, long epoch)
    {
        _ = transcript;
        NoteHermesDrop("transcript", epoch);
    }

    private void OnHermesWake(string phrase, string? profile, bool startNew)
    {
        _ = phrase;
        _ = profile;
        _ = startNew;
        NoteHermesDrop("wake", _chat?.CurrentConnectionEpoch ?? 0);
    }

    // Checks: owner-only construction (capture/listenOnOwner fallback removed in T3).
    internal OwnerSpeechEngine(ISpeechOwner? owner)
    {
        _owner = owner;
        _sync = SynchronizationContext.Current;
        if (_owner is not null)
        {
            _owner.LineReceived += OnOwnerLine;
            _owner.LatchChanged += OnOwnerLatch;
        }
    }

    // Compat overload for checks that still pass capture:null / listenOnOwner:true — ignored.
    internal OwnerSpeechEngine(ISpeechEngine? capture, ISpeechOwner? owner, bool listenOnOwner = true)
        : this(owner)
    {
        _ = capture;
        _ = listenOnOwner;
    }

    internal int DroppedHermesTranscripts { get; private set; }

    internal void NoteDroppedHermesTranscript() => NoteHermesDrop("transcript", _chat?.CurrentConnectionEpoch ?? 0);

    internal int DroppedHermesWakes { get; private set; }

    public bool IsListeningDown { get; private set; }

    internal bool FollowUpFromReply { get; private set; }

    public event Action? ListeningDownChanged;

    /// <summary>Raised when a new owner generation reports <c>listening_ready</c>.</summary>
    public event Action? ListeningReady;

    internal event Action<string>? OwnerTimeline;

    internal TimeSpan AcceptWait { get; set; } = DefaultAcceptWait;

    internal string? LastOutcome { get; private set; }

    internal long LastFramesSubmitted { get; private set; }

    public event Action<string>? VoiceStatusChanged;

    public event Action<ChatSocket.VoiceTranscript, long>? VoiceTranscriptReceived;

    public event Action? VoiceInterrupted;

    public event Action<string, string?, bool>? WakeDetected;

    public event Action? PlaybackStarted;

    public event Action? AudibleStarted;

    public event Action<PlaybackFinishReason>? PlaybackFinished;

    public event Action<float>? MouthLevel;

    public bool IsPlaybackMonitorAvailable => _owner?.IsReady == true;

    public bool IsPlaybackAudible => _audible;

    public bool IsOwnerBoutOpen
    {
        get
        {
            lock (_gate)
            {
                return _boutOpen;
            }
        }
    }

    public DateTimeOffset? LastBoutStoppedUtc => _lastStopped;

    public bool FollowUpBlocked
    {
        get
        {
            lock (_gate)
            {
                return _clarifyPending;
            }
        }
    }

    public void ExpectClarify()
    {
        lock (_gate)
        {
            _clarifyPending = true;
        }
    }

    public bool BeginReply(bool wanted)
    {
        _replyWanted = wanted;
        if (!wanted)
        {
            return true;
        }

        if (_owner is null || !_owner.IsReady)
        {
            return false;
        }

        var id = Guid.NewGuid().ToString("D");
        var wait = Arm(id);
        var resuming = false;
        lock (_gate)
        {
            resuming = _replyResumePending;
            _replyId = id;
            _lineId = null;
            _safeSeenForReply = false;
            if (resuming)
            {
                _resumedCharsSent = 0;
                _resumeLogPending = true;
            }
            else
            {
                _replyCharsSent = 0;
                _resumedCharsSent = 0;
                _resumeLogPending = false;
            }
        }

        if (!_owner.TrySend("begin_reply", id))
        {
            Forget(id);
            lock (_gate)
            {
                _replyId = null;
                if (resuming)
                {
                    _replyResumePending = false;
                    _resumeLogPending = false;
                }
            }

            return false;
        }

        if (!WaitForDecision(wait, id))
        {
            return false;
        }

        lock (_gate)
        {
            _boutOpen = true;
            if (resuming)
            {
                _replyResumePending = false;
            }
        }

        PlaybackStarted?.Invoke();
        return true;
    }

    public void TextDelta(string text)
    {
        if (string.IsNullOrEmpty(text))
        {
            return;
        }

        string? id;
        bool reopen;
        bool resume;
        lock (_gate)
        {
            id = _replyId;
            resume = _replyResumePending;
            // Deliberate owner-loss resume (K1) and silent-reply clarify preempt reopen (T2):
            // only when a reply is still wanted, no line is playing, and clarify is not holding the mic.
            reopen = id is null
                && _replyWanted
                && !_clarifyPending
                && _lineId is null;
        }

        if (id is null)
        {
            if (!reopen || !BeginReply(true))
            {
                return;
            }

            lock (_gate)
            {
                id = _replyId;
            }

            if (id is null)
            {
                return;
            }
        }

        if (_owner is null || !_owner.TrySend("text_delta", id, text))
        {
            return;
        }

        lock (_gate)
        {
            _replyCharsSent += text.Length;
            // K1b / G-FIX-LOG: accumulate every resumed delta; log total at EndTurn (not first chunk only).
            if (_resumeLogPending || resume)
            {
                _resumedCharsSent += text.Length;
            }
        }
    }

    // SP1-T4: tool.start → speak held pre-tool text for the active voice reply only — SP-D05
    public void FlushOnToolStart() => FlushActiveReply();

    // PRETOOL-SPEAK: commentary joins the active reply; optional flush seals a sentence without added words.
    public void TextInterim(string text, bool needsFlush)
    {
        bool wanted;
        lock (_gate)
        {
            // Text mode never wants a reply; EndTurn / Stop clear wanted so nothing is queued.
            wanted = _replyWanted;
        }

        if (!wanted)
        {
            return;
        }

        if (!string.IsNullOrEmpty(text))
        {
            TextDelta(text);
        }

        if (needsFlush)
        {
            FlushActiveReply();
        }
    }

    private void FlushActiveReply()
    {
        string? id;
        lock (_gate)
        {
            // EndTurn clears _replyWanted; Text mode never sets _replyId.
            id = _replyWanted ? _replyId : null;
        }

        if (id is null || _owner is null)
        {
            return;
        }

        _owner.TrySend("flush", id);
    }

    public void EndTurn(string outcome)
    {
        string? id;
        string? resumeLog = null;
        lock (_gate)
        {
            id = _replyId;
            _replyWanted = false;
            _replyResumePending = false;
            if (_resumeLogPending)
            {
                _resumeLogPending = false;
                if (id is not null)
                {
                    resumeLog = "reply_resumed_after_owner_restart id=" + id
                        + " chars_resumed=" + _resumedCharsSent.ToString();
                }
            }
        }

        if (resumeLog is not null)
        {
            Raise(() => OwnerTimeline?.Invoke(resumeLog));
        }

        if (id is null || _owner is null)
        {
            return;
        }

        if (string.Equals(outcome, "complete", StringComparison.Ordinal))
        {
            _owner.TrySend("reply_complete", id);
            return;
        }

        _owner.TrySend("stop", id);
    }

    public void StopOwner(string id)
    {
        _owner?.TrySend("stop", string.IsNullOrEmpty(id) ? "all" : id);
    }

    public Task<ChatSocket.RpcReply> SpeakLineAsync(
        string text,
        TimeSpan? timeout = null,
        bool faultOnTimeout = true,
        string purpose = "proactive")
    {
        _ = faultOnTimeout;
        return SpeakLineCoreAsync(text, purpose, timeout ?? AcceptWait);
    }

    public Task<ChatSocket.RpcReply> SetVoiceOutputAsync(bool on) =>
        _chat is null
            ? Task.FromResult(new ChatSocket.RpcReply(true, null, null, null, null, Enabled: on))
            : ToggleAsync(on ? "on" : "off");

    public Task<ChatSocket.RpcReply> GetVoiceOutputStatusAsync() =>
        _chat is null
            ? Task.FromResult(new ChatSocket.RpcReply(true, null, null, null, null, Enabled: false, Tts: false))
            : ToggleAsync("status");

    public Task<ChatSocket.RpcReply> SetSpokenRepliesAsync() =>
        _chat is null
            ? Task.FromResult(new ChatSocket.RpcReply(true, null, null, null, null, Tts: false))
            : ToggleAsync("tts");

    public void BindCapture(string kind, string? wakeId, string? replyId, string? clarifyId)
    {
        _bindKind = kind;
        _bindWakeId = wakeId;
        _bindReplyId = replyId;
        _bindClarifyId = clarifyId;
    }

    public string? ActiveCaptureId => _activeCaptureId;

    public string? ActiveLineId
    {
        get
        {
            lock (_gate)
            {
                return _lineId;
            }
        }
    }

    public Task<ChatSocket.RpcReply> StartCaptureAsync(string? sessionId) =>
        StartOwnerCaptureAsync(sessionId);

    public Task<ChatSocket.RpcReply> StopCaptureAsync(string? sessionId)
    {
        _ = sessionId;
        var id = _activeCaptureId;
        if (id is null)
        {
            return Task.FromResult(new ChatSocket.RpcReply(true, null, null, null, null, Stopped: true));
        }

        // Keep the id active until capture_ended so CaptureLifecycle can settle on idle.
        // A pre-close used to drop the ended event and wait for recover_timeout (~30 s).
        lock (_gate)
        {
            _cancelPendingId = id;
        }

        if (_owner is null || !_owner.TrySendListen("cancel_capture", id, reason: "cancel"))
        {
            CloseCapture(id);
            Raise(() => VoiceStatusChanged?.Invoke("idle"));
            return Task.FromResult(new ChatSocket.RpcReply(false, "owner_down", null, null, null));
        }

        return Task.FromResult(new ChatSocket.RpcReply(true, null, null, null, null, Stopped: true));
    }

    public Task<ChatSocket.RpcReply> ArmWakeAsync(string surface, string? sessionId, TimeSpan timeout)
    {
        _ = surface;
        _ = sessionId;
        _ = timeout;
        if (_owner is null || !_owner.TrySendListen("wake_arm"))
        {
            return Task.FromResult(new ChatSocket.RpcReply(false, "owner_down", null, null, null));
        }

        _wakeArmed = true;
        _wakePaused = false;
        return Task.FromResult(new ChatSocket.RpcReply(true, null, null, null, null, Started: true));
    }

    public Task<ChatSocket.RpcReply> DisarmWakeAsync()
    {
        if (_owner is null || !_owner.TrySendListen("wake_disarm"))
        {
            return Task.FromResult(new ChatSocket.RpcReply(false, "owner_down", null, null, null));
        }

        _wakeArmed = false;
        _wakePaused = false;
        return Task.FromResult(new ChatSocket.RpcReply(true, null, null, null, null, Stopped: true));
    }

    public Task<ChatSocket.RpcReply> PauseWakeAsync()
    {
        if (_owner is null || !_owner.TrySendListen("wake_pause"))
        {
            return Task.FromResult(new ChatSocket.RpcReply(false, "owner_down", null, null, null));
        }

        _wakePaused = true;
        return Task.FromResult(new ChatSocket.RpcReply(true, null, null, null, null, Paused: true));
    }

    public Task<ChatSocket.RpcReply> ResumeWakeAsync()
    {
        if (_owner is null || !_owner.TrySendListen("wake_resume"))
        {
            return Task.FromResult(new ChatSocket.RpcReply(false, "owner_down", null, null, null));
        }

        _wakePaused = false;
        return Task.FromResult(new ChatSocket.RpcReply(true, null, null, null, null, Resumed: true));
    }

    public Task<ChatSocket.RpcReply> GetWakeStatusAsync(string surface)
    {
        _ = surface;
        var listening = _wakeArmed && !_wakePaused;
        return Task.FromResult(new ChatSocket.RpcReply(
            true, null, null, null, null, Listening: listening, Available: _owner?.IsReady == true));
    }

    private Task<ChatSocket.RpcReply> ToggleAsync(string action) =>
        _chat!.InvokeAsync("voice.toggle", new Dictionary<string, string?> { ["action"] = action });

    private async Task<ChatSocket.RpcReply> StartOwnerCaptureAsync(string? sessionId)
    {
        if (_owner is null || !_owner.IsReady || IsListeningDown)
        {
            return new ChatSocket.RpcReply(false, "owner_down", null, null, null);
        }

        var id = Guid.NewGuid().ToString("D");
        var kind = string.IsNullOrEmpty(_bindKind) ? "Manual" : _bindKind;
        var wakeId = _bindWakeId ?? (kind == "Wake" ? _lastWakeId : null);
        string? replyId = null;
        if (kind is "FollowUp" or "Clarify")
        {
            replyId = _bindReplyId ?? _openedById;
        }
        var wait = new TaskCompletionSource<string>(TaskCreationOptions.RunContinuationsAsynchronously);
        lock (_gate)
        {
            _captureAck = wait;
            _captureAckId = id;
            _activeCaptureId = id;
            _captureAccepted = false;
            _candidateEmitted = false;
        }

        if (!_owner.TrySendListen("open_capture", id, kind, wakeId: wakeId, replyId: replyId, clarifyId: _bindClarifyId))
        {
            return new ChatSocket.RpcReply(false, "owner_down", null, null, null);
        }

        var finished = await Task.WhenAny(wait.Task, Task.Delay(AcceptWait)).ConfigureAwait(false);
        if (finished != wait.Task)
        {
            CloseCapture(id);
            _owner.TrySendListen("cancel_capture", id, reason: "accept_timeout");
            return new ChatSocket.RpcReply(false, "accept_timeout", null, null, null);
        }

        var result = wait.Task.Result;
        if (result == "accepted")
        {
            lock (_gate)
            {
                _captureAccepted = true;
            }

            return new ChatSocket.RpcReply(true, null, null, sessionId, null);
        }

        if (result == "busy")
        {
            return new ChatSocket.RpcReply(true, null, "busy", sessionId, null);
        }

        return new ChatSocket.RpcReply(false, "refused", null, sessionId, null);
    }

    private async Task<ChatSocket.RpcReply> SpeakLineCoreAsync(string text, string purpose, TimeSpan timeout)
    {
        if (_owner is null || !_owner.IsReady)
        {
            ClearClarify(purpose);
            return new ChatSocket.RpcReply(false, "owner_down", null, null, null);
        }

        var id = Guid.NewGuid().ToString("D");
        var wait = Arm(id);
        lock (_gate)
        {
            _lineId = id;
            _linePurpose = purpose;
            if (string.Equals(purpose, "clarify", StringComparison.Ordinal))
            {
                _clarifyPending = true;
            }
        }

        if (!_owner.TrySend("speak_line", id, text, purpose))
        {
            Forget(id);
            ClearClarify(purpose);
            ClearLine(id);
            return new ChatSocket.RpcReply(false, "owner_down", null, null, null);
        }

        var finished = await Task.WhenAny(wait.Task, Task.Delay(timeout)).ConfigureAwait(false);
        if (finished != wait.Task || !wait.Task.IsCompletedSuccessfully)
        {
            FailClosed(id, purpose);
            return new ChatSocket.RpcReply(false, "accept_timeout", null, null, null);
        }

        if (!wait.Task.Result)
        {
            ClearClarify(purpose);
            ClearLine(id);
            return new ChatSocket.RpcReply(false, "busy", null, null, null);
        }

        lock (_gate)
        {
            _boutOpen = true;
        }

        PlaybackStarted?.Invoke();
        return new ChatSocket.RpcReply(true, null, "speaking", null, null);
    }

    private TaskCompletionSource<bool> Arm(string id)
    {
        var wait = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        lock (_gate)
        {
            _decision = wait;
            _decisionId = id;
        }

        return wait;
    }

    private void Forget(string id)
    {
        lock (_gate)
        {
            if (string.Equals(_decisionId, id, StringComparison.Ordinal))
            {
                _decision = null;
                _decisionId = null;
            }
        }
    }

    private bool WaitForDecision(TaskCompletionSource<bool> wait, string id)
    {
        if (!wait.Task.Wait(AcceptWait) || !wait.Task.IsCompletedSuccessfully)
        {
            FailClosed(id, purpose: null);
            return false;
        }

        if (wait.Task.Result)
        {
            return true;
        }

        lock (_gate)
        {
            if (string.Equals(_replyId, id, StringComparison.Ordinal))
            {
                _replyId = null;
            }
        }

        return false;
    }

    private void FailClosed(string id, string? purpose)
    {
        Forget(id);
        SupervisionLog.WriteLine(
            "supervisor proc=" + SupervisionConstants.ProcSpeechOwner + " event=accept_timeout id=" + id);
        _owner?.TrySend("stop", id);
        if (purpose is not null)
        {
            ClearClarify(purpose);
        }

        lock (_gate)
        {
            if (string.Equals(_replyId, id, StringComparison.Ordinal))
            {
                _replyId = null;
            }

            if (string.Equals(_lineId, id, StringComparison.Ordinal))
            {
                _lineId = null;
            }

            _boutOpen = false;
        }
    }

    private void ClearClarify(string purpose)
    {
        if (!string.Equals(purpose, "clarify", StringComparison.Ordinal))
        {
            return;
        }

        lock (_gate)
        {
            _clarifyPending = false;
        }
    }

    private void ClearLine(string id)
    {
        lock (_gate)
        {
            if (string.Equals(_lineId, id, StringComparison.Ordinal))
            {
                _lineId = null;
            }
        }
    }

    private void OnOwnerLatch()
    {
        if (_owner is null || _owner.Latch == WatcherProcessLatch.Running)
        {
            return;
        }

        FailOpenBout();
        LoseCapture();
    }

    private void OnOwnerLine(string json)
    {
        JsonDocument doc;
        try
        {
            doc = JsonDocument.Parse(json);
        }
        catch (JsonException)
        {
            return;
        }

        using (doc)
        {
            var root = doc.RootElement;
            var generation = root.TryGetProperty("generation", out var genEl) ? genEl.GetString() : null;
            // Old-generation capture lines are dropped here, before any capture handler.
            if (!string.Equals(generation, _owner?.Generation, StringComparison.Ordinal))
            {
                return;
            }

            var type = root.TryGetProperty("type", out var typeEl) ? typeEl.GetString() : null;
            var id = root.TryGetProperty("id", out var idEl) && idEl.ValueKind == JsonValueKind.String
                ? idEl.GetString()
                : null;
            switch (type)
            {
                case "accepted":
                    CompleteDecision(id, true);
                    break;
                case "speaking_started":
                    _audible = true;
                    Raise(() => AudibleStarted?.Invoke());
                    break;
                case "mouth":
                    if (root.TryGetProperty("level", out var levelEl) && levelEl.TryGetDouble(out var level))
                    {
                        Raise(() => MouthLevel?.Invoke((float)level));
                    }

                    break;
                case "safe_to_listen":
                    OnSafeToListen(id);
                    break;
                case "released":
                    var outcome = root.TryGetProperty("outcome", out var outcomeEl) ? outcomeEl.GetString() : null;
                    long frames = 0;
                    if (root.TryGetProperty("frames_submitted", out var framesEl) && framesEl.TryGetInt64(out var parsed))
                    {
                        frames = parsed;
                    }

                    OnReleased(id, outcome, frames);
                    break;
                case "owner_error":
                    CompleteDecision(id, false);
                    break;
                case "capture_ack":
                    CompleteCaptureAck(Field(root, "capture_id") ?? id, Field(root, "result"));
                    break;
                case "capture_accepting":
                    OnCaptureAccepting(Field(root, "capture_id") ?? id);
                    break;
                case "capture_candidate":
                    OnCaptureCandidate(Field(root, "capture_id") ?? id, Field(root, "text"));
                    break;
                case "capture_ended":
                case "capture_failed":
                    OnCaptureClosed(Field(root, "capture_id") ?? id);
                    break;
                case "wake_detected":
                    OnWake(Field(root, "wake_id") ?? id);
                    break;
                case "listening_down":
                    NoteListeningDown();
                    break;
                case "noise_dropped":
                    OnNoiseDropped(root);
                    break;
                case "owner_ready":
                    OnOwnerReady(generation, root);
                    break;
            }
        }
    }

    private void OnNoiseDropped(JsonElement root)
    {
        var capture = Field(root, "capture_id") ?? "";
        var dur = root.TryGetProperty("dur", out var durEl) && durEl.TryGetInt32(out var durMs) ? durMs : 0;
        var peak = root.TryGetProperty("peak", out var peakEl) && peakEl.TryGetDouble(out var peakVal)
            ? peakVal
            : 0.0;
        var tokens = root.TryGetProperty("tokens", out var tokensEl) && tokensEl.TryGetInt32(out var tokenCount)
            ? tokenCount
            : 0;
        Raise(() => OwnerTimeline?.Invoke(
            "noise_dropped dur=" + dur
            + " peak=" + peak.ToString("0.####", System.Globalization.CultureInfo.InvariantCulture)
            + " tokens=" + tokens
            + " capture=" + capture));
    }

    private void CompleteDecision(string? id, bool accepted)
    {
        TaskCompletionSource<bool>? wait;
        lock (_gate)
        {
            if (!string.Equals(id, _decisionId, StringComparison.Ordinal))
            {
                return;
            }

            wait = _decision;
            _decision = null;
            _decisionId = null;
        }

        wait?.TrySetResult(accepted);
    }

    private static string? Field(JsonElement root, string name) =>
        root.TryGetProperty(name, out var el) && el.ValueKind == JsonValueKind.String ? el.GetString() : null;

    private void CompleteCaptureAck(string? id, string? result)
    {
        TaskCompletionSource<string>? wait;
        var accepted = string.Equals(result, "accepted", StringComparison.Ordinal);
        lock (_gate)
        {
            if (id is not null && _closedCaptureIds.Contains(id))
            {
                return;
            }

            if (!string.Equals(id, _captureAckId, StringComparison.Ordinal))
            {
                return;
            }

            wait = _captureAck;
            _captureAck = null;
            _captureAccepted = accepted;
        }

        wait?.TrySetResult(result ?? "refused");
        if (accepted)
        {
            RaiseQueuedAccepting();
        }
    }

    private void OnCaptureAccepting(string? id)
    {
        lock (_gate)
        {
            if (!string.Equals(id, _activeCaptureId, StringComparison.Ordinal))
            {
                return;
            }

            if (!_captureAccepted)
            {
                _acceptingQueued = true;
                return;
            }
        }

        Raise(() => VoiceStatusChanged?.Invoke("listening"));
    }

    private void RaiseQueuedAccepting()
    {
        var raise = false;
        lock (_gate)
        {
            raise = _acceptingQueued;
            _acceptingQueued = false;
        }

        if (raise)
        {
            Raise(() => VoiceStatusChanged?.Invoke("listening"));
        }
    }

    private void OnCaptureCandidate(string? id, string? text)
    {
        lock (_gate)
        {
            if (id is not null && _closedCaptureIds.Contains(id))
            {
                return;
            }

            if (id is not null && string.Equals(id, _cancelPendingId, StringComparison.Ordinal))
            {
                return;
            }

            if (!string.Equals(id, _activeCaptureId, StringComparison.Ordinal) || _candidateEmitted || !_captureAccepted)
            {
                return;
            }

            _candidateEmitted = true;
        }

        var epoch = _chat?.CurrentConnectionEpoch ?? 0;
        Raise(() => VoiceTranscriptReceived?.Invoke(new ChatSocket.VoiceTranscript(text ?? "", false, false, false), epoch));
    }

    private void OnCaptureClosed(string? id)
    {
        lock (_gate)
        {
            var active = string.Equals(id, _activeCaptureId, StringComparison.Ordinal);
            var cancelling = string.Equals(id, _cancelPendingId, StringComparison.Ordinal);
            if (!active && !cancelling)
            {
                return;
            }

            if (cancelling && id is not null)
            {
                RememberClosedCaptureId(id);
            }

            if (active)
            {
                _activeCaptureId = null;
            }

            if (cancelling)
            {
                _cancelPendingId = null;
            }

            _captureAccepted = false;
            _candidateEmitted = false;
            _acceptingQueued = false;
        }

        Raise(() => VoiceStatusChanged?.Invoke("idle"));
    }

    private void OnWake(string? wakeId)
    {
        _lastWakeId = wakeId;
        _wakePaused = true;
        Raise(() => WakeDetected?.Invoke("", null, false));
    }

    private void NoteListeningDown()
    {
        if (IsListeningDown)
        {
            return;
        }

        IsListeningDown = true;
        Raise(() => ListeningDownChanged?.Invoke());
    }

    private void NoteListeningReady()
    {
        if (!IsListeningDown)
        {
            return;
        }

        IsListeningDown = false;
        Raise(() => ListeningDownChanged?.Invoke());
    }

    private void OnOwnerReady(string? generation, JsonElement root)
    {
        var ready = root.TryGetProperty("listening_ready", out var readyEl)
            && readyEl.ValueKind == JsonValueKind.True;
        var changed = !string.Equals(generation, _seenGeneration, StringComparison.Ordinal);
        _seenGeneration = generation;
        if (changed)
        {
            LoseCapture();
            // G-STALE: generation gate is authority; closed-id set is an extra guard — clear on restart.
            ClearClosedCaptureIds();
        }

        if (ready)
        {
            NoteListeningReady();
            if (changed)
            {
                // VoiceController re-arms from the gate. Without this, a new generation stayed unarmed.
                Raise(() => ListeningReady?.Invoke());
            }
        }
        else
        {
            NoteListeningDown();
        }
    }

    private void RememberClosedCaptureId(string id)
    {
        if (!_closedCaptureIds.Add(id))
        {
            return;
        }

        _closedCaptureIdOrder.Enqueue(id);
        while (_closedCaptureIdOrder.Count > ClosedCaptureIdBound)
        {
            var old = _closedCaptureIdOrder.Dequeue();
            _closedCaptureIds.Remove(old);
        }
    }

    private void ClearClosedCaptureIds()
    {
        lock (_gate)
        {
            _closedCaptureIds.Clear();
            _closedCaptureIdOrder.Clear();
        }
    }

    private void CloseCapture(string id)
    {
        TaskCompletionSource<string>? wait;
        lock (_gate)
        {
            RememberClosedCaptureId(id);
            if (string.Equals(_captureAckId, id, StringComparison.Ordinal))
            {
                wait = _captureAck;
                _captureAck = null;
                _captureAckId = null;
            }
            else
            {
                wait = null;
            }

            if (string.Equals(_activeCaptureId, id, StringComparison.Ordinal))
            {
                _activeCaptureId = null;
                _captureAccepted = false;
                _candidateEmitted = false;
                _acceptingQueued = false;
            }

            if (string.Equals(_cancelPendingId, id, StringComparison.Ordinal))
            {
                _cancelPendingId = null;
            }
        }

        wait?.TrySetResult("refused");
    }

    private void LoseCapture()
    {
        TaskCompletionSource<string>? wait;
        var raiseIdle = false;
        lock (_gate)
        {
            raiseIdle = _activeCaptureId is not null || _captureAck is not null || _acceptingQueued || _captureAccepted || _cancelPendingId is not null;
            if (_activeCaptureId is not null)
            {
                RememberClosedCaptureId(_activeCaptureId);
            }

            if (_cancelPendingId is not null)
            {
                RememberClosedCaptureId(_cancelPendingId);
            }

            _activeCaptureId = null;
            _cancelPendingId = null;
            _captureAccepted = false;
            _candidateEmitted = false;
            _acceptingQueued = false;
            wait = _captureAck;
            if (_captureAckId is not null)
            {
                RememberClosedCaptureId(_captureAckId);
            }

            _captureAck = null;
            _captureAckId = null;
        }

        wait?.TrySetResult("refused");
        if (raiseIdle)
        {
            // idle is what CaptureLifecycle.ApplyIdle turns into Settled with nothing admitted.
            Raise(() => VoiceStatusChanged?.Invoke("idle"));
        }
    }

    internal void NoteHermesDrop(string kind, long epoch)
    {
        var count = kind == "wake" ? ++DroppedHermesWakes : ++DroppedHermesTranscripts;
        var line = kind == "wake"
            ? $"hermes_wake_dropped count={count} epoch={epoch}"
            : $"hermes_transcript_dropped count={count} epoch={epoch}";
        Raise(() => OwnerTimeline?.Invoke(line));
    }

    private void OnSafeToListen(string? id)
    {
        bool opens;
        lock (_gate)
        {
            opens = OwnerRelease.OpensFollowUp(true, IsReleasingId(id));
            if (!opens)
            {
                return;
            }

            var proactive = string.Equals(_linePurpose, "proactive", StringComparison.Ordinal)
                && string.Equals(id, _lineId, StringComparison.Ordinal);
            _safeSeenForReply = string.Equals(id, _replyId, StringComparison.Ordinal);
            FollowUpFromReply = !proactive && string.Equals(id, _replyId, StringComparison.Ordinal);
            if (FollowUpFromReply || (!proactive && string.Equals(id, _lineId, StringComparison.Ordinal)))
            {
                _openedById = id;
            }
            if (string.Equals(id, _lineId, StringComparison.Ordinal))
            {
                _clarifyPending = false;
            }

            _audible = false;
            _boutOpen = false;
            _lastStopped = DateTimeOffset.UtcNow;
            _replyId = null;
            _lineId = null;
            LastOutcome = "completed";
        }

        Raise(() => PlaybackFinished?.Invoke(PlaybackFinishReason.Natural));
    }

    private void OnReleased(string? id, string? outcome, long frames)
    {
        bool clarifyPending;
        bool idIsReply;
        bool safeSeen;
        lock (_gate)
        {
            clarifyPending = _clarifyPending;
            idIsReply = string.Equals(id, _replyId, StringComparison.Ordinal);
            safeSeen = _safeSeenForReply && idIsReply;
        }

        var kind = OwnerRelease.Classify(outcome, safeSeen, clarifyPending, idIsReply);
        if (kind == OwnerReleaseKind.Handoff)
        {
            lock (_gate)
            {
                _replyId = null;
                _audible = false;
            }

            return;
        }

        if (kind != OwnerReleaseKind.Forced)
        {
            return;
        }

        lock (_gate)
        {
            if (!_boutOpen && _replyId is null && _lineId is null)
            {
                return;
            }

            _boutOpen = false;
            _audible = false;
            _clarifyPending = false;
            _replyId = null;
            _lineId = null;
            _lastStopped = DateTimeOffset.UtcNow;
            LastOutcome = outcome;
            LastFramesSubmitted = frames;
        }

        Raise(() => PlaybackFinished?.Invoke(PlaybackFinishReason.Forced));
    }

    private void FailOpenBout()
    {
        lock (_gate)
        {
            if (!_boutOpen && _replyId is null && _lineId is null)
            {
                return;
            }

            // K1: a still-wanted reply may resume remaining TextDelta on the next owner generation.
            // speak_line / clarify lines do not resume; clarify pending stays so the card holds.
            var replyInFlight = _replyWanted && _replyId is not null;
            _boutOpen = false;
            _audible = false;
            _replyId = null;
            _lineId = null;
            _linePurpose = null;
            if (replyInFlight)
            {
                _replyResumePending = true;
            }

            _lastStopped = DateTimeOffset.UtcNow;
            LastOutcome = "uncertain";
        }

        Raise(() => PlaybackFinished?.Invoke(PlaybackFinishReason.Forced));
    }

    private bool IsReleasingId(string? id)
    {
        if (string.IsNullOrEmpty(id))
        {
            return false;
        }

        if (_clarifyPending)
        {
            return string.Equals(id, _lineId, StringComparison.Ordinal);
        }

        return string.Equals(id, _replyId, StringComparison.Ordinal)
            || string.Equals(id, _lineId, StringComparison.Ordinal);
    }

    private void Raise(Action action)
    {
        if (_sync is null)
        {
            action();
            return;
        }

        _sync.Post(_ => action(), null);
    }
}
