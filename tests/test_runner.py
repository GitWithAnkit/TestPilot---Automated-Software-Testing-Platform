import os
import time

import pytest
from conftest import upload

from backend.execution import command


def test_restrictions():
    args = command("pilot-test")
    for flag in (
        "--read-only",
        "none",
        "65532:65532",
        "--pids-limit",
        "--memory",
        "--cpus",
        "--cap-drop",
        "--rm",
        "--pull=never",
    ):
        assert flag in args
    assert "-v" not in args and "--privileged" not in args


def run(client, files, specs):
    p = upload(client, files).json
    a = client.post("/api/projects/" + p["id"] + "/analysis").json
    s = client.post("/api/analyses/" + a["id"] + "/suites", json={"specs": specs}).json
    ids = [c["id"] for c in s["cases"] if c["status"] == "Ready"]
    res = client.post("/api/suites/" + s["id"] + "/runs", json={"cases": ids})
    assert res.status_code == 202, res.json
    url = "/api/runs/" + res.json["id"]
    for _ in range(360):
        r = client.get(url).json
        if r["status"] not in ("queued", "running"):
            return r
        time.sleep(0.2)
    pytest.fail("poll timed out")


@pytest.mark.skipif(not os.getenv("PILOT_DOCKER"), reason="requires runner image")
def test_real(client):
    files = {
        "app.py": """from flask import Flask
app=Flask(__name__)
@app.get('/ping')
def ping():return {'ok':True}
def fee(x):return x - 2
"""
    }
    r = run(
        client,
        files,
        [
            dict(target="GET /ping", status=200, expected={"ok": True}),
            dict(target="app.fee", args=[3], expected=5),
        ],
    )
    assert (
        r["status"] == "failed"
        and r["summary"]["passed"] == 1
        and r["summary"]["failed"] == 1
    ), r
