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

Then open `http://<server-address>:8080/` in a browser, register the first account, and give
it the administrator role:

```bash
docker compose exec api python -m app.cli promote <username>
```

Or create the admin directly, which is what a fresh install usually wants:

```bash
docker compose exec api python -m scripts.seed \
  --admin-email you@example.com --admin-password 'a-long-password-you-keep'
```

The dashboard is then at `/admin`.

### 6. Put TLS in front before real users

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

### 7. Updating to a new version

```bash
cd ~/bsocial
git pull
docker compose up -d --build      # migrations run on start
docker compose ps                 # confirm api is healthy again
```

Read the changelog first when a release touches migrations. A downgrade is not always a
clean undo: the sticker revision refuses to run while the database holds a post whose only
content is a sticker, and says so instead of deleting anything.

### 8. Backups and restore

```bash
scripts/backup.sh /var/backups/bsocial          # database dump + media archive
scripts/restore.sh /var/backups/bsocial/bsocial-<stamp>.sql \
                   /var/backups/bsocial/bsocial-media-<stamp>.tar.gz
```

Run a backup once and restore it into a scratch stack before you rely on it. Put the backup
on a timer (cron or a systemd timer) and keep copies off the machine.

### 9. When something is wrong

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

From step 3 (`cp .env.example .env`) onward, follow Part 1 exactly. The one Windows-specific
note: the address you open in your Windows browser is still `http://localhost:8080`, because
Docker Desktop forwards published ports to Windows. For `PUBLIC_BASE_URL`, `CORS_ORIGINS`
and `TRUSTED_HOSTS`, `localhost` is the right value on a single Windows machine.

### 4. What to watch for on Windows

- If `docker` is not found in the WSL shell, Docker Desktop is not running or the
  integration is off for that distribution (*Settings → Resources → WSL integration*).
- Line endings: if you edit files with a Windows editor, keep `.env` and the shell scripts
  as LF. `git config --global core.autocrlf input` inside WSL avoids the problem.
- The "server" caveat still applies: WSL 2 is a development machine. For real users, run
  the Ubuntu route on a Linux host.

---

## Environment variables that matter in production

| Variable | Why |
| --- | --- |
| `SECRET_KEY` | Signs tokens. Required, validated, never committed. |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | Build the API's database URL under Compose. |
| `PUBLIC_BASE_URL` | Used in verification and reset links; must be the address people open. |
| `CORS_ORIGINS` | Browser origins allowed to call the API. |
| `TRUSTED_HOSTS` | Host headers the API answers; a mismatch is a 400, not a crash. |
| `WEB_BIND` / `WEB_PORT` | Where the web container publishes; loopback by default. |
| `REFRESH_COOKIE_SECURE` | `true` once the site is behind HTTPS. |
| `HSTS_ENABLED` | `true` once HTTPS works; it locks browsers to HTTPS for the host. |
| `EMAIL_BACKEND` | `console` writes to the log and the outbox; SMTP needs the `SMTP_*` values. |
| `MEDIA_ROOT` | Where uploads live inside the `api` container (a named volume in Compose). |
| `RATE_LIMIT_ENABLED` and the per-action limits | Protect login, registration, uploads, reports and messages. |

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
