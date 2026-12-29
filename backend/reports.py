import io
import json
import textwrap

from flask import abort, send_file
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from .db import PROJECTS, connect, decode, dump, now, one, uid
from .execution import session
from .planning import suite


def snapshot(db, rid):
    r = session(db, rid)
    if r["status"] in ("queued", "running"):
        abort(409, "Run in progress")
    s = suite(db, r["suite"])
    a = decode(one(db, "SELECT * FROM analyses WHERE id=?", s["analysis"]), "data")
    p = one(db, PROJECTS + " WHERE p.id=?", a["project"])
    coverage = db.execute("SELECT data FROM coverage WHERE run=?", (rid,)).fetchone()
    return dict(
        project=p,
        analysis=a,
        suite=s,
        run=r,
        coverage=json.loads(coverage[0]) if coverage else None,
    )


def pdf(report):
    stream = io.BytesIO()
    doc = Canvas(stream, pagesize=A4)
    doc.setTitle("TestPilot testing report")
    y = 0

    def page():
        nonlocal y
        if y:
            doc.showPage()
        doc.setFillColorRGB(0.32, 0.24, 0.83)
        doc.setFont("Helvetica-Bold", 12)
        doc.drawString(42, 794, "TestPilot    /    Test report")
        doc.setFont("Helvetica", 9)
        doc.drawRightString(
            550, 794, report["created"][:10] + "     /     " + str(doc.getPageNumber())
        )
        doc.setStrokeColorRGB(0.85, 0.86, 0.92)
        doc.line(42, 781, 550, 781)
        y = 750

    def write(t, heading=False):
        nonlocal y
        for line in textwrap.wrap(str(t).replace("→", "->"), 29 if heading else 92):
            if y < (96 if heading else 52):
                page()
            doc.setFont(
                "Helvetica-Bold" if heading else "Courier", 15 if heading else 9
            )
            doc.setFillColorRGB(0.14, 0.14, 0.26)
            doc.drawString(42, y, line)
            y -= 22 if heading else 13
        y -= 5

    page()
    data = report["data"]
    p, r, a, s, c = [
        data[k] for k in ["project", "run", "analysis", "suite", "coverage"]
    ]
    a = a["data"]
    write(p["name"], True)
    write(
        f"{p['files']} files  /  {p['size']} bytes  /  Run {r['id']}  /  {r['status'].upper()}"
    )
    write("Technologies: " + ", ".join(p["technologies"] or ["Python"]))
    write(
        f"{len(a['functions'])} functions, {len(a['classes'])} classes, {len(a['routes'])} routes and {len(a['database'])} database findings."
    )
    stats = r["summary"]
    if r["status"] == "error":
        write(stats["error"])
    else:
        write(
            f"{stats['passed']} passed   /   {stats['failed']} failed   /   {stats['skipped']} skipped   /   {stats['error']} errors   /   {stats['duration']:.2f}s"
        )
    if c:
        write("Coverage and gaps", True)
        write(
            f"Overall {c['percent']}% | Statements {c['covered']}/{c['statements']} | Branches {c['coveredBranches']}/{c['branches']}"
            if c["percent"] is not None
            else "No measured coverage"
        )
        for m in c["modules"]:
            write(f"{m['file']}  {m['percent']}%  Missing lines: {m['missing']}")
        for key in ["untested", "unselected", "unmeasured"]:
            write(key + ": " + str(c.get(key, [])))
        for t in c["limitations"]:
            write(t)
    write("Generated cases and outcomes", True)
    for item in s["cases"]:
        result = next((x for x in r["results"] if x["id"] == item["id"]), {})
        write(
            item["category"]
            + " / "
            + item["target"]
            + " / "
            + result.get("status", "Not run")
        )
        write(item["objective"] + " | " + item["source"] + " | " + item["status"])
        write(dump({k: v for k, v in item["spec"].items() if k != "objective"}))
        if item.get("missing"):
            write(item["missing"])
        if result:
            write(
                result["classification"]
                + "  "
                + str(round(result["duration"], 3))
                + "s "
                + result["message"]
            )
    for title, key in [
        ("API routes", "routes"),
        ("Database operations", "database"),
        ("Inferred workflows", "flows"),
        ("Unresolved references", "unresolved"),
        ("Limitations", "deferred"),
    ]:
        write(title, True)
        for item in a[key][:150] or ["None detected"]:
            if isinstance(item, str):
                write(item)
            elif key == "routes":
                write(
                    f"{item['method']} {item['path']}  ->  {item['handler']} ({item['framework']})"
                )
            elif key == "flows":
                write(item["route"] + "  ->  " + " / ".join(item["reachable"]))
            elif key == "database":
                write(
                    f"{item['owner']} line {item['line']}  /  {item['operation']} {item.get('table') or ''} ({item['quality']})"
                )
            else:
                write(item)
        if len(a[key]) > 150:
            write(
                "Showing the first 150 entries. See the saved JSON report for all findings."
            )
    doc.save()
    stream.seek(0)
    return stream


def register(app, path):
    @app.post("/api/runs/<rid>/reports")
    def save(rid):
        with connect(path) as db:
            data = snapshot(db, rid)
            key = uid()
            db.execute(
                "INSERT INTO reports VALUES(?,?,?,?)",
                (key, data["project"]["id"], now(), dump(data)),
            )
            return {"id": key}, 201

    def load(key):
        with connect(path) as db:
            return decode(one(db, "SELECT * FROM reports WHERE id=?", key), "data")

    @app.get("/api/reports/<key>")
    def get(key):
        return load(key)

    @app.get("/api/reports/<key>/pdf")
    def download(key):
        return send_file(
            pdf(load(key)),
            mimetype="application/pdf",
            as_attachment=True,
            download_name="TestPilot-" + key[:8] + ".pdf",
        )
