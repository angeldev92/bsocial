# API reference

Base path: `/api/v1`. JSON in, JSON out. Errors always look like:

```json
{ "error": { "code": "validation_error", "message": "Request validation failed", "details": [] } }
```

Authenticated requests send `Authorization: Bearer <access token>`. The refresh token travels in the `bsocial_refresh` httpOnly cookie; cookie-based refresh additionally requires `X-CSRF: 1`.

Interactive OpenAPI docs: `/api/docs` (development and staging only).

With Docker Compose only the web container publishes a port, so the API is reached
through it: `http://localhost:8080/api/v1/...` and `http://localhost:8080/api/docs`.
The API container listens on `api:8000` inside the Compose network. Running the API
directly with `uvicorn` (local development) serves it on `http://localhost:8000`.

## System

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/health` | – | Liveness with version and environment |
| GET | `/health/ready` | – | Readiness, includes a database round-trip |

## Auth

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| POST | `/auth/register` | – | Create an account; returns access token + user, sets refresh cookie |
| POST | `/auth/login` | – | Sign in; `totp_code` required when 2FA is enabled (`code: totp_required` otherwise) |
| POST | `/auth/refresh` | cookie | Rotate the refresh token, return a new access token |
| POST | `/auth/logout` | Bearer | Revoke the current session |
| POST | `/auth/logout-all` | Bearer | Revoke every session of the user |
| GET | `/auth/sessions` | Bearer | Active sessions with `current` flag |
| DELETE | `/auth/sessions/{id}` | Bearer | Revoke one session |
| GET | `/auth/login-history` | Bearer | Last 20 sign-in attempts |
| POST | `/auth/email/verify-request` | Bearer | Send a fresh verification link |
| POST | `/auth/email/verify` | – | Consume a verification token |
| POST | `/auth/password/forgot` | – | Always 200; sends a reset link when the account exists |
| POST | `/auth/password/reset` | – | Set a new password, revoke all sessions |
| POST | `/auth/password/change` | Bearer | Change password with the current one; other sessions are revoked |
| POST | `/auth/2fa/setup` | Bearer | Generate a TOTP secret and otpauth URL |
| POST | `/auth/2fa/enable` | Bearer | Verify a code, enable 2FA, return backup codes |
| POST | `/auth/2fa/disable` | Bearer | Disable with password (+ code when enabled) |
| POST | `/auth/2fa/backup-codes` | Bearer | Regenerate backup codes |

## Account

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/me` | Bearer | Full account, profile and settings |
| PATCH | `/me/profile` | Bearer | Update profile fields (validated, audited) |
| PATCH | `/me/settings` | Bearer | Theme, language, privacy and notification settings |
| POST | `/me/avatar` | Bearer | Multipart upload; validated, cropped, converted to WebP |
| DELETE | `/me/avatar` | Bearer | Remove the avatar |
| POST | `/me/cover` | Bearer | Multipart upload for the cover photo |
| DELETE | `/me/cover` | Bearer | Remove the cover |
| GET | `/me/follow-requests` | Bearer | Pending follow requests |
| POST | `/me/follow-requests/{id}/accept` | Bearer | Accept |
| POST | `/me/follow-requests/{id}/decline` | Bearer | Decline |
| GET | `/me/blocks` | Bearer | Blocked accounts |
| POST | `/me/deactivate` | Bearer | Deactivate (password required) |
| DELETE | `/me` | Bearer | Delete and anonymise (password + username confirmation) |
| GET | `/me/export` | Bearer | Download account data as JSON |

## Users

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/users?q=&limit=&offset=` | optional | Directory; excludes self and blocked accounts |
| GET | `/users/{username}` | optional | Public profile; `restricted: true` for private profiles |
| GET | `/users/{username}/followers` | optional | Paginated followers (403 when the profile is private and the viewer is not an accepted follower, or when either side blocks the other) |
| GET | `/users/{username}/following` | optional | Paginated following (same 403 rule as followers) |
| POST | `/users/{username}/follow` | Bearer | Follow or create a request |
| DELETE | `/users/{username}/follow` | Bearer | Unfollow |
| POST | `/users/{username}/block` | Bearer | Block (removes follows in both directions) |
| DELETE | `/users/{username}/block` | Bearer | Unblock |

## Media

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/media/{id}?variant=full\|thumb` | optional | Streams stored media; private media returns 404 to non-owners |

## Content (feed, posts, comments)

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/feed?scope=following\|discover&cursor=&limit=` | yes | Personal posts from you and the people you follow, or public posts |
| GET | `/feed/saved` | yes | Posts you saved |
| POST | `/posts` | yes | Create a post; `media_ids` are your own uploads |
| GET | `/posts/{id}` | optional | One post, if you may see it |
| PATCH | `/posts/{id}` | yes | Edit body, visibility, link or location |
| DELETE | `/posts/{id}` | yes | Soft delete |
| GET | `/users/{username}/posts` | optional | Someone's timeline (personal container only) |
| PUT | `/posts/{id}/reaction` | yes | Like/love/haha/wow/sad/angry |
| DELETE | `/posts/{id}/reaction` | yes | Remove your reaction |
| GET | `/posts/{id}/comments` | optional | Comments, oldest first, cursor paged |
| POST | `/posts/{id}/comments` | yes | Comment, or reply with `parent_id` |
| PATCH | `/comments/{id}` | yes | Edit your comment |
| DELETE | `/comments/{id}` | yes | Delete your comment, or moderate it |
| PUT | `/comments/{id}/reaction` | yes | React to a comment |
| DELETE | `/comments/{id}/reaction` | yes | Remove that reaction |
| POST | `/posts/{id}/save` | yes | Save a post |
| DELETE | `/posts/{id}/save` | yes | Unsave |
| POST | `/posts/{id}/hide` | yes | Hide a post from your feed |

## Media

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| POST | `/media/attachments` | yes | Upload an image (re-encoded) or an MP4/WebM video (kept as uploaded) |
| DELETE | `/media/attachments/{id}` | yes | Delete an unattached upload |
| GET | `/media/{id}?variant=full\|thumb` | optional | Stream it; follows the post, reel or profile it belongs to |

## Stories

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| POST | `/stories` | yes | Photo, video or text story; expires in 24 hours |
| GET | `/stories` | yes | Tray: you first, then people you follow, with a seen flag |
| GET | `/stories/{id}` | optional | One live story |
| POST | `/stories/{id}/view` | yes | Record a view (the author's own view is not counted) |
| GET | `/stories/{id}/viewers` | yes | Who viewed it; author or staff only |
| DELETE | `/stories/{id}` | yes | Delete |

## Reels

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| POST | `/reels` | yes | Create a reel from one of your videos; caption and hashtags optional |
| GET | `/reels?scope=discover\|following&tag=&cursor=&limit=` | yes | The reel stream, newest first |
| GET | `/reels/{id}` | optional | One reel |
| DELETE | `/reels/{id}` | yes | Delete the reel and its video |
| PUT | `/reels/{id}/reaction` | yes | Like a reel |
| DELETE | `/reels/{id}/reaction` | yes | Remove the like |
| GET | `/reels/{id}/comments` | optional | Comments on a reel |
| POST | `/reels/{id}/comments` | yes | Comment, or reply with `parent_id` |
| POST | `/reels/{id}/share` | yes | Count a share and return the reel link |

## Groups

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| POST | `/groups` | yes | Create a group; you become its owner |
| GET | `/groups?q=&limit=&offset=` | optional | Public groups, plus private ones you are in |
| GET | `/groups/{id}` | optional | 404 for a private group you are not in |
| GET | `/groups/by-slug/{slug}` | optional | Same, by address |
| PATCH | `/groups/{id}` | yes | Owner/admin: name, description, rules; owner only: privacy |
| DELETE | `/groups/{id}` | yes | Owner only |
| POST | `/groups/{id}/join` | yes | Joins a public group at once, or asks to join a private one |
| DELETE | `/groups/{id}/join` | yes | Leave; the owner cannot leave |
| GET | `/groups/{id}/requests` | yes | Pending join requests (owner/admin) |
| POST | `/groups/{id}/requests/{rid}/approve` | yes | Approve, which adds the member |
| POST | `/groups/{id}/requests/{rid}/decline` | yes | Decline |
| GET | `/groups/{id}/members` | optional | Members with their roles |
| PATCH | `/groups/{id}/members/{uid}` | yes | Owner: change a role |
| DELETE | `/groups/{id}/members/{uid}` | yes | Owner/admin: remove a member |
| GET | `/groups/{id}/posts` | optional | The group's posts |
| POST | `/groups/{id}/posts` | yes | Post inside the group (members only) |

## Messaging

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/conversations` | yes | Your conversations, newest activity first |
| POST | `/conversations` | yes | Start or reuse a direct conversation |
| POST | `/conversations/groups` | yes | Create a group conversation |
| GET | `/conversations/{id}` | yes | One conversation |
| GET | `/conversations/{id}/messages` | yes | Messages, cursor paged |
| GET | `/admin/overview` | admin | Dashboard counts across users, content, reports and media |
| GET | `/admin/analytics` | admin | Daily signups, posts, comments and messages (`days` up to 90) |
| GET | `/admin/moderation-history` | admin | Every moderation decision, newest first |
| GET | `/admin/settings` | admin | Platform settings with their current values |
| PATCH | `/admin/settings` | admin | Change settings (registration switch, upload limits) |
| GET | `/admin/health` | admin | Database reachability, version, uptime, migration head |
| GET | `/admin/jobs` | admin | Outbound email queue and the last ten rows |
| POST | `/reports` | yes | Report a post, comment, account, group, page, reel or story |
| GET | `/reports/mine` | yes | The reports you filed and where they stand |
| GET | `/moderation/reports` | staff | The moderation queue (`status`, `target_type`, paging) |
| GET | `/moderation/reports/summary` | staff | Queue counts by status |
| POST | `/moderation/reports/{id}/review` | staff | Take a report into review |
| POST | `/moderation/reports/{id}/resolve` | staff | Dismiss, remove the content, or suspend the author |
| POST | `/pages` | yes | Create a page; the creator becomes its owner |
| GET | `/pages` | yes | Discover pages (`q`, `category`, paging) |
| GET | `/pages/by-slug/{slug}` | yes | One page by its address |
| PATCH | `/pages/{id}` | team | Change the page's identity and customization |
| DELETE | `/pages/{id}` | owner | Delete a page; its posts go with it |
| POST | `/pages/{id}/follow` | yes | Follow a page |
| DELETE | `/pages/{id}/follow` | follower | Stop following a page |
| GET | `/pages/{id}/followers` | yes | Who follows the page |
| GET | `/pages/{id}/team` | team | Roles on the page |
| PATCH | `/pages/{id}/team/{user_id}` | owner | Set a follower's role (admin, editor, follower) |
| DELETE | `/pages/{id}/team/{user_id}` | team | Remove someone from the page |
| GET | `/pages/{id}/posts` | yes | The page's posts |
| POST | `/pages/{id}/posts` | team | Post as the page |
| GET | `/pages/{id}/analytics` | team | Followers, posts, reactions, comments and top posts |
| GET | `/conversations/requests` | yes | Pending message requests (`direction=incoming` default, or `outgoing`) |
| POST | `/conversations/{id}/accept` | yes | Recipient accepts a request; the thread becomes an ordinary chat |
| POST | `/conversations/{id}/decline` | yes | Recipient declines; the thread is gone for both sides |
| POST | `/conversations/{id}/read` | yes | Mark read |
| DELETE | `/conversations/{id}/messages/{mid}` | yes | Delete your message |
| WS | `/realtime` | yes | Live messages, typing, presence and read receipts |

## Notifications

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/notifications?limit=&offset=&unread=` | yes | Your notifications with the unread count |
| GET | `/notifications/unread-count` | yes | Just the count |
| POST | `/notifications/read-all` | yes | Mark everything read |
| POST | `/notifications/{id}/read` | yes | Mark one read |
| GET | `/notifications/preferences` | yes | Per-type in-app and email switches |
| PATCH | `/notifications/preferences/{kind}` | yes | Change one switch |

## Search

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/search?q=&type=all\|people\|posts\|groups\|reels&sort=recent\|relevant&limit=&offset=` | yes | One query across people, posts, groups and reels; every section is filtered by that feature's own permissions. Totals are returned for the sections the request asked for. |

## Admin (role: admin)

| Method | Path | Description |
| --- | --- | --- |
| GET | `/admin/users?q=&status=` | Account list with search and status filter |
| POST | `/admin/users/{id}/suspend` | Suspend with reason and optional duration |
| POST | `/admin/users/{id}/ban` | Ban with reason |
| POST | `/admin/users/{id}/reinstate` | Return an account to active |
| GET | `/admin/stats` | Totals, active users, new users, verified, suspended, storage |
| GET | `/admin/audit-logs` | Audit trail, newest first |

## Rate limits

| Scope | Default |
| --- | --- |
| Login per IP | 10 / minute |
| Registration per IP | 20 / hour |
| Password reset per IP | 10 / hour |
| Uploads per user | 60 / hour |
| All API traffic per IP | 600 / minute |

Exceeding a limit returns `429` with `error.code = rate_limited` and `details.retry_after_seconds`.
