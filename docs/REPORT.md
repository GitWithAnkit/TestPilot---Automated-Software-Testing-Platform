# TestPilot
## An evaluation of contract-based automated testing for Python applications

### Abstract

This project investigated whether static analysis and independently supplied requirements can produce useful tests for complete Python workflows. TestPilot combines a Flask control application, a React dashboard and disposable Docker jobs. In a five-project demonstration, 21 checks ran. Nineteen passed. Two detected the same intentional pricing error at different application layers. Nine additional proposed cases lacked an adequate specification and remained outside execution. The study shows how an independent expected value can expose a defect even when measured coverage is high. The sample is too small to estimate detection rates for arbitrary software.

### 1. Problem and research question

A generator that copies application logic into its own assertions can reproduce an error and declare the result correct. The research question was whether a testing platform can use static structure to choose targets while leaving the definition of correctness to an independent contract. A second question concerned whether the same platform could expose gaps in testing beyond a single coverage value.

The project scope includes Python libraries, multi-module functions, Flask and FastAPI applications and database-backed workflows. Basic Django support covers URL discovery. Tests address project behavior. The system does not modify the program under test.

### 2. Method

The analyzer parses source without importing the project. It records syntax, identifies import relationships and attempts to resolve local and imported names. Simple HTTP decorators connect handlers to reachable functions and candidate database operations. Users inspect the findings before running tests.

Independent evidence comes from explicit contracts, literal function examples or a documented default FastAPI validation rule. A template compiler converts supported inputs into pytest code. If no contract is available, a reviewer sees the candidate input and missing information. Optional model suggestions follow the same rule. Explicit requirements can themselves be mistaken, so each review includes the source.

Each job receives a fresh filesystem, a fixed package set and local-only application networking. Function checks import actual application modules inside Docker. HTTP checks use real requests against a running server. Database checks can compare the complete state of a test table. The report stores individual outcomes and coverage.py measurements. See [system design](ARCHITECTURE.md) for the use cases, data flow, controls and relational model.

### 3. Experimental design

The validation used purpose-built examples with known behavior and one deliberate arithmetic defect. Five runnable projects formed the demonstration set. A Django sample tested discovery separately. A second set tested absent contracts and application startup errors. Platform regression tests exercised the API, archive rejection, graph construction, AI mocks, execution boundaries, persistence, report export and a browser journey.

The implementation environment used Linux, Python 3.12.14, Node.js 24.22.3 and Docker Engine 29.9.2. The runner pins pytest 8.4.2 and coverage.py 7.10.7. The controlled build used a BuildKit certificate secret for HTTPS. Runtime jobs disabled external networking. The full automated command appears in the [installation guide](../README.md).

### 4. Results

| Demonstration project | Generated | Passed | Failed | Needs specification | Coverage |
| --- | ---: | ---: | ---: | ---: | ---: |
| inventory-api, FastAPI | 12 | 8 | 0 | 4 | 90.0% |
| checkout-service, Flask | 6 | 3 | 2 | 1 | 93.8% |
| orders-api, Flask and SQLite | 3 | 2 | 0 | 1 | 100.0% |
| shipping-tools, Python library | 6 | 3 | 0 | 3 | 62.5% |
| pricing-engine, multiple modules | 3 | 3 | 0 | 0 | 77.8% |
| **Total** | **30** | **19** | **2** | **9** | **84.8% mean** |

The dashboard rounds the pass rate to 90% based on 19 of 21 executed tests. Each multi-step case counts once. Average coverage is the arithmetic mean of five combined statement and branch percentages, rounded to one decimal place. It gives every measured run equal weight. It does not pool all executable lines. The report enumerates unmeasured modules separately.

#### Checkout defect

A coupon of 20 on a price of 100 requires a total of 80. The implementation adds the coupon and returns 120. One assertion checks the function directly. Another sends an HTTP request through Flask and checks the response body. Both failed. The suite exercised 13 of 14 statements and both measured branch destinations. Checking HTTP status alone would have missed the defect. See the [saved report](checkout-report.pdf).

#### Persistence and coverage gaps

The orders workflow creates an order, checks the row, reads the order through the API, deletes it and verifies both the empty table and the empty HTTP response. The separate invalid-input check rejects an incomplete order. Both passed. All eight inventory checks also passed, but the location handler and reorder function remained untouched. These omissions identify concrete requirements for a later suite.

#### Negative and unsupported cases

| Input | Observed outcome |
| --- | --- |
| storefront | Discovered path and re_path declarations. No Django tests ran. |
| unspecified | Generated draft scenarios and rejected execution of an incomplete case. |
| broken-startup | Recorded one setup error classified as an application startup failure. |
| Non-Python and malformed archives | Rejected before project execution. |
| Traversal, duplicate, special, oversized, high-ratio and excess-entry archives | Rejected during upload. |
| Missing Docker and simulated time limit | Produced actionable failures. The simulated timeout exercised cleanup. |
| Missing key, mocked valid response, extra executable field and HTTP 429 | Kept local planning available and rejected invalid advice. |

### 5. Verification

The full platform suite passed **30 checks in 123.49 seconds**, with real Docker and browser tests enabled. These 30 regression checks are separate from the 30 candidate cases in the demonstration. The platform tests count detection of a known defect as success when the application assertions fail as intended.

Playwright uploaded a ZIP, inspected a route, generated a suite, ran selected cases, opened coverage, downloaded a PDF and verified dark mode and mobile project visibility. Regression tests reopened saved data from a fresh application instance and verified deletion cascades. Manual rendering checks covered desktop, tablet, phone and both pages of the sample report. The test cycle exposed a non-root image permission problem, an argument parsing bug, hidden mobile table cells and a PDF empty-section regression. The final pass includes fixes for all four.

#### Live Gemini follow-up

The server made a successful structured request to Google using gemini-3.5-flash-lite. The inventory-api trial shared only the bundled project's target names and route patterns. TestPilot retained four proposed inputs, rejected one invalid draft and preserved the original twelve local cases. Playwright confirmed that the four drafts were visible and disabled for execution. The review form preserved the selected target and objective. The API returned HTTP 422 when asked to run a draft without a contract.

The new suite lives in the sample project's history. It introduces no new execution outcomes and is separate from the original five-run demonstration. No actual user-uploaded project was sent to Google for this verification.

### 6. Threats to validity

The examples are small and use synthetic requirements. There is no comparison against a manually written suite, no representative estimate of testing effort saved and no evidence that all possible defects would be caught. The default validation check assumes ordinary FastAPI behavior. A custom exception handler can change its expected status. The analyzer cannot reliably reconstruct runtime dispatch, factory configuration or external dependencies. Docker restricts the execution environment but does not guarantee security or trustworthy measurements against a hostile project. The regression suite uses mocks for Gemini. A separate live trial confirms connectivity and draft handling on one sample. It cannot establish general model quality.

### 7. Conclusion

Within the supported examples, independent expected results allowed the platform to detect an error across two layers, verify persistent state and identify untested functionality. The main remaining constraint is specification quality. An explicit missing requirement is more useful to a reviewer than a passing assertion whose expected value came from the same implementation.

### References and reproducibility

- [Python AST documentation](https://docs.python.org/3.12/library/ast.html) describes the parser and node model.
- [pytest documentation](https://docs.pytest.org/en/stable/) covers test collection, fixtures and reporting hooks.
- [coverage.py branch measurement](https://coverage.readthedocs.io/en/latest/branch.html) explains the combined denominator.
- [Docker container execution](https://docs.docker.com/engine/containers/run/) documents runtime constraints.
- [FastAPI validation handling](https://fastapi.tiangolo.com/tutorial/handling-errors/) documents request validation and overrides.
- Google's [model directory](https://ai.google.dev/gemini-api/docs/models), [structured outputs](https://ai.google.dev/gemini-api/docs/structured-output) and [Interactions API](https://ai.google.dev/gemini-api/docs/interactions) informed the optional provider adapter.
- The [sample sources](../samples/), [regression tests](../tests/) and [development log](../PROJECT_PROGRESS.md) accompany this report.

### Follow-up verification record

After the Gemini integration changes, the complete platform regression suite passed 33 tests in 117.47 seconds. The three new tests cover the review workflow and rejection of invalid drafts, including a mixed response with both valid and invalid proposals. The original demonstration table remains a record of the first five runs.
