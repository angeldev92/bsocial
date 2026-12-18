# Changelog

All notable changes to Bsocial are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project adheres to semantic versioning.

## [0.2.0] — 2026-12-19

Phases 2 to 6: content, real time, communities, admin and hardening, production readiness.

### Added

- Content: posts with text, up to ten images, link previews, background styles and location; media validation by magic bytes with a size and pixel cap and a WebP re-encode; a following feed and a discover feed with keyset pagination; reactions; comments with nested replies; saved and hidden posts; friends as a mutual follow.
- Stories: image, video or text, a tray, view tracking, a viewers list and a 24-hour expiry that every read filters on.
- Reels: upload validation, a vertical player, reactions, comments and shares.
- Messenger: 1:1 and group conversations over WebSockets, attachments, unread tracking, typing indicators, presence, message requests and read marking.
- Notifications with unread counts and per-type preferences: reactions, comments and replies on your content, new followers, friend requests and accepts, and new messages.
- Groups: public and private, owner/admin/moderator/member roles, join requests, invites, rules and group posts.
- Pages: business and creator pages, team roles, followers and page posts.
- Search across people, posts, groups, pages and reels with filters.
- Moderation: reporting for every reportable type, a staff queue with dismiss, remove and suspend decisions, a full moderation history, and per-type rate limits on filing reports.
- Administration: a dashboard with real counts, a fourteen-day growth chart, analytics over up to ninety days, platform settings that take effect immediately, system health and the outbound email queue.
- End-to-end tests: a Playwright suite that signs up through the interface, posts, reloads and checks the post came from the database, and covers the sign-in guard and a refused password.
- Deployment: a CI job that builds both images, boots the Compose stack, waits for `/api/v1/health/ready`, checks the migrations inside the container, serves the built client and runs the end-to-end suite against it.
- Operations: `scripts/backup.sh` and `scripts/restore.sh` for the database and the media volume; `docs/PRODUCTION-READINESS.md` with what was verified and what is still missing.

### Changed

- Every screen after sign-in is a lazy route chunk, so the first paint carries the shell and the landing page.
- The toast stack replaces a repeat of the same message instead of stacking it.
- `docs/ROADMAP.md`, `docs/RISKS.md` and `.env.example` describe the delivered state and the remaining gaps.

### Security

- Rate limits on filing reports (30 per hour per account) and sending messages (60 per minute per account).
- Development helpers are mounted only when the app is not running in production.
- `tests/test_security.py` pins the security headers, HSTS behaviour, the refresh-cookie flags, refresh-token replay, 404-instead-of-403 for private resources and both new limits.

### Performance

- A page-scoped permission context removed an N+1: a twelve-post feed went from 158 SQL statements to 42, the same as a three-post page. `tests/test_performance.py` fails if the statement count grows with the number of rows.
- `scripts/check-bundle.mjs` enforces an entry budget of 150 kB gzipped and at least ten route chunks, and runs in CI after the build.

### Fixed

- The messages screen showed two empty states at once; it now shows one.
- A duplicate "Settings saved" toast stacked on itself in the admin settings form.
- The mobile navigation and phone-width layouts no longer overflow.

### Tests

- 333 backend tests against real PostgreSQL, 48 frontend tests with Vitest, 3 end-to-end tests with Playwright.

## [0.1.0] — 2026-12-18

### Added

- Project foundation: FastAPI backend, React/TypeScript frontend, PostgreSQL schema managed by Alembic, Docker Compose stack, GitHub Actions CI.
- Authentication: registration, login, logout, email verification, password reset and change, scrypt hashing, JWT access tokens, rotating refresh tokens with replay detection, session and device management, login history, lockout, optional TOTP two-factor with backup codes.
- Profiles: display name, bio, location, website, gender, birthday with its own visibility, avatar and cover uploads with validation and WebP processing, public/private profiles.
- Social graph: follow, unfollow, follow requests for private profiles, followers/following lists, blocking, people directory with search.
- Account lifecycle: deactivation, deletion with anonymisation, JSON data export.
- Administration: platform statistics, account search and filtering, suspend/ban/reinstate, audit log, role-based access control.
- Interface: four themes (Bsocial Dark, Bsocial Light, Midnight, Ember), Arabic and English with RTL/LTR, responsive layouts for desktop and mobile, skeleton loaders, toasts, modals, accessible forms.
- Documentation: README, architecture, database, roadmap, risks, coding standards, decisions, API reference, security policy, contributing guide.
- Tests: 77 backend tests against real PostgreSQL, 10 frontend tests with Vitest and React Testing Library.
