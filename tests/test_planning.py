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


def test_ai_review_workflow(client, monkeypatch):
    secret = "local-test-credential"
    monkeypatch.setenv("GEMINI_API_KEY", secret)
    calls = []

    def mock(req, timeout):
        calls.append(req)
        assert req.host == "generativelanguage.googleapis.com"
        assert req.unredirected_hdrs.get("X-goog-api-key") == secret
        assert secret not in req.full_url and secret.encode() not in req.data
        assert b"fixture_only" not in req.data
        assert json.loads(req.data)["store"] is False
        proposal = {
            "target": "discount.price",
            "objective": "Check a zero price",
            "inputs_json": '{"args":[0]}',
            "missing": "Expected price",
        }
        text = json.dumps({"scenarios": [proposal]})
        return io.BytesIO(
            json.dumps(
                {
                    "steps": [
                        {
                            "type": "model_output",
                            "content": [{"type": "text", "text": text}],
                        }
                    ]
                }
            ).encode()
        )

    monkeypatch.setattr("urllib.request.urlopen", mock)
    p = upload(
        client,
        {"discount.py": "def price(value:int):\n    # fixture_only\n    return value"},
    ).json
    aid = client.post("/api/projects/" + p["id"] + "/analysis").json["id"]
    base = "/api/analyses/" + aid
    client.post(base + "/plan", json={"ai": False})
    assert not calls and client.get("/api/health").json["last_gemini_request"] is None
    res = client.post(base + "/suites", json={"ai": True})
    assert len(calls) == 1 and res.status_code == 201
    draft = res.json["cases"][-1]
    assert draft["source"] == "Gemini suggestion" and draft["code"] is None
    assert (
        client.post(
            "/api/suites/" + res.json["id"] + "/runs", json={"cases": [draft["id"]]}
        ).status_code
        == 422
    )
    reviewed = client.post(
        base + "/plan", json={"specs": [dict(draft["spec"], expected=0)]}
    ).json
    assert reviewed["cases"][0]["source"] == "User specification"
    assert "== 0" in reviewed["cases"][0]["code"]
    health = client.get("/api/health")
    assert len(calls) == 1 and health.json["last_gemini_request"]["count"] == 1
    assert secret.encode() not in res.data + health.data
    assert b"discount.price" not in health.data


def test_ai_rejects_bad_inputs_and_echoed_credential(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "local-test-credential")
    proposal = {
        "target": "discount.price",
        "objective": "Check price",
        "inputs_json": '{"args":"wrong type"}',
        "missing": "Expected price",
    }

    def mock(*args, **kwargs):
        text = json.dumps({"scenarios": [proposal]})
        return io.BytesIO(
            json.dumps(
                {
                    "steps": [
                        {
                            "type": "model_output",
                            "content": [{"type": "text", "text": text}],
                        }
                    ]
                }
            ).encode()
        )

    monkeypatch.setattr("urllib.request.urlopen", mock)
    provider = Gemini()
    assert not provider.suggest(["discount.price"])[0]
    proposal.update(inputs_json="{}", missing="local-test-credential")
    assert not provider.suggest(["discount.price"])[0]
    assert "local-test-credential" not in str(provider.last_request)


def test_partial_advice_only_keeps_valid_drafts():
    from backend.ai import validate_suggestions

    proposal = dict(
        target="stock.available",
        objective="Request zero",
        inputs_json='{"args":[0]}',
        missing="What result?",
    )
    invalid = [
        dict(proposal, inputs_json='{"expected":true}'),
        dict(proposal, target="unknown"),
        dict(proposal, code="pass"),
        dict(proposal, inputs_json='{"path":"/"}'),
    ]
    drafts, notice = validate_suggestions(
        json.dumps({"scenarios": [proposal, *invalid]}), ["stock.available"], "mock-key"
    )
    assert len(drafts) == 1 and drafts[0][2] == {"args": [0]}
    assert "Rejected 4" in notice
