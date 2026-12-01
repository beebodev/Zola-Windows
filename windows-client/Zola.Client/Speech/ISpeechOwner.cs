namespace Zola.Client.Speech;

// SP1-T1: the engine talks to the owner through this seam so checks can script lines — SP-D17
internal interface ISpeechOwner
{
    bool IsReady { get; }

    string? Generation { get; }

    WatcherProcessLatch Latch { get; }

    event Action? LatchChanged;

    event Action<string>? LineReceived;

    bool TrySend(string type, string id, string? text = null, string? purpose = null);

    bool TrySendListen(
        string type,
        string? captureId = null,
        string? kind = null,
        string? reason = null,
        string? wakeId = null,
        string? replyId = null,
        string? clarifyId = null);
}
