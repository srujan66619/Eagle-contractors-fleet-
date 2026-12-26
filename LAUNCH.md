# V17 launch checklist

Use a dedicated Linux VPS with persistent disk, Docker Engine and Compose v2. Point the Hostinger DNS A record for fleet to the VPS public IPv4 address. Publish an AAAA record only with working IPv6. Allow inbound TCP 80 and 443. Restrict SSH to administrators. Keep port 8000 private.

1. Verify the web ZIP against downloads/SHA256SUMS. Extract under a stable path such as /opt/eagle. Use the same Compose project directory on updates. Back up the existing volumes and .env before upgrades. Schedule downtime for migrations.
2. Run `sh deploy.sh` in the extracted web folder. The script builds from bundled wheels, snapshots an existing database, migrates, checks deployment settings and journal consistency, prompts for the first administrator, then starts Caddy, Gunicorn and daily snapshots. Use a unique password. Keep .env private. The script checks the public HTTPS login. Review the two HSTS policy warnings before opting into broader domain protection.
3. Run `docker compose ps`, `docker compose logs --tail=30 backup` and `docker compose run --rm --no-deps backup python manage.py snapshot`. The snapshots volume retains the newest 30 matching snapshots on daily runs. Copy verified snapshots and secrets to separate encrypted storage. Monitor disk space and backup age. Never remove production volumes.
4. Test a snapshot in isolation. Copy the selected file with `docker compose cp backup:/backups/FILE ./restore.sqlite3` into a restricted folder. On a separate machine use DATABASE_PATH pointing to the absolute restored file and run migrate and checkbooks with matching source. Compare known trips and totals. Keep real business data out of Git.
5. Create non-admin accounts. Combine HRM with HR Setup for policies, holidays and salary plans. Assign Masters to maintain parties and income/expense heads. Assign Tracking to authorized dispatchers. Drivers need only an active non-staff login assigned to their on-road trip. Obtain consent, set a retention policy for stored coordinates and test phone sharing and stopping on HTTPS. GPS plot has no road map or background tracking.
6. Validate each role and reconcile opening stock, payroll, taxes, bank and cash balances with real statements before cutover. Do not use Office mode alongside the hosted system for live entries. The web database starts empty. A domain alone does not host data.

V8 adds party suggestions, three-step employee entry, pay presets, calendar-year leave limits, holiday and Sunday exclusions, batch payslips for Latin names, configurable manual income and expense heads, posted P&L date ranges and party CSV. Automatic journals and payment channels are fixed. AUDIT.md describes the prior pilot. No external security certification or statutory accounting sign-off is included.

## Optional daily email while browsers are closed

Configure a STARTTLS relay on port 587. Store FLEET_SMTP_HOST, FLEET_SMTP_USER, FLEET_SMTP_PASSWORD, FLEET_ALERT_FROM and FLEET_ALERT_TO as environment variables in a private file outside Git, readable only by the scheduler account. Use one authorised recipient. The digest contains counts only. No mail is sent for an empty queue.

Run `docker compose exec -T web python manage.py expiry_digest` to preview. To enable mail, schedule the following command once daily from the deployment directory with those five variables already exported. Do not run multiple schedules. Each invocation with --send attempts one digest.

```sh
docker compose exec -T -e FLEET_SMTP_HOST -e FLEET_SMTP_USER -e FLEET_SMTP_PASSWORD -e FLEET_ALERT_FROM -e FLEET_ALERT_TO web python manage.py expiry_digest --send
```

Verify delivery and monitor scheduler errors. This is email only, separate from browser notifications.

## V17 deployment checks

Use current Docker Engine 25+ and Compose v2.24.4+ with openssl and curl. Schedule a maintenance window before upgrades. The installer builds and runs system checks before stopping traffic. It stops writers before taking the pre-migration snapshot. If an upgrade fails after shutdown, keep writes stopped, preserve the volumes, and restore the previous release and verified data together before reopening.

The web and backup containers use read-only application files and writable data volumes. The web health check requires database access and the login page. The backup check fails when no verified snapshot filename has a modification time within 26 hours. Monitor health externally. Docker health alone does not notify an administrator or guarantee recovery.

Default FLEET_HSTS=host enforces HTTPS on the app host for one day. Django flags W005 and W021 under this policy. Only after validating HTTPS for all child hosts of fleet.eaglecontractors.in, use FLEET_HSTS=subdomains in .env to include them. Use FLEET_HSTS=preload only after authorizing a one-year HTTPS commitment for the host and all descendants. This sends the preload directive. It does not enroll a domain in any browser list. Recreate web after policy changes. Avoid preload on a trial deployment.

Run bash scripts/https_check.sh from the extracted web folder to test a disposable Compose project with a private CA, no published ports, and the strict policy. This does not verify public DNS, certificate issuance or production data.

## Statement review

Finance → Balance sheet → Match statement transactions checks one combined channel at a time. Select a period and supply separate opening and closing figures. Use a UTF-8 CSV with the header date,reference,amount. Use YYYY-MM-DD dates, journal references, positive inflows and negative outflows. Keep the original statement separately. Investigate unmatched references, timing differences, duplicate counts, unposted drafts and either closing variance. A match does not establish the opening balance, completeness of the source, tax treatment or statutory compliance.
