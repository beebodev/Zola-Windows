# SP1-T2 Phase 6. Run during the smoke. Does not start or stop Zola.
# Records the microphone capability-access store and polls capture sessions.
# A missing store row is "not recorded", not proof that the mic stayed closed.
# A poll-only result is not a pass. No audio and no transcript text are written.
param(
    [int]$ServePid = 0,
    [int]$Seconds = 30,
    [int]$IntervalMs = 250
)

$ErrorActionPreference = "Stop"
Add-Type -TypeDefinition @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class ServeMicPoll {
    const int ClsCtxAll = 23;
    static readonly Guid Clsid = new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E");
    static readonly Guid IidEnum = new Guid("A95664D2-9614-4F35-A746-DE8DB63617E6");
    static readonly Guid IidMgr = new Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F");
    static readonly Guid IidCtl2 = new Guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D");
    [DllImport("ole32.dll")] static extern int CoCreateInstance(ref Guid c, IntPtr o, int ctx, ref Guid i, out IntPtr p);
    [DllImport("ole32.dll")] static extern int CoInitializeEx(IntPtr p, int c);
    delegate int GetDefault(IntPtr self, int flow, int role, out IntPtr device);
    delegate int Activate(IntPtr self, ref Guid iid, int ctx, IntPtr paramsPtr, out IntPtr iface);
    delegate int GetEnum(IntPtr self, out IntPtr sessions);
    delegate int GetCount(IntPtr self, out int count);
    delegate int GetSession(IntPtr self, int index, out IntPtr control);
    delegate int GetState(IntPtr self, out int state);
    delegate int Query(IntPtr self, ref Guid iid, out IntPtr iface);
    delegate int GetPid(IntPtr self, out uint pid);
    delegate int Release(IntPtr self);
    static T Fn<T>(IntPtr com, int slot) where T : class {
        var row = Marshal.ReadIntPtr(Marshal.ReadIntPtr(com), slot * IntPtr.Size);
        return Marshal.GetDelegateForFunctionPointer<T>(row);
    }
    public static string Poll(int servePid) {
        CoInitializeEx(IntPtr.Zero, 0);
        var clsid = Clsid; var iid = IidEnum; IntPtr enumerator, device, manager;
        if (CoCreateInstance(ref clsid, IntPtr.Zero, ClsCtxAll, ref iid, out enumerator) != 0 || enumerator == IntPtr.Zero)
            return "capture_poll open=failed";
        if (Fn<GetDefault>(enumerator, 4)(enumerator, 1, 1, out device) != 0 || device == IntPtr.Zero) {
            Fn<Release>(enumerator, 2)(enumerator);
            return "capture_poll device=failed";
        }
        var mgr = IidMgr;
        if (Fn<Activate>(device, 3)(device, ref mgr, ClsCtxAll, IntPtr.Zero, out manager) != 0 || manager == IntPtr.Zero) {
            Fn<Release>(device, 2)(device); Fn<Release>(enumerator, 2)(enumerator);
            return "capture_poll manager=failed";
        }
        IntPtr sessions;
        var owned = false;
        if (Fn<GetEnum>(manager, 5)(manager, out sessions) == 0 && sessions != IntPtr.Zero) {
            int count; Fn<GetCount>(sessions, 3)(sessions, out count);
            for (var i = 0; i < count; i++) {
                IntPtr control;
                if (Fn<GetSession>(sessions, 4)(sessions, i, out control) != 0 || control == IntPtr.Zero) continue;
                int state; Fn<GetState>(control, 3)(control, out state);
                var ctl = IidCtl2; IntPtr control2;
                if (Fn<Query>(control, 0)(control, ref ctl, out control2) == 0 && control2 != IntPtr.Zero) {
                    uint pid;
                    if (Fn<GetPid>(control2, 14)(control2, out pid) == 0 && servePid > 0 && pid == (uint)servePid && state == 1)
                        owned = true;
                    Fn<Release>(control2, 2)(control2);
                }
                Fn<Release>(control, 2)(control);
            }
            Fn<Release>(sessions, 2)(sessions);
        }
        Fn<Release>(manager, 2)(manager); Fn<Release>(device, 2)(device); Fn<Release>(enumerator, 2)(enumerator);
        return "capture_poll serve_pid=" + servePid + " capture_session=" + (owned ? "true" : "false");
    }
}
"@

function Read-MicStore {
    $root = "HKCU:\Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone\NonPackaged"
    if (-not (Test-Path $root)) {
        Write-Output "capability_access store=missing note=not_recorded"
        return
    }
    $rows = 0
    Get-ChildItem $root | ForEach-Object {
        $name = $_.PSChildName
        if ($name -notmatch "python\.exe") { return }
        $rows++
        $start = (Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue).LastUsedTimeStart
        $stop = (Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue).LastUsedTimeStop
        Write-Output ("capability_access path=" + $name + " start=" + $start + " stop=" + $stop)
    }
    if ($rows -eq 0) {
        Write-Output "capability_access python_rows=0 note=not_recorded"
    }
}

Write-Output "serve_mic_watch begin seconds=$Seconds interval_ms=$IntervalMs"
Write-Output "capability_access note=a missing row is not recorded, not proof of absence"
Read-MicStore
$hits = 0
$polls = 0
$deadline = (Get-Date).AddSeconds($Seconds)
while ((Get-Date) -lt $deadline) {
    $line = [ServeMicPoll]::Poll($ServePid)
    $polls++
    if ($line -match "capture_session=true") { $hits++ }
    Write-Output $line
    Start-Sleep -Milliseconds $IntervalMs
}
Write-Output "capability_access end"
Read-MicStore
Write-Output "serve_mic_watch end polls=$polls serve_capture_hits=$hits"
Write-Output "poll_only_is_not_a_pass=true"
