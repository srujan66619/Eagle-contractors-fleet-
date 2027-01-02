"""Build from the checked Windows dependency bundle. No customer data."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from hashlib import sha256

root = Path(__file__).resolve().parents[1]
downloads = root / "downloads"
source = downloads / "Eagle-Suite-v25.1.zip"
checks = dict(row.split()[::-1] for row in (downloads / "SHA256SUMS").read_text().splitlines())
if sha256(source.read_bytes()).hexdigest() != checks[source.name]:
    raise SystemExit("Windows archive verification failed")
with ZipFile(source) as base, ZipFile(downloads / "Eagle-Office-PC-v25.1.zip", "w", ZIP_DEFLATED) as out:
    for file in base.namelist():
        if file.startswith(("eagle/", "fleet/", "office-wheels/", "static/", "templates/")) or file in (
                "manage.py", "requirements-office.txt", "prepare_office.py"):
            out.writestr(file, base.read(file))
    for file in ("Start-Office-Server.cmd", "Check-Connection.cmd", "Verify-Backup.cmd", "office_server.py", "READ-FIRST.txt"):
        out.write(root / "office-pc" / file, file)
