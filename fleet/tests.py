from django.test import TestCase
from django.contrib.auth.models import User
from django.utils.timezone import localdate
from .models import Vehicle,Driver,Trip,Expense,Document

class FleetTest(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("manager"))
        self.v=Vehicle.objects.create(registration="AP01",model="Tipper")
        self.d=Driver.objects.create(name="Test",licence="DL01",phone="123",expiry=localdate())

    def test_access(self):
        self.client.logout()
        self.assertEqual(self.client.get("/").status_code,302)
        self.client.force_login(User.objects.create_user("guest"))
        self.assertEqual(self.client.get("/expenses/?csv=1").status_code,403)

    def test_dispatch(self):
        data=dict(driver=self.d.pk,vehicle=self.v.pk,origin="Vizag",destination="Hyderabad",date=localdate(),status="On road")
        self.assertRedirects(self.client.post("/trips/new/",data),"/trips/")
        self.assertContains(self.client.post("/trips/new/",data),"already on road")
        self.assertEqual(Trip.objects.count(),1)
        self.assertContains(self.client.get("/"),"Vizag")
        data["status"]="Completed"
        self.assertRedirects(self.client.post("/trips/1/",data),"/trips/")
        self.assertNotContains(self.client.get("/"),"Vizag")

    def test_expenses_and_renewals(self):
        Expense.objects.create(vehicle=self.v,category="Fuel",amount=341)
        Document.objects.create(vehicle=self.v,kind="Permit",expiry=localdate())
        response=self.client.get("/")
        for s in ["341.00","Permit","Licence"]: self.assertContains(response,s)
        self.assertContains(self.client.get("/expenses/?csv=1&q=fuel"),"341.00")

    def test_manager(self):
        e=Expense.objects.create(vehicle=self.v,category="Fuel",amount=341)
        pending=self.client.get("/manager/").context["pending"]
        self.client.post("/manager/",dict(id=e.pk,token=pending[0][1],decision="Approved"))
        e.refresh_from_db()
        self.assertEqual((e.review,e.reviewer),("Approved","manager"))

    def test_invoice(self):
        data=dict(client="Test",number="INV1",due=localdate(),amount=1000,received=1200)
        self.assertContains(self.client.post("/invoices/new/",data),"exceeds")
        data["received"]=300
        self.assertRedirects(self.client.post("/invoices/new/",data),"/invoices/")
        self.assertContains(self.client.get("/invoices/"),"700.00")
