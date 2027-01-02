#!/usr/bin/env bash
# Exercise only the shipped archive in a disposable, disconnected container.
set -euo pipefail
cd "$(dirname "$0")/../downloads"
archive=Eagle-Web-v25.1.zip
grep "  $archive$" SHA256SUMS | sha256sum -c -
work=$(mktemp -d)
container=""
cleanup() {
    if [[ -n "$container" ]]; then
        docker rm -f "$container" >/dev/null || true
    fi
    rm -rf -- "$work"
}
trap cleanup EXIT
unzip -q "$archive" -d "$work"
image=$(docker build -q "$work")
container=$(docker run -d --network none -e PRODUCTION=1 -e DOMAIN=fleet.eaglecontractors.in \
    -e SECRET_KEY="$(openssl rand -hex 48)" "$image")
run() { docker exec "$container" python manage.py "$@"; }
docker exec -i "$container" python - <<'PY'
from http.client import HTTPConnection
import time

def request(path, scheme):
    client = HTTPConnection("127.0.0.1", 8000, timeout=5)
    client.request("GET", path, headers={"Host":"fleet.eaglecontractors.in", "X-Forwarded-Proto":scheme})
    response = client.getresponse()
    body = response.read()
    client.close()
    return response.status, response.getheader("Location"), body

for attempt in range(60):
    try:
        status, location, _ = request("/", "http")
        break
    except ConnectionRefusedError:
        time.sleep(1)
else:
    raise TimeoutError("Gunicorn startup")
assert status == 301 and location == "https://fleet.eaglecontractors.in/", (status, location)
status, location, body = request("/", "https")
if status == 302 and location.startswith("/"):
    status, location, body = request(location, "https")
assert status == 200 and b'username' in body, (status, location)
status, _, body = request("/static/fare.js", "https")
assert status == 200 and body, status
print("HTTPS redirect, login and static assets passed")
PY
run check --deploy
run shell -c 'from fleet.demo import seed; seed()'
run checkbooks
run snapshot
docker exec "$container" sh -ec 'cp /backups/snapshot-*.sqlite3 /data/restored.sqlite3'
docker exec -e DATABASE_PATH=/data/restored.sqlite3 "$container" python manage.py checkbooks
docker exec -i "$container" python - <<'PY'
import sqlite3
def trips(name):
    with sqlite3.connect(f"file:/data/{name}.sqlite3?mode=ro", uri=True) as db:
        assert db.execute("pragma integrity_check").fetchone() == ("ok",)
        return db.execute("select * from fleet_trip order by id").fetchall()
original = trips("fleet")
assert original and original == trips("restored")
print("Verified restored trips:", len(original))
PY
