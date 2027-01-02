import os,pexpect,secrets,zipfile,tempfile,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
base=Path(tempfile.mkdtemp(prefix="eagle-release-"))
archive=Path(os.getenv("EAGLE_BUNDLE",root/"downloads"/"Eagle-Suite-v25.1.zip")).resolve()
os.environ.pop("EAGLE_HOME",None)
print(base,flush=True)
os.environ.update(HOME=str(base),EAGLE_NO_BROWSER='1')
with zipfile.ZipFile(archive) as z:z.extractall(base)
os.chdir(base)
subprocess.run(['python3','-m','venv','.office'],check=True)
py=str(base/'.office/bin/python')
subprocess.run([py,'-m','pip','install','--no-index','--find-links=office-wheels','--require-hashes','-r','requirements-office.txt'],check=True,stdout=subprocess.DEVNULL)
subprocess.run([py,'manage.py','test'],check=True)
for demo in [True,False]:
    s=pexpect.spawn(py,['office.py']+(['demo'] if demo else []),encoding='utf8',echo=False,timeout=20)
    try:
        pw=secrets.token_hex(20)
        for prompt,value in [('Username','Manager'),('Email address',''),('Password:',pw),('again',pw)]:
            # The first prompt follows static collection and a full fresh database migration.
            s.expect(prompt,timeout=120 if prompt=="Username" else 20)
            s.sendline(value)
        s.expect('Keep this window')
        url='http://127.0.0.1:'+('8776' if demo else '8765')
        with sync_playwright() as p:
            b=p.chromium.launch(executable_path='/usr/bin/chromium')
            page=b.new_page(reduced_motion='reduce')
            page.set_default_timeout(5000)
            page.goto(url+'/owner/')
            page.fill('#id_username','Manager')
            page.fill('#id_password',pw)
            page.get_by_role('button',name='Sign in').click()
            page.wait_for_selector('h1:text("Profit & operations")')
            assert page.request.get(url+'/static/fleet-512.png').ok
            assert page.evaluate('navigator.serviceWorker.ready.then(r=>!!r.active)')
            if demo:
                assert '6,500.00' in page.inner_text('main')
                page.goto(url+"/employees/")
                for code, name in [("E001","Ravi"),("E002","Meena")]:
                    page.locator("tr").filter(has_text=code).get_by_text("Virtual ID").click()
                    assert name in page.inner_text(".staff-card") and code in page.inner_text(".staff-card")
                    assert page.pdf().startswith(b"%PDF")
                    page.goto(url+"/employees/")
                print("Two employee IDs and PDF rendering passed", flush=True)
                page.context.grant_permissions(["notifications"])
                page.goto(url+"/vehicles/new/")
                page.fill("#id_registration","DEMO99")
                page.fill("#id_model","Sample truck")
                page.fill("#id_Insurance-number","EXAMPLE-12")
                page.fill("#id_Insurance-expiry","2025-01-01")
                page.set_input_files("#id_Insurance-scan",dict(name="test.pdf",mimeType="application/pdf",buffer=b"%PDF-1.7\n%%EOF"))
                page.get_by_role("button",name="Save vehicle").click()
                page.wait_for_url("**/vehicles/")
                assert "DEMO99" in page.inner_text("main")
                page.locator(".bell").click()
                page.wait_for_url("**/renewals/")
                assert "EXAMPLE-12" in page.inner_text("main")
                page.click("#notify")
                page.wait_for_function("localStorage.getItem('vehicle-reminders-last') !== null")
                page.locator(".row").filter(has_text="DEMO99").locator("a").click()
                with page.expect_download() as download:
                    page.get_by_text("Download PDF").click()
                assert Path(download.value.path()).read_bytes().startswith(b"%PDF")
                print("Vehicle upload, notification and download passed",flush=True)
                page.goto(url+"/owner/")
                for w in [390,1366]:
                    page.set_viewport_size(dict(width=w,height=844))
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    page.screenshot(path=str(base)+'/owner20-'+str(w)+'.png',full_page=True)
                for w in [390,1366]:
                    page.set_viewport_size(dict(width=w,height=850))
                    for path in ['live','mobileprofiles/new','mobileattendance','shiftreview','movements/new','items','routes','owner']:
                        assert page.goto(url+'/'+(path+'/' if path else '')).ok,path
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(path,w)
                        if not path: assert page.locator('.launch a').count()==4
                        page.screenshot(path=str(base)+'/suite20'+path.replace('/','-')+str(w)+'.png',full_page=True)
                page.goto(url+'/manager/')
                page.get_by_role('button',name='Approve',exact=True).click()
                page.goto(url+'/owner/?period=month')
                assert '6,000.00' in page.inner_text('main')
                assert page.request.get(url+'/owner/?period=month&csv=1').ok
                page.set_viewport_size(dict(width=390,height=844))
                def click(label):
                    page.locator("main").get_by_text(label,exact=True).click()
                page.goto(url+"/stops/new/")
                page.fill("#id_name","Port test")
                page.select_option("#id_kind","Pickup")
                page.locator(".editor button").last.click()
                page.wait_for_url(url+"/stops/")
                page.goto(url+"/tripreport/?group=client")
                assert "Highest outstanding" in page.inner_text("main")
                page.goto(url+"/live/")
                page.locator('main a[href="/requests/new/"]').click()
                assert page.locator('#choices-origin option[value="Port test"]').count()==1
                assert page.locator('#choices-destination option[value="Port test"]').count()==0
                page.fill('#id_origin','Port test')
                page.fill('#id_destination','Depot')
                click('Save draft')
                row=page.locator('.run').filter(has_text="Port test")
                row.get_by_text("Approve",exact=True).click()
                row.get_by_text("Assign",exact=True).click()
                assert page.input_value("#id_origin")=="Port test"
                page.select_option("#category-filter","AC")
                page.select_option("#id_vehicle",index=1)
                page.select_option("#id_driver",index=1)
                page.select_option("#rate","0")
                assert page.input_value("#id_base_fare")=="300.00"
                assert page.input_value("#id_per_km")=="10.00"
                page.screenshot(path=str(base)+"/assign20.png",full_page=True)
                click("Assign trip")
                click("Start trip")
                page.fill("#id_start_km","200")
                click("Confirm start")
                click("Complete trip")
                page.fill("#id_end_km","220")
                assert "500.00" in page.inner_text("#total")
                click("Confirm complete")
                page.locator('main a[href*="receipts/new"]').click()
                assert page.locator("#id_trip").is_disabled()
                assert "Amount due ₹500.00" in page.inner_text("main")
                page.select_option("#id_method","Cash")
                assert page.locator("#id_payment_account option:disabled").count()==1
                page.select_option("#id_method","UPI")
                page.select_option("#id_payment_account",index=1)
                page.fill("#id_reference","PAY-DEMO-13")
                page.set_input_files("#id_proof",dict(name="proof.pdf",mimeType="application/pdf",buffer=b"%PDF-1.7\n%%EOF"))
                page.screenshot(path=str(base)+"/collection20.png",full_page=True)
                click("Save receipt")
                page.locator('main a[href$="/print/"]').click()
                assert '500.00' in page.inner_text("main")
                page.screenshot(path=str(base)+"/payment20.png",full_page=True)
                with page.expect_download() as dl:
                    click("Download payment proof")
                assert Path(dl.value.path()).read_bytes().startswith(b"%PDF")
                click("View trip")
                click("Close trip")
                click("Confirm close")
                assert "CLOSED" in page.inner_text("main").upper()
                print("Mobile dispatch and receipt passed",flush=True)
                for kind,ref in [("Return","TEST-RETURN"),("Transfer","TEST-TRANSFER")]:
                    page.goto(url+"/movements/new/")
                    page.select_option("#id_kind",kind)
                    page.fill("#id_reference",ref)
                    page.select_option("#id_item",label="P02 · Tyre · Central depot")
                    page.fill("#id_quantity","1")
                    if kind=="Return":
                        page.select_option("#id_original_issue",index=1)
                    else:
                        page.select_option("#id_destination",label="BR-TYRE · Tyre · Branch")
                    page.screenshot(path=str(base)+"/"+kind+"20.png",full_page=True)
                    click("Save movement")
                    page.wait_for_url("**/movements/")
                    assert ref in page.inner_text("main")
                print("Stock return and transfer passed",flush=True)
            else:
                assert 'Ravi (Demo)' not in page.inner_text('main')
                assert 'Clients & plans' in page.inner_text('aside')
            print('demo' if demo else 'real', 'passed')
            b.close()
    finally:
        s.terminate(force=True)

subprocess.run([py,"manage.py","checkbooks"],env=dict(os.environ,DATABASE_PATH=str(base/"EagleFleetPracticeV25"/"fleet.sqlite3")),check=True)
