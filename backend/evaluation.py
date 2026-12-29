def classify(result):
    if result["status"] == "passed":
        return "Passed"
    if result["status"] == "skipped":
        return "Skipped"
    msg = result["message"]
    for marker, label in [
        ("ModuleNotFoundError", "Missing dependency"),
        ("ImportError", "Import failure"),
        ("Application startup failed", "Startup failure"),
        ("AssertionError", "Assertion failure"),
        ("DID NOT RAISE", "Missing exception"),
        ("Timeout", "Timeout"),
    ]:
        if marker in msg:
            return label
    return (
        "Test setup or teardown"
        if result["status"] == "error"
        else "Application exception"
    )


def summary(data):
    lines = data["num_statements"]
    branches = data.get("num_branches", 0)
    return dict(
        percent=round(data["percent_covered"], 1) if lines or branches else None,
        statements=lines,
        covered=data["covered_lines"],
        branches=branches,
        coveredBranches=data.get("covered_branches", 0),
    )


def evaluate(report, analysis, cases, results):
    for result in results:
        result["classification"] = classify(result)
    tested = {
        step["target"] for c in cases for step in c["spec"].get("steps", [c["spec"]])
    }
    untested = [f["route"] for f in analysis["flows"] if f["route"] not in tested]
    out = dict(
        modules=[],
        untested=[],
        unselected=untested,
        percent=None,
        limitations=[
            "Coverage measures exercised statements and branches. High coverage does not guarantee correctness.",
            "Selected routes may fail before reaching their handler. Runtime dispatch and external services are outside static analysis.",
        ],
    )
    if not report:
        out["limitations"].append("No coverage data returned.")
        return out
    out.update(summary(report["totals"]))
    measured = set()
    for name, detail in report["files"].items():
        name = name.removeprefix("/work/project/")
        measured.add(name)
        functions = []
        for fn, value in detail.get("functions", {}).items():
            if not fn:
                continue
            item = dict(name=fn, **summary(value["summary"]))
            functions.append(item)
            if item["statements"] and not item["covered"]:
                out["untested"].append(name + " · " + fn)
        out["modules"].append(
            dict(
                file=name,
                missing=detail["missing_lines"],
                functions=functions,
                **summary(detail["summary"]),
            )
        )
    out["unmeasured"] = sorted(
        set(analysis["modules"].values()) - measured - set(analysis["tests"])
    )
    return out
