from conftest import upload

from backend.analyze import inspect


def test_graph(client):
    p = upload(
        client,
        {
            "api/__init__.py": "",
            "api/main.py": """from fastapi import FastAPI
from .db import save as store
app=FastAPI()
@app.api_route('/items',methods=['POST','PUT'])
def add(x:int):return store(x)
""",
            "api/db.py": """def save(x):
 db.execute('INSERT INTO items VALUES (?)',(x,))
 return save(x) if x else None
""",
        },
    )
    a = client.post("/api/projects/" + p.json["id"] + "/analysis").json["data"]
    assert a["flows"][1]["database"][0]["table"] == "items"
    assert any(c["recursive"] for c in a["calls"])
    assert a["apps"][0]["framework"] == "FastAPI"


def test_cross_module():
    a = inspect(
        {
            "a.py": b"import b as lib\ndef f():return lib.g()",
            "b.py": b"class A:\n def f(self):return self.g()\n def g(self):pass\ndef g():pass",
            "urls.py": b'urlpatterns=[path("a/",views.a)]',
            "bad.py": b"def ",
        }
    )
    assert {c["target"] for c in a["calls"]} == {"b.g", "b.A.g"}
    assert a["routes"][0]["framework"] == "Django"
    assert a["unresolved"]


def test_long_expression_and_assets(client):
    from backend.discovery import payload

    files = {
        "pkg/core.py": b"def f(x):\n    return x" + b".attr" * 600,
        "pkg/__init__.py": b"",
        "assets/icon.png": b"x" * 500000,
        "requirements.txt": b"fastapi",
    }
    assert len(payload(files)) < 10000
    project = upload(client, files).json
    result = client.post("/api/projects/" + project["id"] + "/analysis")
    assert result.status_code == 201
    data = result.json["data"]
    assert "assets/icon.png" in data["files"]
    assert "FastAPI" in data["technologies"]
    assert data["functions"][0]["name"] == "pkg.core.f"
    assert data["unresolved"]


def test_skip_memory_heavy_module(monkeypatch):
    import ast

    original = ast.parse

    def limited(source, *args, **kwargs):
        if source == "big_table":
            raise MemoryError
        return original(source, *args, **kwargs)

    monkeypatch.setattr(ast, "parse", limited)
    result = inspect({"data.py": b"big_table", "lib.py": b"def add(x):return x+1"})
    assert result["functions"][0]["name"] == "lib.add"
    assert result["unresolved"] == ["data.py exceeded the parser memory limit"]


def test_windows_worker_bootstrap_without_resource(monkeypatch):
    import ctypes
    import sys
    from unittest.mock import Mock

    from backend import analyze

    kernel = Mock()
    kernel.CreateJobObjectW.return_value = 0x100000009
    kernel.GetCurrentProcess.return_value = -1

    def configure(job, kind, ptr, size):
        assert job == 0x100000009 and kind == 9
        limits = ptr._obj
        assert limits.basic.process_time == 60_000_000
        assert limits.basic.flags == 0x102
        assert limits.process_memory == 384 * 1024**2
        if ctypes.sizeof(ctypes.c_void_p) == 8:
            assert size == 144 and type(limits).process_memory.offset == 112
        return 1

    kernel.SetInformationJobObject.side_effect = configure
    monkeypatch.setattr(ctypes, "WinDLL", lambda *a, **kw: kernel, raising=False)
    monkeypatch.setitem(sys.modules, "resource", None)
    monkeypatch.setattr(sys, "platform", "win32")
    analyze.apply_limits()
    kernel.AssignProcessToJobObject.assert_called_once_with(0x100000009, -1)
    kernel.CloseHandle.assert_called_once_with(0x100000009)


def test_worker_environment(monkeypatch):
    from backend.discovery import worker_environment

    monkeypatch.setenv("SYSTEMROOT", r"C:\Windows")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-value")
    monkeypatch.setenv("PYTHONPATH", "untrusted")
    env = worker_environment()
    assert env["SYSTEMROOT"] == r"C:\Windows"
    assert not ({"GEMINI_API_KEY", "PYTHONPATH"} & env.keys())


def test_failures_are_specific_and_private(client, monkeypatch):
    import subprocess

    p = upload(client, {"app.py": "pass"}).json
    for code, status, hint in [
        (12, 503, "process limits"),
        (13, 422, "4 MB"),
        (14, 422, "384 MiB"),
        (15, 422, "nested"),
        (1, 500, "code 1"),
    ]:
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda *args, **kw: subprocess.CompletedProcess(
                [], code, "", "private error detail"
            ),
        )
        r = client.post("/api/projects/" + p["id"] + "/analysis")
        assert r.status_code == status
        assert hint in r.json["error"] and "private" not in r.json["error"]
    assert client.get("/api/projects/" + p["id"]).json["history"] == []


def test_clean_worker_can_analyze_unicode(client):
    p = upload(
        client, {"package/__init__.py": "", "package/税.py": 'def total():return "€"'}
    ).json
    r = client.post("/api/projects/" + p["id"] + "/analysis")
    assert r.status_code == 201
    assert "€" in r.json["data"]["functions"][0]["returns"][0]
