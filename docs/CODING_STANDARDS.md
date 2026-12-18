# Coding standards

## General

- Type hints everywhere in Python; `strict` TypeScript on the frontend.
- Small, single-purpose modules. A service never imports from `app.api`; an endpoint never builds SQL.
- No dead code, no commented-out blocks, no TODO without an issue reference.
- Names describe intent (`revoke_all_sessions`, `public_user`), not mechanics.

## Backend (Python)

- Line length 120, `ruff` with `E,F,I,B,UP,S` (security rules on).
- Pydantic v2 models for every request and response; never return ORM objects directly.
- Business errors raise `AppError` subclasses with a stable machine code; the handler turns them into `{"error": {"code", "message", "details"}}`.
- All database writes happen inside the request transaction; if a failure path must persist (failed logins, replay detection), it commits explicitly and the reason is commented.
- Never log secrets, tokens, password hashes or full request bodies.
- New tables require: UUID PK, timestamps, explicit `ondelete`, indexes for every filtered column, and a migration.

## Frontend (TypeScript/React)

- Function components with hooks; no class components.
- Data fetching through TanStack Query; mutations invalidate the exact query keys they affect.
- All user-facing strings go through `t('path.to.key')`; both `en` and `ar` must be updated together.
- Styling uses design tokens and the semantic classes in `globals.css`; hard-coded colours are not allowed (themes would break).
- Every interactive element is a real `<button>`/`<a>` with an accessible name; images have `alt`; forms have labels; focus states are visible.
- No placeholder buttons: if a feature is not implemented, it is not rendered.

## Tests

- Backend: Pytest, real PostgreSQL, one behaviour per test, names in `test_<behaviour>` form. Security boundaries (auth, ownership, privacy, rate limits) must have adversarial tests.
- Frontend: Vitest + React Testing Library, asserting behaviour (what a user sees or triggers), not implementation details.
- A test that cannot fail is not a test. Do not weaken assertions to make a suite green.

## Git

- Branches: `phase-N-short-description`; commits in imperative mood (`Add refresh token rotation`).
- A pull request states what changed, how it was verified (exact commands and results), and what remains.
- Never commit `.env`, tokens, keys or generated media.
