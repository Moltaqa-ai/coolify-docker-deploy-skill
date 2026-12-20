---
name: coolify-docker-deploy
description: Prepare, audit, and fix Dockerfiles, docker-compose.yml, and .dockerignore files for deploying Flutter Web, Frontend (Static/Next.js), Backend (Node/NestJS/Laravel/Python), and AI Python services on Coolify servers. Use whenever the user asks to dockerize a project, set up Coolify deployment, add resource limits, fix Coolify healthcheck or OOM issues, review docker-compose configs, or migrate existing Dev server projects to team Docker standards.
license: MIT
compatibility: Works with any Agent Skills-compatible coding agent (Claude Code, Cursor, Codex, Windsurf, Antigravity, Gemini CLI). Requires Python 3.9+ with PyYAML (or uv) to run scripts/validate_deploy.py.
metadata:
  author: "Eng. Ahmed Assem AI Engineer"
  version: "1.5.1"
  maintainer: "Eng. Ahmed Assem AI Engineer"
---

# Coolify Docker Deploy

Standardize Docker and Coolify deployments across software-house projects (Flutter Web, Frontend, Backend, and Python AI) to prevent Dev server OOM kills, CPU starvation, disk-full outages from unbounded logs, port collisions, and Traefik routing failures.

## When to Use

- Creating a new `Dockerfile`, `docker-compose.yml`, or `.dockerignore` for Coolify
- Auditing or updating an existing Dev or Staging project to meet team resource limits
- Troubleshooting Coolify errors such as `No Available Server`, `unhealthy` containers, restart loops on migration jobs, port collisions, or OOM kills
- Preparing a deployment summary (service limits or Compose file) to share with the team

**Out of scope:** Do not use this skill for Kubernetes/Helm manifests, GitHub Actions CI/CD pipelines, or executing live Coolify REST API / CLI server mutations.

## Execution Scope (Fast Path)

Read only deployment-relevant files first: `Dockerfile`, `docker-compose.yml` (or `compose.yaml`), `.dockerignore`, and the stack manifest (`pyproject.toml`, `requirements.txt`, `package.json`, `composer.json`, or `pubspec.yaml`). Do not scan the entire repository unless the user explicitly asks for a full audit.

## Mandatory Team Rules

Every deployed project must satisfy four baseline rules:

1. **Multi-stage `Dockerfile`**: Separate build tools from the final runtime image. Pin exact base image tags (never `:latest`), run as a non-root `USER` (UID `10001`), and use BuildKit cache/secret mounts (`# syntax=docker/dockerfile:1.7`) for fast, leak-free builds.
2. **`.dockerignore` file**: Exclude `.git`, `.env*`, `node_modules`, `.venv`, `__pycache__`, `build/`, and local IDE files so builds stay fast and never leak secrets into layers. Start from `assets/dockerignore.txt`, then trim per project so required `COPY` paths (for example `tests/` or `docs/`) are not excluded.
3. **Strict CPU and RAM limits**: Never leave a container unbounded. Apply the Dev server ceilings below unless the user explicitly approves a Production override.
4. **Health checks and log rotation**: Define a working `healthcheck` for every long-running service and cap Docker JSON logs (`max-size: "10m"`, `max-file: "3"`) so logs never fill the host disk.

## Resource Limits Table (Dev Server Baseline)

| Service Type | Max CPU | Max RAM | Dev Reservation | Key Rule |
| :--- | :--- | :--- | :--- | :--- |
| Static Frontend / Flutter Web / Nginx | `0.25` | `128m` | `64m` | Never exceed `0.25` CPU / `128m` RAM for static dashboards or Flutter Web |
| Next.js Frontend (SSR) | `1.0` | `512m` - `1g` | `256m` | Start at `512m`; use `output: 'standalone'` |
| Backend (Python / Node / NestJS / Laravel) | `1.0` | `1g` | `512m` | Drop to `0.5` CPU on Dev for lightweight APIs |
| Background Worker / AI Queue | `0.5` | `512m` | `256m` | `0.25` CPU is usually enough on Dev; increase only for heavy inference |
| Redis | `0.25` | `256m` | `128m` | Always pass `--maxmemory 160mb --maxmemory-policy allkeys-lru` |
| PostgreSQL / MySQL | `1.0` | `1g` - `2g` | `512m` | Prefer Coolify Shared DB; cap dedicated Dev DBs at `1.0` CPU / `1g` RAM |

## Workflow

Progress checklist:

- [ ] Step 1: Identify deployment mode (`docker-compose.yml` vs standalone `Dockerfile`) and project stack
- [ ] Step 2: Load only the matching stack reference from `references/`
- [ ] Step 3: Create or update `Dockerfile`, `.dockerignore`, and `docker-compose.yml` - start from the closest golden under `assets/examples/` (or `assets/docker-compose.template.yml`)
- [ ] Step 4: Run `scripts/validate_deploy.py <project_dir>` (add `--json` for CI/PR reports) and fix every blocker
- [ ] Step 5: Deliver the final files plus post-deploy verification commands (and Coolify UI Resource Limits instructions if using a standalone `Dockerfile`)

### Load Stack References on Demand

Read only the file(s) matching the project's stack:

- Python APIs, FastAPI, AI/RAG/LiveKit workers, or Qdrant: read `references/python-ai.md`
- Flutter Web, React/Vue static builds, Nginx, or Next.js: read `references/frontend-flutter.md`
- Node.js, NestJS, Laravel, or queue workers: read `references/backend-node-laravel.md`
- PostgreSQL, MySQL, Redis, or Shared DB setups: read `references/databases-redis.md`

### Compose vs Standalone Dockerfile in Coolify

- **Docker Compose deployment**: Coolify does not expose a separate UI Resource Limits tab for Compose apps. All `cpus`, `mem_limit`, `mem_reservation`, `logging`, and `healthcheck` settings must live inside `docker-compose.yml`.
- **Standalone Dockerfile deployment (no Compose)**: Write the multi-stage `Dockerfile` (with `HEALTHCHECK`) and `.dockerignore`, then give the user the exact values to enter in Coolify under **Application -> Resource Limits** (CPU Limit, Memory Limit, Memory Reservation).

## Coolify and Docker Gotchas

- **Bind to `0.0.0.0`, never `127.0.0.1`**: If an app listens only on localhost, Coolify's Traefik proxy returns `No Available Server` even when the container is running and healthy.
- **Omit `ports:` on Traefik-proxied services**: Let Coolify's Traefik handle routing via `expose:` or `SERVICE_URL_<NAME>_<PORT>`. Publishing host `ports:` (such as `"3000:3000"`) causes port collisions across Dev projects on the same server; keep `ports:` only for non-HTTP protocols (SSH/UDP) or explicit proxy bypass.
- **Coolify Magic Variables for secrets and URLs**: Use `${VAR_NAME:?Set VAR_NAME}` so Coolify surfaces required variables in its UI, or Coolify magic variables (`SERVICE_URL_APP_3000`, `SERVICE_FQDN_APP`, `SERVICE_PASSWORD_POSTGRES`, `SERVICE_BASE64_64_JWT`) to auto-generate strong random credentials without hardcoding secrets. Do not rely on `env_file:` pointing to gitignored files like `.env.local`.
- **One-off migration or seed containers**: Coolify injects `restart: unless-stopped` on any Compose service missing a `restart` key. For one-off jobs that exit after completion, always set `restart: "no"` and `exclude_from_hc: true` so Coolify does not loop the container or fail the deployment.
- **Coolify UI Healthcheck overrides Dockerfile**: Enabling HTTP health checks in the Coolify dashboard ignores the `Dockerfile` `HEALTHCHECK` and requires `curl` or `wget` inside the container, which `slim` and `alpine` images often omit. Prefer in-container runtime checks (`python -c` or `node -e`) in `docker-compose.yml`.
- **BuildKit cache and secret mounts**: Use `RUN --mount=type=cache,...` to speed up `pip`, `npm ci`, and `composer` installs without bloating layers, and `RUN --mount=type=secret,id=...` when installing private Git/PyPI/npm packages so tokens never persist in image layers.
- **YAML anchor syntax and DB mismatches**: Always write `<<: *defaults` (with `*`). Never mix `MYSQL_*` env vars or `/var/lib/mysql` with a `postgres` image (or vice versa).
- **Graceful shutdown on rolling deploys**: Use JSON exec form (`CMD ["uvicorn", ...]`) paired with `init: true` and `stop_grace_period: 30s` so the app receives `SIGTERM` cleanly instead of dropping active requests.
- **No fixed `container_name:`, no `privileged: true`, no Docker socket mounts, no `network_mode: host`**: Fixed container names collide on Coolify redeploys/preview deploys; privileged mode and `/var/run/docker.sock` expose full host control.
- **Ephemeral upload storage**: Never persist user uploads or generated files inside container layers — use named volumes or external object storage (S3/R2/GCS).
- **Build-time CPU spikes**: Runtime `cpus`/`mem_limit` do **not** restrict `docker build`. For heavy builds, recommend prebuilt images via GitHub Actions + GHCR so the shared Coolify host pulls images instead of compiling multiple apps at once.

## Application-Level & Shared-Server Safety Rules

- **Tune app runtime to the container budget**: Cap worker concurrency, DB connection pools, request payload sizes, and in-memory caches; ensure no dev/hot-reload servers or verbose debug logging run in deployed images.
- **Pin matching major versions on stateful services**: Before replacing `:latest` on an existing DB/search/cache container (`opensearch`, `postgres`, `mysql`, `redis`), inspect the currently running version so you pin a compatible major version instead of downgrading against an existing persistent volume (e.g., OpenSearch 3.x Lucene 10 data fails to boot on 2.x).
- **Shared-server prohibitions**: Never run `docker system prune`, delete/rename/migrate existing volumes, restart the shared Docker daemon or Coolify server, or deploy to a shared host without explicit approval.
- **Honest validation**: Never claim a build, container start, or healthcheck passed unless you actually executed it.

## Quick Troubleshooting

| Symptom in Coolify | Likely Cause | Fix |
| :--- | :--- | :--- |
| `No Available Server` | App bound to `127.0.0.1`, failing healthcheck, or wrong exposed port | Bind to `0.0.0.0`, check `docker ps` for `(unhealthy)`, verify `expose:` / `SERVICE_URL_<NAME>_<PORT>` |
| Env vars missing in Coolify UI | Hardcoded `KEY=value` or gitignored `env_file:` | Use `${KEY:?Set KEY}` or Coolify `SERVICE_*` magic variables in `environment:` |
| `Bind for 0.0.0.0:XXXX failed` | Host `ports:` published by another Dev project | Remove `ports:` and route through Coolify Traefik via `expose:` |
| Container restarts with Exit Code `137` | OOMKilled (exceeded `mem_limit`) | Cap runtime workers (`--workers 1-2`, `pm.max_children`, `NODE_OPTIONS` at 75% RAM) before raising `mem_limit` |

### Per-Project Overrides (Optional)

For projects where a single service legitimately needs higher Dev limits (for example ONNX/AI inference needing `cpus: 2.0`), a custom one-off job name, or an allowed host port (UDP/WebRTC), create a `.coolify-deploy.yml` in the repo root (template in `assets/coolify-deploy.template.yml`). This keeps strict Dev ceilings active for all other services instead of disabling all checks with `--production`.

## Validation Loop

After creating or editing deployment files, run the bundled validator:

```bash
python3 scripts/validate_deploy.py /path/to/project
python3 scripts/validate_deploy.py /path/to/project --json
# Or with uv (auto-installs PyYAML via PEP 723 metadata):
uv run scripts/validate_deploy.py /path/to/project
```

If the validator exits with a non-zero status:

1. Read each `[ERROR]` / `[WARN]` line, or `findings[]` when using `--json` (`blocker` must be fixed; `warn` before deploy; `info` is checklist guidance).
2. Fix the root cause in `docker-compose.yml`, `Dockerfile`, or `.dockerignore`.
3. Re-run `validate_deploy.py` until it exits with code `0`.

## Post-Deploy Verification and Team Handoff

After deployment on Coolify, instruct the developer to verify live enforcement on the server:

```bash
docker ps
docker stats --no-stream
```

Confirm that `docker ps` shows `(healthy)` next to each service and `docker stats --no-stream` shows the configured `MEM LIMIT` (for example `1GiB` or `128MiB`) rather than total host RAM. When migrating legacy Dev projects, compare before/after image sizes (`docker images`) and optionally include a concise `DOCKER_OPTIMIZATION_REPORT.md`. Remind the developer to post the updated service limits or `docker-compose.yml` to the team channel (Backend or Frontend) and flag any Dev projects that are already live for cleanup.
