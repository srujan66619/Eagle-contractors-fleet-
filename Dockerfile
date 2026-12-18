FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
COPY wheelhouse /wheels
RUN pip install --no-index --find-links=/wheels --no-cache-dir -r requirements.txt && useradd -m eagle && mkdir /data /backups && chown eagle /data /backups /app
COPY --chown=eagle:eagle . .
USER eagle
RUN python manage.py collectstatic --noinput
ENV DATABASE_PATH=/data/fleet.sqlite3
CMD ["sh","-c","python manage.py migrate --noinput && exec gunicorn --no-control-socket --bind 0.0.0.0:8000 --workers 2 eagle.wsgi"]
