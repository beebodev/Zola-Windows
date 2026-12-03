using System.Diagnostics;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Zola.Client.Speech;
using Zola.Client.Supervision;

namespace Zola.Client;

// SP1-T1: supervised speech-owner process. The speech venv, not Hermes — SP-D11 / SP-D17
public sealed class SpeechOwnerProcess : ISpeechOwner
{
    private readonly ClientPaths _paths;
    private readonly RestartPolicy _policy = new();
    private readonly object _gate = new();
    private Process? _child;
    private SafeHandle? _job;
    private NamedPipeClientStream? _pipe;
    private StreamWriter? _writer;
    private CancellationTokenSource? _readCts;
    private int _childGen;
    private int _restartForGen = -1;
    private bool _deliberate;
    private bool _resolveFailed;

    public SpeechOwnerProcess(ClientPaths paths)
    {
        _paths = paths;
    }

    public WatcherProcessLatch Latch { get; private set; } = WatcherProcessLatch.Stopped;

    public bool KeepsFailing { get; private set; }

    public bool IsReady { get; private set; }

    public string? Generation { get; private set; }

    public string Role => _paths.IsDev ? "dev" : "stable";

    public event Action? LatchChanged;

    public event Action? Ready;

    public event Action<string>? LineReceived;

    public void Start()
    {
        lock (_gate)
        {
            if (_deliberate || _resolveFailed || _child is not null)
            {
                return;
            }
        }

        var python = _paths.SpeechOwnerPython;
        var script = FindScript();
        if (!File.Exists(python) || script is null)
        {
            FailResolve();
            return;
        }

        SetLatch(WatcherProcessLatch.Restarting);
        try
        {
            Spawn(python, script);
        }
        catch (Exception ex) when (ex is InvalidOperationException or System.ComponentModel.Win32Exception or IOException)
        {
            SupervisionLog.Write(
                SupervisionConstants.ProcSpeechOwner,
                SupervisionConstants.EventResolveFailed,
                _policy.AttemptsInWindow(DateTimeOffset.Now),
                0);
            FailResolve();
        }
    }

    public bool StopDeliberate()
    {
        lock (_gate)
        {
            _deliberate = true;
        }

        _policy.NoteDeliberateStop();
        TrySendRaw(Line(new { v = 1, type = "shutdown", generation = Generation ?? "" }));
        var alive = KillChild();
        ClosePipe();
        SetLatch(WatcherProcessLatch.Stopped);
        return alive;
    }

    public bool TrySend(string type, string id, string? text = null, string? purpose = null)
    {
        string? generation;
        lock (_gate)
        {
            generation = Generation;
            if (!IsReady || generation is null || _writer is null)
            {
                return false;
            }
        }

        object body = type switch
        {
            "begin_reply" => new { v = 1, type, generation, reply_id = id },
            "text_delta" => new { v = 1, type, generation, reply_id = id, text = text ?? "" },
            "reply_complete" => new { v = 1, type, generation, reply_id = id },
            "flush" => new { v = 1, type, generation, reply_id = id },
            "speak_line" => new { v = 1, type, generation, line_id = id, purpose = purpose ?? "proactive", text = text ?? "" },
            "stop" => new { v = 1, type, generation, id },
            _ => new { v = 1, type, generation },
        };
        return TrySendRaw(Line(body));
    }

    public bool TrySendListen(
        string type,
        string? captureId = null,
        string? kind = null,
        string? reason = null,
        string? wakeId = null,
        string? replyId = null,
        string? clarifyId = null)
    {
        string? generation;
        lock (_gate)
        {
            generation = Generation;
            if (!IsReady || generation is null || _writer is null)
            {
                return false;
            }
        }

        var body = new JsonObject
        {
            ["v"] = 1,
            ["type"] = type,
            ["generation"] = generation,
        };
        if (captureId is not null)
        {
            body["capture_id"] = captureId;
        }

        if (kind is not null)
        {
            body["kind"] = kind;
        }

        if (reason is not null)
        {
            body["reason"] = reason;
        }

        if (wakeId is not null)
        {
            body["wake_id"] = wakeId;
        }

        if (replyId is not null)
        {
            body["reply_id"] = replyId;
        }

        if (clarifyId is not null)
        {
            body["clarify_id"] = clarifyId;
        }

        return TrySendRaw(Line(body));
    }

    private void Spawn(string python, string script)
    {
        var info = new ProcessStartInfo
        {
            FileName = python,
            Arguments = $"\"{script}\" --role {Role} --data-root \"{_paths.ClientDataRoot}\"",
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            CreateNoWindow = true,
        };
        var process = new Process { StartInfo = info, EnableRaisingEvents = true };
        if (!process.Start())
        {
            throw new InvalidOperationException("start");
        }

        var gen = Interlocked.Increment(ref _childGen);
        process.Exited += (_, _) => OnExited(gen, process);
        lock (_gate)
        {
            _child = process;
            _job ??= WatcherJob.CreateKillOnClose();
        }

        var assigned = WatcherJob.TryAssign(_job!, process.Handle);
        SupervisionLog.Write(
            SupervisionConstants.ProcSpeechOwner,
            assigned ? SupervisionConstants.EventJobAssigned : SupervisionConstants.EventJobAssignFailed,
            _policy.AttemptsInWindow(DateTimeOffset.Now),
            gen,
            Environment.ProcessId,
            process.Id.ToString());
        // K2: stay Restarting until owner_ready — do not paint Running while models still load.
        _ = ConnectAndReadAsync(gen, process);
    }

    private async Task ConnectAndReadAsync(int gen, Process process)
    {
        var pipeName = "Zola.SpeechOwner." + Role;
        NamedPipeClientStream? pipe = null;
        for (var attempt = 0; attempt < SupervisionConstants.SpeechOwnerPipeConnectAttempts; attempt++)
        {
            if (gen != _childGen || process.HasExited)
            {
                return;
            }

            try
            {
                pipe = new NamedPipeClientStream(".", pipeName, PipeDirection.InOut, PipeOptions.Asynchronous);
                pipe.Connect(SupervisionConstants.SpeechOwnerPipeConnectTimeoutMs);
                break;
            }
            catch (TimeoutException)
            {
                pipe?.Dispose();
                pipe = null;
            }
            catch (IOException)
            {
                pipe?.Dispose();
                pipe = null;
                await Task.Delay(100).ConfigureAwait(false);
            }
        }

        if (pipe is null || !pipe.IsConnected)
        {
            if (!_deliberate && gen == _childGen && !process.HasExited)
            {
                KillChild();
            }

            return;
        }

        var cts = new CancellationTokenSource();
        var reader = new StreamReader(pipe, Encoding.UTF8, detectEncodingFromByteOrderMarks: false, bufferSize: 4096, leaveOpen: true);
        var writer = new StreamWriter(pipe, new UTF8Encoding(encoderShouldEmitUTF8Identifier: false), 1024, leaveOpen: true)
        {
            AutoFlush = true,
        };
        lock (_gate)
        {
            if (gen != _childGen)
            {
                cts.Dispose();
                writer.Dispose();
                reader.Dispose();
                pipe.Dispose();
                return;
            }

            _pipe = pipe;
            _writer = writer;
            _readCts = cts;
        }

        try
        {
            while (!cts.IsCancellationRequested)
            {
                var line = await reader.ReadLineAsync(cts.Token).ConfigureAwait(false);
                if (line is null)
                {
                    break;
                }

                if (line.Length == 0)
                {
                    continue;
                }

                AcceptLine(line);
            }
        }
        catch (OperationCanceledException)
        {
        }
        catch (IOException)
        {
        }
        finally
        {
            reader.Dispose();
            if (!_deliberate && gen == _childGen && !process.HasExited)
            {
                KillChild();
            }
        }
    }

    private void AcceptLine(string line)
    {
        try
        {
            using var doc = JsonDocument.Parse(line);
            var root = doc.RootElement;
            var type = root.TryGetProperty("type", out var typeEl) ? typeEl.GetString() : null;
            if (string.Equals(type, "owner_ready", StringComparison.Ordinal))
            {
                var generation = root.TryGetProperty("generation", out var genEl) ? genEl.GetString() : null;
                if (string.IsNullOrEmpty(generation))
                {
                    return;
                }

                lock (_gate)
                {
                    Generation = generation;
                    IsReady = true;
                }

                SetLatch(WatcherProcessLatch.Running);
                Ready?.Invoke();
                LineReceived?.Invoke(line);
                return;
            }
        }
        catch (JsonException)
        {
            return;
        }

        LineReceived?.Invoke(line);
    }

    private void OnExited(int gen, Process process)
    {
        lock (_gate)
        {
            if (!ReferenceEquals(_child, process) && gen != _childGen)
            {
                return;
            }

            if (ReferenceEquals(_child, process))
            {
                _child = null;
            }

            IsReady = false;
            Generation = null;
        }

        ClosePipe();
        if (_deliberate || gen != Volatile.Read(ref _childGen))
        {
            return;
        }

        ScheduleRestart(gen);
    }

    private void ScheduleRestart(int gen)
    {
        lock (_gate)
        {
            if (_restartForGen == gen || _deliberate)
            {
                return;
            }

            _restartForGen = gen;
        }

        var choice = _policy.NoteRestartAttempt(DateTimeOffset.Now);
        var attempts = _policy.AttemptsInWindow(DateTimeOffset.Now);
        if (choice == RestartChoice.Terminal)
        {
            KeepsFailing = true;
            SetLatch(WatcherProcessLatch.Stopped);
            SupervisionLog.Write(
                SupervisionConstants.ProcSpeechOwner,
                SupervisionConstants.EventKeepsFailing,
                attempts,
                gen);
            return;
        }

        if (choice != RestartChoice.BackoffThenSpawn)
        {
            return;
        }

        SetLatch(WatcherProcessLatch.Restarting);
        SupervisionLog.Write(
            SupervisionConstants.ProcSpeechOwner,
            SupervisionConstants.EventRestart,
            attempts,
            gen);
        _ = Task.Delay(TimeSpan.FromSeconds(SupervisionConstants.RestartBackoffSeconds))
            .ContinueWith(_ =>
            {
                if (!_deliberate)
                {
                    Start();
                }
            });
    }

    private void FailResolve()
    {
        lock (_gate)
        {
            _resolveFailed = true;
        }

        KeepsFailing = true;
        SetLatch(WatcherProcessLatch.Stopped);
        SupervisionLog.Write(
            SupervisionConstants.ProcSpeechOwner,
            SupervisionConstants.EventResolveFailed,
            0,
            0);
    }

    private bool KillChild()
    {
        Process? child;
        lock (_gate)
        {
            child = _child;
            _child = null;
            IsReady = false;
            Generation = null;
        }

        ClosePipe();
        if (child is null)
        {
            return false;
        }

        var alive = false;
        try
        {
            if (!child.HasExited)
            {
                child.Kill(entireProcessTree: true);
                child.WaitForExit(5_000);
            }

            alive = !child.HasExited;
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

        return alive;
    }

    private bool TrySendRaw(string line)
    {
        StreamWriter? writer;
        lock (_gate)
        {
            writer = _writer;
        }

        if (writer is null)
        {
            return false;
        }

        try
        {
            writer.Write(line);
            return true;
        }
        catch (IOException)
        {
            return false;
        }
        catch (ObjectDisposedException)
        {
            return false;
        }
    }

    private void ClosePipe()
    {
        CancellationTokenSource? cts;
        StreamWriter? writer;
        NamedPipeClientStream? pipe;
        lock (_gate)
        {
            cts = _readCts;
            writer = _writer;
            pipe = _pipe;
            _readCts = null;
            _writer = null;
            _pipe = null;
            IsReady = false;
        }

        try
        {
            cts?.Cancel();
        }
        catch (ObjectDisposedException)
        {
        }

        try
        {
            writer?.Dispose();
            pipe?.Dispose();
            cts?.Dispose();
        }
        catch (IOException)
        {
        }
        catch (ObjectDisposedException)
        {
        }
    }

    private void SetLatch(WatcherProcessLatch latch)
    {
        Latch = latch;
        LatchChanged?.Invoke();
    }

    private static string Line(object body) => JsonSerializer.Serialize(body) + "\n";

    private static string? FindScript()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        for (var i = 0; i < 8 && dir is not null; i++, dir = dir.Parent)
        {
            var candidate = Path.Combine(dir.FullName, "speech-owner", "owner.py");
            if (File.Exists(candidate))
            {
                return candidate;
            }
        }

        return null;
    }
}
