# V15 regression checklist

Use practice data. Back up the office database before upgrading.

| Workflow | Expected result |
|---|---|
| Supervisor opens a draft and another user edits it | Old approval is rejected. Refresh and review the new request. |
| Search REQ-000001 and TRP-000001 | The two IDs have separate meanings. A request resolves to its assigned trip. |
| Select AC or Non AC in an assignment | Incompatible choices clear. All vehicles also shows vehicles with no recorded category. |
| Select a service twice during entry | The second tap removes the newly selected service and its charge. Saved free-text charges remain editable. |
| Calculate ₹500 plus 0.50 km at ₹2.01/km | Both preview and saved amount show ₹501.01. |
| Open a receipt or expense from a trip | The selected trip stays fixed. Expenses also keep the vehicle. Payment accounts follow the method. |
| Check separate logins | Dispatch submits. A different supervisor approves. Owners retain Quick entry. Staff see only permitted module links. |

## Reproduce the checks

Use Python 3.12 with project dependencies. Browser tests also use Playwright and Chromium on Linux. The package check requires pexpect and the Windows bundle in downloads. The package and upgrade tests run code from the trusted release archives.

- Run `python manage.py test` for rules and permissions.
- Run `python scripts/browser_check.py` for desktop and mobile Chromium checks.
- Run `python scripts/upgrade_check.py` from a Git checkout with the V13 and V14 archives to replay migrations on seeded databases and verify their original rows.
- Run `python scripts/release_check.py` to install offline in a temporary directory and test both launch modes.

These checks cover selected workflows visible in the supplied recordings. They do not prove equivalence to an unseen backend, test physical devices or Windows batch execution, validate external mail delivery, or certify production and accounting readiness.
