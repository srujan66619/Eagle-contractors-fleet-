"""Synthetic example records for the isolated practice launcher."""
from datetime import timedelta
from django.db import transaction
from django.utils.timezone import localdate
from .models import Vehicle, Driver, Trip, Expense, Receipt, Overhead, Document


@transaction.atomic
def seed():
    if Vehicle.objects.exists():
        return
    today = localdate()
    van = Vehicle.objects.create(registration="DEMO01", model="Truck")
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
