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

    def complete_trip(self):
        return Trip.objects.create(vehicle=self.v,driver=self.d,origin="A",destination="B",
            status="Completed",start_km=2500,end_km=2700,base_fare=500,per_km=10,
            waiting_minutes=15,per_minute_waiting=2)

    def test_sheet(self):
        trip=self.complete_trip()
        response=self.client.get(f"/trips/{trip.pk}/sheet/")
        self.assertContains(response,"2530.00")
        self.assertContains(self.client.get("/trips/?q=TRP-000001"),"View trip")
        self.assertNotContains(self.client.get("/trips/?end=2000-01-01"),"View trip")
        trip.manual_distance=20
        self.assertEqual(trip.fare,730)
        trip.fare_override=600
        self.assertEqual(trip.fare,600)

    def test_receipts(self):
        trip=self.complete_trip()
        data=dict(trip=trip.pk,date=localdate(),method="UPI",amount=2000,reference="TEST1")
        self.assertRedirects(self.client.post("/receipts/new/",data),f"/trips/{trip.pk}/sheet/")
        self.assertContains(self.client.post("/receipts/new/",dict(data,reference="TEST2")),"exceeds")
        self.assertEqual(trip.paid,2000)
        Expense.objects.create(vehicle=self.v,trip=trip,category="Toll",amount=50,review="Approved")
        Expense.objects.create(vehicle=self.v,trip=trip,category="Fuel",amount=150)
        self.assertEqual(self.client.get("/cashbook/").context["net"],1950)
        self.assertEqual(self.client.get("/cashbook/?end=2000-01-01").context["net"],0)

    def test_bad_entries(self):
        trip=self.complete_trip()
        data=dict(vehicle=self.v.pk,driver=self.d.pk,origin="A",destination="B",status="Completed",
                  date=localdate(),start_km=100,end_km=50)
        self.assertContains(self.client.post("/trips/new/",data),"valid end reading")
        other=Vehicle.objects.create(registration="AP02",model="Van")
        self.assertContains(self.client.post("/expenses/new/",dict(vehicle=other.pk,trip=trip.pk,
            category="Fuel",amount=100,date=localdate())),"Select a trip for this vehicle")

    def test_attendance(self):
        data=dict(driver=self.d.pk,date=localdate(),shift="Night",status="Present")
        self.assertRedirects(self.client.post("/attendance/new/",data),"/attendance/")
        self.assertTrue(self.client.post("/attendance/new/",data).context["form"].errors)
        self.client.force_login(User.objects.create_user("visitor"))
        for page in ("attendance","receipts","cashbook","trips/1/sheet"):
            self.assertEqual(self.client.get("/"+page+"/").status_code,403)
