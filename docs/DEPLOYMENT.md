# Deploying Bsocial on a server

Two routes, one product: an **Ubuntu server** (the supported target) and **Windows**
(through WSL 2, which is the only supported way to run it there). Both end with the same
stack — PostgreSQL, the API and nginx in three containers — reachable on one port.

## What has actually been tested

Being precise here matters more than sounding confident, so this is the honest state:

| Thing | Verified? | How |
| --- | --- | --- |
| Both images build, the stack boots, the API reports ready, migrations run inside the container, the built client is served, and the end-to-end suite passes against the running stack | **Yes, on every push** | CI job `Docker images and Compose stack` |
| Running the API, the client and a real PostgreSQL without Docker | **Yes** | The development loop used while building every phase |
| A real Ubuntu VPS reached over the network, with a domain and TLS | **No** | Needs a first run on the actual host |
| Windows through WSL 2 | **No** | The steps mirror Linux, but nobody has run them on Windows yet |
| `scripts/backup.sh` and `scripts/restore.sh` | **No** | Written and reviewed; run them once on the host before trusting them |
| A host reboot bringing the stack back by itself | **No** | The services declare `restart: unless-stopped`, but no reboot has been run on a real host yet |

Anything below marked "check it" is a step whose result depends on your host, not on the code.

## What you need either way

- A machine with **2 GB of RAM or more** (PostgreSQL plus two containers), and a few GB of disk.
- **Docker Engine 24 or newer with the Compose v2 plugin.** The compose file uses the v2
  format (`name:` at the top level), so the old `docker-compose` binary will refuse it.
  Check with `docker compose version`.
- A way to generate a random string (`openssl rand -base64 48`, `python3 -c ...`, anything).
- Port **8080** free, or a different `WEB_PORT` in `.env`.

---

## Part 1 — Ubuntu server (22.04 or 24.04)

### 1. Install Docker

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin git
sudo usermod -aG docker "$USER"   # log out and back in for this to take effect
```

Check it: `docker run --rm hello-world` and `docker compose version` (must print v2).

### 2. Get the code

```bash
git clone https://github.com/burnmywallet/bsocial.git ~/bsocial
cd ~/bsocial
```

### 3. Create the environment file

```bash
cp .env.example .env
openssl rand -base64 48        # copy the output: this is your SECRET_KEY
nano .env
```

Set these, at minimum:

```dotenv
ENVIRONMENT=production          # turns off the interactive API docs and the dev helpers
DEBUG=false
SECRET_KEY=<the value you just generated>
POSTGRES_PASSWORD=<a long random password>
PUBLIC_BASE_URL=http://203.0.113.10:8080     # the address people will actually open
CORS_ORIGINS=http://203.0.113.10:8080
TRUSTED_HOSTS=203.0.113.10,localhost          # every host header the API may answer
WEB_BIND=0.0.0.0                              # publish the port; loopback is the default
```

Three things that catch people out:

- **`SECRET_KEY` is validated.** The API refuses an empty value, anything under 32
  characters, a documented placeholder, or a value with fewer than 16 distinct characters.
- **`DATABASE_URL` in `.env` is ignored under Compose.** The `api` service builds its own
  URL from `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB`. Those are the values
  that matter here.
- **`TRUSTED_HOSTS` must include the address or domain people use.** In production the
  API rejects a host header that is not on the list, which shows up as a 400 rather than a
  connection error.

### 4. Start it

```bash
docker compose up -d --build
docker compose ps                 # wait for `api` to show (healthy)
```

On the first start the `api` container runs `alembic upgrade head` before it starts
serving, so the schema is created automatically. `web` waits for the API's healthcheck, so
nginx never serves a half-migrated API.

### 5. Check that it works

```bash
curl -fsS http://localhost:8080/api/v1/health        # {"status":"ok",...}
curl -fsS http://localhost:8080/api/v1/health/ready   # {"status":"ready","database":"ok"}
```

Then open `http://<server-address>:8080/` in a browser and register the first account. That
account is an ordinary member like any other; the next step is what makes it the
administrator.

### 6. Create the administrator

Do this on every install. Without an administrator there is no dashboard at `/admin`, no
moderation, and no way to change platform settings.

**Option A — promote the account you just registered** (no password on the command line):

```bash
docker compose exec api python -m app.cli promote <username>
```

**Option B — create the administrator in one shot**, which is what a fresh install usually
wants:

```bash
docker compose exec api python -m scripts.seed \
  --admin-email you@example.com \
  --admin-password 'a-long-password-you-keep'
```

The username is `admin` unless you pass `--admin-username`. If an account with that email
already exists, the command grants it the administrator role and leaves its password alone;
the password you pass is only used when it creates the account.

**Check that it worked.** Both commands are safe to re-run: promoting an account that is
already an administrator prints that it is already one instead of failing, so a second run is
a quick way to confirm the state. Then:

1. Sign in as that account and open `http://<server-address>:8080/admin`. You should get the
   dashboard, not a forbidden page.
2. Open the dashboard's **Settings** tab. It should load and show the platform switches
   (registration and the two upload limits). That tab is administrator-only, so seeing it is
   the second half of the proof.
3. Re-run the promote command for that same account and expect "already an administrator".

If `/admin` answers 403, the account exists but is not an administrator: run option A again
with the exact username, and check you are signed in as that account rather than another one.

### 7. Running the server

Installing is done once. This is what you do whenever you want the server up, and it is the
same on the first day and on the hundredth. Every command runs in `~/bsocial`.

**Start it** (first time, and after any reboot where it did not come back by itself):

```bash
cd ~/bsocial
docker compose up -d
docker compose ps
```

`up -d` is safe to repeat: if the stack is already running it changes nothing. Add `--build`
only when the code changed (after `git pull`); plain `up -d` does not rebuild images.

**Does it come back by itself after a reboot?** All three services are declared with
`restart: unless-stopped`, so once the Docker daemon is up, Docker starts the database, the
API and nginx again without you. Two things decide whether that actually happens:

1. The Docker daemon starts at boot. The Ubuntu package enables it; confirm with
   `systemctl is-enabled docker` (expect `enabled`) and `systemctl is-active docker` (expect
   `active`). If it says `disabled`, run `sudo systemctl enable --now docker`.
2. Nobody stopped the stack on purpose. A stack you brought down with `docker compose down`
   or `stop` stays down after a reboot, which is exactly what `unless-stopped` means.

If you would rather have one systemd unit that brings the stack up (handy for monitoring to
watch, and for a single `systemctl restart bsocial`):

```bash
sudo tee /etc/systemd/system/bsocial.service >/dev/null <<'UNIT'
[Unit]
Description=Bsocial (docker compose)
Requires=docker.service
After=docker.service network-online.target
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/home/USERNAME/bsocial
ExecStart=/usr/bin/docker compose up -d
ExecStop=/usr/bin/docker compose down
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
UNIT
sudo sed -i "s|/home/USERNAME|$HOME|" /etc/systemd/system/bsocial.service
sudo systemctl daemon-reload
sudo systemctl enable --now bsocial.service
systemctl status bsocial.service --no-pager
```

The `sed` line fills your home directory in, so nothing needs editing by hand. This unit is
optional, and we have not run it on a host ourselves: the restart policy is what the stack
relies on.

**Check that it is really running.** From the server itself:

```bash
curl -fsS http://localhost:8080/api/v1/health
# {"status":"ok","service":"Bsocial","version":"0.x.y","environment":"production"}

curl -fsS http://localhost:8080/api/v1/health/ready
# {"status":"ready","database":"ok"}
```

The first is liveness: the API process answers. The second is readiness: it reached
PostgreSQL. `-f` makes curl exit non-zero on a 4xx or 5xx, so a quiet success means it really
answered. `docker compose ps` should show `db` and `api` as `healthy` and `web` as `Up`.

From another machine, use the address that is in `TRUSTED_HOSTS`:
`curl -fsS http://<server-address>:8080/api/v1/health`. A **400** there is the host list
rejecting the name, not the server being down.

**Stop and restart without losing data:**

```bash
docker compose restart     # restart the three containers, keep everything
```

```bash
docker compose stop        # stop them; the containers and data stay
docker compose start       # bring the same containers back
```

```bash
docker compose down        # remove the containers; the named volumes stay
docker compose up -d       # recreate them on top of the same data
```

`down` is safe: `db_data` and `media_data` are named volumes and survive it. Only
`docker compose down -v` deletes them, which is a fresh install with an empty database. A
restart never damages the schema: the `api` container runs `alembic upgrade head` on every
start, and on a database already at head that is a no-op.

**Logs, one command:**

```bash
docker compose logs --tail 200 api
```

Add `-f` to follow, or drop `--tail 200` for everything since the containers started. In
production the API logs JSON with an `x-request-id` on every line, so one failing request can
be traced end to end. `docker compose logs --tail 50 db` is where a database problem shows
up, and `docker compose logs --tail 50 web` is where nginx reports that it cannot reach the
API.

### 8. Put TLS in front before real users

Compose serves plain HTTP. Sign-in cookies and passwords must not cross the network
unencrypted, so terminate TLS at a proxy on the host (nginx, Caddy, Traefik) or at a
service in front of it, and then set:

```dotenv
PUBLIC_BASE_URL=https://your-domain
CORS_ORIGINS=https://your-domain
TRUSTED_HOSTS=your-domain,localhost
REFRESH_COOKIE_SECURE=true
HSTS_ENABLED=true
```

Restart with `docker compose up -d` after changing `.env`.

### 9. Updating to a new version

```bash
cd ~/bsocial
git pull
docker compose up -d --build      # migrations run on start
docker compose ps                 # confirm api is healthy again
```

Read the changelog first when a release touches migrations. A downgrade is not always a
clean undo: the sticker revision refuses to run while the database holds a post whose only
content is a sticker, and says so instead of deleting anything.

### 10. Backups and restore

```bash
scripts/backup.sh /var/backups/bsocial          # database dump + media archive
scripts/restore.sh /var/backups/bsocial/bsocial-<stamp>.sql \
                   /var/backups/bsocial/bsocial-media-<stamp>.tar.gz
```

Run a backup once and restore it into a scratch stack before you rely on it. Put the backup
on a timer (cron or a systemd timer) and keep copies off the machine.

### 11. When something is wrong

| Symptom | Usual cause | Fix |
| --- | --- | --- |
| The page shows **502 Bad Gateway** | The API container is not healthy yet, or its migrations failed | `docker compose logs api --tail 100`, then `docker compose exec api alembic current` |
| `docker compose up` fails immediately | `SECRET_KEY` is empty or too weak | Generate a new one and put it in `.env` |
| **400 Bad Request** on every call | `TRUSTED_HOSTS` does not include the address in the browser's address bar | Add it and restart |
| Sign-in works, then you are logged out on every request | `REFRESH_COOKIE_SECURE=true` while the site is served over plain HTTP | Serve HTTPS, or set it to `false` while testing |
| New sign-ups are refused | Registration is closed in the platform settings | An admin can reopen it from `/admin` |
| `Bind for 0.0.0.0:8080 failed` | Another process owns the port | Set `WEB_PORT=8081` in `.env` |
| The dashboard shows zero everywhere | No data yet, not a bug | Register accounts and post something |

---

## Part 2 — Windows

**Native Windows is not supported.** There is no PowerShell or CMD install path, and none
of the maintainers' testing has ever run on Windows directly. The supported way to run
Bsocial on Windows is **WSL 2 with Docker Desktop**, which gives you a Linux environment
where the Ubuntu steps above apply unchanged.

**This path has not been verified yet.** Everything below is the Linux procedure applied to
WSL 2; treat the first run as something to prove on your machine, not a tested recipe.

### 1. Prepare Windows

1. Install **Docker Desktop** and enable the WSL 2 backend: *Settings → General → Use the
   WSL 2 based engine*.
2. Install a WSL 2 distribution: in PowerShell (as administrator) run `wsl --install -d Ubuntu`,
   then reboot if it asks you to.
3. Open **Ubuntu** from the Start menu — that shell is where every remaining command runs.

### 2. Keep the code in the Linux filesystem

Clone into your WSL home (`~/bsocial`), **not** under `/mnt/c/...`. File watching and
permissions behave properly there, and Docker builds are much faster.

```bash
sudo apt-get update && sudo apt-get install -y git
git clone https://github.com/burnmywallet/bsocial.git ~/bsocial
cd ~/bsocial
```

Docker itself comes from Docker Desktop, which WSL 2 integrates with; you do not install
Docker Engine inside the distribution. Check that it is visible: `docker compose version`.

### 3. Continue with the Ubuntu steps

From step 3 (`cp .env.example .env`) through step 5 (the health checks), follow Part 1
exactly. The one Windows-specific note: the address you open in your Windows browser is still
`http://localhost:8080`, because Docker Desktop forwards published ports to Windows. For
`PUBLIC_BASE_URL`, `CORS_ORIGINS` and `TRUSTED_HOSTS`, `localhost` is the right value on a
single Windows machine.

### 4. Create the administrator

Just as necessary here as on a server: until an account is an administrator there is no
dashboard, no moderation, and no platform settings. Run this in the same Ubuntu (WSL) shell,
from `~/bsocial`.

**Option A — promote the account you registered:**

```bash
docker compose exec api python -m app.cli promote <username>
```

**Option B — create the administrator directly:**

```bash
docker compose exec api python -m scripts.seed \
  --admin-email you@example.com \
  --admin-password 'a-long-password-you-keep'
```

The username defaults to `admin` (`--admin-username` changes it). An email that already has
an account is promoted, and its existing password is left as it is.

**Check that it worked:** sign in and open `http://localhost:8080/admin`. The dashboard
should load and its **Settings** tab should show the platform switches. Re-running either
command is safe and prints that the account is already an administrator.

### 5. Running the server on Windows

The commands are the same ones as Part 1 step 7, with one Windows-only difference that
matters every single time: **Docker Desktop has to be running**. It is an application in your
Windows session, not a boot service, so after a Windows restart the stack comes back only
after Docker Desktop starts (enable *Settings → General → Start Docker Desktop when you sign
in* to make that automatic).

**Start it:** open **Ubuntu** from the Start menu, wait until `docker info` answers, then:

```bash
cd ~/bsocial
docker compose up -d
docker compose ps
```

**Check that it is running:**

```bash
curl -fsS http://localhost:8080/api/v1/health        # {"status":"ok",...}
curl -fsS http://localhost:8080/api/v1/health/ready   # {"status":"ready","database":"ok"}
```

**Stop and restart without losing data:** `docker compose restart` to restart in place,
`docker compose stop` / `start` to pause and resume, `docker compose down` to remove the
containers while the `db_data` and `media_data` volumes keep the database and the uploads.
`docker compose down -v` deletes them.

**Logs:** `docker compose logs --tail 200 api`, or `docker compose logs -f api` to follow.

Two Windows-specific caveats: closing the WSL window does not stop the containers (they run
while Docker Desktop runs), and quitting Docker Desktop does stop them, which looks like the
site going down for no reason.

### 6. What to watch for on Windows

- If `docker` is not found in the WSL shell, Docker Desktop is not running or the
  integration is off for that distribution (*Settings → Resources → WSL integration*).
- Line endings: if you edit files with a Windows editor, keep `.env` and the shell scripts
  as LF. `git config --global core.autocrlf input` inside WSL avoids the problem.
- The "server" caveat still applies: WSL 2 is a development machine. For real users, run
  the Ubuntu route on a Linux host.

---

## Runtime configuration

Configuration is split in two on purpose. Deployment secrets and anything the process reads
at startup live in `.env` and need a restart. The few switches that are day-to-day product
decisions live in the dashboard, are stored in the database, and apply on the next request.

### In `.env` — restart after a change

`docker compose up -d` after editing `.env`; the API container picks the values up when it
is recreated.

| Variable | What it does |
| --- | --- |
| `ENVIRONMENT` | `production` turns off the interactive API docs and the development helpers. |
| `DEBUG` | Leave `false` in production. |
| `SECRET_KEY` | Signs tokens and encrypts 2FA secrets. Validated at startup; never commit it. |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | Build the API's database URL under Compose. `DATABASE_URL` in `.env` is ignored there. |
| `PUBLIC_BASE_URL` | The address used in verification and password-reset links. Must be what people actually open. |
| `CORS_ORIGINS` | Browser origins allowed to call the API. |
| `TRUSTED_HOSTS` | Host headers the API answers. A mismatch is a 400, not a crash. |
| `WEB_BIND` / `WEB_PORT` | Where the web container publishes. Loopback by default. |
| `REFRESH_COOKIE_SECURE` | `true` once the site is behind HTTPS. |
| `HSTS_ENABLED` | `true` once HTTPS works; it tells browsers to refuse plain HTTP for the host. |
| `ACCESS_TOKEN_TTL_MINUTES` / `REFRESH_TOKEN_TTL_DAYS` | Session lifetimes. |
| `RATE_LIMIT_*` | Per-action and global limits on login, registration, uploads, reports and messages. |
| `MEDIA_ROOT` | Where uploads live inside the `api` container (a named volume in Compose). |
| `MEDIA_MAX_UPLOAD_MB` / `MEDIA_MAX_VIDEO_MB` | The deployment's ceiling for upload size. See the note below. |
| `EMAIL_BACKEND` and `SMTP_*` | Fallback mail transport: used when no SMTP host is set in the dashboard. |
| `LOG_JSON` / `LOG_LEVEL` | Structured logs with a request id on every line, and how chatty they are. |

`SECRET_KEY` is the value that stops the stack from starting when it is wrong: the API
refuses an empty value, anything under 32 characters, a published placeholder, or a value
with fewer than 16 distinct characters.

### In the dashboard — an administrator, no restart

Open `/admin` and use the **Settings** tab. These are read by the product itself, so a change
applies to the next request:

| Setting | Default | What it controls |
| --- | --- | --- |
| **Registration open** | on | Off means no new accounts can be created; existing accounts sign in normally. This is the switch to flip once the people you want are in. |
| **Image upload limit (MB)** | `MEDIA_MAX_UPLOAD_MB` | Largest image the upload endpoint accepts. Range 1-64. |
| **Video upload limit (MB)** | `MEDIA_MAX_VIDEO_MB` | Largest video the upload endpoint accepts. Range 1-512. |

The upload limits are a **ceiling, not an override**: the effective limit is the smaller of
the environment value and the dashboard value. An administrator can tighten a limit from the
dashboard without a redeploy, and cannot raise it past what the deployment allows. To go
above the deployment ceiling, raise `MEDIA_MAX_UPLOAD_MB` (or `MEDIA_MAX_VIDEO_MB`) in `.env`
first. Every change is recorded in the audit log with the administrator who made it.

### Mail — the dashboard, with the environment as the fallback

Open `/admin`, then the **Settings** tab, and fill **Email delivery**: SMTP host, port,
username, password, encryption (STARTTLS on 587, TLS/SSL on 465, or none for a relay on the
same host), and the sender name and address. This is where mail is set for a normal install;
nothing in `.env` has to change.

- The password is stored encrypted with `SECRET_KEY` and is never returned by any endpoint.
  The form says whether one is stored and starts empty; leaving it empty on save keeps the
  stored one, so you can change the host without retyping it.
- **Send test email** really sends one now and reports the transport's own words when it
  fails (connection refused, authentication rejected, certificate error). With no SMTP host
  set it says so instead of pretending.
- Every message the product sends (confirmation, password reset) reads this configuration at
  send time. There is no restart after a change.
- A field left empty falls back to the environment value (`SMTP_HOST`, `SMTP_PORT`,
  `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_STARTTLS`, `EMAIL_FROM`). A host set in the
  dashboard wins over `SMTP_HOST`, which is what lets one deployment override its own
  `.env`.
- With no SMTP host anywhere, mail is written to the log and to the `email_outbox` table,
  which is enough to finish a sign-up on a fresh install: read the link out of the log with
  `docker compose logs api | grep -i http`.

If the `SECRET_KEY` is changed later, the stored SMTP password can no longer be decrypted and
reads as not set; enter it again from the dashboard.

### Before real users: the change list

One edit to `.env`, one `docker compose up -d`. The left column is what a real install must
have; the right column is what goes wrong otherwise.

| Set this | Why |
| --- | --- |
| `ENVIRONMENT=production`, `DEBUG=false` | Otherwise the interactive API docs and the development helpers stay on. |
| A real `SECRET_KEY` (`openssl rand -base64 48`) | A weak or published secret lets anyone forge tokens; the common placeholders are refused outright. |
| A long `POSTGRES_PASSWORD` | The database is only on the Compose network, but this password is the last lock on the data. |
| `PUBLIC_BASE_URL`, `CORS_ORIGINS`, `TRUSTED_HOSTS` set to the real address or domain | A wrong host list is a 400 on every request; a wrong base URL sends people verification links they cannot use. |
| `WEB_BIND=0.0.0.0` only when something else must reach the port | It publishes the port to the network; keep it on loopback when a proxy on the same host is the only thing in front. |
| TLS in front, then `REFRESH_COOKIE_SECURE=true` | The refresh cookie is `HttpOnly` and `SameSite=Lax`; `Secure` is what keeps it off plain HTTP. |
| `HSTS_ENABLED=true`, **after** HTTPS works | It tells browsers to refuse HTTP for a year, subdomains included. Turn it on before TLS works and the host locks itself out. |
| An SMTP account in the dashboard, or `EMAIL_BACKEND=smtp` with the `SMTP_*` values | Otherwise verification and reset links exist only in the log, and nobody outside the server can finish signing up. |
| A backup on a timer, restored once into a scratch stack | A backup you have never restored is a hope, not a backup. |

The security headers need no configuration and cannot be switched off by a dashboard setting:
`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, a CSP that allows only the app's
own origin, a referrer policy, a permissions policy and cross-origin opener isolation are set
on every response.

## Useful commands

```bash
docker compose ps                                  # container state and health
docker compose logs -f api                         # follow the API log (JSON in production)
docker compose exec api alembic current            # which migration is applied
docker compose exec api alembic upgrade head       # apply migrations by hand
docker compose exec api python -m app.cli promote <username>
docker compose exec api python -m app.cli purge-stories
docker compose down                                # stop, keep data
docker compose down -v                             # stop and delete the database and media volumes
```
