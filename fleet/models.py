from decimal import Decimal
from django.db import models as m
from django.core.validators import MinValueValidator
from django.utils.timezone import localdate

class Vehicle(m.Model):
    registration=m.CharField(max_length=24,unique=True)
    model=m.CharField(max_length=80)
    def clean(self):
        self.registration=''.join(self.registration.upper().split())
    def __str__(self): return self.registration

class Driver(m.Model):
    name=m.CharField(max_length=80)
    phone=m.CharField(max_length=20)
    licence=m.CharField(max_length=40,unique=True)
    expiry=m.DateField()
    def __str__(self): return self.name

def choices(*values): return [(v,v) for v in values]

class Trip(m.Model):
    vehicle=m.ForeignKey(Vehicle,on_delete=m.PROTECT)
    driver=m.ForeignKey(Driver,on_delete=m.PROTECT)
    origin=m.CharField(max_length=80)
    destination=m.CharField(max_length=80)
    date=m.DateField(default=localdate)
    status=m.CharField(max_length=20,choices=choices("Scheduled","On road","Completed","Cancelled"))
    class Meta:
        constraints=[m.UniqueConstraint(fields=[field],condition=m.Q(status="On road"),name="busy_"+field,violation_error_message=field.title()+" already on road.") for field in ("vehicle","driver")]

class Expense(m.Model):
    review=m.CharField(max_length=16,choices=choices("Pending","Approved","Rejected"),default="Pending",editable=False)
    reviewer=m.CharField(max_length=150,blank=True,editable=False)
    class Meta:
        permissions=[("review_expense","Review expenses")]
    vehicle=m.ForeignKey(Vehicle,on_delete=m.PROTECT)
    date=m.DateField(default=localdate)
    category=m.CharField(max_length=20,choices=choices("Fuel","Maintenance","Toll","Insurance","Other"))
    amount=m.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(Decimal("0.01"))])
    litres=m.DecimalField(max_digits=9,decimal_places=2,null=True,blank=True,validators=[MinValueValidator(0)])
    notes=m.CharField(max_length=180,blank=True)

class Document(m.Model):
    vehicle=m.ForeignKey(Vehicle,on_delete=m.PROTECT)
    kind=m.CharField(max_length=30,choices=choices("Insurance","Permit","Fitness","Pollution","Registration","Tax"))
    expiry=m.DateField()
    class Meta:
        constraints=[m.UniqueConstraint(fields=["vehicle","kind"],name="current_document")]

class Invoice(m.Model):
    number=m.CharField(max_length=50,unique=True)
    client=m.CharField(max_length=100)
    due=m.DateField()
    amount=m.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(Decimal("0.01"))])
    received=m.DecimalField(max_digits=12,decimal_places=2,default=0,validators=[MinValueValidator(0)])
    class Meta:
        constraints=[m.CheckConstraint(condition=m.Q(received__lte=m.F("amount")),name="within_total",violation_error_message="Received exceeds invoice amount.")]
    @property
    def balance(self): return self.amount-self.received
