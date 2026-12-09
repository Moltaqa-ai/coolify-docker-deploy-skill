# Databases and Redis Reference (Coolify)

Use this reference when configuring PostgreSQL, MySQL, or Redis services in `docker-compose.yml`.

## Shared Database Policy (Dev Server)

Before adding a `db` service to `docker-compose.yml`, check whether the project can connect to the team's **Shared Database** on Coolify via `DATABASE_URL`. Sharing one database instance across Dev projects saves 1-2 GB RAM per project.

Only bundle a dedicated `db` container when the project requires isolated extensions (such as `pgvector` with custom settings) or strict isolation, and cap Dev DBs at `cpus: 1.0` and `mem_limit: 1g` (up to `2g` only when justified).

## PostgreSQL 17 Service Block

```yaml
  db:
    <<: *defaults
    image: postgres:17-bookworm
    cpus: 1.0
    mem_limit: 1g
    mem_reservation: 512m
    environment:
      POSTGRES_DB: ${POSTGRES_DB:-app_db}
      POSTGRES_USER: ${POSTGRES_USER:-app_user}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
      interval: 10s
      timeout: 5s
      retries: 5
```

For RAG / embeddings workloads, use `pgvector/pgvector:pg17` instead of `postgres:17-bookworm` with the exact same env vars and healthcheck.

## MySQL 8.4 Service Block

```yaml
  db:
    <<: *defaults
    image: mysql:8.4
    cpus: 1.0
    mem_limit: 1g
    mem_reservation: 512m
    environment:
      MYSQL_DATABASE: ${MYSQL_DATABASE:-app_db}
      MYSQL_USER: ${MYSQL_USER:-app_user}
      MYSQL_PASSWORD: ${MYSQL_PASSWORD:?Set MYSQL_PASSWORD}
      MYSQL_ROOT_PASSWORD: ${MYSQL_ROOT_PASSWORD:?Set MYSQL_ROOT_PASSWORD}
    volumes:
      - mysql_data:/var/lib/mysql
    healthcheck:
      test: ["CMD-SHELL", "mysqladmin ping -h 127.0.0.1 -u root -p\"$$MYSQL_ROOT_PASSWORD\" --silent"]
      interval: 10s
      timeout: 5s
      retries: 5
```

## Redis 7.4 Service Block

Always cap Redis memory below `mem_limit` (`160mb` inside a `256m` container) so Redis evicts keys cleanly instead of crashing the container with OOM:

```yaml
  redis:
    <<: *defaults
    image: redis:7.4-alpine
    cpus: 0.25
    mem_limit: 256m
    mem_reservation: 128m
    command: ["redis-server", "--maxmemory", "160mb", "--maxmemory-policy", "allkeys-lru"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 3
```

## Database Gotchas

- Never mix `MYSQL_*` env vars or `/var/lib/mysql` with a `postgres` image (or vice versa).
- Escape `$` as `$$` inside `CMD-SHELL` healthchecks so Docker Compose passes the runtime variable to the container shell instead of interpolating it on the host.
- Do not publish database ports (`ports: ["5432:5432"]`) to the public host unless explicitly needed; services inside the same Compose network communicate directly via service name (`db:5432`, `redis:6379`).
