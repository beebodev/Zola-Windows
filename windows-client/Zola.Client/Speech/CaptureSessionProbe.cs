using Zola.Client.Presence;

namespace Zola.Client.Speech;

// SP1-T2: serve must not own a capture session. Render sessions are a different device — SP-D12
internal static class CaptureSessionProbe
{
    internal static bool ServeHasCaptureSession(int pid)
    {
        AudioSessionInterop.CoInitializeEx(IntPtr.Zero, 0x0);
        if (!AudioSessionInterop.TryOpenSessionManager(
                AudioSessionInterop.DataFlowCapture,
                out var enumerator,
                out var device,
                out var manager))
        {
            return false;
        }

        try
        {
            foreach (var (sessionPid, _, state) in AudioSessionInterop.EnumerateSessionProcesses(manager))
            {
                if (sessionPid == (uint)pid && state == AudioSessionInterop.SessionStateActive)
                {
                    return true;
                }
            }

            return false;
        }
        finally
        {
            AudioSessionInterop.Release(manager);
            AudioSessionInterop.Release(device);
            AudioSessionInterop.Release(enumerator);
        }
    }
}
