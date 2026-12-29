"""Only the runner image invokes this file. The parent enforces a second deadline."""

import os, sys, json, subprocess, base64, time, contextlib, threading, traceback, socket
from pathlib import Path
from importlib import import_module

ROOT = Path("/work/project")
PORT = 8765


def emit(**data):
    print(
        "\nPILOT " + json.dumps(data, allow_nan=False), flush=True, file=sys.__stdout__
    )


@contextlib.contextmanager
def serve(config):
    if not config:
        yield
        return
    try:
        app = getattr(import_module(config["module"]), config["name"])
        if config["framework"] == "Flask":
            from werkzeug.serving import make_server

            server = make_server("127.0.0.1", PORT, app, threaded=True)
            run = server.serve_forever
        else:
            import uvicorn

            server = uvicorn.Server(
                uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning")
            )
            run = server.run
        worker = threading.Thread(target=run, daemon=True)
        worker.start()
        deadline = time.monotonic() + 8
        while True:
            try:
                with socket.create_connection(("127.0.0.1", PORT), timeout=0.2):
                    break
            except OSError:
                if not worker.is_alive() or time.monotonic() > deadline:
                    raise TimeoutError("Readiness check failed")
                time.sleep(0.05)
    except BaseException as exc:
        raise RuntimeError("Application startup failed: " + str(exc)[:500]) from exc
    try:
        yield
    finally:
        if hasattr(server, "serve_forever"):
            server.shutdown()
        else:
            server.should_exit = True
        worker.join(2)


PREAMBLE = """
import asyncio, pytest, sqlite3, requests, os
from importlib import import_module
def api(method,path,query,body):
    return requests.request(method,"http://127.0.0.1:8765"+path,params=query,json=body,timeout=5,allow_redirects=False)
def db_rows(table):
    with sqlite3.connect(os.environ["DATABASE_PATH"]) as db:
        return [list(row) for row in db.execute('SELECT * FROM "'+table+'" ORDER BY rowid')]
"""


def main():
    import pytest, coverage

    job = json.load(sys.stdin)
    ROOT.mkdir()
    for name, data in job["files"].items():
        dest = ROOT / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(base64.b64decode(data))
    os.chdir(ROOT)
    os.environ.update(
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        DATABASE_PATH="/work/test.sqlite",
        DATABASE_URL="sqlite:////work/test.sqlite",
        TESTING="1",
        HOME="/work",
        TMPDIR="/work",
    )
    cases = job["cases"]
    test = Path("/work/test_generated.py")
    test.write_text(PREAMBLE + "\n\n".join(c["code"] for c in cases))
    by_name = {c["name"]: c for c in cases}
    records = {}

    class Results:
        @pytest.fixture(autouse=True)
        def application(self, request):
            with serve(by_name[request.node.name]["app"]):
                yield

        def pytest_runtest_logreport(self, report):
            case = by_name[report.nodeid.split("::")[-1]]
            item = records.setdefault(
                case["id"],
                dict(
                    id=case["id"],
                    name=case["name"],
                    status="error",
                    duration=0,
                    message="",
                    stdout="",
                    stderr="",
                ),
            )
            item["duration"] += report.duration
            item.update(
                stdout=report.capstdout[-2000:], stderr=report.capstderr[-2000:]
            )
            if report.failed or report.skipped:
                item.update(
                    status="skipped"
                    if report.skipped
                    else "failed"
                    if report.when == "call"
                    else "error",
                    message=report.longreprtext[-3000:],
                )
            elif report.when == "call":
                item["status"] = "passed"
            if report.when == "teardown":
                emit(progress=len(records))

    sys.path[:0] = [str(ROOT), str(ROOT / "src")]
    cov = coverage.Coverage(
        source=[str(ROOT)],
        branch=True,
        config_file=False,
        data_file="/work/.coverage",
        omit=["*/tests/*", "*/test_*.py", "*/conftest.py"],
    )
    cov.start()
    rc = pytest.main(
        [
            "-q",
            "--disable-warnings",
            "--tb=short",
            "--noconftest",
            "-c",
            "/dev/null",
            "-p",
            "no:cacheprovider",
            str(test),
        ],
        plugins=[Results()],
    )
    cov.stop()
    report = None
    try:
        cov.json_report(outfile="/work/coverage.json", ignore_errors=True)
        report = json.loads(Path("/work/coverage.json").read_text())
    except Exception as exc:
        print("Coverage unavailable:", str(exc)[:300])
    emit(results=list(records.values()), exit=int(rc), coverage=report)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        try:
            sys.exit(
                subprocess.call([sys.executable, "-IB", __file__, "child"], timeout=55)
            )
        except subprocess.TimeoutExpired:
            sys.exit(124)
    try:
        main()
    except BaseException:
        traceback.print_exc()
        sys.exit(2)
