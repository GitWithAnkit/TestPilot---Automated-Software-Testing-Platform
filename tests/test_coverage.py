from backend.evaluation import evaluate


def test_uncovered():
    s = dict(
        num_statements=2,
        covered_lines=0,
        percent_covered=0,
        num_branches=2,
        covered_branches=0,
    )
    data = dict(
        totals=s,
        files={
            "app.py": dict(
                summary=s, missing_lines=[3, 4], functions={"f": dict(summary=s)}
            )
        },
    )
    r = [dict(status="failed", message="AssertionError")]
    result = evaluate(
        data,
        dict(modules={"app": "app.py"}, tests=[], flows=[dict(route="GET /")]),
        [],
        r,
    )
    assert result["unselected"] == ["GET /"] and result["untested"] == ["app.py · f"]
    assert r[0]["classification"] == "Assertion failure"
