# Bsocial

**Connect. Share. Belong.** — a modern, open-source social network platform.

![Bsocial](docs/brand/bsocial-hero.jpg)

Bsocial is a real, database-driven social platform: FastAPI + PostgreSQL on the back end, React + TypeScript on the front, with accounts, profiles, a follow graph, privacy controls, four visual themes and full Arabic/English (RTL/LTR) support.

Developed by **BurnMyWallet**. Licensed under the MIT License.

---

## Status

Phase 1 is complete and tested. Every feature below is wired end to end: UI → API → PostgreSQL, with permissions and validation enforced on the server.

| Area | What works |
| --- | --- |
| Accounts | Register, sign in/out, email verification, password reset, account deactivation and deletion |
| Sessions | JWT access tokens, rotating refresh tokens with reuse detection, device list, per-session revoke, login history |
| Security | scrypt password hashing, two-factor (TOTP + backup codes), lockout after repeated failures, rate limiting, RBAC, audit log, security headers |
| Profiles | Display name, bio, location, website, birthday with its own visibility, avatar and cover uploads (validated, resized, WebP), public/private profiles |
| Social graph | Follow/unfollow, follow requests for private profiles, followers/following lists, blocking, people directory |
| Privacy | Private profiles, per-field visibility, blocked accounts hidden from search, data export |
| Admin | Platform statistics, account search, suspend/ban/reinstate, audit trail |
| Interface | Four themes (Bsocial Dark, Bsocial Light, Midnight, Ember), Arabic/English with RTL, responsive desktop/mobile layouts, skeletons, toasts, modals |

Phases 2–6 (posts, feed, stories, reels, messenger, groups, pages, search, full moderation) are specified in [docs/ROADMAP.md](docs/ROADMAP.md). The interface deliberately contains no placeholder buttons: anything not built yet is not shown.

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, PostgreSQL, WebSockets (phase 3)
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router, React Hook Form, Zod, Lucide
- **Infrastructure:** Docker, Docker Compose, GitHub Actions
- **Testing:** Pytest (real PostgreSQL), Vitest, React Testing Library, Playwright

## Quick start (Docker)

```bash
cp .env.example .env          # then set SECRET_KEY
docker compose up --build
```

- Web: http://localhost:8080
- API docs: http://localhost:8000/api/docs (disabled in production)

Create the first administrator:

```bash
docker compose exec api python -m scripts.seed --admin-email you@example.com --admin-password 'Str0ngPassw0rd!'
```

## Local development

Backend:

```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev     # http://localhost:5173, proxies /api to :8000
```

Emails (verification, password reset) are written to the log and to the `email_outbox` table in development; `GET /api/v1/dev/outbox` lists them and is never mounted in production.

## Tests

```bash
cd backend && pytest -q          # 64 tests against a real PostgreSQL database
cd frontend && npm test          # Vitest + React Testing Library
cd frontend && npm run e2e       # Playwright end-to-end (needs the stack running)
```

The backend suite starts its own PostgreSQL instance (via `pgserver`) and applies the Alembic migrations, so it exercises the same schema production uses.

## Project layout

```
backend/    FastAPI app, models, services, Alembic migrations, tests
frontend/   React app, design system, i18n, themes, tests
docs/       Architecture, database, roadmap, risks, decisions, API reference
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Database schema](docs/DATABASE.md)
- [Roadmap](docs/ROADMAP.md)
- [Technical risks](docs/RISKS.md)
- [Coding standards](docs/CODING_STANDARDS.md)
- [Engineering decisions](docs/DECISIONS.md)
- [API reference](docs/API.md)
- [Contributing](CONTRIBUTING.md) · [Security policy](SECURITY.md) · [Changelog](CHANGELOG.md)

---

Bsocial — Connect. Share. Belong. Developed by BurnMyWallet.
