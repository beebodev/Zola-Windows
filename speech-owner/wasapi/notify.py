# IMMNotificationClient registration for capture endpoint recovery.
"""Watch default-input state. The ListenRuntime also polls every MIC_REOPEN_S."""

from __future__ import annotations

import ctypes
from ctypes.wintypes import DWORD

import comtypes
from comtypes import COMMETHOD, GUID, HRESULT, IUnknown

from . import comdefs as C

IID_IMMNotificationClient = GUID("{7991EEC9-7E89-4D85-8390-6C703CEC60C0}")
DEVICE_STATE_ACTIVE = 0x00000001


class IMMNotificationClient(IUnknown):
    _iid_ = IID_IMMNotificationClient
    _methods_ = [
        COMMETHOD(
            [],
            HRESULT,
            "OnDeviceStateChanged",
            (["in"], ctypes.c_wchar_p, "pwstrDeviceId"),
            (["in"], DWORD, "dwNewState"),
        ),
        COMMETHOD([], HRESULT, "OnDeviceAdded", (["in"], ctypes.c_wchar_p, "pwstrDeviceId")),
        COMMETHOD([], HRESULT, "OnDeviceRemoved", (["in"], ctypes.c_wchar_p, "pwstrDeviceId")),
        COMMETHOD(
            [],
            HRESULT,
            "OnDefaultDeviceChanged",
            (["in"], ctypes.c_int, "flow"),
            (["in"], ctypes.c_int, "role"),
            (["in"], ctypes.c_wchar_p, "pwstrDefaultDeviceId"),
        ),
        COMMETHOD(
            [],
            HRESULT,
            "OnPropertyValueChanged",
            (["in"], ctypes.c_wchar_p, "pwstrDeviceId"),
            (["in"], C.PROPERTYKEY, "key"),
        ),
    ]


class EndpointNotify(comtypes.COMObject):
    _com_interfaces_ = [IMMNotificationClient]

    def __init__(self, on_available):
        super().__init__()
        self._on_available = on_available

    def OnDeviceStateChanged(self, this, device_id, new_state):
        if int(new_state) == DEVICE_STATE_ACTIVE and self._on_available is not None:
            self._on_available("state", str(device_id or ""))
        return 0

    def OnDeviceAdded(self, this, device_id):
        del device_id
        return 0

    def OnDeviceRemoved(self, this, device_id):
        del device_id
        return 0

    def OnDefaultDeviceChanged(self, this, flow, role, device_id):
        if int(flow) == C.eCapture and self._on_available is not None:
            self._on_available("default", str(device_id or ""))
        return 0

    def OnPropertyValueChanged(self, this, device_id, key):
        del device_id, key
        return 0


class DeviceWatcher:
    """Registers IMMNotificationClient. Failures leave the 2 s poll as the only path."""

    def __init__(self, on_available):
        self._client = EndpointNotify(on_available)
        self._enum = None
        self._registered = False

    def start(self) -> bool:
        try:
            C.com_init_thread()
            self._enum = C.create_enumerator()
            self._enum.RegisterEndpointNotificationCallback(self._client)
            self._registered = True
            return True
        except Exception:
            self._registered = False
            return False

    def stop(self) -> None:
        if not self._registered or self._enum is None:
            return
        try:
            self._enum.UnregisterEndpointNotificationCallback(self._client)
        except Exception:
            pass
        self._registered = False
