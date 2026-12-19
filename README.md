# Eagle Contractors Fleet · Business Suite V9

Manage trips, staff, stock and payments in one workspace. Owners can review daily and monthly profit estimates while dispatchers, HR staff and accountants work with separate logins.

**[Download the Windows demo and office ZIP](https://github.com/srujan66619/Eagle-contractors-fleet-/raw/refs/heads/fleet-v9/downloads/Eagle-Suite-v9.zip)** · [Roman Telugu setup guide](START-HERE.txt) · [Web server ZIP](https://github.com/srujan66619/Eagle-contractors-fleet-/raw/refs/heads/fleet-v9/downloads/Eagle-Web-v9.zip) · [SHA-256 checksums](downloads/SHA256SUMS)

## Try the Windows demo

1. Install [Python 3.12 for Windows](https://www.python.org/downloads/windows/) and select **Add Python to PATH**.
2. Download **Eagle-Suite-v9.zip** above. If the download does not start, [open the file on GitHub](downloads/Eagle-Suite-v9.zip) and click **Download raw file**.
3. Right-click the ZIP, choose **Extract All**, then double-click **Try-Demo.cmd** in the extracted folder.
4. Create a practice username and password. The password stays hidden while you type. Keep the command window open.
5. Open [the demo on this computer](http://127.0.0.1:8770/) if the browser does not start automatically. Look for **PRACTICE ONLY**.

**First test** — Open **Owner report** on the day you first start the demo. The sample trip earns ₹10,000. Fuel costs ₹2,500 and rent costs ₹1,000. The sample rental income and parts issue offset each other. Estimated net starts at **₹6,500**. Approve the pending ₹500 toll in **Approvals**, then refresh the report. The estimate should fall to **₹6,000**.

> If you used GitHub’s **Code → Download ZIP**, extract that archive first. Inside `downloads`, extract `Eagle-Suite-v9.zip` to get the bundled Windows dependencies.

## Explore the four modules

Use **Ctrl K** or **⌘ K** to find a page. On a phone, tap the sidebar icon and choose **Find a page**. Owner report shows vehicle margins before overheads and daily net profit for the selected period.

| Module | What your team can do |
| --- | --- |
| Fleet | Schedule trips, assign vehicles and drivers, maintain party records, track renewals and share phone GPS during an active trip. |
| HRM | Create employee profiles, record attendance, manage leave policies, apply salary structures and download batch payslips. |
| Inventory Management | Receive purchases, issue parts to vehicles, track warehouse stock and review reorder alerts. |
| Simple Finance Operations | Record payments, approve expenses, post journals, compare account balances and export client margins. |

[![V9 workspace overview with sample data](downloads/suite91366.png)](downloads/suite91366.png)

[Mobile overview](downloads/suite9390.png) · [Owner report](downloads/owner9.png) · [Fleet](downloads/suite9fleet1366.png) · [Inventory](downloads/suite9inventory1366.png)

[HRM dashboard](downloads/suite9hrm1366.png) · [Payslips](downloads/suite9payslips1366.png) · [Finance dashboard](downloads/suite9finance1366.png)

## Choose where to keep business records

| Mode | Start here | Storage |
| --- | --- | --- |
| Practice | `Try-Demo.cmd` | Sample records on this PC |
| Office | `Start-Eagle.cmd` | Separate local database and login on this PC |
| Shared web | [Server launch checklist](LAUNCH.md) | One hosted database for phones and computers |

Office and web installations do **not** sync. Choose one for live records. Before upgrading an existing office installation, run `Backup-Eagle.cmd` and verify the backup. See the [office guide](READ-ME-FIRST.txt) for data locations and recovery instructions.

**Mobile access** requires a hosted HTTPS site. Drivers must grant location permission and keep the sharing page open. The route plot uses phone coordinates without road tiles or background tracking.

**Financial reports** use different timing. Owner estimates count completed fares and operating costs. Posted profit and loss uses journal entries. Stock purchases and net payroll payments assume Bank. Avoid entering those costs again as overheads. Reconcile opening balances, payroll, taxes and bank statements before relying on the figures.

## Deployment and administration

V9 is a pilot build. Shared access requires a server, DNS and HTTPS. The [deployment guide](LAUNCH.md) covers Docker Compose, Caddy, daily snapshots, restore checks and staff roles. Validate the deployment and backup recovery before entering live data.

For a separate client installation, review the [seller guide](SELLER.txt) and [client instructions](CLIENT.txt). Keep the seller package, credentials, database files and backups private.

<details>
<summary>Developer setup and tests on Linux</summary>

Use Python 3.12 from the repository root. These commands create a local Django installation with SQLite.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py test
python manage.py createsuperuser
python -m gunicorn --no-control-socket --bind 127.0.0.1:3000 eagle.wsgi
```

Open [localhost on port 3000](http://127.0.0.1:3000/). Keep development settings on loopback only.

Run `python manage.py checkbooks` against the intended database to check journal links, stock valuation and payment limits. This checks internal consistency. External statements still need separate reconciliation.

</details>
