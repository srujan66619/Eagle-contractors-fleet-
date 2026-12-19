# V13 recording comparison and acceptance checks

Use practice mode and synthetic records only. The Windows ZIP contains its own dependencies. The practice database is separate from existing office data. Back up office data before upgrading.

| Recording workflow | Where to check | Scope |
|---|---|---|
| Vehicle list and renewal warnings | Fleet → Vehicles, Expiry alerts | AC category, capacity, uploaded files, dates, renewal history. Reminders require the app to be running. |
| Live trip management | Fleet → Live trips | Stage counts, search, dispatch dates, emergency indicator and trip actions. Quick entry permits direct creation without approval. |
| Assignment and billing | Approved → Assign | Select driver, vehicle, services and price. Rates are copied into editable fields. Category is recorded on the vehicle. |
| Start and finish | View trip → Start trip → Complete trip | Odometer, manual distance, waiting and fare override. GPS is optional via Live routes. |
| Collections | Record payment → Print receipt | Partial collections, account, notes and proof. Reopen only after reversing receipts. |
| Financial review | Finance → Orchestration, Trial balance, Trip finance report | Draft review and posting, ledger balances, operational trip margin. Named collection accounts roll up to Cash, Bank or UPI. No automated bank feeds. |
| HR setup | HRM → Organization, Employees | Position, grade, location, cost center, document and shift suggestions. Policy catalog entries do not automate attendance. |
| Stock | Inventory → Stock levels, Receive & issue | Existing stock workflow. Complete inventory screen parity was not verified from the recordings. |

## Reproduce the mobile practice run

1. Create a live trip for today from Port test to Depot. Save the draft, approve it and assign DEMO01 and Ravi.
2. Set the base fare to ₹300, per km to ₹10 and leave additional charges blank.
3. Start at 200 km. Complete at 220 km. The fare should be ₹500.
4. Record ₹500 by UPI against Demo collections with a unique reference and a sample PDF. Print the receipt and download the proof.
5. Close the trip. Check that the trip finance report shows no dues. The receipt should appear as a draft in Orchestration until posted.

## Remaining verification

Windows execution, physical phone behavior, closed-app push, native mobile attendance, live hosting, independent accounting review, and full parity with the reference product remain unverified or incomplete. The demo is not a production certification.
