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
        self.assertContains(self.client.get("/finance/"),"949.50")
        self.client.post("/ledger/",dict(kind="reverse",id=entry.pk,reason="Correction"))
        self.assertContains(self.client.get("/finance/"),"1,500.00")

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
        self.assertEqual(self.client.post(url,data).status_code,409)
