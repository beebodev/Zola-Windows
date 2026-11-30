using Zola.Client.Speech;

internal sealed partial class CheckRunner
{
    private void RunOwnerSpeechRows()
    {
        foreach (var ending in OwnerRelease.Endings)
        {
            Speech("owner ending " + ending.Name, () =>
            {
                var kind = OwnerRelease.Classify(
                    ending.Outcome,
                    ending.SafeToListen,
                    ending.ClarifyPending,
                    ending.IdIsReply);
                var opens = OwnerRelease.OpensFollowUp(ending.SafeToListen, ending.IdIsReply);
                var failure = OwnerRelease.IsFailureNotice(ending.Outcome);
                var natural = ending.SafeToListen && ending.IdIsReply && ending.Outcome == "completed" && !ending.ClarifyPending;
                return kind == ending.Kind
                    && opens == natural
                    && failure == (ending.Outcome == "failed")
                    && (ending.Kind != OwnerReleaseKind.Handoff || (!opens && !failure));
            });
        }

        Speech("other id safe_to_listen does not open follow-up", () =>
            !OwnerRelease.OpensFollowUp(safeToListen: true, idIsReleasing: false));

        Speech("voice down notice is the one unspoken line", () =>
            OwnerRelease.VoiceDownNotice == "My voice isn't working right now — I'll answer here in text.");

        Speech("owner stopped is no speech", () =>
        {
            var view = VoiceView(WatcherProcessLatch.Stopped, keepsFailing: false);
            return view.State == SystemsCopy.NoSpeech && view.Level == SystemsCopy.Level.Down;
        });

        Speech("owner keeps failing is no speech", () =>
        {
            var view = VoiceView(WatcherProcessLatch.Running, keepsFailing: true);
            return view.State == SystemsCopy.NoSpeech && view.Level == SystemsCopy.Level.Down;
        });

        Speech("owner restarting is restarting", () =>
        {
            var view = VoiceView(WatcherProcessLatch.Restarting, keepsFailing: false);
            return view.State == SystemsCopy.Restarting && view.Level == SystemsCopy.Level.Attention;
        });

        Speech("text mode and a turn without message.start are not spoken", () =>
            !OwnerRelease.ClientSpeaks(voiceMode: false, wantsSpeech: true, messageStarted: true)
            && !OwnerRelease.ClientSpeaks(voiceMode: true, wantsSpeech: true, messageStarted: false)
            && OwnerRelease.ClientSpeaks(voiceMode: true, wantsSpeech: true, messageStarted: true));

        Speech("owner engine does not call voice.tts", () =>
        {
            var source = ReadRepoFile(@"windows-client\Zola.Client\Speech\OwnerSpeechEngine.cs");
            var window = ReadRepoFile(@"windows-client\Zola.Client\MainWindow.xaml.cs");
            return source is not null
                && !source.Contains("voice.tts", StringComparison.Ordinal)
                && window is not null
                && window.Contains("new OwnerSpeechEngine", StringComparison.Ordinal)
                && !window.Contains("new HermesSpeechEngine", StringComparison.Ordinal);
        });

        Speech("hermes speak line remains defined and is not constructed", () =>
        {
            var source = ReadRepoFile(@"windows-client\Zola.Client\Speech\HermesSpeechEngine.cs");
            return source is not null && source.Contains("voice.tts", StringComparison.Ordinal);
        });
    }

    private static SystemsCopy.View VoiceView(WatcherProcessLatch latch, bool keepsFailing)
    {
        var now = DateTimeOffset.Parse("2026-10-16T12:00:00Z");
        return SystemsCopy.Rows(new SystemsFacts(
            true, false, false, WatcherProcessLatch.Running, null, false,
            true, "idle", "2026-10-16T12:00:00Z", now, true, false,
            OwnerLatch: latch,
            OwnerKeepsFailing: keepsFailing))[4];
    }

    private static string? ReadRepoFile(string relative)
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        for (var i = 0; i < 8 && dir is not null; i++, dir = dir.Parent)
        {
            var candidate = Path.Combine(dir.FullName, relative);
            if (File.Exists(candidate))
            {
                return File.ReadAllText(candidate);
            }
        }

        return null;
    }
}
