namespace Zola.Client.Speech;

// SP1-T1: how an owner release becomes a client signal — SP-D17
public enum OwnerReleaseKind
{
    Natural,
    Handoff,
    Forced,
    Ignore,
}

public static class OwnerRelease
{
    public const string VoiceDownNotice =
        "My voice isn't working right now — I'll answer here in text.";

    public const string ListeningDownState = "Listening is down";

    public const string ListeningDownNotice = "I can't hear you right now. You can still type.";

    public static OwnerReleaseKind Classify(
        string? outcome,
        bool safeToListenSeen,
        bool clarifyPending,
        bool idIsReply)
    {
        if (string.Equals(outcome, "completed", StringComparison.Ordinal))
        {
            // Clarify handoff: the reply finished and the line is still to play.
            if (!safeToListenSeen && clarifyPending && idIsReply)
            {
                return OwnerReleaseKind.Handoff;
            }

            return OwnerReleaseKind.Ignore;
        }

        if (string.Equals(outcome, "partial", StringComparison.Ordinal)
            || string.Equals(outcome, "failed", StringComparison.Ordinal)
            || string.Equals(outcome, "uncertain", StringComparison.Ordinal))
        {
            // Reply cut while a clarify line is pending (incl. silent-reply preempt):
            // hand off — do not Forced-finish the clarify bout.
            if (clarifyPending && idIsReply)
            {
                return OwnerReleaseKind.Handoff;
            }

            return OwnerReleaseKind.Forced;
        }

        return OwnerReleaseKind.Ignore;
    }

    public static bool OpensFollowUp(bool safeToListen, bool idIsReleasing) =>
        safeToListen && idIsReleasing;

    public static bool IsFailureNotice(string? outcome) =>
        string.Equals(outcome, "failed", StringComparison.Ordinal);

    public static bool ClientSpeaks(bool voiceMode, bool wantsSpeech, bool messageStarted) =>
        voiceMode && wantsSpeech && messageStarted;

    public readonly record struct Ending(string Name, string? Outcome, bool SafeToListen, bool ClarifyPending, bool IdIsReply, OwnerReleaseKind Kind);

    public static Ending[] Endings { get; } =
    [
        new("natural", "completed", true, false, true, OwnerReleaseKind.Ignore),
        new("clarify handoff", "completed", false, true, true, OwnerReleaseKind.Handoff),
        new("stop", "partial", false, false, true, OwnerReleaseKind.Forced),
        new("new turn", "partial", false, false, true, OwnerReleaseKind.Forced),
        new("clarify preempt reply", "partial", false, true, true, OwnerReleaseKind.Handoff),
        new("cartesia", "failed", false, false, true, OwnerReleaseKind.Forced),
        new("device", "failed", false, false, true, OwnerReleaseKind.Forced),
        new("drain idle", "failed", false, false, true, OwnerReleaseKind.Forced),
        new("process exit", "uncertain", false, false, true, OwnerReleaseKind.Forced),
        new("pipe loss", "uncertain", false, false, true, OwnerReleaseKind.Forced),
        new("restart", "uncertain", false, false, true, OwnerReleaseKind.Forced),
        new("reconnect", "partial", false, false, true, OwnerReleaseKind.Forced),
    ];
}
