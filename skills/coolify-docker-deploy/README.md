# Coolify Docker Deploy — Agent Skill (`v1.5.0`)

**Prepared by:** Eng. Ahmed Assem AI Engineer  
**Maintainer:** Eng. Ahmed Assem AI Engineer  
**Standard:** [Agent Skills Specification (`agentskills.io`)](https://agentskills.io/specification)  
**License:** MIT (repo root `LICENSE`)  
**Compat / Changelog:** repo root `COMPAT.md`, `CHANGELOG.md`

A portable, cross-agent skill that standardizes `Dockerfile`, `docker-compose.yml`, and `.dockerignore` files across our engineering stacks (**Flutter Web**, **Frontend**, **Backend**, and **Python AI**) for **Coolify** deployments.

---

## Why This Skill Exists

Shared Coolify Dev servers frequently suffer from avoidable outages caused by unbounded containers, missing log rotation, broken YAML anchors, host port collisions, and misconfigured health checks. This skill encodes our team's deployment rules, Coolify-specific gotchas, stack templates, and an automated Python validator so any coding agent enforces the same standards before code is pushed.

### Four Mandatory Deployment Rules

1. **Multi-Stage Non-Root `Dockerfile`:** Separate build toolchains from runtime images, pin explicit base tags (never `:latest`), run as non-root (`UID 10001`), and use BuildKit cache/secret mounts.
2. **Strict `.dockerignore`:** Exclude `.git`, `.env*`, `node_modules`, `.venv`, `__pycache__`, `vendor`, and `build/` to keep builds fast and prevent secret leaks. Start from `assets/dockerignore.txt`, then **trim per project** so you do not exclude paths the image must `COPY` (for example `tests/` or `docs/`).
3. **Enforced CPU & RAM Limits:** Every container must declare explicit resource limits matching our Dev Server baseline (or approved Production overrides).
4. **Health Checks & Log Rotation:** Every long-running service requires a working `healthcheck` and capped Docker JSON logs (`max-size: "10m"`, `max-file: "3"`).

---

## Repository Structure

This skill lives under the company skill registry layout (`skills/*/SKILL.md`) so `gh skill install` and project copies resolve it:

```text
coolify-docker-deploy-skill/          # git repository root
├── LICENSE / CHANGELOG.md / COMPAT.md
├── README.md                         # Company install & ownership
├── scripts/install-skill.{sh,ps1}
├── .github/workflows/ci.yml
└── skills/
    └── coolify-docker-deploy/        # This skill package
        ├── README.md / SKILL.md
        ├── references/               # Stack-specific guides (on-demand)
        ├── assets/
        │   ├── docker-compose.template.yml
        │   ├── dockerignore.txt
        │   └── examples/             # Golden fixtures (copy/adapt)
        │       ├── fastapi-redis-shared-db/
        │       ├── flutter-web-nginx/
        │       ├── laravel-api/
        │       ├── nestjs-api/
        │       └── nextjs-standalone/
        ├── scripts/
        │   ├── validate_deploy.py    # --json for CI
        │   └── grade_fixtures.py
        ├── tests/
        └── evals/
```

---

## Installation & Setup Across Coding Agents

### 1. Recommended: Project-Level (Shared via Git)

From the skill registry repo root:

```bash
mkdir -p .agents/skills
cp -r skills/coolify-docker-deploy .agents/skills/coolify-docker-deploy
```

- **Google Antigravity IDE / CLI:** Discovers `.agents/skills/coolify-docker-deploy/SKILL.md`.
- **Cursor:** Discovers `.agents/skills/` (and `.cursor/skills/`). Trigger with natural prompts or `/coolify-docker-deploy`.
- **OpenAI Codex CLI:** Discovers `.agents/skills/` from the working directory up to the repository root.
- **GitHub CLI:** `gh skill install OWNER/REPO coolify-docker-deploy --scope project`

### 2. Global / User-Level Setup

| Coding Agent | Global Skill Path | Manual Trigger |
| :--- | :--- | :--- |
| **Cursor (Local & Cloud Agents)** | `~/.cursor/skills/coolify-docker-deploy/` | `/coolify-docker-deploy` |
| **Google Antigravity / Codex** | `~/.agents/skills/coolify-docker-deploy/` | Automatic / `/coolify-docker-deploy` |
| **Claude Code** | `~/.claude/skills/coolify-docker-deploy/` (or project `.claude/skills/`) | `/coolify-docker-deploy` |
| **Windows Note** | Always keep forward slashes (`/`) inside `SKILL.md` paths | Same as above |

---

## Dev Server Resource Limits Reference

| Service Type | Max CPU | Max RAM | Dev Reservation | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Static Frontend / Flutter Web / Nginx** | `0.25` | `128m` | `64m` | Strict ceiling for static dashboards & Flutter Web |
| **Next.js Frontend (SSR)** | `1.0` | `512m - 1g` | `256m` | Start at `512m`; enable `output: 'standalone'` |
| **Backend (Python / Node / NestJS / Laravel)** | `1.0` | `1g` | `512m` | Drop to `0.5` CPU on Dev for lightweight APIs |
| **Background Worker / AI Queue** | `0.5` | `512m` | `256m` | `0.25` CPU is usually enough on Dev |
| **Redis** | `0.25` | `256m` | `128m` | Must pass `--maxmemory 160mb --maxmemory-policy allkeys-lru` |
| **PostgreSQL / MySQL** | `1.0` | `1g - 2g` | `512m` | Prefer Coolify Shared DB; cap dedicated Dev DB at `1g` RAM |

> **Compose vs. Standalone Dockerfile in Coolify:**  
> - **Docker Compose apps:** Coolify does not show a separate Resource Limits UI tab — all limits, logging, and health checks must be defined inside `docker-compose.yml`.  
> - **Standalone Dockerfile apps:** Configure CPU Limit, Memory Limit, and Memory Reservation manually in Coolify under **Application -> Resource Limits**.

---

## Automated Validation (`scripts/validate_deploy.py`)

```bash
# From a project that vendor-copied the skill:
python3 .agents/skills/coolify-docker-deploy/scripts/validate_deploy.py .

# Structured report for CI / PR annotations
python3 skills/coolify-docker-deploy/scripts/validate_deploy.py /path/to/project --json

# Grade golden examples + broken-compose regression
python3 skills/coolify-docker-deploy/scripts/grade_fixtures.py

# Production Compose (skips Dev ceiling caps; still requires limits)
python3 skills/coolify-docker-deploy/scripts/validate_deploy.py docker-compose.yml --production
```

### JSON report shape (`--json`)

- `ok`, `summary.blockers|warns|infos`, `findings[]` (`severity`, `service`, `code`, `message`)
- `by_service` for per-container grouping
- Standalone Dockerfile projects get an `info` finding (`coolify_ui_limits`) reminding you to set Coolify UI Resource Limits

### What the Validator Checks

- **Errors (Exit Code `1`):**
  - Invalid YAML syntax, or missing asterisk in YAML anchors (`<<: defaults` instead of `<<: *defaults`). A missing `*` is reported **and** repaired in-memory so remaining service checks still run in the same pass.
  - Missing `cpus`, `mem_limit`, or values exceeding Dev server ceilings.
  - Missing Docker `logging` rotation (`max-size` and `max-file`).
  - Missing `healthcheck` on long-running services.
  - One-off jobs (`migrate`, `seed`, `init`) missing `restart: "no"` or `exclude_from_hc: true`.
  - Database image vs. env/volume mismatches (e.g., `MYSQL_*` or `/var/lib/mysql` on a `postgres` image).
  - Redis missing `--maxmemory`.
  - Unpinned or `:latest` image tags in `docker-compose.yml` or `Dockerfile`.
  - Single-stage `Dockerfile`, missing non-root `USER`, or `CMD`/`ENTRYPOINT` binding to `127.0.0.1` instead of `0.0.0.0`.
  - Missing `.dockerignore` or missing `.git` / `.env` exclusions.
- **Warnings (Exit Code `0` when no errors, review before deploy):**
  - Host `ports:` published on Coolify services (prefer `expose:` or `SERVICE_URL_<NAME>_<PORT>`).
  - Hardcoded weak placeholder secrets in `environment:` (prefer `${VAR:?}` or Coolify `SERVICE_PASSWORD_*`).
  - Use of `env_file:` (ignored by Coolify when gitignored).

---

## Post-Deploy Verification & Team Handoff

After deploying on Coolify, run these two commands on the server to confirm live enforcement:

```bash
docker ps
docker stats --no-stream
```

1. Confirm every container shows `(healthy)` in `docker ps`.
2. Confirm `MEM LIMIT` in `docker stats --no-stream` reflects your configured cap (e.g., `1GiB` or `128MiB`), not total host memory.
3. Share the updated service limits (or `docker-compose.yml`) in the **Backend** or **Frontend** team channel, and flag any Dev project that is already Live so it can be cleaned up.

---

## Ownership and Change Process

1. The **Maintainer** owns Dev limit table changes, Coolify gotchas, templates, and `validate_deploy.py`.
2. Every rule or template change lands in a PR and bumps `metadata.version` in `SKILL.md` in the same change.
3. After merge, re-copy or re-install the skill into active project repos so agents do not keep a stale tree.
4. Never commit Coolify API tokens, SSH keys, server IPs, or production credentials into this skill.

---

## Example Prompts to Trigger the Skill

- *"Prepare a FastAPI + Redis AI service for deployment on our Coolify Dev server using Shared PostgreSQL."*
- *"Audit our `Dockerfile` and `docker-compose.yml` against Coolify Dev server limits and fix any issues."*
- *"Dockerize this Flutter Web admin dashboard with Nginx for Coolify."*
- *"Our Coolify deployment shows `No Available Server` and the migration container keeps restarting — fix `docker-compose.yml`."*

---

## Golden examples (`assets/examples/`)

Copy the closest stack and adapt:

| Example | Use when |
| :--- | :--- |
| `fastapi-redis-shared-db` | Python/FastAPI + Redis, Shared Postgres via `DATABASE_URL` |
| `flutter-web-nginx` | Flutter Web / static SPA on nginx-unprivileged |
| `laravel-api` | Laravel API + migrate (`restart: "no"`) + queue + Redis |
| `nestjs-api` | NestJS/Node API + worker + Redis |
| `nextjs-standalone` | Next.js `output: "standalone"` SSR |

## Automated Tests (`tests/`)

```bash
python -m pytest skills/coolify-docker-deploy/tests -v
python skills/coolify-docker-deploy/scripts/grade_fixtures.py
```

Pytest covers validator behavior (including `--json` report helpers and golden directories). Agent skill prompts remain in `evals/`.

## Running Skill Evaluations (`evals/`)

To benchmark agent behavior following [`agentskills.io/skill-creation/evaluating-skills`](https://agentskills.io/skill-creation/evaluating-skills):

1. Run each prompt in `evals/evals.json` in a clean agent session **with** the skill loaded and **without** the skill loaded.
2. Grade each run against the listed `assertions` (primarily via `scripts/validate_deploy.py`).
3. Keep `SKILL.md` under 500 lines and move stack-specific details into `references/`.
4. Increment `metadata.version` in `SKILL.md` whenever rules or templates change.

---

## Optional Per-Project Overrides (`.coolify-deploy.yml`)

When one service legitimately needs a Dev exception (such as `cpus: 2.0` for ONNX inference, a custom one-off job name, or an allowed UDP/WebRTC host port), add `.coolify-deploy.yml` to the repo root (see `assets/coolify-deploy.template.yml`). `validate_deploy.py` auto-discovers it while continuing to enforce strict Dev ceilings on every other service.
