using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;

namespace Zola.Client.Supervision;

// SERVE-CLOSE: kill-on-close job must cover launcher and the real interpreter child — fail closed if unbound
public static class ServeJobBinder
{
    public const int ChildResolveTimeoutMs = 3_000;

    public readonly record struct BindResult(bool Ok, int LauncherPid, int? ChildPid, string? UnboundPid);

    // Injectable for checks: a fake launcher that already has a child before assign still ends bound or fails closed
    public static BindResult TryBind(
        SafeHandle job,
        Process launcher,
        Func<int, IReadOnlyList<ChildPidLookup.ProcessNode>>? listChildren = null,
        Func<SafeHandle, IntPtr, bool>? tryAssign = null,
        Func<SafeHandle, IntPtr, bool>? isInJob = null,
        Func<SafeHandle, int, bool>? tryAssignPid = null,
        Func<SafeHandle, int, bool>? isPidInJob = null,
        int childTimeoutMs = ChildResolveTimeoutMs)
    {
        tryAssign ??= WatcherJob.TryAssign;
        isInJob ??= WatcherJob.IsProcessInJob;
        tryAssignPid ??= WatcherJob.TryAssignPid;
        isPidInJob ??= WatcherJob.IsPidInJob;

        var launcherPid = launcher.Id;
        if (!tryAssign(job, launcher.Handle) || !isInJob(job, launcher.Handle))
        {
            return new BindResult(false, launcherPid, null, launcherPid.ToString(CultureInfo.InvariantCulture));
        }

        var child = ResolveChild(launcherPid, listChildren, childTimeoutMs);
        if (child is int childPid && childPid > 0 && childPid != launcherPid)
        {
            if (!isPidInJob(job, childPid))
            {
                if (!tryAssignPid(job, childPid) || !isPidInJob(job, childPid))
                {
                    return new BindResult(false, launcherPid, childPid, childPid.ToString(CultureInfo.InvariantCulture));
                }
            }

            if (!isInJob(job, launcher.Handle))
            {
                return new BindResult(false, launcherPid, childPid, launcherPid.ToString(CultureInfo.InvariantCulture));
            }

            return new BindResult(true, launcherPid, childPid, null);
        }

        // No separate interpreter yet; launcher alone must stay in the job (child inherits if born later)
        if (!isInJob(job, launcher.Handle))
        {
            return new BindResult(false, launcherPid, null, launcherPid.ToString(CultureInfo.InvariantCulture));
        }

        return new BindResult(true, launcherPid, child, null);
    }

    public static string FormatBound(int launcherPid, int? childPid)
    {
        var line = "serve_job_bound launcher=" + launcherPid.ToString(CultureInfo.InvariantCulture);
        if (childPid is int child && child > 0)
        {
            line += " child=" + child.ToString(CultureInfo.InvariantCulture);
        }

        return line;
    }

    public static string FormatUnbound(string pid) =>
        "serve_job_unbound pid=" + pid;

    private static int? ResolveChild(
        int launcherPid,
        Func<int, IReadOnlyList<ChildPidLookup.ProcessNode>>? listChildren,
        int timeoutMs)
    {
        if (listChildren is null)
        {
            var text = ChildPidLookup.TryResolve(launcherPid, timeoutMs);
            return int.TryParse(text, NumberStyles.Integer, CultureInfo.InvariantCulture, out var id) && id > 0
                ? id
                : null;
        }

        var deadline = Environment.TickCount64 + Math.Max(0, timeoutMs);
        while (true)
        {
            var found = ChildPidLookup.FindLeafPythonPid(launcherPid, listChildren);
            if (found is int id && id > 0)
            {
                return id;
            }

            var left = deadline - Environment.TickCount64;
            if (left <= 0)
            {
                return null;
            }

            Thread.Sleep((int)Math.Min(ChildPidLookup.RetryDelayMs, left));
        }
    }
}
