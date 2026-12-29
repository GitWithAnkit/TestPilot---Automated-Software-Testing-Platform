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
14 checks passed through phase 3.

## 4 · Execution
Implemented backend/execution.py, runner Dockerfile, fixed dependency set and harness, asynchronous queue, timeout, cleanup and runner tests. Host receives bounded output only. The first non-root run caught image file permissions. COPY now sets mode 0644. Real rerun passed the Flask ping and detected the deliberate defect (1 pass, 1 failure, 100% coverage). Image built with a temporary BuildKit CA secret to satisfy Cloud TLS. Phase 5 adds detail to coverage.

## 5 · Evaluation
Added evaluation.py, coverage detail and tests for zero-hit functions, branch totals, route gaps and failure classification. Retained coverage.py's combined percentage, with separate statement and branch counts. The offline suite passes 16 checks with one Docker check gated by PILOT_DOCKER. UI and export follow.

## 6 · Integrated user interface
Added React and Vite, responsive CSS and flight illustration, all eight sections, activity and computed outcome chart, dark theme, project history, test review, coverage gaps, reports.py and PDF snapshots. npm run build passed. Verified at 1440, 1120 and 390 px. Fixed hidden mobile project names and banner sizing. Playwright submitted a ZIP, generated and ran five selected cases in Docker, checked both failures and 93.8% coverage, exported PDF and switched themes. Reviewed PDF pages. Phase 7 expands the bundled scenarios and failure checks.

## 7 · End-to-end acceptance

Added requirements-dev.txt and tests/test_samples.py, expanded planner and runner tests, reduced path validation overhead, and fixed the report renderer. The first comprehensive run caught a PDF regression in which an empty section's text was indexed as a finding. Repaired the renderer and checked all five example PDF responses and both pages of the checkout report.

Final integrated run used PILOT_BROWSER=1 PILOT_DOCKER=1 python -m pytest -q --tb=short. **30 checks passed in 123.49 seconds, zero skipped.** This includes real Flask, FastAPI, SQLite, multi-module, library and deliberate defect tests, a startup exception, basic Django discovery, unspecified cases, invalid inputs, missing Docker and mocked timeout cleanup. The sample dashboard separately records 19 passes and two expected failures across five real runs. No runner containers remained. Gemini calls used mocks. Phase 8 is documentation and delivery.

## 8 · Documentation and delivery

Completed README.md, docs/API.md, docs/ARCHITECTURE.md, docs/REPORT.md, docs/checkout-report.pdf, docs/TestPilot-presentation.pptx and runner/Dockerfile.ca. The BuildKit variant reproduces the certificate setup used in Cloud. Validated the documented JSON contracts against the inventory and orders catalogs, checked relative links, read both pages of the PDF, and validated the seven-slide PowerPoint package and its speaker notes. The dashboard, health and project endpoints returned 200 on the non-loopback interface after the environment resumed. The private Cloud preview uses port 3000 and restart-on-wake.

**Delivery status** — The eight milestones are complete for the documented subset. The initial release used Gemini mocks. See the follow-up below for live verification. Django execution, arbitrary dependency installation, unsupported dynamic routes and public multi-user hosting remain outside the supported set. See docs/REPORT.md for the final measurements and docs/ARCHITECTURE.md for security and operational limits. All project checkpoints are local.

## Follow-up · Live Gemini verification

Configured the private preview with an owner-readable, Git-ignored environment file. Added process-local provider status to Settings and the health response. The runner starts the Docker client without the API key. Gemini requests carry the key in a header that urllib does not forward on redirects.

A direct request returned HTTP 200. The preview initially lacked the required HTTPS proxy configuration. After restoring the workspace's network settings, one malformed proposal caused the whole response to fall back to local planning. Updated backend/ai.py to check each draft independently and report rejected proposals. Updated planning, execution, the React UI, tests, API reference, guide, report and presentation.

The final live inventory-api trial used gemini-3.5-flash-lite. The saved suite contains twelve local cases and four validated Gemini drafts. One additional draft failed validation. Playwright verified the review form and the Settings status. The run endpoint returned 422 for a draft without an oracle. Only bundled targets were shared during validation. Removed the two unused inventory test suites generated during diagnosis, retaining the successful trial.

Final regression run with PILOT_BROWSER=1 and PILOT_DOCKER=1 passed **33 tests in 117.47 seconds**, zero skipped. Regression tests continue to use mock responses to avoid model charges. Live verification was separate. Verified the sample suite, settings, API responses, built assets, database, source files and distribution package for credential exclusion.

## Follow-up · Windows analysis repair

The original analyzer imported the POSIX-only resource module before reading input. A worker without that module exited even for a four-byte Python file, and the API reported the same size warning for all nonzero exit codes. Updated backend/analyze.py to apply a Windows Job Object on native Windows, retain limits on POSIX, and preserve findings when one expression is too deep or one module exhausts the parser memory budget. Updated backend/discovery.py to retain Windows OS paths in the otherwise clean worker environment, use explicit UTF-8, omit unrelated asset bodies and distinguish failures. No new dependency, schema change, credentials or frontend update is required.

Verified two matching saved uploads had identical bytes. The 4,843-byte archive with six files produced four functions and four routes on Linux and identical results in the Windows branch with mocked system calls and the resource module unavailable. No uploaded code was executed for this check. Native Windows remains unverified. Reproduced the old recursion, output-size and memory errors with synthetic inputs, verified the revised handling and added six regression tests in tests/test_analysis.py. The offline suite passed 31 checks with eight integration checks skipped. A focused run with Docker and Playwright enabled passed 25 checks including the browser workflow. Updated README.md and docs/ARCHITECTURE.md with Windows instructions and troubleshooting.
