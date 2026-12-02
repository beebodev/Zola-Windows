namespace Zola.Client.Speech;

internal enum PlaybackFinishReason
{
    Natural,
    Forced,
    Estimate,
}

/// <summary>
/// Intent-facing speech/wake seam. Live implementation is OwnerSpeechEngine (SP-D17).
/// voice.toggle remains the only Hermes voice RPC (hold TTS off).
/// </summary>
internal interface ISpeechEngine
{
    /// <summary>
    /// Speak one line via the speech owner. Default timeout matches ChatSocket RPC (45s, fault).
    /// Proactive delivery passes the 2s snapshot timeout with faultOnTimeout true.
    /// </summary>
    Task<ChatSocket.RpcReply> SpeakLineAsync(
        string text,
        TimeSpan? timeout = null,
        bool faultOnTimeout = true,
        string purpose = "proactive");

    void StopOwner(string id);

    void ExpectClarify();

    /// <summary>Line id of the active/queued speak_line, if any.</summary>
    string? ActiveLineId { get; }

    bool FollowUpBlocked { get; }

    Task<ChatSocket.RpcReply> SetVoiceOutputAsync(bool on);

    Task<ChatSocket.RpcReply> GetVoiceOutputStatusAsync();

    Task<ChatSocket.RpcReply> SetSpokenRepliesAsync();

    Task<ChatSocket.RpcReply> StartCaptureAsync(string? sessionId);

    Task<ChatSocket.RpcReply> StopCaptureAsync(string? sessionId);

    void BindCapture(string kind, string? wakeId, string? replyId, string? clarifyId);

    string? ActiveCaptureId { get; }

    Task<ChatSocket.RpcReply> ArmWakeAsync(string surface, string? sessionId, TimeSpan timeout);

    Task<ChatSocket.RpcReply> DisarmWakeAsync();

    Task<ChatSocket.RpcReply> PauseWakeAsync();

    Task<ChatSocket.RpcReply> ResumeWakeAsync();

    Task<ChatSocket.RpcReply> GetWakeStatusAsync(string surface);

    event Action<string>? VoiceStatusChanged;

    event Action<ChatSocket.VoiceTranscript, long>? VoiceTranscriptReceived;

    event Action? VoiceInterrupted;

    event Action<string, string?, bool>? WakeDetected;

    event Action? PlaybackStarted;

    event Action<PlaybackFinishReason>? PlaybackFinished;

    bool IsPlaybackMonitorAvailable { get; }

    bool IsPlaybackAudible { get; }

    DateTimeOffset? LastBoutStoppedUtc { get; }
}
