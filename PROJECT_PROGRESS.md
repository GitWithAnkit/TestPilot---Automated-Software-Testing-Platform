# TestPilot development log

Milestones follow upload, discovery, planning, execution, evaluation, UI, validation and handoff. Each entry identifies changed areas, acceptance checks and remaining scope. The Git log records exact file lists.

## 1 · Foundation
Created the Flask package, versioned SQLite schema, archive reader, environment template and API fixtures. Store the validated original archive as a private BLOB so deletion and upload are atomic and no extracted project exists on the host. Single trusted operator. Next step is static discovery.
