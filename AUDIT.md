# V25.1 loading feedback

[View the 390 px animation sample](downloads/Eagle-loading-v25.1.gif) · [Office setup](office-pc/READ-FIRST.txt)

The GIF shows the finance transition on a synthetic dashboard. Its 2.1 second loop illustrates the animation and does not measure the network. Feedback is delayed by 180 ms and rendered outside the page layout. The Android WebView retains its native top bar. File downloads and CSV exports skip the page indicator. Escape clears feedback without cancelling a request. Check the saved record before retrying a submission.

## Verified V25.1 package

[Source](https://github.com/srujan66619/Eagle-contractors-fleet-/commit/4a2ede5) · [Download bundle commit](https://github.com/srujan66619/Eagle-contractors-fleet-/commit/7bed668)

| Check | Result and scope |
| --- | --- |
| [Windows launchers](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/53238855135) and [office server](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/53238855072) | Passed on Windows runners. The office check includes two sessions posting the same draft and verifies a temporary restore. The public HTTPS response in that test is simulated. |
| [Android regression](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/53238862905) | Passed in the emulator using the unchanged V24 APK and test fixtures. The updated web content runs on the V25.1 server. Test real GPS, notifications and camera separately. |
| [Browser checks](scripts/browser_check.py) | Six tests passed. Checked 104 routes at 390 and 1366 px. Exercised slow navigation, normal and reduced motion, simulated WebView behavior, file selection, draft submission, CSV bypass, Escape, offline transitions, GPS denial and camera cancellation. The overview measured zero layout shift in this run. Frame intervals sometimes exceeded 50 ms under load. |
| [Extracted Windows archive](scripts/release_check.py) | Passed 92 Django tests and both launch modes. The first run exceeded the 20-second test timeout during database migration. The rerun allowed up to 120 seconds for that first prompt and passed employee ID, PDF, document, reminder, dispatch, payment, return and transfer checks. The application timeout was unchanged. |
| [Isolated web package](scripts/production_check.sh) | Login, redirects, assets and internal accounting passed. Restored all 24 sample trips. Host-only HSTS still produces W005 and W021. The local TLS test described below ran on V25. |

All three ZIPs and the sample GIF matched the files published to GitHub. The pilot and launch limits below still apply.

# V25 recording comparison and launch decision

[Source](https://github.com/srujan66619/Eagle-contractors-fleet-/commit/dd9dfd3) · [Windows and web downloads](https://github.com/srujan66619/Eagle-contractors-fleet-/commit/e5aa202) · [Setup guide](office-pc/READ-FIRST.txt)

**Use sample data for the pilot. Production approval remains open.** The comparison uses sampled frames from both supplied recordings. Times are approximate. The videos show examples of operator actions. They cannot establish every validation, tenant setting or accounting rule. No recordings, customer screenshots, employee photos or credentials are included here.

## Reference coverage

| Recording and task | Available in Eagle | Limits and checks before use |
| --- | --- | --- |
| Mobile 00:05–00:40 · Login and workspace | HTTPS office login and optional Android device lock. Roles control access to the four modules. | No vendor registration, subscription checkout or dedicated app PIN. Native build V24 uses a pilot signing key. |
| Mobile 00:45–01:25 · Employee attendance and day route | HRM → Mobile attendance → My day route. Linked employees can replay their own shared samples by day, inspect gaps and enable 30-second refresh while visible. Separate supervisor permissions. | Last seven days of available samples. No replay for missing positions. Check actual phones for GPS accuracy, battery restrictions, notification settings and camera. |
| Mobile 01:25–02:05 and desktop around 06:35–07:20 · HR oversight | Site assignments, geofence radius, live locations, route viewer, date and employee filters, mobile punch details, HR selfie comparison, attendance exceptions and activity log. | Present includes live accepted shifts. Stale GPS and policy exceptions require review. No record is distinct from absent. ID photos and selfies are compared manually as requested. |
| Desktop around 05:02 · Attendance policy | HR Setup → Attendance policies. Match shift names, define hours, grace in/out, weekly off days and holiday handling. New check-ins store the earliest allowed checkout and any review flags. | Enable explicitly. Past no-punch and missing checkout suggestions use current policies. HR must resolve discrepancies. The system does not infer salary deductions or leave credits from missing GPS. Verify overnight and month-end cases. |
| Mobile 02:05–02:45 · Support, drivers and vehicles | Tickets, driver ID, eligibility, licence filters, document uploads, expiry dashboard, reminders and trip warnings. | Older drivers have no inferred creation date. Email delivery needs a configured sending service. Expired vehicle documents warn during assignment per office policy. |
| Mobile 02:45–04:45 · Dispatch to receipt | Live trips supports authorized patient and reference search, emergency filtering, stage counts and paging. Dispatcher draft, second-person approval, assignment, owner quick entry, trip charges, expenses, receipt proof, UPI QR, print, reopen and close. | Match fares against office contracts. Confirm bank credit independently. A QR or draft is not settlement. Confirm physical printer output, PDF sharing and file picking. |
| Mobile 04:45–05:31 and desktop 07:44–08:36 · Finance | Review manual drafts alongside receipts and approved expenses. Filter by type, reference and status. Account ledger includes opening from earlier postings, debit, credit, running balance, closing and CSV. Posted P&L can be exported. | Journal payment channels are Cash, Bank and UPI. Named receipt destinations are grouped by channel. Initial opening is zero unless earlier entries establish it. Reconcile real bank statements and opening balances separately. |
| Desktop 08:36–09:00 · Trip reports | Select year, months, dates, vehicle, driver, pickup, drop and client. Select income or expenditure, summary by client or individual rows. Choose print columns or export CSV. | Uses dispatch dates and all valid associated receipts and approved direct costs. Margin excludes stock and overhead. The owner estimate uses completed fares and operating costs. Posted P&L uses dated postings. |
| Desktop setup and administration | Organization, employee, salary and leave masters, virtual IDs, payroll, permissions, branding and separate client packages. | No claim of identical custom role, licensing, notifications or multi-tenant infrastructure. Validate client separation and access with the actual roster. |
| Requested inventory workflow | Purchase receipt, issue to vehicle, unused return and warehouse transfer, stock valuation and journal replay. | Full reference inventory flow was absent in the recordings. Confirm quantities, rates, rounding and opening stock with a storekeeper. |

## Checks for this release

- The [Django suite](fleet/test_suite.py) and [existing regression tests](fleet/tests.py) passed 92 tests. Coverage includes dispatcher separation, expiry warnings, stock valuation, partial returns, payroll, receipt posting, duplicate protection, protected photos, GPS loss, permission checks and private day routes.
- [Upgrade rehearsals](scripts/upgrade_check.py) passed on V13–V24 seeded copies. The comparison checks every old field by name because SQLite can reorder columns when rebuilding a table. Each copy ran internal accounting checks. Back up before upgrading. Older versions cannot represent unposted manual transactions.
- [Office origin checks](scripts/check_pc.py) use a temporary home and two authenticated sessions with simulated connector headers. Two concurrent submissions produced one journal. The new backup check restored a snapshot on a temporary copy, verified internal accounting and rejected a corrupted copy. This checks database recovery independently of a physical disk failure or lost server key.

- V25 passed [Windows](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/53097888598), [Office PC](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/53097888616) and [Android emulator](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/53097899732) workflows. Five browser tests passed with 104 routes each at 390 and 1366 pixels. The extracted suite passed 92 tests, demo and office startup, document upload, reminders, dispatch, payments, returns and transfers.
- The private deployment checks passed TLS, redirects, HSTS, secure sign-in, CSRF rejection and owner access. The container restored all 24 sample trips. The default web configuration reports W005 and W021 for host-only HSTS. Verify all subdomains before applying preload. An external login probe from the development environment could not reach the public site due to DNS and proxy errors. This does not establish the site's live status.

## Before using real data

1. Keep the office account, server key, administrator credentials and encrypted backups private. Review Finance draft-edit, HR Setup policy and Mobile HR photo permissions. Practice restoring the database and key on a separate PC.
2. Connect the Windows office server to the chosen domain through the tunnel. Verify DNS, certificate, HTTPS and the login page from a phone using mobile data. Confirm existing web and email DNS records survive the change.
3. Test the intended number of simultaneous users, restart, power loss and connectivity on the 4 GB PC. On actual Android devices test permission denial, consent, location loss, screen lock, checkout, duty service shutdown, camera and printing. Establish owner-controlled signing before distribution.
4. Compare opening cash and bank, receivables, inventory, payroll and closing balances with an approved sample for one full month. Resolve differences with the accountant. Validate a complete inventory scenario against the customer's reference.
5. Review security in the live configuration and rotate any reused credentials shared during setup. Record acceptance for each role before broad access.

Earlier sections below describe their original release versions.

# V24 manual photo review and loading checks

[Release](https://github.com/srujan66619/Eagle-contractors-fleet-/commit/1b61807) · [HR setup](README.md#manual-photo-review-in-v24)

- [Android 15 emulator](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/52811526646) passed the V23 to V24 upgrade and connection screen check. The instrumented app used a delayed test response to check that progress appears during a slow retry and clears on completion. This fixed a failure in the first V24 build.
- [Windows launchers](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/52878272039) and the [Office PC server](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/52878272000) passed on Windows runners. The bundles target x64 Python 3.12.
- 84 Django tests passed, including photo permissions, invalid JPEG rejection, removal of camera metadata, missing photos and pairing by employee ID even for duplicate names. V13–V23 sample upgrades preserved the original records. The web container restored 24 test trips. The two host-only HSTS warnings described below still apply.
- Chromium tests used synthetic images. They checked side-by-side alignment, unavailable images, delayed navigation, reduced motion, drawer and dashboard animations. In a loaded cloud run the median frame interval was 16.7 ms at 390 and 1366 pixels. Some intervals exceeded 50 ms. These are local observations, not device performance guarantees.

Before launch, review membership of the Mobile HR group. The migration permits this group to see attendance selfies. The comparison uses the current employee portrait and the saved check-in selfie. There is no biometric identification or liveness test. Validate the physical camera, real connectivity and performance on the intended office PC and phones.

# V23 release verification

[Release files](https://github.com/srujan66619/Eagle-contractors-fleet-/commit/12f1a52) · [Desktop and phone screenshots](README.md#explore-the-four-modules) · [Office PC setup](office-pc/READ-FIRST.txt)

| Target | Evidence | Scope |
| --- | --- | --- |
| Android | [Android 15 emulator passed](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/52808344188) | Installed the signed V22 APK, upgraded to V23 and verified the connection screen. An instrumented test build exercised retry, theme persistence and duty service start, stop, consent and checkout using a test fixture. |
| Windows | [Windows runner passed](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/52810221060) | Ran Try-Demo.cmd and Start-Eagle.cmd with Python 3.12. Verified offline dependency recovery, sign-in page, Inter font, database integrity and separation of practice and office records. |
| Office PC | [Windows runner passed](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/52810220753) | Ran Start-Office-Server.cmd, checked login with disposable credentials, CSRF rejection, secure cookies, backup and rejection of incorrect host and scheme. Simulated the connector headers and the public HTTPS response. |
| Django and browser | 82 Django tests and 4 Chromium scenarios passed | Loaded 101 routes at both 390 and 1366 pixels. Checked appearance and large text on 10 routes at five widths from 320 to 1366. Covered form preservation, alerts, GPS denial and recovery, duty status during network loss, employee IDs and exports. The camera and coordinates were simulated. |
| Release and recovery | Extracted archives and private containers passed | Checked trip approval to receipt, stock returns and transfers, employee ID printing, document upload, reminder and download, demo and local modes. Verified V13–V22 sample upgrades, internal accounting checks and a restored test snapshot with 24 trips. Private TLS, HSTS, redirect, CSRF, secure login and owner report passed. |

The default web deployment check reports W005 and W021 because HSTS covers only the configured host. The isolated TLS test also exercised the stricter policy. Review every subdomain before enabling preload. No public tunnel, public certificate, real customer data or payment was used in these tests.

## Before live use

1. Configure the office tunnel, run Check-Connection.cmd and verify the sign-in page on a phone using mobile data. Use the V23 server for the new Android workspace.
2. On the actual phones check location and notification permissions, GPS loss and recovery, screen locking, battery restrictions, selfie capture, file selection, PDF output and checkout. Verify the location service stops and the correct employee receives the shift.
3. On the 4 GB office PC test restart, concurrent staff use and recovery from an encrypted backup. Check real opening balances and compare reports with statements before relying on them.

These checks cover a pilot with sample data. The earlier workflow comparison below records the remaining reference gaps.

# V22 Android and server regression review

Use the V22 HTTPS server for Android. The APK loads the office workspace inside a restricted WebView. The Windows installation uses a separate database. Both recordings were sampled, including the mobile screens in NovaFLEET.mp4 and the desktop workflows in srujan.mp4. Reference times are approximate.

| Mobile recording | Eagle capability | Remaining differences or checks |
|---|---|---|
| 00:05–00:40 | Office connection, login, optional device credential lock | No vendor self-registration, subscription checkout, separate four-digit PIN or dedicated biometric enrollment. Test the device credential on a real phone. |
| 00:45–01:25 | Employee ID, site, GPS, selfie, history by date, day route, themes | Automatic route sharing uses the visible Android service with consent. Employee route access is controlled separately. A missing initial fix prevents check-in. |
| 01:25–02:05 | Live locations, assignments, geofence map and radius, punch reports | The location screen and HR review use separate permissions. No proof of vendor location accuracy or identical monitoring rules. |
| 02:05–02:45 | Support tickets, driver eligibility, status filters and vehicle document expiry | Verify alert delivery with a configured mail service. The dashboard is an independent design. |
| 02:45–03:55 | Trip approval and quick entry, AC category, additional service charges, trip expense and completion | Driver assignment warns for expiry. Test company fare agreements before invoicing. |
| 03:55–04:45 | Receipt, local UPI QR for outstanding completed trips, print, reopen | No bank confirmation API. Verify beneficiary and credit separately. Phone print and file picker still need hardware checks. |
| 04:45–05:31 | Orchestration, transactions by type, status, general ledger | Manual entries post immediately. Draft operations are separate. Different accounting policies require validation. |

Desktop features include party and organization masters, salary structures, leave credits, calendar, payslip PDFs, statements and trip reports. Inventory covers receipts, issues, returns and transfers using the requested office rules. There is no full reference inventory walkthrough or vendor acceptance suite.

## Evidence

- 82 Django tests passed from source and the extracted Windows archive. Three Chromium tests passed, including 101 pages at both 390 and 1366 pixels, plus a 360-pixel WebView contract test using the JavaScript from MainActivity. Camera and GPS were simulated.
- A synthetic ₹3,000 UPI QR decoded to the expected test address, balance and trip reference. Generating the QR created no receipt. No funds moved.
- V13–V21 upgrade checks passed. V22 retained all prior paths in the web, office and embedded client archives. The release test opened demo and office separately. The server restore check recovered 24 sample trips.
- V21 and V22 Android APKs have matching signer fingerprints. Keep the pilot key private and use an owner-managed key for production.
- The default server test reports W005 and W021. Review HTTPS coverage for other subdomains before enabling HSTS subdomains or preload.

- [Android 15 emulator run](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/52671973968) passed. The signed release upgraded V21 in place and displayed the setup screen. A separate temporary instrumented build with a synthetic WebView page checked rejection of invalid hosts, automatic service startup, notification stop, refusal to restart without consent, reauthorization and checkout. This test did not send GPS to a live office.
- [Windows launcher run](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/52672159733) passed. A private HTTPS stack passed secure login, redirect, strict HSTS and CSRF checks.

## Physical device acceptance before rollout

Use a non-production HTTPS office and test accounts. Verify precise location and notification denial, lock and unlock, selfie, 15 minutes of background samples, a GPS outage over 150 seconds, recovery, a network outage, sync, remote rejection, session expiry, checkout, app force stop, OEM battery restrictions, printing, uploads and downloads. Check the HR view and pay impact with another login. Confirm that revoked access stays revoked and that no positions appear after checkout.

# V20 comparison and rebuild

[Release 3806003](https://github.com/srujan66619/Eagle-contractors-fleet-/commit/3806003) · [Windows launcher verification](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/52668367163)

The V19 Windows, embedded client and web archives retained every previous file path in V20. The ID card, mobile attendance, GPS feed, dispatch, finance, document alerts and owner report implementations compared byte-for-byte with the corresponding V19 files. V20 adds HR functions and fixes premature validation in the finance statement form.

| Check | Result |
|---|---|
| Automated rules | 78 tests passed in source and in the extracted office package. |
| Browser | 101 routes opened at 390 and 1366 pixels. Selected workflows checked separate staff accounts, simulated GPS, selfie, checkout, approval, leave credit, monthly hours CSV and ID privacy. |
| Packaged office | Two demo employee names and codes, PDF generation, vehicle file upload, alerts, download, trip dispatch, receipt, part return and transfer passed. Demo and office started separately. |
| Upgrades | Seeded V13 through V19 records preserved, including 46 original V19 tables. |
| Server | Local private TLS test passed with the strict HSTS policy. Default host-only policy retains W005 and W021. A verified sample snapshot restored 24 trips with internal journal checks. |

At 06:52–06:56 the supplied recording shows an employee leave card and leave credit requests. V20 combines a yearly balance, request, optional evidence and independent approval. At 07:11–07:13 the recording shows monthly minutes and estimates. Eagle displays hours and uses an explicit target, multiplier and hours per credit day. These are local assumptions. They do not change payroll. Confirm office rules before relying on estimates.

The recording does not establish exact algorithms, all permissions or offline behaviour. Employee day-route replay is unavailable. Trip history and the latest shared employee position are available. Real phones, public hosting and real accounts were untested. Earlier sections below describe their respective historical versions.

# V18 attendance and location review

[Release 1515b7e](https://github.com/srujan66619/Eagle-contractors-fleet-/commit/1515b7e) · [Windows runner](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/51953116078) · [Mobile screenshots](downloads/attendance18.jpg)

The recording shows screens, including several empty lists. It cannot establish all validation rules or behaviour under real GPS conditions.

| Approximate time in srujan.mp4 | Eagle workflow | Remaining differences |
|---|---|---|
| 06:20–06:30 | Monthly calendar, timesheets, attendance approvals and mobile assignments | Approval uses assigned accounts. One non-rejected shift per employee per start date. |
| 06:35 | Geofences & sites with code, description, address, coordinates, radius and device position | Historical links are preserved. The UI does not delete linked sites. |
| 06:40 | Employee live locations with 5/10/30 minute filters, refresh, zone toggle and device location | Employee starts sharing explicitly. Only the latest point is shown. Street tiles require a separate action. No employee day-route replay. Trip routes are separate. |
| 06:50–07:10 | Leave records, policies, payroll and payslips | Separate leave credit requests, credit approvals and monthly hours compensation are not equivalent to the reference. |
| 07:25 | Punch details by employee, dates and status with CSV and mobile cards | Covers mobile shifts. Manual timesheets do not contain device punch times. |

## Checks and handover

71 Django tests covered invalid GPS inputs, boundary accuracy, uncertain checkout, a missing-GPS exception, duplicate punches, review, shift ownership, position recency and stop/checkout removal. Chromium tested location denial, granting simulated location, camera capture, employee and reviewer logins, rendering points on the map, stopping, approving and displaying the punch. The route smoke test opened 98 pages at each of 390 and 1366 pixels. The two revised mobile layouts were also checked separately with a simulated employee. V13 through V17 migration checks preserved seeded records.

Before using attendance for payroll, verify a real office site with a measured radius and employee consent. Test inside and outside the zone on actual Android and iPhone devices over public HTTPS. Test GPS disabled, poor accuracy, camera denied, interrupted connectivity and overnight checkout. Verify location visibility with an authorised reviewer and a denied account. Check the final timesheet against the approved duration and stop location sharing. Validate the chosen tile service and privacy requirements before deployment.

# V17 production checks

[Release 2420350](https://github.com/srujan66619/Eagle-contractors-fleet-/commit/2420350) · [Windows test](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/51950966719) · [Deployment guide](LAUNCH.md)

The release passed testing with synthetic records. Keep production cutover on hold until the host, public HTTPS, business data and access controls are verified.

- 68 Django tests passed in source and in the extracted bundle. Browser checks opened 96 routes at each of 390 and 1366 pixels. The Windows runner launched demo and office modes with test accounts.
- The private Compose test verified the certificate chain against a temporary private CA, HTTP redirect, secure session cookies, rejection of a missing CSRF token and authenticated owner access. It caught an upstream proxy routing error. The fixed proxy contacts the internal web service directly.
- The isolated strict HSTS test passed Django deployment checks. The default host-only configuration retains W005 and W021. Public DNS, TLS issuance, renewal, SMTP delivery and real device access remain unverified.
- A verified snapshot restored all 24 sample trip rows. Internal accounting checks passed before and after restoration with five journals, four stock items and two drafts. V13 through V16 upgrade checks preserved existing sample rows.
- Statement tests covered duplicate counts, equal closing totals with different entries, invalid amounts, incorrect closing balances and access denial. No real bank, cash or UPI records were reconciled. Confirm openings, inventory, payroll, taxes, reversals and source completeness with an accountant before launch.

# V16 verification record

[Release e612f51](https://github.com/srujan66619/Eagle-contractors-fleet-/commit/e612f51) · [Windows runner](https://github.com/srujan66619/Eagle-contractors-fleet-/actions/runs/51949993115) · [Live launch checklist](LAUNCH.md)

The packaged build passed the checks below with synthetic data. Live deployment and financial cutover remain pending.

| Check | Evidence and scope |
|---|---|
| Django | 64 tests passed in source and in the extracted Windows bundle on Linux. No pending model migrations. |
| Browser | Chromium opened 96 routes at 390 and 1366 pixels. This covers page loading and horizontal overflow. Selected workflows also exercise form submission. |
| Windows | Both CMD launchers served login pages on a Windows runner. The offline test withheld office-wheels, used pre-created test accounts and checked database integrity and demo separation. |
| Release workflow | Document upload, reminder and download, request approval, assignment, mobile dispatch and payment, return and transfer passed. Demo and office mode started separately. |
| Upgrades | Seeded V13, V14 and V15 databases preserved records across 40, 42 and 42 original fleet tables respectively. |
| Web | Isolated Gunicorn container checked redirect, login and JS with simulated proxy headers. Before and after snapshot restore, internal checks passed with five journals, four stock items and two drafts. All 24 sample trip rows matched. |

## Recording review and remaining checks

The historical findings below describe V7. Later versions include configurable party types and stop suggestions, organization catalogs, salary structures, batch payslips, route plots, manual account heads, date ranges and client exports. Party types and locations are suggestions. Existing records retain text. Client balances group by spelling. The recording does not establish every calculation, permission or error condition. Inventory rules follow the supplied office requirements.

Before launch verify real mobile devices, public DNS, HTTPS renewal, reminder delivery, off-host recovery, user roles and opening balances. The two deployment warnings concern HSTS subdomain coverage and preload. Review domain ownership and HTTPS coverage before enabling either. No independent penetration test or statutory accounting certification has been performed.

## Historical V7 review


**Release decision — hold production use.** Scope covers the V7 source, changes in this branch, extracted bundles and synthetic records. No production host, external books or client information were used.

## Reference coverage

Approximate positions in the supplied screen recording. Screens demonstrate UI availability only. This is a sampled comparison with the code and tests, not a vendor acceptance test.

| Position | Workflow | Eagle coverage and gaps |
|---|---|---|
| 00:00 | Workspace | Four launch panels, role filtering and fleet alerts. Inventory is an Eagle addition without a demonstrated reference workflow. |
| 02:35 | Audit logs | Added user, action, date and entity filters for app POST model saves and deletes. No field diffs, bulk updates, CLI writes, permission changes or tamper-proof archive. |
| 03:35 | Party masters | Trip client text and inventory suppliers exist. No unified party directory or custom party types. |
| 04:35 | Organization | Departments and employee attributes exist. Missing position and grade masters, holiday and leave policy configuration. |
| 05:20–06:00 | HRM | Basic profiles, timesheets, check-ins and payroll. No salary structure builder, employment history wizard or live route viewer. |
| 07:05 | Payslips | Net salary register exists. Batch month selection and individual payslip PDF generation absent. |
| 07:50 | Manual entries | Revenue and expense posting with party text and fixed payment channels. No configurable chart of accounts. |
| 08:25 | Profit and loss | Cumulative posted totals and day/month operating estimate. No equivalent fiscal quarter and custom range financial statement. |
| 09:00 | Trip finance | Trip and driver reports available. Missing party-grouped financial export and pickup/drop masters. |

## Security evidence

32 Django tests passed including access boundaries, CSRF, login throttling, HTTPS redirect, framing, content sniffing, cache headers and audit history access. Local Docker production login returned 200 through a simulated forwarded HTTPS header. Chromium checked demo and office modes on Linux. No native Windows or live TLS test.

Added private cache controls, limited CSP, production key checks, practice-mode guard and 12-character minimum for passwords validated in production. Existing passwords do not change. Grant fleet.view_auditevent only to designated reviewers. PyPI version metadata for the seven pinned Python packages returned no listed active advisories at check time. This does not cover OS packages, container layers or proxy images.

Django deployment check returned W005 and W021. HSTS is enabled for the app host only. Review subdomain HTTPS coverage and preload eligibility before opting in. Verify public DNS, certificate renewal, isolated proxy trust, server firewall, privilege assignments, backups and restore on the actual host. No external penetration test or independent certification.

## Accounting evidence

Run `python manage.py checkbooks` with the intended database selected after migration. On Windows use `.office\\Scripts\\python.exe` and explicitly set DATABASE_PATH to the intended SQLite file. A default empty development database is not evidence of company data validation.

A migrated V7 practice copy passed with five postings, three stock items and three drafts. A one-paisa change to an issue posting failed the test as expected. A test combining two units at ₹750 with two at ₹250 issued one at ₹500. The bank closing comparison against −₹4,400 returned zero variance. The demo owner estimate changed from ₹6,500 to ₹6,000 on toll approval.

The command checks source linkage, dates, journal directions and values, reversal pairing, stock replay, paid payroll links and receipt limits. Drafts are reported separately. Unpriced history blocks new issues. Do not invent opening values. Reconcile historical quantities and costs before cutover.

**Outstanding controls** — collect signed opening balances, source invoices, actual bank, cash and UPI statements, payroll and stock counts. Match transactions individually and clear drafts. The app compares closing totals only. Owner reports restate reversed sources while journals recognize reversals on the reversal date. Completed fares differ from posted receipts. Payroll books net bank payouts only. Deductions, advances, statutory taxes and payroll liabilities need separate reconciliation. Overheads are outside the posted ledger. Stock purchases assume Bank. No period lock or full accrual accounting. Obtain accountant review before statutory use.
