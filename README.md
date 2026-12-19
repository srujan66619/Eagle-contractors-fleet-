# Eagle Contractors Fleet · Business Suite V14

Manage trips, staff, stock and payments in one workspace. Owners can review daily and monthly profit estimates while dispatchers, HR staff and accountants work with separate logins.

**[Download the Windows demo and office ZIP](https://github.com/srujan66619/Eagle-contractors-fleet-/raw/refs/heads/main/downloads/Eagle-Suite-v14.zip)** · [Roman Telugu setup guide](START-HERE.txt) · [Web server ZIP](https://github.com/srujan66619/Eagle-contractors-fleet-/raw/refs/heads/main/downloads/Eagle-Web-v14.zip) · [SHA-256 checksums](downloads/SHA256SUMS)

## V14 business rules

- Dispatch creates a draft. A different supervisor approves the request. Dispatch can then assign a driver and vehicle. Approved route, client and schedule are locked during assignment. The Owner role has Quick entry. Self-approval is available only to the practice administrator. Keep staff roles separate.
- Expired insurance, permit, fitness and PUC show warnings at dispatch. Inactive vehicles, vehicles in service and ineligible drivers are blocked. Warnings do not establish legal roadworthiness.
- Inventory → Stock movements supports purchase, issue, return and transfer. A return restores the original issue cost proportionally, including rounding on split returns. Transfers move weighted cost between warehouse SKUs with matching names and units. Use distinct part names and a unique SKU per location. A transfer creates no income, expense or bank transaction.
- HRM → Mobile assignments links a user to an employee and site. Users open Mobile attendance to check in and out. Site radius includes GPS accuracy. Outside or uncertain attempts require review by another person in Attendance approvals. Assign Eagle Mobile HR to reviewers. Selfies are optional per assignment, stored in backups, and require separate photo permission to view. Obtain consent. Browser location and photos are user-supplied evidence without identity or anti-spoof verification.
- Approved, checked-out shifts produce actual elapsed hours on the start date. One shift per employee per day. Shifts longer than 24 hours need rejection and manual correction. No automatic payroll deductions. Day routes shows up to 500 saved points per trip to authorised tracking personnel.
- For optional closed-app email, see LAUNCH.md. No external delivery is enabled by default.

## Live trips

Fleet → Live trips → Add live trip saves a request before vehicle allocation. Approve it, assign a driver and vehicle, then open the trip to start and complete the run. Quick entry still permits direct recording. Use the driver dashboard for driver history. The board refreshes every minute while idle. Direct trip creation is restricted to owners and administrators.

Finance → Payment accounts sets up named receipt destinations by method. Record a payment on a completed trip, optionally attach PDF/JPG/PNG proof up to 5 MB, then print the receipt. Payment proofs are in the private database. Only users allowed to view receipts can retrieve them. The ledger still aggregates by payment method. Use Finance → Orchestration to filter drafts and posted entries. Review drafts before posting. Trial balance uses posted activity. Trip finance report shows completed fares and collections by dispatch date.

HRM → Organization provides reusable positions, grades, locations, cost centers, document names and shifts on employee forms. Attendance policy entries are reference records. Assign Eagle Organization and Eagle Payment Setup separately to the staff managing these catalogs.

## Vehicle paperwork and expiry reminders

Open **Fleet → Vehicles → Add vehicle**. Enter the registration and model. Expand Insurance, Registration (RC), Permit, Fitness, Pollution (PUC) or Tax. Supply an expiry for every entry you fill. A scan is optional. Upload PDF, JPG or PNG up to 5 MB each. Uploads stay in the office database and its backups. Restrict document viewing and access to backups accordingly. File type checks do not scan for malware.

The bell shows expired documents and those due within 30 days, using Indian dates. Choose **Review → Renew / upload**. Previous files remain downloadable with their original expiry. Status covers recorded dates only. It does not certify legal compliance or detect every missing document.

Browser reminders require permission and HTTPS or localhost. They check every minute while the app is running and notify once daily or when counts change. They do not run when the app is closed. Use **Fleet → Expiry alerts** if notifications are unavailable. No email or SMS service is required.

## V14 entry forms

- Fleet → New trip includes pickup and drop references, patient details, purpose, notes and service charges. Demo prices are examples. Each service click adds one charge. Fare override replaces the entire estimate.
- Fleet → Trip additional services manages prices. Assign Eagle Services to staff managing this list. Changes do not reprice saved trips.
- Fleet → Maintenance and Vehicle expenses include odometer readings. Next service dates and readings are recorded separately. Expenses still require approval to post.
- HRM → Employees groups personal, office, emergency and previous employment fields. Only the last four characters of identifiers are supported. Documents and verification are text records.
- Finance → Manual entries includes a description. Chart of accounts includes category and description.
- Use synthetic data for testing. Back up before opening an existing office database with this version.

## Try the Windows demo

1. Install [Python 3.12 for Windows](https://www.python.org/downloads/windows/) and select **Add Python to PATH**.
2. Download **Eagle-Suite-v14.zip** above. If the download does not start, [open the file on GitHub](downloads/Eagle-Suite-v14.zip) and click **Download raw file**.
3. Right-click the ZIP, choose **Extract All**, then double-click **Try-Demo.cmd** in the extracted folder.
4. Create a practice username and password. The password stays hidden while you type. Keep the command window open.
5. Open [the demo on this computer](http://127.0.0.1:8775/) if the browser does not start automatically. Look for **PRACTICE ONLY**.

**First test** — Open **Owner report** on the day you first start the demo. The sample trip earns ₹10,000. Fuel costs ₹2,500 and rent costs ₹1,000. The sample rental income and parts issue offset each other. Estimated net starts at **₹6,500**. Approve the pending ₹500 toll in **Approvals**, then refresh the report. The estimate should fall to **₹6,000**.

> If you used GitHub’s **Code → Download ZIP**, extract that archive first. Inside `downloads`, extract `Eagle-Suite-v14.zip` to get the bundled Windows dependencies.

## Explore the four modules

V14 uses frosted glass panels. Select the half-circle in the top bar for a solid background. Trip activity counts records by dispatch date, including cancellations. Choose a day to inspect its trips. Practice mode includes zero-fare training trips.

Use **Ctrl K** or **⌘ K** to find a page. On a phone, tap the sidebar icon and choose **Find a page**. Owner report shows vehicle margins before overheads and daily net profit for the selected period.

| Module | What your team can do |
| --- | --- |
| Fleet | Schedule trips, assign vehicles and drivers, maintain party records, track renewals and share phone GPS during an active trip. |
| HRM | Create employee profiles, record attendance, manage leave policies, apply salary structures and download batch payslips. |
| Inventory Management | Receive purchases, issue parts to vehicles, track warehouse stock and review reorder alerts. |
| Simple Finance Operations | Record payments, approve expenses, post journals, compare account balances and export client margins. |

[![V14 workspace overview with sample data](downloads/suite101366.png)](downloads/suite101366.png)

[Mobile overview](downloads/suite10390.png) · [Owner report](downloads/owner10.png) · [Fleet](downloads/suite10fleet1366.png) · [Inventory](downloads/suite10inventory1366.png)

[HRM dashboard](downloads/suite10hrm1366.png) · [Payslips](downloads/suite10payslips1366.png) · [Finance dashboard](downloads/suite10finance1366.png)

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

V14 is a pilot build. Shared access requires a server, DNS and HTTPS. The [deployment guide](LAUNCH.md) covers Docker Compose, Caddy, daily snapshots, restore checks and staff roles. Validate the deployment and backup recovery before entering live data.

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
