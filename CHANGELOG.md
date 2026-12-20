# Changelog

## 1.5.1 - 2026-12-20

- Added stateful-service pin rule in `SKILL.md`: inspect the running major version before replacing `:latest` on existing DB/search/cache volumes to prevent downgrade boot failures (e.g., OpenSearch 3.x Lucene 10 data on 2.x).

## 1.5.0 - 2026-12-20

- Added `check_security_flags` blocker rules in `validate_deploy.py` forbidding `privileged: true` and Docker socket (`/var/run/docker.sock`) mounts on shared Coolify hosts.
- Added Compose warnings for fixed `container_name:` (redeploy/preview collision risk) and `network_mode: host` (breaks Coolify network isolation).
- Documented build-time CPU spikes / GHCR prebuilt image guidance, ephemeral upload storage, app-level runtime tuning, shared-server safety prohibitions, honest validation, and optional `DOCKER_OPTIMIZATION_REPORT.md` in `SKILL.md`.

## 1.4.1 - 2026-12-13

- Hardened `.coolify-deploy.yml` override parsing to reject `bool`, non-positive (`<= 0`), and non-finite (`NaN`/`Inf`) CPU and memory values.
- Reported missing local `build.dockerfile` paths referenced in `docker-compose.yml` as explicit validation errors in directory mode (while skipping remote URL build contexts).
- Refactored `load_deploy_config` and `validate_directory` into focused helpers (`_parse_override_entry`, `_collect_dockerfile_targets`) and added unit tests for both edge cases.

## 1.4.0 - 2026-12-13

- Fixed multi-line `HEALTHCHECK ... \ CMD [... 127.0.0.1 ...]` false positive in `validate_deploy.py` by collapsing backslash-continued Dockerfile lines into logical instructions before validation.
- Added optional per-project `.coolify-deploy.yml` override config (auto-discovered or via `--config`) supporting per-service `overrides` (`cpus`, `mem_limit`, `reason`), `one_off_services`, `allow_host_ports`, and `profile`.
- Added dynamic multi-service `Dockerfile` discovery from `docker-compose.yml` (`build.context` + `build.dockerfile`) so monorepo/multi-service Dockerfiles are all validated automatically.
- Added `assets/coolify-deploy.template.yml` and expanded unit tests in `tests/test_validate_deploy.py`.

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
