namespace Zola.Client.Speech;

internal enum PlaybackFinishReason
{
    Natural,
    Forced,
    Estimate,
}

/// <summary>
/// Intent-facing speech/wake seam. Hermes RPC names stay inside the engine implementation.
/// </summary>
internal interface ISpeechEngine
{
    /// <summary>
    /// Speak one line via Hermes. Default timeout matches ChatSocket RPC (45s, fault).
    /// Proactive delivery passes the 2s snapshot timeout with faultOnTimeout true.
    /// </summary>
    Task<ChatSocket.RpcReply> SpeakLineAsync(string text, TimeSpan? timeout = null, bool faultOnTimeout = true);

    Task<ChatSocket.RpcReply> SetVoiceOutputAsync(bool on);

    Task<ChatSocket.RpcReply> GetVoiceOutputStatusAsync();

    Task<ChatSocket.RpcReply> SetSpokenRepliesAsync();

    Task<ChatSocket.RpcReply> StartCaptureAsync(string? sessionId);

    Task<ChatSocket.RpcReply> StopCaptureAsync(string? sessionId);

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

    void BindPlaybackProbe(Func<bool> monitorAvailable, Func<bool> audible, Func<DateTimeOffset?> lastStopped);

    void NotifyPlaybackStarted();

    void NotifyPlaybackFinished(PlaybackFinishReason reason);
}
