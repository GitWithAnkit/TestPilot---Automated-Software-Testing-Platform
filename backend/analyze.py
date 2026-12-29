"""Static, bounded discovery. No imports from the project's namespace."""

import ast
import base64
import io
import json
import re
import sys
import tokenize
from importlib.util import resolve_name
from pathlib import PurePosixPath as Path

TECH = {
    "flask": "Flask",
    "fastapi": "FastAPI",
    "django": "Django (discovery only)",
    "sqlite3": "SQLite",
    "psycopg": "PostgreSQL",
    "psycopg2": "PostgreSQL",
    "asyncpg": "PostgreSQL",
    "sqlalchemy": "SQLAlchemy",
    "flask_sqlalchemy": "Flask-SQLAlchemy",
    "pytest": "pytest",
}
FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)


def examples(n):
    result = []
    for expr, expected in re.findall(
        r"(?m)^\s*>>> ([^\n]{1,300})\n *([^\n]{1,300})", ast.get_docstring(n) or ""
    )[:8]:
        try:
            call = ast.parse(expr, mode="eval").body
            if (
                not isinstance(call, ast.Call)
                or label(call.func) != n.name
                or call.keywords
            ):
                continue
            sample = dict(
                args=[ast.literal_eval(x) for x in call.args],
                expected=ast.literal_eval(expected),
            )
            if json.loads(json.dumps(sample, allow_nan=False)) == sample:
                result.append(sample)
        except (ValueError, TypeError, SyntaxError):
            pass
    return result


def label(node):
    return ast.unparse(node)[:180] if node else ""


def literal(node):
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError):
        return None


def is_test(f):
    return (
        any(x in ("test", "tests") for x in Path(f).parts)
        or Path(f).name.startswith("test_")
        or f.endswith("_test.py")
    )


def module(f):
    p = list(Path(f).with_suffix("").parts)
    if p[0] == "src":
        p = p[1:]
    if p and p[-1] == "__init__":
        p.pop()
    return ".".join(p)


def qualified(n):
    return label(n.func) if isinstance(n, ast.Call) else label(n)


def inspect(files):
    out = {
        k: []
        for k in "files directories packages configs dependencies tests entries technologies imports functions classes calls routes database flows unresolved deferred apps".split()
    }
    out["files"] = sorted(files)
    out["directories"] = sorted(
        {str(p) for f in files for p in Path(f).parents if str(p) != "."}
    )
    out["tests"] = [f for f in files if is_test(f)]
    out["packages"] = [str(Path(f).parent) for f in files if f.endswith("__init__.py")]
    mods = out["modules"] = {module(f): f for f in files if f.endswith(".py")}
    tech = set()

    def add(name):
        root = name.split(".")[0].lower().replace("-", "_")
        tech.add(TECH.get(root, root))

    for f, data in files.items():
        if f.endswith(
            (".toml", ".ini", ".cfg", ".yaml", ".yml", ".json", "settings.py")
        ):
            out["configs"].append(f)
        if Path(f).name in (
            "pyproject.toml",
            "Pipfile",
            "setup.py",
            "setup.cfg",
        ) or Path(f).name.startswith("requirements"):
            out["dependencies"].append(f)
            txt = data.decode("utf8", "replace").lower()
            for t in TECH:
                if re.search(r"\b" + t + r"\b", txt):
                    add(t)
            if f.endswith(".txt"):
                for n in re.findall(r"(?m)^([a-z][\w.-]*)", txt)[:100]:
                    add(n)
    nodes = {}
    mappings = {}
    for m, f in mods.items():
        try:
            raw = files[f]
            tree = ast.parse(
                raw.decode(tokenize.detect_encoding(io.BytesIO(raw).readline)[0])
            )
        except (SyntaxError, UnicodeError, LookupError, ValueError, RecursionError):
            out["unresolved"].append(f + " could not be parsed")
            continue
        aliases = mappings[m] = {}
        for n in ast.walk(tree):
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                prefix = ""
                if isinstance(n, ast.ImportFrom):
                    prefix = n.module or ""
                    if n.level:
                        try:
                            prefix = resolve_name(
                                "." * n.level + prefix,
                                m
                                if f.endswith("__init__.py")
                                else m.rpartition(".")[0],
                            )
                        except (ImportError, ValueError):
                            out["unresolved"].append(f + " relative import " + label(n))
                for a in n.names:
                    full = (prefix + "." if prefix else "") + a.name
                    local = a.asname or a.name.split(".")[0]
                    aliases[local] = (
                        full if a.asname or isinstance(n, ast.ImportFrom) else local
                    )
                    root = full.split(".")[0]
                    kind = (
                        "internal"
                        if any(x == root or x.startswith(root + ".") for x in mods)
                        else "standard"
                        if root in sys.stdlib_module_names
                        else "external"
                    )
                    if kind == "external" or root in TECH:
                        add(root)
                    out["imports"].append(
                        dict(module=m, target=full, alias=local, kind=kind)
                    )
            if (
                isinstance(n, ast.Call)
                and label(n.func).split(".")[-1] in ("path", "re_path")
                and len(n.args) >= 2
            ):
                out["routes"].append(
                    dict(
                        framework="Django",
                        method="URL",
                        path=literal(n.args[0])
                        if isinstance(literal(n.args[0]), str)
                        else label(n.args[0]),
                        handler=label(n.args[1]),
                        module=m,
                        app=None,
                    )
                )
                out["deferred"].append("Django URL execution in " + m)
            if isinstance(n, ast.If) and "__main__" in label(n.test):
                out["entries"].append(f)
        for n in tree.body:
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
                key = label(n.value.func)
                kind = aliases.get(key, key).split(".")[-1]
                if (
                    kind in ("Flask", "FastAPI")
                    and isinstance(n.targets[0], ast.Name)
                    and not is_test(f)
                ):
                    out["apps"].append(
                        dict(module=m, name=n.targets[0].id, framework=kind)
                    )
                    out["entries"].append(f)
            if isinstance(n, ast.ClassDef):
                out["classes"].append(
                    dict(
                        name=n.name,
                        module=m,
                        bases=list(map(label, n.bases)),
                        decorators=list(map(label, n.decorator_list)),
                    )
                )
                for fn in n.body:
                    if isinstance(fn, FUNC):
                        nodes[m + "." + n.name + "." + fn.name] = (m, fn, n.name)
            if isinstance(n, FUNC):
                nodes[m + "." + n.name] = (m, n, None)
        if not is_test(f):
            for n in tree.body:
                if not isinstance(n, (ast.ClassDef, *FUNC)):
                    database(n, m, out)
    for name, (m, n, cls) in nodes.items():
        args = n.args
        params = [
            dict(
                name=a.arg,
                type=label(a.annotation),
                required=i < len(args.posonlyargs + args.args) - len(args.defaults),
            )
            for i, a in enumerate(args.posonlyargs + args.args)
        ]
        params.extend(
            dict(name=a.arg, type=label(a.annotation), required=d is None)
            for a, d in zip(args.kwonlyargs, args.kw_defaults)
        )
        out["functions"].append(
            dict(
                name=name,
                module=m,
                method=cls,
                line=n.lineno,
                end=n.end_lineno,
                parameters=params,
                signature=label(args),
                decorators=list(map(label, n.decorator_list)),
                returns=[
                    label(x.value) for x in ast.walk(n) if isinstance(x, ast.Return)
                ],
                raises=[
                    qualified(x.exc) for x in ast.walk(n) if isinstance(x, ast.Raise)
                ],
                test=is_test(mods[m]),
                examples=examples(n),
                asynchronous=isinstance(n, ast.AsyncFunctionDef),
            )
        )
        if is_test(mods[m]):
            continue
        database(n, name, out)
        for d in n.decorator_list:
            if not isinstance(d, ast.Call) or not isinstance(d.func, ast.Attribute):
                continue
            verb = d.func.attr
            if verb not in (
                "get",
                "post",
                "put",
                "patch",
                "delete",
                "route",
                "api_route",
                "websocket",
                "options",
                "head",
            ):
                continue
            obj = label(d.func.value)
            kw = {k.arg: literal(k.value) for k in d.keywords}
            route = literal(d.args[0]) if d.args else kw.get("path", kw.get("rule"))
            methods = kw.get(
                "methods", ["GET" if verb in ("route", "api_route") else verb.upper()]
            )
            app = next(
                (a for a in out["apps"] if a["module"] == m and a["name"] == obj), None
            )
            if not isinstance(route, str) or not isinstance(
                methods, (list, set, tuple)
            ):
                out["unresolved"].append(name + " dynamic route or methods")
                continue
            for method in methods:
                if not isinstance(method, str):
                    continue
                out["routes"].append(
                    dict(
                        framework=app["framework"] if app else "Router",
                        path=route,
                        method=method.upper(),
                        handler=name,
                        module=m,
                        app=app,
                    )
                )
                if not app or verb == "websocket":
                    out["deferred"].append(
                        name + " requires router registration or WebSocket support"
                    )
        aliases = mappings[m].copy()
        for call in ast.walk(n):
            if isinstance(call, ast.Assign) and isinstance(call.value, ast.Call):
                base = label(call.value.func)
                aliases[label(call.targets[0])] = aliases.get(base, m + "." + base)
            if not isinstance(call, ast.Call):
                continue
            text = label(call.func)
            root, sep, rest = text.partition(".")
            base = aliases.get(root, m + "." + root)
            if cls and root in ("self", "cls"):
                base = m + "." + cls
            dest = base + sep + rest
            if dest in nodes:
                out["calls"].append(
                    dict(
                        caller=name,
                        target=dest,
                        line=call.lineno,
                        recursive=name == dest,
                    )
                )
            elif root not in sys.stdlib_module_names and root not in dir(
                __import__("builtins")
            ):
                out["unresolved"].append(f"{name} → {text} (line {call.lineno})")
    edges = {}
    for c in out["calls"]:
        edges.setdefault(c["caller"], []).append(c["target"])
    for r in out["routes"]:
        seen = set()
        todo = [r["handler"]]
        order = []
        while todo and len(order) < 80:
            node = todo.pop()
            if node in seen:
                continue
            seen.add(node)
            order.append(node)
            todo.extend(edges.get(node, []))
        out["flows"].append(
            dict(
                route=r["method"] + " " + r["path"],
                reachable=order,
                database=[x for x in out["database"] if x["owner"] in seen],
            )
        )
    out["entries"] = sorted(set(out["entries"]))
    out["technologies"] = sorted(tech)
    out["deferred"].append(
        "Runtime dispatch, side effects and database state require execution."
    )
    return out


def database(node, owner, out):
    for call in ast.walk(node):
        if not isinstance(call, ast.Call):
            continue
        op = label(call.func).split(".")[-1]
        if op not in (
            "connect",
            "create_engine",
            "execute",
            "executemany",
            "executescript",
            "commit",
            "rollback",
            "query",
            "filter",
            "save",
            "delete",
            "update",
            "add",
            "add_all",
            "flush",
            "create_all",
            "select",
        ):
            continue
        query = literal(call.args[0]) if call.args else None
        match = (
            re.search(r"\b(SELECT|INSERT|UPDATE|DELETE)\b", query, re.I)
            if isinstance(query, str) and op.startswith("execute")
            else None
        )
        table = (
            re.search(r"\b(?:FROM|INTO|UPDATE)\s+(\w+)", query, re.I) if match else None
        )
        out["database"].append(
            dict(
                owner=owner,
                operation=match[1].upper() if match else op,
                table=table[1] if table else None,
                line=call.lineno,
                quality="direct" if match or op.startswith("execute") else "inferred",
            )
        )


if __name__ == "__main__":
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (384 * 1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
    result = json.dumps(
        inspect({k: base64.b64decode(v) for k, v in json.load(sys.stdin).items()})
    )
    if len(result) > 4_000_000:
        sys.exit(2)
    print(result)
