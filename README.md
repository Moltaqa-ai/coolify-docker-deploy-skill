# Coolify Docker Deploy — Company Agent Skill

Private team skill that standardizes `Dockerfile`, `docker-compose.yml`, and `.dockerignore` for Coolify Dev deployments across Flutter Web, Frontend, Backend, and Python AI stacks.

| | |
| :--- | :--- |
| **Skill path** | `skills/coolify-docker-deploy/` |
| **Version** | `1.3.1` (see skill `SKILL.md` metadata) |
| **License** | MIT (`LICENSE`) |
| **Maintainer** | Eng. Ahmed Assem AI Engineer |
| **Compat** | [`COMPAT.md`](COMPAT.md) |
| **Changelog** | [`CHANGELOG.md`](CHANGELOG.md) |

Dev CPU/RAM ceilings and Coolify conventions in this repo are **internal**. Keep the GitHub repository **private** under the company org (recommended: `Moltaqa-ai`), not a public personal account.

## Install for the team

### One-command (recommended)

```bash
# Linux/macOS — from this registry repo, targeting another project:
./scripts/install-skill.sh /path/to/project

# Windows PowerShell:
.\scripts\install-skill.ps1 -TargetRoot C:\path\to\project
```

This copies runtime skill files into both:
- `<project>/.agents/skills/coolify-docker-deploy` (Cursor / Antigravity / Codex)
- `<project>/.claude/skills/coolify-docker-deploy` (Claude Code)

`tests/` and `evals/` stay in the registry repo and are not copied into projects.

### GitHub CLI

```bash
gh skill install OWNER/coolify-docker-deploy-skill coolify-docker-deploy --scope project
```

### Validate / CI locally

```bash
python skills/coolify-docker-deploy/scripts/validate_deploy.py /path/to/project
python skills/coolify-docker-deploy/scripts/validate_deploy.py /path/to/project --json
python skills/coolify-docker-deploy/scripts/grade_fixtures.py
python -m pytest skills/coolify-docker-deploy/tests -v
```

CI workflow: `.github/workflows/ci.yml` (pytest + fixture grade + JSON smoke).

## What’s new in 1.3.1

- Laravel golden example (`laravel-api`)
- Installers target Cursor/Antigravity/Codex **and** Claude Code; skip `tests/` + `evals/` in project copies
- Distribution ZIP uses POSIX path separators

## 1.3.0 highlights

- Golden examples, `--json` reports, fixture grader, CI, install helpers

Full skill docs: [`skills/coolify-docker-deploy/README.md`](skills/coolify-docker-deploy/README.md).

## Ownership and change process

1. **Maintainer** owns Dev limit table changes, Coolify gotchas, and `validate_deploy.py` behavior.
2. Open a PR against this repo for any rule or template change; bump `metadata.version` in `skills/coolify-docker-deploy/SKILL.md` and add a `CHANGELOG.md` entry in the same PR.
3. After merge, re-run `install-skill` (or re-copy) into active project repos so agents do not keep a stale copy.
4. Do not encode Coolify API tokens, server IPs, or production credentials in this skill.
