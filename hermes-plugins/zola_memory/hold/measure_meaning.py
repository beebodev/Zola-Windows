"""One measurement of the frozen meaning corpus, plus one real tool-argument call.

Not a suite test. Uses the model access the memory plugin already has.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_PLUGINS = _MEMORY.parent
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
_OUT = Path(__file__).with_name("meaning_measure.json")


def main() -> int:
    home = Path(tempfile.mkdtemp(prefix="p11t7mean_"))
    plugins = home / "plugins"
    for name in ("zola_memory", "zola_workspace"):
        shutil.copytree(
            _PLUGINS / name,
            plugins / name,
            ignore=shutil.ignore_patterns("tests", "slowtests", "hold", "__pycache__", "*.pyc"),
        )
    (home / "memories").mkdir()
    (home / "memories" / "USER.md").write_text("", encoding="utf-8")
    (home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
    (home / "config.yaml").write_text(
        "agent:\n  disabled_toolsets: [memory]\n"
        "memory:\n  provider: zola_memory\n"
        "plugins:\n  enabled:\n    - zola_memory\n    - zola_workspace\n",
        encoding="utf-8",
    )
    os.environ["HERMES_HOME"] = str(home)
    sys.path.insert(0, str(_HERMES))
    os.chdir(home)
    from hermes_cli.plugins import discover_plugins
    from plugins.memory import load_memory_provider
    from run_agent import AIAgent
    from tui_gateway.server import _load_enabled_toolsets

    discover_plugins()
    agent = AIAgent(
        model="test-model",
        api_key="test",
        base_url="http://127.0.0.1:9/v1",
        provider="openrouter",
        max_iterations=1,
        quiet_mode=True,
        skip_context_files=True,
        skip_memory=False,
        platform="cli",
        enabled_toolsets=_load_enabled_toolsets("cli"),
        disabled_toolsets=["memory"],
    )
    live = agent._memory_manager._providers[0]
    load_memory_provider("zola_memory", register_skills=False)
    package = type(live).__module__.rsplit(".", 1)[0]
    import importlib
    import importlib.util
    meaning = importlib.import_module(package + ".world.meaning")
    corpus_file = Path(__file__).resolve().parent / "meaning_corpus.py"
    spec = importlib.util.spec_from_file_location("meaning_corpus", corpus_file)
    corpus = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(corpus)
    tools = importlib.import_module(package + ".world.memory_tools")
    meaning.set_checker_for_tests(None)
    started = time.perf_counter()
    measured = meaning.measure(corpus.CORPUS)
    measured["elapsed_s"] = round(time.perf_counter() - started, 3)
    measured["wrong"] = [[row[0], row[1], row[2]] for row in measured["wrong"]]
    measured["missed"] = [[row[0], row[1], row[2]] for row in measured["missed"]]
    schema = next(item for item in tools.schemas() if item["name"] == "zola_save")
    allowed = set(schema["parameters"]["properties"])
    chosen = {}
    choose_error = ""
    try:
        import importlib
        access = importlib.import_module(package + ".llm_access")
        ctx = access.get_collector()
        if ctx is None:
            raise RuntimeError("no_collector")
        try:
            llm = ctx._plugin_context().llm
        except Exception as exc:
            raise RuntimeError("plugin_llm:" + type(exc).__name__) from exc
        if llm is None:
            raise RuntimeError("llm_is_none")
        result = llm.complete_structured(
            instructions=(
                "Choose arguments for the zola_save tool. "
                "said must be his exact words. who is the subject and what is the object. "
                "For a parent, who is the parent and what is the child. "
                "Reply with JSON only."
            ),
            input=[{"type": "text", "text": "Ruth is my mom."}],
            json_mode=True,
            timeout=meaning.TIMEOUT_S,
            max_tokens=200,
            temperature=0,
        )
        parsed = result.parsed if isinstance(result.parsed, dict) else {}
        if not parsed and result.text:
            parsed = json.loads(result.text)
        chosen = {key: value for key, value in parsed.items() if key in allowed}
        extra = sorted(set(parsed) - allowed)
    except Exception as exc:
        choose_error = str(exc)[:180]
        extra = []
    measured["tool_choice"] = {
        "keys": sorted(chosen),
        "extra_dropped": extra,
        "error": choose_error,
        "has_said": "said" in chosen,
        "resolved_sent": "resolved" in chosen,
    }
    _OUT.write_text(json.dumps(measured, indent=2), encoding="utf-8")
    print(json.dumps({
        "n": measured["n"],
        "answers": measured["answers"],
        "wrong_facts": measured["wrong_facts"],
        "missed_facts": measured["missed_facts"],
        "p50_s": measured["p50_s"],
        "p95_s": measured["p95_s"],
        "tool_choice": measured["tool_choice"],
        "out": str(_OUT),
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
