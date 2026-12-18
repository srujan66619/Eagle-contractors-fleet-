from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
import os
import sqlite3
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Save and verify SQLite snapshots in a separate directory."

    def add_arguments(self,parser):
        parser.add_argument("--daily",action="store_true")
        parser.add_argument("--directory",default="/backups")

    def handle(self,daily,directory,**kwargs):
        source=Path(settings.DATABASES["default"]["NAME"]).resolve()
        folder=Path(directory)
        os.umask(0o077)
        folder.mkdir(parents=True,exist_ok=True)
        while True:
            if source.exists():
                name=datetime.now(timezone.utc).strftime("snapshot-%Y%m%d-%H%M%S-%f.sqlite3")
                temp=folder/(name+".tmp")
                with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as db, closing(sqlite3.connect(temp)) as target:
                    db.backup(target)
                    if target.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
                        raise CommandError("Backup integrity check failed")
                temp.replace(folder/name)
                self.stdout.write("Verified "+name)
                if daily:
                    for old in sorted(folder.glob("snapshot-????????-??????-??????.sqlite3"))[:-30]:
                        old.unlink()
            elif not daily:
                raise CommandError("No live database found")
            if not daily:
                return
            time.sleep(86400 if source.exists() else 20)
