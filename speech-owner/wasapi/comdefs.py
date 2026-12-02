# Ported from speech-spike-2/wasapi/comdefs.py
# Source SHA-256: 4b1c12e740927f555944204e701f95c519e662449c94596050515199cb90a174
# Spike tree and hermes-agent are not modified.
"""Hand-written comtypes definitions for the WASAPI subset the spike needs.

comtypes 1.5.0 ships no WASAPI type library, so every vtable is declared here.
**Method ORDER in `_methods_` IS the vtable layout** - never reorder.

COM notes
---------
* Threading: we force the MTA *before* comtypes is imported (sys.coinit_flags=0).
  WASAPI client objects are free-threaded, so the capture pump thread and
  writer threads may call them directly.  Worker threads call `com_init_thread()`.
* `['out']` parameters are returned by comtypes as Python values (a tuple when
  there are several), not passed in.
* Success HRESULTs such as AUDCLNT_S_BUFFER_EMPTY (0x08890001) do NOT raise;
  check returned frame counts instead.
* Interface pointers returned as IUnknown are converted with QueryInterface()
  (never ctypes.cast) so reference counts stay correct.
"""
from __future__ import annotations

import sys

if "comtypes" not in sys.modules:
    sys.coinit_flags = 0  # COINIT_MULTITHREADED, must precede first comtypes import

import ctypes
from ctypes import POINTER, Structure, Union, byref, c_int, c_longlong, c_ubyte, c_uint32, c_uint64, c_void_p, c_wchar_p
from ctypes.wintypes import BOOL, DWORD, WORD

import comtypes
from comtypes import COMMETHOD, GUID, HRESULT, IUnknown

UINT32 = c_uint32
UINT64 = c_uint64
REFERENCE_TIME = c_longlong  # 100 ns units
BYTE = c_ubyte

# --------------------------------------------------------------------------
# GUIDs
# --------------------------------------------------------------------------
CLSID_MMDeviceEnumerator = GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
IID_IMMDeviceEnumerator = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
IID_IMMDevice = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
IID_IPropertyStore = GUID("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")
IID_IAudioClient = GUID("{1CB9AD4C-DBFA-4C32-B178-C2F568A703B2}")
IID_IAudioClient2 = GUID("{726778CD-F60A-4EDA-82DE-E47610CD78AA}")
IID_IAudioRenderClient = GUID("{F294ACFC-3146-4483-A7BF-ADDCA7C260E2}")
IID_IAudioCaptureClient = GUID("{C8ADBD64-E71E-48A0-A4DE-185C395CD317}")
IID_IAudioClock = GUID("{CD63314F-3FBA-4A1B-812C-EF96358728E7}")
IID_IAudioEffectsManager = GUID("{4460B3AE-4B44-4527-8676-7548A8ACD260}")

KSDATAFORMAT_SUBTYPE_PCM = GUID("{00000001-0000-0010-8000-00AA00389B71}")
KSDATAFORMAT_SUBTYPE_IEEE_FLOAT = GUID("{00000003-0000-0010-8000-00AA00389B71}")

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------
CLSCTX_INPROC_SERVER = 0x1
CLSCTX_ALL = 0x17

eRender, eCapture = 0, 1
eConsole, eMultimedia, eCommunications = 0, 1, 2

AUDCLNT_SHAREMODE_SHARED = 0
AUDCLNT_SHAREMODE_EXCLUSIVE = 1

AUDCLNT_STREAMFLAGS_LOOPBACK = 0x00020000
AUDCLNT_STREAMFLAGS_EVENTCALLBACK = 0x00040000
AUDCLNT_STREAMFLAGS_NOPERSIST = 0x00080000
AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY = 0x08000000
AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM = 0x80000000

AUDCLNT_BUFFERFLAGS_DATA_DISCONTINUITY = 0x1
AUDCLNT_BUFFERFLAGS_SILENT = 0x2
AUDCLNT_BUFFERFLAGS_TIMESTAMP_ERROR = 0x4

WAVE_FORMAT_PCM = 0x0001
WAVE_FORMAT_IEEE_FLOAT = 0x0003
WAVE_FORMAT_EXTENSIBLE = 0xFFFE

# AUDIO_STREAM_CATEGORY (audiosessiontypes.h)
AudioCategory_Other = 0
AudioCategory_Communications = 3
AudioCategory_Speech = 9
AudioCategory_Media = 11

# AUDCLNT_STREAMOPTIONS (Audioclient.h) — set via IAudioClient2::SetClientProperties before Initialize
AUDCLNT_STREAMOPTIONS_NONE = 0x00
AUDCLNT_STREAMOPTIONS_RAW = 0x01          # bypass OS APO / enhancements on this stream
AUDCLNT_STREAMOPTIONS_MATCH_FORMAT = 0x02
AUDCLNT_STREAMOPTIONS_AMBISONICS = 0x04

STGM_READ = 0
VT_LPWSTR = 31


def hresult_of(exc: BaseException) -> int | None:
    """Unsigned HRESULT of a COMError, else None."""
    if isinstance(exc, comtypes.COMError):
        return exc.args[0] & 0xFFFFFFFF
    return None


# --------------------------------------------------------------------------
# Structures
# --------------------------------------------------------------------------
class WAVEFORMATEX(Structure):
    _pack_ = 1  # mmreg.h uses #pragma pack(1)
    _fields_ = [
        ("wFormatTag", WORD),
        ("nChannels", WORD),
        ("nSamplesPerSec", DWORD),
        ("nAvgBytesPerSec", DWORD),
        ("nBlockAlign", WORD),
        ("wBitsPerSample", WORD),
        ("cbSize", WORD),
    ]


class WAVEFORMATEXTENSIBLE(Structure):
    _pack_ = 1
    _fields_ = [
        ("Format", WAVEFORMATEX),
        ("wValidBitsPerSample", WORD),  # union with wSamplesPerBlock / wReserved
        ("dwChannelMask", DWORD),
        ("SubFormat", GUID),
    ]


def make_pcm16_format(sample_rate: int, channels: int = 1) -> WAVEFORMATEX:
    f = WAVEFORMATEX()
    f.wFormatTag = WAVE_FORMAT_PCM
    f.nChannels = channels
    f.nSamplesPerSec = sample_rate
    f.wBitsPerSample = 16
    f.nBlockAlign = channels * 2
    f.nAvgBytesPerSec = sample_rate * f.nBlockAlign
    f.cbSize = 0
    return f


class PROPERTYKEY(Structure):
    _fields_ = [("fmtid", GUID), ("pid", DWORD)]


class _PVU(Union):
    _fields_ = [("pwszVal", c_wchar_p), ("_pad", c_ubyte * 16)]


class PROPVARIANT(Structure):
    # 24 bytes on x64: vt + 3 reserved WORDs + 16-byte union
    _fields_ = [("vt", WORD), ("r1", WORD), ("r2", WORD), ("r3", WORD), ("u", _PVU)]


class AudioClientProperties(Structure):
    _fields_ = [
        ("cbSize", UINT32),
        ("bIsOffload", BOOL),
        ("eCategory", c_int),
        ("Options", c_int),
    ]


class AUDIO_EFFECT(Structure):
    _fields_ = [("id", GUID), ("canSetState", BOOL), ("state", c_int)]  # state: 0 OFF, 1 ON


PKEY_Device_FriendlyName = PROPERTYKEY(GUID("{A45C254E-DF1C-4EFD-8020-67D146A850E0}"), 14)


# --------------------------------------------------------------------------
# Interfaces (vtable order matters!)
# --------------------------------------------------------------------------
class IPropertyStore(IUnknown):
    _iid_ = IID_IPropertyStore
    _methods_ = [
        COMMETHOD([], HRESULT, "GetCount", (["out"], POINTER(DWORD), "cProps")),
        COMMETHOD([], HRESULT, "GetAt", (["in"], DWORD, "iProp"), (["out"], POINTER(PROPERTYKEY), "pkey")),
        COMMETHOD([], HRESULT, "GetValue", (["in"], POINTER(PROPERTYKEY), "key"), (["out"], POINTER(PROPVARIANT), "pv")),
        COMMETHOD([], HRESULT, "SetValue", (["in"], POINTER(PROPERTYKEY), "key"), (["in"], POINTER(PROPVARIANT), "propvar")),
        COMMETHOD([], HRESULT, "Commit"),
    ]


class IMMDevice(IUnknown):
    _iid_ = IID_IMMDevice
    _methods_ = [
        # Activate returns the interface as IUnknown; QueryInterface it to the real type.
        COMMETHOD(
            [], HRESULT, "Activate",
            (["in"], POINTER(GUID), "iid"),
            (["in"], DWORD, "dwClsCtx"),
            (["in"], c_void_p, "pActivationParams"),
            (["out"], POINTER(POINTER(IUnknown)), "ppInterface"),
        ),
        COMMETHOD([], HRESULT, "OpenPropertyStore", (["in"], DWORD, "stgmAccess"), (["out"], POINTER(POINTER(IPropertyStore)), "ppProperties")),
        COMMETHOD([], HRESULT, "GetId", (["out"], POINTER(c_wchar_p), "ppstrId")),
        COMMETHOD([], HRESULT, "GetState", (["out"], POINTER(DWORD), "pdwState")),
    ]


class IMMDeviceEnumerator(IUnknown):
    _iid_ = IID_IMMDeviceEnumerator
    _methods_ = [
        COMMETHOD([], HRESULT, "EnumAudioEndpoints", (["in"], c_int, "dataFlow"), (["in"], DWORD, "dwStateMask"), (["out"], POINTER(POINTER(IUnknown)), "ppDevices")),
        COMMETHOD([], HRESULT, "GetDefaultAudioEndpoint", (["in"], c_int, "dataFlow"), (["in"], c_int, "role"), (["out"], POINTER(POINTER(IMMDevice)), "ppEndpoint")),
        COMMETHOD([], HRESULT, "GetDevice", (["in"], c_wchar_p, "pwstrId"), (["out"], POINTER(POINTER(IMMDevice)), "ppDevice")),
        COMMETHOD([], HRESULT, "RegisterEndpointNotificationCallback", (["in"], POINTER(IUnknown), "pClient")),
        COMMETHOD([], HRESULT, "UnregisterEndpointNotificationCallback", (["in"], POINTER(IUnknown), "pClient")),
    ]


class IAudioClient(IUnknown):
    _iid_ = IID_IAudioClient
    _methods_ = [
        COMMETHOD(
            [], HRESULT, "Initialize",
            (["in"], c_int, "ShareMode"),
            (["in"], DWORD, "StreamFlags"),
            (["in"], REFERENCE_TIME, "hnsBufferDuration"),
            (["in"], REFERENCE_TIME, "hnsPeriodicity"),
            (["in"], POINTER(WAVEFORMATEX), "pFormat"),
            (["in"], POINTER(GUID), "AudioSessionGuid"),
        ),
        COMMETHOD([], HRESULT, "GetBufferSize", (["out"], POINTER(UINT32), "pNumBufferFrames")),
        COMMETHOD([], HRESULT, "GetStreamLatency", (["out"], POINTER(REFERENCE_TIME), "phnsLatency")),
        COMMETHOD([], HRESULT, "GetCurrentPadding", (["out"], POINTER(UINT32), "pNumPaddingFrames")),
        COMMETHOD(
            [], HRESULT, "IsFormatSupported",
            (["in"], c_int, "ShareMode"),
            (["in"], POINTER(WAVEFORMATEX), "pFormat"),
            (["out"], POINTER(POINTER(WAVEFORMATEX)), "ppClosestMatch"),
        ),
        # Returned pointer is CoTaskMem-allocated; caller must free (see read_and_free_waveformat).
        COMMETHOD([], HRESULT, "GetMixFormat", (["out"], POINTER(POINTER(WAVEFORMATEX)), "ppDeviceFormat")),
        COMMETHOD([], HRESULT, "GetDevicePeriod", (["out"], POINTER(REFERENCE_TIME), "phnsDefaultDevicePeriod"), (["out"], POINTER(REFERENCE_TIME), "phnsMinimumDevicePeriod")),
        COMMETHOD([], HRESULT, "Start"),
        COMMETHOD([], HRESULT, "Stop"),
        COMMETHOD([], HRESULT, "Reset"),
        COMMETHOD([], HRESULT, "SetEventHandle", (["in"], c_void_p, "eventHandle")),
        COMMETHOD([], HRESULT, "GetService", (["in"], POINTER(GUID), "riid"), (["out"], POINTER(POINTER(IUnknown)), "ppv")),
    ]


class IAudioClient2(IAudioClient):
    _iid_ = IID_IAudioClient2
    _methods_ = [
        COMMETHOD([], HRESULT, "IsOffloadCapable", (["in"], c_int, "Category"), (["out"], POINTER(BOOL), "pbOffloadCapable")),
        COMMETHOD([], HRESULT, "SetClientProperties", (["in"], POINTER(AudioClientProperties), "pProperties")),
        COMMETHOD(
            [], HRESULT, "GetBufferSizeLimits",
            (["in"], POINTER(WAVEFORMATEX), "pFormat"),
            (["in"], BOOL, "bEventDriven"),
            (["out"], POINTER(REFERENCE_TIME), "phnsMinBufferDuration"),
            (["out"], POINTER(REFERENCE_TIME), "phnsMaxBufferDuration"),
        ),
    ]


class IAudioRenderClient(IUnknown):
    _iid_ = IID_IAudioRenderClient
    _methods_ = [
        # Returns pointer to a writable region of NumFramesRequested frames.
        COMMETHOD([], HRESULT, "GetBuffer", (["in"], UINT32, "NumFramesRequested"), (["out"], POINTER(POINTER(BYTE)), "ppData")),
        COMMETHOD([], HRESULT, "ReleaseBuffer", (["in"], UINT32, "NumFramesWritten"), (["in"], DWORD, "dwFlags")),
    ]


class IAudioCaptureClient(IUnknown):
    _iid_ = IID_IAudioCaptureClient
    _methods_ = [
        # NOTE: there is no separate "7-arg" GetBuffer.  The one and only GetBuffer already has
        # 5 params and returns device position + QPC (100 ns units) alongside the data pointer.
        COMMETHOD(
            [], HRESULT, "GetBuffer",
            (["out"], POINTER(POINTER(BYTE)), "ppData"),
            (["out"], POINTER(UINT32), "pNumFramesToRead"),
            (["out"], POINTER(DWORD), "pdwFlags"),
            (["out"], POINTER(UINT64), "pu64DevicePosition"),
            (["out"], POINTER(UINT64), "pu64QPCPosition"),
        ),
        COMMETHOD([], HRESULT, "ReleaseBuffer", (["in"], UINT32, "NumFramesRead")),
        COMMETHOD([], HRESULT, "GetNextPacketSize", (["out"], POINTER(UINT32), "pNumFramesInNextPacket")),
    ]


class IAudioClock(IUnknown):
    _iid_ = IID_IAudioClock
    _methods_ = [
        COMMETHOD([], HRESULT, "GetFrequency", (["out"], POINTER(UINT64), "pu64Frequency")),
        # Returns (position in GetFrequency() units, QPC time of that reading in 100 ns units).
        COMMETHOD([], HRESULT, "GetPosition", (["out"], POINTER(UINT64), "pu64Position"), (["out"], POINTER(UINT64), "pu64QPCPosition")),
        COMMETHOD([], HRESULT, "GetCharacteristics", (["out"], POINTER(DWORD), "pdwCharacteristics")),
    ]


class IAudioEffectsManager(IUnknown):
    """Windows 11 22H2+ (build 22621+).  Obtained via IAudioClient::GetService on an
    initialized stream.  Callback params are left as raw pointers (we never register)."""
    _iid_ = IID_IAudioEffectsManager
    _methods_ = [
        COMMETHOD([], HRESULT, "RegisterAudioEffectsChangedNotificationCallback", (["in"], c_void_p, "client")),
        COMMETHOD([], HRESULT, "UnregisterAudioEffectsChangedNotificationCallback", (["in"], c_void_p, "client")),
        COMMETHOD([], HRESULT, "GetAudioEffects", (["out"], POINTER(POINTER(AUDIO_EFFECT)), "effects"), (["out"], POINTER(UINT32), "numEffects")),
        COMMETHOD([], HRESULT, "SetAudioEffectState", (["in"], GUID, "effectId"), (["in"], c_int, "state")),
    ]


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
_ole32 = ctypes.windll.ole32
_ole32.CoTaskMemFree.argtypes = [c_void_p]
_ole32.CoTaskMemFree.restype = None
_ole32.PropVariantClear.argtypes = [c_void_p]


def com_init_thread() -> None:
    """Join the MTA on the calling thread (call at the top of every worker thread).

    A thread comtypes already put in an apartment stays there. WASAPI works in that apartment.
    """
    try:
        ctypes.oledll.ole32.CoInitializeEx(None, 0)  # S_FALSE (already init) is not an error
    except OSError as exc:
        if getattr(exc, "winerror", None) != -2147417850:
            raise


def co_task_mem_free(ptr) -> None:
    _ole32.CoTaskMemFree(ctypes.cast(ptr, c_void_p))


def create_enumerator() -> IMMDeviceEnumerator:
    return comtypes.CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, CLSCTX_INPROC_SERVER)


def get_default_endpoint(flow: int = eRender, role: int = eConsole, enumerator: IMMDeviceEnumerator | None = None) -> IMMDevice:
    enumerator = enumerator or create_enumerator()
    return enumerator.GetDefaultAudioEndpoint(flow, role)


def activate(device: IMMDevice, iface, iid: GUID | None = None):
    """device.Activate(iid) -> QueryInterface'd `iface` pointer."""
    unk = device.Activate(iid or iface._iid_, CLSCTX_ALL, None)
    return unk.QueryInterface(iface)


def get_service(client: IAudioClient, iface):
    """IAudioClient::GetService(iface._iid_) -> `iface` pointer (client must be Initialized)."""
    unk = client.GetService(iface._iid_)
    return unk.QueryInterface(iface)


def device_id(device: IMMDevice) -> str:
    return device.GetId()


def device_friendly_name(device: IMMDevice) -> str | None:
    try:
        store = device.OpenPropertyStore(STGM_READ)
        pv = store.GetValue(byref(PKEY_Device_FriendlyName))
        try:
            return pv.u.pwszVal if pv.vt == VT_LPWSTR else None
        finally:
            _ole32.PropVariantClear(byref(pv))
    except comtypes.COMError:
        return None


def waveformat_info(ptr) -> dict:
    """Decode a WAVEFORMATEX* (possibly really WAVEFORMATEXTENSIBLE) into a dict."""
    f = ptr.contents
    info = {
        "format_tag": int(f.wFormatTag),
        "channels": int(f.nChannels),
        "sample_rate": int(f.nSamplesPerSec),
        "bits_per_sample": int(f.wBitsPerSample),
        "block_align": int(f.nBlockAlign),
        "is_float": f.wFormatTag == WAVE_FORMAT_IEEE_FLOAT,
        "valid_bits": int(f.wBitsPerSample),
    }
    if f.wFormatTag == WAVE_FORMAT_EXTENSIBLE and f.cbSize >= 22:
        ext = ctypes.cast(ptr, POINTER(WAVEFORMATEXTENSIBLE)).contents
        info["is_float"] = ext.SubFormat == KSDATAFORMAT_SUBTYPE_IEEE_FLOAT
        info["valid_bits"] = int(ext.wValidBitsPerSample)
        info["channel_mask"] = int(ext.dwChannelMask)
        info["subformat"] = str(ext.SubFormat)
    return info


def hns_to_s(hns: int) -> float:
    return hns / 1e7
