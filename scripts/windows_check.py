"""Run both shipping CMD files on a clean Windows runner with throwaway accounts."""
import hashlib
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from contextlib import closing

downloads = Path(__file__).resolve().parents[1] / "downloads"
archive = downloads / "Eagle-Suite-v25.1.zip"


def launch(root, env, command, port, db, demo):
    process = subprocess.Popen(["cmd.exe", "/d", "/c", command], cwd=root, env=env,
                               stdin=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError(f"{command} stopped with {process.returncode}")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=4) as page:
                    assert page.status == 200 and b"username" in page.read()
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/static/fonts/inter.woff2", timeout=4) as font:
                    assert font.read(4) == b"wOF2"
                break
            except urllib.error.URLError:
                time.sleep(1)
        else:
            raise TimeoutError(command)
    finally:
        if process.poll() is None:
            subprocess.run(["taskkill", "/pid", str(process.pid), "/T", "/F"], check=True)
            process.wait(timeout=10)
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as connection:
        assert connection.execute("pragma integrity_check").fetchall() == [("ok",)]
        trips = connection.execute("select count(*) from fleet_trip").fetchone()[0]
        assert (trips > 0) == demo
        print(command, "passed with", trips, "trips")


def check(home):
    root = home / "Eagle Suite"
    sums = dict(line.split()[::-1] for line in (downloads / "SHA256SUMS").read_text().splitlines())
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == sums[archive.name]
    with zipfile.ZipFile(archive) as package:
        package.extractall(root)
    office = home / "Office Data"
    env = dict(os.environ, USERPROFILE=str(home), HOME=str(home), EAGLE_HOME=str(office),
               EAGLE_NO_BROWSER="1", PRODUCTION="0", PIP_NO_INDEX="1")
    # Separate bootstrap interpreter so Try-Demo must create .office itself.
    def run(*args, **variables):
        subprocess.run(args, cwd=root, env={**env, **variables}, check=True)

    run(sys.executable, "-m", "venv", "bootstrap")
    python = root / "bootstrap/Scripts/python.exe"
    run(python, "-m", "pip", "install", "--no-index", "--find-links=office-wheels",
        "--require-hashes", "-r", "requirements-office.txt")
    (root / "office-wheels").rename(root / "withheld")
    for command, port, folder in [("Try-Demo.cmd", 8776, home / "EagleFleetPracticeV25"),
                                   ("Start-Eagle.cmd", 8765, office)]:
        folder.mkdir()
        db = folder / "fleet.sqlite3"
        run(python, "manage.py", "migrate", "--noinput", DATABASE_PATH=str(db))
        run(python, "manage.py", "createsuperuser", "--noinput", DATABASE_PATH=str(db),
            DJANGO_SUPERUSER_USERNAME="tester", DJANGO_SUPERUSER_EMAIL="test@example.invalid",
            DJANGO_SUPERUSER_PASSWORD=secrets.token_urlsafe(32))
        launch(root, env, command, port, db, port == 8776)


if __name__ == "__main__":
    if sys.platform != "win32":
        raise SystemExit("Use a Windows runner")
    with tempfile.TemporaryDirectory(prefix="Eagle QA ") as directory:
        check(Path(directory))
