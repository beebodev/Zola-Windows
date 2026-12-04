namespace Zola.Client.Supervision;

// SERVE-CLOSE H2: after replace kills, wait until every pid is gone (or fail closed)
public static class ServeOrphanWait
{
    public const int TimeoutMs = 5_000;
    public const int PollMs = 100;

    // Returns the first pid still alive after the budget, or null if all are gone
    public static int? WaitUntilGone(
        IReadOnlyList<int> pids,
        Func<int, bool> isAlive,
        int timeoutMs = TimeoutMs,
        int pollMs = PollMs)
    {
        if (pids.Count == 0)
        {
            return null;
        }

        var unique = new List<int>();
        foreach (var pid in pids)
        {
            if (pid > 0 && !unique.Contains(pid))
            {
                unique.Add(pid);
            }
        }

        var deadline = Environment.TickCount64 + Math.Max(0, timeoutMs);
        while (true)
        {
            foreach (var pid in unique)
            {
                if (isAlive(pid))
                {
                    if (Environment.TickCount64 >= deadline)
                    {
                        return pid;
                    }

                    Thread.Sleep(Math.Max(1, Math.Min(pollMs, (int)(deadline - Environment.TickCount64))));
                    goto ContinueWait;
                }
            }

            return null;

        ContinueWait:
            ;
        }
    }
}
