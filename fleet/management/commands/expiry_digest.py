"""Opt-in daily expiry email for a server with an authenticated SMTP relay."""
import os
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.utils.timezone import localdate
from fleet.documents import upcoming


class Command(BaseCommand):
    help = "Count upcoming document expiries. Use --send in a daily server schedule for email."

    def add_arguments(self, parser):
        parser.add_argument("--send",action="store_true")

    def handle(self,send,**kwargs):
        today=localdate()
        dates=list(upcoming().values_list("expiry",flat=True))
        expired=sum(day<today for day in dates)
        text=(f"{expired} expired, {dates.count(today)} due today, "
              f"{sum(day>today for day in dates)} due in the next 30 days. "
              "Open Fleet > Expiry alerts to review.")
        self.stdout.write(text)
        if not send or not dates:
            return
        from django.conf import settings
        to=os.getenv("FLEET_ALERT_TO","")
        sender=os.getenv("FLEET_ALERT_FROM","")
        try:
            validate_email(to)
            validate_email(sender)
        except ValidationError:
            raise CommandError("Configure FLEET_ALERT_FROM and FLEET_ALERT_TO.")
        if not settings.EMAIL_HOST or not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD:
            raise CommandError("Configure SMTP host, user and password first.")
        if send_mail(f"Fleet expiry alerts · {today}",text,sender,[to])!=1:
            raise CommandError("Relay did not accept the reminder.")
