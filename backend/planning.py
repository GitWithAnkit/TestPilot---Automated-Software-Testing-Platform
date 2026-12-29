import json
import re

from flask import abort, request

from .ai import Provider
from .archive import read_archive
from .db import connect, decode, dump, now, one, rows, uid


def targets(data):
    result = {}
    for route in data["routes"]:
        if route["app"] and route["method"] in (
            "GET",
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
            "HEAD",
            "OPTIONS",
        ):
            key = route["method"] + " " + route["path"]
            flow = next(x for x in data["flows"] if x["route"] == key)
            result[key] = dict(category="API", route=route, flow=flow)
    for f in data["functions"]:
        if (
            f["test"]
            or f["method"]
            or f["name"].split(".")[-1].startswith("_")
            or any(r["handler"] == f["name"] for r in data["routes"])
        ):
            continue
        category = (
            "Database"
            if any(x["owner"] == f["name"] for x in data["database"])
            else "Integration"
            if any(x["caller"] == f["name"] for x in data["calls"])
            else "Unit"
        )
        result[f["name"]] = dict(category=category, function=f)
    return result


def check(condition, message):
    if not condition:
        abort(422, message)


def compile_case(catalog, spec, source):
    check(isinstance(spec, dict), "Each specification must be an object")
    steps = spec.get("steps", [spec])
    check(isinstance(steps, list) and 0 < len(steps) <= 12, "Supply 1 to 12 steps")
    code = []
    apps = []
    names = []
    category = "Integration"
    for step in steps:
        check(
            isinstance(step, dict)
            and isinstance(step.get("target"), str)
            and step["target"] in catalog,
            "Use a discovered function or METHOD /route as target",
        )
        key = step["target"]
        names.append(key)
        meta = catalog[key]
        if len(steps) == 1:
            category = meta["category"]
        if "route" in meta:
            route = meta["route"]
            apps.append(route["app"])
            path = step.get("path", route["path"])
            status = step.get("status")
            check(
                type(status) == int and 100 <= status <= 599,
                "HTTP steps require a numeric status",
            )
            check(
                isinstance(path, str)
                and path.startswith("/")
                and not path.startswith("//")
                and not re.search(r"[<>{}\\\s#]", path),
                "Provide a concrete local request path",
            )
            check(isinstance(step.get("query", {}), dict), "Query must be an object")
            code.append(
                f"response = api({route['method']!r}, {path!r}, {step.get('query', {})!r}, {step.get('json')!r})"
            )
            code.append(f"assert response.status_code == {status}, response.text[:500]")
            if "expected" in step:
                code.append(f"assert response.json() == {step['expected']!r}")
            if "keys" in step:
                check(
                    isinstance(step["keys"], list)
                    and all(isinstance(k, str) for k in step["keys"]),
                    "Provide JSON field names",
                )
                code.append(f"assert set({step['keys']!r}) <= response.json().keys()")
        else:
            module, _, name = key.rpartition(".")
            args = step.get("args", [])
            kwargs = step.get("kwargs", {})
            check(
                isinstance(args, list) and isinstance(kwargs, dict),
                "Use an args array and kwargs object",
            )
            expr = (
                f"getattr(import_module({module!r}), {name!r})(*{args!r}, **{kwargs!r})"
            )
            if meta["function"]["asynchronous"]:
                expr = "asyncio.run(" + expr + ")"
            if "raises" in step:
                check(
                    step["raises"]
                    in [
                        "ValueError",
                        "KeyError",
                        "LookupError",
                        "TypeError",
                        "ZeroDivisionError",
                        "IndexError",
                        "RuntimeError",
                        "OverflowError",
                        "AssertionError",
                    ],
                    "Specify a supported built-in exception",
                )
                code.extend([f"with pytest.raises({step['raises']}):", "    " + expr])
            else:
                check(
                    "expected" in step,
                    "Supply an explicit expected result or exception",
                )
                code.append(f"assert {expr} == {step['expected']!r}")
        if "table" in step:
            check(
                isinstance(step["table"], str)
                and re.fullmatch("[a-zA-Z_][a-zA-Z0-9_]*", step["table"])
                and isinstance(step.get("rows"), list),
                "Supply a SQLite table and expected rows",
            )
            category = "Database"
            code.append(f"assert db_rows({step['table']!r}) == {step['rows']!r}")
    check(not apps or all(a == apps[0] for a in apps), "A workflow must use one app")
    title = spec.get("objective") or ("Verify " + " → ".join(names))
    check(isinstance(title, str) and len(title) <= 1200, "Use a short objective")
    cid = uid()
    test_name = "test_" + re.sub("[^A-Za-z0-9]+", "_", names[0])[:45] + "_" + cid[:8]
    return dict(
        id=cid,
        name=test_name,
        objective=title,
        target=" → ".join(names),
        category=category,
        spec=spec,
        source=source,
        status="Ready",
        app=apps[0] if apps else None,
        code="def " + test_name + "():\n    " + "\n    ".join(code),
    )


def needs(key, meta, title, inputs, missing, source="Static analysis"):
    return dict(
        id=uid(),
        name=title,
        objective=title,
        target=key,
        category=meta["category"],
        source=source,
        status="Needs spec",
        missing=missing,
        spec=dict(target=key, **inputs),
        code=None,
    )


def generate(data, specs, provider=None):
    catalog = targets(data)
    cases = []
    for source, spec in specs:
        cases.append(compile_case(catalog, spec, source))
    covered = {s["target"] for c in cases for s in c["spec"].get("steps", [c["spec"]])}
    for key, meta in catalog.items():
        if len(cases) >= 180:
            break
        if "route" in meta:
            r = meta["route"]
            concrete = re.sub(r"<[^>]+>|\{[^}]+\}", "1", r["path"])
            if key not in covered:
                cases.append(
                    needs(
                        key,
                        meta,
                        "Check the response contract",
                        {"path": concrete},
                        "Supply status and optional expected JSON, request body or query.",
                    )
                )
            f = next((f for f in data["functions"] if f["name"] == r["handler"]), None)
            if (
                f
                and r["framework"] == "FastAPI"
                and concrete == r["path"]
                and any(
                    p["required"] and p["type"] in ("int", "float", "str", "bool")
                    for p in f["parameters"]
                )
            ):
                cases.append(
                    compile_case(
                        catalog,
                        dict(
                            target=key,
                            status=422,
                            objective="Omit required query parameters",
                        ),
                        "FastAPI default validation contract (review overrides)",
                    )
                )
            if len(meta["flow"]["reachable"]) > 1 and key not in covered:
                item = needs(
                    key,
                    meta,
                    "Verify downstream service effects",
                    {"path": concrete},
                    "Specify HTTP status and observable response or persisted rows.",
                )
                item["category"] = "Integration"
                cases.append(item)
        else:
            f = meta["function"]
            for sample in f.get("examples", []):
                cases.append(
                    compile_case(
                        catalog, dict(target=key, **sample), "Docstring example"
                    )
                )
            if f.get("examples") or key in covered:
                continue
            params = [p for p in f["parameters"] if p["required"]]
            for i, (name, val) in enumerate(
                [
                    (
                        "Typical input",
                        {"int": 1, "str": "sample", "float": 1.5, "bool": True},
                    ),
                    (
                        "Zero or empty input",
                        {"int": 0, "str": "", "float": 0.0, "bool": False},
                    ),
                    ("Invalid input", {}),
                ]
            ):
                if i and (
                    not params
                    or not all(
                        p["type"] in ("int", "str", "float", "bool") for p in params
                    )
                ):
                    break
                cases.append(
                    needs(
                        key,
                        meta,
                        name,
                        dict(kwargs={p["name"]: val.get(p["type"]) for p in params}),
                        "Confirm inputs and add expected or raises.",
                    )
                )
    notice = "Local planner"
    if provider and len(cases) < 180:
        advice, notice = provider.suggest(list(catalog)[:60])
        for key, title, inputs, missing in advice:
            cases.append(
                needs(key, catalog[key], title, inputs, missing, "Gemini suggestion")
            )
    if len(cases) >= 180:
        notice += " · Review planning limit of 180 cases"
    return cases[:180], notice


def suite(db, sid):
    s = one(db, "SELECT * FROM suites WHERE id=?", sid)
    s["cases"] = [
        json.loads(c["data"])
        for c in rows(db, "SELECT * FROM cases WHERE suite=? ORDER BY rowid", sid)
    ]
    return s


def register(app, path, provider: Provider):
    @app.get("/api/suites/<sid>")
    def review(sid):
        with connect(path) as db:
            return suite(db, sid)

    @app.post("/api/analyses/<aid>/plan")
    @app.post("/api/analyses/<aid>/suites")
    def plan(aid):
        body = request.get_json() if request.data else {}
        check(isinstance(body, dict), "Use a JSON object")
        with connect(path) as db:
            a = decode(one(db, "SELECT * FROM analyses WHERE id=?", aid), "data")
            files = read_archive(
                one(db, "SELECT archive FROM projects WHERE id=?", a["project"])[
                    "archive"
                ]
            )
        specs = []
        try:
            for src, items in [
                ("testpilot.json", json.loads(files.get("testpilot.json", b"[]"))),
                ("User specification", body.get("specs", [])),
            ]:
                check(
                    isinstance(items, list)
                    and len(items) <= 80
                    and len(dump(items)) <= 64000,
                    "Use up to 80 JSON specifications (64 KB)",
                )
                specs.extend((src, it) for it in items)
        except (ValueError, RecursionError):
            abort(422, "Invalid testpilot.json or non-finite inputs")
        cases, notice = generate(
            a["data"], specs, provider if body.get("ai") is True else None
        )
        if request.path.endswith("/plan"):
            return dict(cases=cases, notice=notice)
        sid = uid()
        with connect(path) as db:
            one(db, "SELECT id FROM analyses WHERE id=?", aid)
            db.execute("INSERT INTO suites VALUES(?,?,?,?)", (sid, aid, now(), notice))
            db.executemany(
                "INSERT INTO cases VALUES(?,?,?)",
                [(c["id"], sid, dump(c)) for c in cases],
            )
            return suite(db, sid), 201
