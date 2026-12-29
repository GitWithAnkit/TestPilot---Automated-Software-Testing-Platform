# System design and implementation

## System architecture

TestPilot uses a single Flask application, a bounded background queue and a local SQLite file. The React production build ships with the Flask server. The operating boundary separates static inspection from importing and executing project code.

```mermaid
flowchart LR
    UI[React dashboard] <-->|HTTP| API[Flask API]
    API <--> DB[(SQLite)]
    API --> ZIP[ZIP validation]
    ZIP --> AST[Resource-limited AST worker]
    AST --> Plan[Contract planner]
    Plan -. Optional target names .-> AI[Gemini adapter]
    AI -. Draft suggestions .-> Plan
    Plan --> DB
    API --> Jobs[Two job workers]
    Jobs -->|Reviewed cases and files on stdin| Box
    subgraph Box[Disposable Docker container]
       H[Supervisor] --> PT[pytest and coverage.py]
       PT <-->|Loopback| Web[Flask or FastAPI]
       Web --> Temp[(Temporary SQLite)]
       PT --> Temp
    end
    Box -->|Bounded output| Jobs
    Jobs --> DB
    DB --> Reports[ReportLab PDF]
    Reports --> UI
```

## Use cases

```mermaid
flowchart LR
    Dev[Developer]
    subgraph Platform[TestPilot]
      Upload([Upload Python ZIP])
      Inspect([Inspect code and application flows])
      Plan([Generate a test plan])
      Review([Supply contracts and review tests])
      Run([Execute selected checks])
      Diagnose([Inspect failures and coverage])
      Report([Save or download report])
      History([Reopen or delete project history])
    end
    Dev --> Upload
    Dev --> Inspect
    Dev --> Plan
    Dev --> Review
    Dev --> Run
    Dev --> Diagnose
    Dev --> Report
    Dev --> History
    Plan -. optional advice .-> Gemini[Gemini]
    Run --> Docker[Docker Engine]
```

## Data flow

```mermaid
sequenceDiagram
    actor D as Developer
    participant A as API
    participant S as SQLite
    participant P as Static worker and planner
    participant R as Docker runner
    D->>A: ZIP upload
    A->>S: Validated archive and metadata
    D->>A: Analyze
    A->>P: Normalized source bytes
    P-->>A: Direct findings, inferred edges and gaps
    A->>S: Analysis snapshot
    D->>A: Generate with contracts
    A->>P: Findings and specifications
    P-->>A: Ready tests and missing specifications
    A->>S: Suite and cases
    A-->>D: Review inputs and expected outcomes
    D->>A: Selected ready case IDs
    A->>S: Queued session
    A-->>D: Run ID
    A->>R: Files and generated pytest
    loop Poll until terminal
        R-->>A: Completed case count
        A->>S: Progress
        D->>A: Request session
        A-->>D: Current status
    end
    R-->>A: Results, logs and coverage
    A->>S: One transaction for final results
    D->>A: Create report
    A->>S: Frozen snapshot
    A-->>D: Report ID for JSON or PDF
```

## Persistence

```mermaid
erDiagram
    projects ||--o{ analyses : contains
    analyses ||--o{ suites : informs
    suites ||--o{ cases : defines
    suites ||--o{ runs : schedules
    cases ||--o{ results : yields
    runs ||--o{ results : records
    runs ||--o| coverage : measures
    projects ||--o{ reports : archives
    projects {
        TEXT id PK
        TEXT name
        TEXT created
        INTEGER size
        INTEGER files
        BLOB archive
    }
    analyses {
        TEXT id PK
        TEXT project FK
        TEXT created
        TEXT data
    }
    suites {
        TEXT id PK
        TEXT analysis FK
        TEXT created
        TEXT notice
    }
    cases {
        TEXT id PK
        TEXT suite FK
        TEXT data
    }
    runs {
        TEXT id PK
        TEXT suite FK
        TEXT created
        TEXT status
        INTEGER progress
        TEXT selection
        TEXT summary
    }
    results {
        TEXT run PK,FK
        TEXT case_id PK,FK
        TEXT status
        TEXT data
    }
    coverage {
        TEXT run PK,FK
        TEXT data
    }
    reports {
        TEXT id PK
        TEXT project FK
        TEXT created
        TEXT data
    }
```

backend/db.py defines schema version 1. UUIDs identify records, creation times use UTC, and variable-length fields use JSON. Reports embed the run ID and its full snapshot. Cascading foreign keys preserve parent-child relationships. Indexes support project, analysis, suite and report history. WAL and short transactions let the dashboard poll while runs progress. A newer schema version stops startup. A PostgreSQL port would need migrations, connection handling and changes to SQLite-specific JSON functions, pragmas, placeholder syntax and row ordering.

## Implementation boundaries

| Component | Responsibility and limits |
| --- | --- |
| backend/app.py, archive.py | Validate the upload and retain bytes. Normalize names with Unicode NFC, reject duplicate case-folded paths, unsafe segments, special files and conflicting parents. Do not extract files onto the host. |
| backend/discovery.py, analyze.py | Start an isolated-mode Python parser with a 384 MiB memory budget, six CPU seconds and ten wall seconds. Use POSIX resource limits on Linux and a native process Job Object on Windows. Pass only Python and dependency file contents plus an index of all paths. Distinguish initialization failures from resource limits. Reject outputs above four million characters. Map source modules, aliases and relative imports. Build a call graph and traverse up to 80 reachable nodes per route. |
| backend/planning.py | Match public function and HTTP targets to independent expectations. Generate Python literals with repr and use fixed templates. Preserve case identity and source, keep incomplete cases out of execution. |
| backend/ai.py | Provide a replaceable suggestion interface. Validate Pydantic response shape, target membership and input fields. Reject unknown executable fields. Keep credentials on the server. Fall back on errors, including rate limits. |
| backend/execution.py | Validate selections, limit the queue to six active or queued jobs, run two at once, stream through Docker CLI pipes, limit combined output to 6 MiB and record terminal state. |
| runner/harness.py | Construct a fresh source tree in memory-backed storage, launch generated pytest tests and collect per-case reports. Start Werkzeug or Uvicorn on 127.0.0.1 port 8765 as needed. Check TCP readiness for up to eight seconds. Shut down the server at fixture exit. |
| backend/evaluation.py | Classify common errors and expose coverage.py totals and gaps, including unselected routes. Failure categories depend on pytest message patterns. |
| backend/reports.py | Save immutable JSON snapshots and export readable PDFs. Long finding sections display up to 150 records apiece. JSON retains the full findings. PDF uses standard Latin fonts. |
| frontend/main.jsx, style.css | Render navigation, history selectors, project tables, outcome chart, editable specification input, selectable tests, progress, logs, coverage and reports. Hash routes preserve navigation. Theme persists in browser storage. |

### Confidence and scope

Names, signatures, decorators and literal SQL operations come directly from syntax. Cross-module calls, service reachability and ORM method matches are inferences. Reachability does not prove the order or frequency of execution. Unresolved names and syntax failures appear separately from deferred behaviors such as dynamic dispatch and router registration. Database methods named add or update may be unrelated to an ORM. Imported aliases, shadowed symbols, nested functions and indirect calls can produce missed or incorrect edges. Avoid duplicate import names and identical routes on different app instances.

### Security and operations

The test runner uses UID/GID 65532, network none, no added host mounts, a read-only root filesystem, all capabilities dropped, no new privileges, 512 MiB RAM, one CPU, 80 processes, a file descriptor limit and restricted tmpfs volumes. It clears common proxy variables and supplies isolated SQLite locations. Uploaded requirements, pytest configuration and conftest files are not used to prepare the runner. Only the generated test module is collected. The application can still execute arbitrary code inside that container.

The supervisor has a 55-second deadline. A 65-second outer watchdog stops the client. Docker automatic removal and a final forced removal of the generated container name provide cleanup. After daemon outages, check `docker ps -a --filter name=pilot-` for unfinished jobs. TestPilot marks interrupted jobs as errors on restart.

Docker shares the host kernel. Use a dedicated disposable machine with rootless Docker for untrusted workloads. Isolation and report integrity have limits. The project runs in the same test interpreter as the reporting hooks and could tamper with its own measurements. Never treat these reports as attestations. The API has no user accounts, per-tenant authorization, storage quotas or built-in TLS. Limit access to one trusted operator. Treat all uploaded material and generated logs as sensitive. Log redaction is best effort.

For additional frameworks, introduce new discovery records and runner fixtures, add a contract validator and prove behavior with a sample before advertising execution support. Maintain the separation between static discovery, expected outcomes and observed results.
