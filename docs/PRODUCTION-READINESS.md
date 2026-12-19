# Production readiness review

Version 0.2.0. This is the written review Phase 6 asks for: what was checked, what the
result was, and what is still missing before real people sign in.

Everything in the "verified" tables was run, not assumed. Anything that was only
reviewed by reading it says so.

## What was verified

| Check | How | Result |
| --- | --- | --- |
| Backend test suite | `pytest` in `backend/`, against a real PostgreSQL database built by the same Alembic migrations as production (pgserver locally, `postgres:16` in CI) | 333 tests collected, all passing |
| Backend lint | `ruff check app tests` | clean |
| Frontend type check | `tsc --noEmit` | clean |
| Frontend unit tests | `vitest run` | 48 tests in 17 files, all passing |
| Frontend production build | `npm run build` | succeeds, entry chunk 119.3 kB gzipped, 37 route chunks |
| Bundle budget | `npm run check:bundle` | entry under the 150 kB gzip budget, at least ten route chunks present |
| End-to-end | `npx playwright test` against the API, a real database and the client | 3 tests passing: sign up through the UI, post and see it survive a reload; a signed-out visitor is sent to sign-in; a wrong password is refused |
| Database migrations | `alembic upgrade head` on an empty database, 14 revisions | applies cleanly; CI repeats it on every push |
| Docker images | CI job `Docker images and Compose stack`: `docker compose build`, `up -d`, waits for `/api/v1/health/ready`, checks the web container serves the client, runs `alembic current` inside the API container, then runs the end-to-end tests against the stack | runs on every push (the images were not built in the development sandbox, which has no Docker daemon) |
| Query behaviour | `tests/test_performance.py` | a feed page of twelve posts issues the same number of statements as a page of three; the notification list is flat as well |

## Architecture in one page

- **API**: FastAPI, SQLAlchemy 2, PostgreSQL, Alembic. Every route is thin; the rules
  live in `app/services/`.
- **One permission resolver**: content lives in a `ContentContainer` (a person, a group
  or a page) and every read or write asks `app/services/permissions.py`. Deny by
  default; a private resource answers 404, not 403, so its existence is not confirmed.
- **Client**: React + TypeScript + Vite, four themes, Arabic and English with RTL/LTR.
  Every screen after sign-in is a lazy route chunk.
- **Deployment**: `docker-compose.yml` with `db` (postgres:16-alpine), `api` (uvicorn,
  migrations on start, non-root user) and `web` (nginx serving the built client and
  proxying `/api`, including the WebSocket upgrade). Only the web container publishes a
  port, and it binds to loopback unless `WEB_BIND` says otherwise.

## Security posture

| Control | Where | Covered by |
| --- | --- | --- |
| Password hashing | scrypt in `app/core/security.py` | `tests/test_auth.py` |
| Access tokens and rotating refresh tokens with replay detection | `app/services/auth.py` | `tests/test_security.py`, `tests/test_auth.py` |
| Refresh cookie `HttpOnly`, `SameSite=Lax`, CSRF header required for cookie refresh | `app/services/auth.py` | `tests/test_security.py` |
| Security headers on every response (CSP, `X-Frame-Options: DENY`, `nosniff`, referrer policy, COOP); HSTS only when enabled | `app/core/middleware.py` | `tests/test_security.py` |
| Rate limits: login, registration, password reset, uploads, reports, messages, plus a global per-IP ceiling | `app/core/rate_limit.py`, endpoints | `tests/test_security.py` |
| Development helpers (seed, outbox) mounted only outside production | `app/main.py` | `tests/test_security.py` |
| Upload validation: magic bytes, size and pixel caps, re-encode to WebP, server-side filenames | `app/services/media.py` | `tests/test_media.py` |
| Authorisation boundaries: private content, private groups, blocked users, staff-only routes | `app/services/permissions.py`, `groups.py` | `tests/test_visibility_hardening.py`, `test_groups.py`, `test_reports.py` |
| Account enumeration: identical answers for unknown emails | `app/services/auth.py` | `tests/test_auth.py` |
| Two-factor with backup codes | `app/services/auth.py` | `tests/test_auth.py` |
| Secrets: none in the repository, `.env` ignored, Compose refuses to start without `SECRET_KEY` | `.gitignore`, `docker-compose.yml` | `git grep` review |

## Performance

- **No N+1 on read paths.** `permissions.ViewerContext` fetches the page's containers,
  authors, roles, follows and blocks once, and `can()` / `can_view_content()` remain the
  only places the rules live. `tests/test_performance.py` fails if the statement count
  starts growing with the number of rows.
- **Indexes** cover the shapes the queries use: `(container_id, created_at)` and
  `(author_id, created_at)` on content, `(stream_channel, created_at)` for the feed,
  `(conversation_id, created_at)` for messages, `(user_id, created_at)` for
  notifications and login history, `(status, created_at)` for the moderation queue, and
  the follow, block, membership and invite lookups.
- **Pagination** is keyset (`created_at`, `id`) for feeds and timelines; `OFFSET` is
  used only for admin lists where a stable page number matters.
- **The client** ships the shell and the landing page first; the feed, the editor, the
  dashboard and every settings form load on demand. `scripts/check-bundle.mjs` keeps it
  that way.

## Operations

- **Configuration** is environment only (`app/core/config.py`, documented in
  `.env.example`). `SECRET_KEY` is required; `ENVIRONMENT=production` turns off the
  interactive docs, the dev helpers and the permissive host list, and turns on HSTS
  when `HSTS_ENABLED=true`.
- **Health**: `GET /api/v1/health` (liveness, version, environment) and
  `GET /api/v1/health/ready` (a real database round trip). Compose waits on the ready
  endpoint before starting the web container, so nginx never serves a half-migrated API.
- **Logs**: JSON in production with a request id on every line; the same id is returned
  in the `x-request-id` response header. `LOG_JSON=false` gives human-readable lines.
- **Admin observability**: the dashboard reports database reachability, version,
  uptime and the migration head, plus the outbound email queue.
- **Backups**: `scripts/backup.sh` writes a `pg_dump` and a media archive;
  `scripts/restore.sh` puts them back. Both are written and reviewed but have not been
  run in this environment (no Docker daemon); run them once on the target host before
  trusting them.
- **Rolling a migration back**: `alembic downgrade` is not always a clean undo. The
  sticker revision (`8f3c1d2a9b47`) refuses to run when the database holds a post whose
  only content is a sticker, because the pre-sticker schema cannot store one; it counts
  the rows, prints the `SELECT` that lists them and rolls back untouched. Give those
  posts text or delete them first. Read a downgrade's output before assuming it ran.

## Known gaps before real users

1. **Rate limiting is in-process.** `RateLimitBackend` has one in-memory implementation,
   so limits are per worker. Run the API with a single worker, or add the Redis backend
   before scaling out. This is the first thing to fix for a busy instance.
2. **Media lives on a local volume.** Fine for one host; a second API node or a CDN
   needs object storage behind `media_service.storage`.
3. **No metrics or tracing.** Logs and health endpoints only; nothing scrapes latency or
   error rates yet.
4. **Email needs a real provider.** `EMAIL_BACKEND=console` writes to `email_outbox` and
   the log; SMTP is implemented, but delivery, bounces and complaints are unverified.
5. **HTTPS is the proxy's job.** Compose serves plain HTTP on loopback. Put it behind a
   TLS-terminating proxy and set `REFRESH_COOKIE_SECURE=true` before anyone signs in
   over a network.
6. **Search is PostgreSQL full-text.** Correct and permission-aware, but revisit with a
   dedicated index when the corpus gets large.
7. **No scheduled backups.** The scripts exist; a cron entry or a systemd timer on the
   host is the operator's job, and it should be tested by restoring once.
8. **Dependency updates are manual.** Pinned ranges and a lockfile, but no automated
   update pull requests yet.

## First deploy checklist

1. Copy `.env.example` to `.env`; set `SECRET_KEY`, `POSTGRES_PASSWORD`,
   `PUBLIC_BASE_URL`, `CORS_ORIGINS`, `TRUSTED_HOSTS`.
2. `docker compose up -d --build`; wait for `docker compose ps` to show `api` healthy.
3. Open the web container's URL, register the first account, then promote it:
   `docker compose exec api python -c "..."` (see `docs/LOCAL-UBUNTU.md`) or use the
   admin endpoints once the role is set.
4. Set `ENVIRONMENT=production`, `DEBUG=false`, `REFRESH_COOKIE_SECURE=true`,
   `HSTS_ENABLED=true` once TLS is in front of the stack.
5. Run `scripts/backup.sh` and restore it once into a scratch database.
6. Watch `GET /api/v1/health/ready` and the JSON logs for the first day.
