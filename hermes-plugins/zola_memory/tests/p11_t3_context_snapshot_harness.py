"""P11-T3 B1: compose-path snapshot harness (base @ 6b98519 vs tip adapter path)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
_BASE_COMMIT = "6b98519c913a3ebec241e000c8ac00f39ae77065"
_DESKTOP_SESSION_PLATFORM = "desktop"
_DESKTOP_TOOL_PLATFORM_EVIDENCE = (
    "hermes-agent/tui_gateway/server.py:_resolve_session_platform sets session platform "
    "to 'desktop' when HERMES_DESKTOP=1 (chat panel); "
    "_load_enabled_toolsets(session_platform) uses platform_toolsets.cli plus "
    "_gui_surface_toolsets('desktop') (project, desktop_ui)."
)
_ZOLA_MEMORY_CMDS_TOOLS = frozenset({"zola_save", "zola_kept_today", "zola_undo", "zola_forget_scope"})

TIME_LINE = "[Time: Mon Jun  9 12:00:00 2026]"
# One clock for the snapshot age. Base is re-captured at this instant; tip reads it too.
SNAPSHOT_CLOCK = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
WORKSPACE_LINE = ""
PERSON_ALPHA = "Person Alpha"
SUMMARY_ALPHA = "Person Alpha visited Vehicle 1."
INGRID_FULL = "Ingrid Vasquez-Holt"
INGRID_SUMMARY = "Ingrid Vasquez-Holt bought Vehicle 1."
PROBABLE = "[Probably about this person, not certain] "

_FENCE_INNER = re.compile(
    r"(?s)<memory-context>\n.*?\n\n(.*)\n</memory-context>"
)


def _sha(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _fingerprint_section(text: str) -> Dict[str, Any]:
    return {"sha256": _sha(text), "length": len(text or ""), "text": text or ""}


@dataclass
class ComposedSections:
    query: str
    time_line: str
    memory_inner: str
    workspace: str
    whole: str

    def as_fingerprints(self, *, include_text: bool = False) -> Dict[str, Any]:
        out = {
            "time": {"sha256": _sha(self.time_line), "length": len(self.time_line)},
            "memory_inner": {
                "sha256": _sha(self.memory_inner),
                "length": len(self.memory_inner),
            },
            "workspace": {"sha256": _sha(self.workspace), "length": len(self.workspace)},
            "whole": {"sha256": _sha(self.whole), "length": len(self.whole)},
        }
        if include_text:
            out["time"]["text"] = self.time_line
            out["memory_inner"]["text"] = self.memory_inner
            out["workspace"]["text"] = self.workspace
            out["whole"]["text"] = self.whole
        return out


def memory_inner_from_whole(whole: str) -> str:
    match = _FENCE_INNER.search(whole or "")
    if match:
        return match.group(1)
    return ""


def plugin_context_from_whole(whole: str, query: str) -> str:
    body = whole or ""
    prefix = (query or "") + "\n\n"
    if not body.startswith(prefix):
        return ""
    rest = body[len(prefix) :]
    match = _FENCE_INNER.search(rest)
    if match:
        rest = rest[: match.start()] + rest[match.end() :]
    return rest.strip("\n")


def split_plugin_sections(plugin: str) -> tuple[str, str, str]:
    parts = [part for part in (plugin or "").split("\n\n") if part != ""]
    if not parts:
        return "", "", ""
    time_line = parts[0] if parts[0].startswith("[Time:") else ""
    start = 1 if time_line else 0
    workspace = WORKSPACE_LINE
    memory_parts: List[str] = []
    for part in parts[start:]:
        if part == workspace:
            continue
        if part.startswith("[Time:"):
            time_line = part
            continue
        memory_parts.append(part)
    return time_line, "\n\n".join(memory_parts), workspace


def compose_base_turn(
    query: str,
    prefetch_raw: str,
    *,
    time_line: str = TIME_LINE,
    workspace: str = WORKSPACE_LINE,
) -> ComposedSections:
    from agent.turn_context import compose_user_api_content

    plugin = "\n\n".join(part for part in (time_line, workspace) if part)
    whole = compose_user_api_content(query, prefetch_raw or "", plugin) or query
    inner = prefetch_raw or ""
    if not inner and "<memory-context>" in (whole or ""):
        inner = memory_inner_from_whole(whole)
    return ComposedSections(
        query=query,
        time_line=time_line,
        memory_inner=inner,
        workspace=workspace or "",
        whole=whole or query,
    )


def compose_tip_turn(
    query: str,
    adapter_text: str,
    *,
    time_line: str = TIME_LINE,
    workspace: str = WORKSPACE_LINE,
) -> ComposedSections:
    from agent.turn_context import compose_user_api_content

    plugin_parts = [part for part in (time_line, adapter_text, workspace) if part]
    plugin = "\n\n".join(plugin_parts)
    whole = compose_user_api_content(query, "", plugin) or query
    return ComposedSections(
        query=query,
        time_line=time_line,
        memory_inner=adapter_text or "",
        workspace=workspace or "",
        whole=whole or query,
    )


def pin_snapshot_clock() -> None:
    import time_context

    time_context.set_clock_for_tests(lambda: SNAPSHOT_CLOCK, timezone=timezone.utc)


def unpin_snapshot_clock() -> None:
    import time_context

    time_context.set_clock_for_tests(None)


def _ensure_paths() -> None:
    for entry in (str(_HERMES), str(_WORKSPACE), str(_MEMORY)):
        while entry in sys.path:
            sys.path.remove(entry)
    sys.path.insert(0, str(_HERMES))
    sys.path.insert(0, str(_WORKSPACE))
    sys.path.insert(0, str(_MEMORY))


def _open_store(home: Path):
    _ensure_paths()
    import store

    return store.open_store(home)


def _seed_recall(conn, forget) -> None:
    import consolidate

    entity = consolidate._upsert_entity(conn, None, PERSON_ALPHA, "person", None)
    episode_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO episodes (id, summary, event_time, open_items_json, source_user_time) "
        "VALUES (?, ?, ?, ?, ?)",
        (episode_id, SUMMARY_ALPHA, "2026-06-01", "[]", "2026-06-01T12:00:00Z"),
    )
    conn.execute(
        "INSERT OR IGNORE INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
        (episode_id, entity),
    )
    conn.commit()
    forget._origin_override = True


def _seed_first_name(conn, forget) -> None:
    import consolidate

    entity = consolidate._upsert_entity(conn, None, INGRID_FULL, "person", None)
    episode_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO episodes (id, summary, event_time, open_items_json, source_user_time) "
        "VALUES (?, ?, ?, ?, ?)",
        (episode_id, INGRID_SUMMARY, "2026-06-01", "[]", "2026-06-01T12:00:00Z"),
    )
    conn.execute(
        "INSERT OR IGNORE INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
        (episode_id, entity),
    )
    conn.commit()
    forget._origin_override = True


def build_scenario_sections(
    conn,
    *,
    mode: str,
    scenario: str,
    prefetch_fn: Callable[[str], str],
    adapter_fn: Callable[[str], str],
) -> ComposedSections:
    import forget

    if scenario == "recall":
        _seed_recall(conn, forget)
        query = f"What is {PERSON_ALPHA} up to?"
        prefetch = prefetch_fn(query)
        if mode == "base":
            return compose_base_turn(query, prefetch)
        return compose_tip_turn(query, adapter_fn(query))

    if scenario == "no_recall":
        forget._origin_override = True
        query = "What is unrelated topic Zebra about?"
        prefetch = prefetch_fn(query)
        if mode == "base":
            return compose_base_turn(query, prefetch)
        return compose_tip_turn(query, adapter_fn(query))

    if scenario == "first_name":
        _seed_first_name(conn, forget)
        query = "What's Ingrid up to?"
        prefetch = prefetch_fn(query)
        if mode == "base":
            return compose_base_turn(query, prefetch)
        return compose_tip_turn(query, adapter_fn(query))

    if scenario == "replay_turn2":
        _seed_recall(conn, forget)
        query1 = f"What is {PERSON_ALPHA} up to?"
        prefetch1 = prefetch_fn(query1)
        base1 = compose_base_turn(query1, prefetch1)
        query2 = "follow up"
        if mode == "base":
            return compose_base_turn(query2, prefetch1)
        return compose_tip_turn(query2, adapter_fn(query1))

    raise ValueError(f"unknown scenario {scenario!r}")


def strip_probable_prefixes(text: str) -> str:
    return (text or "").replace(PROBABLE, "")


def assert_tip_matches_base_rules(
    base: Dict[str, Any],
    tip: ComposedSections,
    scenario: str,
) -> None:
    base_time = base["sections"]["time"]["text"]
    base_workspace = base["sections"]["workspace"]["text"]
    base_inner = base["sections"]["memory_inner"]["text"]
    base_whole = base["sections"]["whole"]["text"]

    if scenario == "no_recall":
        if tip.whole != base_whole:
            raise AssertionError(
                f"no_recall whole mismatch base_len={len(base_whole)} tip_len={len(tip.whole)}"
            )
        return

    if tip.time_line != base_time:
        raise AssertionError("time section differs from base fixture")
    if tip.workspace != base_workspace:
        raise AssertionError("workspace section differs from base fixture")

    if scenario == "first_name":
        if not (base_inner or "").strip():
            if not (tip.memory_inner or "").strip():
                return
            if PROBABLE in tip.memory_inner and INGRID_SUMMARY in tip.memory_inner:
                return
            raise AssertionError("first_name tip recall missing approved probable marker")
        if strip_probable_prefixes(tip.memory_inner) != strip_probable_prefixes(base_inner):
            raise AssertionError("first_name memory inner differs beyond probable prefix")
        return

    from world.assembler import EPISODE_HEADING

    marked = base_inner
    if (base_inner or "").strip():
        marked = EPISODE_HEADING + "\n" + base_inner
    if tip.memory_inner != marked:
        raise AssertionError("memory inner text differs from base fixture")

    expected = compose_tip_turn(
        tip.query,
        marked,
        time_line=base_time,
        workspace=base_workspace,
    )
    if tip.whole != expected.whole:
        raise AssertionError(
            "tip whole is not base memory relocated after time (fence removed)"
        )


def _profile_config(home: Path) -> dict:
    import yaml

    cfg_path = Path(home) / "config.yaml"
    if cfg_path.is_file():
        return yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    return {}


def _desktop_enabled_toolsets(config: dict) -> List[str]:
    from hermes_cli.tools_config import _get_platform_tools

    cli_toolsets = _get_platform_tools(config, "cli", include_default_mcp_servers=True)
    surface = {"project", "desktop_ui"}
    return sorted(set(cli_toolsets) | surface)


def _plugin_tool_names(enabled_toolsets: Sequence[str]) -> List[str]:
    enabled = set(enabled_toolsets)
    names: List[str] = []
    if "zola_workspace" in enabled:
        names.append("workspace_status")
    if "zola_tools" in enabled:
        names.append("calculate")
    return names


def _memory_provider_tool_names() -> List[str]:
    from provider import ZolaMemoryProvider

    names: List[str] = []
    for raw in ZolaMemoryProvider().get_tool_schemas() or []:
        if isinstance(raw, dict) and raw.get("name"):
            names.append(str(raw["name"]))
    return names


def _resolve_dev_tool_names_impl():
    """Resolve tools for HERMES_HOME. The caller sets that home; this does not pick a profile."""
    _ensure_paths()
    home = Path(os.environ.get("HERMES_HOME") or "")
    if not home.is_dir():
        raise RuntimeError("HERMES_HOME must be the profile directory under test")
    from hermes_cli.plugins import discover_plugins
    from model_tools import _clear_tool_defs_cache, get_tool_definitions

    _clear_tool_defs_cache()
    discover_plugins(force=True)
    config = _profile_config(home)
    disabled = (config.get("agent") or {}).get("disabled_toolsets") or []
    enabled = _desktop_enabled_toolsets(config)
    defs = get_tool_definitions(
        enabled_toolsets=enabled,
        disabled_toolsets=disabled,
        quiet_mode=True,
    )
    described: dict = {}
    names = set()
    for item in defs:
        if not isinstance(item, dict):
            continue
        function = item.get("function") or {}
        name = str(function.get("name") or "")
        if not name:
            continue
        names.add(name)
        described[name] = str(function.get("description") or "")
    names.update(_plugin_tool_names(enabled))
    if "memory" in enabled:
        names.update(_memory_provider_tool_names())
    if "vision" in enabled:
        names.add("vision_analyze")
    # Dev setting: the memory toolset is off, and these three are offered instead.
    if "memory" in {str(item) for item in disabled}:
        from world.memory_tools import schemas

        for spec in schemas():
            name = str(spec["name"])
            names.add(name)
            described[name] = str(spec.get("description") or "")
    return sorted(names), described


def resolve_profile_tools(home: Path) -> tuple:
    """Tool names and descriptions for one profile directory. Does not read a machine profile."""
    import json
    import subprocess

    venv_py = _HERMES / ".venv" / "Scripts" / "python.exe"
    python = str(venv_py) if venv_py.is_file() else sys.executable
    env = os.environ.copy()
    env["HERMES_HOME"] = str(home)
    env["PYTHONPATH"] = os.pathsep.join([str(_HERMES), str(_WORKSPACE), str(_MEMORY)])
    script = (
        "import json; "
        "from tests.p11_t3_context_snapshot_harness import _resolve_dev_tool_names_impl; "
        "names, described = _resolve_dev_tool_names_impl(); "
        "print(json.dumps({'names': names, 'descriptions': described}))"
    )
    out = subprocess.check_output(
        [python, "-c", script],
        cwd=str(_MEMORY),
        env=env,
        text=True,
    )
    payload = json.loads(out.strip().splitlines()[-1])
    return list(payload["names"]), dict(payload["descriptions"])


def resolve_dev_tool_names(home: Path) -> List[str]:
    names, _described = resolve_profile_tools(home)
    return names


def resolve_dev_tool_descriptions(home: Path) -> dict:
    _names, described = resolve_profile_tools(home)
    return described


def _capture_scenario_base(key: str, home: Path) -> Dict[str, Any]:
    _ensure_paths()
    from provider import ZolaMemoryProvider

    conn = _open_store(home)
    provider = ZolaMemoryProvider()
    provider._conn = conn
    provider._platform = "tui"
    provider._parent_session_id = ""
    sections = build_scenario_sections(
        conn,
        mode="base",
        scenario=key,
        prefetch_fn=lambda q: provider.prefetch(q),
        adapter_fn=lambda _q: "",
    )
    conn.close()
    return {"query": sections.query, "sections": sections.as_fingerprints(include_text=True)}


def capture_base_fixture(out_path: Path) -> Dict[str, Any]:
    import tempfile

    scenarios = {}
    for key in ("recall", "no_recall", "first_name", "replay_turn2"):
        home = Path(tempfile.mkdtemp(prefix=f"p11t3snap_{key}_"))
        os.environ["HERMES_HOME"] = str(home)
        scenarios[key] = _capture_scenario_base(key, home)
    payload = {
        "base_commit": _BASE_COMMIT,
        "time_line": TIME_LINE,
        "workspace_line": WORKSPACE_LINE,
        "scenarios": scenarios,
        "tool_names": resolve_dev_tool_names(Path(os.environ["HERMES_HOME"])),
        "tool_resolution": {
            "session_platform": _DESKTOP_SESSION_PLATFORM,
            "evidence": _DESKTOP_TOOL_PLATFORM_EVIDENCE,
        },
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def capture_tip_sections() -> Dict[str, ComposedSections]:
    pin_snapshot_clock()
    try:
        return _capture_tip_sections()
    finally:
        unpin_snapshot_clock()


def _capture_tip_sections() -> Dict[str, ComposedSections]:
    import tempfile

    from world import interface

    out: Dict[str, ComposedSections] = {}

    for key in ("recall", "no_recall", "first_name", "replay_turn2"):
        home = Path(tempfile.mkdtemp(prefix=f"p11t3tip_{key}_"))
        os.environ["HERMES_HOME"] = str(home)
        conn = _open_store(home)

        def adapter(q: str, _conn=conn) -> str:
            payload = interface.read_context(
                _conn,
                "hermes_turn",
                "conversation",
                q,
                platform="tui",
            )
            return str(payload.get("text") or "")

        out[key] = build_scenario_sections(
            conn,
            mode="tip",
            scenario=key,
            prefetch_fn=lambda _q: "",
            adapter_fn=adapter,
        )
        conn.close()
    return out


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--write-fixture",
        type=Path,
        help="Write base fingerprints JSON (run from base worktree with provider.prefetch)",
    )
    args = parser.parse_args()
    if not args.write_fixture:
        print("use --write-fixture PATH", file=sys.stderr)
        return 2
    capture_base_fixture(args.write_fixture)
    print(f"wrote {args.write_fixture}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())