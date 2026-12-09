# Changelog

## 1.3.1 — 2026-12-09

- Added `assets/examples/laravel-api/` golden (API + migrate + queue + Redis, Shared DB).
- Installers copy into both `.agents/skills/` and `.claude/skills/`, and exclude `tests/` + `evals/` from project installs.
- Distribution ZIP uses POSIX `/` paths for macOS/Linux unzip compatibility.

## 1.3.0 — 2026-12-09

- Structured validator report via `--json` (`schema_version`, `findings`, `by_service`, Coolify UI `info` checklist for standalone Dockerfile apps).
- Golden fixtures under `skills/coolify-docker-deploy/assets/examples/` (FastAPI+Redis Shared DB, Flutter Web/Nginx, NestJS API+worker, Next.js standalone).
- `scripts/grade_fixtures.py` grades goldens + broken-compose regression for CI.
- GitHub Actions CI (pytest + fixture grade + JSON smoke).
- Repo install helpers: `scripts/install-skill.sh` and `scripts/install-skill.ps1`.
- `COMPAT.md` documents Coolify / Compose assumptions.

## 1.2.0 — 2026-12-09

- `skills/*/SKILL.md` layout for `gh skill install`.
- Validator continues after missing YAML anchor `*` and reports downstream service errors.
- MIT `LICENSE`, maintainer/change process, pytest suite for `validate_deploy.py`.
- `.dockerignore` documented as baseline — trim per project.

## 1.1.0

- Initial portable Coolify Docker deploy skill (rules, references, validator, evals).
