# Eagle Contractors Fleet

Single-company pilot. Django 5.2, Python 3.12, SQLite and Gunicorn. No GPS feed or external sync. Amounts are INR. Dashboard refreshes every 30 seconds.

## Local setup

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
python manage.py test
python -m gunicorn --no-control-socket --bind 127.0.0.1:3000 eagle.wsgi
```

Use the development configuration on loopback only. Open port 3000 in the same machine's browser.

## Daily workflow

1. Administration → Users and Groups. Create separate non-staff accounts. Give dispatchers view, add and change for vehicles, drivers, trips and documents. Give operators view and add for expenses. Give reviewers view expense and review expense. Give billing users view, add and change for invoices. Keep superuser access private.
2. Enter registrations, drivers and licence dates. Maintain one current document per type and vehicle. Overview shows overdue and upcoming renewals.
3. Schedule trips, then edit status to On road and Completed. An active vehicle or driver cannot be dispatched twice.
4. Enter fuel, maintenance and other costs in Expenses. Manager approves or rejects them. Editing through Expenses resets review. Overview includes pending costs for this month.
5. Finance tracks invoice totals and cumulative receipts. Update received after each payment. Balance is calculated. This is not an accounting ledger. Search by client or date and export CSV. Use YYYY-MM-DD for dates.

## Hostinger VPS pilot

Use a dedicated Linux VPS with Docker Compose, Python 3.12 and pip. Confirm the fleet subdomain is unused. Add a DNS A record for fleet pointing to the VPS IPv4, leave the root and mail records unchanged. Allow inbound 80 and 443. Restrict SSH to trusted access. Copy the repository files to the server. Run from the project directory.

```sh
umask 077
test -e .env || printf 'SECRET_KEY=%s\n' "$(openssl rand -hex 48)" > .env
python3 -m pip download --only-binary=:all: -d wheelhouse -r requirements.txt
docker compose config -q
docker compose up -d --build
docker compose logs --tail 50
docker compose exec web python manage.py createsuperuser
curl -fsS https://fleet.eaglecontractors.in/login/ | grep 'Fleet sign in'
```

Caddy terminates HTTPS. Keep web private behind Caddy. Do not expose the application port directly. Verify login, permissions, static files and a test trip before entering real records. HSTS preload and includeSubDomains stay off pending domain review.

## Operations

Run this backup from the project directory daily and before upgrades. Copy backups to encrypted off-server storage and verify restoration on an isolated instance.

```sh
umask 077
docker compose exec -T web python -c 'import sqlite3; sqlite3.connect("/data/fleet.sqlite3").backup(sqlite3.connect("/data/backup.sqlite3"))'
docker compose cp web:/data/backup.sqlite3 "./fleet-$(date +%F-%H%M%S).sqlite3"
```

Keep the fleet volume and .env. Never use compose down -v on the deployed system. Before broader rollout add login throttling, monitoring, restore drills, audit history and concurrent load tests. Use PostgreSQL for heavier write loads.
