"""Close a memory log file a surface call opened, before a test deletes its home."""

from __future__ import annotations

import sys


def close_memory_log() -> None:
    for mod in list(sys.modules.values()):
        if getattr(mod, "LOG_FILENAME", None) != "zola_memory.log":
            continue
        close = getattr(mod, "close_file_handler", None)
        if close is not None:
            close()
