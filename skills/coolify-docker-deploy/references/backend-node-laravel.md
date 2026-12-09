# Node.js, NestJS, and Laravel Backend Reference (Coolify)

Use this reference for Node.js, NestJS, Express, Laravel backends, and their background queue workers.

## Resource Baseline (Dev Server)

- **Node.js / NestJS / Laravel Backend**: `cpus: 1.0` (or `0.5` on light Dev), `mem_limit: 1g`, `mem_reservation: 512m`, `pids_limit: 256`
- **Background Worker (BullMQ, Laravel Horizon/Queue)**: `cpus: 0.5` (or `0.25` on Dev), `mem_limit: 512m`, `mem_reservation: 256m`

## Node.js / NestJS Rules

- Cap V8 heap memory to ~75% of `mem_limit` via `NODE_OPTIONS`:
  - `mem_limit: 1g` -> `NODE_OPTIONS: "--max-old-space-size=768"`
  - `mem_limit: 512m` -> `NODE_OPTIONS: "--max-old-space-size=384"`
- Use Node 22+ built-in `fetch` for healthchecks without installing `curl`:

```yaml
healthcheck:
  test:
    [
      "CMD",
      "node",
      "-e",
      "fetch('http://127.0.0.1:3000/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
    ]
  interval: 30s
  timeout: 5s
  retries: 3
  start_period: 30s
```

- Multi-stage build: install all deps and build TypeScript (`npm ci && npm run build`) in `builder`, then copy `dist/` and prune to production deps (`npm ci --omit=dev`) in `runtime` as non-root `USER` (UID `10001`).

## Laravel Rules (PHP 8.3)

- Use multi-stage builds: run `composer install --no-dev --optimize-autoloader --no-interaction` in a `composer:2.8` builder stage, and copy `vendor/` into a `php:8.3-fpm-alpine` (or `serversideup/php:8.3-fpm-nginx` non-root) runtime stage.
- Configure `pm.max_children` in PHP-FPM conservatively for `mem_limit: 1g` (typically `8` to `12` children assuming ~60-80 MB per PHP worker) so traffic spikes do not trigger OOM kills.
- Expose a lightweight `/up` (Laravel 11+ built-in) or `/api/health` route for the healthcheck.
- For database migrations (`php artisan migrate --force`) run as a separate Compose service:

```yaml
  migrate:
    <<: *defaults
    build:
      context: .
      dockerfile: Dockerfile
    restart: "no"
    exclude_from_hc: true
    cpus: 0.5
    mem_limit: 512m
    command: ["php", "artisan", "migrate", "--force"]
    depends_on:
      db:
        condition: service_healthy
```

## Queue Worker Rules

- Run queue workers (`php artisan queue:work --sleep=3 --tries=3 --max-time=3600` or Node BullMQ workers) in a dedicated service with `cpus: 0.5` (or `0.25` on Dev) and `mem_limit: 512m`.
- Set `stop_grace_period: 30s` and `init: true` so in-flight jobs finish before container shutdown.
