import io
import os
import zipfile

import pytest
from conftest import upload
from pypdf import PdfReader

from backend.app import create_app
from demo import demo


@pytest.mark.parametrize("name", ["storefront", "unspecified"])
def test_incomplete(client, name):
    p, a, s, r, key = demo(client, name)
    assert r is None and key is None
    if name == "storefront":
        assert len(a["data"]["routes"]) == 2 and not s["cases"]
    else:
        assert all(c["status"] == "Needs spec" for c in s["cases"])
        assert (
            client.post(
                "/api/suites/" + s["id"] + "/runs",
                json=dict(cases=[s["cases"][0]["id"]]),
            ).status_code
            == 422
        )


@pytest.mark.skipif(not os.getenv("PILOT_DOCKER"), reason="requires runner")
@pytest.mark.parametrize(
    "name,passed,failed,errors",
    [
        ("orders-api", 2, 0, 0),
        ("inventory-api", 8, 0, 0),
        ("pricing-engine", 3, 0, 0),
        ("shipping-tools", 3, 0, 0),
        ("checkout-service", 3, 2, 0),
        ("broken-startup", 0, 0, 1),
    ],
)
def test_real_samples(client, tmp_path, name, passed, failed, errors):
    p, a, s, r, key = demo(client, name)
    assert r["summary"].get("passed") == passed, r["summary"]
    assert r["summary"]["failed"] == failed
    assert r["summary"]["error"] == errors
    if errors:
        assert r["results"][0]["classification"] == "Startup failure"
    c = create_app(tmp_path).test_client()
    report = c.get("/api/reports/" + key).json["data"]
    assert report["project"]["id"] == p["id"]
    if name == "inventory-api":
        assert "stock.py · reorder_level" in report["coverage"]["untested"]
        assert report["coverage"]["branches"] > 0
    assert report["coverage"]["modules"]
    pdf = c.get("/api/reports/" + key + "/pdf")
    assert name in PdfReader(io.BytesIO(pdf.data)).pages[0].extract_text()
    assert client.delete("/api/projects/" + p["id"]).status_code == 200
    assert c.get("/api/reports/" + key).status_code == 404


def test_invalid_archives(client):
    for payload in (b"PK invalid", b"bad"):
        assert (
            client.post(
                "/api/projects", data=dict(file=(io.BytesIO(payload), "bad.zip"))
            ).status_code
            == 400
        )
    for files in ({"a.py": "a" * 1000000}, {str(i) + ".py": "" for i in range(501)}):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for f, v in files.items():
                z.writestr(f, v)
        buf.seek(0)
        assert (
            client.post("/api/projects", data=dict(file=(buf, "bad.zip"))).status_code
            == 400
        )
    assert upload(client, {"index.js": "console.log(1)"}).status_code == 422
