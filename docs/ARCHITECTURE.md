# Architecture

Bsocial is a single-page React client talking to a FastAPI JSON API backed by PostgreSQL. The two run as separate containers behind the same origin (nginx proxies `/api`), so cookies and CSRF rules stay simple.

```
Browser (React 18 + Vite)
   │  fetch /api/v1/...   (Bearer access token, httpOnly refresh cookie)
   ▼
nginx  ──►  FastAPI (uvicorn)
              │  routers → services → SQLAlchemy models
              │  PostgreSQL 16 (Alembic migrations)
              ├── Media storage abstraction (local disk in dev, S3-compatible in prod)
              └── Email backend (console log + outbox table in dev, SMTP in prod)
```

## Backend layering

| Layer | Responsibility |
| --- | --- |
| `app/api/v1/endpoints` | HTTP concerns only: status codes, request/response schemas, rate limits, cookie handling |
| `app/services` | Business rules: registration, sessions, follow graph, media processing, email, audit |
| `app/models` | SQLAlchemy 2 models, constraints, indexes |
| `app/schemas` | Pydantic v2 validation and response shapes |
| `app/core` | Config, security primitives, errors, logging, middleware, rate limiting |
| `app/db` | Engine, session factory, declarative base |

Rules that keep it honest:

- Endpoints never build SQL by hand; everything goes through SQLAlchemy expressions (parameterised).
- Authorisation is checked in the service or a dependency, never in the client. `get_current_user` re-checks the session row on every request, so revoking a session takes effect immediately even if the access token is still valid.
- Privacy decisions live in one place: `app/services/profiles.py::public_user` decides what a viewer may see, and every profile/list endpoint uses it.
- Each request is one transaction: `get_db` commits on success, rolls back on error. Failure paths that must persist (failed logins, refresh-token replay) commit explicitly.

## Authentication

1. `POST /auth/register` or `/auth/login` returns an **access token** (HS256 JWT, 15 min, carries `sub`, `sid`, `role`) and sets a **refresh token** in an httpOnly, SameSite=Lax cookie scoped to `/api/v1/auth`.
2. Refresh tokens are random 40-byte values; only their SHA-256 hash is stored, one row per token (`refresh_tokens`), tied to a `sessions` row.
3. `POST /auth/refresh` rotates: the presented token is marked used and a new one is issued. Presenting an already-used token is treated as theft: the whole session family is revoked and the event is audited.
4. Cookie-based refresh requires the `X-CSRF: 1` header, so a cross-site form post cannot rotate a session.
5. Passwords are hashed with scrypt (N=2^14, r=8, p=1, 32-byte salt). No dependency on bcrypt's 72-byte truncation.
6. Two-factor uses TOTP (30 s window, one step of drift) plus eight single-use backup codes stored as hashes. The TOTP secret is encrypted at rest with Fernet, keyed from `SECRET_KEY`.

## Frontend

- `AuthProvider` bootstraps the session by calling `/auth/refresh` once on load, then `/me`; the access token lives in memory only.
- `lib/api.ts` is the single HTTP client. On a 401 it asks the auth provider for one refresh and retries the request exactly once.
- `I18nProvider` owns language and direction; `ThemeProvider` owns the theme. Both persist to `localStorage` and to the user's server-side settings, and are applied to `<html>` (`lang`, `dir`, `data-theme`).
- Design tokens are CSS custom properties per theme (`src/styles/globals.css`); components use semantic classes (`card`, `btn`, `input`) so a theme change never requires touching a component.

## Media

`app/services/media.py` validates uploads by magic bytes (JPEG/PNG/GIF/WebP), enforces size and pixel limits, crops avatars to a square, downsizes covers, and stores WebP plus a thumbnail. PostgreSQL keeps only metadata and the storage key. `StorageBackend` is a protocol: `LocalStorage` today, an S3-compatible implementation later, with no model changes.

## Scaling notes

- The app is stateless apart from media; any number of API workers can sit behind a load balancer.
- Rate limiting uses a `RateLimitBackend` protocol with an in-process implementation. Multi-worker deployments must plug in a shared backend (Redis) — documented in `docs/DECISIONS.md`.
- Database access is pooled (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`); long-running work (thumbnailing at scale, feed fan-out) belongs in a background worker in phase 2+.
