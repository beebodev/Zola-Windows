using System.Diagnostics;
using System.Globalization;
using System.Management;
using System.Net.Http;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using Zola.Client.Supervision;

namespace Zola.Client;

// P1-CLIENT: spawn hermes serve on the zola profile and gate /api/ws on GET /api/health — P1-D01
// SERVE-CLOSE: never attach; replace own-profile+home leftovers; kill-on-close job covers launcher+child
public sealed partial class HermesProcessManager : IDisposable
{
    private const int ReadyTimeoutMs = 90_000;
    private const int HealthTimeoutMs = 45_000;
    private const int HealthPollMs = 500;

    private readonly object _gate = new();
    private readonly HttpClient _http = new() { Timeout = TimeSpan.FromSeconds(5) };
    private readonly ClientPaths _paths;
    private readonly ServeStderrLog _stderr;
    private Process? _child;
    private SafeHandle? _serveJob;
    private bool _shutdown;
    private long _ignoreExitGeneration = -1;

    // P9-SUPERVISE: one policy and one pair of counters for this client process — P9-D02
    public ServeGenerations Generations { get; } = new();

    public RestartPolicy Policy { get; } = new();

    public event Action<long>? UnexpectedExit;

    public bool IsShutdown => _shutdown;

    // P10-INTAKE: the client mints this once and serve restarts keep it — P10-D12
    public string PhoneLaunchSecret { get; set; } = "";

    public HermesProcessManager(ClientPaths paths)
    {
        // PROC1-DEV: profile directory and name come from the one path plan — PROC1-D4
        _paths = paths;
        _stderr = new ServeStderrLog(paths.ServeStderrDirectory, "serve-stderr.log");
        ProfileDirectory = paths.ProfileDirectory;
        StatusText = "Starting the Zola backend…";
        DetailText = ProfileDirectory;
    }

    public string ProfileDirectory { get; }

    public string StatusText { get; private set; }

    public string DetailText { get; private set; }

    public bool HealthPassed { get; private set; }

    public bool OwnsProcess { get; private set; }

    // PROC1-ID: set when Shutdown's WaitForExit(5000) leaves the serve child alive — PROC1-D7
    public bool LastShutdownChildAlive { get; private set; }

    // SERVE-CLOSE: pid logged on release_after_wait when the tree kill wait expires
    public int? LastShutdownPid { get; private set; }

    // SERVE-CLOSE H3: KillGenerationForRestart left a stubborn serve; restart must not spawn
    public bool LastRestartBlockedByOrphan { get; private set; }

    private bool _serveScanFailedLogged;

    // P3-LIFE: launched/attached serve identity for TTS playback ownership — P3-D14 / S17
    public int? ServeProcessId { get; private set; }

    // P11-T6: the interpreter that writes memory_status. Not the launcher, and never a fallback to it.
    public int? ServeInterpreterPid { get; private set; }

    private bool _interpreterUnresolvedLogged;

    public int? Port { get; private set; }

    public string? SessionToken { get; private set; }

    public bool WebSocketPermitted => HealthPassed && !string.IsNullOrEmpty(SessionToken) && Port is > 0;

    public async Task<bool> CheckHealthAsync(CancellationToken cancellationToken)
    {
        // P1-CLIENT: chat watches GET /api/health so a dead serve becomes "backend unreachable" — P1-D01
        if (Port is not int port || port <= 0)
        {
            return false;
        }

        var probe = await ProbeHealthAsync(BaseUrl(port), cancellationToken).ConfigureAwait(false);
        return probe.Ok;
    }

    public event EventHandler? StateChanged;

    public async Task<bool> StartAsync(bool replace = false)
    {
        if (_shutdown)
        {
            return false;
        }

        try
        {
            LastRestartBlockedByOrphan = false;
            _serveScanFailedLogged = false;
            if (replace)
            {
                // P9-SUPERVISE / SERVE-CLOSE H3: tree-kill; stubborn leftover → fail closed, no spawn
                if (!KillGenerationForRestart())
                {
                    Fail(ServeLeftoverMatcher.StillAliveFailMessage);
                    return false;
                }
            }

            // P1-CLIENT: empty profile dir lets -p zola resolve; Hermes seeds files, this client does not write SOUL.md — P1-D01
            Directory.CreateDirectory(ProfileDirectory);
            if (!HermesLaunchResolver.TryResolve(out var pythonPath, out var hermesRoot, out var error))
            {
                Fail(error);
                return false;
            }

            if (!replace)
            {
                // SERVE-CLOSE D1(A)/H1/H2: replace same-home leftovers; unverified or still-alive → fail closed
                if (!TryReplaceOwnLeftovers(out var leftoverFail))
                {
                    Fail(leftoverFail);
                    return false;
                }
            }

            return await SpawnAsync(pythonPath, hermesRoot).ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            // P1-CLIENT: surface startup failure instead of hanging on a missing backend — P1-D01
            Fail(ex.Message);
            return false;
        }
    }

    public void Shutdown()
    {
        // P9-SUPERVISE: app close is deliberate, so the exit must not count or restart — P9-D02
        Policy.NoteDeliberateStop();
        Volatile.Write(ref _ignoreExitGeneration, Generations.ProcessGeneration);
        Process? child;
        var owns = false;
        lock (_gate)
        {
            // P1-CLIENT: a second close must not kill a backend this window did not spawn — P1-D01
            if (_shutdown)
            {
                return;
            }

            _shutdown = true;
            child = _child;
            owns = OwnsProcess;
            _child = null;
            ServeProcessId = null;
            ServeInterpreterPid = null;
            _interpreterUnresolvedLogged = false;
        }

        if (!owns || child is null)
        {
            // SERVE-CLOSE: still drop the job handle so any assigned leftovers die with the client
            DisposeServeJob();
            return;
        }

        var shutdownPid = 0;
        try
        {
            shutdownPid = child.Id;
        }
        catch (InvalidOperationException)
        {
        }

        try
        {
            // P1-CLIENT: tree-kill only the serve process this client spawned; WaitForExit(5000) — P1-D01
            if (!child.HasExited)
            {
                child.Kill(entireProcessTree: true);
                child.WaitForExit(5_000);
            }

            // PROC1-ID: still-alive after bounded wait — caller may log before releasing session lock — PROC1-D7
            if (!child.HasExited)
            {
                LastShutdownChildAlive = true;
                LastShutdownPid = shutdownPid > 0 ? shutdownPid : null;
            }
        }
        catch (InvalidOperationException)
        {
            // P1-CLIENT: the child already exited between the check and the kill — P1-D01
        }
        catch (System.ComponentModel.Win32Exception)
        {
            // P1-CLIENT: the pid was already gone when the tree kill ran — P1-D01
        }
        finally
        {
            // SERVE-CLOSE: after the deliberate wait, close the job (crash path still kills via handle close)
            DisposeServeJob();
            child.Dispose();
        }
    }

    public void Dispose()
    {
        // P1-CLIENT: window close and dispose share one shutdown path — P1-D01
        Shutdown();
        _http.Dispose();
    }

    private async Task<bool> SpawnAsync(string pythonPath, string hermesRoot)
    {
        // P9-SUPERVISE: process generation bumps on every spawn, before the child is published — P9-D02
        var generation = Generations.BumpProcessGeneration();
        Volatile.Write(ref _ignoreExitGeneration, generation);
        // P1-CLIENT: parent mints the token; Hermes reads HERMES_DASHBOARD_SESSION_TOKEN and does not print it — P1-D01
        var spawnToken = DashboardSessionToken.Mint();
        var start = new ProcessStartInfo
        {
            FileName = pythonPath,
            WorkingDirectory = hermesRoot,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        start.ArgumentList.Add("-m");
        start.ArgumentList.Add("hermes_cli.main");
        start.ArgumentList.Add("-p");
        start.ArgumentList.Add(_paths.ProfileName);
        start.ArgumentList.Add("serve");
        start.ArgumentList.Add("--isolated");
        start.ArgumentList.Add("--host");
        start.ArgumentList.Add(ZolaServeCommand.BindHost);
        // P1-CLIENT: port 0 lets the ready sentinel name a free port when 9119 is already taken — P1-D01
        start.ArgumentList.Add("--port");
        start.ArgumentList.Add("0");
        start.Environment["HERMES_HOME"] = ProfileDirectory;
        start.Environment["HERMES_DASHBOARD_SESSION_TOKEN"] = spawnToken;
        start.Environment["PYTHONUNBUFFERED"] = "1";
        // PROC1-DEV: stable leaves the key path unset, so it stays today's file — PROC1-D5
        if (_paths.IsDev)
        {
            start.Environment[ClientPaths.DeepgramEnvVar] = _paths.DeepgramKeyPath;
        }

        if (!string.IsNullOrEmpty(PhoneLaunchSecret))
        {
            start.Environment[PythonStart.SecretEnv] = PhoneLaunchSecret;
        }
        // S51F-FIX: same faulthandler helper as watcher/phone — S51F-D06
        PythonStart.ApplyFaultHandler(start);
        PrependPythonPath(start, hermesRoot);
        start.Environment.Remove("HERMES_DESKTOP");
        start.Environment.Remove("HERMES_WEB_DIST");
        start.Environment.Remove("HERMES_SERVE_HEADLESS");

        var child = new Process { StartInfo = start, EnableRaisingEvents = true };
        var ready = new TaskCompletionSource<int>(TaskCreationOptions.RunContinuationsAsynchronously);
        var blocked = new TaskCompletionSource<string>(TaskCreationOptions.RunContinuationsAsynchronously);
        var output = new StringBuilder();

        void OnLine(string? line, bool fromError)
        {
            if (fromError)
            {
                // P9-SUPERVISE: keep draining stderr into the rotating log so the pipe cannot block serve — P9-D02
                _stderr.WriteLine(line);
            }

            // P1-CLIENT: HERMES_BACKEND_READY port=n is the spawn sentinel; port-in-use must not be killed — P1-D01
            if (string.IsNullOrEmpty(line))
            {
                return;
            }

            lock (output)
            {
                if (output.Length < 16_000)
                {
                    output.AppendLine(line);
                }
            }

            var readyMatch = ReadySentinel().Match(line);
            if (readyMatch.Success && int.TryParse(readyMatch.Groups[1].Value, out var port))
            {
                ready.TrySetResult(port);
            }

            var busyMatch = PortInUseSentinel().Match(line);
            if (busyMatch.Success)
            {
                blocked.TrySetResult($"Port {busyMatch.Groups[1].Value} is already in use by a process this client did not spawn.");
            }
        }

        child.OutputDataReceived += (_, e) => OnLine(e.Data, fromError: false);
        child.ErrorDataReceived += (_, e) => OnLine(e.Data, fromError: true);
        child.Exited += (_, _) =>
        {
            // P1-CLIENT: an exit before the ready sentinel is a failed start, not an attach — P1-D01
            ready.TrySetCanceled();
            blocked.TrySetResult("hermes serve exited before HERMES_BACKEND_READY.");
            // P9-SUPERVISE: ignore a stale generation and a deliberate tree-kill; a live generation is unexpected — P9-D02
            if (!Generations.IsCurrentProcess(generation))
            {
                SupervisionLog.Write(SupervisionConstants.ProcServe, SupervisionConstants.EventStale, Policy.AttemptsInWindow(DateTimeOffset.Now), generation);
                return;
            }

            if (_shutdown || generation == Volatile.Read(ref _ignoreExitGeneration))
            {
                return;
            }

            UnexpectedExit?.Invoke(generation);
        };

        if (!child.Start())
        {
            Fail("Failed to start python for hermes serve.");
            child.Dispose();
            return false;
        }

        // Drain pipes before any bind wait so a blocked stderr cannot stall the interpreter child
        child.BeginOutputReadLine();
        child.BeginErrorReadLine();

        // SERVE-CLOSE D2: assign kill-on-close job; cover interpreter child; fail closed if unbound
        SafeHandle job;
        try
        {
            job = WatcherJob.CreateKillOnClose();
        }
        catch (InvalidOperationException)
        {
            TryKill(child);
            Fail("Failed to create the serve kill-on-close job. WebSocket stays closed.");
            return false;
        }

        var bind = ServeJobBinder.TryBind(job, child);
        if (!bind.Ok)
        {
            SupervisionLog.WriteLine(ServeJobBinder.FormatUnbound(bind.UnboundPid ?? child.Id.ToString(CultureInfo.InvariantCulture)));
            try
            {
                job.Dispose();
            }
            catch
            {
            }

            TryKill(child);
            Fail("Serve process could not be bound to the client job. WebSocket stays closed.");
            return false;
        }

        SupervisionLog.WriteLine(ServeJobBinder.FormatBound(bind.LauncherPid, bind.ChildPid));

        lock (_gate)
        {
            if (_shutdown)
            {
                try
                {
                    job.Dispose();
                }
                catch
                {
                }

                TryKill(child);
                return false;
            }

            _serveJob = job;
            _child = child;
            OwnsProcess = true;
            ServeProcessId = child.Id;
            // P11-T6: keep the binder's interpreter pid. Shutdown and playback stay on the launcher.
            NoteInterpreterBind(child.Id, bind.ChildPid);
        }

        // S51F-FIX: start line with pids; lookup never blocks ready wait — S51F-D06
        ChildPidLookup.WriteEventAsync(
            SupervisionConstants.ProcServe,
            SupervisionConstants.EventStart,
            Policy.AttemptsInWindow(DateTimeOffset.Now),
            generation,
            child.Id);

        Publish(
            "Launching hermes serve --isolated against the profile…",
            $"{pythonPath} -m hermes_cli.main -p {_paths.ProfileName} serve --isolated --host 127.0.0.1 --port 0");

        var finished = await Task.WhenAny(ready.Task, blocked.Task, Task.Delay(ReadyTimeoutMs)).ConfigureAwait(false);
        if (finished != ready.Task || !ready.Task.IsCompletedSuccessfully)
        {
            var reason = blocked.Task.IsCompletedSuccessfully
                ? blocked.Task.Result
                : child.HasExited
                    ? $"hermes serve exited ({child.ExitCode}) before HERMES_BACKEND_READY."
                    : "Timed out waiting for HERMES_BACKEND_READY.";
            string tail;
            lock (output)
            {
                tail = output.ToString();
            }

            // P1-CLIENT: a port conflict belongs to another process; do not kill it — P1-D01
            // P1-CLIENT: stop only the child this client spawned; the process holding the port is left alone — P1-D01
            // P9-SUPERVISE: do not latch app shutdown, or the next restart cannot spawn — P9-D02
            StopSpawnedChild();

            Fail(string.IsNullOrWhiteSpace(tail) ? reason : reason + Environment.NewLine + tail.Trim());
            return false;
        }

        var announcedPort = ready.Task.Result;
        if (announcedPort <= 0)
        {
            StopSpawnedChild();
            Fail("HERMES_BACKEND_READY did not include a local port. WebSocket stays closed.");
            return false;
        }

        Port = announcedPort;
        var baseUrl = BaseUrl(announcedPort);
        var health = await WaitForHealthAsync(baseUrl).ConfigureAwait(false);
        if (!health.Ok)
        {
            StopSpawnedChild();
            Fail($"HERMES_BACKEND_READY arrived, but GET {baseUrl}/api/health did not return ok. WebSocket stays closed.");
            return false;
        }

        if (health.AuthRequired)
        {
            StopSpawnedChild();
            Fail("GET /api/health passed, but auth_required is true, so the loopback session token will be rejected. WebSocket stays closed.");
            return false;
        }

        var served = await DashboardSessionToken.ReadServedTokenAsync(_http, baseUrl, CancellationToken.None)
            .ConfigureAwait(false);
        var childAlive = !child.HasExited;
        if (!string.IsNullOrEmpty(served) && served != spawnToken && !childAlive)
        {
            // P1-CLIENT: a different token from a dead child is a foreign backend; refuse it — P1-D01
            Fail("The spawned process exited and GET / is served by a different token. WebSocket stays closed.");
            return false;
        }

        SessionToken = string.IsNullOrEmpty(served) ? spawnToken : served;
        NoteReady(baseUrl, spawned: true);
        // P9-SUPERVISE: a ready process's later exit is unexpected and may count — P9-D02
        if (Generations.IsCurrentProcess(generation))
        {
            Volatile.Write(ref _ignoreExitGeneration, -1);
        }

        return true;
    }

    private async Task<(bool Ok, bool AuthRequired)> WaitForHealthAsync(string baseUrl)
    {
        // P1-CLIENT: readiness is GET /api/health specifically, polled until ok or the budget ends — P1-D01
        var deadline = Environment.TickCount64 + HealthTimeoutMs;
        while (Environment.TickCount64 < deadline)
        {
            var probe = await ProbeHealthAsync(baseUrl).ConfigureAwait(false);
            if (probe.Ok)
            {
                HealthPassed = true;
                return probe;
            }

            await Task.Delay(HealthPollMs).ConfigureAwait(false);
        }

        return (false, false);
    }

    private async Task<(bool Ok, bool AuthRequired)> ProbeHealthAsync(string baseUrl, CancellationToken cancellationToken = default)
    {
        try
        {
            // P1-CLIENT: /api/health is unauthenticated and is the only gate before a later /api/ws open — P1-D01
            using var response = await _http.GetAsync(baseUrl + "/api/health", cancellationToken).ConfigureAwait(false);
            if (!response.IsSuccessStatusCode)
            {
                return (false, false);
            }

            await using var stream = await response.Content.ReadAsStreamAsync().ConfigureAwait(false);
            using var doc = await JsonDocument.ParseAsync(stream).ConfigureAwait(false);
            var ok = doc.RootElement.TryGetProperty("ok", out var okValue) && okValue.ValueKind == JsonValueKind.True;
            var authRequired = doc.RootElement.TryGetProperty("auth_required", out var authValue)
                && authValue.ValueKind == JsonValueKind.True;
            return (ok, authRequired);
        }
        catch (HttpRequestException)
        {
            return (false, false);
        }
        catch (TaskCanceledException)
        {
            return (false, false);
        }
        catch (JsonException)
        {
            return (false, false);
        }
    }

    // SERVE-CLOSE D1(A)/H1/H2: scan own -p; replace same home; leave scratch; unverified or stubborn → fail
    private bool TryReplaceOwnLeftovers(out string failMessage)
    {
        failMessage = "";
        var toReplace = new List<int>();
        foreach (var (pid, kind) in ScanThisProfileServes())
        {
            if (kind == ServeLeftoverKind.Unverified)
            {
                SupervisionLog.WriteLine(ServeLeftoverMatcher.FormatUnverified(pid));
                failMessage = ServeLeftoverMatcher.UnverifiedFailMessage;
                return false;
            }

            if (kind == ServeLeftoverKind.Replace)
            {
                toReplace.Add(pid);
            }
        }

        if (toReplace.Count == 0)
        {
            return true;
        }

        var killed = new List<int>();
        foreach (var pid in toReplace)
        {
            var started = ReadStarted(pid);
            var childText = ChildPidLookup.TryResolve(pid, timeoutMs: 500);
            var childPid = int.TryParse(childText, NumberStyles.Integer, CultureInfo.InvariantCulture, out var c) && c > 0
                ? c
                : (int?)null;
            SupervisionLog.WriteLine(FormatOrphanReplaced(pid, started, pid, childPid));
            TryKillPid(pid);
            killed.Add(pid);
            if (childPid is int leaf && leaf != pid)
            {
                TryKillPid(leaf);
                killed.Add(leaf);
            }
        }

        var survivor = ServeOrphanWait.WaitUntilGone(killed, PidAlive);
        if (survivor is int alive)
        {
            SupervisionLog.WriteLine(ServeLeftoverMatcher.FormatStillAlive(alive));
            failMessage = ServeLeftoverMatcher.StillAliveFailMessage;
            return false;
        }

        return true;
    }

    private List<(int Pid, ServeLeftoverKind Kind)> ScanThisProfileServes()
    {
        var rows = new List<(int Pid, ServeLeftoverKind Kind)>();
        try
        {
            using var searcher = new ManagementObjectSearcher(
                "SELECT ProcessId, CommandLine FROM Win32_Process WHERE CommandLine LIKE '%--isolated%'");
            foreach (var item in searcher.Get())
            {
                using var row = (ManagementObject)item;
                var commandLine = row["CommandLine"] as string ?? "";
                var pid = Convert.ToInt32(row["ProcessId"]);
                var match = ServeProfileMatcher.Classify(commandLine, _paths.ProfileName, out var flag);
                if (match == ServeProfileMatch.OtherProfile)
                {
                    OtherProfileLog.Once(pid, flag);
                    continue;
                }

                if (match != ServeProfileMatch.ThisProfile)
                {
                    continue;
                }

                var homeReadable = ProcessEnvironment.TryRead(pid, ProcessEnvironment.HermesHome, out var home);
                var kind = ServeLeftoverMatcher.Classify(
                    commandLine,
                    _paths.ProfileName,
                    _paths.ProfileDirectory,
                    homeReadable,
                    home);
                rows.Add((pid, kind));
            }
        }
        catch (ManagementException ex)
        {
            NoteServeScanFailed(ex);
        }

        return rows;
    }

    private static string FormatOrphanReplaced(int pid, string started, int launcher, int? child)
    {
        var line = "serve_orphan_replaced pid=" + pid.ToString(CultureInfo.InvariantCulture)
            + " started=" + started
            + " launcher=" + launcher.ToString(CultureInfo.InvariantCulture);
        if (child is int c && c > 0)
        {
            line += " child=" + c.ToString(CultureInfo.InvariantCulture);
        }

        return line;
    }

    private static string ReadStarted(int pid)
    {
        try
        {
            using var process = Process.GetProcessById(pid);
            return process.StartTime.ToString("o", CultureInfo.InvariantCulture);
        }
        catch (ArgumentException)
        {
            return "unknown";
        }
        catch (InvalidOperationException)
        {
            return "unknown";
        }
        catch (System.ComponentModel.Win32Exception)
        {
            return "unknown";
        }
    }

    private void NoteReady(string baseUrl, bool spawned)
    {
        // P1-CLIENT: health passed and the token is known, so the chat view may open /api/ws — P1-D01
        var soul = Path.Combine(ProfileDirectory, "SOUL.md");
        var soulNote = File.Exists(soul)
            ? $"SOUL.md is under the profile ({soul})."
            : $"SOUL.md is not in the profile yet ({soul}).";
        // SERVE-CLOSE: attach path removed; ready is always a spawn this client owns
        _ = spawned;
        Publish(
            $"Spawned. Backend ready at {baseUrl}.",
            $"{soulNote} Bind {ZolaServeCommand.BindHost}. Session token held.");
    }

    private void DisposeServeJob()
    {
        SafeHandle? job;
        lock (_gate)
        {
            job = _serveJob;
            _serveJob = null;
        }

        if (job is null)
        {
            return;
        }

        try
        {
            job.Dispose();
        }
        catch
        {
        }
    }

    // P11-T6: every bind and rebind. A missing child is stored as null and logged once.
    public void NoteInterpreterBind(int launcherPid, int? interpreterPid)
    {
        lock (_gate)
        {
            if (launcherPid > 0)
            {
                ServeProcessId = launcherPid;
            }

            var resolved = interpreterPid is int pid && pid > 0 && pid != launcherPid ? pid : (int?)null;
            ServeInterpreterPid = resolved;
            if (resolved is int)
            {
                _interpreterUnresolvedLogged = false;
                return;
            }

            if (_interpreterUnresolvedLogged || launcherPid <= 0)
            {
                return;
            }

            _interpreterUnresolvedLogged = true;
            SupervisionLog.WriteLine(MemoryGate.FormatInterpreterUnresolved(launcherPid));
        }
    }

    public void RebindInterpreter(Func<int, IReadOnlyList<ChildPidLookup.ProcessNode>>? listChildren = null)
    {
        int launcher;
        lock (_gate)
        {
            if (ServeProcessId is not int tracked || tracked <= 0)
            {
                return;
            }

            launcher = tracked;
        }

        int? found = null;
        if (listChildren is not null)
        {
            found = ChildPidLookup.FindLeafPythonPid(launcher, listChildren);
        }
        else
        {
            var text = ChildPidLookup.TryResolve(launcher, timeoutMs: 200);
            if (int.TryParse(text, NumberStyles.Integer, CultureInfo.InvariantCulture, out var parsed)
                && parsed > 0
                && parsed != launcher)
            {
                found = parsed;
            }
        }

        NoteInterpreterBind(launcher, found);
    }

    public void RefreshInterpreterIfNeeded()
    {
        lock (_gate)
        {
            if (ServeProcessId is not int tracked || tracked <= 0)
            {
                return;
            }

            if (ServeInterpreterPid is int current && PidAlive(current))
            {
                return;
            }
        }

        try
        {
            RebindInterpreter();
        }
        catch (Exception)
        {
            // P11-T6: a failed lookup leaves the interpreter unresolved. The gate refuses.
        }
    }

    private void Fail(string message)
    {
        // P1-CLIENT: a failed start leaves the WebSocket gate closed — P1-D01
        HealthPassed = false;
        SessionToken = null;
        ServeProcessId = null;
        ServeInterpreterPid = null;
        _interpreterUnresolvedLogged = false;
        Publish("Backend unreachable. " + message, ProfileDirectory);
    }

    private void Publish(string status, string detail)
    {
        StatusText = status;
        DetailText = detail;
        StateChanged?.Invoke(this, EventArgs.Empty);
    }

    private static void TryKill(Process child)
    {
        // P1-CLIENT: shutdown won the race with spawn; stop only this new child — P1-D01
        try
        {
            if (!child.HasExited)
            {
                child.Kill(entireProcessTree: true);
            }
        }
        catch (InvalidOperationException)
        {
        }
        catch (System.ComponentModel.Win32Exception)
        {
        }
        finally
        {
            child.Dispose();
        }
    }

    private static void PrependPythonPath(ProcessStartInfo start, string hermesRoot)
    {
        // P1-CLIENT: the checkout must stay importable when the child cwd is the hermes root — P1-D01
        var current = start.Environment.TryGetValue("PYTHONPATH", out var existing) ? existing : "";
        start.Environment["PYTHONPATH"] = string.IsNullOrEmpty(current)
            ? hermesRoot
            : hermesRoot + Path.PathSeparator + current;
    }

    // PROC1-DEV: another profile is logged once and is neither attached nor killed — PROC1-D4
    // SERVE-CLOSE: only same-home leftovers are replace/kill targets; scratch and unverified are not
    private bool AcceptServe(string commandLine, int pid)
    {
        var match = ServeProfileMatcher.Classify(commandLine, _paths.ProfileName, out var flag);
        if (match == ServeProfileMatch.OtherProfile)
        {
            OtherProfileLog.Once(pid, flag);
            return false;
        }

        if (match != ServeProfileMatch.ThisProfile)
        {
            return false;
        }

        var homeReadable = ProcessEnvironment.TryRead(pid, ProcessEnvironment.HermesHome, out var home);
        return ServeLeftoverMatcher.Classify(
            commandLine,
            _paths.ProfileName,
            _paths.ProfileDirectory,
            homeReadable,
            home) == ServeLeftoverKind.Replace;
    }

    private static string BaseUrl(int port) => $"http://{ZolaServeCommand.BindHost}:{port}";

    [GeneratedRegex(@"HERMES_BACKEND_READY port=(\d+)")]
    private static partial Regex ReadySentinel();

    [GeneratedRegex(@"BACKEND_PORT_IN_USE port=(\d+)")]
    private static partial Regex PortInUseSentinel();
}
