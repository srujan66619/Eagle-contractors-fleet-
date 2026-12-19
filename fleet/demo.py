"""Synthetic example records for the isolated practice launcher."""
from datetime import timedelta
from django.db import transaction
from django.utils.timezone import localdate
from .models import Vehicle, Driver, Trip, Expense, Receipt, Overhead, Document


@transaction.atomic
def seed():
    if Vehicle.objects.exists():
        return
    from .models import AdditionalService, Rate
    Rate.objects.create(name="Practice standard",base_fare=300,per_km=10,is_default=True)
    for name in ("Driver Tip","Parking","Nursing","Oxygen","Technician","Ventilator","Waiting Time","Water Service"):
        AdditionalService.objects.get_or_create(name=name, defaults={"charges":100})
    today = localdate()
    from .models import PaymentAccount, Booking, OrganizationEntry
    PaymentAccount.objects.create(name="Demo collections",method="UPI")
    Booking.objects.create(origin="Depot",destination="Airport",client="Demo Logistics")
    Booking.objects.create(origin="Office",destination="Station",stage="Approved")
    OrganizationEntry.objects.create(kind="Position",name="Dispatcher",code="OPS")
    van = Vehicle.objects.create(registration="DEMO01", model="Truck", category="AC")
    driver = Driver.objects.create(name="Ravi (Demo)",phone="0000000000",
                                    licence="DEMO1",expiry=today+timedelta(days=120))
    trip = Trip.objects.create(vehicle=van,driver=driver,date=today,status="Completed",
        origin="Hyderabad",destination="Vijayawada",manual_distance=275,fare_override=10000)
    Receipt.objects.create(trip=trip,method="Bank",reference="DEMO-001",amount=7000)
    Expense.objects.create(vehicle=van,trip=trip,category="Fuel",amount=2500,review="Approved",reviewer="Demo")
    Expense.objects.create(vehicle=van,trip=trip,category="Toll",amount=500,review="Pending")
    Overhead.objects.create(category="Rent",description="Daily office rent",amount=1000,recorded_by="Demo")
    Document.objects.create(vehicle=van,kind="Insurance",expiry=today+timedelta(days=12))
    Trip.objects.create(vehicle=van,driver=driver,date=today,status="Scheduled",
                        origin="Vijayawada",destination="Guntur")
    from .models import (Company, Employee, Department, Timesheet, Leave, Payroll,
                         Supplier, Warehouse, Item, Movement, Posting, Transaction)
    Company.objects.update_or_create(pk=1,defaults={"light_sidebar":False,"product":"Business Suite"})
    from .models import Party, SalaryPlan, LeavePolicy
    party=Party.objects.create(name="Demo Logistics")
    Trip.objects.update(client=party.name)
    plan=SalaryPlan.objects.create(name="Day shift",basic=19000,allowance=1500)
    policy=LeavePolicy.objects.create(name="Annual leave")
    for n,(name,department,role) in enumerate([
        ("Ravi","Transport","Driver"),("Meena","Accounts","Accountant"),("Kiran","Stores","Storekeeper")],1):
        person=Employee.objects.create(salary_plan=plan,leave_policy=policy,code=f"E00{n}",name=name,designation=role,
            department=Department.objects.get_or_create(name=department)[0])
        Timesheet.objects.create(employee=person,status="Present")
        Payroll.objects.create(employee=person,date=today.replace(day=1),basic=18000+n*1000,allowance=1500)
    Leave.objects.create(employee=person,date=today+timedelta(days=2),until=today+timedelta(days=3),reason="Personal")
    from .models import Site
    Site.objects.create(name="Practice site",latitude=17,longitude=78,radius_metres=100)
    store=Warehouse.objects.create(name="Central depot",location="Hyderabad")
    supplier=Supplier.objects.create(name="Demo Auto Parts",phone="0000000000")
    from .accounting import integrate
    def move(**values):
        movement=Movement(**values)
        integrate(movement,"Demo")
        movement.save()
    for n,name in enumerate(["Oil filter","Brake pad","Tyre"]):
        item=Item.objects.create(sku=f"P0{n}",name=name,warehouse=store,reorder=4)
        move(unit_cost=[100,200,750][n],reference=f"GR-{n}",item=item,kind="Receive",quantity=10-3*n,supplier=supplier,operator="Demo")
    move(reference="OUT-1",item=item,kind="Issue",quantity=2,vehicle=van,operator="Demo")
    branch=Warehouse.objects.create(name="Branch",location="Practice depot")
    Item.objects.create(sku="BR-TYRE",name="Tyre",warehouse=branch,reorder=1)
    posting=Posting.objects.create(date=today,reference="DEMO-J1",debit="Bank",credit="Revenue · Rental",amount=1500,operator="Demo")
    Transaction.objects.create(reference=posting.reference,kind="Revenue",head="Rental",account="Bank",amount=1500,posting=posting)
    # A week of practice dispatches. Closed training runs have no billable fare.
    for n in range(1,6):
        vehicle=Vehicle.objects.create(registration=f"DEMO0{n+1}",model="Tipper",category="Non AC")
        operator=Driver.objects.create(name=["Kiran","Arun","Raju","Siva","Mani"][n-1]+" (Demo)",
            phone="0000000000",licence=f"TRAIN{n}",expiry=today+timedelta(days=100))
        for offset,volume in enumerate([3,5,2,4,1,3,2],1):
            if n<=volume:
                Trip.objects.create(vehicle=vehicle,driver=operator,date=today-timedelta(days=offset),
                    status="Completed",origin="Depot",destination="Training yard",client="Training",fare_override=0)
        if n<=2:
            Trip.objects.create(vehicle=vehicle,driver=operator,date=today,status="On road",
                origin="Hyderabad",destination="Warangal" if n==1 else "Nalgonda")
