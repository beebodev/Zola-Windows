"""Refuse a Hermes home that is not inside the process temp folder.

A probe sets HERMES_HOME to a new folder under the temp directory, checks
that the resolved path is inside that directory, and stops if it is not.
PowerShell's ``$HOME`` is the Windows user profile and is never a path variable.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def assert_temp_home(path: Path) -> Path:
    """Return the resolved home, or raise when it sits outside the temp folder."""
    home = Path(path).resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    home_key = os.path.normcase(str(home))
    temp_key = os.path.normcase(str(temp))
    if home_key != temp_key and not home_key.startswith(temp_key + os.sep):
        raise RuntimeError("refusing a hermes home outside the temp folder")
    return home


def install_temp_home_guard() -> None:
    """Memory tests that open a store outside the temp folder fail closed."""
    import store as store_mod

    current = store_mod.open_store
    if getattr(current, "_temp_home_guard", False):
        return

    def guarded(hermes_home, *args, **kwargs):
        assert_temp_home(hermes_home)
        return current(hermes_home, *args, **kwargs)

    guarded._temp_home_guard = True  # type: ignore[attr-defined]
    store_mod.open_store = guarded
