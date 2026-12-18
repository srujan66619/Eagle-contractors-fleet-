# Eagle Suite pilot review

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
