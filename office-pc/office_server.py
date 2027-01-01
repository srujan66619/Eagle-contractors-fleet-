"""Single-office Windows origin. Run behind a local Cloudflare Tunnel only."""
import ipaddress
import json
import os
from pathlib import Path
import secrets
import threading
import sys
from http.client import HTTPConnection, HTTPSConnection, HTTPException

DOMAIN = "fleet.eaglecontractors.in"
DATA = Path.home() / "EagleOfficeServer"
DB = DATA / "fleet.sqlite3"


def tunnel_only(application):
    def handle(env, respond):
        try:
            if (env.get("REMOTE_ADDR") != "127.0.0.1" or
                    env.get("HTTP_HOST", "").lower() not in (DOMAIN, DOMAIN + ":443") or
                    json.loads(env.get("HTTP_CF_VISITOR", "{}")).get("scheme") != "https"):
                raise ValueError
            address = str(ipaddress.ip_address(env.get("HTTP_CF_CONNECTING_IP", "")))
        except (ValueError, AttributeError, RecursionError):
            respond("403 Forbidden", [("Content-Type", "text/plain"), ("Cache-Control", "no-store")])
            return [b"Office server is running. Open https://fleet.eaglecontractors.in/login/ after tunnel setup. Run Check-Connection.cmd for help."]
        # Waitress strips untrusted proxy headers. Use only the local connector's CF headers.
        env["HTTP_X_FORWARDED_FOR"] = address
        env["HTTP_X_FORWARDED_PROTO"] = "https"
        return application(env, respond)
    return handle


def configure(database=None):
    os.chdir(Path(__file__).resolve().parent)
    os.umask(0o077)
    key = DATA / "server.key"
    if database is not None and not key.is_file():
        raise SystemExit("Cannot verify a backup without server.key.")
    DATA.mkdir(exist_ok=True)
    if database is None and not DB.exists() and any((DATA / "backups").glob("snapshot-*.sqlite3")):
        raise SystemExit("Office database missing. Restore fleet.sqlite3 and its server.key from backup before starting.")
    if not key.exists():
        if DB.exists():
            raise SystemExit("Restore server.key from a private backup before starting.")
        with key.open("x", encoding="ascii") as stream:
            stream.write(secrets.token_urlsafe(64))
    os.environ.pop("FLEET_CLIENT", None)
    os.environ.update(PRODUCTION="1", DOMAIN=DOMAIN, FLEET_DEMO="0", FLEET_SELLER="0",
                      DATABASE_PATH=str(database or DB), SECRET_KEY=key.read_text(encoding="ascii").strip(),
                      DJANGO_SETTINGS_MODULE="eagle.settings")
    import django
    django.setup()


def verify_backup():
    """Restore only into a throwaway folder. Never run migrations on the live file."""
    from tempfile import TemporaryDirectory
    from shutil import copyfile
    import sqlite3
    from contextlib import closing

    versions=sorted((DATA/"backups").glob("snapshot-????????-??????-??????.sqlite3"))
    if not versions:
        raise SystemExit("No office backup found. Run the office server to create one.")
    source=versions[-1]
    print("Verifying",source.name,flush=True)
    with TemporaryDirectory(prefix="verify-",dir=DATA) as temp:
        copy=Path(temp)/"restore.sqlite3"
        copyfile(source,copy)
        try:
            with closing(sqlite3.connect(copy.as_uri()+"?mode=ro",uri=True)) as db:
                if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
                    raise SystemExit("Backup failed integrity check.")
                if db.execute("PRAGMA foreign_key_check").fetchone():
                    raise SystemExit("Backup has broken database references.")
                if not db.execute("SELECT 1 FROM auth_user WHERE is_active=1 AND is_superuser=1").fetchone():
                    raise SystemExit("No active administrator in this backup.")
        except sqlite3.Error as exc:
            raise SystemExit(f"Cannot read office backup: {exc}") from exc
        configure(copy)
        from django.core.management import call_command
        from django.db import connections
        try:
            if Path(connections["default"].settings_dict["NAME"]).resolve()!=copy.resolve():
                raise SystemExit("Temporary database selection failed.")
            call_command("migrate",interactive=False,verbosity=0)
            call_command("checkbooks")
        finally:
            connections.close_all()
    print("Backup restored and checked on a temporary copy. The live database was unchanged.")


def first_login():
    from django.contrib.auth.models import User
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError
    from getpass import getpass
    if User.objects.exists():
        if not User.objects.filter(is_active=True, is_superuser=True).exists():
            raise SystemExit("No active administrator. Recover the office account locally.")
        return
    print("New server database. Create the administrator on this PC.")
    while True:
        user = User(username=input("Administrator username: ").strip(), is_superuser=True, is_staff=True)
        try:
            user.full_clean(exclude=["password"])
            password = getpass("Password (12+ characters, typing is hidden): ")
            validate_password(password, user)
            if password != getpass("Repeat password: "):
                print("Passwords do not match.")
                continue
            user.set_password(password)
            user.save()
            return
        except ValidationError as exc:
            print(" ".join(exc.messages))


def probe(public):
    # No login, cookies, credentials, client data or redirects. Local check models the connector.
    headers = {} if public else {"Host": DOMAIN, "CF-Visitor": '{"scheme":"https"}',
                                 "CF-Connecting-IP": "127.0.0.1"}
    for path, markers in (("/login/", (b'name="username"', b'name="password"', b"fonts/inter.woff2")),
                          ("/static/fonts/inter.woff2", (b"wOF2",))):
        client = HTTPSConnection(DOMAIN, timeout=10) if public else HTTPConnection("127.0.0.1", 8787, timeout=6)
        try:
            client.request("GET", path, headers=headers)
            response = client.getresponse()
            if response.status != 200:
                raise ValueError(f"{path} returned HTTP {response.status}")
            content = response.read(256 * 1024)
            if not all(marker in content for marker in markers):
                raise ValueError(f"{path} does not look like Eagle V25. Check the server version and route.")
        finally:
            client.close()


def check_connection(local_only=False):
    try:
        probe(False)
    except (OSError, HTTPException, ValueError) as error:
        raise SystemExit(f"Office PC check failed: {error}\nRun Start-Office-Server.cmd and wait for Office server ready.")
    print("Office PC OK - sign-in page and font available.")
    if local_only:
        return
    try:
        probe(True)
    except (OSError, HTTPException, ValueError) as error:
        raise SystemExit(f"Public HTTPS check failed: {error}\nCheck internet, DNS, certificate, tunnel status and route in READ-FIRST.txt.")
    print(f"HTTPS OK - now try https://{DOMAIN}/login/ on your phone using mobile data.")


def main():
    configure()
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application
    from waitress import create_server
    from django.db import close_old_connections
    call_command("collectstatic", interactive=False, verbosity=0)
    # Reserve the loopback port before migrations. Never publish a LAN listener.
    server = create_server(tunnel_only(get_wsgi_application()), host="127.0.0.1", port=8787,
                           max_request_body_size=32 * 1024 * 1024, threads=4)
    folder = str(DATA / "backups")
    if DB.exists():
        call_command("snapshot", directory=folder)
    call_command("migrate", interactive=False, verbosity=0)
    first_login()

    def maintenance():
        call_command("prune_routes")
        call_command("clearsessions")
        call_command("snapshot", directory=folder)
        for old in sorted((DATA / "backups").glob("snapshot-????????-??????-??????.sqlite3"))[:-30]:
            old.unlink()

    def daily():
        while True:
            threading.Event().wait(86400)
            try:
                maintenance()
            except Exception as exc:
                print("BACKUP OR CLEANUP FAILED:", exc, flush=True)
            finally:
                close_old_connections()

    maintenance()
    threading.Thread(target=daily, daemon=True).start()
    print("Office server ready. Keep this window open. Press Ctrl+C to stop.", flush=True)
    print("Tunnel service only: 127.0.0.1:8787 (not a browser login). Run Check-Connection.cmd to verify.", flush=True)
    print("After Cloudflare setup: https://" + DOMAIN, flush=True)
    server.run()


if __name__ == "__main__":
    if sys.argv[1:]==["--verify-backup"]:
        verify_backup()
    elif sys.argv[1:] in (["--check"], ["--local"]):
        check_connection(local_only=sys.argv[1] == "--local")
    elif sys.argv[1:]:
        raise SystemExit("Use --check for connection help or no arguments to start.")
    else:
        try:
            main()
        except OSError as error:
            if error.errno in (98, 10048):
                raise SystemExit("Port 8787 is in use. Check for an open server window. Run Check-Connection.cmd.")
            raise
