# What we borrow from HumHub

Notes from reading HumHub's public developer documentation (docs.humhub.org, AGPLv3
project). **Concepts only** — no code, templates, migrations or assets are copied, and
HumHub is not a dependency. AGPLv3 would reach our code if we copied it, so we don't;
what follows is architecture we can implement ourselves in Python/TypeScript.

Sources read: `docs/develop/module-development.md`, `docs/develop/concept-permissions.md`,
`docs/develop/concept-content.md`, `docs/develop/concept-stream.md`,
`docs/develop/concept-notifications.md`, `docs/develop/concept-search.md`.

## 1. Spaces (content containers)

**The idea.** HumHub does not attach content straight to users. Every content record
belongs to a *ContentContainer* — in their core, either a **User** or a **Space** — and
the container is what carries visibility and membership. Content without a container is
global. A space has its own members, admins and permission set.

**For Bsocial.** This is the single most useful idea for phases 2–4, because Groups and
Pages both need exactly this and our posts need somewhere to live. Rather than adding
`group_id` and `page_id` columns to `posts`, we introduce one `content_containers` table
(`kind` = user | group | page, `owner_id`, visibility, membership rules) and point posts,
media and comments at a container id. A personal post gets the author's user container; a
group post gets the group container; a page post gets the page container. One visibility
resolver, one membership check, one stream query.

**When.** Phase 2, before the first post table exists. Retrofitting this later would mean
touching every content query we write.

## 2. Modules

**The idea.** A HumHub feature ships as a self-contained module with its own controllers,
models, migrations, permissions, settings, translations and assets, registered into the
application rather than patched into core. Their guide states a basic module needs only a
handful of files and that containers, streams, notifications and permissions are opt-in.

**For Bsocial.** We already have a modular backend (`app/api`, `app/services`,
`app/models`), but modules as a *product* boundary is different: Stories, Reels,
Messenger, Groups and Pages should each be a package (`app/modules/stories/…`) that
registers its own router, models, migrations and permissions, and can be disabled. In the
frontend the equivalent is a feature folder with its own routes, already the pattern we
use.

**When.** Phase 3 for the first two modules (Stories, Messenger). Do not over-engineer
now: the rule is "a module may import core, core never imports a module".

## 3. Permissions (the important one)

**The idea.** HumHub separates two levels: **GroupPermission** (network-wide capabilities
such as "manage users") and **ContentContainerPermission** (per space/user container, e.g.
"who may write in this space", including guest access). Checks run through a permission
manager, never in the view.

**For Bsocial.** Our current RBAC is role-based (`user`/`moderator`/`admin`) plus
resource ownership checks. That covers phase 1, but it cannot express "moderators of
group X may delete posts in group X" or "this page's editors may publish". Adopt the same
two-level split:

- **Global capabilities** — a table of named capabilities mapped to roles
  (`users.manage`, `content.moderate`, `platform.settings`), checked by one dependency.
- **Container permissions** — `(container_id, role, capability)` rows, where the roles are
  container-scoped (`owner`, `admin`, `moderator`, `member`, `guest`). Every content
  action resolves to `(viewer, container, capability)`.

Deny by default: if the viewer's relation to the container is unclear, the answer is no.
Our `public_user` function is the phase-1 version of that idea; the container permission
resolver replaces it for content.

**When.** Phase 2 for the resolver and the group roles; phase 4 for full parity (guests,
per-module permissions).

## 4. Content + Activity stream

**The idea.** A generic `Content` record holds what every content type shares — visibility,
originator, timestamps, container — while the specific type (post, poll, wiki page) is a
subclass. Streams then load batches of content entries with filters and ordering, and a
`stream_channel` decides whether an entry shows up in wall streams, activity streams, or
neither.

**For Bsocial.** Our schema plan already separates `posts` from `post_media`, `reactions`,
`comments`. What we take from HumHub is the **shared content envelope**: one table holding
`id`, `container_id`, `author_id`, `visibility`, `created_at`, `deleted_at`, and type-specific
tables referencing it. That gives one place for visibility filtering (so a private post can
never leak through a join), one place for "hide/report", and one cursor for every feed.
Streams become queries over that envelope with a `channel` column (`feed`, `profile`,
`activity`), keyset-paginated by `(created_at, id)`.

**When.** Phase 2 with the feed; the `channel` distinction (activity vs wall) can wait
until phase 4 if it complicates the first feed.

## 5. Profile fields

**The idea.** HumHub's profile fields are defined as data (field type, category, visibility,
required flag) rather than as columns, so an administrator can add a field without a
migration.

**For Bsocial.** Our `profiles` table is fixed columns today, which is right for the
fields the product actually promises (name, bio, location, website, birthday). If we later
want per-community custom fields, the clean route is a `profile_field_definitions` table
plus a `profile_field_values` table with typed storage and per-field visibility — the same
idea, our own implementation.

**When.** Deferred. Not before phase 4, and only if there is a real request. **Note:** I
could not reach HumHub's profile-field page from the docs index (404 on the paths I
tried), so this entry is the concept as I understand it, not a verified reading of their
implementation.

## 6. Notifications and search

**The idea (notifications).** HumHub writes one notification row per recipient, and a
separate **channel/delivery layer** decides *when* and *how* it goes out (web list now,
email or push batched or suppressed if already seen). Notifications are addressed to
specific users; *activities* are container-bound and addressed to nobody in particular.

**For Bsocial.** Keep those two apart from day one: `notifications` (recipient, actor,
type, target) for "someone commented on your post", and `activities` (container, actor,
type, target) for the space/group timeline. Add a `notification_channels` preference per
user (in-app, email) and a delivery worker that batches — instead of sending mail inline
from the request that created the event.

**The idea (search).** Content becomes searchable by exposing a set of searchable
attributes; an indexer handles the rest, and the content type provides the result
rendering.

**For Bsocial.** Phase 4 global search should index through one `search_documents` table
(or PostgreSQL full-text columns) fed by each content type's declared searchable fields,
so adding a module does not require touching the search endpoint.

**When.** Notifications in phase 3 (they are needed by Messenger and Stories anyway);
search in phase 4.

## What we explicitly do not take

- No PHP/Yii code, no HumHub templates, no migrations, no assets, no translations.
- No HumHub dependency, no AGPLv3 code in the repository.
- No "space" naming in our product vocabulary unless the owner asks for it; our public
  concept stays Groups/Pages, with containers as the internal mechanism.
