"""Test a private loopback origin with disposable data. No public tunnel."""
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import sqlite3
import secrets
import subprocess
import sys
import tempfile
import time
import re
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlencode
from zipfile import ZipFile

archive = Path(__file__).resolve().parents[1] / "downloads/Eagle-Office-PC-v25.1.zip"
windows = os.name == "nt"
domain = "fleet.eaglecontractors.in"
headers = {"Host": domain, "CF-Visitor": '{"scheme":"https"}', "CF-Connecting-IP": "192.0.2.1"}


def request(path, extra, data=None):
    client = HTTPConnection("127.0.0.1", 8787, timeout=20)
    client.request("GET" if data is None else "POST", path, data, headers=extra)
    response = client.getresponse()
    body = response.read()
    client.close()
    return response, body


with tempfile.TemporaryDirectory() as temp:
    root = Path(temp) / "Eagle Office"
    with ZipFile(archive) as package:
        package.extractall(root)
    env=dict(os.environ, HOME=temp, USERPROFILE=temp, PIP_NO_INDEX="1")
    def run(*args):
        subprocess.run(args, cwd=root, env=env, check=True)
    run(sys.executable,"-m","venv",".server")
    py = root / (".server/Scripts/python.exe" if windows else ".server/bin/python")
    run(py,"-m","pip","install","--no-index","--find-links=office-wheels","--require-hashes","-r","requirements-office.txt")
    password=secrets.token_urlsafe(25)
    env["TEST_PASSWORD"]=password
    run(py,"-c", """import office_server as server,os
from unittest.mock import patch
server.configure()
from django.core.management import call_command
call_command("migrate",interactive=False,verbosity=0)
with patch("builtins.input",return_value="office_test"),patch("getpass.getpass",return_value=os.environ["TEST_PASSWORD"]):
    server.first_login()
""")
    cmd=["cmd.exe","/c","Start-Office-Server.cmd"] if windows else [py,"office_server.py"]
    proc = subprocess.Popen(cmd, cwd=root, env=env, stdin=subprocess.DEVNULL)
    try:
        for _ in range(90):
            if proc.poll() is not None:
                raise RuntimeError("Launcher exited")
            try:
                response,body=request("/login/",headers)
                break
            except OSError:
                time.sleep(1)
        else:
            raise RuntimeError("Origin not ready")
        assert response.status==200 and b'name="username"' in body
        assert request("/login/",{})[0].status==403
        assert request("/login/",dict(headers,Host="other.invalid"))[0].status==403
        assert request("/login/",dict(headers,**{"CF-Visitor":'{"scheme":"http"}'}))[0].status==403
        assert request("/static/app.css",headers)[0].status==200
        assert (root / "Check-Connection.cmd").is_file()
        run(py, "office_server.py", "--local")
        run(py, "-c", """import office_server as server
from unittest.mock import patch
with patch.object(server,'HTTPSConnection') as https:
    response = https.return_value.getresponse.return_value
    response.status=302
    try:
        server.check_connection()
    except SystemExit as e:
        assert 'HTTP 302' in str(e)
    else:
        raise AssertionError('Redirect accepted as an Eagle login')
    response.status=200
    response.read.side_effect=[b'name="username" name="password" fonts/inter.woff2',b'wOF2']
    server.check_connection()
    assert all(call.kwargs['headers']=={} for call in https.return_value.request.call_args_list)
""")
        csrf=re.search('csrftoken=([^;]+)',response.getheader("Set-Cookie")).group(1)
        auth=dict(headers,Origin="https://"+domain,Cookie="csrftoken="+csrf,
                  **{"Content-Type":"application/x-www-form-urlencoded"})
        data=dict(username="office_test",password=password)
        assert request("/login/",auth,urlencode(data))[0].status==403
        res,_=request("/login/",auth,urlencode(dict(data,csrfmiddlewaretoken=csrf)))
        assert res.status==302 and "Secure" in res.getheader("Set-Cookie")
        def session(login):
            cookies=login.getheader("Set-Cookie")
            sid=re.search("sessionid=([^;]+)",cookies).group(1)
            csrf=re.search("csrftoken=([^;]+)",cookies).group(1)
            return dict(auth,Cookie=f"sessionid={sid}; csrftoken={csrf}",**{"X-CSRFToken":csrf})
        first=session(res)
        second_login,_=request("/login/",auth,urlencode(dict(data,csrfmiddlewaretoken=csrf)))
        assert second_login.status==302
        second=session(second_login)
        assert first["Cookie"]!=second["Cookie"]
        draft=dict(reference="CHECK-ONE",date="2024-01-01",kind="Revenue",head="Training",
                   account="Cash",amount="105.25",draft="1")
        response,_=request("/transactions/new/",first,urlencode(draft))
        assert response.status==302,response.status
        review,body=request("/ledger/",first)
        assert review.status==200
        row=re.search(r'name="id" value="(\d+)"><input type="hidden" name="kind" value="manual"><input type="hidden" name="token" value="([^"]+)"',body.decode())
        assert row, "Draft missing from review"
        post=urlencode(dict(kind="manual",id=row[1],token=row[2]))
        with ThreadPoolExecutor(max_workers=4) as pool:
            views=[pool.submit(request,url,first) for url in ("/owner/","/finance/")]
            posts=[pool.submit(request,"/ledger/",s,post) for s in (first,second)]
            assert sorted(f.result()[0].status for f in posts)==[302,404]
            assert all(f.result()[0].status==200 for f in views)
        home=Path(temp)/"EagleOfficeServer"
        with closing(sqlite3.connect(home/"fleet.sqlite3")) as db:
            assert db.execute("SELECT count(*) FROM fleet_posting WHERE reference='CHECK-ONE'").fetchone()==(1,)
            assert db.execute("pragma integrity_check").fetchone()==("ok",)
        print("Verified concurrent views and exactly one posting from two authenticated sessions.")
        assert (root/"Verify-Backup.cmd").is_file()
        run(py,"-c","import office_server as s; s.configure(); from django.core.management import call_command; call_command('snapshot',directory=str(s.DATA/'backups'))")
        backups=sorted((home/"backups").glob("snapshot-*.sqlite3"))
        assert len(backups)>=2
        def digests():
            return [sha256(path.read_bytes()).digest() for path in (home/"fleet.sqlite3",backups[-1])]
        before=digests()
        run(py,"office_server.py","--verify-backup")
        assert digests()==before and not list(home.glob("verify-*"))
        (home/"backups"/"snapshot-99991231-235959-999999.sqlite3").write_bytes(b"truncated")
        failed=subprocess.run([py,"office_server.py","--verify-backup"],cwd=root,env=env,
                              capture_output=True,text=True)
        assert failed.returncode!=0 and "Cannot read office backup" in failed.stderr
        assert digests()==before
        print("Verified office login, static files, CSRF, host, HTTPS checks and backup recovery.")
    finally:
        if proc.poll() is None:
            if windows:
                subprocess.run(["taskkill","/pid",str(proc.pid),"/T","/F"],check=True)
            else:
                proc.terminate()
            proc.wait(timeout=15)
