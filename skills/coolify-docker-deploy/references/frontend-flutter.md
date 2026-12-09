# Frontend and Flutter Web Reference (Coolify)

Use this reference for Flutter Web apps, React/Vite/Vue static SPAs, Nginx dashboards, and Next.js SSR applications.

## Resource Baseline (Dev Server)

- **Flutter Web / Static SPA / Nginx Dashboard**: `cpus: 0.25`, `mem_limit: 128m`, `mem_reservation: 64m` (strict ceiling: never allocate more than `0.25` CPU and `128m` RAM to static frontends)
- **Next.js SSR Frontend**: `cpus: 1.0` (or `0.5` on light Dev), `mem_limit: 512m` (start at `512m`, raise to `1g` only if SSR traffic or image optimization requires it), `mem_reservation: 256m`

## Flutter Web Multi-Stage Dockerfile (Nginx Unprivileged)

Build Flutter Web in the builder stage and serve `build/web` via `nginxinc/nginx-unprivileged` (runs non-root on port `8080` by default):

```dockerfile
# Stage 1: Build Flutter Web
FROM ghcr.io/cirruslabs/flutter:3.24.5 AS builder

WORKDIR /app
COPY pubspec.yaml pubspec.lock ./
RUN flutter pub get

COPY . .
RUN flutter build web --release

# Stage 2: Serve static assets via unprivileged Nginx
FROM nginxinc/nginx-unprivileged:1.27-alpine AS runtime

COPY --from=builder /app/build/web /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 8080
```

Minimal `nginx.conf` for SPA routing and healthcheck:

```nginx
server {
    listen 8080;
    server_name _;
    root /usr/share/nginx/html;
    index index.html;

    location /health {
        access_log off;
        return 200 "ok\n";
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Healthcheck for Nginx Alpine (`wget` is built into BusyBox Alpine):

```yaml
healthcheck:
  test: ["CMD", "wget", "-qO-", "http://127.0.0.1:8080/health"]
  interval: 30s
  timeout: 5s
  retries: 3
  start_period: 10s
```

## Next.js Standalone Multi-Stage Dockerfile

Enable `output: "standalone"` in `next.config.mjs` (or `next.config.ts`) so the runtime image does not copy `node_modules`.

```dockerfile
# syntax=docker/dockerfile:1.7
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

FROM node:22-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME="0.0.0.0" \
    PORT=3000

RUN addgroup -g 10001 -S nodejs \
    && adduser -u 10001 -S nextjs -G nodejs

COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static

USER nextjs
EXPOSE 3000

CMD ["node", "server.js"]
```

## Frontend Gotchas

- Always set `HOSTNAME="0.0.0.0"` in Next.js runtime so Coolify Traefik can reach port `3000`.
- For Next.js with `mem_limit: 512m`, set `NODE_OPTIONS: "--max-old-space-size=384"` (75% of `mem_limit`). With `mem_limit: 1g`, use `--max-old-space-size=768`.
- For Vite/React static SPAs, follow the exact same Nginx unprivileged pattern as Flutter Web (`npm run build` -> copy `dist/` into `/usr/share/nginx/html`) with `0.25` CPU and `128m` RAM.
