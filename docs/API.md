# HTTP API and contract format

All routes below are relative to /api. Responses use JSON except for the PDF. Errors use `{"error":"message"}`. All writes require `X-TestPilot: 1`. This header reduces accidental cross-origin submissions and provides no authentication. The browser uses the same origin as Flask.

| Method and path | Request and response |
| --- | --- |
| GET /health | API status, key presence, model name and last_gemini_request. No call to the provider or Docker |
| GET /projects | Project list with counts, run history and report index |
| POST /projects | Multipart field file containing a ZIP. Returns project metadata and id with 201 |
| GET /projects/{pid} | Metadata and analysis history, plans and sessions |
| DELETE /projects/{pid} | Cascading deletion. Returns 409 while busy |
| POST /projects/{pid}/analysis | Empty request. Returns a new analysis snapshot with 201 |
| GET /analyses/{aid} | Saved findings in data |
| POST /analyses/{aid}/plan | Optional JSON object with specs array and ai boolean. Preview only |
| POST /analyses/{aid}/suites | Same input. Saves new suite and cases with 201 |
| GET /suites/{sid} | Review cases, sources, specifications and pytest bodies |
| POST /suites/{sid}/runs | JSON cases array of 1–80 distinct ready case IDs. Returns queued run id with 202 |
| GET /runs/{rid} | Poll progress and status. Terminal states are passed, failed and error |
| GET /runs/{rid}/results | Same session including final summary, log and individual results |
| GET /runs/{rid}/coverage | Statement, branch and function detail, missing lines and gaps when available |
| POST /runs/{rid}/reports | Freezes a completed run and linked records. Returns report id with 201 |
| GET /reports/{id} | Full saved snapshot |
| GET /reports/{id}/pdf | Download a PDF attachment |

Validation errors return 400, 413, 415 or 422. Missing records return 404. Missing write headers return 403. Active runs prevent report creation and project deletion with 409. A full queue returns 429. Unexpected application errors return a generic 500. Use project history to retrieve older IDs.

## Example calls

```sh
base=http://127.0.0.1:3000/api
curl -H 'X-TestPilot: 1' -F file=@checkout-service.zip "$base/projects"
curl -X POST -H 'X-TestPilot: 1' "$base/projects/$pid/analysis"
curl -H 'X-TestPilot: 1' -H 'Content-Type: application/json' -d '{"specs":[],"ai":false}' "$base/analyses/$aid/suites"
curl "$base/suites/$sid"
curl -H 'X-TestPilot: 1' -H 'Content-Type: application/json' -d "{\"cases\":[\"$case_id\"]}" "$base/suites/$sid/runs"
curl "$base/runs/$rid"
curl "$base/runs/$rid/coverage"
curl -X POST -H 'X-TestPilot: 1' "$base/runs/$rid/reports"
curl "$base/reports/$report_id/pdf" -o report.pdf
```

Set each shell variable to the id returned by the previous step. Choose case_id from a reviewed ready case. Poll the run until it reaches a terminal state before asking for coverage or creating a report.

## Optional Gemini planning

Send the JSON boolean ai set to true on either planning endpoint. Omitting it keeps the request local. An unavailable provider leaves the local cases in place. The suite notice describes fallback or rejected drafts. The server checks the response structure, target membership and input fields before accepting each draft. A review case has source Gemini suggestion, status Needs spec and null code. Selecting its ID for execution returns 422. To use it, review its inputs and include an explicit contract in a subsequent specs array.

GET /health returns last_gemini_request as null until a provider attempt in the current server process. Afterward it contains the UTC time, validated draft count and a sanitized notice. The health endpoint does not trigger chargeable requests.

## Test planning

The root file testpilot.json and the UI specifications editor both take a JSON array. The API wraps UI specifications in the specs field. Each object defines one independent expectation or a sequence of steps. Archive contracts and editor entries are additive. Generating again creates a separate suite. Check old contracts before reusing them.

```json
[
  {"target":"stock.available","args":[15],"expected":true},
  {"target":"stock.available","kwargs":{"quantity":-1},"raises":"ValueError"},
  {"target":"GET /inventory","query":{"quantity":16},"status":200,"expected":{"available":false}},
  {"target":"GET /locations/{site}","path":"/locations/nyc","status":200,"keys":["location"]},
  {"target":"GET /inventory","query":{"quantity":"invalid"},"status":422}
]
```

For functions use a dotted public module function name, args and/or kwargs, and an exact expected JSON value, including null when intended. The alternative raises accepts ValueError, KeyError, LookupError, TypeError, ZeroDivisionError, IndexError, RuntimeError, OverflowError and AssertionError. Values use Python equality semantics. Async functions run via asyncio.run.

For APIs use the method and decorator path as the target. Supply a concrete local path for placeholders and an integer status. Optional query and json fields supply request data. Optional expected checks the complete JSON response and keys checks the presence of object fields. A status-only check cannot validate the response body. Redirects are disabled. Use one distinct target per method and route across the project.

For a workflow give an objective and 1–12 steps. HTTP steps use a single application. A table and rows assertion compares a complete test SQLite table in rowid order. The table name must be a simple identifier. This feature accepts no free-form SQL.

```json
[
  {
    "objective":"Persist an order and read it back",
    "steps":[
      {"target":"POST /orders","json":{"item":"Tea"},"status":201,"table":"orders","rows":[[1,"Tea"]]},
      {"target":"GET /orders","status":200,"expected":{"items":["Tea"]}}
    ]
  }
]
```

Each source can supply up to 80 specifications and 64 KB of serialized JSON. The planner returns up to 180 cases. Planning also recognizes simple single-line literal doctest pairs and proposes a missing-query 422 check for supported FastAPI signatures. Review custom error handlers first. The planner never uses the implementation's return expression as an oracle.

The Ready status means a check has an explicit source and can run. It does not certify that the source is correct. Needs spec cases contain proposed inputs, an objective and the missing information. They have no runnable code. A reviewer can supply a contract and regenerate. Cases with code are selected by ID and the backend loads their stored bodies. The run API accepts no caller-supplied program.
