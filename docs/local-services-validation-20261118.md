# Local persistence validation — 2026-11-18

Inspected `overview.md`, `AGENTS.md`, `PLANS.md`, existing Compose/application
startup, both live containers and their mounts/bindings, Python/Node environments,
frontend proxy and browser checks. Working tree was clean; `main` was fetched and
fast-forward checked against `origin/main` before creating
`feat/persistent-local-services`. Application baseline: `e5d3137` (see Git history).

## Backups and in-place Docker change

Private backups: `data/backups/20261119T034803Z/` (UTC date; local evening Nov 18).
Both `pg_dump -Fc` files passed SHA-256 verification and `pg_restore --list`.
Each was actually restored with `--exit-on-error` into a temporary
`uap_backup_verify_20261118` database **inside its existing container**. All nine
public table counts matched the live database; the temporary databases were
removed. The original databases were never restore targets. Final live counts
were unchanged after application smoke tests:

| Public table | FAA | Blue Book |
| --- | ---: | ---: |
| collections | 1 | 1 |
| documents | 575 | 45 |
| pages | 576 | 45 |
| chunks | 578 | 58 |
| chunk_embeddings | 578 | 58 |
| sentence_embeddings | 2,248 | 966 |
| assets | 575 | 45 |
| processing_runs | 14 | 2 |
| processing_events | 0 | 0 |

`docker update --restart unless-stopped` succeeded for both containers. Compared
inspection snapshots before/after: exact container IDs, complete mount records
(including Blue Book's anonymous volume), and localhost port bindings matched.
Both remained running with their previous three-day uptime. Exact volumes and
policy maintenance commands are in [deployment instructions](local-services.md).
The local verification manifest records IDs, mounts, ports, policies and counts;
no dumps, environment contents or private source data are committed.

## Service and application checks

- `systemd-analyze verify` passed for both proposed unit files. `docker compose
  config --quiet` passed; Compose was not used to apply the live policy change.
- Existing Node 24.22.2/environment: production `npm run build` and
  `npm run typecheck` passed, with `API_BASE_URL=http://127.0.0.1:8000` at build.
- Temporarily switched checkout to `main` and started **transient user-systemd**
  units named `uap-api-validation` and `uap-frontend-validation`. Used the proposed
  exact commands, working directories, environment settings, main-branch guard,
  umask and failure-restart settings, under the same unprivileged `fausto` user.
  Verified listeners only on `127.0.0.1:8000` and `127.0.0.1:3000`.
- Both transient processes were deliberately killed with SIGKILL, one at a time,
  **after** browser checks completed. Each automatically restarted (restart count
  1, changed PID) after the configured delay and recovered to HTTP 200. Only
  these test-owned processes were killed. Both transient units were then stopped
  and collected; ports 8000/3000 were free again. Returned to feature branch and
  confirmed the main-only shell guard rejects it.
- External existing Playwright Core/Chrome tooling, without dependency changes:
  `citations.cjs`, `feedback.cjs`, `search.cjs` with `LIVE_SEARCH=1`, and
  `ask-library.cjs` with `LIVE_ASK=1` all passed. These include mocked loading,
  errors, citation resolution, unsafe links, page distinctions, feedback behavior,
  mobile layout and in-flight library switching. No live feedback was submitted.
- **Live Blue Book Ask:** browser → production Next.js proxy → FastAPI → Blue
  Book PostgreSQL/BGE → existing Ollama, using the Ernest Harmon AFB flash/hand
  burn question. HTTP 200, `answered`, citation expanded with unverified OCR
  provenance. Original NARA JPG and proxied derived PDF both returned 200 and
  matched recorded SHA-256. Live search also verified original JPG/PDF hashes.
- **Live FAA Ask:** same stack with FAA library, question “Were three flashing
  lights reported moving above a thunderstorm?” HTTP 200, `answered`, citing
  `237UAP00252.pdf`. Answer matched the cited passage's three flashing lights,
  thunderstorm, FL370 and 10–15 NM details. Every cited evidence ID resolved to
  FAA evidence, and proxied PDFs matched recorded SHA-256. Browser citation
  expansion and switching to Blue Book (clearing question/citations) passed.
  Response retained privately at
  `data/evaluations/persistent-services/live-faa.json`.
- Docker and Ollama remained active and enabled; neither service configuration
  was changed. Private `.env.services` (mode 600, ignored) was prepared for the
  tests and retained for deployment, with both existing database URLs.
  Ignore checks cover backup/env/generated local deployment paths.

## Limits and final state

No persistent systemd units were installed or enabled, and no reboot was
performed. Static validation and transient user-manager execution exercise the
commands/restarts, **not** privileged system-manager installation or actual boot
ordering. Operator installation after merge and a future normal boot remain to
be checked. Database restarts were not induced; the in-place policy was verified
by inspection. Both existing databases remain running with `unless-stopped`.

No migrations, indexing, API/UI changes, dependency installation or Ollama
changes. These are functional smoke checks, not answer-accuracy measurements,
human OCR verification or proof of browser-independent PDF page navigation.
Backups cover database contents, not the external assets/feedback/cache tree.
