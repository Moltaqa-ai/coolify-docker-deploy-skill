<p align="center">
  <img src="./assets/readme/readme.svg" width="100%" alt="Coolify Docker Deploy — company agent skill enforcing Dev CPU/RAM ceilings, healthchecks, log rotation, and Traefik-safe Compose">
</p>

<details>
<summary><b>📂 Copyable Commands, Installers, Rules &amp; Documentation Links</b></summary>

| | |
| :--- | :--- |
| Skill | [`skills/coolify-docker-deploy/`](skills/coolify-docker-deploy/) |
| Version | `1.5.1` |
| License | MIT |
| Maintainer | Eng. Ahmed Assem AI Engineer |
| Compat | [`COMPAT.md`](COMPAT.md) · Changelog [`CHANGELOG.md`](CHANGELOG.md) |

### First successful use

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

### Four rules agents must keep
1. Multi-stage, non-root Dockerfile with pinned image tags (never `:latest`).
2. `.dockerignore` that excludes `.git` / `.env*` (trim optional excludes per project).
3. Explicit `cpus` + `mem_limit` within Dev ceilings (or `--production` with limits still set).
4. Healthchecks + log rotation; one-off migrate/seed jobs use `restart: "no"` and `exclude_from_hc: true`.

Full skill docs: [`skills/coolify-docker-deploy/README.md`](skills/coolify-docker-deploy/README.md)

</details>
