# Running Bsocial on an Ubuntu laptop

This is the local, single-machine setup. It is meant for one person (or a small
trusted group on the same network), not for the public internet.

## Start it with one command

After pulling the repository:

```bash
./run-first.sh
```

It asks for the address and port, checks whether that port is already taken (and moves
to a free one if it is), writes `.env` with a matching `PUBLIC_BASE_URL` and
`CORS_ORIGINS`, generates a `SECRET_KEY` locally, and starts the stack. It backs up an
existing `.env` first and keeps the settings you already have unless you pass `--force`.
`./run-first.sh --check` shows what it would do and changes nothing.

The rest of this page is the same setup by hand.

## Start it

```bash
git clone https://github.com/burnmywallet/bsocial.git
cd bsocial
cp .env.example .env
```

Set a real secret in `.env` before the first start. The app refuses to boot with a
placeholder:

```bash
python3 -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(48))" >> .env
```

```bash
docker compose up -d --build
docker compose ps            # wait until api and db are "healthy"
```

Open <http://localhost:8080>. The first account you register is a normal user; to
make it an administrator:

```bash
docker compose exec api python -m app.cli promote <username>
```

## Who can reach it

By default the web container publishes its port on **127.0.0.1 only**, so Bsocial is
reachable from this machine and from nowhere else. Nothing else on the network can
open it, and nothing is exposed just because you started the stack.

To let other devices on your network use it, say so explicitly in `.env`:

```bash
sed -i "s|^WEB_BIND=.*|WEB_BIND=0.0.0.0|" .env   # whole LAN, or WEB_BIND=192.168.1.50
docker compose up -d
```

An explicit `WEB_BIND` is used exactly as written; it is never rewritten. Setting
`WEB_BIND` also means you should set `TRUSTED_HOSTS` to the address you will use, or
the API answers `400 Invalid host header` in production mode.

**Plain HTTP and the console email backend are for testing, not for real people.**
On HTTP, passwords, session cookies and every message travel unencrypted across the
network, and `EMAIL_BACKEND=console` means verification and reset links are printed in
the container log instead of being delivered. Do not let anyone but you sign in with a
password they care about until the stack is behind HTTPS (a reverse proxy such as Caddy
or nginx with a certificate) and SMTP is configured with `EMAIL_BACKEND=smtp`.

### If port 8080 is already taken

`docker compose up` fails with `bind: address already in use` (or `port is already
allocated`) when something else on the machine owns 8080. Nothing is lost: the
containers are not started, and the volumes are untouched. Move the port instead of
stopping the other program:

```bash
WEB_BIND=127.0.0.1 WEB_PORT=8081 docker compose up -d
```

Then open <http://127.0.0.1:8081>. To keep it, write both values into `.env`, because a
one-off `WEB_PORT` on the command line only applies to that command:

```bash
sed -i "s|^WEB_PORT=.*|WEB_PORT=8081|" .env
sed -i "s|^PUBLIC_BASE_URL=.*|PUBLIC_BASE_URL=http://localhost:8081|" .env
sed -i "s|^CORS_ORIGINS=.*|CORS_ORIGINS=http://localhost:8081|" .env
docker compose up -d
```

The origin has to move with the port. `PUBLIC_BASE_URL` is what verification and
password-reset links are built from, so leaving it on 8080 while the site runs on 8081
sends people to a dead port. `CORS_ORIGINS` should name the address you actually open.
The API never guesses either of them from `WEB_PORT`.

## Updating an existing checkout without losing data

The database and the uploads live in the named volumes `db_data` and `media_data`.
Recreating the containers does not touch them; `docker compose down -v` does, so do
not use `-v` unless you mean to wipe everything.

```bash
cd bsocial
docker compose exec db pg_dump -U bsocial bsocial > backup-$(date +%F-%H%M).sql   # 1. back up first
git pull --ff-only                    # 2. update the code
docker compose build api web          # 3. rebuild the images
docker compose up -d                  # 4. recreate api and web, keep db and volumes
docker compose ps                     # 5. both api and db should be "healthy"
docker compose logs --tail=100 api    # 6. migrations run on start; check for errors
```

If `.env` still holds the placeholder `SECRET_KEY`, the API will refuse to start
after this update: set a real one with
`python3 -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(48))"`.
Changing `SECRET_KEY` signs everyone out (sessions and refresh tokens are invalidated)
but leaves all data in place.

### Checking that it works

```bash
curl -s http://localhost:8080/api/v1/health          # {"status":"ok", ...}
curl -s http://localhost:8080/api/v1/health/ready    # {"status":"ready","database":"ok"}
curl -sI http://localhost:8080/ | head -1            # HTTP/1.1 200 OK for the app shell
```

Then in the browser: sign in, post something with an image, open `/messages` and send
a message to a second account. The thread header should read "Live" once the
websocket connects.

## When the page shows 502 Bad Gateway

`bind: address already in use` is a different failure: it happens before anything
starts, and the fix is a free port (see "If port 8080 is already taken"), not the API.

502 means nginx is up and the API behind it is not answering. Work through this in
order:

```bash
docker compose ps                       # is api "healthy"? is db "healthy"?
docker compose logs --tail=200 api      # migrations, SECRET_KEY, database errors
docker compose logs --tail=50 web       # nginx errors, upstream address
```

The three causes we have actually seen or designed against:

1. **The API never finished starting.** `alembic upgrade head` runs on container
   start; a wrong `DATABASE_URL` or a database that is not ready leaves the API
   down. The compose file now has an `api` healthcheck and `web` waits for it, so a
   fresh `docker compose up -d` should not race. Check the api logs first.
2. **A stale upstream address.** nginx resolves `api` when it starts. If the api
   container is recreated it gets a new address and nginx keeps the old one until
   it is reloaded. `frontend/nginx.conf` now resolves through Docker's DNS on each
   request, so this should self-heal within ten seconds; `docker compose restart web`
   is the immediate workaround on an older checkout.
3. **The container is up but the app is crashing per request.** That is in the api
   logs as a traceback, not in nginx.

If the logs do not show it, this pair usually does:

```bash
curl -i http://localhost:8080/api/v1/health
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready').read())"
```

## Things this setup deliberately does not do

- No TLS. Traffic is plain HTTP, which is fine for testing on this machine and not
  fine for real accounts; see "Who can reach it" above.
- The published port is loopback-only unless `WEB_BIND` is set.
- Email goes to the container log (`EMAIL_BACKEND=console`). Verification and reset
  links are printed, not delivered. Set `EMAIL_BACKEND=smtp` and the SMTP settings
  to send them for real.
- Media is stored in the `media_data` volume. Back it up with the database.
- One API process, so the websocket fan-out is in-process. That is correct for a
  laptop and would need Redis pub/sub for more than one API replica.

## Backup and restore

```bash
docker compose exec db pg_dump -U bsocial bsocial > bsocial-$(date +%F).sql
docker run --rm -v bsocial_media_data:/data -v "$PWD":/backup alpine \
  tar czf /backup/media-$(date +%F).tar.gz -C /data .
```

Restore into a fresh stack: `docker compose down`, `docker compose up -d db`, then
`docker compose exec -T db psql -U bsocial bsocial < bsocial-YYYY-MM-DD.sql`, restore
the media archive into the volume, and `docker compose up -d`.
