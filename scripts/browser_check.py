from playwright.sync_api import sync_playwright
from pathlib import Path
import os, django,sys
sys.path.insert(0,os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE','eagle.settings')
django.setup()
from fleet.models import *
from django.contrib.auth.models import User
from datetime import timedelta
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
import secrets
class UI(StaticLiveServerTestCase):
    def test_appearance_and_navigation(self):
        from fleet.demo import seed
        seed()
        password=secrets.token_hex(20)
        user=User.objects.create_superuser("design",password=password)
        MobileProfile.objects.create(employee=Employee.objects.get(code="E001"),user=user,site=Site.objects.first())
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path="/usr/bin/chromium")
            page=browser.new_page(viewport={"width":360,"height":740},reduced_motion="reduce")
            page.set_default_timeout(6000)
            errors=[]
            page.on("pageerror",lambda e: errors.append(str(e)))
            base=self.live_server_url
            page.goto(base+"/vehicles/new/")
            page.fill("#id_username","design")
            page.fill("#id_password","wrong")
            page.get_by_role("button",name="Sign in").click()
            page.wait_for_selector(".errorlist")
            page.fill("#id_password",password)
            page.get_by_role("button",name="Sign in").click()
            page.fill("#id_registration","SAVE-ME")
            page.click("#appearanceButton")
            page.select_option("#displayMode","dark")
            page.select_option("#typeSize","large")
            page.check("#solidPanels")
            for palette in ("Ocean","Indigo","Amber","Forest"):
                page.select_option("#palette",palette)
                assert page.locator("body.dark.solid.large."+palette).count()==1
                assert page.evaluate("document.querySelector('#appearance').scrollWidth<=document.querySelector('#appearance').clientWidth")
            page.keyboard.press("Escape")
            assert page.input_value("#id_registration")=="SAVE-ME"
            for width in (320,360,768,1024,1366):
                page.set_viewport_size({"width":width,"height":800})
                for route in ("","owner","fleet","vehicles","vehicles/new","hrm","mobileattendance","inventory","finance","trips/new"):
                    page.goto(base+"/"+(route+"/" if route else ""))
                    page.evaluate("document.fonts.ready")
                    assert page.evaluate("Array.from(document.fonts).some(f=>f.family==='Inter' && f.status==='loaded')")
                    assert page.locator("body.dark.solid.large.Forest").count()==1
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),(width,route)
            page.set_viewport_size({"width":360,"height":800})
            page.goto(base+"/hrm/")
            page.fill(".toolbox input","test no results")
            assert page.locator(".toolbox p").is_visible()
            page.fill(".toolbox input","mobile attendance")
            page.keyboard.press("Enter")
            page.wait_for_url("**/mobileattendance/")
            page.click("#appearanceButton")
            page.select_option("#displayMode","auto")
            for scheme in ("dark","light"):
                page.emulate_media(color_scheme=scheme)
                page.wait_for_selector("body.dark" if scheme=="dark" else "body:not(.dark)")
            page.click("#restoreStyle")
            page.click("button[aria-label='Close appearance']")
            assert page.locator("body.solid,body.large,body.Forest,body.dark").count()==0
            page.goto(base+"/vehicles/")
            assert page.locator('td[data-label="Registration"]').first.is_visible()
            assert not errors,errors
            browser.close()

    def test_android_webview_contract(self):
        """Exercise the actual JS strings evaluated by MainActivity against Django HTML."""
        import re
        from fleet.demo import seed
        seed()
        password=secrets.token_hex(20)
        owner=User.objects.create_superuser("android",password=password)
        worker=Employee.objects.get(code="E001")
        Timesheet.objects.filter(employee=worker,date=localdate()).delete()  # Seed includes a manual punch.
        MobileProfile.objects.create(employee=worker,user=owner,site=Site.objects.first())
        PaymentAccount.objects.filter(method="UPI").update(upi_id="example@test")
        trip=Trip.objects.filter(status="Completed").first()
        source=Path("android/src/in/eaglecontractors/shift/MainActivity.java").read_text()
        scripts=re.findall(r'view.evaluateJavascript\("([^"]+)"',source)
        pay,printing,duty=scripts
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path="/usr/bin/chromium")
            page=browser.new_page(user_agent="Android EagleShift/1",viewport=dict(width=360,height=800),
                permissions=["geolocation"],geolocation=dict(latitude=17,longitude=78,accuracy=5))
            page.set_default_timeout(6000)
            base=self.live_server_url
            page.goto(base+"/?overview=1")
            page.fill("#id_username","android")
            page.fill("#id_password",password)
            page.get_by_role("button",name="Sign in").click()
            page.wait_for_selector(".launch")
            assert set(page.locator(".launch a").evaluate_all("els=>els.map(a=>a.pathname)"))=={
                "/fleet/","/hrm/","/inventory/","/finance/"}
            page.goto(base+f"/trips/{trip.pk}/sheet/")
            page.locator("summary",has_text="Collect").click()
            page.select_option("#collectAccount",index=1)
            page.wait_for_selector("#collectPreview canvas")
            page.locator("#collectPreview canvas").screenshot(path="/tmp/eagle-qr22.png")
            page.goto(base+"/payslips/")
            page.evaluate(printing+";void 0")
            assert page.evaluate("typeof document.querySelector('main form[method=post]').onsubmit")=="function"
            page.locator("input[name=selected]").first.check()
            csrf,selected=page.evaluate(pay).split(":")
            result=page.request.post(base+"/payslips/",headers={"X-CSRFToken":csrf},form={"selected":selected})
            assert result.ok and result.body().startswith(b"%PDF")
            page.goto(base+"/mobileattendance/")
            assert page.evaluate(duty).startswith(f"{owner.pk}-{worker.pk}:1:0:")
            page.click("#locate")
            page.click("#submitArrival")
            page.wait_for_selector("#dutyState")
            person,required,shift,csrf=page.evaluate(duty).split(":")
            assert person==f"{owner.pk}-{worker.pk}" and required=="1" and int(shift)>0
            endpoint=base+f"/mobileattendance/{shift}/track/"
            payload={"state":"No fix","points":[]}
            assert page.request.post(endpoint,data=payload).status==403
            assert page.request.post(endpoint,data=payload,headers={"X-CSRFToken":csrf}).status==204
            assert page.inner_text("#dutyState")=="Pending"
            page.context.set_offline(True)
            page.wait_for_selector('#dutyState:text("Offline")')
            assert "Offline" in page.inner_text("#recentState")
            page.context.set_offline(False)
            page.wait_for_selector('#dutyState[data-state="Pending"]')
            assert page.inner_text("#recentState")=="Pending"
            browser.close()

    def test_ui(self):
        pword=secrets.token_hex(20)
        User.objects.create_superuser("owner",password=pword)
        v=Vehicle.objects.create(registration="DEMO 01",model="Tipper",category="AC")
        d=Driver.objects.create(name="Demo driver",phone="1234",licence="D01",expiry=localdate()+timedelta(days=5))
        Trip.objects.create(vehicle=v,driver=d,origin="Hyderabad",destination="Vijayawada",status="On road")
        Maintenance.objects.create(vehicle=v,work="Oil change",due=localdate(),status="Scheduled")
        Rate.objects.create(name="Local",base_fare=500,per_km=10)
        AdditionalService.objects.create(name="Parking",charges=55)
        site=Site.objects.create(name="Office",latitude=17,longitude=78)
        employee=Employee.objects.create(code="DEMO",name="Sample",department=Department.objects.create(name="Field"),designation="Driver")
        MobileProfile.objects.create(employee=employee,user=User.objects.get(username="owner"),site=site,require_selfie=True)
        Expense.objects.create(vehicle=v,category="Toll",review="Approved",amount=300)
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
            page=browser.new_page(permissions=['geolocation','camera'],geolocation={'latitude':17,'longitude':78,'accuracy':5})
            page.set_default_timeout(5000)
            base=self.live_server_url
            page.goto(base)
            page.fill('#id_username','owner')
            page.fill('#id_password',pword)
            page.click('button')
            page.wait_for_selector('h1:text("Welcome, owner")')
            page.click("#contrast")
            assert page.locator("body.solid").count()==1
            page.click("#contrast")
            page.click(".range a:text('14 days')")
            assert page.locator(".axis a").count()==14
            page.locator(".axis a").last.click()
            page.wait_for_url("**/trips/?start=*")
            page.keyboard.press("Control+k")
            page.fill("#finder input","payslips")
            page.keyboard.press("Enter")
            page.wait_for_url("**/payslips/")
            page.goto(base+"/vehicles/new/")
            page.fill("#id_registration","CHECK99")
            page.fill("#id_model","Van")
            page.fill("#id_Insurance-expiry",str(localdate()))
            page.set_input_files("#id_Insurance-scan",dict(name="test.pdf",mimeType="application/pdf",buffer=b"%PDF-1.7\n%%EOF"))
            page.get_by_role("button",name="Save vehicle").click()
            page.wait_for_url("**/vehicles/")
            page.locator(".bell").click()
            page.locator(".row").filter(has_text="CHECK99").locator("a").click()
            with page.expect_download() as download:
                page.get_by_text("Download PDF").click()
            assert Path(download.value.path()).read_bytes().startswith(b"%PDF")
            page.goto(base+'/trips/new/')
            page.select_option('#id_vehicle',str(v.pk))
            page.select_option('#category-filter','Non AC')
            assert not page.input_value('#id_vehicle')
            page.select_option('#category-filter','AC')
            page.select_option('#id_vehicle',str(v.pk))
            page.select_option('#rate','0')
            assert page.input_value('#id_per_km')=='10.00'
            page.click("button.service-choice")
            assert page.input_value("#id_services")=="Parking"
            assert "555.00" in page.inner_text("#preview")
            page.click("button.service-choice")
            assert not page.input_value("#id_services")
            assert page.input_value("#id_service_charges")=="0.00"
            page.fill("#id_manual_distance","0.50")
            page.fill("#id_per_km","2.01")
            assert "501.01" in page.inner_text("#preview")
            page.fill("#id_fare_override","420")
            assert "420.00" in page.inner_text("#preview")
            page.goto(base+f'/employees/{employee.pk}/id/')
            page.set_input_files('input[name=portrait]', 'static/fleet-192.png')
            page.click('#savePhoto')
            page.wait_for_selector('#portrait img[src="photo/"]')
            page.goto(base+'/myid/')
            page.wait_for_function("document.querySelector('#portrait img')?.naturalWidth===320")
            assert page.locator('#photoForm').count()==0
            page.goto(base+f'/employees/{employee.pk}/id/')
            page.click('[value=remove]')
            page.wait_for_selector('#portrait:text("SA")')
            page.goto(base+'/sites/new/')
            page.click('#myLocation')
            page.wait_for_function("document.querySelector('#id_latitude').value==='17.000000'")
            assert page.input_value('#id_longitude')=='78.000000'
            page.goto(base+'/checkins/')
            for field,obj in [('driver',d),('site',site)]:
                page.select_option('#id_'+field,str(obj.pk))
            page.select_option('#id_shift','Day')
            page.click('#locate')
            page.click('#snap')
            page.get_by_text("Capture",exact=True).click()
            page.click('#submitArrival')
            page.wait_for_selector('a:text("View photo")')
            page.get_by_text('Check out',exact=True).click()
            page.goto(base+'/mobileattendance/')
            page.click("#locate")
            page.wait_for_selector('#state:text("Take a selfie")')
            assert page.locator("#submitArrival").is_disabled()
            page.click("#snap")
            page.get_by_text("Capture",exact=True).click()
            page.click("#snap")
            page.wait_for_selector('#snap:text("Capture")')
            assert page.locator("#submitArrival").is_disabled()
            page.get_by_text("Cancel camera",exact=True).click()
            assert page.locator("#submitArrival").is_enabled()
            page.click("#discard")
            assert page.locator("#submitArrival").is_disabled()
            page.click("#snap")
            page.get_by_text("Capture",exact=True).click()
            page.click("#submitArrival")
            page.wait_for_selector('#dutyState')
            for signal,expected in [('Sharing','Present'),('GPS off','Pending'),('Sharing','Present')]:
                assert page.evaluate("""async state=>{
                    const id=document.querySelector('#arrival input[name=close]').value;
                    const csrf=document.querySelector('#arrival input[name=csrfmiddlewaretoken]').value;
                    const points=state==='Sharing'?[{time:Date.now(),latitude:17,longitude:78,accuracy:5}]:[];
                    return (await fetch('/mobileattendance/'+id+'/track/',{method:'POST',
                        headers:{'X-CSRFToken':csrf,'Content-Type':'application/json'},
                        body:JSON.stringify({state,points})})).status;
                }""",signal)==204
                page.reload()
                assert page.inner_text('#dutyState')==expected
            page.click('#locate')
            page.get_by_text("Check out",exact=True).click()
            page.wait_for_selector("main >> text=0.00 h")
            page.get_by_text("My day route →",exact=True).click()
            page.wait_for_selector("#routeMap.leaflet-container")
            assert page.inner_text("#gapCount").strip().startswith("· Gaps")
            page.check("#refreshRoute")
            assert "refresh=1" in page.url
            page.uncheck("#refreshRoute")
            page.goto(base+'/ledger/')
            page.get_by_text('Post',exact=True).click()
            page.wait_for_selector('summary:text("Reverse")')
            page.goto(base+"/transactions/new/")
            page.select_option("#id_kind","Expense")
            page.fill("#id_head","Parking")
            page.select_option("#id_account","Cash")
            page.fill("#id_amount","123.45")
            page.fill("#id_reference","DAY-002")
            page.get_by_role("button",name="Save draft").click()
            page.wait_for_selector("td:text('Draft')")
            page.goto(base+"/orchestration/?status=Draft&q=DAY-002")
            page.get_by_text("Post",exact=True).click()
            page.wait_for_url("**/ledger/")
            page.goto(base+"/ledger/?account=Cash")
            assert "DAY-002" in page.inner_text("main")
            page.goto(base+"/tripreport/?route=1")
            page.locator(".print-columns summary").click()
            page.locator(".print-columns input").first.uncheck()
            assert not page.locator("#tripRegister th").first.is_visible()
            from fleet.views import modules
            routes=sorted(set(page.locator("nav a").evaluate_all("links=>links.map(a=>a.pathname.split('/')[1])"))-{'','admin'})
            routes += [key+'/new' for key in modules]+['requests/new','mobileattendance/routes','']
            print('Checking',len(routes),'pages per viewport',flush=True)
            errors=[]
            page.on("pageerror",lambda error:errors.append(str(error)))
            for width in (390,1366):
                page.set_viewport_size({'width':width,'height':900})
                for route in routes:
                    assert page.goto(base+'/'+(route+'/' if route else '')).ok,route
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),route
                page.screenshot(animations="disabled",path=f"{os.getenv('EAGLE_SCREENSHOTS', '/workspace')}/Eagle-{width}.png",full_page=True)
                if width==390:
                    page.click('#toggleMenu')
                    page.click('nav summary:text("Finance")')
                    page.click('nav a:text("General ledger")')
                    assert 'ledger' in page.url
            assert not errors,errors
            browser.close()
    def test_loading_motion_and_review(self):
        """Record render timings, check motion preferences and delay a real navigation."""
        from fleet.demo import seed
        import io, statistics, tempfile
        from PIL import Image
        from django.utils.timezone import now
        seed()
        user=User.objects.create_superuser("motion_owner")
        employee=Employee.objects.get(code="E001")
        profile=MobileProfile.objects.create(employee=employee,user=user,site=Site.objects.first())
        EmployeePortrait.objects.create(employee=employee,image=Path('static/fleet-192.png').read_bytes())
        buf=io.BytesIO()
        Image.new("RGB",(240,180),"teal").save(buf,format="JPEG")
        MobileShift.objects.create(profile=profile,employee=employee,user=user,site=profile.site,
            status="Pending",distance=105,radius=100,accuracy=6,arrived=now(),photo=buf.getvalue())
        self.client.force_login(user)
        base=self.live_server_url
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path="/usr/bin/chromium")
            # The worker proxies navigations. This probe must be able to hold
            # the HRM response for inspection before committing the next page.
            page=browser.new_page(reduced_motion="no-preference",service_workers="block")
            page.set_default_timeout(6000)
            page.context.add_cookies([dict(name=k,value=v.value,url=base) for k,v in self.client.cookies.items()])
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.add_init_script("""window.motion={times:[],names:[],shift:0}
                document.addEventListener('animationstart',e=>motion.names.push(e.animationName))
                new PerformanceObserver(list=>{
                    for(const e of list.getEntries())if(!e.hadRecentInput)motion.shift+=e.value
                }).observe({type:'layout-shift',buffered:true})
                addEventListener('DOMContentLoaded',()=>requestAnimationFrame(function sample(t){
                    motion.times.push(t)
                    if(motion.times.length<160)requestAnimationFrame(sample)
                }))""")
            for width in (390,1366):
                page.set_viewport_size(dict(width=width,height=850))
                page.goto(base+"/?overview=1")
                page.wait_for_function("motion.times.length>=40 && motion.names.includes('draw')")
                m=page.evaluate("""()=>({...motion,paint:performance.getEntriesByName('first-contentful-paint')[0].startTime})""")
                gaps=[b-a for a,b in zip(m["times"],m["times"][1:])]
                print(f"Overview {width}px, first content {m['paint']:.0f} ms, median frame interval {statistics.median(gaps):.1f} ms, intervals >50ms {sum(d>50 for d in gaps)}/{len(gaps)}, layout shift {m['shift']:.4f}",flush=True)
                assert "enter" in m["names"]
                if width==390:
                    page.click("#toggleMenu")
                    page.wait_for_function("motion.names.includes('open-menu')")
                    page.keyboard.press("Escape")
                    page.wait_for_selector("#scrim",state="hidden")
                page.click("#appearanceButton")
                page.wait_for_selector("#appearance[open]")
                page.keyboard.press("Escape")
                page.goto(base+"/shiftreview/")
                page.wait_for_function("""()=>{let imgs=[...document.querySelectorAll('.photo-pair img')];
                    return imgs.length===2 && imgs.every(i=>i.naturalWidth>0)}""")
                rects=page.locator(".photo-pair img").evaluate_all("imgs=>imgs.map(i=>i.getBoundingClientRect().toJSON())")
                assert abs(rects[0]['top']-rects[1]['top'])<1 and rects[0]['right']<rects[1]['left']
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                page.screenshot(path=f"{os.getenv('EAGLE_SCREENSHOTS',tempfile.gettempdir())}/review24-{width}.png",animations="disabled")
            page.route("**/shiftreview/*/photo/",lambda r:r.abort())
            page.reload()
            page.wait_for_selector(".photo-pair div:text('Photo unavailable')")
            page.goto(base+"/?overview=1")
            def slow(route):
                import time
                time.sleep(0.65)
                route.continue_()
            page.route("**/hrm/",slow)
            for mode,effect in (("no-preference","page-wait"),("reduce","none")):
                page.emulate_media(reduced_motion=mode)
                page.goto(base+"/?overview=1")
                page.evaluate("""()=>{
                    sessionStorage.removeItem('loadingState')
                    sessionStorage.removeItem('noticeState')
                    const bar=document.querySelector('#pageLoad')
                    new MutationObserver(()=>{
                        if(!bar.hidden){
                            sessionStorage.setItem('loadingState',getComputedStyle(bar,'::before').animationName)
                            const notice=document.querySelector('#loadNotice')
                            sessionStorage.setItem('noticeState',notice.innerText.trim()+':'+
                                getComputedStyle(notice.querySelector('.load-road')).animationName)
                        }
                    }).observe(bar,{attributes:true,attributeFilter:['hidden']})
                }""")
                page.click(".launch a.hrm")
                page.wait_for_url("**/hrm/")
                assert page.evaluate("sessionStorage.getItem('loadingState')")==effect
                assert page.evaluate("sessionStorage.getItem('noticeState')")=='Loading HRM…:'+('road' if mode=='no-preference' else 'none')
                assert page.locator("#pageLoad").is_hidden()
                assert page.locator("#loadNotice").is_hidden()
                if mode=="reduce":
                    page.click("#appearanceButton")
                    page.wait_for_timeout(220)
                    assert not page.evaluate('motion.names')
            assert not errors,errors
            browser.close()

    def test_loading_feedback(self):
        from fleet.demo import seed
        seed()
        user=User.objects.create_superuser("loader")
        MobileProfile.objects.create(employee=Employee.objects.get(code="E001"),user=user,site=Site.objects.first())
        self.client.force_login(user)
        base=self.live_server_url
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path="/usr/bin/chromium")
            for native in (False,True):
                options={"user_agent":"Android EagleShift/1"} if native else {}
                page=browser.new_page(viewport={"width":360,"height":760},**options)
                page.set_default_timeout(6000)
                page.context.add_cookies([dict(name=k,value=v.value,url=base) for k,v in self.client.cookies.items()])
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto(base+"/transactions/new/")
                # Dispatch an event without submitting data, keeping the loading UI visible.
                def submit(button):
                    page.locator(button).first.evaluate("""button=>button.form.dispatchEvent(
                      new SubmitEvent('submit',{bubbles:true,cancelable:true,submitter:button}))""")
                submit("button[name=draft]")
                page.wait_for_selector("#loadNotice:visible")
                assert page.inner_text("#loadNotice").strip()=="Saving draft…"
                assert page.locator("#pageLoad").is_visible()!=native
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                page.keyboard.press("Escape")
                assert page.locator("#loadNotice").is_hidden()
                submit("button[name=post]")
                page.evaluate("dispatchEvent(new Event('pagehide'))")
                page.wait_for_timeout(300)
                assert page.locator("#loadNotice").is_hidden()
                page.goto(base+"/vehicles/new/")
                page.set_input_files("#id_Insurance-scan",dict(name="example.pdf",mimeType="application/pdf",buffer=b"%PDF-1.7"))
                submit("main article form button:not([type=button])")
                page.wait_for_selector("#loadNotice:visible")
                assert page.inner_text("#loadNotice").strip()=="Uploading files…"
                page.evaluate("dispatchEvent(new Event('offline'))")
                assert page.locator("#loadNotice").is_hidden()
                page.goto(base+"/tripreport/")
                submit("button[name=csv]")
                page.wait_for_timeout(300)
                assert page.locator("#loadNotice").is_hidden()
                page.goto(base+"/mobileattendance/")
                page.evaluate("""()=>{
                    navigator.geolocation.getCurrentPosition=(_,failure)=>window.deny=()=>failure({code:1})
                    navigator.mediaDevices.getUserMedia=()=>new Promise(()=>{})
                }""")
                page.click("#locate")
                page.wait_for_selector('#locate[aria-busy=true]')
                page.evaluate("deny()")
                assert page.locator("#locate").get_attribute("aria-busy") is None
                page.click("#snap")
                page.wait_for_selector('#snap[aria-busy=true]')
                page.click("#discard")
                assert page.locator("#snap").get_attribute("aria-busy") is None
                assert not errors,errors
                page.close()
            browser.close()

    def test_staff(self):
        from django.contrib.auth.models import Group
        from fleet.demo import seed

        seed()
        pw=secrets.token_hex(20)
        worker=User.objects.create_user("sample",password=pw)
        emp=Employee.objects.create(name="Demo Operator",code="E15",department=Department.objects.first(),designation="Dispatcher")
        MobileProfile.objects.create(employee=emp,user=worker,site=Site.objects.first())
        reviewer=User.objects.create_user("reviewer",password=pw)
        reviewer.groups.add(Group.objects.get(name="Eagle Mobile HR"))
        reviewer.groups.add(Group.objects.get(name="Eagle Employee Locations"))
        reviewer.groups.add(Group.objects.get(name="Eagle Leave Approvals"))
        requester=User.objects.create_user("requester",password=pw)
        requester.groups.add(Group.objects.get(name="Eagle Leave Requests"))
        requester.groups.add(Group.objects.get(name="Eagle HRM"))
        member=Employee.objects.get(code="E001")
        with sync_playwright() as p:
            b=p.chromium.launch(executable_path='/usr/bin/chromium')
            def login(person,path):
                page=b.new_page(viewport=dict(width=390,height=844),reduced_motion="reduce",permissions=['geolocation'],geolocation={'latitude':17.002,'longitude':78,'accuracy':5})
                page.set_default_timeout(5000)
                page.goto(self.live_server_url+path)
                page.fill('#id_username',person)
                page.fill('#id_password',pw)
                page.click('button')
                page.wait_for_url('**'+path)
                return page
            page=login('sample','/mobileattendance/')
            page.click('a.id-summary')
            page.wait_for_url('**/myid/')
            assert 'Demo Operator' in page.inner_text('.staff-card')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.locator('.staff-card').screenshot(path=f"{os.getenv('EAGLE_SCREENSHOTS','/tmp')}/employee-id19.png")
            page.emulate_media(media='print')
            assert page.locator('.staff-card').is_visible() and not page.locator('.id-tools').is_visible()
            assert page.pdf().startswith(b'%PDF')
            page.emulate_media(media='screen')
            page.goto(self.live_server_url+'/mobileattendance/')
            page.context.clear_permissions()
            page.click('#locate')
            page.wait_for_selector('#state:text("Location denied")')
            assert page.locator('#submitArrival').is_disabled()
            page.context.grant_permissions(['geolocation'])
            page.click("#locate")
            page.wait_for_selector('#submitArrival:enabled')
            page.click("#submitArrival")
            page.click('#shareStart')
            page.wait_for_selector('#shareState:text("Sharing · updated")')
            r=login('reviewer','/locations/')
            r.wait_for_selector('#points button:text("Demo Operator")')
            assert r.locator('#geoMap .leaflet-overlay-pane path').count()>=2
            assert r.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.bring_to_front()
            page.click('#shareStop')
            page.wait_for_selector('#shareState:text("Sharing stopped")')
            r.reload()
            r.wait_for_selector('#geoState:text("0 employees sharing")')
            assert page.locator('#submitArrival').is_disabled()
            page.click('#locate')
            page.get_by_text('Check out',exact=True).click()
            page.wait_for_selector('main >> text=Pending')
            r.goto(self.live_server_url+'/shiftreview/')
            r.fill('[name=reason]','Field duty')
            assert r.evaluate('document.documentElement.scrollWidth<=innerWidth')
            r.get_by_role('button',name='Approve',exact=True).click()
            r.wait_for_selector('main >> text=No matching shifts')
            page.reload()
            assert 'Approved' in page.inner_text('main')
            hr=login("requester","/credits/")
            hr.get_by_text("Create leave credit request").click()
            hr.select_option("#id_employee", str(member.pk))
            hr.select_option("#id_kind","Comp Off")
            hr.fill("#id_reason","Emergency duty")
            hr.get_by_text("Submit request",exact=True).click()
            hr.wait_for_selector("main >> text=Emergency duty")
            r.goto(self.live_server_url+"/credits/")
            r.fill("[name=decision]","Reviewed")
            r.get_by_role("button",name="Approve",exact=True).click()
            r.wait_for_selector("main >> text=Approved credits")
            assert "Reviewed" in r.inner_text("main")
            assert r.evaluate("document.documentElement.scrollWidth<=innerWidth")
            hr.goto(self.live_server_url+"/monthlyhours/")
            hr.fill("#id_target","160")
            hr.fill("#id_factor","1.5")
            hr.fill("#id_day","8")
            hr.get_by_text("Load report",exact=True).click()
            hr.wait_for_selector("main td:text('E001')")
            with hr.expect_download() as report:
                hr.get_by_text("Export CSV",exact=True).click()
            assert "Ravi" in Path(report.value.path()).read_text()
            b.close()

from django.test.runner import DiscoverRunner
import unittest
if __name__=='__main__':
    runner=DiscoverRunner()
    runner.setup_test_environment()
    db=runner.setup_databases()
    try:
        result=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(UI))
        sys.exit(not result.wasSuccessful())
    finally:
        runner.teardown_databases(db)
