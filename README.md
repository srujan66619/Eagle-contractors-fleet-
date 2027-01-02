# Eagle Contractors Fleet · Business Suite V25.1

Manage trips, staff, stock and payments in one workspace. Owners can review daily and monthly profit estimates while dispatchers, HR staff and accountants work with separate logins.

**[Download the Windows demo and office ZIP](https://github.com/srujan66619/Eagle-contractors-fleet-/raw/refs/heads/main/downloads/Eagle-Suite-v25.1.zip)** · [Roman Telugu setup guide](START-HERE.txt) · [Web server ZIP](https://github.com/srujan66619/Eagle-contractors-fleet-/raw/refs/heads/main/downloads/Eagle-Web-v25.1.zip) · [SHA-256 checksums](downloads/SHA256SUMS)

## Option A · Windows office server

[Download the standalone Office PC ZIP](https://github.com/srujan66619/Eagle-contractors-fleet-/raw/refs/heads/main/downloads/Eagle-Office-PC-v25.1.zip) · [Roman Telugu instructions](office-pc/READ-FIRST.txt)

For a fresh installation extract the full package locally and run **Start-Office-Server.cmd**. Requires Python 3.12 and a dedicated, trusted Windows user. Use a small pilot on a 4 GB machine. The production origin listens only on 127.0.0.1:8787. Connect a local Cloudflare Tunnel to that port after the administrator account is ready. Never forward ports on the router. The origin trusts local processes to supply Cloudflare headers. Keep untrusted users off this PC. Keep the PC awake, restart the launcher after reboot and keep encrypted backups off-device. Confirm employee privacy and data processing terms before using the tunnel for live records.

After tunnel setup, run **Check-Connection.cmd** on the office PC. It checks the local sign-in page and font, then the same public HTTPS resources without sending credentials. Check the phone over mobile data after both tests pass. The hostname shown in the app still requires DNS, a certificate and a working tunnel.

## V25.1 · Loading feedback

A small animated truck and a status message appear when an action takes more than 180 ms. The message identifies the action, including sign-in, saving a draft, posting, uploading and loading reports. Location and camera buttons show activity while the device responds. The UI respects reduced motion and reduced transparency. The V24 Android app keeps its own top progress bar and loads the new feedback from the server.

## V25 · Office workflows

The **V24 Android pilot** loads the V25.1 workspace from the office HTTPS server. The native APK is unchanged. [Recording comparison and launch checks](AUDIT.md)

- **Fleet** · Live trips supports priority, stage, request ID, trip ID and date filters. Authorized dispatch, approval and quick-entry users can search passenger names and reference fields. Keep these searches private, including URL history and proxy logs. Driver records include optional unique IDs, creation times on new records and licence expiry filters.
- **HRM** · Mobile attendance → My day route shows your own shared positions for up to seven days. HR can filter attendance by day and employee. Missing records stay separate from absences. HR Setup can enable a shift policy by exact shift name. Review weekend, holiday and grace rules with your staff before enabling them. Policy flags are retained through checkout. Calendar suggestions use current policies and have no payroll effect.
- **Finance** · Manual entries → Save draft → General ledger → Post. Drafts stay out of the owner estimate and journal until posted. The Finance group can edit drafts. Only users with posting permission can post. Reverse a posted entry to correct it. Open an account in General ledger to see its opening, movements and closing. Trip finance reports support selected months, driver, vehicle, route, client, flow, print columns and CSV. Profit and loss has its own CSV.
- **Inventory** · Receive a purchase into a warehouse, issue to a vehicle, return unused parts against an issue and transfer between warehouses. Use the stock reports and journal to verify quantities and costs.

After starting the office server run **Verify-Backup.cmd** to check the newest snapshot on a disposable copy. It checks SQLite integrity, foreign keys, presence of an active administrator, migrations and internal accounting. Keep the server key and copies on separate encrypted storage. Practice a full recovery on another machine.

## Manual photo review in V24

1. In **HRM → Employees → Virtual ID**, save the employee’s ID photo. In **Mobile assignments** link the employee, login and site. Enable **Require selfie** if needed for that employee.
2. At check-in, the employee checks location, opens the camera and selects **Capture**. The camera creates a 240 × 180 JPEG. The server decodes it and saves a new copy with camera metadata removed.
3. Use **HRM → Attendance approvals → View all shifts** to see shifts outside the pending queue. Compare **Current ID photo** and **Check-in selfie** side by side. The ID is the current profile photo. A warning appears if it changed after check-in. The screen labels missing photos explicitly.
4. HR makes the comparison. There is no automatic face matching or liveness check. Looking at the photos leaves attendance and payroll unchanged. Eligible pending shifts still require a reviewer and reason.

The upgrade grants **Review mobile attendance selfies** to the existing **Eagle Mobile HR** group and its client equivalent. Check group membership before rollout. Remove that permission from staff who should not see selfies. Legacy **View private check-in photos** access also allows selfie viewing with mobile shift access. The ID photo requires employee viewing permission. Photos stay in the private office database and its backups.

For the Windows packages install **64-bit Python 3.12 for x64**. Offline wheels include the image decoder. Slower page loads show progress after 150 ms. The website respects the device’s reduced-motion setting.

## V24 · Android driver attendance

[Download Eagle Shift for Android 8+ (pilot APK)](https://github.com/srujan66619/Eagle-contractors-fleet-/raw/refs/heads/main/downloads/Eagle-Shift-v24.apk)

### Android workspace

Use **⋮ → Workspace** for the four modules allowed by your role. Use **Theme** to select a palette on this phone. **Enable app lock** asks Android to confirm the device credential when returning to the app. This uses the system lock and does not store a separate PIN. Sharing continues through an app lock. Use the notification to stop sharing.

The app supports document selection, file export and Android printing. Choose **Print / Save PDF** in the app menu for a printable page. For a batch payslip PDF choose records and use **Download PDF**. Confirm saved files before leaving the office. HR and finance documents can contain sensitive details.

- **Mobile attendance → Attendance history** filters your own shifts by date. Open shifts stay available for checkout even when viewing older dates.
- **Geofences & sites** shows the active assignment count to staff with mobile assignment access. Open **Assignments** for that site's list.
- **Vehicles** combines Active or Inactive with expiring, expired or missing documents. A vehicle with both expired and expiring records appears in both filters. The summary shows the most urgent status.
- **Manual entries** filters Revenue or Expense with Draft, Posted or Reversed. Save a draft before posting or post directly with posting permission. Review drafts in Orchestration.
- **Payment accounts** accepts an optional UPI ID on a UPI account. Only authorized administrators should configure it. Verify the beneficiary with your bank. Open a completed trip with an outstanding balance, select **Collect by UPI** and choose the receiving account. The QR is generated locally with qrcode-generator 1.4.4. Staff need receipt viewing and creation rights. The QR requests the current balance. Verify the bank credit before recording a receipt. No automatic bank settlement is assumed.

1. Deploy the V25.1 server with HTTPS. The suggested hostname is a placeholder. The Windows demo runs locally and cannot serve the Android app. Back up before migration. Existing open shifts retain their prior policy.
2. In HRM link an employee login to a site under Mobile assignments. A designation containing the word Driver requires GPS. For other employees enable **Require continuous duty GPS** as needed. Grant **Eagle Employee Locations** only to authorized route viewers and **Eagle Mobile HR** to reviewers.
3. Connect to your verified office hostname. Sign in, check location and check in. Accept automatic on-duty sharing once per account and office, allow precise location while using the app and enable notifications. The visible foreground service requests GPS roughly every 30 seconds including on a locked screen. Stop sharing revokes automatic sharing. Tap Shift GPS to opt in again. Checkout stops collection.
4. Check **Attendance approvals** and **Employee live locations**. An in-zone driver becomes Present with fresh GPS. GPS off or Stop changes status to Pending on sync. No updates for 150 seconds also means Pending. Views may need a refresh. The app reminds drivers every five minutes while GPS is off or unavailable if the service and notifications are running. Android controls device settings. With permissions denied use the app menu. Without an initial geotag no shift is created.
5. After GPS returns, Present can resume. At checkout, gaps over 150 seconds between samples, missing current GPS or uncertain site checks require HR review before hours post. A network outage can be reconciled by uploaded samples. Up to 2,880 points wait in RAM and are lost on stop or process death. Allow sync before checkout. Session expiry (eight hours by default), force stop or reboot can interrupt sharing. Reopen attendance and sign in again. The server accepts updates for up to 24 hours from check-in.
6. Route playback covers seven days. Older samples are pruned on first upload for a shift. Schedule daily `python manage.py prune_routes` even when nobody checks in. Backups and separate attendance records can retain data longer. Agree employee notice, retention, access and dispute procedures before use. GPS reports are device supplied and can be spoofed.

Before rollout test geotags, disabling GPS, notification actions, a locked screen, a network outage, logout and checkout on each phone model. This APK uses a pilot signing key. For distribution build with a private owner-controlled keystore (alias eagle), JDK 17+, zip, Android SDK platform 35 and Build Tools 35.0.0. Export ANDROID_HOME, KEYSTORE and KS_PASS privately and run `bash android/build.sh`. Changing signing keys requires uninstalling the pilot first.

## V20 leave credits and monthly hours

- Under **HRM → Leave credits**, select an employee and year to see the leave policy, approved credits, usage and balance. Assign **Eagle Leave Requests** and **Eagle Leave Approvals** to separate trusted HR accounts. Both groups can view staff and leave records. The requester and the beneficiary linked through Mobile assignments cannot decide their own requests.
- Comp Off accepts one day per work date. Extra Leave accepts positive whole days. Each type allows one pending or approved request per employee and work date. Evidence is optional. A reviewer must verify eligibility and explain the decision. Credits apply to the work date’s calendar year and the assigned policy. No automatic carryover.
- **HRM → Monthly hours** uses present and half-day timesheets, a target supplied by HR and monthly payroll basic plus allowance. A multiplier enables overtime estimates. Hours per credit day enables an alternative estimate. Approved leave does not adjust the target automatically. This report does not post financial transactions or issue leave credits.
- Run the previous office backup before upgrading. The new demo has separate practice data. [Review the comparison and limits](AUDIT.md).

## V19 virtual employee ID

[See the mobile ID card](downloads/employee-id19.png)

Open **HRM → Employees → Virtual ID**. HR staff with employee viewing and editing rights can save or remove a JPG or PNG portrait. The browser crops it to a square before saving. The card uses company branding and the current employee record. Initials appear when no photo is available.

Link each employee to a separate account and site under **Mobile assignments**. The employee can use **My profile & ID** or tap the card in **Mobile attendance**. Self-service access requires an active assignment and employee. Names do not grant access. Users with employee viewing permission can review staff cards, including inactive cards. A printed copy is a snapshot, not proof of current employment.

## V18 GPS attendance

[Mobile attendance, employee map and punch report screenshots](downloads/attendance18.jpg)

Assign **Eagle Geofences** to site administrators and **Eagle Mobile HR** to attendance reviewers. Set the site centre, radius, address and code under HRM → Geofences & sites. Link each employee to a separate login and site under Mobile assignments.

- Mobile attendance asks for a fresh location for both punches. A selfie can be required at arrival. An uncertain or outside punch, or a checkout with a missing GPS reason, needs separate review. HRM → Punch details filters mobile shifts by employee, date and status with CSV export.
- **Eagle Employee Locations** is a separate permission group. Employees without required GPS can choose Start sharing during an open shift. The page requests a fresh position every 30 seconds while visible. Stop sharing, checkout or rejection removes the latest point. If disconnected, the last point can display for up to 30 minutes and remain stored until cleanup by stop, checkout or rejection. Backups may retain it. Agree retention and consent before rollout.
- The map uses bundled Leaflet 1.9.4. Optional street tiles send visible map area and IP to OpenStreetMap. Review tile usage terms for business deployments. Without tiles coordinates and circles work offline from the local server. Phone GPS requires HTTPS. Browser data cannot prove physical presence. Browser sharing is foreground only.

## V17 server and accounting checks

Finance → Balance sheet → Match statement transactions compares CSV entries against posted journals, including duplicate counts and opening-to-closing differences. Combine all accounts for a single channel. The comparison leaves the books unchanged.

The web release includes deployment health checks, read-only application files, a pre-migration backup after stopping writes and a private HTTPS test. See [launch instructions](LAUNCH.md) for server requirements, HSTS options and accounting limits.

## V16 dispatch and collections

- Under Fleet, use **Party masters → Manage types** to add a category. Search, status and type filters also apply to the party CSV. Existing party types carry over on upgrade.
- Under **Pickup & drop locations**, save a landmark and choose Pickup, Drop or Both. Active locations appear as suggestions on New request and Quick entry. Free text remains available. Editing a master leaves historical trip text intact.
- The Masters group maintains both catalogs. Dispatch and Owner can read these suggestions. Party contact access still requires separate permission.
- In **Trip finance report**, choose **Balances by client**. Filter by dispatch date and client, then export the results to CSV. Match names consistently. Payments include unreversed receipts across all dates, including those awaiting posting.
- The browser reminder now checks which documents are due even if the number of alerts stays the same. Browser reminders require an open app. For closed browsers see the optional email instructions in LAUNCH.md.

## V15 regression fixes

An approval checks the exact draft the supervisor viewed. Reload Live trips if the draft changed. Request IDs stay searchable after assignment. Use the AC or Non AC filter to narrow the vehicle list. Select a service a second time to undo that selection. The live fare preview rounds half up to the nearest paisa.

When you open an expense or payment from a trip, its trip link is locked. The payment screen shows the outstanding amount and filters accounts by method. Open the standalone entry screen to start with a different trip.

[V25 verification and remaining checks](AUDIT.md) · [V15 regression checklist](V15-CHECKLIST.md)

## V16 business rules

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

## V16 entry forms

- Fleet → New trip includes pickup and drop references, patient details, purpose, notes and service charges. Demo prices are examples. A second click undoes a service selected in this form. Fare override replaces the entire estimate.
- Fleet → Trip additional services manages prices. Assign Eagle Services to staff managing this list. Changes do not reprice saved trips.
- Fleet → Maintenance and Vehicle expenses include odometer readings. Next service dates and readings are recorded separately. Expenses still require approval to post.
- HRM → Employees groups personal, office, emergency and previous employment fields. Only the last four characters of identifiers are supported. Documents and verification are text records.
- Finance → Manual entries includes a description. Chart of accounts includes category and description.
- Use synthetic data for testing. Back up before opening an existing office database with this version.

## Try the Windows demo

1. Install [Python 3.12 for Windows](https://www.python.org/downloads/windows/) and select **Add Python to PATH**.
2. Download **Eagle-Suite-v25.1.zip** above. If the download does not start, [open the file on GitHub](downloads/Eagle-Suite-v25.1.zip) and click **Download raw file**.
3. Right-click the ZIP, choose **Extract All**, then double-click **Try-Demo.cmd** in the extracted folder.
4. Create a practice username and password. The password stays hidden while you type. Keep the command window open.
5. Open [the demo on this computer](http://127.0.0.1:8776/) if the browser does not start automatically. Look for **PRACTICE ONLY**.

**First test** — Open **Owner report** on the day you first start the demo. The sample trip earns ₹10,000. Fuel costs ₹2,500 and rent costs ₹1,000. The sample rental income and parts issue offset each other. Estimated net starts at **₹6,500**. Approve the pending ₹500 toll in **Approvals**, then refresh the report. The estimate should fall to **₹6,000**.

> If you used GitHub’s **Code → Download ZIP**, extract that archive first. Inside `downloads`, extract `Eagle-Suite-v25.1.zip` to get the bundled Windows dependencies.

## Explore the four modules

Open **Appearance** (palette icon) to change display mode, text size and transparency on this device. Use the **Theme** menu in Eagle Shift to choose a colour, or choose it directly in a browser. Inter and its license ship with each server package. Install the V24 server to get the new workspace in the APK.

Use **Find a tool** on the module dashboard to filter long menus. Vehicle lists switch to labelled records on narrow screens. Trip activity counts records by dispatch date, including cancellations. Choose a day to inspect its trips. Practice mode includes zero-fare training trips.

Use **Ctrl K** or **⌘ K** to find a page. On a phone, tap the sidebar icon and choose **Find a page**. Owner report shows vehicle margins before overheads and daily net profit for the selected period.

| Module | What your team can do |
| --- | --- |
| Fleet | Schedule trips, assign vehicles and drivers, maintain party records, track renewals and share phone GPS during an active trip. |
| HRM | Create employee profiles, record attendance, manage leave policies, apply salary structures and download batch payslips. |
| Inventory Management | Receive purchases, issue parts to vehicles, track warehouse stock and review reorder alerts. |
| Simple Finance Operations | Record payments, approve expenses, post journals, compare account balances and export client margins. |

[![V23 overview with sample data](downloads/v23/home1366.png)](downloads/v23/home1366.png)

[Mobile overview](downloads/v23/home390.png) · [Dark mode](downloads/v23/dark390.png) · [Owner report](downloads/v23/owner390.png) · [Vehicle records](downloads/v23/vehicles390.png) · [Attendance](downloads/v23/mobileattendance390.png)

[Fleet](downloads/v23/fleet390.png) · [HRM](downloads/v23/hrm390.png) · [Inventory](downloads/v23/inventory390.png) · [Finance](downloads/v23/finance390.png)

## Choose where to keep business records

| Mode | Start here | Storage |
| --- | --- | --- |
| Practice | `Try-Demo.cmd` | Sample records on this PC |
| Office | `Start-Eagle.cmd` | Separate local database and login on this PC |
| Shared office PC | [Start-Office-Server.cmd](office-pc/READ-FIRST.txt) | One database on a Windows PC with a Cloudflare Tunnel |
| Shared web | [Server launch checklist](LAUNCH.md) | One hosted database for phones and computers |

Office and web installations do **not** sync. Choose one for live records. Before upgrading an existing office installation, run `Backup-Eagle.cmd` and verify the backup. See the [office guide](READ-ME-FIRST.txt) for data locations and recovery instructions.

**Mobile access** requires a reachable HTTPS server. Browser-based route sharing needs permission and an open sharing page. Eagle Shift uses Android’s foreground location service during duty, with permission and a visible notification.

**Financial reports** use different timing. Owner estimates count completed fares and operating costs. Posted profit and loss uses journal entries. Stock purchases and net payroll payments assume Bank. Avoid entering those costs again as overheads. Reconcile opening balances, payroll, taxes and bank statements before relying on the figures.

## Deployment and administration

V25.1 is a pilot build. Shared access requires a server, DNS and HTTPS. The [deployment guide](LAUNCH.md) covers Docker Compose, Caddy, daily snapshots, restore checks and staff roles. Validate the deployment and backup recovery before entering live data.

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
