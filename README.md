# TestPilot

TestPilot turns Python application contracts into reviewable pytest suites. It discovers HTTP handlers, follows calls into service modules, runs selected checks in Docker and stores the results alongside coverage and PDF reports.

[API and contracts](docs/API.md) · [System design and diagrams](docs/ARCHITECTURE.md) · [Academic report and evaluation](docs/REPORT.md) · [Presentation](docs/TestPilot-presentation.pptx) · [Example PDF](docs/checkout-report.pdf) · [Development log](PROJECT_PROGRESS.md)

## Run locally

Use Python 3.12, Node.js 22.12+ or 24, npm and Docker Engine with BuildKit for test execution. Static analysis works independently of Docker. Linux is the fully tested host. The Windows worker uses native Job Objects and was tested here with simulated Windows system calls. Run one server process per data directory. The default server is for a trusted single operator on localhost. Keep it behind an authenticated private boundary if accessed remotely.

### Updating an existing Windows installation

Stop the backend with Ctrl+C. In the existing TestPilot folder containing README.md, replace only backend/analyze.py and backend/discovery.py with their updated versions. Keep the original data directory, virtual environment and .env. Restart the backend from that same directory using your usual command. Reopen **Projects**, select the uploaded project and choose **Analyze project** or **Analyze again**. No re-upload or frontend rebuild is needed for this patch.

### Fresh install on Windows

In PowerShell, run the following from the repository root. Use Docker Desktop in Linux container mode for the image build and test runs. You can skip the Docker command while checking static analysis.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
docker build -t testpilot-runner:1 runner
.\.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:3000 --call backend.app:create_app
```

### Fresh install on Linux

Run these commands from the repository root.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
docker build -t testpilot-runner:1 runner
waitress-serve --listen=127.0.0.1:3000 --call backend.app:create_app
```

Open [the dashboard](http://127.0.0.1:3000/). The API and React production build share one origin. A fresh installation starts empty. For development, leave the API running and use `npm --prefix frontend run dev` in another terminal. Vite proxies /api to port 3000.

The Docker build downloads the pinned runner packages. For a managed network that requires a local CA, use the supplied BuildKit variant with your trusted certificate bundle.

```sh
docker build --secret id=ca,src=/etc/ssl/certs/ca-certificates.crt -f runner/Dockerfile.ca -t testpilot-runner:1 runner
```

## Demonstrate the product

To reproduce the dashboard examples, run `python demo.py` once with the virtual environment active, after building the image and before starting the server. Each invocation adds new projects and runs. The importer uses the same API as the dashboard. Two failures in checkout-service are intentional. The server persists the resulting records through restarts.

For a manual demonstration, create a sample ZIP from the repository root with `python -m zipfile -c checkout-service.zip samples/checkout-service`.

1. Choose **Upload project** and select the ZIP. Open **Analyze project**. Under **API routes**, trace POST /checkout to totals.charge.
2. Choose **Generate tests**, then **Generate suite**. Expand the API test for a discount. The supplied testpilot.json contract expects 80 on an order of 100 with a coupon of 20. GET /currency needs a specification.
3. Choose **Run selected (5)**. Inspect the two failed assertions. The function and the HTTP endpoint both return 120.
4. Open **Coverage**. The suite reaches 93.8% and leaves the currency handler untouched. Select **Create report**, then **Export PDF**. Reopen the snapshot under **Reports**.
5. For a passing database example, repeat with `samples/orders-api`. A multi-step test inspects the SQLite rows after writes and checks the HTTP responses.
6. For missing contracts, upload `samples/unspecified`. Add a requirement you trust in **Add specifications** and regenerate. For instance, if the business requirement is 20% of the input, use `[{"target":"rules.discount","args":[100],"expected":20}]`. The deliberate 21% implementation will then disagree.

## Prepare a project

- Supply a ZIP with .py files. Keep it under 10 MiB compressed, 24 MiB expanded, 2 MiB per file, 500 entries and 150:1 per-entry compression. Use store or deflate. A single enclosing folder is normally stripped.
- Exclude .git, virtual environments, caches, compiled files, nested ZIPs, private keys, .env files and databases. Remove all credentials, production configuration, confidential logs and customer data. Archive filtering cannot identify every secret.
- Put importable Python modules at the project root or in src/. Declare Flask or FastAPI instances at module scope. Keep startup side effects inside a main guard. Provide a root testpilot.json array or add contracts in the UI. See the [format and examples](docs/API.md).
- The runner only uses the packages in [its image](runner/requirements.txt) and their dependencies. It never installs requirements from uploaded archives. Include extra trusted dependencies through a reviewed image build. The API image setting accepts an administrator-selected local tag.
- Use DATABASE_PATH or DATABASE_URL for the temporary SQLite database. Each run starts clean. Cases within one run share state. Keep related steps together and avoid order dependencies across cases.
- Database drivers, ORM imports and Django URLs can appear in discovery even where execution is unavailable. Django view execution, router mounting, factories, WebSockets, remote databases, browser UI testing of uploaded projects and arbitrary startup commands are outside this release.

## Configuration and data

An environment file is optional. Copy .env.example to .env only if no .env exists. Restart the server after edits. Shell environment values take precedence.

| Setting | Default | Effect |
| --- | --- | --- |
| TESTPILOT_DATA | data | Private directory for pilot.sqlite and its journal |
| TESTPILOT_IMAGE | testpilot-runner:1 | Local image tag. Automatic pulls are disabled |
| GEMINI_API_KEY | unset | Optional server credential. Never put it in a ZIP or browser bundle |
| GEMINI_MODEL | gemini-3.5-flash-lite | Configurable Gemini model |

Gemini runs only when requested. The request includes up to 60 discovered target names and route patterns. Review those names before enabling it. Source bodies, contracts and run logs are excluded. The adapter requests stateless structured output. Human requirements and deterministic templates control executable assertions. A live trial with the bundled inventory project validated four suggestions and filtered out one invalid draft. Counts vary by response. Automated tests use mocks to avoid spending quota.

### Use Gemini

1. Set GEMINI_API_KEY in the server environment or a private .env file with owner-only permissions. Restart the server after changing it. This source distribution excludes credentials. Keep credentials out of pasted text and rotate exposed values.
2. Open **Settings**. A configured key enables the option. TestPilot only marks success after a validated response. The last request summary is in memory and resets on restart.
3. Open **Test generation** for an analyzed project. Check **Ask Gemini for suggestions** and choose **Generate suite**. This sends a request to Google and may consume API quota. No request runs on startup or while viewing a project.
4. Expand a **Gemini suggestion** and choose **Add specification**. Review its proposed input. Supply the expected result, HTTP status or exception from a trusted source, then generate a new suite and review the resulting assertion. Leave Gemini unchecked for this follow-up if you only want to compile your contract.

The server needs HTTPS access to generativelanguage.googleapis.com. If your private server requires an outbound proxy, ensure its service environment receives your trusted HTTPS_PROXY, NO_PROXY and SSL_CERT_FILE settings. Do not disable certificate verification.

Back up the complete private directory while the server is stopped, or use SQLite's online backup API. Normal startup preserves completed records and marks interrupted runs as errors. Project deletion cascades through the linked history. Database files contain original archives, source fragments, results and logs in plaintext. File deletion does not guarantee forensic erasure.

## Validate the installation

```sh
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
npm --prefix frontend run build
# Install Chromium through Playwright if no system chromium exists
python -m playwright install chromium
PILOT_BROWSER=1 PILOT_DOCKER=1 python -m pytest -q
```

The first test command skips browser and real-container checks. The complete command requires the runner image and a built frontend. It creates temporary databases and exercises real application paths. Results and limits appear in the [evaluation](docs/REPORT.md).

## Troubleshooting

- If the dashboard returns 404, build frontend/dist and restart from the repository root.
- For an execution error, check `docker info` and `docker image inspect testpilot-runner:1` as the same user running TestPilot. No host execution fallback exists.
- For startup errors, check that the named app imports with the image dependencies, that startup needs no external service, and that the module does not call a blocking server at import time.
- If you see the old generic analysis error on Windows, confirm the server is running from the patched directory. The previous release imported the Unix-only resource module before opening any Python files.
- If process limit initialization fails, try launching from a normal PowerShell window or running the backend in WSL. If a specific CPU, memory or output limit is reached, remove large generated Python modules or split the source tree. See **Project analysis → Limitations** for skipped files and expressions.
- If Gemini is unavailable, leave the AI checkbox clear and use local planning. Rate limits and invalid responses appear in the suite notice.
