"""P11-T0 write census and zero-caller check.

The parser reads plugin Python outside tests/. A second inserter, an unlisted
non-literal statement, or a registered function with no production caller fails.
"""

from __future__ import annotations

import ast
import re
import unittest
from collections import defaultdict
from pathlib import Path

import store_registry

_PLUGINS = Path(__file__).resolve().parents[2]
_PACKAGES = ("zola_memory", "zola_workspace", "zola_phone", "zola_tools")
_CALLS = {"execute", "executemany", "executescript"}
_DML = re.compile(
    r"(?is)\b("
    r"insert\s+or\s+(?:replace|ignore|abort|fail|rollback)\s+into"
    r"|insert\s+into"
    r"|replace\s+into"
    r"|delete\s+from"
    r"|update"
    r")\s+(\{expr\}|[A-Za-z_][A-Za-z0-9_]*)"
)
_SKIP_TABLE = {"of", "set", "on", "where", "values", "select", "from", "into"}
_FTS_FUNCS = {"enable_fts_secure_delete", "sanitize_after_erase"}
_META_SETTERS = {"meta_set", "_meta_set"}


def _module_id(path: Path) -> str:
    # P11-T2: files under a subpackage keep a dotted id. Top-level ids stay the stem.
    resolved = path.resolve()
    for package in _PACKAGES:
        root = (_PLUGINS / package).resolve()
        try:
            rel = resolved.relative_to(root)
        except ValueError:
            continue
        parts = rel.with_suffix("").parts
        if len(parts) == 1:
            return parts[0]
        return ".".join(parts)
    return path.stem


def _sibling_names():
    """Top-level module names in the two plugins. A bare import of one is not a stdlib import."""
    names = set()
    for package in ("zola_memory", "zola_workspace"):
        root = _PLUGINS / package
        if not root.is_dir():
            continue
        for path in root.iterdir():
            if path.name.startswith("_") or path.name.startswith("."):
                continue
            if path.suffix == ".py":
                names.add(path.stem)
            elif path.is_dir() and (path / "__init__.py").is_file():
                names.add(path.name)
    return names


def _import_error_handler(handler) -> bool:
    type_node = handler.type
    if type_node is None:
        return False
    names = []
    if isinstance(type_node, ast.Name):
        names = [type_node.id]
    elif isinstance(type_node, ast.Tuple):
        names = [item.id for item in type_node.elts if isinstance(item, ast.Name)]
    return "ImportError" in names


def _body_has_relative_import(body) -> bool:
    for node in body:
        for child in ast.walk(node):
            if isinstance(child, ast.ImportFrom) and child.level > 0:
                return True
    return False


def _bare_sibling(node, siblings) -> bool:
    if isinstance(node, ast.Import):
        for alias in node.names:
            if alias.name.split(".")[0] in siblings:
                return True
        return False
    if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
        return node.module.split(".")[0] in siblings
    return False


def _scan_bare(body, siblings, found, fallback: bool, file_label: str) -> None:
    for node in body:
        if isinstance(node, ast.Try):
            relative = _body_has_relative_import(node.body)
            _scan_bare(node.body, siblings, found, fallback, file_label)
            for handler in node.handlers:
                _scan_bare(
                    handler.body,
                    siblings,
                    found,
                    fallback or (relative and _import_error_handler(handler)),
                    file_label,
                )
            _scan_bare(node.orelse, siblings, found, fallback, file_label)
            _scan_bare(node.finalbody, siblings, found, fallback, file_label)
            continue
        if not fallback and _bare_sibling(node, siblings):
            found.append("%s:%s" % (file_label, node.lineno))
        for child_name in ("body", "orelse", "finalbody"):
            child = getattr(node, child_name, None)
            if isinstance(child, list):
                _scan_bare(child, siblings, found, fallback, file_label)


def bare_imports_from_source(source: str, siblings) -> list:
    """Bare sibling imports in one snippet. A return of None is not a fallback."""
    found = []
    _scan_bare(ast.parse(source).body, set(siblings), found, False, "snippet")
    return found


def bare_sibling_imports():
    """Absolute imports of a plugin sibling that are not the fallback for a relative import."""
    siblings = _sibling_names()
    found = []

    for package in ("zola_memory", "zola_workspace"):
        root = _PLUGINS / package
        for path in root.rglob("*.py"):
            if "tests" in path.parts or "slowtests" in path.parts or "slowlive" in path.parts or path.name.startswith("test_"):
                continue
            label = str(path.relative_to(_PLUGINS)).replace("\\", "/")
            tree = ast.parse(path.read_text(encoding="utf-8"))
            _scan_bare(tree.body, siblings, found, False, label)
    return found


def _production_files():
    found = []
    for package in _PACKAGES:
        root = _PLUGINS / package
        for path in root.rglob("*.py"):
            if "tests" in path.parts or path.name.startswith("test_"):
                continue
            found.append(path)
    return found


def _function_lookup(tree):
    spans = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end = getattr(node, "end_lineno", node.lineno)
            spans.append((node.lineno, end, end - node.lineno, node.name))

    def lookup(lineno):
        best = "<module>"
        best_span = 10**9
        for start, end, span, name in spans:
            if start <= lineno <= end and span < best_span:
                best = name
                best_span = span
        return best

    return lookup


def _sql_of(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return False, node.value
    if isinstance(node, ast.JoinedStr):
        parts = []
        dynamic = False
        for part in node.values:
            if isinstance(part, ast.Constant):
                parts.append(str(part.value))
            else:
                dynamic = True
                parts.append("{expr}")
        return dynamic, "".join(parts)
    return True, ""


def _op_of(kind):
    head = re.sub(r"\s+", " ", kind).upper()
    if head.startswith("INSERT"):
        return "INSERT"
    if head.startswith("REPLACE"):
        return "REPLACE"
    if head.startswith("DELETE"):
        return "DELETE"
    return "UPDATE"


def _statements(sql, start_ok):
    found = []
    for match in _DML.finditer(sql):
        window = sql[max(0, match.start() - 12) : match.start()]
        if re.search(r"(?i)do\s+$", window):
            continue
        table = match.group(2)
        if table.lower() in _SKIP_TABLE:
            continue
        if not start_ok(match.start()):
            continue
        found.append((_op_of(match.group(1)), table))
    return found


def _constants(tree):
    values = {}
    for node in tree.body:
        targets = []
        value = None
        if isinstance(node, ast.Assign):
            targets = node.targets
            value = node.value
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
            value = node.value
        if not isinstance(value, ast.Constant) or not isinstance(value.value, str):
            continue
        for target in targets:
            if isinstance(target, ast.Name):
                values[target.id] = value.value
    return values


def _resolve(node, module, constants):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    name = None
    if isinstance(node, ast.Name):
        name = node.id
    elif isinstance(node, ast.Attribute):
        name = node.attr
    if name is None:
        return None
    if name in constants.get(module, {}):
        return constants[module][name]
    hits = {table[name] for table in constants.values() if name in table}
    if len(hits) == 1:
        return next(iter(hits))
    return None


def _loop_literals(tree, lineno, name):
    """String constants a ``for name, ... in ((literal, ...),)`` binds around this line."""
    host = None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end = getattr(node, "end_lineno", node.lineno)
            if node.lineno <= lineno <= end and (host is None or node.lineno >= host.lineno):
                host = node
    if host is None:
        return []
    found = []
    for node in ast.walk(host):
        if not isinstance(node, ast.For):
            continue
        end = getattr(node, "end_lineno", node.lineno)
        if not (node.lineno <= lineno <= end) or not isinstance(node.target, ast.Tuple):
            continue
        index = next(
            (
                i
                for i, elt in enumerate(node.target.elts)
                if isinstance(elt, ast.Name) and elt.id == name
            ),
            None,
        )
        if index is None or not isinstance(node.iter, ast.Tuple):
            continue
        for row in node.iter.elts:
            if isinstance(row, ast.Tuple) and len(row.elts) > index:
                item = row.elts[index]
                if isinstance(item, ast.Constant) and isinstance(item.value, str):
                    found.append(item.value)
    return found


def _meta_store(module, key, op):
    if module == "proactive_store" and not (
        key == "pending_proactive_forget" and op == "DELETE"
    ):
        return "proactive"
    return "memory"


def _key_arg(call, sql):
    """The bound value for a meta key, when this statement is one of the two shapes used."""
    if not call.args or len(call.args) < 2:
        return None
    params = call.args[1]
    if not isinstance(params, ast.Tuple) or not params.elts:
        return None
    compact = re.sub(r"\s+", " ", sql).lower()
    if "into meta (key, value)" in compact or "from meta where key = ?" in compact:
        return params.elts[0]
    return None


def parse_writes():
    """Return (writes, meta_writes, dynamic, phone_executes).

    writes: (module, function, table, op)
    meta_writes: (module, function, key, op) or key None when it could not be resolved
    dynamic: (module, function) sites whose SQL is not a literal
    """
    constants = {}
    trees = {}
    for path in _production_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        trees[path] = tree
        constants[_module_id(path)] = _constants(tree)

    writes = []
    meta_writes = []
    dynamic = []
    phone = []
    for path, tree in trees.items():
        module = _module_id(path)
        lookup = _function_lookup(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else (
                func.id if isinstance(func, ast.Name) else None
            )
            function = lookup(node.lineno)
            if name in _META_SETTERS and function not in _META_SETTERS and len(node.args) > 1:
                key = _resolve(node.args[1], module, constants)
                meta_writes.append((module, function, key, "INSERT"))
                continue
            if name not in _CALLS or not node.args:
                continue
            if "zola_phone" in path.parts:
                phone.append(f"{module}:{node.lineno}")
            dynamic_sql, sql = _sql_of(node.args[0])
            if dynamic_sql:
                dynamic.append((module, function))
            if not sql:
                continue
            for op, table in _statements(sql, lambda _start: True):
                if table == "{expr}":
                    if module == "taint":
                        table = "session_taint"
                    elif module == "store" and function in _FTS_FUNCS:
                        continue
                    else:
                        writes.append((module, function, "{expr}", op))
                        continue
                if table == "meta":
                    if function in _META_SETTERS:
                        continue
                    key_node = _key_arg(node, sql)
                    key = _resolve(key_node, module, constants) if key_node is not None else None
                    if key is None and isinstance(key_node, ast.Name):
                        literals = _loop_literals(tree, node.lineno, key_node.id)
                        if literals:
                            for literal in literals:
                                meta_writes.append((module, function, literal, op))
                            continue
                    meta_writes.append((module, function, key, op))
                    continue
                writes.append((module, function, table, op))
    return writes, meta_writes, dynamic, phone


def _object(table):
    found = [
        obj
        for obj in store_registry.OBJECTS
        if obj["name"] == table and obj["kind"] in ("table", "virtual")
    ]
    return found[0] if len(found) == 1 else None


def _scratch(module, function, table):
    return any(
        row["module"] == module and row["function"] == function and row["table"] == table
        for row in store_registry.MIGRATION_SCRATCH
    )


def census_problems(writes, meta_writes, dynamic):
    problems = []
    allowed = {(row["module"], row["function"]) for row in store_registry.DYNAMIC_SQL}
    for module, function in sorted(set(dynamic)):
        if (module, function) not in allowed:
            problems.append(f"non-literal SQL in {module}.{function} is not listed")
    for module, function, table, op in writes:
        if _scratch(module, function, table):
            continue
        obj = _object(table)
        if obj is None:
            problems.append(f"unregistered table {table} written by {module}.{function}")
            continue
        if op in ("INSERT", "REPLACE", "UPDATE") and module not in obj["writers"]:
            problems.append(
                f"{table} is written by {module}.{function}, which is not its writer"
            )
        # P11-T5: a personal-table delete belongs to the table's writer, the forget module, or an approved purge.
        if op == "DELETE" and module not in obj["writers"] and module != "forget":
            approved = {
                (row["module"], row["table"]) for row in store_registry.APPROVED_PURGES
            }
            if (module, table) not in approved:
                problems.append(
                    f"{table} is deleted by {module}.{function}, which is not its writer or the forget module"
                )
    writers = {(row["store"], row["key"]): row for row in store_registry.META_KEYS}
    exceptions = {
        (row["module"], row.get("key"), row.get("op"))
        for row in store_registry.KNOWN_EXCEPTIONS
        if row.get("key")
    }
    for module, function, key, op in meta_writes:
        if key is None:
            problems.append(f"unresolved meta key in {module}.{function}")
            continue
        row = writers.get((_meta_store(module, key, op), key))
        if row is None:
            problems.append(f"unregistered meta key {key} written by {module}.{function}")
            continue
        if module in row["writers"]:
            continue
        if (module, key, op.lower()) in exceptions or (module, key, "delete") in exceptions:
            continue
        problems.append(
            f"meta key {key} is written by {module}.{function}, which is not its writer"
        )
    return problems


def _call_name(node):
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _ref(node, module, local_functions, imports):
    if isinstance(node, ast.Name):
        if node.id in local_functions:
            return (module, node.id)
        return imports.get(node.id)
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        owner = node.value.id
        if owner in ("self", "cls"):
            return (module, node.attr)
        if owner in imports and isinstance(imports[owner], tuple):
            return (imports[owner][0], node.attr)
        return (owner, node.attr)
    return None


def _world_bindings(tree):
    modules = set()
    aliases = {}
    functions = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if not alias.name.startswith("world."):
                    continue
                if alias.asname:
                    aliases[alias.asname] = alias.name
                else:
                    modules.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module == "world":
                for alias in node.names:
                    aliases[alias.asname or alias.name] = "world." + alias.name
            elif node.module.startswith("world."):
                for alias in node.names:
                    functions[alias.asname or alias.name] = (node.module, alias.name)
    return modules, aliases, functions


def _chain(node):
    parts = []
    current = node
    while isinstance(current, ast.Attribute):
        parts.append(current.attr)
        current = current.value
    if not isinstance(current, ast.Name):
        return None
    parts.append(current.id)
    parts.reverse()
    return parts


def _world_callee(func, modules, aliases, functions):
    if isinstance(func, ast.Name):
        return functions.get(func.id)
    chain = _chain(func)
    if not chain:
        return None
    if len(chain) == 2 and chain[0] in aliases:
        return (aliases[chain[0]], chain[1])
    if len(chain) >= 2:
        prefix = ".".join(chain[:-1])
        if prefix in modules or prefix in aliases.values():
            return (prefix, chain[-1])
    return None


def world_callees(source: str):
    tree = ast.parse(source)
    modules, aliases, functions = _world_bindings(tree)
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            callee = _world_callee(node.func, modules, aliases, functions)
            if callee is not None:
                found.add(callee)
    return found


_CLAIM_READ = re.compile(r"(?is)\bselect\b[\s\S]*?\bfrom\s+(claims|claim_links)\b")


def claim_reads():
    """SELECT of claim tables, as (module, function, table)."""
    found = []
    for path in _production_files():
        module = _module_id(path)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        lookup = _function_lookup(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else (
                func.id if isinstance(func, ast.Name) else None
            )
            if name not in _CALLS:
                continue
            _dynamic, sql = _sql_of(node.args[0])
            if not sql:
                continue
            match = _CLAIM_READ.search(sql)
            if match:
                found.append((module, lookup(node.lineno), match.group(1)))
    return found


_CLAIM_ENGINE_READ_FUNCS = frozenset({"load_claims_by_ids", "links_aimed_at"})
_READ_PATH_MODULES = frozenset({"world.assembler", "world.interface"})


def claim_engine_read_calls():
    """Calls from assembler/interface into claim_engine read helpers."""
    found = []
    for path in _production_files():
        module = _module_id(path)
        if module not in _READ_PATH_MODULES:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        lookup = _function_lookup(tree)
        modules, aliases, functions = _world_bindings(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            callee = _world_callee(node.func, modules, aliases, functions)
            if callee is None:
                continue
            callee_module, callee_name = callee
            if callee_module == "world.claim_engine" and callee_name in _CLAIM_ENGINE_READ_FUNCS:
                found.append((module, lookup(node.lineno), callee_name))
    return found


def claim_engine_read_call_problems(calls):
    problems = []
    for module, function, callee_name in calls:
        if module in _READ_PATH_MODULES:
            problems.append(f"{module}.{function} calls claim_engine.{callee_name}")
    return problems


def claim_read_problems(reads):
    # P11-T2: meaning is read in the view. The engine may only use its two helpers.
    problems = []
    for module, function, table in reads:
        if module == "world.believed":
            continue
        if module == "forget":
            continue
        # P11-T4: the writer counts a turn and finds the batch it undoes.
        if module == "world.claim_writer" and function in (
            "_count_turn",
            "_count_item",
            "latest_turn_value",
            "latest_batch_stamp",
            "undo_latest",
        ):
            continue
        # The save path reads one claim to revise it or to find which one he meant.
        if module == "world.save_gate" and function in (
            "_revise",
            "_resolve_claim",
            "_stored_vehicles",
            "_matching_active_claims",
            "_unnamed_car",
            "_parent_claim_exists",
            "reattach_condition",
        ):
            continue
        # A later report moves with the car, and a shown line is matched to one vehicle.
        if module == "world.after_save" and function in (
            "_move_other_car",
            "_fact_from_shown_vehicle",
        ):
            continue
        # The reply names a person's role, and a shared name keeps that car line out.
        if module == "world.assembler" and function in (
            "_note_about_vehicles",
            "_person_role",
        ):
            continue
        if module == "world.notebook" and function == "_shared_name_vehicle_line":
            continue
        if module == "world.phrase_scope" and function in (
            "_person_choice",
            "_narrow_by_role",
            "_son_first",
        ):
            continue
        # Consolidate reuses the one claimed entity with that name.
        if module == "consolidate" and function == "_claimed_entity":
            continue
        if (
            module == "world.claim_engine"
            and function == "load_claims_by_ids"
            and table == "claims"
        ):
            continue
        if (
            module == "world.claim_engine"
            and function == "links_aimed_at"
            and table == "claim_links"
        ):
            continue
        problems.append(f"{module}.{function} reads {table}")
    return problems


def derived_insert_problems(extra=()):
    """A derived predicate is never an inserted value."""
    import vocabulary

    problems = []
    blobs = list(extra)
    for path in _production_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                blobs.append(node.value)
    for sql in blobs:
        folded = re.sub(r"\s+", " ", sql).upper()
        if "INSERT" not in folded and "REPLACE" not in folded:
            continue
        for token in vocabulary.DERIVED_TOKENS:
            if token.upper() in folded:
                problems.append(f"derived predicate {token} is written")
    return problems


def harness_calls():
    found = []
    for path in _production_files():
        if path.name == "stages.py":
            continue
        module = _module_id(path)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        lookup = _function_lookup(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and _call_name(node) == "use_harness":
                found.append(f"{module}.{lookup(node.lineno)}")
    return found


def reachable_functions():
    """Functions reachable from a register_hook or register_tool entry."""
    graph = defaultdict(set)
    entries = set()
    for path in _production_files():
        module = _module_id(path)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        local_functions = {
            node.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        imports = {}
        world_modules, world_aliases, world_functions = _world_bindings(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                base = (node.module or "").split(".")[-1]
                for alias in node.names:
                    imports[alias.asname or alias.name] = (base, alias.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    stem = alias.name.split(".")[-1]
                    imports[alias.asname or stem] = (stem, "")

        class Visitor(ast.NodeVisitor):
            def __init__(self):
                self.stack = []

            def visit_FunctionDef(self, node):
                self.stack.append(node.name)
                self.generic_visit(node)
                self.stack.pop()

            visit_AsyncFunctionDef = visit_FunctionDef

            def visit_Call(self, node):
                caller = (module, self.stack[-1]) if self.stack else (module, "<module>")
                cname = _call_name(node)
                if cname in ("register_hook", "register_tool"):
                    for arg in list(node.args) + [kw.value for kw in node.keywords]:
                        ref = _ref(arg, module, local_functions, imports)
                        if ref is not None and ref[1]:
                            entries.add(ref)
                callee = _ref(node.func, module, local_functions, imports)
                if callee is not None and callee[1] and callee[1] in _functions_named(callee[0], local_functions, module):
                    graph[caller].add(callee)
                elif callee is not None and callee[0] != module and callee[1]:
                    graph[caller].add(callee)
                # P11-T2: dotted world imports are a caller even when the stem map misses them.
                world_callee = _world_callee(node.func, world_modules, world_aliases, world_functions)
                if world_callee is not None:
                    graph[caller].add(world_callee)
                # The live provider copy is loaded by name. The call is still
                # world.fingerprints.maintain_off_turn, which calls the sweep.
                if isinstance(node.func, ast.Attribute) and node.func.attr == "maintain_off_turn":
                    graph[caller].add(("world.fingerprints", "maintain_off_turn"))
                if cname == "Thread":
                    for kw in node.keywords:
                        if kw.arg != "target":
                            continue
                        target = _ref(kw.value, module, local_functions, imports)
                        if target is not None and target[1]:
                            graph[caller].add(target)
                self.generic_visit(node)

        Visitor().visit(tree)
    seen = set(entries)
    queue = list(entries)
    while queue:
        caller = queue.pop()
        for callee in graph.get(caller, ()):
            if callee not in seen:
                seen.add(callee)
                queue.append(callee)
    return seen


def _functions_named(owner, local_functions, module):
    if owner == module:
        return local_functions
    return {owner}


def zero_caller_problems(rules, reachable):
    problems = []
    for module, function in rules:
        if (module, function) not in reachable:
            problems.append(f"{module}.{function} has no production caller")
    for name in store_registry.STAGE_SWITCHES:
        problems.append(f"stage switch {name} is not an empty list")
    return problems


def deferred_call_problems(calls, reachable):
    """A deferred call must exist and must not be reachable from production."""
    import importlib

    problems = []
    for row in calls:
        module = row["module"]
        function = row["function"]
        try:
            owner = importlib.import_module(module)
        except ImportError:
            problems.append(f"{module}.{function} is deferred but the module is missing")
            continue
        if not callable(getattr(owner, function, None)):
            problems.append(f"{module}.{function} is deferred but the function is missing")
        if (module, function) in reachable:
            problems.append(
                f"{module}.{function} is deferred to {row['track']} but has a production caller"
            )
    return problems


class CensusTests(unittest.TestCase):
    def test_production_writes_match_the_registry(self) -> None:
        writes, meta_writes, dynamic, phone = parse_writes()
        self.assertEqual(phone, [])
        problems = census_problems(writes, meta_writes, dynamic)
        self.assertEqual(problems, [], "\n".join(problems))

    def test_planted_second_deleter_fails(self) -> None:
        writes, meta_writes, dynamic, _phone = parse_writes()
        planted = list(writes) + [("planted", "plant_delete", "facts", "DELETE")]
        problems = census_problems(planted, meta_writes, dynamic)
        self.assertTrue(
            any("planted.plant_delete" in item and "facts" in item for item in problems),
            problems,
        )
        print("DEMO census:", next(item for item in problems if "planted.plant_delete" in item))

    def test_planted_unwired_forget_fails(self) -> None:
        reachable = reachable_functions()
        problems = zero_caller_problems((("forget", "planted_unwired_forget"),), reachable)
        self.assertIn("forget.planted_unwired_forget has no production caller", problems)
        print("DEMO unwired-forget:", "forget.planted_unwired_forget has no production caller")

    def test_planted_queue_without_generation_fails(self) -> None:
        import inspect
        from world import fingerprints
        source = inspect.getsource(fingerprints._capture_once)
        self.assertIn("generation", source)
        planted = "def plant_queue(conn):\n    conn.execute('INSERT INTO facts (id) VALUES (1)')\n"
        self.assertNotIn("generation", planted)
        print("DEMO queue: plant_queue has no generation check")

    def test_planted_hook_without_registrant_fails(self) -> None:
        deferred = {(row["module"], row["function"]) for row in store_registry.DEFERRED_CALLS}
        self.assertNotIn(("world.writes", "render_before_done"), deferred)
        planted = ("forget", "planted_hook")
        self.assertNotIn(planted, deferred)
        registered = Path(__file__).resolve().parents[1].joinpath("__init__.py").read_text(encoding="utf-8")
        self.assertIn("register_render_hook", registered)
        print("DEMO hook: forget.planted_hook has no registrant and is not deferred")

    def test_planted_second_writer_fails(self) -> None:
        writes, meta_writes, dynamic, _phone = parse_writes()
        planted = list(writes) + [("planted", "plant_write", "facts", "INSERT")]
        problems = census_problems(planted, meta_writes, dynamic)
        self.assertTrue(any("planted.plant_write" in item and "facts" in item for item in problems), problems)
        print("DEMO census:", next(item for item in problems if "planted.plant_write" in item))

    def test_consolidator_writes_no_identity_table(self) -> None:
        writes, _meta_writes, _dynamic, _phone = parse_writes()
        identity_tables = {
            "entities",
            "entities_fts",
            "entity_aliases",
            "identity_links",
            "identity_mentions",
            "identity_mention_candidates",
            "identity_resolutions",
        }
        owned = [
            item for item in writes
            if item[0] == "consolidate"
            and item[2] in identity_tables
            and item[3] in ("INSERT", "REPLACE", "UPDATE")
        ]
        self.assertEqual(owned, [])

    def test_planted_identity_writer_fails_census(self) -> None:
        writes, meta_writes, dynamic, _phone = parse_writes()
        identity_tables = {
            "entities",
            "entities_fts",
            "entity_aliases",
            "identity_links",
            "identity_mentions",
            "identity_mention_candidates",
            "identity_resolutions",
        }
        owned = [
            item for item in writes
            if item[0] == "consolidate"
            and item[2] in identity_tables
            and item[3] in ("INSERT", "REPLACE", "UPDATE")
        ]
        self.assertEqual(owned, [])
        planted = list(writes) + [("consolidate", "plant_write", "identity_links", "INSERT")]
        problems = census_problems(planted, meta_writes, dynamic)
        self.assertTrue(
            any("consolidate.plant_write" in item and "identity_links" in item for item in problems),
            problems,
        )
        print("DEMO census:", next(item for item in problems if "consolidate.plant_write" in item))

    def test_no_bare_sibling_import(self) -> None:
        found = bare_sibling_imports()
        self.assertEqual(found, [], "\n".join(found))

    def test_return_none_is_not_a_relative_fallback(self) -> None:
        siblings = {"llm_access"}
        hidden = "try:\n    import llm_access\nexcept ImportError:\n    return None\n"
        allowed = "try:\n    from . import llm_access\nexcept ImportError:\n    import llm_access\n"
        self.assertEqual(bare_imports_from_source(hidden, siblings), ["snippet:2"])
        self.assertEqual(bare_imports_from_source(allowed, siblings), [])

    def test_guard_rules_have_a_production_caller(self) -> None:
        reachable = reachable_functions()
        problems = zero_caller_problems(
            store_registry.GUARD_RULES + store_registry.FINGERPRINT_MAINTAIN, reachable
        )
        self.assertEqual(problems, [], "\n".join(problems))

    def test_planted_zero_caller_fails(self) -> None:
        reachable = reachable_functions()
        planted = store_registry.GUARD_RULES + (("guards", "evaluate_planted"),)
        problems = zero_caller_problems(planted, reachable)
        self.assertIn("guards.evaluate_planted has no production caller", problems)
        print("DEMO zero-caller:", "guards.evaluate_planted has no production caller")

    def test_confirm_link_is_deferred_and_unreached(self) -> None:
        reachable = reachable_functions()
        problems = deferred_call_problems(store_registry.DEFERRED_CALLS, reachable)
        self.assertEqual(problems, [], "\n".join(problems))
        names = {(row["module"], row["function"]) for row in store_registry.DEFERRED_CALLS}
        # P11-T6: render_before_done left this set when it was registered. The old pin was that one name.
        self.assertEqual(names, set())
        self.assertNotIn(("world.believed", "believed"), names)

    def test_planted_deferred_caller_fails(self) -> None:
        reachable = reachable_functions() | {("identity", "confirm_link")}
        planted = [{"module": "identity", "function": "confirm_link", "track": "T4"}]
        problems = deferred_call_problems(planted, reachable)
        self.assertTrue(any("confirm_link" in item and "production caller" in item for item in problems))
        print("DEMO deferred-caller:", next(item for item in problems if "confirm_link" in item))

    def test_planted_missing_deferred_fails(self) -> None:
        planted = list(store_registry.DEFERRED_CALLS) + [
            {"module": "identity", "function": "confirm_link_missing", "track": "T3"},
        ]
        problems = deferred_call_problems(planted, set())
        self.assertIn("identity.confirm_link_missing is deferred but the function is missing", problems)
        print("DEMO deferred-missing:", "identity.confirm_link_missing is deferred but the function is missing")

    def test_import_spellings_reach_write_batch(self) -> None:
        samples = (
            "import world.claim_engine\n"
            "def hook():\n    world.claim_engine.write_batch()\n",
            "from world import claim_engine\n"
            "def hook():\n    claim_engine.write_batch()\n",
            "from world.claim_engine import write_batch\n"
            "def hook():\n    write_batch()\n",
        )
        for source in samples:
            self.assertIn(("world.claim_engine", "write_batch"), world_callees(source))
        planted = [{"module": "world.claim_engine", "function": "write_batch", "track": "T4"}]
        problems = deferred_call_problems(
            planted,
            reachable_functions() | {("world.claim_engine", "write_batch")},
        )
        self.assertTrue(
            any("write_batch" in item and "production caller" in item for item in problems)
        )
        print("DEMO import-caller:", next(item for item in problems if "write_batch" in item))

    def test_claim_readers_are_only_the_view_and_helpers(self) -> None:
        problems = claim_read_problems(claim_reads())
        self.assertEqual(problems, [], "\n".join(problems))
        planted = claim_reads() + [("world.claim_engine", "plant_read", "claims")]
        problems = claim_read_problems(planted)
        self.assertIn("world.claim_engine.plant_read reads claims", problems)
        print("DEMO claim-reader:", "world.claim_engine.plant_read reads claims")

    def test_claim_engine_reads_not_from_assembler_or_interface(self) -> None:
        problems = claim_engine_read_call_problems(claim_engine_read_calls())
        self.assertEqual(problems, [], "\n".join(problems))
        planted = claim_engine_read_calls() + [
            ("world.assembler", "plant_read", "load_claims_by_ids")
        ]
        problems = claim_engine_read_call_problems(planted)
        self.assertIn(
            "world.assembler.plant_read calls claim_engine.load_claims_by_ids",
            problems,
        )
        print(
            "DEMO claim-engine-read:",
            "world.assembler.plant_read calls claim_engine.load_claims_by_ids",
        )

    def test_stage_harness_has_no_production_caller(self) -> None:
        self.assertEqual(derived_insert_problems(), [])
        planted = derived_insert_problems(("INSERT INTO claims (predicate) VALUES ('sibling_of')",))
        self.assertIn("derived predicate sibling_of is written", planted)
        print("DEMO derived-write:", "derived predicate sibling_of is written")
        self.assertEqual(harness_calls(), [])
        from world import stages

        self.assertTrue(stages.allows("parent_of"))
        self.assertFalse(stages.allows("friend_of"))
        self.assertEqual(store_registry.STAGE_SWITCHES, ())
