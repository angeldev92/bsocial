# Roadmap

Six phases, each ending with a working, tested slice — never a plan-only milestone. A feature counts as done only when the UI works, the API works, the database operations work, permissions are enforced, validation works and tests pass.

## Phase 1 — Foundation (complete)

Repository, architecture, schema, authentication, profiles, design system.

Delivered: registration, login/logout, email verification, password reset, JWT + rotating refresh tokens with replay detection, session and device management, login history, lockout, optional TOTP two-factor with backup codes, profile CRUD with avatar/cover processing, public/private profiles, follow graph with requests, blocking, people directory, account deactivation/deletion, data export, admin user management with audit log, four themes, Arabic/English with RTL, Docker Compose, CI, and 64 backend + 10 frontend tests.

## Phase 2 — Content

Posts (text, images, multiple images, link previews, background text, polls), media pipeline for post attachments, chronological and ranked feed with keyset pagination, reactions, comments with nested replies, editing/deleting, saved and hidden posts, reposts, hashtags and mentions, friends (mutual follow) and suggestions.

Exit criteria: feed page loads real posts from the API with pagination; every reaction/comment writes to the database; permission tests cover private posts and blocked users.

## Phase 3 — Real time

Stories (image/video/text, viewers, reactions, expiry job, archive, highlights), Reels (upload validation, vertical player), Messenger over WebSockets (1:1 and group conversations, attachments, voice notes, read receipts, typing indicators, presence), notifications with unread counts and preferences.

Exit criteria: two browser sessions exchange messages live; story expiry runs on a scheduler; notification fan-out is tested.

## Phase 4 — Communities and search

Groups (public/private, roles, membership requests, rules, group posts), Pages (business/creator, roles, followers, analytics), global search across people, posts, groups, pages, hashtags and videos with filters and sorting, privacy settings UI, reporting and moderation queue.

## Phase 5 — Admin and hardening

Full admin dashboard (dashboard, users, content moderation, reports, roles, settings, system health, background jobs), analytics, security hardening pass (dependency audit, header review, penetration-style tests of authorisation boundaries), performance work (query plans, indexes, caching abstraction).

## Phase 6 — Production readiness

Complete test coverage pass (unit, integration, E2E), production Docker deployment, documentation, GitHub Actions release pipeline, backup/restore procedure, observability, and a written production readiness review that states exactly what was verified.
