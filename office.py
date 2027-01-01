"""Single-computer launcher for the Eagle Fleet office edition."""
import os
import json
import uuid
import secrets
import sqlite3
import sys
import threading
import webbrowser
from contextlib import closing
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("EAGLE_HOME") or Path.home() / "EagleFleetData").resolve()
profile_path = ROOT / "client.json"
profile = None
if profile_path.is_file():
    profile = json.loads(profile_path.read_text(encoding="utf8"))
    code = str(uuid.UUID(profile["code"]))
    DATA = Path.home() / "FleetClients" / code
    os.environ["FLEET_CLIENT"] = code
elif (ROOT / "client-base.zip").is_file():
    os.environ["FLEET_SELLER"] = "1"
elif (ROOT / "Start-Fleet.cmd").exists():
    raise SystemExit("Missing client.json. Extract the full customer package again.")
DEMO = sys.argv[1:] == ["demo"]
if DEMO:
    if profile:
        raise SystemExit("Demo requires the owner package.")
    DATA = Path.home() / "EagleFleetPracticeV25"
    os.environ["FLEET_DEMO"] = "1"
    os.environ["FLEET_SELLER"] = "0"
DB = DATA / "fleet.sqlite3"
BACKUPS = DATA / "backups"


def backup():
    if not DB.exists():
        raise SystemExit("Start Eagle Fleet first. No office database found.")
    BACKUPS.mkdir(exist_ok=True)
    dest = BACKUPS / datetime.now().strftime("fleet-%Y%m%d-%H%M%S-%f.sqlite3")
    temp = dest.with_suffix(".partial")
    with closing(sqlite3.connect(DB)) as src, closing(sqlite3.connect(temp)) as out:
        src.backup(out)
        if out.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise RuntimeError("Backup integrity check failed")
    temp.replace(dest)
    print("Verified backup:", dest, flush=True)


def scheduled_backup():
    while True:
        threading.Event().wait(86400)
        try:
            backup()
        except Exception as error:
            print("BACKUP FAILED. Check disk space and permissions.", error, flush=True)


def start():
    os.chdir(ROOT)
    os.umask(0o077)
    DATA.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] == ["backup"]:
        return backup()
    if os.getenv("PRODUCTION") == "1":
        raise SystemExit("Office mode requires a separate local environment.")
    key = DATA / "office.key"
    if not DEMO and not DB.exists() and any(BACKUPS.glob("fleet-*.sqlite3")):
        raise SystemExit("Office database missing. Restore a verified backup before starting.")
    if not key.exists():
        with key.open("x") as stream:
            stream.write(secrets.token_urlsafe(64))
    os.environ.update(DATABASE_PATH=str(DB), EAGLE_OFFICE_KEY=key.read_text().strip(),
                      DJANGO_SETTINGS_MODULE="eagle.settings")
    import django
    django.setup()
    from django.contrib.auth import get_user_model
    from django.core.management import call_command
    from waitress import create_server
    from django.core.wsgi import get_wsgi_application
    call_command("collectstatic", interactive=False, verbosity=0)
    port = 8776 if DEMO else 8765
    url = f"http://127.0.0.1:{port}/"
    try:
        server = create_server(get_wsgi_application(), host="127.0.0.1", port=port)
    except OSError as error:
        if error.errno in (98, 10048):
            raise SystemExit(f"Port {port} is busy. Check for an existing Eagle window before starting another copy.")
        raise
    if DB.exists():
        backup()
    call_command("migrate", interactive=False, verbosity=0)
    if profile:
        from fleet.provision import provision
        provision(profile)
    if DEMO:
        from fleet.demo import seed
        seed()
        print("Demo database only. These are sample records.")
    if not get_user_model().objects.filter(is_superuser=True, is_active=True).exists():
        print("Create your private office administrator account.")
        call_command("createsuperuser")
    threading.Thread(target=scheduled_backup, daemon=True).start()
    print("Fleet office:", url, "Keep this window open. Ctrl+C to stop.", flush=True)
    if not os.getenv("EAGLE_NO_BROWSER"):
        webbrowser.open(url)
    server.run()


if __name__ == "__main__":
    start()
