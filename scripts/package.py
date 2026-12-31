"""Build a seller release from tracked source only, with a clean embedded customer edition."""
from pathlib import Path
import hashlib
import io
import subprocess
import sys
import zipfile

root=Path(__file__).resolve().parents[1]
wheels=Path(sys.argv[1])
target=Path(sys.argv[2])
tracked=subprocess.check_output(["git","ls-files"],cwd=root,text=True).splitlines()
files={}
for name in tracked:
    path=root/name
    if name in ("manage.py","office.py","prepare_office.py","requirements-office.txt","Start-Eagle.cmd","Backup-Eagle.cmd") or (
        name.startswith(("fleet/","eagle/","templates/","static/")) and
        path.suffix in (".py",".html",".css",".js",".png",".txt",".woff2") and name not in ("fleet/tests.py","fleet/test_suite.py")):
        files[name]=path.read_bytes()
for line in files["requirements-office.txt"].decode().splitlines():
    package,*expected=line.split(" --hash=sha256:")
    name,version=package.lower().split("==")
    remaining=set(expected)
    for wheel in wheels.glob(f"{name}-{version}-*.whl"):
        data=wheel.read_bytes()
        actual=hashlib.sha256(data).hexdigest()
        if actual in remaining:
            files["office-wheels/"+wheel.name]=data
            remaining.remove(actual)
    if remaining:
        raise SystemExit(f"Missing or damaged offline wheel for {package}")



def bundle(items):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in items.items():
            z.writestr(name,data)
    return stream.getvalue()


client=files.copy()
for action in ("Start","Backup"):
    client[f"{action}-Fleet.cmd"]=client.pop(f"{action}-Eagle.cmd").replace(b"Eagle",b"Fleet")
client["GETTING-STARTED.txt"]=(root/"CLIENT.txt").read_bytes()
files["client-base.zip"]=bundle(client)
for name in ("Try-Demo.cmd","START-HERE.txt","V15-CHECKLIST.md","READ-ME-FIRST.txt","SELLER.txt","CLIENT.txt","README.md","scripts/package.py","fleet/tests.py","fleet/test_suite.py"):
    files[name]=(root/name).read_bytes()
target.write_bytes(bundle(files))
print(target,target.stat().st_size)
