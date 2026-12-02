namespace Zola.Client.Speech;

internal sealed class HermesSpeechEngine : ISpeechEngine, IDisposable
{
    private const string MethodTts = "voice.tts";
    private const string MethodToggle = "voice.toggle";
    private const string MethodRecord = "voice.record";
    private const string MethodWakeStart = "wake.start";
    private const string MethodWakeStop = "wake.stop";
    private const string MethodWakePause = "wake.pause";
    private const string MethodWakeResume = "wake.resume";
    private const string MethodWakeStatus = "wake.status";
    private const string ParamText = "text";
    private const string ParamAction = "action";
    private const string ParamSessionId = "session_id";
    private const string ParamSurface = "surface";
    private const string ActionOn = "on";
    private const string ActionOff = "off";
    private const string ActionStatus = "status";
    private const string ActionTts = "tts";
    private const string ActionStart = "start";
    private const string ActionStop = "stop";

    private readonly ChatSocket _chat;
    private Func<bool>? _monitorAvailable;
    private Func<bool>? _audible;
    private Func<DateTimeOffset?>? _lastStopped;
    private bool _disposed;

    public HermesSpeechEngine(ChatSocket chat)
    {
        _chat = chat;
        _chat.VoiceStatusChanged += OnVoiceStatusChanged;
        _chat.VoiceTranscriptReceived += OnVoiceTranscriptReceived;
        _chat.VoiceInterrupted += OnVoiceInterrupted;
        _chat.WakeDetected += OnWakeDetected;
    }

    public event Action<string>? VoiceStatusChanged;

    public event Action<ChatSocket.VoiceTranscript, long>? VoiceTranscriptReceived;

    public event Action? VoiceInterrupted;

    public event Action<string, string?, bool>? WakeDetected;

    public event Action? PlaybackStarted;

    public event Action<PlaybackFinishReason>? PlaybackFinished;

    public bool IsPlaybackMonitorAvailable => _monitorAvailable?.Invoke() == true;

    public bool IsPlaybackAudible => _audible?.Invoke() == true;

    public DateTimeOffset? LastBoutStoppedUtc => _lastStopped?.Invoke();

    public void BindPlaybackProbe(Func<bool> monitorAvailable, Func<bool> audible, Func<DateTimeOffset?> lastStopped)
    {
        _monitorAvailable = monitorAvailable;
        _audible = audible;
        _lastStopped = lastStopped;
    }

    public void NotifyPlaybackStarted()
    {
        PlaybackStarted?.Invoke();
    }

    public void NotifyPlaybackFinished(PlaybackFinishReason reason)
    {
        PlaybackFinished?.Invoke(reason);
    }

    public bool FollowUpBlocked => false;

    public void ExpectClarify()
    {
    }

    public string? ActiveLineId => null;

    public void StopOwner(string id)
    {
    }

    public Task<ChatSocket.RpcReply> SpeakLineAsync(
        string text,
        TimeSpan? timeout = null,
        bool faultOnTimeout = true,
        string purpose = "proactive")
    {
        _ = purpose;
        var parameters = new Dictionary<string, string?>
        {
            [ParamText] = text,
        };
        if (timeout is { } span)
        {
            return _chat.InvokeAsync(MethodTts, parameters, span, faultOnTimeout);
        }

        return _chat.InvokeAsync(MethodTts, parameters);
    }

    public Task<ChatSocket.RpcReply> SetVoiceOutputAsync(bool on)
    {
        return _chat.InvokeAsync(MethodToggle, new Dictionary<string, string?>
        {
            [ParamAction] = on ? ActionOn : ActionOff,
        });
    }

    public Task<ChatSocket.RpcReply> GetVoiceOutputStatusAsync()
    {
        return _chat.InvokeAsync(MethodToggle, new Dictionary<string, string?>
        {
            [ParamAction] = ActionStatus,
        });
    }

    public Task<ChatSocket.RpcReply> SetSpokenRepliesAsync()
    {
        return _chat.InvokeAsync(MethodToggle, new Dictionary<string, string?>
        {
            [ParamAction] = ActionTts,
        });
    }

    public Task<ChatSocket.RpcReply> StartCaptureAsync(string? sessionId)
    {
        return _chat.InvokeAsync(MethodRecord, new Dictionary<string, string?>
        {
            [ParamAction] = ActionStart,
            [ParamSessionId] = sessionId,
        });
    }

    public Task<ChatSocket.RpcReply> StopCaptureAsync(string? sessionId)
    {
        return _chat.InvokeAsync(MethodRecord, new Dictionary<string, string?>
        {
            [ParamAction] = ActionStop,
            [ParamSessionId] = sessionId,
        });
    }

    public void BindCapture(string kind, string? wakeId, string? replyId, string? clarifyId)
    {
        _ = kind;
        _ = wakeId;
        _ = replyId;
        _ = clarifyId;
    }

    public string? ActiveCaptureId => null;

    public Task<ChatSocket.RpcReply> ArmWakeAsync(string surface, string? sessionId, TimeSpan timeout)
    {
        return _chat.InvokeAsync(
            MethodWakeStart,
            new Dictionary<string, string?>
            {
                [ParamSurface] = surface,
                [ParamSessionId] = sessionId,
            },
            timeout,
            faultOnTimeout: false);
    }

    public Task<ChatSocket.RpcReply> DisarmWakeAsync()
    {
        return _chat.InvokeAsync(MethodWakeStop, new Dictionary<string, string?>());
    }

    public Task<ChatSocket.RpcReply> PauseWakeAsync()
    {
        return _chat.InvokeAsync(MethodWakePause, new Dictionary<string, string?>());
    }

    public Task<ChatSocket.RpcReply> ResumeWakeAsync()
    {
        return _chat.InvokeAsync(MethodWakeResume, new Dictionary<string, string?>());
    }

    public Task<ChatSocket.RpcReply> GetWakeStatusAsync(string surface)
    {
        return _chat.InvokeAsync(
            MethodWakeStatus,
            new Dictionary<string, string?> { [ParamSurface] = surface });
    }

    public void Dispose()
    {
        if (_disposed)
        {
            return;
        }

        _disposed = true;
        _chat.VoiceStatusChanged -= OnVoiceStatusChanged;
        _chat.VoiceTranscriptReceived -= OnVoiceTranscriptReceived;
        _chat.VoiceInterrupted -= OnVoiceInterrupted;
        _chat.WakeDetected -= OnWakeDetected;
    }

    private void OnVoiceStatusChanged(string state) => VoiceStatusChanged?.Invoke(state);

    private void OnVoiceTranscriptReceived(ChatSocket.VoiceTranscript transcript, long epoch) =>
        VoiceTranscriptReceived?.Invoke(transcript, epoch);

    private void OnVoiceInterrupted() => VoiceInterrupted?.Invoke();

    private void OnWakeDetected(string phrase, string? profile, bool startNewSession) =>
        WakeDetected?.Invoke(phrase, profile, startNewSession);
}
