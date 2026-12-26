#!/bin/sh
# Run on the dedicated Linux VPS after configuring DNS and inbound HTTPS.
set -eu
cd "$(dirname "$0")"
umask 077
docker compose version >/dev/null
if [ ! -f .env ]; then
  key=$(openssl rand -hex 48)
  (set -C; printf 'SECRET_KEY=%s\n' "$key" > .env)
fi
chmod 600 .env
docker compose config --quiet
docker compose build web backup
docker compose pull proxy
docker compose run --rm --no-deps web python manage.py check --deploy
# Stop writers before taking the last pre-migration snapshot.
docker compose stop proxy web backup
docker compose run --rm --no-deps backup sh -c 'if test -s /data/fleet.sqlite3; then python manage.py snapshot; fi'
docker compose run --rm --no-deps web python manage.py migrate --noinput
docker compose run --rm --no-deps web python manage.py migrate --check
docker compose run --rm --no-deps web python manage.py checkbooks
if ! docker compose run --rm --no-deps web python manage.py shell -c 'from django.contrib.auth import get_user_model; import sys; sys.exit(0 if get_user_model().objects.filter(is_active=True,is_superuser=True).exists() else 1)'; then
  docker compose run --rm --no-deps web python manage.py createsuperuser
fi
docker compose up -d --wait --wait-timeout 180
curl -fsS --retry 8 --retry-all-errors --retry-delay 5 --max-time 10 https://fleet.eaglecontractors.in/login/ | grep -q 'name="username"' || {
  echo 'Login unavailable. Check DNS, ports 80/443 and docker compose logs.' >&2
  exit 1
}
echo 'HTTPS login ready at https://fleet.eaglecontractors.in/'
