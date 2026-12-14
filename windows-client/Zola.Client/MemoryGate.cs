using System.Text.Json;

namespace Zola.Client;

// P11-T6: a ready file is accepted only for the serve process this client started.
public static class MemoryGate
{
    public static bool? Readiness(string? profileDirectory, int? serveProcessId)
    {
        if (string.IsNullOrEmpty(profileDirectory))
        {
            return null;
        }

        var path = Path.Combine(profileDirectory, "zola_memory", "memory_status.json");
        if (!File.Exists(path))
        {
            return null;
        }

        try
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(path));
            var root = doc.RootElement;
            var ready = root.TryGetProperty("ready", out var readyNode) && readyNode.ValueKind == JsonValueKind.True;
            var startup = root.TryGetProperty("startup_id", out var idNode) ? idNode.GetString() : "";
            var pid = serveProcessId?.ToString() ?? "";
            return ready && startup == pid && pid.Length > 0;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException)
        {
            return false;
        }
    }

    public static bool Allows(string? profileDirectory, int? serveProcessId)
    {
        // Absent file: stable and tests keep working. Present file: this process only.
        return Readiness(profileDirectory, serveProcessId) is null or true;
    }
}
