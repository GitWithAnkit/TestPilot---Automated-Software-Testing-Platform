import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone


def uid():
    return uuid.uuid4().hex


def now():
    return datetime.now(timezone.utc).isoformat()


def dump(value):
    return json.dumps(value, allow_nan=False, separators=(",", ":"))


SCHEMA = """
CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,name TEXT,created TEXT,size INTEGER,files INTEGER,archive BLOB);
CREATE TABLE IF NOT EXISTS analyses(id TEXT PRIMARY KEY,project TEXT REFERENCES projects ON DELETE CASCADE,created TEXT,data TEXT);
CREATE TABLE IF NOT EXISTS suites(id TEXT PRIMARY KEY,analysis TEXT REFERENCES analyses ON DELETE CASCADE,created TEXT,notice TEXT);
CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY,suite TEXT REFERENCES suites ON DELETE CASCADE,data TEXT);
CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,suite TEXT REFERENCES suites ON DELETE CASCADE,created TEXT,status TEXT,progress INTEGER,selection TEXT,summary TEXT);
CREATE TABLE IF NOT EXISTS results(run TEXT REFERENCES runs ON DELETE CASCADE,case_id TEXT REFERENCES cases ON DELETE CASCADE,status TEXT,data TEXT,PRIMARY KEY(run,case_id));
CREATE TABLE IF NOT EXISTS coverage(run TEXT PRIMARY KEY REFERENCES runs ON DELETE CASCADE,data TEXT);
CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY,project TEXT REFERENCES projects ON DELETE CASCADE,created TEXT,data TEXT);
CREATE INDEX IF NOT EXISTS analysis_project ON analyses(project,created);
CREATE INDEX IF NOT EXISTS suite_analysis ON suites(analysis,created);
CREATE INDEX IF NOT EXISTS case_suite ON cases(suite);
CREATE INDEX IF NOT EXISTS run_suite ON runs(suite,created);
CREATE INDEX IF NOT EXISTS report_project ON reports(project,created);
PRAGMA user_version=1;
"""


@contextmanager
def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            yield db
    finally:
        db.close()


def initialize(path):
    with connect(path) as db:
        if db.execute("PRAGMA user_version").fetchone()[0] > 1:
            raise RuntimeError("Newer database schema")
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
        db.execute(
            "UPDATE runs SET status='error',summary=? WHERE status IN ('queued','running')",
            (dump(dict(error="Server restarted")),),
        )


def rows(db, sql, *params):
    return [unpack(dict(r)) for r in db.execute(sql, params)]


def one(db, sql, *params):
    from flask import abort

    r = db.execute(sql, params).fetchone()
    if r is None:
        abort(404, "Record not found")
    return unpack(dict(r))


PROJECTS = """SELECT p.id,p.name,p.created,p.size,p.files,
(SELECT json_extract(data,'$.technologies') FROM analyses WHERE project=p.id ORDER BY created DESC LIMIT 1) technologies_json,
(SELECT count(*) FROM analyses WHERE project=p.id) analyses,
(SELECT count(*) FROM suites s JOIN analyses a ON s.analysis=a.id WHERE a.project=p.id) suites,
(SELECT count(*) FROM cases c JOIN suites s ON c.suite=s.id JOIN analyses a ON s.analysis=a.id WHERE a.project=p.id) cases,
(SELECT count(*) FROM runs r JOIN suites s ON r.suite=s.id JOIN analyses a ON s.analysis=a.id WHERE a.project=p.id) runs
FROM projects p"""
HISTORY = """SELECT r.*,a.project,p.name FROM runs r JOIN suites s ON r.suite=s.id JOIN analyses a ON s.analysis=a.id JOIN projects p ON p.id=a.project"""


def decode(row, *keys):
    for k in keys:
        row[k] = json.loads(row[k]) if row[k] else None
    return row


def details(db, pid):
    p = one(db, PROJECTS + " WHERE p.id=?", pid)
    p["history"] = rows(
        db, "SELECT id,created FROM analyses WHERE project=? ORDER BY created DESC", pid
    )
    p["plans"] = rows(
        db,
        "SELECT s.* FROM suites s JOIN analyses a ON s.analysis=a.id WHERE a.project=? ORDER BY s.created DESC",
        pid,
    )
    p["sessions"] = [
        decode(r, "selection", "summary")
        for r in rows(db, HISTORY + " WHERE a.project=? ORDER BY r.created DESC", pid)
    ]
    return p


def unpack(row):
    if "technologies_json" in row:
        row["technologies"] = json.loads(row.pop("technologies_json") or "[]")
    return row
