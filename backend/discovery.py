import base64
import subprocess
import sys
from pathlib import Path

from flask import abort

from .archive import read_archive
from .db import connect, decode, dump, now, one, uid


def register(app, path):
    @app.post("/api/projects/<pid>/analysis")
    def analyze(pid):
        with connect(path) as db:
            files = read_archive(
                one(db, "SELECT archive FROM projects WHERE id=?", pid)["archive"]
            )
        try:
            p = subprocess.run(
                [sys.executable, "-I", str(Path(__file__).with_name("analyze.py"))],
                input=dump({k: base64.b64encode(v).decode() for k, v in files.items()}),
                capture_output=True,
                text=True,
                timeout=10,
                env={},
            )
            if p.returncode:
                abort(
                    422,
                    "Analysis failed or exceeded safe limits. Try a smaller source tree.",
                )
        except subprocess.TimeoutExpired:
            abort(422, "Analysis exceeded ten seconds")
        aid = uid()
        with connect(path) as db:
            one(db, "SELECT id FROM projects WHERE id=?", pid)
            db.execute(
                "INSERT INTO analyses VALUES(?,?,?,?)", (aid, pid, now(), p.stdout)
            )
            return decode(
                one(db, "SELECT * FROM analyses WHERE id=?", aid), "data"
            ), 201

    @app.get("/api/analyses/<aid>")
    def analysis(aid):
        with connect(path) as db:
            return decode(one(db, "SELECT * FROM analyses WHERE id=?", aid), "data")
