import base64
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

from flask import abort, current_app

from .archive import read_archive
from .db import connect, decode, dump, now, one, uid


def worker_environment():
    # Python on Windows needs the OS directory when the child gets a clean
    # environment. Never inherit server credentials, PYTHONPATH or startup hooks.
    return {
        key: os.environ[key]
        for key in ("SYSTEMROOT", "WINDIR", "SYSTEMDRIVE")
        if key in os.environ
    }


def payload(files):
    # Preserve the complete file index without copying images or other static
    # assets into the memory-limited Python worker.
    result = {}
    for name, content in files.items():
        filename = name.rsplit("/", 1)[-1]
        include = (
            name.endswith(".py")
            or filename.startswith("requirements")
            or filename in {"Pipfile", "pyproject.toml", "setup.cfg"}
        )
        result[name] = base64.b64encode(content).decode("ascii") if include else ""
    return dump(result)


def worker_failure(code):
    if code == 12:
        abort(
            503,
            "The analyzer could not initialize process limits. Check the Python installation and OS process permissions.",
        )
    if code == 13:
        abort(
            422,
            "Analysis results exceed 4 MB. Exclude generated modules or split the project into packages.",
        )
    if code == 14:
        abort(
            422,
            "Analysis reached the 384 MiB memory limit. Exclude generated Python files and large inline data tables.",
        )
    if code == 15:
        abort(
            422,
            "Analysis stopped on deeply nested Python syntax. Try excluding the generated module or simplifying that expression.",
        )
    if sys.platform != "win32" and code in (
        -signal.SIGKILL,
        -getattr(signal, "SIGXCPU", signal.SIGKILL),
    ):
        abort(
            422,
            "The OS stopped the analyzer. Check available memory and the six-second CPU budget.",
        )
    current_app.logger.error("Static analyzer process exited with code %d", code)
    abort(
        500,
        f"The Python analyzer exited unexpectedly (code {code}). Check the backend Python version and installation.",
    )


def run_analysis(files):
    if sys.version_info < (3, 10):
        abort(
            503,
            "Analysis requires Python 3.10 or newer. Use the recommended Python 3.12 environment.",
        )
    try:
        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-X",
                "utf8",
                str(Path(__file__).with_name("analyze.py")),
            ],
            input=payload(files),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            env=worker_environment(),
        )
    except subprocess.TimeoutExpired:
        abort(
            422,
            "Analysis exceeded the ten-second timeout. Exclude generated or vendored Python modules.",
        )
    except OSError:
        abort(
            503,
            "The analysis process could not start. Check the backend Python executable and process permissions.",
        )
    if proc.returncode:
        worker_failure(proc.returncode)
    try:
        findings = json.loads(proc.stdout)
        if not isinstance(findings, dict) or "modules" not in findings:
            raise ValueError
    except (ValueError, RecursionError):
        abort(
            500,
            "The analyzer returned incomplete results. Check the backend installation.",
        )
    return proc.stdout


def register(app, path):
    @app.post("/api/projects/<pid>/analysis")
    def analyze(pid):
        with connect(path) as db:
            files = read_archive(
                one(db, "SELECT archive FROM projects WHERE id=?", pid)["archive"]
            )
        output = run_analysis(files)
        aid = uid()
        with connect(path) as db:
            one(db, "SELECT id FROM projects WHERE id=?", pid)
            db.execute(
                "INSERT INTO analyses VALUES(?,?,?,?)", (aid, pid, now(), output)
            )
            return decode(
                one(db, "SELECT * FROM analyses WHERE id=?", aid), "data"
            ), 201

    @app.get("/api/analyses/<aid>")
    def analysis(aid):
        with connect(path) as db:
            return decode(one(db, "SELECT * FROM analyses WHERE id=?", aid), "data")
