import base64
import contextlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from flask import abort, request

from .archive import read_archive
from .db import connect, decode, dump, now, one, rows, uid
from .evaluation import evaluate
from .planning import check, suite

POOL = ThreadPoolExecutor(max_workers=2)
IMAGE = "testpilot-runner:1"


def command(name):
    args = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--pull=never",
        "--name",
        name,
        "--network",
        "none",
        "--user",
        "65532:65532",
        "--read-only",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--memory",
        "512m",
        "--memory-swap",
        "512m",
        "--cpus",
        "1",
        "--pids-limit",
        "80",
        "--ulimit",
        "nofile=256:256",
        "--tmpfs",
        "/work:rw,noexec,nosuid,nodev,size=128m,mode=1777",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777",
        "--log-driver",
        "none",
    ]
    for proxy in ("HTTP_PROXY", "HTTPS_PROXY", "FTP_PROXY", "ALL_PROXY", "NO_PROXY"):
        for var in (proxy, proxy.lower()):
            args.extend(["-e", var + "="])
    return args + [os.getenv("TESTPILOT_IMAGE") or IMAGE]


def clean(value):
    return re.sub(
        r'(?i)((?:password|secret|token|api[_-]?key|authorization)[\s"=:]+)[^\s,]+',
        r"\1[redacted]",
        value,
    )


def run_container(rid, job, progress, timeout=65):
    name = "pilot-" + rid
    if not shutil.which("docker"):
        raise RuntimeError("Docker is not installed on the server.")
    docker_env = os.environ.copy()
    docker_env.pop("GEMINI_API_KEY", None)
    proc = subprocess.Popen(
        command(name),
        env=docker_env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    log = ""
    output = None
    limit = 6 * 1024**2
    stop = threading.Event()

    def send():
        with contextlib.suppress(BrokenPipeError, OSError):
            with proc.stdin:
                proc.stdin.write(dump(job).encode())

    def kill():
        stop.set()
        proc.kill()

    watchdog = threading.Timer(timeout, kill)
    watchdog.start()
    threading.Thread(target=send, daemon=True).start()
    try:
        while line := proc.stdout.readline(limit + 1):
            limit -= len(line)
            if limit <= 0:
                raise RuntimeError("Runner exceeded the output limit")
            text = line.decode(errors="replace")
            if text.startswith("PILOT "):
                data = json.loads(text[6:])
                if "progress" in data:
                    progress(min(len(job["cases"]), max(0, int(data["progress"]))))
                if "results" in data:
                    output = data
            else:
                log = (log + text)[-12000:]
        rc = proc.wait(timeout=3)
        if stop.is_set() or rc == 124:
            raise RuntimeError(
                "Execution timed out. Check application startup and blocking operations."
            )
        if rc or not output:
            raise RuntimeError(
                "Runner failed (exit "
                + str(rc)
                + "). Check Docker and the runner image. "
                + clean(log[-1200:])
            )
        output["log"] = clean(log)
        return output
    finally:
        watchdog.cancel()
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
            subprocess.run(
                ["docker", "rm", "-f", name],
                env=docker_env,
                capture_output=True,
                timeout=6,
            )


def execute(path, rid):
    start = time.monotonic()

    def update(n):
        with connect(path) as db:
            db.execute(
                "UPDATE runs SET progress=?,status='running' WHERE id=?", (n, rid)
            )

    try:
        update(0)
        with connect(path) as db:
            row = one(
                db,
                "SELECT r.selection,r.suite,p.archive,a.data FROM runs r JOIN suites s ON r.suite=s.id JOIN analyses a ON a.id=s.analysis JOIN projects p ON p.id=a.project WHERE r.id=?",
                rid,
            )
            selection = json.loads(row["selection"])
            cases = [
                c for c in suite(db, row["suite"])["cases"] if c["id"] in selection
            ]
        files = {
            k: base64.b64encode(v).decode()
            for k, v in read_archive(row["archive"]).items()
        }
        out = run_container(rid, dict(files=files, cases=cases), update)
        results = out["results"]
        if len(results) != len(selection) or {x["id"] for x in results} != set(
            selection
        ):
            raise RuntimeError("Incomplete pytest results. " + out["log"][-1400:])
        for r in results:
            if r["status"] not in ("passed", "failed", "skipped", "error"):
                raise ValueError
            for field in ("stdout", "stderr", "message"):
                r[field] = clean(r[field][:3500])
        cov = evaluate(out.get("coverage"), json.loads(row["data"]), cases, results)
        summary = {
            s: sum(1 for r in results if r["status"] == s)
            for s in ["passed", "failed", "skipped", "error"]
        }
        summary.update(
            duration=time.monotonic() - start,
            exit=out["exit"],
            log=out["log"],
            coverage=cov.get("percent"),
        )
        with connect(path) as db:
            db.executemany(
                "INSERT INTO results VALUES(?,?,?,?)",
                [(rid, r["id"], r["status"], dump(r)) for r in results],
            )
            db.execute("INSERT INTO coverage VALUES(?,?)", (rid, dump(cov)))
            db.execute(
                "UPDATE runs SET summary=?,status=?,progress=? WHERE id=?",
                (
                    dump(summary),
                    "failed"
                    if out["exit"] or summary["error"] or summary["failed"]
                    else "passed",
                    len(results),
                    rid,
                ),
            )
    except Exception as exc:
        message = (
            str(exc)
            if isinstance(exc, RuntimeError)
            else "Runner setup failed or returned invalid data."
        )
        with connect(path) as db:
            db.execute(
                "UPDATE runs SET status='error',summary=? WHERE id=?",
                (dump(dict(error=message, duration=time.monotonic() - start)), rid),
            )


def session(db, rid):
    row = decode(one(db, "SELECT * FROM runs WHERE id=?", rid), "summary", "selection")
    row["results"] = [
        json.loads(x["data"])
        for x in rows(db, "SELECT data FROM results WHERE run=?", rid)
    ]
    return row


def register(app, path):
    @app.post("/api/suites/<sid>/runs")
    def start(sid):
        body = request.get_json()
        check(
            isinstance(body, dict)
            and isinstance(body.get("cases"), list)
            and all(isinstance(x, str) for x in body["cases"]),
            "Select cases to execute",
        )
        ids = body["cases"]
        with connect(path) as db:
            db.execute("BEGIN IMMEDIATE")
            ready = {c["id"] for c in suite(db, sid)["cases"] if c["status"] == "Ready"}
            check(
                0 < len(ids) <= 80 and len(ids) == len(set(ids)) and set(ids) <= ready,
                "Select 1 to 80 ready cases",
            )
            if (
                len(
                    rows(db, "SELECT id FROM runs WHERE status IN ('running','queued')")
                )
                >= 6
            ):
                abort(429, "Execution queue full")
            rid = uid()
            db.execute(
                "INSERT INTO runs VALUES(?,?,?,'queued',0,?,NULL)",
                (rid, sid, now(), dump(ids)),
            )
        POOL.submit(execute, path, rid)
        return dict(id=rid, status="queued"), 202

    @app.get("/api/runs/<rid>")
    @app.get("/api/runs/<rid>/results")
    def results(rid):
        with connect(path) as db:
            return session(db, rid)

    @app.get("/api/runs/<rid>/coverage")
    def coverage(rid):
        with connect(path) as db:
            return json.loads(
                one(db, "SELECT data FROM coverage WHERE run=?", rid)["data"]
            )
