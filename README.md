# Eagle Contractors Fleet

## Download audited pilot build

[Windows demo and office installer ZIP](https://github.com/srujan66619/Eagle-contractors-fleet-/raw/refs/heads/fleet-audit/downloads/Eagle-Suite-audit.zip) · [Web server ZIP](https://github.com/srujan66619/Eagle-contractors-fleet-/raw/refs/heads/fleet-audit/downloads/Eagle-Web-audit.zip) · [Checksums](downloads/SHA256SUMS)

Install Python 3.12 on Windows, extract the Windows ZIP and double-click **Try-Demo.cmd**. Create a practice login. The sample owner report starts at ₹6,500 estimated net. Approve the ₹500 toll and refresh the report to see ₹6,000. Use **Start-Eagle.cmd** for the separate office database.

[Installation and test instructions in Roman Telugu](START-HERE.txt)

For the GitHub **Code → Download ZIP** option, extract the outer archive and then extract the Windows ZIP inside **downloads**. The bundled dependencies are in the inner ZIP.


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

## Trip sheets, cashbook and attendance

- Trips → Add record. Select vehicle, driver and date. Enter the scheduled time, customer and any additional services. Edit status to On road and enter the starting odometer. At completion enter the end reading and waiting minutes. A manual distance takes priority over readings. The initial pricing rule is base + km × rate + waiting minutes × waiting rate. An explicit override replaces the entire charge. This rule is configurable per trip and has no automatic taxes or minimums.
- Open the trip card to edit status, print or save as PDF, or add expenses. Select the matching vehicle. Expenses can also be recorded without trips.
- Give cashiers view trip, view receipt and add receipt permissions. On completed trips record each verified collection with a unique receipt reference. Cash, Bank and UPI are manual labels. No bank or QR verification occurs. Receipt edits are disabled. See ledger corrections below.
- Cashbook requires view expense and view receipt. It totals receipts minus approved expenses by entry date. Pending expenses are separate. Invoice received amounts are independent and do not sync. This report assumes approved expenses are paid and is not a double-entry ledger.
- Attendance requires view and add attendance. Record driver attendance once per shift per day. Manual attendance collects no image or location. See site check-in below.
- Search and export by date range. The date is expiry for documents and drivers, due date for invoices and record date elsewhere.

## Reference coverage

Visual samples of NovaFLEET.mp4 showed HR attendance and geofences around 00:45–02:00, support around 02:05, fleet dispatch around 02:15–03:25, costs and completion around 03:25–03:55, payment and print around 04:00–04:35 and finance through 05:31. Dedicated Nova Manager workflows were not verified. Live vehicle tracking, automated payment verification, biometric device login and external support delivery are outside this office build. The deployed host and production data have not been changed.

## Office edition

See READ-ME-FIRST.txt in the Windows bundle. To rebuild the offline dependency directory from a source checkout use Python 3.12 and run
`python -m pip download --only-binary=:all: --require-hashes -r requirements-office.txt -d office-wheels`.
On Linux or macOS install these packages inside a virtual environment with
`python -m pip install --no-index --find-links=office-wheels --require-hashes -r requirements-office.txt`.
Run `python office.py` or `python office.py backup`. The default database lives under ~/EagleFleetData. Keep the same OS user for each launch. Set EAGLE_HOME to an absolute path to isolate a test instance.

## Office workflows

- Administration → Users. Create non-staff users, then choose groups. Eagle Dispatch manages operations and raises expenses. Eagle Accounts manages invoices, rates, receipts and posting. Eagle Supervisor reviews expenses and can reverse entries. Eagle Attendance records shifts. Groups are seeded on migration and existing group customizations are preserved. Grant only the permissions required for each employee.
- Mark vehicles and drivers Active when available. Schedule maintenance and change to In service to block dispatch. Complete the service to release the vehicle. Log its cost separately under Expenses. Rate cards copy prices into the trip, so future rate changes do not change saved fares.
- Ledger corrections. Verify draft receipts and approved paid expenses. Posting records both debit and credit. Empty expense accounts default to Cash. To correct an entry, post it if necessary, reverse with a reason, then record the correct replacement with a new reference. Reversals are dated today. Cashbook shows corrected source transactions on their original dates. Ledger shows movements by posting entry date. Invoice collections remain independent. Check all figures before relying on them for statutory accounts.
- Site check-in. The administrator creates a site with decimal coordinates and radius in metres. A staff member on site selects driver and shift with permission. Browser accuracy plus calculated distance must fit inside the circle. Device readings are unverified. The optional camera snapshot is stored locally in SQLite, including backups. Grant view_photo separately to authorized reviewers. Administrators can remove a snapshot from the active database using Remove photo. Previous backups may still contain it. Follow an agreed retention policy. No continuous tracking or face matching. Use manual attendance if permission is declined or accuracy is inadequate.
- Support tickets are internal. Search by subject or priority, update status and add a resolution before closing.
- Browser integration test for developers with Linux Chromium installed and Playwright available in the test Python environment. Run from the repository root with EAGLE_SCREENSHOTS set to a writable output directory and run python scripts/browser_check.py. This uses a test database, simulated location and a synthetic camera.

## Seller edition

See SELLER.txt for the client handoff and CLIENT.txt for local operation. Build from a clean, trusted checkout with verified wheels using
`python scripts/package.py office-wheels Fleet-Seller-v4.zip`.
The Office launcher recognizes client-base.zip and exposes Clients & plans only to superusers. Customer archives contain bundled source, dependencies and client.json. No seller database, passwords or business records are packaged. The generated ID selects a separate local database and backup folder. Keep clients on separate OS accounts or machines. The same operating system user can access all their local files. An offline install provides no tamper-resistant subscription enforcement. This is a separate installation per customer, with no shared online tenant service.

## Owner release

See START-HERE.txt for practice mode, user groups and the test scenario. The Owner report counts completed trip fares on completed_on or the trip date, deducts non-reversed approved vehicle costs on expense date and overheads on accounting date, and shows pending costs separately. Receipts are collections by receipt date. Outstanding is the current remaining balance on trips in the period. This management estimate excludes separate invoice revenue and any missing costs. It is not a statutory P&L. Existing Fleet performance groups by the original trip date.

For shared web access use the separate web deployment bundle on a private, managed host. It includes the wheels. Skip the pip download step when using that bundle. After DNS and TLS are ready, use Add to Home Screen from the same HTTPS URL. No private records are cached by the service worker. Office and web mode are separate installations. Do not run both as sources of live records.
