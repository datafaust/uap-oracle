# Persistent local services

Use Docker for the two **existing** PostgreSQL containers and system systemd
units for FastAPI/Next.js. No migrations, indexing, dependency changes or Ollama
configuration changes are needed. This is a workstation-specific setup for
unprivileged user `fausto`, checkout `/home/fausto/apps/uap-oracle`, existing
`.venv`, and Node `/home/fausto/.nvm/versions/node/v24.22.2/bin/node`.
Review these paths in `deploy/systemd/*.service` if the workstation changes.

## Database safety and restart policies

The 2026-11-18 local change updated both running containers **in place**:

```sh
docker update --restart unless-stopped uap-oracle-db-1 uap-bluebook-pilot-db
```

| Container | Local binding | Database | Exact data volume |
| --- | --- | --- | --- |
| `uap-oracle-db-1` | `127.0.0.1:5433` | `uap_oracle` | `uap-oracle_pgdata` |
| `uap-bluebook-pilot-db` | `127.0.0.1:5434` | `uap_bluebook_pilot` | `60d916a053aecc0941d9979808cff527acbbfc945b4e4cd31ffa644c8266c325` |

Both mount their volume at `/var/lib/postgresql/data`. Do not recreate either
container, run `docker compose down`, remove volumes, or put Blue Book into a new
Compose service. Its anonymous volume must remain attached to its existing
container. `compose.yaml` records FAA's policy for configuration consistency;
**do not run `compose up` to apply this change** because it can recreate FAA.
For these existing containers, maintain the policy with `docker update` only.
Docker is already enabled at boot on the inspected workstation. Verify with
`systemctl is-enabled docker`; the application units do not enable it or Ollama.

```sh
docker inspect --format '{{.Name}} {{.Id}} {{json .Mounts}} {{json .HostConfig.PortBindings}} {{json .HostConfig.RestartPolicy}}' uap-oracle-db-1 uap-bluebook-pilot-db
```

`unless-stopped` restarts after failures and Docker/host startup, but a manually
stopped container stays stopped. To stop/start the databases deliberately:

```sh
docker stop uap-oracle-db-1 uap-bluebook-pilot-db
docker start uap-oracle-db-1 uap-bluebook-pilot-db
```

Backups from this change are private, ignored local files in
`data/backups/20261119T034803Z/`: `faa.dump`, `bluebook.dump`, `SHA256SUMS`, TOC
listings and `verification.json`. Both custom-format dumps were restored with
`pg_restore --exit-on-error` into temporary databases inside their respective
existing containers; every public table count matched. Temporary databases were
then dropped. No original database was restored over or modified. Keep backups
outside Git and copy them to protected storage according to local policy.

For a fresh backup before deployment, use a new directory (never overwrite the
verified backup), restrict permissions, and repeat for both databases:

```sh
umask 077
backup_dir="data/backups/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$backup_dir"
docker exec uap-oracle-db-1 pg_dump -U uap -d uap_oracle -Fc > "$backup_dir/faa.dump"
docker exec uap-bluebook-pilot-db pg_dump -U uap -d uap_bluebook_pilot -Fc > "$backup_dir/bluebook.dump"
(cd "$backup_dir" && sha256sum faa.dump bluebook.dump > SHA256SUMS && sha256sum -c SHA256SUMS)
docker exec -i uap-oracle-db-1 pg_restore --list < "$backup_dir/faa.dump"
docker exec -i uap-bluebook-pilot-db pg_restore --list < "$backup_dir/bluebook.dump"
```

Run each command successfully before continuing. Checksums/TOC alone do not prove
restorability: repeat the temporary-database restore/count comparison before
relying on a fresh dump. PDFs, source JPGs, model caches and feedback are outside
PostgreSQL: preserve the existing ignored `data/` tree separately. Dumps do not
contain those files or cluster-level roles; the existing containers retain roles.

## Prepare and install (manual, after PR merge)

Nothing in this PR installs/enables services. From the clean checkout, after the
PR has been merged, stop any development listeners on 8000/3000 yourself, then:

```sh
cd /home/fausto/apps/uap-oracle
git switch main
git pull --ff-only origin main
git status --short
# Inspect listeners; do not kill unrelated processes.
ss -ltnp | rg ':8000|:3000'
```

Keep this checkout on stable `main` while services run. Use a separate worktree
for development; stop both services before switching this checkout's branch or
updating its files. Both units reject startup unless this checkout is on `main`.
The guard checks the branch at startup, not continuously.

Create `.env.services` with mode 600, using the existing local `.env` as a starting
point (or `.env.example` if absent). It is read by systemd, not a shell: use plain
`KEY=value` lines, no `export` or shell substitutions. Set **both** `DATABASE_URL`
(FAA, localhost port 5433, database `uap_oracle`) and `BLUEBOOK_DATABASE_URL`
(Blue Book, localhost port 5434, database `uap_bluebook_pilot`) with the existing
credentials. See `.env.example` for the URL format; do not commit real credentials.
Retain existing `UAP_*` overrides if used. Relative asset/cache/feedback paths
resolve from the repository root, so existing files remain in use. Ollama's
existing URL/model defaults remain unchanged.

```sh
umask 077
# Only if .env.services does not already exist:
cp -n .env .env.services
chmod 600 .env.services
# Edit .env.services privately; ensure both database URLs are present.
# Build as fausto, using the existing Node and node_modules (no sudo/npm ci).
export PATH=/home/fausto/.nvm/versions/node/v24.22.2/bin:$PATH
(cd frontend && API_BASE_URL=http://127.0.0.1:8000 npm run build)
systemd-analyze verify deploy/systemd/uap-api.service deploy/systemd/uap-frontend.service
sudo install -m 644 deploy/systemd/uap-api.service deploy/systemd/uap-frontend.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable uap-api uap-frontend
sudo systemctl start uap-api uap-frontend
```

Next.js captures the proxy origin at **build time**. Review any existing
`frontend/.env*` overrides; the build above fixes the proxy to localhost:8000.
The frontend executes the existing `next start` CLI directly with the pinned
Node binary, avoiding shell/nvm initialization under systemd. Both processes
bind only to `127.0.0.1`, restart after failures with a five-second delay, and log
to the journal. Ordering does not guarantee database/model readiness: during
startup unavailable dependencies retain the application's existing error behavior.

```sh
systemctl status uap-api uap-frontend --no-pager
systemctl is-enabled uap-api uap-frontend
journalctl -u uap-api -u uap-frontend -n 100 --no-pager
curl -f http://127.0.0.1:8000/openapi.json > /dev/null
curl -f http://127.0.0.1:3000/ > /dev/null
sudo systemctl stop uap-frontend uap-api
sudo systemctl start uap-api uap-frontend
```

## Deploy changes and roll back

Before changing the checkout, stop both units, update clean `main` with
`git pull --ff-only origin main`, then start both. For backend-only changes,
FastAPI needs a restart; Next.js needs no rebuild. For frontend changes, run the
production build above while the frontend is stopped, then restart it. Rebuild
when changing the proxy URL too. Keep dependencies/environments unchanged for
this deployment. If unit files change, reinstall them and run `daemon-reload`.
Verify both libraries using the README's FAA and Blue Book Ask examples, expand
citations, open local PDFs/original NARA JPGs and switch libraries between asks.
Ask also requires the existing Ollama model; search/PDF checks do not.

To undo service deployment without touching databases or Ollama:

```sh
sudo systemctl disable --now uap-frontend uap-api
sudo systemctl reset-failed uap-frontend uap-api
sudo rm /etc/systemd/system/uap-frontend.service /etc/systemd/system/uap-api.service
sudo systemctl daemon-reload
```

Resume the README's manual startup commands. Keep `.env.services` private or
remove it if no longer needed. To undo just the Docker policy change (the recorded
prior policy was `no` for both), without stopping/recreating containers:

```sh
docker update --restart=no uap-oracle-db-1 uap-bluebook-pilot-db
```

Also revert the Compose restart line in a reviewed commit if abandoning the
policy. For a code rollback, stop services, revert the application change through
`main`, rebuild frontend if applicable, then start services. If a build fails,
leave the frontend stopped until a successful build. Database restore is **not**
a routine rollback step for this infrastructure-only change. Never restore a
dump over the working databases without a separate recovery plan.

See [executed validation](local-services-validation-20261118.md) for the exact
checks and limits of this handoff. No reboot was performed.
