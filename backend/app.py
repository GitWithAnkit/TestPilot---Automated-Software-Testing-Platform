import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, abort, request, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from .ai import Gemini
from .archive import MB, read_archive
from .db import (
    HISTORY,
    PROJECTS,
    connect,
    decode,
    details,
    initialize,
    now,
    rows,
    uid,
)

ROOT = Path(__file__).resolve().parents[1]


def create_app(directory=None):
    load_dotenv(ROOT / ".env")
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 11 * MB
    CORS(app, resources={r"/api/*": {"origins": ["http://localhost:5173"]}})
    path = Path(directory or os.getenv("TESTPILOT_DATA", "data")).resolve()
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = path / "pilot.sqlite"
    initialize(path)
    provider = Gemini()

    @app.before_request
    def guard():
        if (
            request.method in ("POST", "DELETE", "PUT", "PATCH")
            and request.headers.get("X-TestPilot") != "1"
        ):
            abort(403, "Missing X-TestPilot header")

    @app.errorhandler(HTTPException)
    def error(e):
        return {"error": e.description}, e.code

    @app.errorhandler(Exception)
    def unknown(e):
        if app.testing:
            raise e
        return {"error": "Unexpected server error"}, 500

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "ai": bool(os.getenv("GEMINI_API_KEY")),
            "model": provider.model,
            "last_gemini_request": provider.last_request,
        }

    @app.get("/api/projects")
    def projects():
        with connect(path) as db:
            return dict(
                projects=rows(db, PROJECTS + " ORDER BY created DESC"),
                runs=[
                    decode(r, "summary", "selection")
                    for r in rows(db, HISTORY + " ORDER BY r.created DESC")
                ],
                reports=rows(
                    db,
                    "SELECT r.id,r.project,r.created,p.name FROM reports r JOIN projects p ON p.id=r.project ORDER BY r.created DESC",
                ),
            )

    @app.post("/api/projects")
    def upload():
        file = request.files.get("file")
        if not file or not file.filename.lower().endswith(".zip"):
            abort(400, "Choose a .zip file")
        name = file.filename.replace(chr(92), "/").split("/")[-1][:-4].strip()
        if not name or len(name) > 100 or not name.isprintable():
            abort(400, "Invalid project name")
        data = file.read()
        files = read_archive(data)
        pid = uid()
        with connect(path) as db:
            db.execute(
                "INSERT INTO projects VALUES(?,?,?,?,?,?)",
                (pid, name, now(), len(data), len(files), data),
            )
            return details(db, pid), 201

    @app.get("/api/projects/<pid>")
    def detail(pid):
        with connect(path) as db:
            return details(db, pid)

    @app.delete("/api/projects/<pid>")
    def remove(pid):
        with connect(path) as db:
            db.execute("BEGIN IMMEDIATE")
            if rows(
                db,
                HISTORY + " WHERE a.project=? AND status IN ('queued','running')",
                pid,
            ):
                abort(409, "Wait for the run to finish")
            if not db.execute("DELETE FROM projects WHERE id=?", (pid,)).rowcount:
                abort(404)
            return {"deleted": pid}

    from . import discovery

    discovery.register(app, path)

    from . import planning

    planning.register(app, path, provider)

    from . import execution

    execution.register(app, path)

    from . import reports

    reports.register(app, path)

    # routes
    @app.get("/")
    @app.get("/<path:item>")
    def frontend(item="index.html"):
        return send_from_directory(ROOT / "frontend/dist", item)

    return app
