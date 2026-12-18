# Database schema

PostgreSQL, managed by Alembic. UUID primary keys (`uuid`), `created_at`/`updated_at` timestamps on every table, foreign keys with explicit cascade behaviour, and indexes on every column used for filtering or ordering.

## Phase 1 tables (implemented)

### users
Identity and account state.

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| email | varchar(255) | unique, stored lower-case |
| username | varchar(32) | unique, `^[a-z][a-z0-9_]{2,23}$` |
| password_hash | varchar(255) | scrypt, format `scrypt$n$r$p$salt$hash` |
| role | varchar | `user` / `moderator` / `admin` (CHECK constraint) |
| status | varchar | `active` / `suspended` / `banned` / `deactivated` / `deleted` |
| email_verified_at, last_login_at, password_changed_at | timestamptz | |
| failed_login_count, locked_until | int, timestamptz | lockout after 5 failures |
| suspended_until, moderation_reason | timestamptz, varchar | moderation state |
| totp_secret_encrypted, totp_enabled_at | varchar, timestamptz | 2FA |
| deleted_at | timestamptz | soft deletion marker |

### profiles (1:1 with users)
`display_name`, `bio`, `location`, `website`, `gender`, `birthday`, `birthday_visibility`, `visibility` (`public`/`private`), `avatar_media_id`, `cover_media_id` (FK → media_files, `ON DELETE SET NULL`), `verification_status`, `verification_note`. Index on `display_name`.

### user_settings (1:1 with users)
`language`, `theme`, `reduced_motion`, `email_notifications`, `who_can_follow`, `who_can_message`, `show_activity_status`.

### sessions
One row per signed-in device: `user_id` (FK, cascade), `device_name`, `user_agent`, `ip_address`, `last_used_at`, `expires_at`, `revoked_at`, `revoked_reason`, `trusted`. Index `(user_id, revoked_at)`.

### refresh_tokens
`session_id` (FK, cascade), `user_id` (FK, cascade), `token_hash` (unique), `expires_at`, `used_at`, `revoked_at`. One row per issued token, which is what makes rotation and replay detection possible.

### login_events
`user_id` (FK, `SET NULL` so history survives account deletion), `email_attempted`, `success`, `method`, `failure_reason`, `ip_address`, `user_agent`. Index `(user_id, created_at)`.

### email_tokens
`user_id` (FK, cascade), `purpose` (`verify_email` / `reset_password`), `token_hash` (unique), `expires_at`, `used_at`. Issuing a new token invalidates the previous unused one.

### follows
`follower_id`, `following_id` (both FK, cascade), `status` (`pending` / `accepted`), `accepted_at`. Unique `(follower_id, following_id)`, `CHECK follower_id <> following_id`, index `(following_id, status)`.

### blocks
`blocker_id`, `blocked_id` (both FK, cascade), unique pair, `CHECK blocker_id <> blocked_id`, index on `blocked_id`. Blocking deletes any follow rows in both directions.

### media_files
`owner_id` (FK, cascade), `kind` (`avatar`/`cover`/`attachment`), `storage_key` (unique), `thumbnail_key`, `original_name`, `mime_type`, `byte_size`, `width`, `height`, `checksum`, `visibility`, `deleted_at`. Index `(owner_id, kind)`. Bytes never live in the database.

### two_factor_backup_codes
`user_id` (FK, cascade), `code_hash`, `used_at`. Index on `user_id`.

### audit_logs
`actor_id` (FK, `SET NULL`), `action`, `target_type`, `target_id`, `metadata` (JSONB), `ip_address`, `user_agent`. Indexes `(actor_id, created_at)` and `(action)`.

### email_outbox
Every outbound email: `to_address`, `subject`, `body`, `sent_at`, `error`, `meta` (JSONB). Used by the console backend and as a delivery record with SMTP.

## Phase 2–4 tables (designed, not yet migrated)

The full target schema is fixed now so later migrations stay additive:

`posts`, `post_media`, `reactions` (`user_id`, `target_type`, `target_id`, `kind` in like/love/haha/wow/sad/angry), `comments`, `comment_reactions`, `hashtags`, `post_hashtags`, `stories`, `story_views`, `conversations`, `conversation_members`, `messages`, `message_attachments`, `groups`, `group_members`, `pages`, `page_members`, `notifications`, `reports`, `saved_posts`, `polls`, `poll_options`, `poll_votes`, `moderation_actions`.

Design rules applied to all of them:

- Polymorphic targets (`reactions`, `reports`, `notifications`) use `(target_type, target_id)` with an index on the pair, never a nullable column per type.
- Feeds are paginated by `(created_at, id)` keyset pagination, not `OFFSET`, once volume grows.
- Soft deletion (`deleted_at`) for user-generated content; hard deletion only for media bytes and expired tokens.
- Every foreign key states its cascade behaviour explicitly; nothing relies on the default.

## Migration policy

- One Alembic migration per logical change, generated with `alembic revision --autogenerate` and reviewed by hand before committing.
- Migrations are applied in CI to a clean PostgreSQL 16 database on every pull request, and by the container entrypoint before the API starts.
- No destructive migration ships without a documented rollback in the PR description.
