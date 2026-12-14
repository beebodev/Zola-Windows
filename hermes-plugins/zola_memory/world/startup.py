"""Plugin-load order when the notebook cutover is on."""

from __future__ import annotations

import os
from pathlib import Path

try:
    from .. import forget
    from .. import log as memlog
    from .. import store
except ImportError:
    import forget
    import log as memlog
    import store

try:
    from . import notebook
    from . import notebook_import
except ImportError:
    from world import notebook, notebook_import


def run(hermes_home: Path, conn) -> dict:
    """Status false first, then recovery, journal, import, render, seal."""
    # P11-T6: a stale ready file must not match this process id.
    home = Path(hermes_home)
    startup_id = str(os.getpid())
    notebook.write_status(home, ready=False, startup_id=startup_id, reason="startup")
    try:
        forget.clear_pending_confirms(conn)
        forget.resume_recovery(conn)
        forget.replay_journal(conn, home)
        imported = notebook_import.run_import(conn, home)
        rendered = notebook.render(conn, home, startup_id=startup_id)
        if not rendered.get("ready"):
            memlog.write_event("zola_memory.startup", ok=False, reason=rendered.get("status") or "render")
            return {"ok": False, "import": imported, "render": rendered}
        if not notebook.seal_matches(conn, home):
            notebook.write_status(home, ready=False, startup_id=startup_id, reason="seal")
            memlog.write_event("zola_memory.startup", ok=False, reason="seal")
            return {"ok": False, "import": imported, "render": rendered, "reason": "seal"}
        memlog.write_event("zola_memory.startup", ok=True, reason="ready")
        return {"ok": True, "import": imported, "render": rendered}
    except Exception as exc:
        notebook.write_status(home, ready=False, startup_id=startup_id, reason="startup_failed")
        memlog.write_event("zola_memory.startup", ok=False, reason=type(exc).__name__)
        return {"ok": False, "reason": type(exc).__name__}
