import React, { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  FolderOpen,
  ScanSearch,
  FlaskConical,
  CirclePlay,
  ChartNoAxesColumn,
  FileText,
  Settings,
  Sun,
  Moon,
  PanelLeft,
  ChevronRight,
  BookOpen,
  ArrowUpRight,
  Upload,
  ArrowRight,
  Plus,
  CheckCircle2,
  XCircle,
  Clock3,
  X,
  FileArchive,
  Activity,
  Trash2,
  ChevronDown,
  Download,
  Play,
  RotateCw,
  Box,
  Check,
  Layers,
  Search,
  TriangleAlert,
  CodeXml,
  ListChecks,
  HardDrive,
  FileCode2,
} from "lucide-react";
import { siPython, siFastapi, siFlask, siDjango } from "simple-icons";
import "@fontsource-variable/inter";
import "./style.css";
const pages = [
  "Dashboard",
  "Projects",
  "Project analysis",
  "Test generation",
  "Test execution",
  "Coverage",
  "Reports",
  "Settings",
];
const icons = [
  LayoutDashboard,
  FolderOpen,
  ScanSearch,
  FlaskConical,
  CirclePlay,
  ChartNoAxesColumn,
  FileText,
  Settings,
];
const date = (t) =>
  new Date(t).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
const percent = (n) => (n == null ? "—" : +n.toFixed(1) + "%");
const pretty = (x) => JSON.stringify(x, null, 2);
const live = (r) => ["running", "queued"].includes(r?.status);
const sum = (arr, key) =>
  arr.reduce((n, v) => n + (typeof v[key] === "number" ? v[key] : 0), 0);
const api = async (path, body, method) => {
  const res = await fetch("/api/" + path, {
    method: method || (body ? "POST" : "GET"),
    headers: {
      "X-TestPilot": "1",
      ...(body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
    },
    body: body instanceof FormData ? body : JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw Error(data.error || "Request failed");
  return data;
};
function Tag({ value }) {
  const status = value.toLowerCase();
  const Icon = ["ready", "passed", "analyzed"].includes(status)
    ? CheckCircle2
    : ["error", "failed"].includes(status)
      ? XCircle
      : Clock3;
  return (
    <span className={"tag " + status.replace(" ", "-")}>
      <Icon size={13} />
      {value[0].toUpperCase() + value.slice(1)}
    </span>
  );
}
function ProjectIcon({ p }) {
  const tech = framework(p),
    logo = {
      FastAPI: siFastapi,
      Flask: siFlask,
      Django: siDjango,
      Python: siPython,
    }[tech];
  return (
    <span className={"projectIcon " + tech}>
      <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
        <path d={logo.path} />
      </svg>
    </span>
  );
}
function framework(p) {
  return (
    ["FastAPI", "Flask", "Django"].find((t) =>
      p.technologies?.some((k) => k.startsWith(t)),
    ) || "Python"
  );
}
function Empty({ children }) {
  return <div className="empty">{children}</div>;
}
function Panel({ title, action, children, cls = "" }) {
  return (
    <section className={"panel " + cls}>
      <header>
        <h2>{title}</h2>
        {action}
      </header>
      {children}
    </section>
  );
}
function Metrics({ items }) {
  return (
    <div className="metrics">
      {items.map(([Icon, label, value, hint], i) => (
        <div className={"metric panel tone" + i} key={label}>
          <div className="caption">
            <span className="tile">
              <Icon size={19} />
            </span>
            {label}
          </div>
          <div className="value">{value}</div>
          {hint && <small>{hint}</small>}
        </div>
      ))}
    </div>
  );
}
function Projects({ data, go, all = false, remove }) {
  const [query, setQuery] = useState("");
  const projects = data.projects.filter((p) =>
    p.name.toLowerCase().includes(query.toLowerCase()),
  );
  return (
    <Panel
      cls="projects"
      title={all ? "All projects" : "Recent projects"}
      action={
        all ? (
          <label className="search">
            <Search size={16} />
            <input
              placeholder="Search projects"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
        ) : (
          <button className="link" onClick={() => go(1)}>
            View all <ArrowRight size={15} />
          </button>
        )
      }
    >
      {!projects.length ? (
        <Empty>
          {query
            ? "No matching projects."
            : "Upload a Python project to see it here."}
        </Empty>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Project</th>
                {all && <th>Uploaded</th>}
                <th>Status</th>
                <th>Tests</th>
                <th>Coverage</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {projects.slice(0, all ? undefined : 5).map((p) => {
                const r = data.runs.find((x) => x.project === p.id),
                  cov = r?.summary?.coverage;
                return (
                  <tr key={p.id} onClick={() => go(2, p.id)}>
                    <td>
                      <button className="pname plain">
                        <ProjectIcon p={p} />
                        <span>
                          {p.name}
                          <small>{framework(p)}</small>
                        </span>
                      </button>
                    </td>
                    {all && <td>{date(p.created)}</td>}
                    <td>
                      <Tag
                        value={
                          r?.status ||
                          (p.suites
                            ? "Planned"
                            : p.analyses
                              ? "Analyzed"
                              : "Uploaded")
                        }
                      />
                    </td>
                    <td>{p.cases}</td>
                    <td>
                      <div className="inline cov">
                        {cov != null && <progress value={cov} max="100" />}
                        {percent(cov)}
                      </div>
                    </td>
                    <td>
                      {all ? (
                        <button
                          className="plain"
                          aria-label={"Delete " + p.name}
                          onClick={(e) => {
                            e.stopPropagation();
                            remove(p);
                          }}
                        >
                          <Trash2 size={17} />
                        </button>
                      ) : (
                        <ChevronRight size={16} />
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}
function Donut({ runs }) {
  const [filter, setFilter] = useState("All runs"),
    [focus, setFocus] = useState(null);
  const list = runs
    .filter(
      (r) =>
        r.summary &&
        (filter === "All runs" ||
          Date.now() - Date.parse(r.created) <
            (filter === "Last 7 days" ? 7 : 30) * 86400000),
    )
    .map((r) => r.summary);
  const values = ["passed", "failed", "skipped", "error"].map((k) =>
    sum(list, k),
  );
  const total = values.reduce((a, b) => a + b, 0),
    labels = ["Passed", "Failed", "Skipped", "Errors"],
    colors = ["#17b886", "#f46673", "#f5b342", "#8796ae"];
  let offset = 0;
  return (
    <Panel
      title="Test results"
      cls="donut"
      action={
        <select
          aria-label="Results period"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          {["All runs", "Last 7 days", "Last 30 days"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      }
    >
      <div className="ring">
        <svg
          viewBox="0 0 120 120"
          role="img"
          aria-label={total + " test outcomes"}
        >
          {!total && (
            <circle
              cx="60"
              cy="60"
              r="50"
              stroke="var(--line)"
              strokeWidth="12"
              fill="none"
            />
          )}
          {values.map((v, i) => {
            let start = offset,
              amount = (v / total) * 100;
            offset += amount;
            return (
              v > 0 && (
                <circle
                  key={i}
                  transform="rotate(-90 60 60)"
                  cx="60"
                  cy="60"
                  r="50"
                  pathLength="100"
                  stroke={colors[i]}
                  strokeWidth={focus === i ? 15 : 12}
                  strokeDasharray={
                    Math.max(0.1, amount - (amount === 100 ? 0 : 0.7)) + " 100"
                  }
                  strokeDashoffset={-start}
                  fill="none"
                  onMouseEnter={() => setFocus(i)}
                  onMouseLeave={() => setFocus(null)}
                />
              )
            );
          })}
        </svg>
        <center>
          <strong>
            {total ? Math.round((values[focus ?? 0] / total) * 100) + "%" : "—"}
          </strong>
          <small>{focus == null ? "Pass rate" : labels[focus]}</small>
        </center>
      </div>
      <div className="legend">
        {labels.map(
          (label, i) =>
            (i !== 3 || values[i] > 0) && (
              <div
                key={i}
                tabIndex={0}
                onFocus={() => setFocus(i)}
                onBlur={() => setFocus(null)}
                onMouseEnter={() => setFocus(i)}
                onMouseLeave={() => setFocus(null)}
              >
                <i style={{ background: colors[i] }} />
                {label}
                <b>{values[i]}</b>
              </div>
            ),
        )}
      </div>
    </Panel>
  );
}
function Dashboard({ data, go }) {
  const { runs, projects, reports } = data;
  const cov = runs.map((r) => r.summary).filter((x) => x?.coverage != null);
  const events = [
    ...runs.map((x) => ({ ...x, title: "Test run " + x.status, page: 4 })),
    ...projects.map((x) => ({
      ...x,
      title: "Project uploaded",
      project: x.id,
      page: 2,
    })),
    ...reports.map((x) => ({ ...x, title: "Report created", page: 6 })),
  ]
    .sort((a, b) => b.created.localeCompare(a.created))
    .slice(0, 6);
  return (
    <>
      <Metrics
        items={[
          [
            FolderOpen,
            "Total projects",
            projects.length,
            projects.filter((p) => p.analyses).length + " analyzed",
          ],
          [
            FlaskConical,
            "Test cases",
            sum(projects, "cases"),
            sum(projects, "suites") + " suites generated",
          ],
          [
            CirclePlay,
            "Test runs",
            runs.length,
            runs.filter(live).length + " running",
          ],
          [
            ChartNoAxesColumn,
            "Avg. coverage",
            cov.length ? percent(sum(cov, "coverage") / cov.length) : "—",
            cov.length + " measured runs",
          ],
        ]}
      />
      <div className="split">
        <Projects data={data} go={go} />
        <Donut runs={runs} />
      </div>
      <Panel title="Recent activity">
        {events.map((x) => (
          <button
            className="event plain"
            onClick={() => go(x.page, x.project, x.page === 2 ? "" : x.id)}
            key={x.id}
          >
            <Activity size={16} />
            {x.title}
            <b>{x.name}</b>
            <small>{date(x.created)}</small>
          </button>
        ))}
        {!events.length && (
          <Empty>Your uploads, runs and reports will appear here.</Empty>
        )}
      </Panel>
    </>
  );
}
function Analysis({ p, a, act, go, refresh }) {
  const [tab, setTab] = useState("Overview");
  const d = a?.data;
  const analyze = () =>
    act(async () => {
      await api("projects/" + p.id + "/analysis", {});
      refresh();
      go(2, p.id);
    });
  if (!d)
    return (
      <Panel title={p.name}>
        <Empty>
          {p.files} files · {p.size.toLocaleString()} bytes
          <button onClick={analyze}>
            <ScanSearch />
            Analyze project
          </button>
        </Empty>
      </Panel>
    );
  const fields = {
    Overview: [
      "technologies",
      "apps",
      "entries",
      "dependencies",
      "configs",
      "tests",
      "packages",
    ],
    Structure: ["files", "directories", "modules"],
    Functions: ["functions", "classes"],
    Dependencies: ["imports", "calls"],
    "API routes": ["routes", "flows"],
    Database: ["database"],
    Limitations: ["unresolved", "deferred"],
  };
  return (
    <>
      <div className="actionbar">
        <div>
          <h2>{p.name}</h2>
          <small>{date(a.created)} · Static analysis</small>
        </div>
        <select
          aria-label="Analysis history"
          value={a.id}
          onChange={(e) => go(2, p.id, e.target.value)}
        >
          {p.history.map((x) => (
            <option value={x.id} key={x.id}>
              {date(x.created)} · {x.id.slice(0, 6)}
            </option>
          ))}
        </select>
        <button className="secondary" onClick={analyze}>
          <RotateCw />
          Analyze again
        </button>
        <button onClick={() => go(3, p.id, "new-" + a.id)}>
          <FlaskConical />
          Generate tests
        </button>
      </div>
      <Metrics
        items={[
          [FileCode2, "Files", p.files],
          [CodeXml, "Functions", d.functions.length],
          [Layers, "API routes", d.routes.length],
          [HardDrive, "Database findings", d.database.length],
        ]}
      />
      <div className="tabs">
        {Object.keys(fields).map((x) => (
          <button
            className={tab === x ? "active" : ""}
            key={x}
            onClick={() => setTab(x)}
          >
            {x}
          </button>
        ))}
      </div>
      {d.technologies.some((t) => t.startsWith("Django")) && (
        <p className="note">
          Django support is limited to static URL discovery. View execution is
          unavailable.
        </p>
      )}
      {fields[tab].map((k) => (
        <Panel
          key={k}
          title={
            {
              apps: "Applications",
              entries: "Entry points",
              calls: "Function call graph",
              flows: "Application flows",
              imports: "Module imports",
              configs: "Configuration files",
              tests: "Existing tests",
            }[k] || k[0].toUpperCase() + k.slice(1)
          }
          action={
            <small>
              {["calls", "flows"].includes(k)
                ? "Inferred · reachability only"
                : k === "database"
                  ? "Direct SQL and inferred operations"
                  : tab === "Limitations"
                    ? "Unverified"
                    : "Directly detected"}
            </small>
          }
        >
          <div className="body findings">
            {(Array.isArray(d[k])
              ? d[k]
              : Object.entries(d[k]).map(([n, f]) => n + " · " + f)
            ).map((x, i) =>
              typeof x === "string" ? (
                <span className="chip" key={i}>
                  {x}
                </span>
              ) : (
                <details key={i}>
                  <summary>
                    {{
                      calls: x.caller + " → " + x.target,
                      imports: x.module + " → " + x.target + " · " + x.kind,
                      routes: x.method + " " + x.path + " → " + x.handler,
                      flows: x.route + " · " + x.reachable?.join(" → "),
                      database:
                        x.owner + " · " + x.operation + " " + (x.table || ""),
                      functions: x.name + "(" + x.signature + ")",
                    }[k] || x.name}
                  </summary>
                  <pre>{pretty(x)}</pre>
                </details>
              ),
            )}
            {Object.keys(d[k]).length === 0 && <small>None detected</small>}
          </div>
        </Panel>
      ))}
    </>
  );
}
function Planner({ p, a, suite: s, go, act, refresh, data }) {
  const [ai, setAI] = useState(false);
  const [specs, setSpecs] = useState(
    pretty(
      s?.cases
        .filter((c) => c.source === "User specification")
        .map((c) => c.spec) || [],
    ),
  );
  const [selected, select] = useState(
    s?.cases
      .filter((x) => x.code)
      .slice(0, 80)
      .map((c) => c.id) || [],
  );
  const editor = useRef();
  const targets = a.data.routes
    .map((r) => r.method + " " + r.path)
    .concat(
      a.data.functions.filter((f) => !f.method && !f.test).map((f) => f.name),
    );
  function draft(c) {
    try {
      const list = JSON.parse(specs);
      const example = c || { target: targets[0] };
      list.push({
        ...example,
        ...(/^[A-Z]+ /.test(example.target)
          ? { status: null }
          : { expected: "REPLACE_WITH_EXPECTED_RESULT" }),
      });
      setSpecs(pretty(list));
      editor.current.open = true;
      editor.current.scrollIntoView({ behavior: "smooth" });
      editor.current.querySelector("textarea").focus();
    } catch {
      editor.current.open = true;
    }
  }
  const generate = () =>
    act(async () => {
      if (specs.includes("REPLACE_WITH_EXPECTED_RESULT"))
        throw Error("Supply an expected result before generating tests.");
      const result = await api("analyses/" + a.id + "/suites", {
        ai,
        specs: JSON.parse(specs),
      });
      refresh();
      go(3, p.id, result.id);
    });
  return (
    <>
      <Panel
        title={s ? "Plan another suite" : "Plan tests"}
        action={
          <button onClick={generate}>
            <FlaskConical />
            Generate suite
          </button>
        }
      >
        <div className="body">
          <p>
            Use testpilot.json, literal docstring examples and supported
            validation contracts. Cases without an expected outcome need a
            specification.
          </p>
          <details ref={editor}>
            <summary>
              Add specifications ({targets.length} discovered targets)
            </summary>
            <p>
              Enter a JSON array. Replace placeholders with your requirements
              before generating. For an exception use “raises” instead of
              “expected”.
            </p>
            <div className="choices">
              {targets.map((t, i) => (
                <button
                  key={i}
                  className="chip"
                  onClick={() => draft({ target: t })}
                >
                  + {t}
                </button>
              ))}
            </div>
            <textarea
              rows="8"
              aria-label="JSON specifications"
              value={specs}
              onChange={(e) => setSpecs(e.target.value)}
            />
            <small>
              Function example ·{" "}
              {JSON.stringify({
                target: "pricing.invoice",
                args: [100],
                expected: 120,
              })}
            </small>
            <small>
              Request example ·{" "}
              {JSON.stringify({
                target: "GET /health",
                status: 200,
                expected: { status: "ok" },
              })}
            </small>
          </details>
          <label>
            <input
              type="checkbox"
              disabled={!data.health?.ai}
              checked={ai}
              onChange={(e) => setAI(e.target.checked)}
            />{" "}
            {data.health?.ai
              ? "Ask Gemini for suggestions and share target names and routes"
              : "Configure Gemini on the server to enable suggestions"}
          </label>
        </div>
      </Panel>
      {p.plans.length > 0 && (
        <div className="actionbar">
          <h2>Suite history</h2>
          <select
            value={s?.id || ""}
            aria-label="Suite history"
            onChange={(e) => go(3, p.id, e.target.value)}
          >
            <option value="">New suite</option>
            {p.plans.map((v) => (
              <option value={v.id} key={v.id}>
                {date(v.created)} · {v.id.slice(0, 6)}
              </option>
            ))}
          </select>
        </div>
      )}
      {s && (
        <Panel
          title={"Review tests (" + s.cases.length + ")"}
          action={
            <button
              disabled={!selected.length || selected.length > 80}
              onClick={() =>
                act(async () => {
                  const run = await api("suites/" + s.id + "/runs", {
                    cases: selected,
                  });
                  refresh();
                  go(4, p.id, run.id);
                })
              }
            >
              <Play />
              Run selected ({selected.length})
            </button>
          }
        >
          <div className="body">
            <small>
              {s.notice} · Review assertions and their sources. Up to 80 cases
              per run.
            </small>
            {!s.cases.length && (
              <Empty>
                No supported test targets. Review the project limitations.
              </Empty>
            )}
            {s.cases.map((c) => (
              <div className="case" key={c.id}>
                <input
                  type="checkbox"
                  aria-label={"Select " + c.name}
                  checked={selected.includes(c.id)}
                  disabled={!c.code}
                  onChange={(e) =>
                    select(
                      e.target.checked
                        ? [...selected, c.id]
                        : selected.filter((k) => k !== c.id),
                    )
                  }
                />
                <details>
                  <summary>
                    <span className="flex1">
                      {c.objective}
                      <small>
                        {c.category} · {c.target} · {c.source}
                      </small>
                    </span>
                    <Tag value={c.status} />
                  </summary>
                  <small>
                    {c.name} · {c.id}
                  </small>
                  <pre>{pretty(c.spec)}</pre>
                  {c.code ? (
                    <pre>{c.code}</pre>
                  ) : (
                    <>
                      <p>{c.missing}</p>
                      <button
                        className="secondary"
                        onClick={() =>
                          draft({ ...c.spec, objective: c.objective })
                        }
                      >
                        Add specification
                      </button>
                    </>
                  )}
                </details>
              </div>
            ))}
          </div>
        </Panel>
      )}
    </>
  );
}
function Execution({ p, r, go, act, refresh, coverage: c, page }) {
  const showReport = () =>
    act(async () => {
      const result = await api("runs/" + r.id + "/reports", {});
      refresh();
      go(6, p.id, result.id);
    });
  const s = r.summary;
  return (
    <>
      <div className="actionbar">
        <select
          value={r.id}
          aria-label="Run history"
          onChange={(e) => go(page, p.id, e.target.value)}
        >
          {p.sessions.map((x) => (
            <option key={x.id} value={x.id}>
              {date(x.created)} · {x.id.slice(0, 6)} · {x.status}
            </option>
          ))}
        </select>
        <button className="secondary" onClick={() => go(3, p.id, r.suite)}>
          Review suite
        </button>
        <button
          className="secondary"
          onClick={() => go(page === 4 ? 5 : 4, p.id, r.id)}
        >
          {page === 4 ? "Coverage" : "Execution"}
        </button>
        <button disabled={live(r)} onClick={showReport}>
          <FileText />
          Create report
        </button>
      </div>
      <Panel
        title={"Run " + r.id.slice(0, 8)}
        action={<Tag value={r.status} />}
      >
        <div className="body">
          {r.progress} of {r.selection.length} tests completed{" "}
          {s && " · " + s.duration.toFixed(2) + " seconds"}{" "}
          {s?.exit != null && " · Exit code " + s.exit}
          <progress value={r.progress} max={r.selection.length} />
          {r.status === "error" && <pre>{s.error}</pre>}
        </div>
      </Panel>
      {page === 4 && s && r.status !== "error" && (
        <>
          <Metrics
            items={[
              [CheckCircle2, "Passed", s.passed],
              [XCircle, "Failed", s.failed],
              [Clock3, "Skipped", s.skipped],
              [TriangleAlert, "Errors", s.error],
            ]}
          />
          <Panel title="Test results">
            <div className="body">
              {r.results.map((t) => (
                <details
                  key={t.id}
                  open={["failed", "error"].includes(t.status)}
                >
                  <summary>
                    <span className="flex1">
                      {t.name}
                      <small>
                        {t.classification} · {t.duration.toFixed(3)}s
                      </small>
                    </span>
                    <Tag value={t.status} />
                  </summary>
                  <pre>
                    {t.message || "No failure message"}
                    {"\n"}
                    {t.stdout}
                    {t.stderr}
                  </pre>
                </details>
              ))}
              <details>
                <summary>Execution log</summary>
                <pre>{s.log}</pre>
              </details>
            </div>
          </Panel>
        </>
      )}
      {page === 5 && c && (
        <>
          <Metrics
            items={[
              [ChartNoAxesColumn, "Overall", percent(c.percent)],
              [
                ListChecks,
                "Statements",
                c.statements ? c.covered + "/" + c.statements : "—",
              ],
              [
                Layers,
                "Branches",
                c.branches ? c.coveredBranches + "/" + c.branches : "—",
              ],
              [CodeXml, "Untested functions", c.untested.length],
            ]}
          />
          <Panel title="Module coverage">
            <div className="body">
              {c.modules.map((m) => (
                <details key={m.file}>
                  <summary>
                    {m.file}
                    <progress value={m.percent || 0} max="100" />
                    {percent(m.percent)}
                  </summary>
                  <p>Missing lines · {m.missing.join(", ") || "None"}</p>
                  {m.functions.map((x) => (
                    <p key={x.name}>
                      {x.name} · {percent(x.percent)}
                    </p>
                  ))}
                </details>
              ))}
            </div>
          </Panel>
          <Panel title="Testing gaps">
            <div className="body">
              {["untested", "unselected", "unmeasured"].map((k, i) => (
                <p key={k}>
                  <b>
                    {
                      [
                        "Untested functions",
                        "Routes outside this run",
                        "Unmeasured files",
                      ][i]
                    }
                  </b>{" "}
                  · {c[k]?.join(", ") || "None identified"}
                </p>
              ))}
              {c.limitations.map((x) => (
                <small key={x}>{x}</small>
              ))}
            </div>
          </Panel>
        </>
      )}
    </>
  );
}
function Reports({ data, report, go, act, refresh, p }) {
  const d = report?.data;
  const list = data.reports.filter((x) => !p || x.project === p.id);
  const runs = data.runs.filter((x) => (!p || x.project === p.id) && !live(x));
  const [rid, set] = useState(runs[0]?.id);
  return (
    <>
      {runs.length > 0 && (
        <div className="actionbar">
          <select
            aria-label="Select completed run"
            value={rid}
            onChange={(e) => set(e.target.value)}
          >
            {runs.map((x) => (
              <option value={x.id} key={x.id}>
                {x.name} · {date(x.created)} · {x.id.slice(0, 6)}
              </option>
            ))}
          </select>
          <button
            onClick={() =>
              act(async () => {
                const r = await api("runs/" + rid + "/reports", {});
                refresh();
                go(6, runs.find((x) => x.id === rid).project, r.id);
              })
            }
          >
            Create report
          </button>
        </div>
      )}
      {d && (
        <Panel
          title={d.project.name + " · " + date(report.created)}
          action={
            <a className="button" href={"/api/reports/" + report.id + "/pdf"}>
              <Download />
              Export PDF
            </a>
          }
        >
          <div className="body">
            <Tag value={d.run.status} />
            <p>
              {d.suite.cases.length} cases · {d.run.summary.passed ?? 0} passed
              · {d.run.summary.failed ?? 0} failed ·{" "}
              {percent(d.coverage?.percent)} coverage
            </p>
            {Object.entries(d).map(([k, v]) => (
              <details key={k}>
                <summary>{k}</summary>
                <pre>{pretty(v)}</pre>
              </details>
            ))}
          </div>
        </Panel>
      )}
      <Panel title="Saved reports">
        {!list.length && <Empty>Complete a test run to create a report.</Empty>}
        {list.map((x) => (
          <div className="event" key={x.id}>
            <button className="plain" onClick={() => go(6, x.project, x.id)}>
              <FileText />
              {x.name}
            </button>
            <small>{date(x.created)}</small>
            <a className="link" href={"/api/reports/" + x.id + "/pdf"}>
              <Download size={15} />
              PDF
            </a>
          </div>
        ))}
      </Panel>
    </>
  );
}

const slugs = [
  "dashboard",
  "projects",
  "analysis",
  "generation",
  "execution",
  "coverage",
  "reports",
  "settings",
];
function App() {
  const [route, navigate] = useState(location.hash);
  const [slug, pid, id] = route.slice(1).split("/");
  const page = Math.max(slugs.indexOf(slug), 0);
  const [data, setData] = useState({ projects: [], runs: [], reports: [] }),
    [detail, setDetail] = useState({});
  const [revision, refresh] = React.useReducer((x) => x + 1, 0);
  const [dark, setDark] = useState(localStorage.dark === "true"),
    [menu, setMenu] = useState(false);
  const [loading, setLoading] = useState(true),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [modal, modalSet] = useState(null),
    [file, setFile] = useState(null);
  const dialog = useRef(null);
  const go = (i, p = "", k = "") => {
    location.hash = [slugs[i], p, k].filter(Boolean).join("/");
    setMenu(false);
    setError("");
  };
  useEffect(() => {
    const handle = () => {
      navigate(location.hash);
      window.scrollTo(0, 0);
      setLoading(true);
      setError("");
    };
    window.addEventListener("hashchange", handle);
    return () => window.removeEventListener("hashchange", handle);
  }, []);
  useEffect(() => {
    localStorage.dark = dark;
    document.documentElement.dataset.theme = dark ? "dark" : "light";
  }, [dark]);
  useEffect(() => {
    if (modal) dialog.current?.showModal();
    else dialog.current?.close();
  }, [modal]);
  useEffect(() => {
    let disposed = false,
      timer;
    document.title = pages[page] + " · TestPilot";
    async function load() {
      try {
        const [info, health] = await Promise.all([
          api("projects"),
          api("health"),
        ]);
        if (disposed) return;
        setData({ ...info, health });
        const projectId =
          pid || (page >= 2 && page <= 5 && info.projects[0]?.id);
        const p = projectId ? await api("projects/" + projectId) : null;
        let a, suite, r, coverage, report;
        if (p) {
          if (page === 3 && p.plans.length && !id?.startsWith("new-"))
            suite = await api("suites/" + (id || p.plans[0].id));
          if ([2, 3].includes(page) && p.history.length)
            a = await api(
              "analyses/" +
                ((page === 2 ? id : suite?.analysis || id?.split("-")[1]) ||
                  p.history[0].id),
            );
          if ([4, 5].includes(page) && p.sessions.length) {
            r = await api("runs/" + (id || p.sessions[0].id));
            if (page === 5 && !live(r) && r.status !== "error")
              coverage = await api("runs/" + r.id + "/coverage");
          }
        }
        if (page === 6 && id) report = await api("reports/" + id);
        if (!disposed) {
          setDetail({ p, a, suite, r, coverage, report });
          if (info.runs.some(live)) timer = setTimeout(load, 1100);
        }
      } catch (e) {
        if (!disposed) {
          setDetail({});
          setError(e.message);
        }
      } finally {
        if (!disposed) setLoading(false);
      }
    }
    load();
    return () => {
      disposed = true;
      clearTimeout(timer);
    };
  }, [route, revision]);
  const act = async (fn) => {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };
  const upload = () => {
    setFile(null);
    modalSet("upload");
  };
  const toggle = () => setDark(!dark);
  const { p, a, r, suite, report } = detail,
    props = { data, go, act, refresh, page, ...detail };
  const nav = (i) => {
    const Icon = icons[i];
    return (
      <button
        className={page === i ? "active" : ""}
        key={i}
        onClick={() => go(i, [2, 3, 4, 5].includes(i) ? p?.id : "")}
      >
        <Icon />
        {pages[i]}
      </button>
    );
  };
  function content() {
    if (page === 0) return <Dashboard {...props} />;
    if (page === 1) return <Projects {...props} all remove={modalSet} />;
    if (page === 6) return <Reports key={p?.id || "all"} {...props} />;
    const lastRequest = data.health?.last_gemini_request;
    if (page === 7)
      return (
        <Panel title="Workspace settings">
          <div className="body">
            <div className="row">
              Appearance
              <button className="secondary" onClick={toggle}>
                Use {dark ? "light" : "dark"} mode
              </button>
            </div>
            <h3>Gemini</h3>
            <p>
              {data.health?.model} ·{" "}
              {data.health?.ai ? "Key configured" : "No API key configured"}
            </p>
            {data.health?.ai ? (
              <>
                {lastRequest ? (
                  <p role="status">
                    <b>
                      {lastRequest.count
                        ? "Last request succeeded"
                        : "Last request"}
                    </b>
                    {" · "}
                    {date(lastRequest.time)}
                    {" · "}
                    {lastRequest.count
                      ? lastRequest.count + " validated suggestions"
                      : lastRequest.notice}
                  </p>
                ) : (
                  <p>No Gemini requests since the server started.</p>
                )}
                <p>
                  Opt in during test generation to share up to 60 target names
                  and routes. Each suggestion needs your expected result before
                  it can run.
                </p>
              </>
            ) : (
              <p>
                Set GEMINI_API_KEY in the server .env file and restart
                TestPilot. Local planning works without a key.
              </p>
            )}
            <h3>Execution environment</h3>
            <p>
              Docker · Python 3.12 · Network disabled · 512 MB RAM · 1 CPU · 55
              second job limit
            </p>
            <p>
              The runner uses a fixed dependency image. Flask and FastAPI
              support direct application instances. Django URL patterns are
              available for analysis only.
            </p>
          </div>
        </Panel>
      );
    if (!p)
      return (
        <Panel title="No projects yet">
          <Empty>
            <button onClick={upload}>Upload project</button>
          </Empty>
        </Panel>
      );
    if (page === 2) return <Analysis key={p.id} {...props} />;
    if (page === 3 && a) return <Planner key={suite?.id || a.id} {...props} />;
    if (page >= 4 && r) return <Execution {...props} />;
    return (
      <Panel title={p.name}>
        <Empty>
          {p.history.length
            ? "No test runs yet."
            : "Start by analyzing this project."}
          <button onClick={() => go(p.history.length ? 3 : 2, p.id)}>
            {p.history.length ? "Plan and review tests" : "Project analysis"}
            <ArrowRight />
          </button>
        </Empty>
      </Panel>
    );
  }
  const uploadButton = (
    <button onClick={upload}>
      <Upload />
      Upload project
    </button>
  );
  return (
    <div className={menu ? "shell menu" : "shell"}>
      {menu && <div className="backdrop" onClick={() => setMenu(false)} />}
      <aside>
        <a className="brand" href="#dashboard" onClick={() => setMenu(false)}>
          <img src="/logo.svg" />
          TestPilot
        </a>
        <nav>
          <h4>Workspace</h4>
          {nav(0)}
          {nav(1)}
          <h4>Testing</h4>
          {[2, 3, 4, 5, 6].map(nav)}
        </nav>
        <nav className="bottom">
          {nav(7)}
          <button
            onClick={() => {
              modalSet("help");
              setMenu(false);
            }}
          >
            <BookOpen />
            Quick guide
            <ArrowUpRight size={15} />
          </button>
        </nav>
      </aside>
      <div className="workspace">
        <div className="top">
          <button
            aria-label="Toggle navigation"
            className="plain"
            onClick={() => setMenu(!menu)}
          >
            <PanelLeft />
          </button>
          <span className="crumb">
            Workspace
            <ChevronRight size={15} />
          </span>
          <b>{pages[page]}</b>
          <div className="spacer" />
          <span className="online">
            <i />
            {data.health ? "System online" : "Connecting"}
          </span>
          <button aria-label="Toggle theme" className="plain" onClick={toggle}>
            {dark ? <Sun /> : <Moon />}
          </button>
        </div>
        <main>
          {page === 0 ? (
            <div className="hero">
              <h1>Dashboard</h1>
              <p>Overview of your software testing activity.</p>
              {uploadButton}
            </div>
          ) : (
            <div className="heading">
              <h1>{pages[page]}</h1>
              {page === 1 ? (
                uploadButton
              ) : page !== 7 && data.projects.length > 0 ? (
                <select
                  aria-label="Current project"
                  value={p?.id || ""}
                  onChange={(e) => go(page, e.target.value)}
                >
                  {page === 6 && <option value="">All projects</option>}
                  {data.projects.map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.name}
                    </option>
                  ))}
                </select>
              ) : null}
            </div>
          )}
          {error && !modal && (
            <div className="error" role="alert">
              {error}
              <button className="plain" onClick={() => setError("")}>
                <X />
              </button>
            </div>
          )}
          {loading ? <div className="skeleton" /> : content()}
        </main>
      </div>
      <dialog ref={dialog} onCancel={() => modalSet(null)}>
        <div className="row">
          <h2>
            {modal === "upload"
              ? "Upload project"
              : modal === "help"
                ? "Quick guide"
                : "Delete project?"}
          </h2>
          <button
            className="plain"
            aria-label="Close"
            onClick={() => {
              modalSet(null);
              setError("");
            }}
          >
            <X />
          </button>
        </div>
        {modal === "upload" ? (
          <>
            <p>
              Choose a Python project as a ZIP file. Remove secrets, virtual
              environments, databases and compiled files.
            </p>
            <label
              className="drop"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                setFile(e.dataTransfer.files[0]);
              }}
            >
              <FileArchive size={32} />
              {file?.name || "Drop ZIP here or click to browse"}
              <small>Up to 10 MB · 500 entries</small>
              <input
                type="file"
                accept=".zip"
                onChange={(e) => setFile(e.target.files[0])}
              />
            </label>
            <button
              disabled={!file || busy}
              onClick={() =>
                act(async () => {
                  const body = new FormData();
                  body.append("file", file);
                  const project = await api("projects", body);
                  modalSet(null);
                  refresh();
                  go(2, project.id);
                })
              }
            >
              <Upload />
              Upload
            </button>
          </>
        ) : modal === "help" ? (
          <>
            <p>
              1. Upload Python source as a ZIP. Include testpilot.json to supply
              contracts.
            </p>
            <p>
              2. Analyze the project and check the discovered routes,
              dependencies and limitations.
            </p>
            <p>
              3. Generate a suite. Check the inputs and expected behavior, then
              select ready cases.
            </p>
            <p>
              4. Run inside Docker. Inspect failures and coverage, then create a
              PDF report.
            </p>
            <button onClick={upload}>Upload project</button>
          </>
        ) : (
          modal && (
            <>
              <p>
                Delete {modal.name} and its saved analyses, tests, results and
                reports? This cannot be undone.
              </p>
              <button
                className="danger"
                onClick={() =>
                  act(async () => {
                    await api("projects/" + modal.id, null, "DELETE");
                    modalSet(null);
                    refresh();
                  })
                }
              >
                Delete permanently
              </button>
            </>
          )
        )}
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
      </dialog>
      {busy && (
        <div className="busy" role="status">
          Working…
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
