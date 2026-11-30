using System.Text.Json;

namespace Zola.Client.Speech;

// SP1-T1: capture and wake stay on Hermes. Speech goes to the owner — SP-D17
internal sealed class OwnerSpeechEngine : ISpeechEngine
{
    private readonly HermesSpeechEngine _hermes;
    private readonly SpeechOwnerProcess? _owner;
    private readonly SynchronizationContext? _sync;
    private readonly object _gate = new();
    private string? _replyId;
    private string? _lineId;
    private bool _clarifyPending;
    private bool _safeSeenForReply;
    private bool _boutOpen;
    private bool _audible;
    private DateTimeOffset? _lastStopped;
    private TaskCompletionSource<bool>? _busyWait;

    public OwnerSpeechEngine(ChatSocket chat, SpeechOwnerProcess? owner)
    {
        _hermes = new HermesSpeechEngine(chat);
        _owner = owner;
        _sync = SynchronizationContext.Current;
        _hermes.VoiceStatusChanged += state => VoiceStatusChanged?.Invoke(state);
        _hermes.VoiceTranscriptReceived += (transcript, epoch) => VoiceTranscriptReceived?.Invoke(transcript, epoch);
        _hermes.VoiceInterrupted += () => VoiceInterrupted?.Invoke();
        _hermes.WakeDetected += (phrase, profile, startNew) => WakeDetected?.Invoke(phrase, profile, startNew);
        if (_owner is not null)
        {
            _owner.LineReceived += OnOwnerLine;
            _owner.LatchChanged += OnOwnerLatch;
        }
    }

    public event Action<string>? VoiceStatusChanged;

    public event Action<ChatSocket.VoiceTranscript, long>? VoiceTranscriptReceived;

    public event Action? VoiceInterrupted;

    public event Action<string, string?, bool>? WakeDetected;

    public event Action? PlaybackStarted;

    public event Action<PlaybackFinishReason>? PlaybackFinished;

    public event Action<float>? MouthLevel;

    public bool IsPlaybackMonitorAvailable => _owner?.IsReady == true;

    public bool IsPlaybackAudible => _audible;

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

    public void BeginReply(bool wanted)
    {
        if (!wanted || _owner is null || !_owner.IsReady)
        {
            return;
        }

        var id = Guid.NewGuid().ToString("D");
        lock (_gate)
        {
            _replyId = id;
            _lineId = null;
            _safeSeenForReply = false;
            _boutOpen = true;
        }

        if (!_owner.TrySend("begin_reply", id))
        {
            lock (_gate)
            {
                _replyId = null;
                _boutOpen = false;
            }

            return;
        }

        Raise(() => PlaybackStarted?.Invoke());
    }

    public void TextDelta(string text)
    {
        string? id;
        lock (_gate)
        {
            id = _replyId;
        }

        if (id is null || string.IsNullOrEmpty(text))
        {
            return;
        }

        _owner?.TrySend("text_delta", id, text);
    }

    public void EndTurn(string outcome)
    {
        string? id;
        lock (_gate)
        {
            id = _replyId;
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
        return SpeakLineCoreAsync(text, purpose);
    }

    public Task<ChatSocket.RpcReply> SetVoiceOutputAsync(bool on) => _hermes.SetVoiceOutputAsync(on);

    public Task<ChatSocket.RpcReply> GetVoiceOutputStatusAsync() => _hermes.GetVoiceOutputStatusAsync();

    public Task<ChatSocket.RpcReply> SetSpokenRepliesAsync() => _hermes.SetSpokenRepliesAsync();

    public Task<ChatSocket.RpcReply> StartCaptureAsync(string? sessionId) => _hermes.StartCaptureAsync(sessionId);

    public Task<ChatSocket.RpcReply> StopCaptureAsync(string? sessionId) => _hermes.StopCaptureAsync(sessionId);

    public Task<ChatSocket.RpcReply> ArmWakeAsync(string surface, string? sessionId, TimeSpan timeout) =>
        _hermes.ArmWakeAsync(surface, sessionId, timeout);

    public Task<ChatSocket.RpcReply> DisarmWakeAsync() => _hermes.DisarmWakeAsync();

    public Task<ChatSocket.RpcReply> PauseWakeAsync() => _hermes.PauseWakeAsync();

    public Task<ChatSocket.RpcReply> ResumeWakeAsync() => _hermes.ResumeWakeAsync();

    public Task<ChatSocket.RpcReply> GetWakeStatusAsync(string surface) => _hermes.GetWakeStatusAsync(surface);

    private async Task<ChatSocket.RpcReply> SpeakLineCoreAsync(string text, string purpose)
    {
        if (_owner is null || !_owner.IsReady)
        {
            if (string.Equals(purpose, "clarify", StringComparison.Ordinal))
            {
                lock (_gate)
                {
                    _clarifyPending = false;
                }
            }

            return new ChatSocket.RpcReply(false, "owner_down", null, null, null);
        }

        var id = Guid.NewGuid().ToString("D");
        var wait = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        lock (_gate)
        {
            _busyWait = wait;
            _lineId = id;
            if (string.Equals(purpose, "clarify", StringComparison.Ordinal))
            {
                _clarifyPending = true;
            }
        }

        if (!_owner.TrySend("speak_line", id, text, purpose))
        {
            lock (_gate)
            {
                if (string.Equals(purpose, "clarify", StringComparison.Ordinal))
                {
                    _clarifyPending = false;
                }

                _lineId = null;
            }

            return new ChatSocket.RpcReply(false, "owner_down", null, null, null);
        }

        var finished = await Task.WhenAny(wait.Task, Task.Delay(200)).ConfigureAwait(false);
        if (finished == wait.Task && wait.Task.IsCompletedSuccessfully && !wait.Task.Result)
        {
            lock (_gate)
            {
                if (string.Equals(purpose, "clarify", StringComparison.Ordinal))
                {
                    _clarifyPending = false;
                }

                _lineId = null;
            }

            return new ChatSocket.RpcReply(false, "busy", null, null, null);
        }

        lock (_gate)
        {
            _boutOpen = true;
        }

        Raise(() => PlaybackStarted?.Invoke());
        return new ChatSocket.RpcReply(true, null, null, null, null);
    }

    private void OnOwnerLatch()
    {
        if (_owner is null || _owner.Latch == WatcherProcessLatch.Running)
        {
            return;
        }

        FailOpenBout();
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
                case "speaking_started":
                    _audible = true;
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
                    OnReleased(id, outcome);
                    break;
                case "owner_error":
                    var kind = root.TryGetProperty("kind", out var kindEl) ? kindEl.GetString() : null;
                    if (string.Equals(kind, "busy", StringComparison.Ordinal))
                    {
                        _busyWait?.TrySetResult(false);
                    }

                    break;
            }
        }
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

            _safeSeenForReply = string.Equals(id, _replyId, StringComparison.Ordinal);
            if (string.Equals(id, _lineId, StringComparison.Ordinal))
            {
                _clarifyPending = false;
            }

            _audible = false;
            _boutOpen = false;
            _lastStopped = DateTimeOffset.UtcNow;
            _replyId = null;
            _lineId = null;
        }

        Raise(() => PlaybackFinished?.Invoke(PlaybackFinishReason.Natural));
    }

    private void OnReleased(string? id, string? outcome)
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

            _boutOpen = false;
            _audible = false;
            _clarifyPending = false;
            _replyId = null;
            _lineId = null;
            _lastStopped = DateTimeOffset.UtcNow;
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
