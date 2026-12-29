import io
import json

from conftest import upload

from backend.ai import Gemini
from backend.analyze import inspect
from backend.planning import generate


def test_independent(client):
    p = upload(client, {"calc.py": "def add(x:int,y:int):return x-y"}).json
    aid = client.post("/api/projects/" + p["id"] + "/analysis").json["id"]
    base = "/api/analyses/" + aid
    assert all(not c["code"] for c in client.post(base + "/plan").json["cases"])
    assert (
        client.post(
            base + "/suites", json={"specs": [{"target": "calc.add"}]}
        ).status_code
        == 422
    )
    s = client.post(
        base + "/suites",
        json={"specs": [{"target": "calc.add", "args": [2, 3], "expected": 5}]},
    ).json
    assert "== 5" in s["cases"][0]["code"]
    assert client.get("/api/suites/" + s["id"]).json == s


def test_contract():
    a = inspect({"lib.py": b'def foo(x):\n """>>> foo(1)\n 7\n """\n return 9'})
    assert "== 7" in generate(a, [])[0][0]["code"]


def test_ai(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert not Gemini().suggest([])[0]
    monkeypatch.setenv("GEMINI_API_KEY", "mock")
    item = dict(
        target="lib.f",
        objective="Empty input",
        inputs_json='{"args":[]}',
        missing="Expected error",
    )

    def mock(*args, **kw):
        text = json.dumps(dict(scenarios=[item]))
        return io.BytesIO(
            json.dumps(
                dict(
                    steps=[
                        dict(
                            type="model_output", content=[dict(type="text", text=text)]
                        )
                    ]
                )
            ).encode()
        )

    monkeypatch.setattr("urllib.request.urlopen", mock)
    a = inspect({"lib.py": b"def f():pass"})
    assert generate(a, [], Gemini())[0][-1]["source"] == "Gemini suggestion"
    item["code"] = "pass"
    assert not Gemini().suggest(["lib.f"])[0]


def test_ai_rate_limit(monkeypatch):
    import urllib.error

    def fail(*args, **kwargs):
        raise urllib.error.HTTPError("test", 429, "slow down", {}, None)

    monkeypatch.setenv("GEMINI_API_KEY", "mock")
    monkeypatch.setattr("urllib.request.urlopen", fail)
    assert "rate limit" in Gemini().suggest(["x"])[1]
