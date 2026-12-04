using System.Runtime.InteropServices;
using System.Text;

namespace Zola.Client.Supervision;

// SERVE-CLOSE: read another process's environment block (same-user); used only to match HERMES_HOME for leftover replace
public static class ProcessEnvironment
{
    public const string HermesHome = "HERMES_HOME";

    public static bool TryRead(int pid, string name, out string value)
    {
        value = "";
        if (pid <= 0 || string.IsNullOrEmpty(name))
        {
            return false;
        }

        if (!TryReadBlock(pid, out var block) || block.Length == 0)
        {
            return false;
        }

        return TryGetFromBlock(block, name, out value);
    }

    public static bool TryGetFromBlock(string block, string name, out string value)
    {
        value = "";
        if (string.IsNullOrEmpty(block) || string.IsNullOrEmpty(name))
        {
            return false;
        }

        var prefix = name + "=";
        var start = 0;
        while (start < block.Length)
        {
            var end = block.IndexOf('\0', start);
            if (end < 0)
            {
                end = block.Length;
            }

            if (end > start)
            {
                var entry = block[start..end];
                if (entry.StartsWith(prefix, StringComparison.OrdinalIgnoreCase))
                {
                    value = entry[prefix.Length..];
                    return true;
                }
            }

            if (end >= block.Length - 1)
            {
                break;
            }

            start = end + 1;
            if (start < block.Length && block[start] == '\0')
            {
                break;
            }
        }

        return false;
    }

    public static bool TryReadBlock(int pid, out string block)
    {
        block = "";
        // PROCESS_QUERY_LIMITED_INFORMATION is enough on modern Windows; keep VM_READ for the PEB walk
        var process = OpenProcess(ProcessVmRead | ProcessQueryInformation | ProcessQueryLimited, false, (uint)pid);
        if (process == IntPtr.Zero)
        {
            return false;
        }

        try
        {
            var status = NtQueryInformationProcess(
                process,
                0,
                out var basic,
                Marshal.SizeOf<ProcessBasicInformation>(),
                out _);
            if (status != 0 || basic.PebBaseAddress == IntPtr.Zero)
            {
                return false;
            }

            if (!TryReadIntPtr(process, basic.PebBaseAddress + PebProcessParametersOffset, out var parameters)
                || parameters == IntPtr.Zero)
            {
                return false;
            }

            if (!TryReadIntPtr(process, parameters + ProcessParametersEnvironmentOffset, out var env)
                || env == IntPtr.Zero)
            {
                return false;
            }

            // Read in page-sized chunks: a single large ReadProcessMemory fails if it crosses unmapped pages
            if (!TryReadEnvChars(process, env, out var chars) || chars.Length == 0)
            {
                return false;
            }

            var end = chars.IndexOf("\0\0", StringComparison.Ordinal);
            block = end >= 0 ? chars[..(end + 1)] : chars.TrimEnd('\0') + "\0";
            return block.Length > 0;
        }
        finally
        {
            CloseHandle(process);
        }
    }

    private static bool TryReadEnvChars(IntPtr process, IntPtr env, out string chars)
    {
        chars = "";
        var chunks = new List<byte>(ChunkBytes * 4);
        var offset = 0;
        while (offset < MaxEnvBytes)
        {
            var buf = new byte[ChunkBytes];
            if (!ReadProcessMemory(process, env + offset, buf, (nuint)buf.Length, out var read) || read == 0)
            {
                break;
            }

            var n = (int)read;
            for (var i = 0; i < n; i++)
            {
                chunks.Add(buf[i]);
            }

            offset += n;
            if (n < ChunkBytes)
            {
                break;
            }

            // Stop once the decoded prefix already contains the env terminator
            if (chunks.Count >= 4)
            {
                var probe = Encoding.Unicode.GetString(chunks.ToArray());
                if (probe.Contains("\0\0", StringComparison.Ordinal))
                {
                    break;
                }
            }
        }

        if (chunks.Count < 2)
        {
            return false;
        }

        // Pair down to whole UTF-16 code units
        var even = chunks.Count - (chunks.Count % 2);
        chars = Encoding.Unicode.GetString(chunks.GetRange(0, even).ToArray());
        return chars.Length > 0;
    }

    private static bool TryReadIntPtr(IntPtr process, IntPtr address, out IntPtr value)
    {
        value = IntPtr.Zero;
        var buf = new byte[IntPtr.Size];
        if (!ReadProcessMemory(process, address, buf, (nuint)buf.Length, out var read) || read != (nuint)buf.Length)
        {
            return false;
        }

        value = IntPtr.Size == 8
            ? (IntPtr)BitConverter.ToInt64(buf, 0)
            : (IntPtr)BitConverter.ToInt32(buf, 0);
        return true;
    }

    private const int MaxEnvBytes = 64 * 1024;
    private const int ChunkBytes = 4096;
    private const uint ProcessVmRead = 0x0010;
    private const uint ProcessQueryInformation = 0x0400;
    private const uint ProcessQueryLimited = 0x1000;
    // x64 PEB / RTL_USER_PROCESS_PARAMETERS offsets (win-x64 only client)
    private const int PebProcessParametersOffset = 0x20;
    private const int ProcessParametersEnvironmentOffset = 0x80;

    [StructLayout(LayoutKind.Sequential)]
    private struct ProcessBasicInformation
    {
        public IntPtr Reserved1;
        public IntPtr PebBaseAddress;
        public IntPtr Reserved2_0;
        public IntPtr Reserved2_1;
        public IntPtr UniqueProcessId;
        public IntPtr Reserved3;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool ReadProcessMemory(
        IntPtr process,
        IntPtr address,
        byte[] buffer,
        nuint size,
        out nuint read);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool CloseHandle(IntPtr handle);

    [DllImport("ntdll.dll")]
    private static extern int NtQueryInformationProcess(
        IntPtr process,
        int infoClass,
        out ProcessBasicInformation info,
        int size,
        out int returnLength);
}
