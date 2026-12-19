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
        item=Item.objects.get(name="Tyre")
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
        item=Item.objects.get(name="Tyre")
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
        item=Item.objects.get(name="Tyre")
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
