<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="Coolify Docker Deploy — company agent skill that enforces Dev CPU/RAM, healthchecks, and Traefik-safe Compose">
</p>

**Private Moltaqa agent skill** that makes coding agents write Coolify-safe `Dockerfile`, `docker-compose.yml`, and `.dockerignore` files — with Dev resource ceilings, healthchecks, and Traefik routing rules baked in.

| | |
| :--- | :--- |
| Skill | [`skills/coolify-docker-deploy/`](skills/coolify-docker-deploy/) |
| Version | `1.4.1` |
| License | MIT |
| Maintainer | Eng. Ahmed Assem AI Engineer |
| Compat | [`COMPAT.md`](COMPAT.md) · Changelog [`CHANGELOG.md`](CHANGELOG.md) |

---

## What you get

Agents stop inventing unbounded Compose. Instead they copy from golden stacks and pass an automated validator before anyone hits Coolify.

| Proof | What it covers |
| :--- | :--- |
| Golden examples | FastAPI + Redis, Flutter Web/Nginx, Laravel, NestJS, Next.js standalone |
| `validate_deploy.py` | Limits, logging, healthchecks, anchors, `:latest`, Redis `maxmemory`, migrate `restart: "no"` |
| `grade_fixtures.py` | Goldens must pass; broken Compose must fail with the full error set |
| Installers | Cursor / Antigravity / Codex **and** Claude Code (tests/evals excluded from project copies) |

Full skill docs (rules, references, evals): [`skills/coolify-docker-deploy/README.md`](skills/coolify-docker-deploy/README.md)

---

## How it works

<p align="center">
  <img src="./assets/readme/workflow.svg" width="100%" alt="Install the skill, run validate_deploy.py, deploy on Coolify and verify healthy containers">
</p>

1. **Install** the skill into a project (or keep it global).
2. **Validate** Compose/Dockerfile locally or in CI (`--json` for structured reports).
3. **Deploy** on Coolify, then confirm `(healthy)` and capped `MEM LIMIT` on the server.

---

## First successful use

```powershell
# From this registry, into any project:
.\scripts\install-skill.ps1 -TargetRoot C:\path\to\project

# Or Linux/macOS:
./scripts/install-skill.sh /path/to/project
```

```bash
python skills/coolify-docker-deploy/scripts/validate_deploy.py /path/to/project
python skills/coolify-docker-deploy/scripts/validate_deploy.py /path/to/project --json
python skills/coolify-docker-deploy/scripts/grade_fixtures.py
python -m pytest skills/coolify-docker-deploy/tests -v
```

Trigger in chat: `/coolify-docker-deploy`

Optional: `gh skill install Moltaqa-ai/coolify-docker-deploy-skill coolify-docker-deploy --scope project`

---

## Four rules agents must keep

1. Multi-stage, non-root Dockerfile with pinned image tags (never `:latest`).
2. `.dockerignore` that excludes `.git` / `.env*` (trim optional excludes per project).
3. Explicit `cpus` + `mem_limit` within Dev ceilings (or `--production` with limits still set).
4. Healthchecks + log rotation; one-off migrate/seed jobs use `restart: "no"` and `exclude_from_hc: true`.

---

## Ownership

1. Maintainer owns Dev limit table changes, Coolify gotchas, and `validate_deploy.py`.
2. Rule changes land in a PR with a `SKILL.md` version bump and `CHANGELOG.md` entry.
3. After merge, re-run `install-skill` in active projects so agents do not keep a stale copy.
4. Never commit Coolify tokens, SSH keys, server IPs, or production credentials here.

This repository is **private** on purpose — Dev ceilings and Coolify conventions are internal.
