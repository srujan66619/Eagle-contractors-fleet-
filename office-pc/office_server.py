"""Single-office Windows origin. Run behind a local Cloudflare Tunnel only."""
import ipaddress
import json
import os
from pathlib import Path
import secrets
import threading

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
            return [b"Use the HTTPS office hostname via Cloudflare Tunnel."]
        # Waitress strips untrusted proxy headers. Use only the local connector's CF headers.
        env["HTTP_X_FORWARDED_FOR"] = address
        env["HTTP_X_FORWARDED_PROTO"] = "https"
        return application(env, respond)
    return handle


def configure():
    os.chdir(Path(__file__).resolve().parent)
    os.umask(0o077)
    DATA.mkdir(exist_ok=True)
    key = DATA / "server.key"
    if not key.exists():
        if DB.exists():
            raise SystemExit("Restore server.key from a private backup before starting.")
        with key.open("x", encoding="ascii") as stream:
            stream.write(secrets.token_urlsafe(64))
    os.environ.pop("FLEET_CLIENT", None)
    os.environ.update(PRODUCTION="1", DOMAIN=DOMAIN, FLEET_DEMO="0", FLEET_SELLER="0",
                      DATABASE_PATH=str(DB), SECRET_KEY=key.read_text(encoding="ascii").strip(),
                      DJANGO_SETTINGS_MODULE="eagle.settings")
    import django
    django.setup()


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
    print("Tunnel service URL: http://127.0.0.1:8787", flush=True)
    print("After Cloudflare setup: https://" + DOMAIN, flush=True)
    server.run()


if __name__ == "__main__":
    main()
