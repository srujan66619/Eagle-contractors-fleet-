"""Check Gunicorn and the migrated application database without publishing a health URL."""
from http.client import HTTPConnection

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from fleet.models import Company


class Command(BaseCommand):
    help = "Check local web readiness inside the production container."
    requires_system_checks = []

    def handle(self, **options):
        Company.objects.exists()
        client = HTTPConnection("127.0.0.1", 8000, timeout=5)
        try:
            client.request("GET", "/login/", headers={
                "Host": settings.ALLOWED_HOSTS[0], "X-Forwarded-Proto": "https"})
            response = client.getresponse()
            if response.status != 200 or b'name="username"' not in response.read():
                raise CommandError("Login unavailable")
        finally:
            client.close()
