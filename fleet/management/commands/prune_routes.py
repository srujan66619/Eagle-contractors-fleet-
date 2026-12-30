from django.core.management.base import BaseCommand
from fleet.shift_tracking import prune


class Command(BaseCommand):
    help = "Delete Android route samples older than seven days."

    def handle(self, **options):
        prune()
