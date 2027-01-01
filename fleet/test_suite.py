from django.contrib.auth.models import User, Group
from django.test import TestCase
from django.utils.timezone import localdate
from .demo import seed
from .models import Company, Item, Movement, Vehicle, Posting, Transaction, Payroll, Leave


class SuiteTest(TestCase):
    def setUp(self):
        seed()
        self.client.force_login(User.objects.create_superuser("demo"))

    def test_navigation(self):
        self.assertContains(self.client.get("/calendar/"),"Ravi")
        self.assertContains(self.client.get("/daybook/"),"Rental")
        for path in ("fleet","hrm","inventory","finance"):
            self.assertContains(self.client.get("/"),f'href="/{path}/"')
            self.assertEqual(self.client.get(f"/{path}/").status_code,200)
        for path in ("departments","employees","timesheets","leaves","payroll","warehouses",
                     "suppliers","items","movements","transactions"):
            for suffix in ("","new/","?csv=1"):
                self.assertEqual(self.client.get(f"/{path}/{suffix}").status_code,200)

    def test_stores(self):
        user=User.objects.create_user("stores")
        user.groups.add(Group.objects.get(name="Eagle Stores"))
        self.client.force_login(user)
        self.assertEqual(self.client.get("/inventory/").status_code,200)
        for path in ("hrm","payroll","finance","ledger","transactions"):
            self.assertEqual(self.client.get(f"/{path}/").status_code,403)
        Company.objects.update(inventory=False)
        self.assertEqual(self.client.get("/movements/new/").status_code,403)
        self.assertNotContains(self.client.get("/"),"Inventory Management")

    def test_issue(self):
        item=Item.objects.get(sku="P02")
        data=dict(reference="issue",item=item.pk,date=localdate(),kind="Issue",
                  quantity=3,vehicle=Vehicle.objects.first().pk)
        self.assertContains(self.client.post("/movements/new/",data),"Insufficient stock")
        data["quantity"]=2
        self.assertEqual(self.client.post("/movements/new/",data).status_code,302)
        self.assertEqual(item.available,0)
        self.assertEqual(self.client.get(f"/movements/{Movement.objects.last().pk}/").status_code,403)

    def test_manual_entry(self):
        data=dict(reference="fuel-01",date=localdate(),kind="Expense",head="Fuel",account="Bank",amount="550.50")
        for status in (302,200):
            self.assertEqual(self.client.post("/transactions/new/",data).status_code,status)
        entry=Posting.objects.get(reference="fuel-01")
        self.assertEqual((entry.credit,entry.debit),("Bank","Expense · Fuel"))
        self.assertContains(self.client.get("/finance/"),"-550.50")
        self.client.post("/ledger/",dict(kind="reverse",id=entry.pk,reason="Correction"))
        self.assertContains(self.client.get("/finance/"),"Posted net<b>₹0.00")

    def test_upi_collection(self):
        from .models import Trip,Receipt,PaymentAccount
        from urllib.parse import urlsplit,parse_qs
        from django.core.exceptions import ValidationError
        trip=Trip.objects.filter(status="Completed").first()
        path=f"/trips/{trip.pk}/sheet/"
        self.assertNotContains(self.client.get(path),"upi://pay")
        account=PaymentAccount.objects.get(method="UPI")
        account.upi_id="fake@bank&am=1"
        with self.assertRaises(ValidationError):
            account.full_clean()
        account.upi_id="example@test"
        account.full_clean()
        account.save()
        before=Receipt.objects.count()
        response=self.client.get(path)
        self.assertContains(response,"upi://pay?")
        uri=response.context["collection_options"][0][1]
        params=parse_qs(urlsplit(uri).query)
        self.assertEqual(params["am"],["3000.00"])
        self.assertEqual(params["pa"],[account.upi_id])
        self.assertEqual(Receipt.objects.count(),before)
        account.active=False
        account.save()
        self.assertNotContains(self.client.get(path),"upi://pay")

    def test_transaction_filters(self):
        entry=dict(reference="t22",date=localdate(),kind="Expense",head="Test",account="Bank",amount="23")
        self.assertEqual(self.client.post("/transactions/new/",entry).status_code,302)
        def report(kind,state):
            return self.client.get("/transactions/",dict(kind=kind,state=state,csv="1"))
        self.assertContains(report("Expense","Posted"),"t22")
        self.assertNotContains(report("Revenue","Posted"),"t22")
        self.client.post("/ledger/",dict(kind="reverse",id=Posting.objects.get(reference="t22").pk,reason="Void"))
        self.assertNotContains(report("Expense","Posted"),"t22")
        self.assertContains(report("Expense","Reversed"),"t22")

    def test_people(self):
        leave=Leave.objects.get()
        data=dict(employee=leave.employee_id,date=leave.date,until=leave.until,reason="Holiday",status="Approved")
        self.assertContains(self.client.post("/leaves/new/",data),"overlapping leave")
        pay=Payroll.objects.first()
        data=dict(employee=pay.employee_id,date=pay.date,basic=1000,allowance=50,deductions=200,
                  advance_recovery=100,status="Paid")
        url=f"/payroll/{pay.pk}/"
        self.assertEqual(self.client.post(url,data).status_code,302)
        pay.refresh_from_db()
        self.assertEqual(pay.net,750)
        self.assertEqual(self.client.get("/owner/").context["net"],5750)
        self.assertEqual(self.client.post(url,data).status_code,409)

    def test_statement_and_weighted_cost(self):
        item=Item.objects.get(sku="P02")
        data=dict(reference="new",item=item.pk,date=localdate(),kind="Receive",
                  quantity=2,unit_cost=250,supplier=item.movement_set.first().supplier_id)
        self.assertEqual(self.client.post("/movements/new/",data).status_code,302)
        issue=dict(reference="out",item=item.pk,date=localdate(),kind="Issue",
                   quantity=1,vehicle=Vehicle.objects.first().pk)
        self.assertEqual(self.client.post("/movements/new/",issue).status_code,302)
        entry=Posting.objects.get(reference="out")
        self.assertEqual(entry.amount,500)
        self.assertEqual(self.client.post("/ledger/",dict(kind="reverse",id=entry.pk,reason="test")).status_code,409)
        self.assertEqual(self.client.get("/owner/").context["net"],6000)
        report=self.client.get("/statement/",dict(account="Bank",date=localdate(),closing=-4400))
        self.assertEqual(report.context["total"],report.context["right"])
        self.assertEqual(report.context["variance"],0)

    def test_login_limit(self):
        self.client.logout()
        for _ in range(12):
            self.assertEqual(self.client.post("/login/",{}).status_code,200)
        self.assertEqual(self.client.post("/admin/login/",{}).status_code,429)

    def test_audit_private_pages_and_permissions(self):
        from django.test import Client
        from .models import AuditEvent
        csrf=Client(enforce_csrf_checks=True)
        csrf.force_login(User.objects.get(username="demo"))
        self.assertEqual(csrf.post("/departments/new/",{"name":"Finance"}).status_code,403)
        self.assertEqual(self.client.post("/departments/new/",{"name":"Finance"}).status_code,302)
        event=AuditEvent.objects.get(entity="Department")
        self.assertEqual((event.actor,event.action),("demo","Create"))
        response=self.client.get("/history/",{"actor":"demo","start":localdate()})
        self.assertContains(response,"Department")
        self.assertIn("no-store",response["Cache-Control"])
        self.client.force_login(User.objects.create_user("ordinary"))
        for path in ["history","statement","ledger","payroll","clients","branding","owner"]:
            self.assertEqual(self.client.get(f"/{path}/").status_code,403)

    def test_unpriced_history_and_invalid_account(self):
        from .models import Expense
        item=Item.objects.get(sku="P02")
        Movement.objects.filter(item=item,kind="Receive").update(journal=None)
        data=dict(reference="test",item=item.pk,date=localdate(),kind="Issue",
                  quantity=1,vehicle=Vehicle.objects.first().pk)
        self.assertContains(self.client.post("/movements/new/",data),"Unvalued stock")
        self.assertEqual(item.available,2)
        self.assertNotIn("Inventory",dict(Expense._meta.get_field("payment_account").choices))

    def test_internal_reconciliation(self):
        from io import StringIO
        from django.core.management import call_command, CommandError
        call_command("checkbooks",stdout=StringIO())
        Posting.objects.filter(reference="OUT-1").update(amount="1499.99")
        with self.assertRaisesMessage(CommandError,"source mismatch"):
            call_command("checkbooks",stdout=StringIO())

    def test_production_headers(self):
        from django.test import override_settings
        with override_settings(SECURE_SSL_REDIRECT=True,SECURE_HSTS_SECONDS=86400,
                               SESSION_COOKIE_SECURE=True,CSRF_COOKIE_SECURE=True):
            self.assertEqual(self.client.get("/owner/").status_code,301)
            page=self.client.get("/owner/",secure=True)
            self.assertEqual(page["Strict-Transport-Security"],"max-age=86400")
            self.assertEqual(page["X-Frame-Options"],"DENY")
            self.assertEqual(page["X-Content-Type-Options"],"nosniff")

    def test_v8_reports(self):
        for path in ("routes","employees/new","payslips","accounts","parties","salaries","policies","holidays"):
            self.assertEqual(self.client.get(f"/{path}/").status_code,200)
        response=self.client.get("/analysis/?csv=1")
        self.assertContains(response,"Demo Logistics,1,10000")
        ids=list(Payroll.objects.values_list("id",flat=True))
        pdf=self.client.post("/payslips/",{"selected":ids})
        self.assertTrue(pdf.content.startswith(b"%PDF-"))
        self.assertIn(b"/Count 3",pdf.content)
        self.client.force_login(User.objects.create_user("noaccess"))
        for path in ("analysis","payslips","accounts","parties","salaries","policies","holidays"):
            self.assertEqual(self.client.get(f"/{path}/").status_code,403)

    def test_limits(self):
        from .models import Account
        leave=Leave.objects.first()
        policy=leave.employee.leave_policy
        policy.days_per_year=0
        policy.save()
        self.assertContains(self.client.post(f"/leaves/{leave.pk}/",dict(employee=leave.employee_id,
            date="2026-03-02",until="2026-03-02",reason="Travel",status="Approved")),"allowance exceeded")
        Account.objects.create(code="E1",kind="Expense",name="Repair")
        data=dict(reference="v8",date=localdate(),kind="Revenue",head="Repair",account="Bank",amount=300)
        self.assertContains(self.client.post("/transactions/new/",data),"active account")
        data["kind"]="Expense"
        self.assertEqual(self.client.post("/transactions/new/",data).status_code,302)

    def test_gps(self):
        from .models import Trip,TrackPoint
        user=User.objects.create_user("phone")
        trip=Trip.objects.get(status="Scheduled")
        trip.tracker=user
        trip.status="On road"
        trip.save()
        path=f"/routes/{trip.pk}/"
        point=dict(latitude="17.4",longitude="78.4",accuracy=12)
        self.assertEqual(self.client.post(path,point).status_code,404)
        self.client.force_login(user)
        self.assertEqual(self.client.post(path,{**point,"latitude":120}).status_code,400)
        self.assertEqual(self.client.post(path,point).status_code,204)
        self.assertEqual(TrackPoint.objects.count(),1)
        self.assertEqual(len(self.client.get("/routes/",dict(points=trip.pk)).json()["points"]),1)
        trip.status="Completed"
        trip.save()
        self.assertEqual(self.client.post(path,point).status_code,404)

    def test_vehicle_margin_and_net(self):
        context=self.client.get("/owner/?period=month").context
        self.assertEqual(context["bars"][0][1:5],(10000,2500,1500,6000))
        self.assertEqual(sum(row[1] for row in context["trend"]),context["net"])
        self.assertEqual(sum(row[4] for row in context["bars"]),context["gross"])
        self.assertContains(self.client.get("/owner/?csv=1"),"Approved costs,Parts,Margin")

    def test_activity_period_and_access(self):
        week=self.client.get("/").context["activity"]
        self.assertEqual((week["days"],week["total"],week["completed"]),(7,22,19))
        self.assertEqual(self.client.get("/?days=14").context["activity"]["total"],24)
        self.client.force_login(User.objects.create_user("restricted"))
        self.assertNotContains(self.client.get("/"),"Trip activity")

    def test_entry_sections_cover_every_field(self):
        from .entry import GROUPS
        from .views import modules
        for key, model in modules.items():
            if model in GROUPS:
                page=self.client.get(f"/{key}/new/")
                form=page.context["form"]
                for name in form.fields:
                    self.assertContains(page, f'name="{name}"', count=1)

    def test_live_trip_and_service_prices(self):
        from .models import Trip, Driver, AdditionalService
        self.assertContains(self.client.get("/fleet/"), '/services/')
        self.assertEqual(self.client.post("/services/new/",dict(name="Escort",charges="55",active="on")).status_code,302)
        self.assertContains(self.client.get("/trips/new/"), 'data-name="Escort"')
        data=dict(vehicle=Vehicle.objects.first().pk,driver=Driver.objects.first().pk,
                  status="Scheduled",date=localdate(),origin="East",destination="West",
                  patient_name="Example Patient",patient_phone="0000000000",purpose="Camp",
                  reference_type="Hospital",reference="Test Clinic",services="Escort",
                  service_charges=55,base_fare=245)
        self.assertEqual(self.client.post("/trips/new/",data).status_code,302)
        trip=Trip.objects.latest("pk")
        AdditionalService.objects.filter(name="Escort").update(active=False,charges=100)
        self.assertNotContains(self.client.get("/trips/new/"), 'data-name="Escort"')
        self.assertEqual(trip.fare,300)
        self.assertContains(self.client.get(f"/trips/{trip.pk}/"),"Example Patient")
        self.assertNotContains(self.client.get("/trips/?csv=1"), "Example Patient")
        trip.fare_override=90
        self.assertEqual(trip.fare,90)

    def test_profile_and_service_records(self):
        from .models import Employee, Department, Expense, Maintenance
        data=dict(code="NEW",name="Example",joined=localdate(),department=Department.objects.first().pk,
                  designation="Driver",shift="Day",blood_group="AB+",manager="Manager A",
                  emergency_relation="Parent",previous_company="Example Co",aadhaar_last4="0123")
        self.assertEqual(self.client.post("/employees/new/",data).status_code,302)
        self.assertContains(self.client.get(f"/employees/{Employee.objects.get(code='NEW').pk}/"),"Example Co")
        self.assertNotContains(self.client.get("/employees/?csv=1"),"0123")
        v=Vehicle.objects.first().pk
        job=dict(vehicle=v,due=localdate(),work="Oil",status="Scheduled",current_odometer=510,next_due_odometer=500)
        self.assertContains(self.client.post("/maintenance/new/",job),"below the current")
        job["next_due_odometer"]=1000
        self.assertEqual(self.client.post("/maintenance/new/",job).status_code,302)
        self.assertEqual(Maintenance.objects.latest("pk").next_due_odometer,1000)
        expense=dict(vehicle=v,date=localdate(),category="Fuel",description="Diesel",reference="EX-11",amount=40,odometer=520)
        self.assertEqual(self.client.post("/expenses/new/",expense).status_code,302)
        self.assertEqual(Expense.objects.get(reference="EX-11").odometer,520)
        entry=dict(reference="TEST-11",date=localdate(),kind="Revenue",head="Rental",account="Bank",amount=50,description="Depot rental")
        self.assertEqual(self.client.post("/transactions/new/",entry).status_code,302)
        self.assertContains(self.client.get("/transactions/"),"Depot rental")


class DocumentFlowTest(TestCase):
    def setUp(self):
        from datetime import timedelta
        self.today=localdate()
        self.future=self.today+timedelta(days=45)
        self.client.force_login(User.objects.create_superuser("dispatcher"))

    def test_multiple_uploads_and_renewal(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .models import Document, DocumentScan
        data={"registration":"ts 01","model":"Van","active":"on","category":"AC","capacity":6,
              "Insurance-number":"TEST-POLICY","Insurance-expiry":self.today,
              "Insurance-scan":SimpleUploadedFile("policy.pdf",b"%PDF-1.7\n%%EOF"),
              "Registration-expiry":self.future,"Registration-scan":SimpleUploadedFile("rc.jpg",b"\xff\xd8\xfftest")}
        self.assertRedirects(self.client.post("/vehicles/new/",data),"/vehicles/")
        self.assertEqual(Document.objects.count(),2)
        self.assertContains(self.client.get("/vehicles/?state=Active&expiry=Expiring&csv=1"),"TS01")
        for params in ("state=Inactive&expiry=Expiring","expiry=Expired","expiry=Missing"):
            self.assertNotContains(self.client.get("/vehicles/?"+params),"TS01")
        doc=Document.objects.get(kind="Insurance")
        self.assertContains(self.client.get("/renewals/"),"Expires today")
        self.assertContains(self.client.get(f"/vehicles/{doc.vehicle_id}/"),"TS01")
        url=f"/scans/{doc.scans.get().pk}/download/"
        self.assertEqual(self.client.get(url).content,b"%PDF-1.7\n%%EOF")
        self.assertNotContains(self.client.get("/documents/?csv=1"),"%PDF")
        self.assertRedirects(self.client.post(f"/documents/{doc.pk}/",dict(expiry=self.future,
            number="NEW",scan=SimpleUploadedFile("new.pdf",b"%PDF-2.0\n%%EOF"))),"/documents/")
        self.assertEqual(DocumentScan.objects.count(),3)
        self.assertContains(self.client.get(f"/documents/{doc.pk}/view/"),"TEST-POLICY")
        self.assertEqual(self.client.get("/renewals/?count=1").json()["count"],0)
        owner=User.objects.create_user("owner")
        owner.groups.add(Group.objects.get(name="Eagle Owner"))
        self.client.force_login(owner)
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertEqual(self.client.get(f"/documents/{doc.pk}/").status_code,403)
        self.client.force_login(User.objects.create_user("other"))
        for path in (url,"/renewals/",f"/documents/{doc.pk}/view/"):
            self.assertEqual(self.client.get(path).status_code,403)

    def test_invalid_file_or_dates_do_not_create_vehicle(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        fields={"registration":"TN01","model":"Truck","Insurance-expiry":self.today}
        for extra in ({"Permit-number":"123"},{"Insurance-issued":self.future},
                      {"Permit-expiry":self.today,"Permit-scan":SimpleUploadedFile("bad.pdf",b"invalid")}):
            self.assertEqual(self.client.post("/vehicles/new/",{**fields,**extra}).status_code,200)
            self.assertFalse(Vehicle.objects.exists())
        self.assertEqual(self.client.post("/vehicles/new/",dict(registration="AP01",model="Van")).status_code,302)

    def test_alert_boundaries(self):
        from datetime import timedelta
        from .models import Document
        v=Vehicle.objects.create(registration="TEST",model="Van")
        for kind,days in (("Insurance",-1),("Tax",0),("Permit",30),("Fitness",31)):
            Document.objects.create(vehicle=v,kind=kind,expiry=self.today+timedelta(days=days))
        page=self.client.get("/renewals/")
        for label in ("Expired 1 day ago","Expires today","30 days left"):
            self.assertContains(page,label)
        self.assertNotContains(page,"31 days left")
        self.assertContains(self.client.get("/vehicles/"),"Expired")
        counts=self.client.get("/renewals/?count=1").json()
        self.assertEqual((counts["count"],counts["expired"]),(3,1))


class LiveRunTest(TestCase):
    def setUp(self):
        seed()
        self.client.force_login(User.objects.create_superuser("ops"))

    def test_run(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .models import Booking, Driver, Trip, Receipt, PaymentAccount
        data=dict(origin="Store",destination="Port",date=localdate(),scheduled_time="08:30",client="Company")
        self.assertRedirects(self.client.post("/requests/new/",data),"/live/")
        booking=Booking.objects.latest("pk")
        url=f"/trips/new/?request={booking.pk}"
        self.assertEqual(self.client.get(url).status_code,404)
        review=f"/requests/{booking.pk}/review/"
        from .views import review_token
        token=review_token(booking)
        self.assertEqual(self.client.post(review,{"action":"approve","token":token}).status_code,403)
        supervisor=User.objects.create_user("review")
        supervisor.groups.add(Group.objects.get(name="Eagle Supervisor"))
        self.client.force_login(supervisor)
        self.assertRedirects(self.client.post(review,{"action":"approve","token":token}),"/live/")
        self.client.force_login(User.objects.get(username="ops"))
        self.assertEqual(self.client.post(review,{"action":"approve","token":token}).status_code,409)
        self.assertContains(self.client.get(url),"Store")
        data.update(driver=Driver.objects.first().pk,vehicle=Vehicle.objects.first().pk,base_fare=300,per_km=10)
        self.assertEqual(self.client.post(url,data).status_code,302)
        self.assertEqual(self.client.post(url,data).status_code,404)
        trip=Trip.objects.get(booking=booking)
        self.assertEqual(trip.stage,"Assigned")
        action=f"/trips/{trip.pk}/action/"
        self.assertEqual(self.client.post(action+"complete/").status_code,409)
        self.assertEqual(self.client.post(action+"start/",dict(start_km=100)).status_code,302)
        self.assertContains(self.client.post(action+"complete/",dict(end_km=80)),"valid end")
        self.assertEqual(self.client.post(action+"complete/",dict(end_km=120)).status_code,302)
        self.assertContains(self.client.post(action+"close/"),"outstanding")
        self.assertEqual(self.client.post(action+"reopen/").status_code,302)
        self.assertContains(self.client.get("/live/?stage=Reopened"),str(trip))
        self.assertEqual(self.client.post(action+"complete/",dict(end_km=120)).status_code,302)
        payment=dict(trip=trip.pk,date=localdate(),amount=500,method="Cash",reference="PAY13",
                     payment_account=PaymentAccount.objects.first().pk)
        self.assertContains(self.client.post("/receipts/new/",payment),"matching this payment")
        payment.update(method="UPI",proof=SimpleUploadedFile("proof.pdf",b"%PDF-1.7\n%%EOF"))
        self.assertEqual(self.client.post("/receipts/new/",payment).status_code,302)
        receipt=Receipt.objects.get(reference="PAY13")
        link=f"/receipts/{receipt.pk}/"
        self.assertContains(self.client.get(link+"print/"),"PAY13")
        self.assertTrue(self.client.get(link+"proof/").content.startswith(b"%PDF"))
        self.assertContains(self.client.post(action+"reopen/"),"Reverse active receipts")
        self.assertEqual(self.client.post(action+"close/").status_code,302)
        self.assertEqual(self.client.get(f"/trips/{trip.pk}/").status_code,409)
        self.assertContains(self.client.get("/tripreport/?csv=1"),str(trip))
        self.assertContains(self.client.get("/driverboard/"),str(trip))
        self.client.force_login(User.objects.create_user("outsider"))
        for path in ("/live/",link+"proof/",link+"print/","/requests/new/","/driverboard/","/tripreport/","/trial/"):
            self.assertEqual(self.client.get(path).status_code,403)

    def test_reports(self):
        self.assertContains(self.client.get("/orchestration/?status=Draft"),"DEMO-001")
        self.assertNotContains(self.client.get("/orchestration/?status=Posted"),"DEMO-001")
        page=self.client.get("/trial/")
        self.assertEqual(page.context["debit"],page.context["credit"])
        self.assertGreater(page.context["debit"],0)
        self.assertContains(self.client.get("/employees/new/"),"Dispatcher")
        self.assertContains(self.client.get("/tripreport/"),"DEMO01")
        self.assertContains(self.client.get("/live/?stage=Draft"),"Airport")


class RulesTest(TestCase):
    def setUp(self):
        seed()
        self.admin=User.objects.create_superuser("boss")
        self.client.force_login(self.admin)

    def role(self,name):
        operator=User.objects.create_user(name)
        operator.groups.add(Group.objects.get(name="Eagle "+name))
        return operator

    def test_dispatch_approval_warning_and_lock(self):
        from datetime import timedelta
        from .models import Driver, Booking, Document, Trip
        staff=self.role("Dispatch")
        supervisor=self.role("Supervisor")
        owner=self.role("Owner")
        expired=localdate()-timedelta(days=1)
        vehicle=Vehicle.objects.first()
        Document.objects.filter(vehicle=vehicle).update(expiry=expired)
        self.client.force_login(staff)
        data=dict(date=localdate(),origin="Authorised",destination="Depot")
        self.assertEqual(self.client.post("/requests/new/",data).status_code,302)
        booking=Booking.objects.latest("pk")
        approve=f"/requests/{booking.pk}/review/"
        from .views import review_token
        token=review_token(booking)
        assign=f"/trips/new/?request={booking.pk}"
        self.assertEqual(self.client.post("/trips/new/",data).status_code,403)
        self.assertEqual(self.client.post(approve,{"action":"approve","token":token}).status_code,403)
        self.assertEqual(self.client.get(assign).status_code,404)
        self.client.force_login(supervisor)
        self.assertContains(self.client.get("/live/"),"Approve")
        self.assertEqual(self.client.post(approve,{"action":"approve","token":token}).status_code,302)
        self.client.force_login(staff)
        data.update(vehicle=vehicle.pk,driver=Driver.objects.first().pk,origin="Tampered",status="Completed")
        self.assertEqual(self.client.post(assign,data).status_code,302)
        trip=Trip.objects.get(booking=booking)
        self.assertEqual((trip.origin,trip.stage),("Authorised","Assigned"))
        self.assertEqual(trip.booking.approved_by,supervisor)
        page=f"/trips/{trip.pk}/action/start/"
        self.assertContains(self.client.get(page),"Insurance expired")
        self.assertEqual(self.client.post(page,dict(start_km=10)).status_code,302)
        self.assertEqual(self.client.post(f"/trips/{trip.pk}/",data).status_code,409)
        self.client.force_login(owner)
        self.assertEqual(self.client.post("/trips/new/",data).status_code,302)

    def test_transfer_return_net_and_audit(self):
        from django.core.management import call_command
        from .models import Warehouse
        from io import StringIO
        source=Item.objects.get(name="Oil filter")
        target=Item.objects.create(name=source.name,warehouse=Warehouse.objects.create(
            name="Test branch",location="Depot"),sku="BR-1")
        page="/movements/new/"
        self.assertEqual(self.client.post(page,dict(item=source.pk,kind="Issue",date=localdate(),
            quantity=2,vehicle=Vehicle.objects.first().pk,reference="OIL-OUT")).status_code,302)
        issue=Movement.objects.get(reference="OIL-OUT")
        def post(kind,ref,qty,**kwargs):
            return self.client.post(page,dict(item=source.pk,kind=kind,date=localdate(),
                                              quantity=qty,reference=ref,**kwargs))
        before=self.client.get("/owner/").context["net"]
        self.assertEqual(post("Return","R1",1,original_issue=issue.pk).status_code,302)
        self.assertContains(post("Return","R2",2,original_issue=issue.pk),"exceeds unreturned")
        self.assertEqual(source.available,9)
        self.assertEqual(source.stock_value,900)
        self.assertEqual(self.client.get("/owner/").context["net"],before+100)
        count=Posting.objects.count()
        self.assertContains(post("Transfer","T0",10,destination=target.pk),"Insufficient stock")
        self.assertContains(post("Transfer","T1",2,destination=source.pk),"different warehouse")
        self.assertEqual(post("Transfer","T2",4,destination=target.pk).status_code,302)
        self.assertEqual((source.available,target.available),(5,4))
        self.assertEqual((source.stock_value,target.stock_value),(500,400))
        self.assertEqual(Posting.objects.count(),count)
        self.assertEqual(self.client.get("/owner/").context["net"],before+100)
        self.assertEqual(self.client.post(page,dict(item=target.pk,kind="Issue",date=localdate(),
            quantity=4,vehicle=Vehicle.objects.first().pk,reference="B1")).status_code,302)
        self.assertEqual((target.available,target.stock_value),(0,0))
        self.assertEqual(self.client.get("/owner/").context["net"],before-300)
        call_command("checkbooks",stdout=StringIO())

    def mobile_setup(self):
        from .models import MobileProfile, Site, Employee, Department
        person=Employee.objects.create(code="E77",name="Test",department=Department.objects.first(),designation="Ops")
        site=Site.objects.create(name="Depot",latitude=17,longitude=78,radius_metres=100)
        worker=User.objects.create_user("worker")
        self.client.force_login(worker)
        return MobileProfile.objects.create(user=worker,employee=person,site=site)

    def test_personal_history_and_site_assignments(self):
        from datetime import timedelta
        profile=self.mobile_setup()
        url="/mobileattendance/"
        self.client.post(url,dict(latitude=17,longitude=78,accuracy=5))
        today=localdate()
        self.assertContains(self.client.get(url,dict(start=today,end=today)),"Total records: 1")
        earlier=self.client.get(url,dict(end=today-timedelta(days=1)))
        self.assertContains(earlier,"Total records: 0")
        self.assertContains(earlier,'name="close"')
        self.assertContains(self.client.get(url,dict(start=today,end=today-timedelta(days=1))),"Start must precede end")
        self.client.force_login(self.role("Mobile HR"))
        self.assertContains(self.client.get(url),"Total records: 0")
        self.assertContains(self.client.get("/sites/"),"Assigned")
        self.assertContains(self.client.get("/mobileprofiles/",dict(site=profile.site_id)),"worker")
        self.assertNotContains(self.client.get("/mobileprofiles/?site=999999"),"worker")
        self.assertEqual(self.client.get("/mobileprofiles/?site=no").status_code,404)

    def test_driver_continuous_attendance(self):
        from .models import MobileShift, ShiftPoint, ShiftSignal, EmployeePosition
        from datetime import timedelta
        from django.utils.timezone import now
        profile=self.mobile_setup()
        profile.employee.designation="Truck Driver"
        profile.employee.save()
        punch=dict(latitude=17,longitude=78,accuracy=5)
        self.client.post("/mobileattendance/",punch)
        shift=MobileShift.objects.get()
        self.assertEqual(shift.attendance_status,"Pending")
        url=f"/mobileattendance/{shift.pk}/track/"
        stamp=int(now().timestamp()*1000)+1
        sample=dict(punch,time=stamp)
        def send(state="Sharing",points=None):
            return self.client.post(url,dict(state=state,points=points or []),content_type="application/json").status_code
        self.assertEqual(send(points=[dict(sample,time=stamp+60000)]),400)
        self.assertEqual(send(points=[dict(sample,longitude=-181)]),400)
        self.assertEqual(self.client.post(url.replace("track","position"),dict(punch,action="share")).status_code,403)
        self.assertEqual(send(),204)
        self.assertEqual(MobileShift.objects.get().attendance_status,"Pending")
        for _ in range(2):
            self.assertEqual(send(points=[sample]),204)
        self.assertEqual(ShiftPoint.objects.count(),1)
        self.assertEqual(MobileShift.objects.get().attendance_status,"Present")
        self.assertEqual(send("GPS off"),204)
        self.assertFalse(EmployeePosition.objects.exists())
        self.assertEqual(MobileShift.objects.get().attendance_status,"Pending")
        self.assertEqual(send(points=[sample]),204)
        ShiftSignal.objects.update(updated=now()-timedelta(seconds=151))
        self.assertEqual(MobileShift.objects.get().attendance_status,"Pending")
        self.assertEqual(self.client.get("/locations/history/").status_code,403)
        self.client.force_login(self.role("Employee Locations"))
        self.assertEqual(send(points=[sample]),404)
        self.assertEqual(self.client.get(f"/locations/history/?shift={shift.pk}").status_code,200)
        self.client.force_login(self.role("Mobile HR"))
        review=f"/shiftreview/{shift.pk}/"
        self.assertEqual(self.client.post(review,dict(decision="Approved",reason="review")).status_code,409)
        self.client.force_login(profile.user)
        MobileShift.objects.update(arrived=now()-timedelta(minutes=10))
        self.assertEqual(send(points=[sample]),204)
        self.client.post("/mobileattendance/",dict(close=shift.pk,**punch))
        shift.refresh_from_db()
        self.assertTrue(shift.departed)
        self.assertEqual(shift.status,"Pending")
        self.assertIsNone(shift.timesheet_id)
        self.assertEqual(send(points=[sample]),404)

    def test_employee_live_location_scope(self):
        from .models import MobileShift, EmployeePosition
        from datetime import timedelta
        from django.utils.timezone import now
        profile = self.mobile_setup()
        punch = dict(latitude=17,longitude=78,accuracy=5)
        self.client.post("/mobileattendance/",punch)
        shift = MobileShift.objects.get()
        url = f"/mobileattendance/{shift.pk}/position/"
        point = dict(action="share", **punch)
        self.assertFalse(EmployeePosition.objects.exists())
        self.assertEqual(self.client.post(url,dict(point,latitude=91)).status_code,400)
        self.assertEqual(self.client.post(url,point).status_code,204)
        self.assertEqual(self.client.post(url,dict(point,accuracy=11)).status_code,204)
        self.assertEqual(EmployeePosition.objects.count(),1)
        feed = "/locations/?minutes=5"
        self.assertEqual(self.client.get(feed).status_code,403)
        viewer = self.role("Employee Locations")
        self.client.force_login(viewer)
        self.assertEqual(self.client.post(url,point).status_code,404)
        self.assertEqual(self.client.get(feed).json()["people"][0]["radius"],11)
        EmployeePosition.objects.update(updated=now()-timedelta(minutes=6))
        self.assertEqual(self.client.get(feed).json()["people"],[])
        self.assertEqual(len(self.client.get("/locations/?minutes=10").json()["people"]),1)
        self.client.force_login(profile.user)
        self.assertEqual(self.client.post(url,{"action":"stop"}).status_code,204)
        self.assertFalse(EmployeePosition.objects.exists())
        self.client.post(url,point)
        self.assertEqual(self.client.post("/mobileattendance/",dict(close=shift.pk,**punch)).status_code,302)
        self.assertFalse(EmployeePosition.objects.exists())
        self.assertEqual(self.client.post(url,point).status_code,404)
        self.assertEqual(self.client.post("/mobileattendance/",dict(close=shift.pk,**punch)).status_code,404)

    def test_checkout_uncertain_and_missing(self):
        from .models import MobileShift
        from django.core.exceptions import ValidationError
        profile = self.mobile_setup()
        path = "/mobileattendance/"
        for bad in ("nan", "inf", "91", ""):
            self.client.post(path,dict(latitude=bad,longitude=78,accuracy=5))
            self.assertFalse(MobileShift.objects.exists())
        self.client.post(path,dict(latitude=17,longitude=78,accuracy=100))
        shift=MobileShift.objects.get()
        self.assertEqual(shift.status,"Approved")
        profile.site.radius_metres = 15
        with self.assertRaises(ValidationError):
            profile.site.full_clean()
        self.assertContains(self.client.post(path,dict(close=shift.pk)), "Check your location again")
        self.client.post(path,dict(close=shift.pk, latitude=17,longitude=78,accuracy=101))
        shift.refresh_from_db()
        self.assertEqual(shift.status,"Pending")
        self.assertIsNone(shift.timesheet_id)
        self.assertEqual(shift.exit_distance,0)
        self.assertEqual(self.client.get("/punches/").status_code,403)
        self.client.force_login(self.role("Mobile HR"))
        self.assertContains(self.client.get("/punches/?csv=1&q=E77&status=Pending"),"E77")
        self.assertNotContains(self.client.get("/punches/?status=Approved"),"E77")

    def test_manual_checkout_requires_review(self):
        from .models import MobileShift
        self.mobile_setup()
        path="/mobileattendance/"
        self.client.post(path,dict(latitude=17,longitude=78,accuracy=5))
        shift=MobileShift.objects.get()
        self.client.post(path,dict(close=shift.pk,exception="GPS offline"))
        shift.refresh_from_db()
        self.assertEqual(shift.status,"Pending")
        self.assertIsNone(shift.timesheet_id)
        self.assertIn("GPS offline",shift.reason)
        self.client.force_login(self.role("Mobile HR"))
        self.client.post(f"/shiftreview/{shift.pk}/",dict(reason="Confirmed",decision="Approved"))
        shift.refresh_from_db()
        self.assertTrue(shift.timesheet_id)

    def test_offsite_review(self):
        from .models import MobileShift, Timesheet
        from datetime import timedelta
        from django.utils.timezone import now
        profile=self.mobile_setup()
        page="/mobileattendance/"
        self.assertContains(self.client.get(page),"Check location")
        punch=dict(latitude=18,longitude=78,accuracy=5)
        self.assertEqual(self.client.post(page,punch).status_code,302)
        shift=MobileShift.objects.get()
        self.assertEqual(shift.status,"Pending")
        self.assertContains(self.client.post(page,punch),"already exists")
        MobileShift.objects.update(arrived=now()-timedelta(hours=4))
        self.assertEqual(self.client.post(page,{"close":shift.pk, **punch}).status_code,302)
        self.assertFalse(Timesheet.objects.filter(employee=profile.employee).exists())
        decision=f"/shiftreview/{shift.pk}/"
        data={"reason":"Field duty","decision":"Approved"}
        self.assertEqual(self.client.post(decision,data).status_code,403)
        self.client.force_login(self.role("Mobile HR"))
        self.assertEqual(self.client.post(decision,data).status_code,302)
        self.assertEqual(self.client.post(decision,data).status_code,404)
        sheet=Timesheet.objects.get(employee=profile.employee)
        self.assertEqual(sheet.hours,4)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(f"/timesheets/{sheet.pk}/").status_code,409)
        leave=dict(employee=profile.employee.pk,date=localdate(),until=localdate(),status="Approved",reason="Test")
        self.assertContains(self.client.post("/leaves/new/",leave),"conflicts with attendance")

    @staticmethod
    def camera_photo():
        import base64
        from io import BytesIO
        from PIL import Image
        buf=BytesIO()
        Image.new("RGB",(240,180),"teal").save(buf,format="JPEG",comment=b"private-camera-metadata")
        return base64.b64encode(buf.getvalue()).decode()

    def test_manual_photo_review_permissions_and_pairing(self):
        from .models import EmployeePortrait, MobileShift, Employee
        from django.contrib.auth.models import Permission
        from django.utils import timezone
        from datetime import timedelta
        from pathlib import Path
        profile=self.mobile_setup()
        # Use an outside punch to exercise the pending review flow.
        self.assertEqual(self.client.post("/mobileattendance/",dict(latitude=18,longitude=78,accuracy=4,
                         photo=self.camera_photo())).status_code,302)
        shift=MobileShift.objects.get()
        url=f"/shiftreview/{shift.pk}/photo/"
        portrait=f"/employees/{shift.employee_id}/id/photo/"
        self.assertEqual(self.client.get(url).status_code,403)
        self.assertEqual(self.client.get(portrait).status_code,403)
        reviewer=self.role("Mobile HR")
        self.client.force_login(reviewer)
        self.assertFalse(reviewer.has_perm("fleet.view_photo"))
        self.assertContains(self.client.get("/shiftreview/"),"No ID photo")
        current=EmployeePortrait.objects.create(employee=profile.employee,
            image=(Path(__file__).resolve().parents[1]/"static/fleet-192.png").read_bytes())
        EmployeePortrait.objects.filter(pk=current.pk).update(updated=timezone.now()+timedelta(seconds=2))
        other=Employee.objects.exclude(pk=shift.employee_id).first()
        Employee.objects.filter(pk=other.pk).update(name=profile.employee.name)
        page=self.client.get("/shiftreview/")
        self.assertContains(page,'src="'+portrait+'"')
        self.assertNotContains(page,f'src="/employees/{other.pk}/id/photo/"')
        self.assertContains(page,'src="'+url+'"')
        self.assertContains(page,"ID photo updated after this check-in")
        self.assertContains(page,"manual review")
        self.assertEqual(self.client.get(portrait).content,current.image)
        response=self.client.get(url)
        self.assertEqual(response["Content-Type"],"image/jpeg")
        self.assertIn("no-store",response["Cache-Control"])
        self.assertNotIn(b"private-camera-metadata",response.content)
        shift.refresh_from_db()
        self.assertEqual(shift.status,"Pending")
        restricted=User.objects.create_user("limited")
        restricted.user_permissions.add(*Permission.objects.filter(content_type__app_label="fleet",
                                        codename__in=["view_mobileshift","view_employee"]))
        self.client.force_login(restricted)
        self.assertNotContains(self.client.get("/shiftreview/"),'class="photo-pair"')
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code,403)

    def test_photo_review_without_selfie(self):
        self.mobile_setup()
        self.client.post("/mobileattendance/",dict(latitude=17,longitude=78,accuracy=4))
        self.client.force_login(self.role("Mobile HR"))
        page=self.client.get("/shiftreview/?status=Approved")
        self.assertContains(page,"No selfie taken")
        self.assertNotContains(page,'/photo/"')

    def test_selfie_and_geofence(self):
        import base64
        from .models import MobileShift
        profile=self.mobile_setup()
        profile.require_selfie=True
        profile.save()
        data=dict(latitude=17,longitude=78,accuracy=4)
        self.assertContains(self.client.post("/mobileattendance/",data),"Take a selfie")
        data["photo"]=base64.b64encode(b"\xff\xd8\xffTest\xff\xd9").decode()
        self.assertContains(self.client.post("/mobileattendance/",data),"Refresh location")
        self.assertFalse(MobileShift.objects.exists())
        data["photo"]=self.camera_photo()
        self.assertEqual(self.client.post("/mobileattendance/",data).status_code,302)
        shift=MobileShift.objects.get()
        self.assertEqual(shift.status,"Approved")
        self.assertEqual(self.client.get(f"/shiftreview/{shift.pk}/photo/").status_code,403)
        self.assertEqual(self.client.post("/mobileattendance/",{"close":shift.pk, "latitude":17,"longitude":78,"accuracy":5}).status_code,302)
        shift.refresh_from_db()
        self.assertTrue(shift.timesheet_id)

    def test_private_route_history(self):
        from .models import Trip, TrackPoint
        trip=Trip.objects.filter(status="Completed").first()
        TrackPoint.objects.create(trip=trip,latitude=17,longitude=78,accuracy=5)
        url=f"/routes/?day={localdate()}&points={trip.pk}"
        self.assertEqual(len(self.client.get(url).json()["points"]),1)
        self.client.force_login(self.role("Dispatch"))
        self.assertEqual(self.client.get(url).status_code,403)

    def test_daily_digest_no_external_delivery(self):
        from django.core import mail
        from django.core.management import call_command
        from io import StringIO
        from unittest.mock import patch
        with self.settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
                           EMAIL_HOST="test",EMAIL_HOST_USER="test",EMAIL_HOST_PASSWORD="test"),patch.dict(
                "os.environ",FLEET_ALERT_FROM="from@example.com",FLEET_ALERT_TO="to@example.com"):
            call_command("expiry_digest",stdout=StringIO())
            self.assertEqual(len(mail.outbox),0)
            call_command("expiry_digest","--send",stdout=StringIO())
            self.assertEqual(len(mail.outbox),1)
            self.assertIn("1 due in the next 30 days",mail.outbox[0].body)
            self.assertNotIn("DEMO01",mail.outbox[0].body)

    def test_rounding_on_split_returns(self):
        from decimal import Decimal
        from .models import Warehouse, Supplier
        from django.core.management import call_command
        from io import StringIO
        part=Item.objects.create(warehouse=Warehouse.objects.first(),sku="F14",name="Valve")
        def move(ref,kind,qty,**extra):
            result=self.client.post("/movements/new/",dict(reference=ref,kind=kind,date=localdate(),
                item=part.pk,quantity=qty,**extra))
            self.assertEqual(result.status_code,302)
            return Movement.objects.get(reference=ref)
        move("P1","Receive",2,unit_cost="10.00",supplier=Supplier.objects.first().pk)
        move("P2","Receive",1,unit_cost="10.01",supplier=Supplier.objects.first().pk)
        issue=move("I1","Issue",3,vehicle=Vehicle.objects.first().pk)
        for n in range(3):
            move("SPLIT"+str(n),"Return",1,original_issue=issue.pk)
        self.assertEqual(part.stock_value,Decimal("30.01"))
        self.assertEqual(part.available,3)
        call_command("checkbooks",stdout=StringIO())


class ParityRegressionTest(TestCase):
    def setUp(self):
        from .models import Booking, Trip
        seed()
        self.client.force_login(User.objects.create_superuser("regression"))
        self.booking=Booking.objects.get(stage="Draft")
        self.trip=Trip.objects.get(status="Scheduled")

    def test_review_requires_current_request(self):
        from .views import review_token
        old=review_token(self.booking)
        self.booking.destination="New destination"
        self.booking.save()
        url=f"/requests/{self.booking.pk}/review/"
        self.assertEqual(self.client.post(url,dict(token=old,action="approve")).status_code,409)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.stage,"Draft")
        self.assertContains(self.client.get("/live/"),review_token(self.booking))

    def test_request_and_trip_search(self):
        from .models import Trip
        self.assertEqual(self.client.get("/live/",{"q":str(self.booking)}).context["rows"],[self.booking])
        trip=Trip.objects.first()
        self.assertEqual(self.client.get("/live/",{"q":str(trip)}).context["rows"],[trip])

    def test_request_reference_survives_assignment(self):
        self.trip.booking=self.booking
        self.trip.save()
        self.booking.stage="Assigned"
        self.booking.save()
        self.assertEqual(self.client.get("/live/",{"q":str(self.booking)}).context["rows"],[self.trip])

    def test_payment_cannot_move_to_another_trip(self):
        from .models import Trip, Receipt
        original=Trip.objects.get(fare_override=10000)
        other=self.trip
        other.status="Completed"
        other.base_fare=500
        other.save()
        url=f"/receipts/new/?trip={original.pk}"
        data=dict(trip=other.pk,date=localdate(),method="Cash",reference="WRONG",amount=100)
        self.assertEqual(self.client.post(url,data).status_code,409)
        self.assertFalse(Receipt.objects.filter(reference="WRONG").exists())

    def test_expense_cannot_leave_linked_trip(self):
        other=Vehicle.objects.exclude(pk=self.trip.vehicle_id).first()
        self.assertEqual(self.client.post(f"/expenses/new/?trip={self.trip.pk}",
            dict(vehicle=other.pk,trip="",category="Fuel",amount=50,date=localdate())).status_code,409)

    def test_each_role_can_open_its_visible_tools(self):
        for group in Group.objects.filter(name__startswith="Eagle "):
            user=User.objects.create_user(f"role-{group.pk}")
            user.groups.add(group)
            self.client.force_login(user)
            overview=self.client.get("/?overview=1")
            self.assertEqual(overview.status_code,200)
            for panel in overview.context["panels"]:
                for path,_ in [(panel["slug"],"")]+panel["links"]:
                    with self.subTest(role=group.name,path=path):
                        self.assertEqual(self.client.get(f"/{path}/").status_code,200)

    def test_linked_receipt_and_expense_without_disabled_fields(self):
        from .models import Trip,Receipt,Expense
        original=Trip.objects.get(fare_override=10000)
        url=f"/receipts/new/?trip={original.pk}"
        self.assertContains(self.client.get(url),"Amount due ₹3000.00")
        self.assertEqual(self.client.post(url,dict(date=localdate(),method="Cash",amount=30,reference="LOCKED")).status_code,302)
        self.assertEqual(Receipt.objects.get(reference="LOCKED").trip,original)
        self.assertEqual(self.client.post(f"/expenses/new/?trip={original.pk}",
            dict(date=localdate(),category="Fuel",amount=75,reference="FUEL15")).status_code,302)
        expense=Expense.objects.get(reference="FUEL15")
        self.assertEqual((expense.vehicle,expense.trip),(original.vehicle,original))

    def test_half_paisa_fare(self):
        from decimal import Decimal
        self.trip.base_fare=Decimal("500")
        self.trip.per_km=Decimal("2.01")
        self.trip.manual_distance=Decimal("0.50")
        self.assertEqual(self.trip.fare,Decimal("501.01"))


class CatalogAndReportTest(TestCase):
    def setUp(self):
        seed()
        self.client.force_login(User.objects.create_superuser("catalog-admin"))

    def login_role(self, role):
        user = User.objects.create_user(role)
        user.groups.add(Group.objects.get(name="Eagle " + role))
        self.client.force_login(user)

    def test_stop_choices_and_permissions(self):
        from .models import RouteStop
        self.login_role("Masters")
        for kind in ("Pickup", "Drop", "Both"):
            response = self.client.post("/stops/new/", {"name":kind+" site", "kind":kind, "active":"on"})
            self.assertRedirects(response, "/stops/")
        RouteStop.objects.create(name="Old depot", active=False)
        for role, path in (("Dispatch", "/requests/new/"), ("Owner", "/trips/new/")):
            self.login_role(role)
            self.assertEqual(self.client.get("/stops/new/").status_code, 403)
            page = self.client.get(path)
            for field, kind in (("origin", "Pickup"), ("destination", "Drop")):
                self.assertContains(page, f'list="choices-{field}"')
                self.assertEqual({stop.name for stop in page.context["suggestions"][field]},
                                 {"Both site", kind+" site"})
            self.assertNotContains(page, "Old depot")

    def test_party_type_directory(self):
        self.login_role("Masters")
        self.assertRedirects(self.client.post("/partytypes/new/", {"name":"Quarry", "active":"on"}), "/partytypes/")
        self.assertContains(self.client.get("/parties/new/"), 'value="Quarry"')
        for name, kind in (("Alpha Works","Quarry"), ("Beta Works","Vendor")):
            self.assertRedirects(self.client.post("/parties/new/", {"name":name, "kind":kind, "active":"on"}), "/parties/")
        page = self.client.get("/parties/?kind=Quarry&state=Active&q=works")
        self.assertContains(page, "Alpha Works")
        self.assertNotContains(page, "Beta Works")
        self.assertNotIn("Beta Works", self.client.get("/parties/?kind=Quarry&csv=1").content.decode())

    def test_receivables_by_client(self):
        from .models import Trip
        import csv
        trips = Trip.objects.filter(status="Completed")
        trips.update(client="=Customer")
        detail = self.client.get("/tripreport/").context
        page = self.client.get("/tripreport/?group=client&client=customer")
        self.assertEqual(page.context["rows"], [["=Customer", trips.count(), *detail["totals"]]])
        exported = self.client.get("/tripreport/?group=client&csv=1")
        self.assertEqual(list(csv.reader(exported.content.decode().splitlines()))[1][0], "'=Customer")
        self.assertEqual(self.client.get("/tripreport/?start=bad&csv=1").status_code, 400)
        self.login_role("Dispatch")
        self.assertEqual(self.client.get("/tripreport/?group=client&csv=1").status_code, 403)

    def test_alert_replaced_at_same_count(self):
        from .models import Document
        from datetime import timedelta
        path = "/renewals/?count=1"
        first = self.client.get(path).json()
        doc = Document.objects.order_by("expiry").first()
        doc.expiry = localdate() + timedelta(days=27)
        doc.save()
        second = self.client.get(path).json()
        self.assertEqual(first["count"], second["count"])
        self.assertNotEqual(first["revision"], second["revision"])
        self.assertEqual(second, self.client.get(path).json())


class ReconcileTest(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("reviewer"))
        self.today = localdate()
        for _ in range(2):
            Posting.objects.create(date=self.today, debit="Bank", credit="Trip revenue",
                                   reference="Sale", amount=25, operator="test")
        Posting.objects.create(date=self.today, debit="Expense · Fuel", credit="Bank",
                               reference="Fuel", amount=10, operator="test")

    def upload(self, values, closing="140.00"):
        from django.core.files.uploadedfile import SimpleUploadedFile
        text = "date,reference,amount\n" + "".join(f"{self.today},{v}\n" for v in values)
        return self.client.post("/statement/", dict(channel="Bank", start=self.today,
            end=self.today, opening="100", closing=closing,
            statement=SimpleUploadedFile("bank.csv", text.encode())))

    def test_exact_matches_and_duplicate_references(self):
        page = self.upload(["Sale,25","Fuel,-10.00","Sale,25.00"])
        self.assertContains(page, "3 matched")
        self.assertFalse(page.context["result"]["differences"])
        self.assertEqual(Posting.objects.count(), 3)

    def test_same_balance_different_transactions(self):
        page = self.upload(["Sale,25","Fuel,-10","Other,25"])
        self.assertContains(page, "Only in journal")
        self.assertContains(page, "Only on statement")
        self.assertEqual(page.context["result"]["matches"], 2)
        self.assertEqual(page.context["result"]["book_gap"], 0)

    def test_bad_input_and_wrong_closing(self):
        for value in ["Sale,NaN", "Sale,1.001", "Sale,1,2", "Sale,1e5", ",25"]:
            self.assertNotIn("result", self.upload([value]).context)
        page = self.upload(["Sale,25","Fuel,-10","Sale,25"], "141")
        self.assertEqual(page.context["result"]["statement_gap"], 1)
        self.assertContains(page, "Review differences")

    def test_dispatch_cannot_compare(self):
        user = User.objects.create_user("dispatch")
        user.groups.add(Group.objects.get(name="Eagle Dispatch"))
        self.client.force_login(user)
        self.assertEqual(self.upload(["Sale,25"]).status_code, 403)


class EmployeeCardTest(TestCase):
    def setUp(self):
        from .models import Employee, Department, Site, MobileProfile
        self.person = Employee.objects.create(code="EC-102", name="Anil Kumar", designation="Operator",
            department=Department.objects.create(name="Operations"), phone="PRIVATE-PHONE")
        self.other = Employee.objects.create(code="EC-103", name=self.person.name, designation="Driver",
            department=self.person.department)
        self.user = User.objects.create_user("operator")
        self.link = MobileProfile.objects.create(user=self.user, employee=self.person,
            site=Site.objects.create(name="Depot",latitude=17,longitude=78))
        self.url = f"/employees/{self.person.pk}/id/"
        self.client.force_login(self.user)

    def test_identity_and_brand(self):
        page = self.client.get("/myid/")
        self.assertContains(page,"EC-102")
        self.assertContains(page,">AK<")
        self.assertNotContains(page,"PRIVATE-PHONE")
        self.assertNotContains(page,"EC-103")
        self.assertIn("no-store",page["Cache-Control"])
        self.person.name = "Meena Rao"
        self.person.save()
        Company.objects.filter(pk=1).update(name="Example Freight")
        page = self.client.get("/myid/")
        self.assertContains(page,"Meena Rao")
        self.assertContains(page,">MR<")
        self.assertContains(page,"Example Freight")
        self.assertEqual(self.client.get(f"/employees/{self.other.pk}/id/").status_code,403)
        self.assertEqual(self.client.get(self.url+"photo/").status_code,403)
        self.assertEqual(self.client.post("/myid/",{"action":"remove"}).status_code,403)

    def test_revoked_and_unlinked(self):
        self.link.active=False
        self.link.save()
        self.assertEqual(self.client.get("/myid/").status_code,404)
        self.link.active=True
        self.link.save()
        self.person.active=False
        self.person.save()
        self.assertEqual(self.client.get("/myid/").status_code,404)
        self.assertEqual(self.client.get("/myid/photo/").status_code,404)
        self.client.logout()
        self.assertEqual(self.client.get("/myid/").status_code,302)

    def test_hr_upload_and_remove(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        import struct, zlib
        hr = User.objects.create_user("hr")
        hr.groups.add(Group.objects.get(name="Eagle HRM"))
        self.client.force_login(hr)
        self.assertContains(self.client.get("/employees/"),self.url.split("/employees/")[1])
        self.assertContains(self.client.get(f"/employees/{self.person.pk}/"),self.url)
        def chunk(tag, data):
            return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data))
        # Browser canvas sends an 8-bit RGB or RGBA PNG.
        photo = (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))
                 +chunk(b"IDAT",zlib.compress(b"\x00\x11\x22\x33"))+chunk(b"IEND",b""))
        self.assertRedirects(self.client.post(self.url,dict(portrait=SimpleUploadedFile("a.png",photo))),self.url)
        self.assertContains(self.client.post(self.url,dict(portrait=SimpleUploadedFile("bad.png",b"bad"))),"Choose a PNG")
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/myid/photo/").content,photo)
        self.client.force_login(hr)
        self.assertRedirects(self.client.post(self.url,dict(action="remove")),self.url)
        self.assertEqual(self.client.get(self.url+"photo/").status_code,404)
        Company.objects.filter(pk=1).update(hr=False)
        self.assertEqual(self.client.get(self.url).status_code,403)


class CreditAndHoursTest(TestCase):
    def setUp(self):
        from .models import Employee, Department, LeavePolicy
        self.employee = Employee.objects.create(name="Asha", code="A01", designation="Driver",
            department=Department.objects.create(name="Ops"),leave_policy=LeavePolicy.objects.create(
            name="Annual",days_per_year=0,exclude_sundays=False))
        self.admin = User.objects.create_superuser("hr")
        self.reviewer = User.objects.create_user("reviewer")
        self.reviewer.groups.add(Group.objects.get(name="Eagle Leave Approvals"))
        self.client.force_login(self.admin)
        self.data = dict(employee=self.employee.pk, date=localdate(), kind="Comp Off", days=1, reason="Weekend")

    def test_new_forms_do_not_start_with_errors(self):
        self.assertFalse(self.client.get("/credits/").context["form"].is_bound)
        self.assertFalse(self.client.get("/statement/").context["comparison"].is_bound)

    def test_leave_balance_and_proof(self):
        from .models import LeaveCredit
        from django.core.files.uploadedfile import SimpleUploadedFile
        data = dict(self.data,attachment=SimpleUploadedFile("sample.pdf", b"%PDF-1.7\n%%EOF"))
        self.assertEqual(self.client.post("/credits/",data).status_code,302)
        row = LeaveCredit.objects.get()
        url = f"/credits/{row.pk}/review/"
        decision = dict(status="Approved",decision="Confirmed")
        leave = Leave(employee=self.employee,date=localdate(),until=localdate(),status="Approved",reason="Family")
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            leave.full_clean()
        self.assertEqual(self.client.post(url,decision).status_code,403)
        self.assertContains(self.client.post("/credits/",self.data),"Only one")
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.get(f"/credits/{row.pk}/proof/").content,b"%PDF-1.7\n%%EOF")
        self.assertEqual(self.client.post(url,decision).status_code,302)
        self.assertEqual(self.client.post(url,decision).status_code,409)
        leave.full_clean()
        leave.save()
        page = self.client.get("/credits/",dict(year=localdate().year,employee=self.employee.pk))
        self.assertEqual(page.context["balance"]["remaining"],0)

    def test_beneficiary_and_rejection(self):
        from .models import LeaveCredit, MobileProfile, Site
        self.assertEqual(self.client.post("/credits/",dict(self.data,kind="Extra Leave",days=2)).status_code,302)
        row=LeaveCredit.objects.get()
        url=f"/credits/{row.pk}/review/"
        MobileProfile.objects.create(employee=self.employee,user=self.reviewer,
            site=Site.objects.create(name="Office",latitude=17,longitude=78))
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(url,dict(status="Approved",decision="Self")).status_code,403)
        self.assertEqual(self.client.post("/credits/",self.data).status_code,403)
        self.client.force_login(User.objects.create_superuser("other"))
        self.assertEqual(self.client.post(url,dict(status="Rejected",decision="Invalid")).status_code,302)
        self.assertEqual(LeaveCredit.allowance(self.employee,localdate().year),0)
        self.client.force_login(User.objects.create_user("worker"))
        for page in ("/credits/",f"/credits/{row.pk}/proof/","/monthlyhours/"):
            self.assertEqual(self.client.get(page).status_code,403)

    def test_hours_report_read_only(self):
        from .models import Timesheet, LeaveCredit
        Payroll.objects.create(employee=self.employee,date=localdate().replace(day=1),basic=800)
        Timesheet.objects.create(employee=self.employee,date=localdate(),status="Present",hours=10)
        data=dict(month=localdate().strftime("%Y-%m"),target=8,factor="1.5",day=8)
        row=self.client.get("/monthlyhours/",data).context["rows"][0]
        self.assertEqual(row[4:],[0,2,800,0,300,1100,0.25])
        self.assertContains(self.client.get("/monthlyhours/",dict(data,csv=1)),"Asha")
        self.assertEqual(self.client.get("/monthlyhours/",dict(data,target=0)).context["rows"],[])
        self.assertFalse(LeaveCredit.objects.exists())
        self.assertEqual(Payroll.objects.get().net,800)


class OfficeWorkflowTest(TestCase):
    def setUp(self):
        seed()
        self.admin = User.objects.create_superuser("pilot")
        self.client.force_login(self.admin)
        self.today = localdate()
        self.entry = dict(reference="DAY-001",date=self.today,kind="Expense",head="Parking",
                          account="Cash",amount="240.50")

    def role(self, name):
        user = User.objects.create_user(name)
        user.groups.add(Group.objects.get(name="Eagle "+name))
        self.client.force_login(user)
        return user

    def test_manual_draft_edit_review_post_reverse(self):
        from .views import review_token
        from decimal import Decimal
        from django.core.management import call_command
        from io import StringIO
        owner = lambda: self.client.get("/owner/").context["net"]
        before = owner()
        count = self.client.get("/statement/").context["drafts"]
        draft = dict(self.entry,draft="1")
        self.assertEqual(self.client.post("/transactions/new/",draft).status_code,302)
        obj = Transaction.objects.get(reference="DAY-001")
        self.assertIsNone(obj.posting)
        self.assertEqual(before,owner())
        self.assertEqual(count+1,self.client.get("/statement/").context["drafts"])
        self.assertContains(self.client.get("/transactions/?state=Draft"),"Edit draft")
        self.assertNotContains(self.client.get("/transactions/?state=Posted&csv=1"),"DAY-001")
        self.assertContains(self.client.get("/orchestration/?status=Draft&group=Expense&q=Parking"),"DAY-001")
        post=dict(kind="manual",id=obj.pk,token=review_token(obj))
        self.role("Accounts")
        self.assertNotContains(self.client.get("/ledger/"),"DAY-001")
        self.assertEqual(self.client.post("/ledger/",post).status_code,403)
        self.role("Finance")
        edit=f"/transactions/{obj.pk}/"
        self.assertEqual(self.client.post(edit,draft).status_code,409)
        self.assertEqual(self.client.post(edit,dict(draft,token=post["token"],amount="250.25")).status_code,302)
        self.assertEqual(self.client.post("/ledger/",post).status_code,409)
        obj.refresh_from_db()
        post.update(token=review_token(obj))
        self.assertEqual(self.client.post("/ledger/",post).status_code,302)
        self.assertEqual(self.client.post("/ledger/",post).status_code,404)
        self.assertEqual(self.client.post(edit,draft).status_code,403)
        self.assertEqual(Posting.objects.filter(reference="DAY-001").count(),1)
        self.client.force_login(self.admin)
        self.assertEqual(owner(),before-Decimal("250.25"))
        obj.refresh_from_db()
        self.assertEqual(self.client.post("/ledger/",dict(kind="reverse",id=obj.posting_id,reason="Error")).status_code,302)
        self.assertEqual(owner(),before)
        self.assertContains(self.client.get("/transactions/?state=Reversed"),"DAY-001")
        call_command("checkbooks",stdout=StringIO())

    def test_draft_requires_current_head_and_date(self):
        from .models import Account
        from .views import review_token
        from datetime import timedelta
        head=Account.objects.create(code="P1",kind="Expense",name="Parking")
        for index,day in enumerate([self.today,self.today+timedelta(days=1)]):
            draft=dict(self.entry,reference=f"ref-{index}",date=day,draft="1")
            self.client.post("/transactions/new/",draft)
        head.active=False
        head.save()
        for item in Transaction.objects.filter(posting=None):
            post=dict(kind="manual",id=item.pk,token=review_token(item))
            self.assertEqual(self.client.post("/ledger/",post).status_code,409)
        self.assertEqual(Transaction.objects.filter(posting=None).count(),2)

    def test_account_period_and_safe_export(self):
        from datetime import timedelta
        from decimal import Decimal
        import csv
        for day,kind,ref,amount in [(1,"Revenue","Yesterday",700),(0,"Expense","=TEST",150)]:
            data=dict(self.entry,kind=kind,reference=ref,account="UPI",amount=amount,date=self.today-timedelta(days=day))
            self.assertEqual(self.client.post("/transactions/new/",data).status_code,302)
        params=dict(account="UPI",start=self.today,end=self.today)
        page=self.client.get("/ledger/",params)
        self.assertEqual((page.context["opening"],page.context["closing"]),(700,550))
        self.assertEqual(page.context["rows"][0][-1],Decimal("550.00"))
        exported=self.client.get("/ledger/",dict(params,csv=1)).content.decode()
        self.assertIn("'=TEST",exported)
        self.assertEqual(list(csv.reader(exported.splitlines()))[-1][-1],"550.00")
        self.assertEqual(self.client.get("/ledger/",dict(params,end="bad")).status_code,400)
        self.assertContains(self.client.get("/analysis/?csv=profit"),"Expense · Parking")
        pk=Posting.objects.get(reference="=TEST").pk
        self.client.post("/ledger/",dict(kind="reverse",id=pk,reason="Cancelled"))
        self.assertEqual(self.client.get("/ledger/",params).context["closing"],700)
        self.assertEqual(self.client.get("/ledger/",dict(params,account="Revenue · Parking")).context["closing"],-700)

    def test_report_month_vehicle_route_and_flow(self):
        from .models import Trip
        trip=Trip.objects.filter(status="Completed").first()
        params=dict(year=trip.date.year,month=[trip.date.month],vehicle=trip.vehicle_id,
                    driver=trip.driver_id,origin=trip.origin,destination=trip.destination,route=1)
        for flow,metrics in [("income",["Fare","Received","Due"]),("expenses",["Approved cost"])]:
            page=self.client.get("/tripreport/",dict(params,flow=flow)).context
            self.assertEqual(page["heads"][5:],["Pickup","Drop"]+metrics)
            self.assertIn(str(trip),[r[0] for r in page["rows"]])
            self.assertEqual(len(page["totals"]),len(metrics))
            self.assertEqual(len(page["heads"]),len(page["rows"][0]))
        self.assertEqual(self.client.get("/tripreport/",dict(params,month=13,csv=1)).status_code,400)
        self.assertEqual(self.client.get("/tripreport/?month=6&csv=1").status_code,400)

    def test_dispatch_details_and_pagination(self):
        from .models import Trip, Booking
        trip=Trip.objects.first()
        trip.patient_name="Sample passenger"
        trip.reference="PrivateRef"
        trip.emergency=True
        trip.save()
        self.role("Dispatch")
        for q in ("passenger","PrivateRef"):
            self.assertEqual(self.client.get("/live/",dict(q=q,priority="Emergency")).context["rows"],[trip])
            self.assertFalse(self.client.get("/live/",dict(q=q,priority="Routine")).context["rows"])
        Booking.objects.bulk_create([Booking(origin="Site",destination="East",drop_reference="Zone15") for _ in range(28)])
        page=self.client.get("/live/?q=Zone15&size=25&page=2")
        self.assertEqual(len(page.context["rows"]),3)
        self.assertContains(page,"Previous")
        self.assertEqual(len(self.client.get("/live/?q=Zone15&size=50").context["rows"]),28)
        self.role("Accounts")
        self.assertFalse(self.client.get("/live/?q=passenger").context["rows"])
        self.assertNotContains(self.client.get(f"/trips/{trip.pk}/sheet/"),"PrivateRef")
        self.assertNotContains(self.client.get("/trips/?csv=1"),"Sample passenger")

    def check_in(self, code="E9"):
        from .models import Employee, Department, Site, MobileProfile
        site,_=Site.objects.get_or_create(name="Office",defaults=dict(latitude=17,longitude=78,radius_metres=100))
        person=Employee.objects.create(code=code,name="Worker",department=Department.objects.first(),designation="Driver")
        user=User.objects.create_user(code)
        profile=MobileProfile.objects.create(user=user,employee=person,site=site)
        self.client.force_login(user)
        self.punch=dict(latitude=17,longitude=78,accuracy=5)
        self.client.post("/mobileattendance/",self.punch)
        return profile

    def test_own_day_route_and_hr_live_count(self):
        from .models import MobileShift
        from django.utils.timezone import now
        profile=self.check_in()
        shift=MobileShift.objects.get(profile=profile)
        def track(state):
            self.client.force_login(profile.user)
            samples=[dict(self.punch,time=int(now().timestamp()*1000)+1)] if state=="Sharing" else []
            self.assertEqual(self.client.post(f"/mobileattendance/{shift.pk}/track/",
                dict(points=samples,state=state),content_type="application/json").status_code,204)
        track("Sharing")
        url="/mobileattendance/routes/"
        self.assertContains(self.client.get(url),"Play route")
        self.assertEqual(self.client.get("/locations/history/").status_code,403)
        self.client.force_login(self.admin)
        self.assertIn(("punches","Mobile on duty today",1),self.client.get("/hrm/").context["stats"])
        filt=dict(day=self.today,employee=profile.employee_id)
        counts=lambda:dict(self.client.get("/hrm/",filt).context["summary"])
        self.assertEqual(counts()["Present"],1)
        track("GPS off")
        self.client.force_login(self.admin)
        self.assertEqual(counts()["Pending"],1)
        self.assertEqual(counts()["Present"],0)
        self.assertIn(("shiftreview","Pending mobile today",1),self.client.get("/hrm/").context["stats"])
        self.check_in("E10")
        self.assertEqual(self.client.get(url,dict(shift=shift.pk)).status_code,404)
        self.assertNotContains(self.client.get(url),"Play route")
        profile.active=False
        profile.save()
        self.client.force_login(profile.user)
        self.assertEqual(self.client.get(url).status_code,404)

    def test_policy_disabled_holiday_review_and_snapshot(self):
        from .models import Holiday, MobileShift, AttendancePolicy
        from datetime import time
        Holiday.objects.create(name="Holiday",date=self.today)
        self.role("HR Setup")
        data=dict(shift="Day",active="on",starts="08:00",ends="17:00",grace_in=5,grace_out=10,
            weekly_off="Sat, Sun",weekend_punch="Review",holiday_punch="Disallow",
            missing_checkout="Half day",no_punch="Review")
        self.assertEqual(self.client.post("/shiftpolicies/new/",data).status_code,302)
        profile=self.check_in()
        self.assertFalse(MobileShift.objects.exists())
        AttendancePolicy.objects.update(holiday_punch="Review")
        self.client.post("/mobileattendance/",self.punch)
        shift=MobileShift.objects.get()
        self.assertIn("Holiday",shift.policy_note)
        self.assertEqual(shift.attendance_status,"Pending")
        from django.utils.timezone import localtime
        self.assertEqual(localtime(shift.earliest_exit).time(),time(16,50))
        AttendancePolicy.objects.update(active=False)
        self.client.post("/mobileattendance/",dict(self.punch,close=shift.pk))
        shift.refresh_from_db()
        self.assertIsNone(shift.timesheet_id)
        self.assertIn("Holiday",shift.policy_note)
        self.assertEqual(shift.status,"Pending")

    def test_driver_reference_and_expiry(self):
        from .models import Driver
        data=dict(code="D-002",name="Driver",phone="111",licence="Pilot01",active="on",expiry=self.today)
        self.assertEqual(self.client.post("/drivers/new/",data).status_code,302)
        self.assertTrue(Driver.objects.get(code="D-002").added_on)
        self.assertContains(self.client.get("/drivers/?expiry=Expiring"),"D-002")
        self.assertNotContains(self.client.get("/drivers/?expiry=Expired"),"D-002")
        self.assertEqual(self.client.post("/drivers/new/",dict(data,licence="Pilot02")).status_code,200)
        self.assertEqual(Driver.objects.filter(code="D-002").count(),1)
