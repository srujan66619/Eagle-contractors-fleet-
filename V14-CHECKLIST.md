# V14 acceptance checks

Use separate test logins. Do not use real patient, employee or banking records in practice mode. Back up the office database before upgrade.

| Check | Expected result |
|---|---|
| Dispatch submits a draft and attempts direct entry or approval | Denied. Supervisor approves before assignment. Quick entry is available to Owner. |
| Change the approved pickup or status in an assignment submission | Approved details remain fixed. The new trip is assigned, not completed. |
| Assign with expired insurance, permit, fitness or PUC | Warning only. Expired driver licences and vehicles already in service still prevent dispatch. |
| Start, complete and collect | Test a 20 km trip with ₹300 base, ₹10/km and no extras. The amount is ₹500. Close only after full collection. |
| Return an unused part from the original vehicle issue | Quantity and value go back into stock, reducing parts expense on the return date. Excess returns fail. |
| Move a tyre from P02 to BR-TYRE in practice | Source decreases, destination increases. Total inventory value, bank and profit stay unchanged. |
| Check in with a linked employee login outside the site | Pending review. A second login with Mobile HR can approve or reject with a reason. Checkout plus approval writes one timesheet. |
| Request a route for a completed trip on a recorded day | Tracking managers can view saved points. Unauthorised roles cannot read day history. |
| Run the expiry digest without --send | Counts only. Use the optional scheduler instructions in LAUNCH.md for email. |

## Test evidence

- [Transfer](downloads/Transfer14.png), [return](downloads/Return14.png), [employee attendance](downloads/attendance14.png), [approval](downloads/approval14.png).
- [Automated rules](fleet/test_suite.py), [browser tests](scripts/browser_check.py), [stock and journal checks](fleet/management/commands/checkbooks.py).

## Boundaries

The practice administrator can approve its own drafts. Keep production staff roles separate. The web attendance feature uses browser GPS and camera. It does not implement biometric verification, native background tracking or closed-app device push. SMTP delivery requires a configured server and scheduler. Test actual phones, Windows, backup recovery and financial statements before production. Unseen rules in the original application have not been independently verified.
