# Roadmap

Six phases, each ending with a working, tested slice — never a plan-only milestone. A feature counts as done only when the UI works, the API works, the database operations work, permissions are enforced, validation works and tests pass.

All six phases are delivered. What each one shipped is below, with the evidence that says so.

## Phase 1 — Foundation (complete)

Repository, architecture, schema, authentication, profiles, design system.

Delivered: registration, login/logout, email verification, password reset, JWT + rotating refresh tokens with replay detection, session and device management, login history, lockout, optional TOTP two-factor with backup codes, profile CRUD with avatar/cover processing, public/private profiles, follow graph with requests, blocking, people directory, account deactivation/deletion, data export, admin user management with audit log, four themes, Arabic/English with RTL, Docker Compose, CI.

## Phase 2 — Content (complete)

Delivered: posts with text, up to ten images, link previews, background styles and location; a media pipeline that validates magic bytes, caps size and pixels and re-encodes to WebP; a chronological following feed and a discover feed with keyset pagination; reactions, comments with nested replies, editing and deletion; saved and hidden posts; friends as a mutual follow with requests.

## Phase 3 — Real time (complete)

Delivered: stories (image, video or text) with a tray, view tracking, a viewers list and a 24-hour expiry that every read filters on, with expired rows purged; reels with upload validation, a vertical player, reactions, comments and shares; messenger over WebSockets with 1:1 and group conversations, attachments, unread tracking, typing indicators and presence; message requests for people you do not follow; notifications with unread counts and per-type preferences.

## Phase 4 — Communities and search (complete)

Delivered: groups (public and private, owner/admin/moderator/member roles, join requests, invites, rules, group posts); pages (business and creator pages, team roles, followers, page posts); global search across people, posts, groups, pages and reels with filters; reporting for every reportable type and a staff moderation queue with dismiss, remove and suspend decisions plus a full moderation history.

## Phase 5 — Admin and hardening (complete)

Delivered: an admin dashboard with real counts, a fourteen-day growth chart, platform settings that take effect immediately, system health (database, version, uptime, migration head) and the outbound email queue; analytics over up to ninety days.

Security: rate limits on reports and messages, development routes absent in production, and `tests/test_security.py` pinning the headers, the refresh-cookie flags, refresh-token replay, 404-not-403 for private resources and both new limits.

Performance: a page-scoped permission context removed an N+1 that made a twelve-post feed cost 158 statements instead of 42; every screen after sign-in became a lazy route chunk; `tests/test_performance.py` and `scripts/check-bundle.mjs` keep both properties.

## Phase 6 — Production readiness (complete)

Delivered: an end-to-end Playwright suite (sign up through the UI, post, reload, sign-in guard, wrong password) that CI runs against the real Compose stack; a Docker job that builds both images, boots the stack, waits for readiness, checks the migrations inside the container and serves the built client; documentation updated to the current state, including `docs/PRODUCTION-READINESS.md`; a backup and restore procedure in `scripts/`; and the written review that states exactly what was verified and what is still missing.

## Next

The gaps the review names, in the order they start to hurt: a Redis rate-limit backend before running more than one API worker, object storage for media before a second node, a metrics endpoint, a real email provider, and TLS in front of the stack. `docs/RISKS.md` carries the same list with the current status of each.
