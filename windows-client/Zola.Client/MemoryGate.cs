using System.Text.Json;

namespace Zola.Client;

// P11-T6: a ready file is accepted only for the serve process this client started.
public sealed class MemoryNotReadyException : InvalidOperationException
{
    public const string Sentence = "My memory isn't ready yet, so I can't start a conversation.";

    // P11-T6: a missing interpreter pid is not the same failure as a stale ready file.
    public const string UnidentifiedSentence = "The memory service couldn't be identified.";

    public MemoryNotReadyException()
        : base(Sentence)
    {
    }

    public MemoryNotReadyException(string sentence)
        : base(sentence)
    {
    }
}

public static class MemoryGate
{
    // Checks set these so create, resume, and submit run the real gate without a live socket.
    public static string? ProfileForChecks { get; set; }

    public static int? PidForChecks { get; set; }

    public static bool MarkerPresent(string? profileDirectory)
    {
        if (string.IsNullOrEmpty(profileDirectory))
        {
            return false;
        }

        return File.Exists(Path.Combine(profileDirectory, "zola_memory", "cutover.marker"));
    }

    public static bool? Readiness(string? profileDirectory, int? interpreterPid)
    {
        if (string.IsNullOrEmpty(profileDirectory))
        {
            return null;
        }

        var path = Path.Combine(profileDirectory, "zola_memory", "memory_status.json");
        if (!File.Exists(path))
        {
            return MarkerPresent(profileDirectory) ? false : null;
        }

        try
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(path));
            var root = doc.RootElement;
            var ready = root.TryGetProperty("ready", out var readyNode) && readyNode.ValueKind == JsonValueKind.True;
            var startup = root.TryGetProperty("startup_id", out var idNode) ? idNode.GetString() : "";
            var pid = interpreterPid?.ToString() ?? "";
            return ready && startup == pid && pid.Length > 0;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException)
        {
            return false;
        }
    }

    public static bool Allows(string? profileDirectory, int? interpreterPid)
    {
        // P11-T6: no launcher fallback. A missing interpreter pid cannot match a ready file.
        if (MarkerPresent(profileDirectory) && interpreterPid is null)
        {
            return false;
        }

        var readiness = Readiness(profileDirectory, interpreterPid);
        if (!MarkerPresent(profileDirectory))
        {
            // Absent file: stable and tests keep working. Present file: this process only.
            return readiness is null or true;
        }

        return readiness == true;
    }

    public static string FormatInterpreterUnresolved(int launcherPid)
    {
        return "memory_interpreter_unresolved launcher_pid=" + launcherPid.ToString(System.Globalization.CultureInfo.InvariantCulture);
    }

    public static void ThrowIfBlocked(string? profileDirectory, int? interpreterPid)
    {
        if (MarkerPresent(profileDirectory) && interpreterPid is null)
        {
            throw new MemoryNotReadyException(MemoryNotReadyException.UnidentifiedSentence);
        }

        if (!Allows(profileDirectory, interpreterPid))
        {
            throw new MemoryNotReadyException();
        }
    }

    // P11-T6: the first session waits while discovery's startup writes this interpreter's pid.
    public static TimeSpan WaitBeforeFirstCreate { get; set; } = TimeSpan.FromSeconds(30);

    public static TimeSpan WaitPoll { get; set; } = TimeSpan.FromMilliseconds(500);

    public static bool Starting { get; private set; }

    public static event Action? StartingChanged;

    public static Func<DateTimeOffset>? ClockForChecks { get; set; }

    public static Action<TimeSpan>? AdvanceForChecks { get; set; }

    public static async Task WaitBeforeCreateAsync(string? profileDirectory, int? interpreterPid, CancellationToken cancel)
    {
        if (WaitBeforeFirstCreate <= TimeSpan.Zero)
        {
            return;
        }

        Starting = true;
        StartingChanged?.Invoke();
        try
        {
            var start = Now();
            while (Now() - start < WaitBeforeFirstCreate)
            {
                if (Readiness(profileDirectory, interpreterPid) == true)
                {
                    return;
                }

                if (AdvanceForChecks is not null)
                {
                    AdvanceForChecks(WaitPoll);
                }
                else
                {
                    await Task.Delay(WaitPoll, cancel).ConfigureAwait(false);
                }
            }
        }
        finally
        {
            Starting = false;
            StartingChanged?.Invoke();
        }
    }

    private static DateTimeOffset Now() => ClockForChecks?.Invoke() ?? DateTimeOffset.UtcNow;
}
