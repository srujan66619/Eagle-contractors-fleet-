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

    def test_service_and_eligibility(self):
        from datetime import timedelta
        from .models import Maintenance
        job=Maintenance.objects.create(vehicle=self.v,work="Oil change",due=localdate(),status="In service")
        data=dict(driver=self.d.pk,vehicle=self.v.pk,origin="A",destination="B",date=localdate(),status="On road")
        self.assertContains(self.client.get("/"),"Oil change")
        self.assertContains(self.client.post("/trips/new/",data),"inactive or in service")
        job.status="Completed"
        job.save()
        self.d.expiry=localdate()-timedelta(days=1)
        self.d.save()
        self.assertContains(self.client.post("/trips/new/",data),"licence expired")
        self.assertFalse(Trip.objects.exists())

    def test_post_and_reverse(self):
        from .models import Posting,Receipt
        from .views import review_token
        t=self.complete_trip()
        r=Receipt.objects.create(trip=t,amount=300,method="Cash",reference="R1")
        e=Expense.objects.create(vehicle=self.v,category="Fuel",amount=100,review="Approved")
        for kind,obj in [("receipt",r),("expense",e)]:
            obj.refresh_from_db()
            data=dict(kind=kind,id=obj.pk,token=review_token(obj))
            self.assertRedirects(self.client.post("/ledger/",data),"/ledger/")
            self.assertEqual(self.client.post("/ledger/",data).status_code,404)
        self.assertEqual(self.client.get("/expenses/1/").status_code,409)
        ledger=self.client.get("/ledger/").context
        self.assertEqual(ledger["total"],400)
        self.assertIn(("Cash",300,100,200),ledger["accounts"])
        for item in list(Posting.objects.all()):
            self.assertRedirects(self.client.post("/ledger/",dict(kind="reverse",id=item.pk,reason="Correction")),"/ledger/")
        self.assertEqual(t.paid,0)
        self.assertEqual(self.client.get("/cashbook/").context["net"],0)
        self.assertTrue(all(net==0 for _,d,c,net in self.client.get("/ledger/").context["accounts"]))

    def test_site(self):
        from .models import Site,Checkin
        site=Site.objects.create(name="Yard",latitude=17,longitude=78)
        data=dict(site=site.pk,driver=self.d.pk,shift="Day",latitude=17,longitude=79,accuracy=5)
        self.assertContains(self.client.post("/checkins/",data),"Outside the site")
        data.update(longitude=78)
        self.assertRedirects(self.client.post("/checkins/",data),"/checkins/")
        entry=Checkin.objects.get()
        self.assertEqual(entry.distance,0)
        self.assertContains(self.client.post("/checkins/",data),"Already marked")
        self.assertRedirects(self.client.post("/checkins/",{"close":entry.pk}),"/checkins/")
        entry.refresh_from_db()
        self.assertIsNotNone(entry.departed)

    def test_ticket(self):
        data=dict(subject="Brake noise",priority="Urgent",status="Closed",details="Inspect")
        self.assertContains(self.client.post("/tickets/new/",data),"Explain how")
        self.assertRedirects(self.client.post("/tickets/new/",dict(data,resolution="Repaired")),"/tickets/")
        self.assertContains(self.client.get("/tickets/"),"Repaired")

    def test_staff_boundary(self):
        self.client.force_login(User.objects.create_user("restricted"))
        for page in ("ledger","checkins","sites","maintenance","tickets","rates"):
            self.assertEqual(self.client.get("/"+page+"/").status_code,403)
        self.assertNotContains(self.client.get("/"),"General ledger")

    def test_default_groups(self):
        from django.contrib.auth.models import Group
        user=User.objects.create_user("clerk")
        user.groups.add(Group.objects.get(name="Eagle Accounts"))
        self.client.force_login(user)
        self.assertEqual(self.client.get("/ledger/").status_code,200)
        self.assertEqual(self.client.get("/manager/").status_code,403)
        self.assertEqual(self.client.post("/ledger/",{"kind":"reverse","id":"1"}).status_code,403)
        self.assertEqual(self.client.get("/checkins/").status_code,403)

    def test_brand_settings(self):
        from .models import Company
        self.assertContains(self.client.get("/branding/"),"Brand assets")
        self.assertContains(self.client.get("/branding/"),'value="Eagle Contractors"')
        form=dict(name="North Transport",product="Dispatch",theme="Indigo",dark_mode="on")
        self.assertRedirects(self.client.post("/branding/",form),"/branding/?saved=1")
        self.assertContains(self.client.get("/"),"North Transport")
        self.assertTrue(Company.objects.get(pk=1).dark_mode)
        self.client.force_login(User.objects.create_user("limited"))
        self.assertEqual(self.client.post("/branding/",form).status_code,403)
        self.assertEqual(self.client.get("/clients/").status_code,403)

    def test_client_plan(self):
        from .models import Company
        from .branding import customer_config
        from .provision import provision
        import json
        preset=Company(name="Coastal",hr=False,finance=False)
        profile=json.loads(customer_config(preset))
        provision(profile)
        self.assertContains(self.client.get("/"),"Coastal")
        for page in ("clients","attendance","invoices","expenses","performance","ledger","checkins"):
            self.assertEqual(self.client.get("/"+page+"/").status_code,403)
        profile.update(name="New",hr=True)
        provision(profile)
        self.assertEqual(Company.objects.get(pk=1).name,"Coastal")
        self.assertEqual(self.client.get("/attendance/").status_code,200)
        with self.assertRaises(RuntimeError):
            provision(json.loads(customer_config(Company())))

    def test_performance(self):
        self.complete_trip()
        Expense.objects.create(vehicle=self.v,amount=30,review="Approved",category="Fuel")
        self.assertContains(self.client.get("/performance/?csv=1"),"2500.00")
        self.assertContains(self.client.get("/performance/"),"AP01")
