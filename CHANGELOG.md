# Changelog

All notable changes to Bsocial are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project adheres to semantic versioning.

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
