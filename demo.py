"""Load the bundled examples through the public API and run their reviewed contracts."""

import io
import sys
import time
import zipfile
from pathlib import Path

from backend.app import create_app


def archive(name):
    directory = Path(__file__).parent / "samples" / name
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        for file in directory.rglob("*"):
            if file.is_file() and "__pycache__" not in file.parts:
                z.write(file, file.relative_to(directory))
    stream.seek(0)
    return stream


def demo(client, name):
    def post(path, **kwargs):
        res = client.post("/api/" + path, **kwargs)
        if res.status_code >= 400:
            raise ValueError(res.json)
        return res.json

    p = post("projects", data={"file": (archive(name), name + ".zip")})
    a = post("projects/" + p["id"] + "/analysis")
    s = post("analyses/" + a["id"] + "/suites")
    ids = [c["id"] for c in s["cases"] if c["status"] == "Ready"]
    if not ids:
        return p, a, s, None, None
    rid = post("suites/" + s["id"] + "/runs", json={"cases": ids})["id"]
    for _ in range(240):
        r = client.get("/api/runs/" + rid).json
        if r["status"] not in ("running", "queued"):
            break
        time.sleep(0.5)
    report = post("runs/" + rid + "/reports")
    return p, a, s, r, report["id"]


if __name__ == "__main__":
    c = create_app().test_client()
    c.environ_base["HTTP_X_TESTPILOT"] = "1"
    for name in sys.argv[1:] or [
        "storefront",
        "pricing-engine",
        "shipping-tools",
        "orders-api",
        "checkout-service",
        "inventory-api",
    ]:
        p, a, s, r, key = demo(c, name)
        print(
            name,
            len(s["cases"]),
            r and r["status"],
            r and {k: v for k, v in r["summary"].items() if k != "log"},
            key,
            flush=True,
        )
        if r and r["status"] == "failed":
            for item in r["results"]:
                if item["message"]:
                    print(item["message"][-500:])
