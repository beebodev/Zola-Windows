namespace Zola.Client;

// SERVE-CLOSE: own -p leftovers — same home replace; other home scratch; unreadable fail closed
public enum ServeLeftoverKind
{
    NotThisProfile,
    Replace,
    Scratch,
    Unverified,
}

public static class ServeLeftoverMatcher
{
    public static ServeLeftoverKind Classify(
        string? commandLine,
        string profileName,
        string expectedHome,
        bool homeReadable,
        string? processHermesHome)
    {
        if (ServeProfileMatcher.Classify(commandLine, profileName, out _) != ServeProfileMatch.ThisProfile)
        {
            return ServeLeftoverKind.NotThisProfile;
        }

        if (!homeReadable || string.IsNullOrWhiteSpace(processHermesHome))
        {
            return ServeLeftoverKind.Unverified;
        }

        if (string.IsNullOrWhiteSpace(expectedHome))
        {
            return ServeLeftoverKind.Unverified;
        }

        return ClientPaths.PathsEqual(expectedHome, processHermesHome)
            ? ServeLeftoverKind.Replace
            : ServeLeftoverKind.Scratch;
    }

    public static bool IsOwnLeftover(
        string? commandLine,
        string profileName,
        string expectedHome,
        string? processHermesHome) =>
        Classify(
            commandLine,
            profileName,
            expectedHome,
            homeReadable: !string.IsNullOrWhiteSpace(processHermesHome),
            processHermesHome) == ServeLeftoverKind.Replace;

    public const string UnverifiedFailMessage =
        "Another Hermes serve for this profile is running and couldn't be verified. Close it, then start Zola again.";

    public const string StillAliveFailMessage =
        "A previous Hermes serve for this profile did not exit after replace. Close it, then start Zola again.";

    public static string FormatUnverified(int pid) =>
        "serve_leftover_unverified pid=" + pid.ToString(System.Globalization.CultureInfo.InvariantCulture);

    public static string FormatStillAlive(int pid) =>
        "serve_orphan_still_alive pid=" + pid.ToString(System.Globalization.CultureInfo.InvariantCulture);

    // SERVE-CLOSE H4: WMI scan failed; start still proceeds, but one field line is recorded
    public static string FormatScanFailed(Exception ex) =>
        "serve_scan_failed class=" + ex.GetType().Name;
}
