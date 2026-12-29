# TestPilot development log

Milestones follow upload, discovery, planning, execution, evaluation, UI, validation and handoff. Each entry identifies changed areas, acceptance checks and remaining scope. The Git log records exact file lists.

## 1 · Foundation
Created the Flask package, versioned SQLite schema, archive reader, environment template and API fixtures. Store the validated original archive as a private BLOB so deletion and upload are atomic and no extracted project exists on the host. Single trusted operator. Next step is static discovery.

Foundation acceptance passed 9 tests.

## 2 · Static discovery
Added analyze.py and discovery.py, analysis routes and graph tests. Bounded AST worker, framework imports, route decorators, method calls, SQL and reachable flows. Check with graph fixture, parse failure and Django discovery. Flow order is reachability only. Next is independent oracle handling.
Corrected positional-only argument handling and fixture response access. All 11 checks pass.

## 3 · Planning and generation
Added planning.py, ai.py, doctest literal extraction and immutable suite review API. Use reviewed JSON specifications for HTTP, function, exception and SQLite assertions. AI suggestions can only supply draft inputs and prose. Verified Google's models, Interactions and structured output documentation. No live credential. Tested missing specifications, wrong implementation, invalid model output and mocked structured advice. Next is execution.
