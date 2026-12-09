# Compatibility

Assumptions this skill encodes for Coolify + Docker Compose on shared Dev servers.

| Area | Assumption | Notes |
| :--- | :--- | :--- |
| Coolify Compose | Resource limits live in Compose (`cpus`, `mem_limit`, `mem_reservation`) | Coolify does not expose a separate Resource Limits UI for Compose apps |
| Coolify standalone Dockerfile | Limits set in **Application → Resource Limits** | Validator emits an `info` finding when only a Dockerfile is present |
| One-off jobs | `restart: "no"` and `exclude_from_hc: true` | Coolify injects `restart: unless-stopped` when `restart` is omitted |
| Traefik routing | Prefer `expose:` / `SERVICE_URL_<NAME>_<PORT>`; avoid host `ports:` | Host ports collide across Dev projects |
| Healthchecks | Prefer in-container runtime checks (`python -c`, `node -e`, `wget` on Alpine) | Coolify UI HTTP healthchecks often need `curl`/`wget` missing from slim images |
| Secrets | `${VAR:?}` or Coolify `SERVICE_PASSWORD_*` / `SERVICE_URL_*` | `env_file:` pointing at gitignored files is ignored by Coolify |
| Compose merge keys | `<<: *defaults` (asterisk required) | Missing `*` is a blocker; validator also continues to report other issues |
| Base images | Pinned tags only (never `:latest`) | Enforced in Compose and Dockerfile checks |

When Coolify changes Compose injection behavior, bump `metadata.version` and add a `CHANGELOG.md` entry describing the policy change.
