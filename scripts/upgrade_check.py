"""Run the current migrations against disposable databases seeded by prior releases."""
import os
import sqlite3
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]


def snapshot(path):
    with sqlite3.connect(path) as db:
        assert db.execute("pragma integrity_check").fetchone()==("ok",)
        assert not db.execute("pragma foreign_key_check").fetchall()
        db.row_factory = sqlite3.Row
        return {table: [dict(row) for row in db.execute(f'SELECT * FROM "{table}" ORDER BY 1')]
                for table, in db.execute("select name from sqlite_master where type='table' and name like 'fleet_%'")}



def check(release):
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)
        database=path/"practice.sqlite3"
        env=dict(os.environ,DATABASE_PATH=str(database),FLEET_DEMO="0",PRODUCTION="0")
        def run(cwd,*args):
            subprocess.run([sys.executable,"manage.py",*args],cwd=cwd,env=env,check=True)
        with zipfile.ZipFile(root/"downloads"/f"Eagle-Suite-v{release}.zip") as bundle:
            bundle.extractall(path)
        run(path,"migrate","--noinput","--verbosity=0")
        run(path,"shell","-c","from fleet.demo import seed; seed()")
        before=snapshot(database)
        run(root,"migrate","--noinput","--verbosity=0")
        after=snapshot(database)
        for table,old in before.items():
            # SQLite may reorder columns when it recreates a table for ALTER FIELD.
            for prev,row in zip(old,after[table],strict=True):
                for field,value in prev.items():
                    assert field in row and row[field]==value,(table,field)
        run(root,"checkbooks")
        run(root,"shell","-c",'''from django.contrib.auth.models import Group
for role,perm in [("Owner","quick_trip"),("Supervisor","approve_trip"),("Mobile HR","review_shift_photos"),("Finance","change_transaction"),("HR Setup","add_attendancepolicy")]:
    assert Group.objects.get(name="Eagle "+role).permissions.filter(codename=perm).exists()
assert not Group.objects.get(name="Eagle Dispatch").permissions.filter(codename__in=["quick_trip","approve_trip"]).exists()
''')
        print(f"V{release} upgrade preserved {len(before)} source tables",flush=True)


if __name__=="__main__":
    for version in (13,14,15,16,17,18,19,20,21,22,23,24):
        check(version)
