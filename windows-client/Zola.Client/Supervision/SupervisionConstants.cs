namespace Zola.Client.Supervision;

// P9-SUPERVISE: every restart, hung, reconnect, and log limit is a named constant — P9-D02
public static class SupervisionConstants
{
    public const int RestartLimit = 3;
    public const int RestartWindowMinutes = 10;
    public const int RestartBackoffSeconds = 2;
    // Model load can exceed the old 10 s pipe budget; one kill must not cascade into keeps_failing.
    public const int SpeechOwnerPipeConnectAttempts = 300;
    public const int SpeechOwnerPipeConnectTimeoutMs = 200;
    public const int ReconnectAttemptLimit = 5;
    public const int ReconnectSpacingSeconds = 5;
    public const int ReconnectBudgetSeconds = 30;
    public const int HungHealthFailureLimit = 3;
    public const int HungProbeSpacingSeconds = 10;
    public const int ServeStderrMaxBytes = 1_048_576;
    public const int ServeStderrMaxFiles = 3;
    public const int ServeStderrRetentionDays = 14;
    public const int DumpRetentionDays = 14;

    public const string StatusRestarting = "Zola's backend stopped. Restarting…";
    public const string StatusKeepsFailing = "Zola's backend keeps failing. Restart Zola to try again.";
    public const string VoiceOfflineLabel = "Offline";

    // S51F-FIX: neutral system line when a crash drops an open request — S51F-D04
    // S51F-FIX: Brian-approved notice; straight ASCII apostrophe (U+0027) — S51F-D04
    public const string LostTurnNoticeText = "Sorry, your last request didn't go through. Please ask again.";

    public const string ProcServe = "serve";
    public const string ProcWatcher = "watcher";
    public const string ProcPhone = "phone";
    public const string ProcSpeechOwner = "speech-owner";
    public const string EventRestart = "restart";
    public const string EventStale = "stale";
    public const string EventKeepsFailing = "keeps_failing";
    public const string EventStderrAclFailed = "stderr_acl_failed";
    public const string EventTtsRestoreMismatch = "tts_restore_mismatch";
    public const string EventAlreadyRunning = "already_running";
    public const string EventResolveFailed = "resolve_failed";
    public const string EventJobAssigned = "job_assigned";
    public const string EventJobAssignFailed = "job_assign_failed";
    public const string EventStart = "start";
    // SERVE-CLOSE: durable field lines for orphan replace and job bind (also written via SupervisionLog.WriteLine)
    public const string EventServeOrphanReplaced = "serve_orphan_replaced";
    public const string EventServeJobBound = "serve_job_bound";
    public const string EventServeJobUnbound = "serve_job_unbound";
    public const string WatcherOutputFileName = "zola_watcher.out.log";
    public const string PhoneOutputFileName = "zola_phone.out.log";
    public const int WatcherAlreadyRunningExit = 2;
    public const string GapReason = "backend-unreachable";
    public const string FaultHandlerEnv = "PYTHONFAULTHANDLER";
    public const string FaultHandlerValue = "1";

    public static bool StderrShouldRotate(long length) => length >= ServeStderrMaxBytes;

    public static bool RetentionExpired(DateTimeOffset writtenUtc, DateTimeOffset now, int days)
        => writtenUtc <= now.AddDays(-days);
}
