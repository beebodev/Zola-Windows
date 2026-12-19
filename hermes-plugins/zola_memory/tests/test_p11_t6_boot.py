"""P11-T6 boot copy. Discovery startup finishes, then that copy refuses calls.

Ordering evidence, Hermes pin 345cd2b: ``hermes serve`` reaches ``start_server``
only after ``discover_plugins()`` returns (``hermes_cli/main.py:2510`` then
``:2569``). ``register()`` is a direct call on that thread
(``hermes_cli/plugins_loader.py:315``), inside the discovery loop
(``hermes_cli/plugins.py:1320``). ``serve`` is not in ``_AGENT_COMMANDS``, so
the background discovery thread is not started (``hermes_cli/main.py:2721``
and ``:2775``).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
_PYTHON = _HERMES / ".venv" / "Scripts" / "python.exe"
_BOOT = "hermes_plugins.zola_memory"
_PROVIDER = "_hermes_user_memory.zola_memory__source_abcdef0123456789"

# One interpreter for every boot-copy check. Each job wipes the plugin modules
# and the process-wide log handlers first, so the assertions still see a fresh
# copy. The forget-race job aliases the bare module names only after that wipe.
_WORKER = {"proc": None}
_DRIVER = r"""
import gc, io, json, logging, os, sqlite3, sys, traceback
from contextlib import redirect_stderr, redirect_stdout

prefixes = (
    "hermes_plugins", "_hermes_user_memory", "read_common", "zola_memory",
    "store", "forget", "consolidate", "fact_index", "pending", "retrieve",
    "provider", "log", "world", "identity", "command_forward", "guards",
    "notebook", "journal",
)

def wipe():
    for name in list(sys.modules):
        if name in prefixes or any(name.startswith(p + ".") for p in prefixes):
            del sys.modules[name]
    for logger_name in ("zola_memory", "zola_workspace"):
        logger = logging.getLogger(logger_name)
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            try:
                handler.close()
            except Exception:
                pass

for raw in sys.stdin:
    raw = raw.strip()
    if not raw:
        continue
    job = json.loads(raw)
    wipe()
    if job.get("home"):
        os.environ["HERMES_HOME"] = job["home"]
    elif "HERMES_HOME" in os.environ:
        del os.environ["HERMES_HOME"]
    sys.argv = ["job", *job["argv"]]
    out = io.StringIO()
    err = io.StringIO()
    code = 0
    try:
        with redirect_stdout(out), redirect_stderr(err):
            ns = {"__name__": "__main__", "__builtins__": __builtins__}
            exec(compile(job["script"], job["name"], "exec"), ns)
    except SystemExit as exc:
        code = int(exc.code or 0)
    except Exception:
        code = 1
        err.write(traceback.format_exc())
    for logger_name in ("zola_memory", "zola_workspace"):
        logger = logging.getLogger(logger_name)
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            try:
                handler.close()
            except Exception:
                pass
    home = job.get("home") or ""
    if home:
        root = os.path.normcase(os.path.abspath(home))
        try:
            found = [obj for obj in gc.get_objects() if type(obj) is sqlite3.Connection]
        except Exception:
            found = []
        for obj in found:
            try:
                rows = obj.execute("PRAGMA database_list").fetchall()
            except Exception:
                continue
            if any(
                str(row[2] or "") and os.path.normcase(os.path.abspath(str(row[2]))).startswith(root)
                for row in rows
            ):
                try:
                    obj.close()
                except Exception:
                    pass
    sys.stdout.write("@@P11@@" + json.dumps({
        "code": code,
        "stdout": out.getvalue()[-4000:],
        "stderr": err.getvalue()[-4000:],
    }) + "\n")
    sys.stdout.flush()
"""


def _worker():
    proc = _WORKER["proc"]
    if proc is not None and proc.poll() is None:
        return proc
    proc = subprocess.Popen(
        [str(_PYTHON), "-u", "-c", _DRIVER],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        cwd=str(_MEMORY),
    )
    _WORKER["proc"] = proc
    return proc


def _run_job(name: str, script: str, argv: list, home: Path | None):
    proc = _worker()
    assert proc.stdin is not None and proc.stdout is not None
    proc.stdin.write(json.dumps({
        "name": name,
        "script": script,
        "argv": [str(item) for item in argv],
        "home": str(home) if home is not None else "",
    }) + "\n")
    proc.stdin.flush()
    while True:
        line = proc.stdout.readline()
        if not line:
            err = ""
            if proc.stderr is not None:
                err = proc.stderr.read()
            raise AssertionError(f"worker died during {name}\n{err[-2000:]}")
        if line.startswith("@@P11@@"):
            payload = json.loads(line[len("@@P11@@"):])
            return subprocess.CompletedProcess(
                [name], payload["code"], payload["stdout"], payload["stderr"],
            )

_SCRIPT = textwrap.dedent(
    r"""
    import gc
    import importlib.util
    import json
    import os
    import sqlite3
    import sys
    import threading
    import types
    from pathlib import Path

    home, memory, workspace, hermes, boot_name, provider_name = sys.argv[1:7]
    os.environ["HERMES_HOME"] = home
    sys.path[:0] = [hermes, workspace]

    def load(name, directory):
        parent_name, _, _leaf = name.rpartition(".")
        if parent_name and parent_name not in sys.modules:
            parent = types.ModuleType(parent_name)
            parent.__path__ = []
            parent.__package__ = parent_name
            sys.modules[parent_name] = parent
        spec = importlib.util.spec_from_file_location(
            name,
            str(Path(directory) / "__init__.py"),
            submodule_search_locations=[directory],
        )
        module = importlib.util.module_from_spec(spec)
        module.__package__ = name
        module.__path__ = [directory]
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module

    boot = load(boot_name, memory)
    before = threading.active_count()
    boot.register(None)
    after = threading.active_count()
    status = json.loads((Path(home) / "zola_memory" / "memory_status.json").read_text(encoding="utf-8"))
    db = str(Path(home) / "zola_memory" / "zola_memory.db")
    stamp = Path(db).stat().st_mtime_ns
    refused = 0
    try:
        sys.modules[boot_name + ".store"].open_store(Path(home))
    except boot.BootRetired:
        refused = 1
    try:
        sys.modules[boot_name + ".store"].open_store(Path(home))
    except boot.BootRetired:
        refused += 1
    log_path = Path(home) / "logs" / "zola_memory.log"
    log_text = log_path.read_text(encoding="utf-8") if log_path.is_file() else ""
    live = 0
    for obj in gc.get_objects():
        if not isinstance(obj, sqlite3.Connection):
            continue
        try:
            rows = obj.execute("PRAGMA database_list").fetchall()
        except sqlite3.Error:
            continue
        if any(str(row[2]) == db for row in rows):
            live += 1
    provider = load(provider_name, memory)
    import importlib
    fingerprints = importlib.import_module(provider_name + ".world.fingerprints")
    fingerprints.set_capture_home(Path(home))
    sys.path.insert(0, workspace)
    import read_common
    cross_plugin = importlib.import_module(provider_name + ".world.cross_plugin")
    guard = types.ModuleType("hermes_plugins.zola_workspace.guards")
    guard.evaluate_memory_taint = lambda *args, **kwargs: None
    sys.modules[guard.__name__] = guard
    boot_guard = types.ModuleType(boot_name + ".guards")
    boot_guard.evaluate_memory_taint = lambda *args, **kwargs: "boot"
    sys.modules[boot_guard.__name__] = boot_guard
    found_forget = read_common.memory_forget()
    found_guard = cross_plugin.resolve_memory_guard()
    boot_store = sys.modules[boot_name + ".store"]
    provider_store = sys.modules[provider_name + ".store"]
    provider_store.mark_forget_started()
    provider_marked = provider_store.forget_in_progress()
    boot_marked = bool(boot_store._FORGET_IN_PROGRESS)
    provider_store.mark_forget_finished()
    print(json.dumps({
        "threads": after - before,
        "ready": bool(status.get("ready")),
        "pid": status.get("startup_id") == str(os.getpid()),
        "refused": refused,
        "event": log_text.count("zola_memory.boot_retired"),
        "mtime": Path(db).stat().st_mtime_ns == stamp,
        "live": live,
        "forget": getattr(found_forget, "__name__", ""),
        "guard": getattr(found_guard, "__name__", ""),
        "locks": boot_store._PROCESS_LOCK is not provider_store._PROCESS_LOCK,
        "provider_marked": provider_marked,
        "boot_marked": boot_marked,
        "boot_name": boot.__name__,
    }))
    """
)


class OnceTests(unittest.TestCase):
    def test_provider_registers_once_and_second_startup_is_identical(self) -> None:
        script = textwrap.dedent(
            r"""
            import hashlib, importlib.util, json, os, sys, types
            from pathlib import Path
            home, memory, workspace, hermes, mode, boot_name, provider_name = sys.argv[1:8]
            os.environ["HERMES_HOME"] = home
            sys.path[:0] = [hermes, workspace]

            def load(name, directory):
                parent_name, _, _leaf = name.rpartition(".")
                if parent_name and parent_name not in sys.modules:
                    parent = types.ModuleType(parent_name)
                    parent.__path__ = []
                    parent.__package__ = parent_name
                    sys.modules[parent_name] = parent
                spec = importlib.util.spec_from_file_location(
                    name, str(Path(directory) / "__init__.py"), submodule_search_locations=[directory],
                )
                module = importlib.util.module_from_spec(spec)
                module.__package__ = name
                module.__path__ = [directory]
                sys.modules[name] = module
                spec.loader.exec_module(module)
                return module

            class Ctx:
                def __init__(self):
                    self.hooks, self.tools, self.providers = [], [], []
                    self.descriptions = {}
                def register_memory_provider(self, provider):
                    self.providers.append(type(provider).__name__)
                def register_hook(self, name, fn):
                    self.hooks.append(name + ":" + getattr(fn, "__name__", ""))
                def register_tool(self, **kwargs):
                    self.tools.append(kwargs.get("name"))
                    self.descriptions[kwargs.get("name")] = kwargs.get("description") or ""
                def _plugin_context(self):
                    class _PC:
                        llm = None
                    return _PC()

            ctx = Ctx()
            if mode == "both":
                boot = load(boot_name, memory)
                boot.register(ctx)
                after_boot = list(ctx.tools)
                after_boot_hooks = list(ctx.hooks)
                before = {
                    name: hashlib.sha256((Path(home) / "memories" / name).read_bytes()).hexdigest()
                    for name in ("USER.md", "MEMORY.md")
                }
                provider = load(provider_name, memory)
                provider.register(ctx)
                after = {
                    name: hashlib.sha256((Path(home) / "memories" / name).read_bytes()).hexdigest()
                    for name in ("USER.md", "MEMORY.md")
                }
                log_text = (Path(home) / "logs" / "zola_memory.log").read_text(encoding="utf-8")
                imports = [line for line in log_text.splitlines() if "zola_memory.import " in line]
                print(json.dumps({
                    "hooks": ctx.hooks,
                    "after_boot_hooks": after_boot_hooks,
                    "tools": ctx.tools,
                    "after_boot": after_boot,
                    "descriptions": ctx.descriptions,
                    "providers": len(ctx.providers),
                    "same": before == after,
                    "second_import": imports[-1] if imports else "",
                    "agent": "run_agent" in sys.modules,
                }))
            else:
                provider = load(provider_name, memory)
                provider.register(ctx)
                print(json.dumps({"hooks": ctx.hooks, "tools": ctx.tools, "providers": len(ctx.providers)}))
            """
        )

        def run(mode: str, home: Path) -> dict:
            (home / "memories").mkdir(parents=True, exist_ok=True)
            (home / "memories" / "USER.md").write_text("alpha\n", encoding="utf-8")
            (home / "memories" / "MEMORY.md").write_text("beta\n", encoding="utf-8")
            (home / "config.yaml").write_text(
                "agent:\n  disabled_toolsets: [memory]\n",
                encoding="utf-8",
            )
            completed = _run_job(
                "once-" + mode,
                script,
                [str(home), str(_MEMORY), str(_MEMORY.parent / "zola_workspace"), str(_HERMES), mode, _BOOT, _PROVIDER],
                home,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr[-2000:])
            return json.loads(completed.stdout.strip().splitlines()[-1])

        with tempfile.TemporaryDirectory() as base_tmp, tempfile.TemporaryDirectory() as both_tmp:
            base = run("provider", Path(base_tmp))
            both = run("both", Path(both_tmp))
        expected_hooks = [
            "pre_llm_call:forward_time_context",
            "pre_llm_call:forward_adapter",
            "on_session_end:forward_session_end",
            "post_tool_call:forward_post_tool",
            "pre_tool_call:forward_pre_tool",
            "transform_tool_result:forward_transform",
            "post_llm_call:forward_post_llm",
        ]
        self.assertEqual(base["hooks"], [])
        self.assertEqual(both["after_boot_hooks"], expected_hooks)
        self.assertEqual(both["hooks"], expected_hooks)
        self.assertEqual(base["tools"], [])
        self.assertEqual(
            both["after_boot"],
            ["zola_save", "zola_kept_today", "zola_undo", "zola_forget_scope"],
        )
        self.assertEqual(both["tools"], both["after_boot"])
        approved = {
            "zola_save": "14d2a925e1fc4352b5a9e3bba4e5d394ab1de5f560a09029b455b38c0d5582f9",
            "zola_kept_today": "ef557cd6b300d8f3c953727d67597a4659ef286f12293c99beaf11bfc28466d9",
            "zola_undo": "ebf5d1fa3d4ddec0a6e64e620783a6f38ff78f33036addcd1d3584f713413e65",
            "zola_forget_scope": "a9597841c2fd0f5d4ed55da24ad7b96855f5009ee8e9ef0a4a4f835d0ab01a13",
        }
        for name, digest in approved.items():
            self.assertEqual(
                __import__("hashlib").sha256(both["descriptions"][name].encode()).hexdigest(),
                digest,
            )
        self.assertEqual(both["providers"], 1)
        self.assertEqual(base["providers"], 1)
        self.assertTrue(both["same"])
        self.assertIn("imported=0", both["second_import"])
        self.assertIn("reason=already", both["second_import"])
        self.assertFalse(both["agent"])


class ResolverTests(unittest.TestCase):
    def test_boot_copy_is_not_an_ambiguity_and_a_real_one_fails_closed(self) -> None:
        script = textwrap.dedent(
            r"""
            import importlib, importlib.util, json, os, sys, types
            from pathlib import Path
            home, memory, workspace, hermes, boot_name, provider_name = sys.argv[1:7]
            os.environ["HERMES_HOME"] = home
            sys.path[:0] = [hermes, workspace]

            def load(name, directory):
                parent_name, _, _leaf = name.rpartition(".")
                if parent_name and parent_name not in sys.modules:
                    parent = types.ModuleType(parent_name)
                    parent.__path__ = []
                    parent.__package__ = parent_name
                    sys.modules[parent_name] = parent
                spec = importlib.util.spec_from_file_location(
                    name, str(Path(directory) / "__init__.py"), submodule_search_locations=[directory],
                )
                module = importlib.util.module_from_spec(spec)
                module.__package__ = name
                module.__path__ = [directory]
                sys.modules[name] = module
                spec.loader.exec_module(module)
                return module

            boot = load(boot_name, memory)
            boot.register(None)
            provider = load(provider_name, memory)
            import read_common
            cross_plugin = importlib.import_module(provider_name + ".world.cross_plugin")
            guard = types.ModuleType("hermes_plugins.zola_workspace.guards")
            guard.evaluate_memory_taint = lambda *args, **kwargs: None
            sys.modules[guard.__name__] = guard
            normal_forget = read_common.memory_forget()
            normal_guard = cross_plugin.resolve_memory_guard()
            other = "_hermes_user_memory.zola_memory__source_bbbbbbbbbbbbbbbb"
            other_mod = load(other, memory)
            ambiguous_forget = read_common.memory_forget()
            guard2 = types.ModuleType("hermes_plugins.zola_workspace__source_0123456789abcdef.guards")
            guard2.evaluate_memory_taint = lambda *args, **kwargs: None
            sys.modules[guard2.__name__] = guard2
            ambiguous_guard = cross_plugin.resolve_memory_guard()
            notebook = importlib.import_module(provider_name + ".world.notebook")
            store = importlib.import_module(provider_name + ".store")
            conn = store.open_store(Path(home))
            try:
                saved = notebook.save_entry(conn, Path(home), "kept line", "ordinary")
            finally:
                store.release_lock(conn)
                conn.close()

            class _Proactive:
                def profile_db_path(self):
                    return str(Path(home) / "proactive.db")
                def connect(self, path):
                    class _Conn:
                        def close(self):
                            return None
                    return _Conn()

            workspace_mod = load("hermes_plugins.zola_workspace", workspace)
            workspace_mod._resume_forget_after_store_open(_Proactive())
            log_text = (Path(home) / "logs" / "zola_memory.log").read_text(encoding="utf-8")
            workspace_log = Path(home) / "logs" / "zola_workspace.log"
            workspace_text = workspace_log.read_text(encoding="utf-8") if workspace_log.is_file() else ""
            print(json.dumps({
                "normal_forget": getattr(normal_forget, "__name__", ""),
                "normal_guard": getattr(normal_guard, "__name__", ""),
                "ambiguous_forget": ambiguous_forget is None,
                "ambiguous_guard": ambiguous_guard is None,
                "save_reason": saved.get("reason"),
                "save_event": log_text.count("zola_memory.save_rule_unavailable"),
                "forget_event": workspace_text.count("zola_workspace.forget_resume_unavailable"),
                "boot_name": boot.__name__,
            }))
            """
        )
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "memories").mkdir()
            (home / "memories" / "USER.md").write_text("", encoding="utf-8")
            (home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
            (home / "config.yaml").write_text(
                "agent:\n  disabled_toolsets: [memory]\n",
                encoding="utf-8",
            )
            completed = _run_job(
                "resolver",
                script,
                [str(home), str(_MEMORY), str(_MEMORY.parent / "zola_workspace"), str(_HERMES), _BOOT, _PROVIDER],
                home,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr[-2500:] + completed.stdout[-1500:])
        payload = json.loads(completed.stdout.strip().splitlines()[-1])
        self.assertEqual(payload["normal_forget"], _PROVIDER + ".forget")
        self.assertEqual(payload["normal_guard"], "hermes_plugins.zola_workspace.guards")
        self.assertTrue(payload["ambiguous_forget"])
        self.assertTrue(payload["ambiguous_guard"])
        self.assertEqual(payload["save_reason"], "missing_about")
        self.assertEqual(payload["save_event"], 0)
        self.assertGreaterEqual(payload["forget_event"], 1)
        self.assertEqual(payload["boot_name"], _BOOT)


class FailureTests(unittest.TestCase):
    def test_failed_boot_stays_unready_until_a_later_startup_succeeds(self) -> None:
        script = textwrap.dedent(
            r"""
            import importlib.util, json, os, sys, types
            from pathlib import Path
            home, memory, workspace, hermes, boot_name, provider_name = sys.argv[1:7]
            os.environ["HERMES_HOME"] = home
            sys.path[:0] = [hermes, workspace]

            def load(name, directory):
                parent_name, _, _leaf = name.rpartition(".")
                if parent_name and parent_name not in sys.modules:
                    parent = types.ModuleType(parent_name)
                    parent.__path__ = []
                    parent.__package__ = parent_name
                    sys.modules[parent_name] = parent
                spec = importlib.util.spec_from_file_location(
                    name, str(Path(directory) / "__init__.py"), submodule_search_locations=[directory],
                )
                module = importlib.util.module_from_spec(spec)
                module.__package__ = name
                module.__path__ = [directory]
                sys.modules[name] = module
                spec.loader.exec_module(module)
                return module

            def status():
                return json.loads((Path(home) / "zola_memory" / "memory_status.json").read_text(encoding="utf-8"))

            class Ctx:
                def register_memory_provider(self, provider):
                    return None
                def register_hook(self, name, fn):
                    return None
                def register_tool(self, **kwargs):
                    return None
                def _plugin_context(self):
                    class _PC:
                        llm = None
                    return _PC()

            boot = load(boot_name, memory)
            boot.register(None)
            failed = status()
            provider = load(provider_name, memory)
            provider.register(Ctx())
            still = status()
            provider_obj = provider._provider
            try:
                provider_obj.initialize("sid", hermes_home=home)
            except Exception:
                pass
            after_init = status()
            memories = Path(home) / "memories"
            memories.unlink()
            memories.mkdir()
            (memories / "USER.md").write_text("", encoding="utf-8")
            (memories / "MEMORY.md").write_text("", encoding="utf-8")
            provider._reconcile_before_sessions()
            recovered = status()
            print(json.dumps({
                "boot_ready": failed.get("ready"),
                "boot_reason": failed.get("reason"),
                "provider_ready": still.get("ready"),
                "init_ready": after_init.get("ready"),
                "recovered_ready": recovered.get("ready"),
                "pid": recovered.get("startup_id") == str(os.getpid()),
                "agent": "run_agent" in sys.modules,
            }))
            """
        )
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "memories").write_text("not a directory", encoding="utf-8")
            (home / "config.yaml").write_text(
                "agent:\n  disabled_toolsets: [memory]\n",
                encoding="utf-8",
            )
            completed = _run_job(
                "failure",
                script,
                [str(home), str(_MEMORY), str(_MEMORY.parent / "zola_workspace"), str(_HERMES), _BOOT, _PROVIDER],
                home,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr[-2500:] + completed.stdout[-1500:])
        payload = json.loads(completed.stdout.strip().splitlines()[-1])
        self.assertFalse(payload["boot_ready"])
        self.assertNotEqual(payload["boot_reason"], "ok")
        self.assertFalse(payload["provider_ready"])
        self.assertFalse(payload["init_ready"])
        self.assertTrue(payload["recovered_ready"])
        self.assertTrue(payload["pid"])
        self.assertFalse(payload["agent"])


class LogHandlerTests(unittest.TestCase):
    def test_one_handler_and_one_line_with_both_copies(self) -> None:
        script = textwrap.dedent(
            r"""
            import importlib
            import importlib.util
            import json
            import logging
            import os
            import sys
            import types
            from pathlib import Path

            home, memory, workspace, hermes, boot_name, provider_name = sys.argv[1:7]
            os.environ["HERMES_HOME"] = home
            sys.path[:0] = [hermes, workspace]

            def load(name, directory):
                parent_name, _, _leaf = name.rpartition(".")
                if parent_name and parent_name not in sys.modules:
                    parent = types.ModuleType(parent_name)
                    parent.__path__ = []
                    parent.__package__ = parent_name
                    sys.modules[parent_name] = parent
                spec = importlib.util.spec_from_file_location(
                    name, str(Path(directory) / "__init__.py"), submodule_search_locations=[directory],
                )
                module = importlib.util.module_from_spec(spec)
                module.__package__ = name
                module.__path__ = [directory]
                sys.modules[name] = module
                spec.loader.exec_module(module)
                return module

            def file_handlers():
                logger = logging.getLogger("zola_memory")
                return [h for h in logger.handlers if isinstance(h, logging.FileHandler)]

            def flush():
                for handler in logging.getLogger("zola_memory").handlers:
                    handler.flush()

            def count(token):
                path = Path(home) / "logs" / "zola_memory.log"
                if not path.is_file():
                    return 0
                return path.read_text(encoding="utf-8").count(token)

            boot = load(boot_name, memory)
            boot.register(None)
            provider = load(provider_name, memory)
            provider_log = importlib.import_module(provider_name + ".log")
            boot_log = importlib.import_module(boot_name + ".log")
            provider_log.write_event("zola_memory.single_probe")
            flush()
            attached = len(file_handlers())
            lines = count("zola_memory.single_probe")
            boot_log.close_file_handler()
            boot_log.write_event("zola_memory.retired_probe")
            flush()
            retired_handlers = len(file_handlers())
            retired_lines = count("zola_memory.retired_probe")
            provider_log.write_event("zola_memory.provider_probe")
            flush()
            print(json.dumps({
                "handlers": attached,
                "lines": lines,
                "retired_handlers": retired_handlers,
                "retired_lines": retired_lines,
                "provider_handlers": len(file_handlers()),
                "provider_lines": count("zola_memory.provider_probe"),
            }))
            """
        )
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "memories").mkdir()
            (home / "memories" / "USER.md").write_text("", encoding="utf-8")
            (home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
            (home / "config.yaml").write_text(
                "agent:\n  disabled_toolsets: [memory]\n",
                encoding="utf-8",
            )
            completed = _run_job(
                "log",
                script,
                [str(home), str(_MEMORY), str(_MEMORY.parent / "zola_workspace"), str(_HERMES), _BOOT, _PROVIDER],
                home,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr[-2500:] + completed.stdout[-1500:])
        payload = json.loads(completed.stdout.strip().splitlines()[-1])
        self.assertEqual(payload["handlers"], 1, payload)
        self.assertEqual(payload["lines"], 1, payload)
        self.assertEqual(payload["retired_handlers"], 0, payload)
        self.assertEqual(payload["retired_lines"], 0, payload)
        self.assertEqual(payload["provider_handlers"], 1, payload)
        self.assertEqual(payload["provider_lines"], 1, payload)


class BootCopyTests(unittest.TestCase):
    def test_boot_register_retires_before_the_provider_copy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "memories").mkdir()
            (home / "memories" / "USER.md").write_text("", encoding="utf-8")
            (home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
            (home / "config.yaml").write_text(
                "agent:\n  disabled_toolsets: [memory]\n",
                encoding="utf-8",
            )
            completed = _run_job(
                "boot",
                _SCRIPT,
                [
                    str(home),
                    str(_MEMORY),
                    str(_MEMORY.parent / "zola_workspace"),
                    str(_HERMES),
                    _BOOT,
                    _PROVIDER,
                ],
                home,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr[-2000:] + completed.stdout[-2000:])
            payload = json.loads(completed.stdout.strip().splitlines()[-1])
        self.assertEqual(payload["threads"], 0)
        self.assertTrue(payload["ready"])
        self.assertTrue(payload["pid"])
        self.assertEqual(payload["refused"], 2)
        self.assertEqual(payload["event"], 1)
        self.assertTrue(payload["mtime"])
        self.assertEqual(payload["live"], 0)
        self.assertEqual(payload["forget"], _PROVIDER + ".forget")
        self.assertEqual(payload["guard"], "hermes_plugins.zola_workspace.guards")
        self.assertTrue(payload["locks"])
        self.assertTrue(payload["provider_marked"])
        self.assertFalse(payload["boot_marked"])
        self.assertEqual(payload["boot_name"], _BOOT)

    def test_forget_races_use_the_provider_copy(self) -> None:
        script = textwrap.dedent(
            f"""
            import importlib
            import importlib.util
            import sys
            import types
            import unittest
            from pathlib import Path
            memory = Path({str(_MEMORY)!r})
            hermes = Path({str(_HERMES)!r})
            workspace = memory.parent / "zola_workspace"
            sys.path[:0] = [str(memory), str(hermes), str(workspace)]
            boot_name = {_BOOT!r}
            provider_name = {_PROVIDER!r}

            def load(name, directory):
                parent_name, _, _leaf = name.rpartition(".")
                if parent_name and parent_name not in sys.modules:
                    parent = types.ModuleType(parent_name)
                    parent.__path__ = []
                    parent.__package__ = parent_name
                    sys.modules[parent_name] = parent
                spec = importlib.util.spec_from_file_location(
                    name, str(directory / "__init__.py"), submodule_search_locations=[str(directory)],
                )
                module = importlib.util.module_from_spec(spec)
                module.__package__ = name
                module.__path__ = [str(directory)]
                sys.modules[name] = module
                spec.loader.exec_module(module)
                return module

            boot = load(boot_name, memory)
            importlib.import_module(boot_name + ".store")
            boot._retire_boot_copy()
            load(provider_name, memory)
            for leaf in ("store", "forget", "consolidate", "fact_index", "pending", "retrieve", "provider", "log"):
                full = provider_name + "." + leaf
                if full not in sys.modules:
                    importlib.import_module(full)
                sys.modules[leaf] = sys.modules[full]
            suite = unittest.defaultTestLoader.loadTestsFromName(
                "tests.test_p11_t0_races.ForgetToolRaceTests"
            )
            result = unittest.TextTestRunner(verbosity=0).run(suite)
            raise SystemExit(0 if result.wasSuccessful() else 1)
            """
        )
        # The race module puts the plugin directory on sys.path. Seed the provider
        # names before that import so ``import forget`` is the provider copy.
        completed = _run_job("races", script, [], None)
        self.assertEqual(completed.returncode, 0, completed.stderr[-3000:] + completed.stdout[-2000:])


if __name__ == "__main__":
    unittest.main()
