#!/usr/bin/env bash
# Disposable Compose stack. No host ports, public DNS or public certificate requests.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
project="eaglecheck$(openssl rand -hex 8)"
export SECRET_KEY=$(openssl rand -hex 48)
export FLEET_HSTS=preload
export COMPOSE_DISABLE_ENV_FILE=1
unset COMPOSE_ENV_FILES
stack() { docker compose -p "$project" -f compose.yaml -f "$work/check.yaml" "$@"; }
cleanup() {
    stack down -v --remove-orphans --rmi local >/dev/null 2>&1 || true
    rm -rf -- "$work"
}
trap cleanup EXIT
sed '/reverse_proxy/i\    tls internal' Caddyfile > "$work/Caddyfile"
cat > "$work/check.yaml" <<YAML
services:
  proxy:
    ports: !reset []
    volumes:
      - $work/Caddyfile:/etc/caddy/Caddyfile:ro
networks:
  default:
    internal: true
YAML
stack config --format json | python3 -c 'import sys,json; assert not json.load(sys.stdin)["services"]["proxy"].get("ports")'
stack build web backup
stack up -d --wait --wait-timeout 180 || { stack logs --tail 12 web backup; exit 1; }
stack exec -T web python manage.py check --deploy --fail-level WARNING
stack exec -T web python manage.py shell -c 'import secrets; from django.contrib.auth.models import User; User.objects.create_superuser("testowner",password=secrets.token_hex(32))'
stack cp proxy:/data/caddy/pki/authorities/local/root.crt "$work/root.crt"
stack exec -T web sh -c "cat > /tmp/root.crt" < "$work/root.crt"
stack exec -T web python - <<'PY' || { stack logs --tail 5 proxy web; exit 1; }
import http.client, socket, ssl, secrets, time
from http.cookies import SimpleCookie
from urllib.parse import urlencode
import os, django
os.environ.setdefault("DJANGO_SETTINGS_MODULE","eagle.settings")
django.setup()
from django.contrib.auth.models import User
password = secrets.token_urlsafe(32)
user = User.objects.get(username="testowner")
user.set_password(password)
user.save()
host = "fleet.eaglecontractors.in"
context = ssl.create_default_context(cafile="/tmp/root.crt")
client = http.client.HTTPConnection("proxy",80,timeout=8)
client.request("GET","/login/",headers={"Host":host})
redirect = client.getresponse()
assert redirect.status in (301,308) and redirect.getheader("Location")==f"https://{host}/login/"
client.close()
cookies = SimpleCookie()
def request(path, data=None, csrf=True):
    conn = http.client.HTTPSConnection(host, context=context, timeout=8)
    conn.sock = context.wrap_socket(socket.create_connection(("proxy",443),8),server_hostname=host)
    headers = {"Host":host, "Origin":f"https://{host}", "Content-Type":"application/x-www-form-urlencoded"}
    if csrf:
        headers["Cookie"] = "; ".join(f"{k}={v.value}" for k,v in cookies.items())
    conn.request("POST" if data else "GET",path,data,headers)
    res = conn.getresponse()
    body = res.read()
    for cookie in res.headers.get_all("Set-Cookie", []):
        cookies.load(cookie)
    conn.close()
    return res,body
res, body = request("/login/")
assert res.status == 200 and b'name="username"' in body, (res.status, res.getheader("Location"),body[:150])
assert res.getheader("Strict-Transport-Security") == "max-age=31536000; includeSubDomains; preload"
assert cookies["csrftoken"]["secure"]
assert request("/login/","username=testowner",False)[0].status==403
data=urlencode(dict(username="testowner", password=password, csrfmiddlewaretoken=cookies["csrftoken"].value))
assert request("/login/", data)[0].status==302
assert cookies["sessionid"]["secure"] and cookies["sessionid"]["httponly"]
assert request("/owner/")[0].status==200
print("Verified private TLS, redirect, HSTS, CSRF rejection, secure login and owner page")
PY
