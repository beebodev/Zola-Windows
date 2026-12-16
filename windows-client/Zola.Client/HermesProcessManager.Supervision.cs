using System.Diagnostics;
using System.Management;
using Zola.Client.Supervision;

namespace Zola.Client;

public sealed partial class HermesProcessManager
{
    // P9-SUPERVISE: a failed start must not latch app shutdown, or a later restart cannot spawn — P9-D02
    private void StopSpawnedChild()
    {
        Process? child;
        lock (_gate)
        {
            child = _child;
            _child = null;
            OwnsProcess = false;
            ServeProcessId = null;
            ServeInterpreterPid = null;
            _interpreterUnresolvedLogged = false;
        }

        DisposeServeJob();
        if (child is not null)
        {
            TryKill(child);
        }
    }

    // P9-SUPERVISE / SERVE-CLOSE H3: kill own leftovers; false if any survive (caller must not spawn)
    public bool KillGenerationForRestart()
    {
        LastRestartBlockedByOrphan = false;
        _serveScanFailedLogged = false;
        Volatile.Write(ref _ignoreExitGeneration, Generations.ProcessGeneration);
        Process? child;
        lock (_gate)
        {
            child = _child;
            _child = null;
            OwnsProcess = false;
            ServeProcessId = null;
            ServeInterpreterPid = null;
            _interpreterUnresolvedLogged = false;
            HealthPassed = false;
            SessionToken = null;
            Port = null;
        }

        DisposeServeJob();
        if (child is not null)
        {
            TryKill(child);
        }

        var killed = new List<int>();
        foreach (var pid in FindOwnLeftoverServePids())
        {
            TryKillPid(pid);
            killed.Add(pid);
        }

        var survivor = ServeOrphanWait.WaitUntilGone(killed, PidAlive);
        if (survivor is int alive)
        {
            SupervisionLog.WriteLine(ServeLeftoverMatcher.FormatStillAlive(alive));
            LastRestartBlockedByOrphan = true;
            return false;
        }

        return true;
    }

    // P9-SUPERVISE: alive means any own leftover serve, including a reparented child — P9-D02 / SERVE-CLOSE
    public bool IsServeProcessAlive()
    {
        var pid = ServeProcessId;
        if (pid is int tracked && PidAlive(tracked))
        {
            return true;
        }

        return FindOwnLeftoverServePids().Count > 0;
    }

    public bool IsTrackedProcessAlive()
    {
        var pid = ServeProcessId;
        return pid is int tracked && PidAlive(tracked);
    }

    private static bool PidAlive(int pid)
    {
        try
        {
            using var process = Process.GetProcessById(pid);
            return !process.HasExited;
        }
        catch (ArgumentException)
        {
            return false;
        }
        catch (InvalidOperationException)
        {
            return false;
        }
    }

    private static void TryKillPid(int pid)
    {
        try
        {
            using var process = Process.GetProcessById(pid);
            if (!process.HasExited)
            {
                process.Kill(entireProcessTree: true);
            }
        }
        catch (ArgumentException)
        {
        }
        catch (InvalidOperationException)
        {
        }
        catch (System.ComponentModel.Win32Exception)
        {
        }
    }

    // SERVE-CLOSE: AcceptServe gates on -p and HERMES_HOME so scratch homes are never listed
    private List<int> FindOwnLeftoverServePids()
    {
        var pids = new List<int>();
        try
        {
            using var searcher = new ManagementObjectSearcher(
                "SELECT ProcessId, CommandLine FROM Win32_Process WHERE CommandLine LIKE '%--isolated%'");
            foreach (var item in searcher.Get())
            {
                using var row = (ManagementObject)item;
                var commandLine = row["CommandLine"] as string ?? "";
                var pid = Convert.ToInt32(row["ProcessId"]);
                if (!AcceptServe(commandLine, pid))
                {
                    continue;
                }

                pids.Add(pid);
            }
        }
        catch (ManagementException ex)
        {
            NoteServeScanFailed(ex);
        }

        return pids;
    }

    private void NoteServeScanFailed(Exception ex)
    {
        if (_serveScanFailedLogged)
        {
            return;
        }

        _serveScanFailedLogged = true;
        SupervisionLog.WriteLine(ServeLeftoverMatcher.FormatScanFailed(ex));
    }
}
