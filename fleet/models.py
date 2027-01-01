import uuid
from decimal import Decimal, ROUND_HALF_UP
from django.core.exceptions import ValidationError
from django.db import models as m
from django.core.validators import MinValueValidator
from django.utils.timezone import localdate

class Vehicle(m.Model):
    active = m.BooleanField(default=True)
    registration=m.CharField(max_length=24,unique=True)
    model=m.CharField(max_length=80)
    vehicle_type = m.CharField(max_length=100, blank=True)
    category = m.CharField(max_length=10, blank=True, choices=[("AC","AC"),("Non AC","Non AC")])
    capacity = m.PositiveSmallIntegerField("Seating capacity", null=True, blank=True, validators=[MinValueValidator(1)])
    def clean(self):
        self.registration=''.join(self.registration.upper().split())
    def __str__(self): return self.registration

class Driver(m.Model):
    active = m.BooleanField(default=True)
    name=m.CharField(max_length=80)
    phone=m.CharField(max_length=20)
    licence=m.CharField(max_length=40,unique=True)
    expiry=m.DateField()
    code=m.CharField("Driver ID",max_length=32,blank=True)
    added_on=m.DateTimeField(null=True,editable=False)

    class Meta:
        constraints=[m.UniqueConstraint(fields=["code"],condition=~m.Q(code=""),name="driver_code")]

    def save(self,*args,**kwargs):
        if self._state.adding:
            from django.utils.timezone import now
            self.added_on=now()
        super().save(*args,**kwargs)

    def __str__(self): return self.name

def choices(*values): return [(v,v) for v in values]

def optional_number():
    return m.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True,
                          validators=[MinValueValidator(0)])


class Booking(m.Model):
    requested_by = m.ForeignKey("auth.User",null=True,editable=False,on_delete=m.PROTECT)
    approved_by = m.ForeignKey("auth.User",null=True,editable=False,on_delete=m.PROTECT,related_name="+")

    date = m.DateField(default=localdate)
    scheduled_time = m.TimeField(blank=True, null=True)
    emergency = m.BooleanField(default=False)
    origin = m.CharField("Pickup location", max_length=80)
    destination = m.CharField("Drop location", max_length=80)
    pickup_reference = m.CharField(max_length=100, blank=True)
    drop_reference = m.CharField(max_length=100, blank=True)
    patient_name = m.CharField(max_length=100, blank=True)
    patient_phone = m.CharField(max_length=100, blank=True)
    patient_email = m.EmailField(blank=True)
    reference_type = m.CharField(max_length=100, blank=True)
    reference = m.CharField(max_length=100, blank=True)
    purpose = m.CharField(max_length=20, blank=True, choices=choices("Patient","Body","Camp"))
    notes = m.CharField(max_length=100, blank=True)
    client = m.CharField(max_length=100, blank=True)
    stage = m.CharField(max_length=16, default="Draft", editable=False, choices=choices("Draft","Approved","Assigned","Cancelled"))

    def __str__(self):
        return f"REQ-{self.pk:06}" if self.pk else "New request"


class Trip(m.Model):
    booking = m.OneToOneField(Booking, null=True, editable=False, on_delete=m.PROTECT)
    reopened = m.BooleanField(default=False, editable=False)
    closed = m.BooleanField(default=False, editable=False)

    @property
    def stage(self):
        if self.closed:
            return "Closed"
        if self.status == "On road" and self.reopened:
            return "Reopened"
        return {"Scheduled":"Assigned","On road":"Started"}.get(self.status,self.status)

    tracker = m.ForeignKey("auth.User",null=True,blank=True,on_delete=m.SET_NULL,
        related_name="tracked_trips",help_text="Only this user may share phone GPS on this trip.")

    vehicle=m.ForeignKey(Vehicle,on_delete=m.PROTECT)
    driver=m.ForeignKey(Driver,on_delete=m.PROTECT)
    origin=m.CharField(max_length=80)
    destination=m.CharField(max_length=80)
    date=m.DateField(default=localdate)
    status=m.CharField(max_length=20,choices=choices("Scheduled","On road","Completed","Cancelled"))
    completed_on = m.DateField(blank=True, null=True, help_text="For completed trips. Defaults to the trip date.")
    client = m.CharField(max_length=100, blank=True)
    scheduled_time = m.TimeField(null=True, blank=True)
    emergency = m.BooleanField(default=False)
    services = m.CharField(max_length=200, blank=True)
    pickup_reference = m.CharField(max_length=100, blank=True)
    drop_reference = m.CharField(max_length=100, blank=True)
    patient_name = m.CharField(max_length=100, blank=True)
    patient_phone = m.CharField(max_length=100, blank=True)
    patient_email = m.EmailField(blank=True)
    reference_type = m.CharField(max_length=100, blank=True)
    reference = m.CharField(max_length=100, blank=True)
    notes = m.CharField(max_length=100, blank=True)
    service_charges = optional_number()
    purpose = m.CharField(max_length=20, blank=True, choices=choices("Patient","Body","Camp"))
    start_km = optional_number()
    end_km = optional_number()
    manual_distance = optional_number()
    waiting_minutes = m.PositiveIntegerField(null=True, blank=True)
    base_fare = optional_number()
    per_km = optional_number()
    per_minute_waiting = optional_number()
    fare_override = optional_number()

    def __str__(self):
        return f"TRP-{self.pk:06}" if self.pk else "New trip"

    @property
    def distance(self):
        if self.manual_distance is not None:
            return self.manual_distance
        if self.end_km is not None and self.start_km is not None:
            return self.end_km - self.start_km

    @property
    def fare(self):
        if self.fare_override is not None:
            return self.fare_override
        amount = ((self.service_charges or 0) + (self.base_fare or 0) + (self.distance or 0)*(self.per_km or 0)
                  + (self.waiting_minutes or 0)*(self.per_minute_waiting or 0))
        return Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @property
    def paid(self):
        return self.receipt_set.filter(posting__reversal__isnull=True).aggregate(total=m.Sum("amount"))["total"] or Decimal("0.00")

    def clean(self):
        if self.status in ("On road","Completed") and self.date and self.date > localdate():
            raise ValidationError("Future trips must be scheduled before dispatch.")
        if self.status=="Completed" and self.completed_on and self.completed_on > localdate():
            raise ValidationError("Completion cannot be in the future.")
        if self.status != "Completed":
            self.completed_on = None
        elif self.completed_on and self.date and self.completed_on < self.date:
            raise ValidationError({"completed_on":"Completion cannot be before dispatch."})
        if self.status in ("On road","Scheduled"):
            if self.vehicle_id and (not self.vehicle.active or Maintenance.objects.filter(
                vehicle_id=self.vehicle_id, status="In service").exists()):
                raise ValidationError({"vehicle":"Vehicle is inactive or in service."})
            if self.driver_id and (not self.driver.active or
                    self.driver.expiry < max(self.date or localdate(),localdate())):
                raise ValidationError({"driver":"Driver inactive or licence expired for this trip."})
        if self.end_km is not None and (self.start_km is None or self.end_km < self.start_km):
            raise ValidationError({"end_km":"Enter a start reading and a valid end reading."})
        if self.status == "Completed" and self.per_km and self.distance is None and self.fare_override is None:
            raise ValidationError("Provide distance or override the fare.")
        if self.pk:
            if self.expense_set.exclude(vehicle_id=self.vehicle_id).exists():
                raise ValidationError("Linked expenses require the same vehicle.")
            paid = self.paid
            if paid and (self.status != "Completed" or self.fare < paid):
                raise ValidationError("Keep the trip completed and cover all existing receipts.")

    class Meta:
        permissions=[("quick_trip","Owner quick entry"),("approve_trip","Approve trip requests")]
        constraints=[m.UniqueConstraint(fields=[field],condition=m.Q(status="On road"),name="busy_"+field,violation_error_message=field.title()+" already on road.") for field in ("vehicle","driver")]

class Expense(m.Model):
    trip = m.ForeignKey(Trip, null=True, blank=True, on_delete=m.PROTECT)
    vendor = m.CharField(max_length=100, blank=True)
    payment_account = m.CharField(max_length=80, blank=True, choices=choices("Cash","Bank","UPI"))

    def clean(self):
        if self.trip_id and self.vehicle_id and self.trip.vehicle_id != self.vehicle_id:
            raise ValidationError({"trip":"Select a trip for this vehicle."})

    odometer = optional_number()
    description = m.CharField(max_length=100, blank=True)
    reference = m.CharField(max_length=100, blank=True)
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
    number = m.CharField("Document / policy number", max_length=80, blank=True)
    issuer = m.CharField("Issuer / insurer", max_length=100, blank=True)
    issued = m.DateField("Valid from", null=True, blank=True)

    def clean(self):
        if self.expiry and self.issued and self.issued > self.expiry:
            raise ValidationError({"expiry":"Expiry cannot precede the start date."})

    vehicle=m.ForeignKey(Vehicle,on_delete=m.PROTECT)
    kind=m.CharField(max_length=30,choices=choices("Insurance","Permit","Fitness","Pollution","Registration","Tax"))
    expiry=m.DateField()
    class Meta:
        constraints=[m.UniqueConstraint(fields=["vehicle","kind"],name="current_document")]

class DocumentScan(m.Model):
    """Keep each scan with its original expiry, including after renewal."""
    document = m.ForeignKey(Document, on_delete=m.PROTECT, related_name="scans")
    expiry = m.DateField()
    number = m.CharField(max_length=80, blank=True)
    uploaded = m.DateTimeField(auto_now_add=True)
    extension = m.CharField(max_length=4)
    data = m.BinaryField()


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


class PaymentAccount(m.Model):
    upi_id = m.CharField("UPI ID",max_length=100,blank=True,
        help_text="Optional for UPI collections. Verify the beneficiary with your bank before use.")
    name = m.CharField(max_length=60,unique=True)
    method = m.CharField(max_length=8,choices=choices("Cash","Bank","UPI"))
    active = m.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.method})"

    def clean(self):
        import re
        if self.upi_id and (self.method!="UPI" or not re.fullmatch(r"[a-zA-Z0-9._-]{2,64}@[a-zA-Z0-9.-]{2,35}",self.upi_id)):
            raise ValidationError({"upi_id":"Use a valid address on a UPI account."})
        if self.pk and self.receipt_set.exists() and PaymentAccount.objects.filter(pk=self.pk).exclude(name=self.name,method=self.method,upi_id=self.upi_id).exists():
            raise ValidationError("Deactivate the used account and create another one.")

    class Meta:
        verbose_name = "payment account"


class Receipt(m.Model):
    payment_account = m.ForeignKey(PaymentAccount, blank=True, null=True, on_delete=m.PROTECT)
    payment_notes = m.CharField(max_length=200, blank=True)

    trip = m.ForeignKey(Trip, on_delete=m.PROTECT, limit_choices_to={"status":"Completed"})
    date = m.DateField(default=localdate)
    method = m.CharField(max_length=8, choices=choices("Cash","Bank","UPI"))
    reference = m.CharField(max_length=80, unique=True, help_text="Unique receipt or bank transaction number")
    amount = m.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])

    def clean(self):
        if self.date and self.date>localdate():
            raise ValidationError({"date":"Future collections cannot be recorded."})
        if self.payment_account_id and (not self.payment_account.active or self.payment_account.method != self.method):
            raise ValidationError({"payment_account":"Select an active account matching this payment method."})
        if self.trip_id and self.amount is not None:
            previous = self.trip.receipt_set.filter(posting__reversal__isnull=True).exclude(pk=self.pk).aggregate(total=m.Sum("amount"))["total"] or 0
            if self.amount + previous > self.trip.fare:
                raise ValidationError({"amount":"Payment exceeds outstanding fare."})


class Attendance(m.Model):
    driver = m.ForeignKey(Driver, on_delete=m.PROTECT)
    date = m.DateField(default=localdate)
    shift = m.CharField(max_length=20, choices=choices("General","Day","Night"))
    status = m.CharField(max_length=20, choices=choices("Present","Absent","Late","Half day","Leave"))
    class Meta:
        constraints = [m.UniqueConstraint(fields=["driver","date","shift"], name="unique_driver_shift")]


class Maintenance(m.Model):
    vehicle = m.ForeignKey(Vehicle, on_delete=m.PROTECT)
    work = m.CharField(max_length=120)
    due = m.DateField()
    status = m.CharField(max_length=20, choices=choices("Scheduled","In service","Completed","Cancelled"))
    current_odometer = optional_number()
    next_due_date = m.DateField(null=True, blank=True)
    next_due_odometer = optional_number()
    workshop = m.CharField(max_length=100, blank=True)
    notes = m.CharField(max_length=200, blank=True)

    def clean(self):
        if self.due and self.next_due_date and self.next_due_date < self.due:
            raise ValidationError({"next_due_date":"Choose a date on or after the service."})
        if self.current_odometer is not None and self.next_due_odometer is not None and self.next_due_odometer < self.current_odometer:
            raise ValidationError({"next_due_odometer":"Cannot be below the current reading."})
        if self.vehicle_id and self.status == "In service" and Trip.objects.filter(
            vehicle_id=self.vehicle_id, status="On road"
        ).exists():
            raise ValidationError("Complete the active trip before starting service.")


class AdditionalService(m.Model):
    name = m.CharField("Service name", max_length=80, unique=True)
    charges = m.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    active = m.BooleanField(default=True)

    def __str__(self):
        return self.name


class Rate(m.Model):
    vehicle_type = m.CharField(max_length=80, blank=True)
    active = m.BooleanField(default=True)
    is_default = m.BooleanField(default=False)

    class Meta:
        constraints = [m.UniqueConstraint(fields=["vehicle_type"], condition=m.Q(is_default=True,active=True),
            name="default_vehicle_rate", violation_error_message="An active default already exists for this vehicle type.")]

    name = m.CharField(max_length=80, unique=True)
    base_fare = optional_number()
    per_km = optional_number()
    per_minute_waiting = optional_number()

    def __str__(self):
        return self.name


class Ticket(m.Model):
    subject = m.CharField(max_length=100)
    priority = m.CharField(max_length=12, choices=choices("Normal","High","Urgent"))
    status = m.CharField(max_length=16, choices=choices("Open","In progress","Closed"), default="Open")
    details = m.TextField(max_length=1000)
    resolution = m.TextField(blank=True, max_length=1000)
    raised_by = m.CharField(max_length=150, editable=False)
    date = m.DateField(auto_now_add=True)

    def clean(self):
        if self.status == "Closed" and not self.resolution.strip():
            raise ValidationError({"resolution":"Explain how this issue was resolved."})


class Posting(m.Model):
    receipt = m.OneToOneField(Receipt, on_delete=m.PROTECT, null=True)
    expense = m.OneToOneField(Expense, on_delete=m.PROTECT, null=True)
    reversal_of = m.OneToOneField("self", on_delete=m.PROTECT, null=True, related_name="reversal")
    date = m.DateField()
    reference = m.CharField(max_length=160)
    debit = m.CharField(max_length=120)
    credit = m.CharField(max_length=120)
    amount = m.DecimalField(max_digits=12,decimal_places=2)
    operator = m.CharField(max_length=150)
    recorded = m.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ("view","add")
        permissions = [("reverse_posting","Reverse posted entries")]


class Site(m.Model):
    code = m.CharField(max_length=32, blank=True)
    description = m.CharField(max_length=180, blank=True)
    address = m.CharField(max_length=240, blank=True)

    class Meta:
        constraints = [m.UniqueConstraint(fields=["code"], condition=~m.Q(code=""), name="unique_site_code")]

    name = m.CharField(max_length=80,unique=True)
    latitude = m.DecimalField(max_digits=9,decimal_places=6)
    longitude = m.DecimalField(max_digits=9,decimal_places=6)
    radius_metres = m.PositiveIntegerField(default=100,validators=[MinValueValidator(1)])

    def __str__(self):
        return self.name

    def clean(self):
        if self.pk and Site.objects.filter(pk=self.pk).exclude(
                latitude=self.latitude, longitude=self.longitude, radius_metres=self.radius_metres
        ).exists() and MobileShift.objects.filter(site=self, departed=None).exclude(status="Rejected").exists():
            raise ValidationError("Close open shifts before moving this geofence.")
        for key,limit in (("latitude",90),("longitude",180)):
            value=getattr(self,key)
            if value is not None and abs(value)>limit:
                raise ValidationError({key:"Coordinates outside valid range."})


class Checkin(m.Model):
    attendance = m.OneToOneField(Attendance,on_delete=m.PROTECT)
    site = m.ForeignKey(Site,on_delete=m.PROTECT)
    distance = m.PositiveIntegerField()
    recorded_by = m.CharField(max_length=150)
    arrived = m.DateTimeField(auto_now_add=True)
    departed = m.DateTimeField(null=True)
    photo = m.BinaryField(null=True)

    class Meta:
        permissions = [("view_photo","View private check-in photos")]


class Company(m.Model):
    inventory = m.BooleanField(default=True)
    """Row 1 is the local business. Other rows are independent customer presets."""
    code = m.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = m.CharField(max_length=80, default="Eagle Contractors")
    product = m.CharField(max_length=40, default="Fleet")
    address = m.CharField(max_length=200, blank=True)
    contact = m.CharField(max_length=80, blank=True)
    gstin = m.CharField("GSTIN", max_length=15, blank=True)
    theme = m.CharField(max_length=20, choices=choices("Ocean","Indigo","Forest","Amber"), default="Ocean")
    light_sidebar = m.BooleanField(default=False)
    dark_mode = m.BooleanField(default=False)
    logo = m.BinaryField(null=True)
    favicon = m.BinaryField(null=True)
    letterhead = m.BinaryField(null=True)
    plan = m.CharField(max_length=40, default="Office")
    renewal = m.DateField(null=True, blank=True, help_text="Leave empty for a lifetime plan.")
    fee = m.DecimalField(max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    billing = m.CharField(max_length=20, choices=choices("One-time","Monthly","Yearly"), default="One-time")
    finance = m.BooleanField(default=True)
    hr = m.BooleanField("HR & attendance", default=True)
    support = m.BooleanField(default=True)
    updated = m.DateTimeField(auto_now=True)

    @property
    def overdue(self):
        return bool(self.renewal and self.renewal < localdate())


class Overhead(m.Model):
    date = m.DateField(default=localdate)
    category = m.CharField(max_length=32, choices=choices(
        "Salaries", "Rent", "Utilities", "Interest", "Depreciation", "Tax", "Other"
    ))
    description = m.CharField(max_length=150)
    amount = m.DecimalField(max_digits=12, decimal_places=2,
                            validators=[MinValueValidator(Decimal("0.01"))])
    recorded_by = m.CharField(max_length=150, editable=False)

    class Meta:
        permissions = [("owner_report", "View owner profit and dispatch reports")]

class NamedRecord(m.Model):
    name = m.CharField(max_length=90, unique=True)

    class Meta:
        abstract = True

    def __str__(self):
        return self.name


class Department(NamedRecord):
    pass


class Employee(m.Model):
    phone = m.CharField(max_length=25,blank=True)
    email = m.EmailField(blank=True)
    emergency_contact = m.CharField(max_length=80,blank=True)
    location = m.CharField(max_length=80,blank=True)
    grade = m.CharField(max_length=30,blank=True)
    date_of_birth = m.DateField(null=True, blank=True)
    gender = m.CharField(max_length=100, blank=True)
    marital_status = m.CharField(max_length=100, blank=True)
    spouse_name = m.CharField(max_length=100, blank=True)
    blood_group = m.CharField(max_length=100, blank=True)
    father_name = m.CharField(max_length=100, blank=True)
    mother_name = m.CharField(max_length=100, blank=True)
    personal_phone = m.CharField(max_length=100, blank=True)
    personal_email = m.EmailField(blank=True)
    emergency_phone = m.CharField(max_length=100, blank=True)
    emergency_relation = m.CharField(max_length=100, blank=True)
    manager = m.CharField(max_length=100, blank=True)
    cost_center = m.CharField(max_length=100, blank=True)
    effective_from = m.DateField(null=True, blank=True)
    previous_company = m.CharField(max_length=100, blank=True)
    previous_job_title = m.CharField(max_length=100, blank=True)
    employment_type = m.CharField(max_length=100, blank=True)
    previous_location = m.CharField(max_length=100, blank=True)
    from_date = m.DateField(null=True, blank=True)
    to_date = m.DateField(null=True, blank=True)
    documents = m.CharField(max_length=100, blank=True)
    verification = m.CharField(max_length=100, blank=True)
    aadhaar_last4 = m.CharField("Aadhaar last 4 digits", max_length=4, blank=True)
    pan_last4 = m.CharField("PAN last 4 characters", max_length=4, blank=True)

    def clean(self):
        if self.from_date and self.to_date and self.from_date > self.to_date:
            raise ValidationError({"to_date":"Employment cannot end before it starts."})
        if self.aadhaar_last4 and (len(self.aadhaar_last4)!=4 or not self.aadhaar_last4.isdigit()):
            raise ValidationError({"aadhaar_last4":"Use only the last four digits."})
        if self.pan_last4 and (len(self.pan_last4)!=4 or not self.pan_last4.isalnum()):
            raise ValidationError({"pan_last4":"Use only the last four characters."})

    previous_employment = m.CharField(max_length=180,blank=True)
    salary_plan = m.ForeignKey("SalaryPlan",blank=True,null=True,on_delete=m.PROTECT)
    leave_policy = m.ForeignKey("LeavePolicy",blank=True,null=True,on_delete=m.PROTECT)

    code = m.CharField(max_length=30, unique=True)
    name = m.CharField(max_length=90)
    department = m.ForeignKey(Department, on_delete=m.PROTECT)
    designation = m.CharField(max_length=70)
    shift = m.CharField(max_length=40, default="Day")
    joined = m.DateField(default=localdate)
    active = m.BooleanField(default=True)

    def __str__(self):
        return f"{self.code} · {self.name}"


def options(*names):
    return [(name, name) for name in names]


class Timesheet(m.Model):
    employee = m.ForeignKey(Employee, on_delete=m.PROTECT)
    date = m.DateField(default=localdate)
    status = m.CharField(max_length=20, choices=options("Present","Absent","Half day","Leave"))
    hours = m.DecimalField(max_digits=4, decimal_places=2, default=8)

    class Meta:
        unique_together = ("employee","date")

    def clean(self):
        if self.employee_id and self.date and self.status in ("Present","Half day") and Leave.objects.filter(
                employee_id=self.employee_id,status="Approved",date__lte=self.date,until__gte=self.date).exists():
            raise ValidationError("Attendance conflicts with approved leave.")
        if self.hours is not None and (not 0 <= self.hours <= 24 or
                self.status in ("Absent","Leave") and self.hours):
            raise ValidationError("Enter 0–24 hours. Absence and leave require zero hours.")


class Leave(m.Model):
    employee = m.ForeignKey(Employee, on_delete=m.PROTECT)
    date = m.DateField("First day", default=localdate)
    until = m.DateField()
    reason = m.CharField(max_length=150)
    status = m.CharField(max_length=15, default="Pending", choices=options("Pending","Approved","Rejected"))

    def clean(self):
        if self.date and self.until and self.employee_id:
            if self.until < self.date:
                raise ValidationError("End date precedes start.")
            if self.status=="Approved" and (Timesheet.objects.filter(employee_id=self.employee_id,
                    date__range=(self.date,self.until),status__in=["Present","Half day"]).exists() or
                    MobileShift.objects.filter(employee_id=self.employee_id,date__range=(self.date,self.until))
                    .exclude(status="Rejected").exists()):
                raise ValidationError("Leave conflicts with attendance.")
            if self.status == "Approved" and self.employee.leave_policy_id:
                policy = self.employee.leave_policy
                if self.date.year != self.until.year:
                    raise ValidationError("Split leave requests by calendar year.")
                prior = Leave.objects.filter(employee_id=self.employee_id,status="Approved",date__year=self.date.year).exclude(pk=self.pk)
                used = sum(policy.days(row.date,row.until) for row in prior)
                if used+policy.days(self.date,self.until)>LeaveCredit.allowance(self.employee,self.date.year):
                    raise ValidationError("Annual leave allowance exceeded.")
            if self.status != "Rejected" and Leave.objects.exclude(pk=self.pk).exclude(
                    status="Rejected").filter(employee_id=self.employee_id,
                    date__lte=self.until,until__gte=self.date).exists():
                raise ValidationError("An overlapping leave already exists.")


def money():
    return m.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])


class Payroll(m.Model):
    paid_on = m.DateField(null=True, editable=False)
    journal = m.OneToOneField(Posting, null=True, editable=False, on_delete=m.PROTECT)

    employee = m.ForeignKey(Employee, on_delete=m.PROTECT)
    date = m.DateField("Month (select the first day)")
    basic = money()
    allowance = money()
    deductions = money()
    advance_recovery = money()
    status = m.CharField(max_length=15, choices=options("Draft","Paid"), default="Draft")

    class Meta:
        unique_together = ("employee","date")

    @property
    def net(self):
        return self.basic + self.allowance - self.deductions - self.advance_recovery

    def clean(self):
        if self.date and self.date.day != 1:
            raise ValidationError("Choose the first day of the payroll month.")
        if None not in (self.basic,self.allowance,self.deductions,self.advance_recovery) and self.net < 0:
            raise ValidationError("Deductions exceed earnings.")


class Warehouse(NamedRecord):
    location = m.CharField(max_length=100)


class Supplier(NamedRecord):
    phone = m.CharField(max_length=24)


class Item(m.Model):
    sku = m.CharField(max_length=40, unique=True)
    name = m.CharField(max_length=90)
    warehouse = m.ForeignKey(Warehouse, on_delete=m.PROTECT)
    unit = m.CharField(max_length=20, default="pcs")
    reorder = m.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.sku} · {self.name} · {self.warehouse}"

    @property
    def available(self):
        incoming = self.transfers_in.aggregate(n=m.Sum("quantity"))["n"] or 0
        return incoming + sum(q if kind in ("Receive","Return") else -q
                              for kind,q in self.movement_set.values_list("kind","quantity"))

    @property
    def stock_value(self):
        value = self.transfers_in.aggregate(n=m.Sum("transfer_value"))["n"] or Decimal(0)
        for move in self.movement_set.select_related("journal"):
            if move.kind=="Transfer":
                value -= move.transfer_value
            elif move.journal_id:
                value += move.journal.amount if move.kind in ("Receive","Return") else -move.journal.amount
        return value

    def clean(self):
        if self.pk and (self.movement_set.exists() or self.transfers_in.exists()) and Item.objects.filter(pk=self.pk).exclude(
                warehouse_id=self.warehouse_id, unit=self.unit, sku=self.sku, name=self.name).exists():
            raise ValidationError("Stock exists. Create another SKU for a different part, warehouse or unit.")


class Movement(m.Model):
    destination = m.ForeignKey(Item,blank=True,null=True,on_delete=m.PROTECT,related_name="transfers_in",
        help_text="Transfers only. Choose the same part and unit in a different warehouse.")
    original_issue = m.ForeignKey("self",blank=True,null=True,on_delete=m.PROTECT,related_name="returns",
        limit_choices_to={"kind":"Issue"},help_text="Returns only. Use the original vehicle issue.")
    transfer_value = m.DecimalField(max_digits=12, decimal_places=2, null=True, editable=False)

    def __str__(self):
        return f"{self.reference} · {self.item} · {self.vehicle or self.kind}"

    unit_cost = m.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Receive: unit price paid from Bank. Issue: leave blank for weighted average.")
    journal = m.OneToOneField(Posting, null=True, editable=False, on_delete=m.PROTECT)

    reference = m.CharField(max_length=60, unique=True)
    date = m.DateField(default=localdate)
    item = m.ForeignKey(Item, on_delete=m.PROTECT)
    kind = m.CharField(max_length=12,choices=options("Receive","Issue","Return","Transfer"))
    quantity = m.PositiveIntegerField(validators=[MinValueValidator(1)])
    supplier = m.ForeignKey(Supplier, blank=True, null=True, on_delete=m.PROTECT)
    vehicle = m.ForeignKey(Vehicle, blank=True, null=True, on_delete=m.PROTECT)
    operator = m.CharField(max_length=150, editable=False)

    def clean(self):
        if self.kind=="Receive" and not self.unit_cost:
            raise ValidationError("Enter purchase cost per unit.")
        if self.kind!="Transfer" and self.destination_id:
            raise ValidationError("Destination applies to transfers only.")
        if self.kind!="Return" and self.original_issue_id:
            raise ValidationError("Original issue applies to returns only.")
        if self.kind in ("Return","Transfer") and (self.supplier_id or self.vehicle_id or self.unit_cost is not None):
            raise ValidationError("Leave supplier, vehicle and cost blank for returns and transfers.")
        if self.kind=="Return":
            if not self.original_issue_id:
                raise ValidationError("Select the original issue.")
            issue=self.original_issue
            used=issue.returns.aggregate(n=m.Sum("quantity"))["n"] or 0
            if issue.kind!="Issue" or not issue.journal_id or issue.item_id!=self.item_id:
                raise ValidationError("Select a valued issue of this item.")
            if self.quantity and used+self.quantity>issue.quantity:
                raise ValidationError("Return exceeds unreturned quantity.")
        if self.kind=="Transfer" and self.item_id:
            if not self.destination_id or self.destination.warehouse_id==self.item.warehouse_id:
                raise ValidationError("Select a different warehouse.")
            if self.destination.name.casefold()!=self.item.name.casefold() or self.destination.unit!=self.item.unit:
                raise ValidationError("Destination part name and unit must match.")
        if self.kind in ("Issue","Transfer") and self.item_id and Movement.objects.filter(item_id=self.item_id,journal=None).exclude(kind="Transfer").exists():
            raise ValidationError("Unvalued stock history. Reconcile opening stock before issuing.")
        if self.kind=="Issue" and self.unit_cost is not None:
            raise ValidationError("Leave cost blank for an issue.")
        if self.quantity and self.unit_cost and self.quantity*self.unit_cost >= 10**10:
            raise ValidationError("Movement value exceeds journal limit.")
        if self.date and self.date > localdate():
            raise ValidationError("Future movements are unavailable.")
        if self.item_id and Item.objects.filter(pk=self.item_id).exists():
            ids=[self.item_id]
            if self.destination_id:
                ids.append(self.destination_id)
            latest = Movement.objects.filter(m.Q(item_id__in=ids)|m.Q(destination_id__in=ids)).order_by("-date").first()
            if latest and self.date and self.date < latest.date:
                raise ValidationError("Use a date on or after the last movement.")
            if self.kind in ("Issue","Transfer") and self.quantity and self.quantity > self.item.available:
                raise ValidationError("Insufficient stock.")
        if self.kind == "Issue" and (not self.vehicle_id or self.supplier_id):
            raise ValidationError("Select a vehicle only for issues.")
        if self.kind == "Receive" and (not self.supplier_id or self.vehicle_id):
            raise ValidationError("Select a supplier only for receipts.")


class Transaction(m.Model):
    description = m.CharField(max_length=240, blank=True)
    reference = m.CharField(max_length=60, unique=True)
    date = m.DateField(default=localdate)
    kind = m.CharField(max_length=12, choices=options("Revenue","Expense"))
    head = m.CharField(max_length=60)
    account = m.CharField(max_length=16, choices=options("Cash","Bank","UPI"))
    party = m.CharField(max_length=80, blank=True)
    amount = m.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(Decimal("0.01"))])
    posting = m.OneToOneField(Posting, on_delete=m.PROTECT, null=True, editable=False)


class LoginWindow(m.Model):
    address_hash = m.CharField(max_length=64, primary_key=True)
    expires = m.DateTimeField()
    attempts = m.PositiveIntegerField(default=0)


class AuditEvent(m.Model):
    recorded = m.DateTimeField(auto_now_add=True)
    actor = m.CharField(max_length=150)
    entity = m.CharField(max_length=60)
    object_id = m.PositiveBigIntegerField()
    action = m.CharField(max_length=10)

    class Meta:
        default_permissions = ("view",)


class Party(NamedRecord):
    kind = m.CharField(max_length=30, default="Customer")
    phone = m.CharField(max_length=25,blank=True)
    address = m.CharField(max_length=180,blank=True)
    gstin = m.CharField(max_length=15,blank=True)
    active = m.BooleanField(default=True)


class SalaryPlan(NamedRecord):
    basic = money()
    allowance = money()
    deductions = money()

    def clean(self):
        if None not in (self.basic,self.allowance,self.deductions) and self.basic+self.allowance < self.deductions:
            raise ValidationError("Deductions exceed salary.")


class Holiday(NamedRecord):
    date = m.DateField(unique=True)


class AttendancePolicy(m.Model):
    shift = m.CharField(max_length=40,unique=True,help_text="Exact shift name on the employee profile")
    active = m.BooleanField(default=False,help_text="Apply to new mobile check-ins for this shift")
    starts = m.TimeField()
    ends = m.TimeField()
    grace_in = m.PositiveSmallIntegerField("Grace in (minutes)",default=0)
    grace_out = m.PositiveSmallIntegerField("Grace out (minutes)",default=0)
    weekly_off = m.CharField(max_length=70,blank=True,help_text="Example Sat, Sun. Leave empty for no weekly off.")
    weekend_punch = m.CharField(max_length=12,choices=options("Allow","Review","Disallow"),default="Review")
    holiday_punch = m.CharField(max_length=12,choices=options("Allow","Review","Disallow"),default="Review")
    missing_checkout = m.CharField("Past missing checkout suggestion",max_length=12,
                                    choices=options("Review","Half day","Absent"),default="Review")
    no_punch = m.CharField("Past no punch suggestion",max_length=12,
                           choices=options("Review","Absent"),default="Review")

    class Meta:
        verbose_name_plural="attendance policies"

    def __str__(self):
        return self.shift

    def clean(self):
        days=[d.strip().title() for d in self.weekly_off.split(",") if d.strip()]
        if any(d not in ("Mon","Tue","Wed","Thu","Fri","Sat","Sun") for d in days):
            raise ValidationError({"weekly_off":"Enter weekday abbreviations such as Sat, Sun."})
        self.weekly_off=", ".join(dict.fromkeys(days))
        if self.starts and self.starts==self.ends:
            raise ValidationError("Start and end times must differ.")
        if max(self.grace_in or 0,self.grace_out or 0)>1440:
            raise ValidationError("Grace time cannot exceed one day.")

    def off(self,day):
        return ("Mon","Tue","Wed","Thu","Fri","Sat","Sun")[day.weekday()] in self.weekly_off.split(", ")


class LeavePolicy(NamedRecord):
    days_per_year = m.PositiveSmallIntegerField(default=12)
    exclude_sundays = m.BooleanField(default=True)
    exclude_holidays = m.BooleanField(default=True)

    def days(self,start,end):
        from datetime import timedelta
        holidays = set(Holiday.objects.filter(date__range=(start,end)).values_list("date",flat=True)) if self.exclude_holidays else set()
        return sum(day not in holidays and not (self.exclude_sundays and day.weekday()==6)
                   for day in (start+timedelta(days=i) for i in range((end-start).days+1)))


class Account(NamedRecord):
    category = m.CharField(max_length=60, blank=True)
    description = m.CharField(max_length=240, blank=True)
    code = m.CharField(max_length=20, unique=True)
    kind = m.CharField(max_length=10, choices=options("Revenue","Expense"))
    active = m.BooleanField(default=True)

    def clean(self):
        if len(self.name or "")>60:
            raise ValidationError("Use up to 60 characters for the account name.")
        if self.pk and Account.objects.filter(pk=self.pk).exclude(name=self.name,kind=self.kind,code=self.code).exists():
            raise ValidationError("Deactivate this account and create a new code.")


class TrackPoint(m.Model):
    trip = m.ForeignKey(Trip,on_delete=m.CASCADE)
    recorded = m.DateTimeField(auto_now_add=True)
    latitude = m.DecimalField(max_digits=9,decimal_places=6)
    longitude = m.DecimalField(max_digits=9,decimal_places=6)
    accuracy = m.PositiveIntegerField()

    class Meta:
        default_permissions = ("view",)


class PaymentProof(m.Model):
    receipt = m.OneToOneField(Receipt, on_delete=m.PROTECT)
    data = m.BinaryField()
    extension = m.CharField(max_length=4)


class OrganizationEntry(m.Model):
    kind = m.CharField(max_length=30,choices=choices("Position","Grade","Location","Cost center","Document","Shift","Attendance policy"))
    code = m.CharField(max_length=20)
    name = m.CharField(max_length=40)
    description = m.CharField(max_length=200,blank=True)
    active = m.BooleanField(default=True)

    class Meta:
        verbose_name = "organization entry"
        constraints = [m.UniqueConstraint(fields=["kind","code"],name="org_code")]

    def __str__(self):
        return self.name


class MobileProfile(m.Model):
    duty_gps = m.BooleanField("Require continuous duty GPS",default=False,
        help_text="Always required for designations containing the word Driver. Enable here for other employees.")

    @property
    def requires_gps(self):
        import re
        return self.duty_gps or bool(re.search(r"\bdriver\b",self.employee.designation,re.I))

    employee = m.OneToOneField(Employee, on_delete=m.PROTECT)
    user = m.OneToOneField("auth.User", on_delete=m.PROTECT)
    site = m.ForeignKey(Site, on_delete=m.PROTECT)
    require_selfie = m.BooleanField(default=False)
    active = m.BooleanField(default=True)

    class Meta:
        verbose_name = "mobile assignment"

    def clean(self):
        if self.pk and MobileShift.objects.filter(profile=self, departed=None).exclude(
                status="Rejected").exists():
            raise ValidationError("Close or reject the open shift before editing the assignment.")

    def __str__(self):
        return f"{self.employee} · {self.site}"


class MobileShift(m.Model):
    duty_gps = m.BooleanField(default=False)
    zone_ok = m.BooleanField(default=False)

    @property
    def monitoring(self):
        return self.duty_gps and self.departed is None and self.status != "Rejected"

    @property
    def attendance_status(self):
        if not self.monitoring:
            return self.status
        from django.utils.timezone import now
        from datetime import timedelta
        signal=getattr(self,"shiftsignal",None)
        if self.zone_ok and not self.policy_note and signal and signal.state=="Sharing" and signal.updated>=now()-timedelta(seconds=150):
            return "Present"
        return "Pending"

    exit_distance = m.PositiveIntegerField(null=True)
    exit_accuracy = m.PositiveIntegerField(null=True)
    shift_name = m.CharField(max_length=100, blank=True)

    profile = m.ForeignKey(MobileProfile, on_delete=m.PROTECT)
    employee = m.ForeignKey(Employee, on_delete=m.PROTECT)
    site = m.ForeignKey(Site, on_delete=m.PROTECT)
    user = m.ForeignKey("auth.User", on_delete=m.PROTECT)
    date = m.DateField(default=localdate)
    arrived = m.DateTimeField()
    departed = m.DateTimeField(null=True)
    distance = m.PositiveIntegerField()
    accuracy = m.PositiveIntegerField()
    radius = m.PositiveIntegerField()
    photo = m.BinaryField(null=True)
    status = m.CharField(max_length=12,choices=options("Pending","Approved","Rejected"))
    reviewer = m.CharField(max_length=150,blank=True)
    reason = m.CharField(max_length=180,blank=True)
    timesheet = m.OneToOneField(Timesheet, null=True, on_delete=m.PROTECT)
    policy_note = m.CharField(max_length=160,blank=True,editable=False)
    earliest_exit = m.DateTimeField(null=True,editable=False)

    class Meta:
        permissions = [("review_shift_photos", "Review mobile attendance selfies")]
        constraints = [
            m.UniqueConstraint(fields=["employee","date"],condition=~m.Q(status="Rejected"),name="mobile_day"),
            m.UniqueConstraint(fields=["employee"],condition=m.Q(departed=None)&~m.Q(status="Rejected"),name="mobile_open"),
        ]


class PartyType(NamedRecord):
    name = m.CharField(max_length=30, unique=True)
    active = m.BooleanField(default=True)

    class Meta:
        verbose_name = "party type"
        ordering = ["name"]


class RouteStop(NamedRecord):
    name = m.CharField("Location", max_length=80, unique=True)
    kind = m.CharField(max_length=8, choices=choices("Both", "Pickup", "Drop"), default="Both")
    code = m.CharField("Landmark", max_length=100, blank=True)
    active = m.BooleanField(default=True)

    class Meta:
        verbose_name = "route stop"
        ordering = ["name"]


class EmployeePosition(m.Model):
    shift = m.OneToOneField(MobileShift, on_delete=m.CASCADE)
    latitude = m.DecimalField(max_digits=9, decimal_places=6)
    longitude = m.DecimalField(max_digits=9, decimal_places=6)
    accuracy = m.PositiveIntegerField()
    updated = m.DateTimeField(auto_now=True)

    class Meta:
        default_permissions = ("view",)


class EmployeePortrait(m.Model):
    employee = m.OneToOneField(Employee, on_delete=m.CASCADE, related_name="portrait")
    image = m.BinaryField()
    updated = m.DateTimeField(auto_now=True)

    class Meta:
        default_permissions = ()


class LeaveCredit(m.Model):
    employee = m.ForeignKey(Employee, on_delete=m.PROTECT)
    policy = m.ForeignKey(LeavePolicy, on_delete=m.PROTECT)
    kind = m.CharField(max_length=20, choices=options("Comp Off", "Extra Leave"))
    date = m.DateField("Work date", default=localdate)
    days = m.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    reason = m.CharField(max_length=180)
    proof = m.BinaryField(null=True)
    extension = m.CharField(max_length=4, blank=True)
    requested_by = m.ForeignKey("auth.User", on_delete=m.PROTECT, related_name="+")
    requested = m.DateTimeField(auto_now_add=True)
    status = m.CharField(max_length=10, default="Pending", choices=options("Pending","Approved","Rejected"))
    reviewer = m.ForeignKey("auth.User", on_delete=m.PROTECT, related_name="+", null=True, blank=True)
    reviewed = m.DateTimeField(null=True, blank=True)
    decision = m.CharField(max_length=180, blank=True)

    class Meta:
        default_permissions = ("view","add","change")
        constraints = [m.UniqueConstraint(fields=["employee","kind","date"],
            condition=~m.Q(status="Rejected"), name="leave_credit_once")]

    def clean(self):
        if self.date and self.employee_id:
            if self.date > localdate() or self.date < self.employee.joined:
                raise ValidationError("Choose a work date between joining and today.")
            if not self.employee.active or not self.employee.leave_policy_id:
                raise ValidationError("Select an active employee with a leave policy.")
            if self.policy_id and self.employee.leave_policy_id != self.policy_id:
                raise ValidationError("Leave policy changed. Reject and request again.")
        if self.kind == "Comp Off" and self.days and self.days != 1:
            raise ValidationError("Request one compensatory day per work date.")

    @classmethod
    def allowance(cls, employee, year):
        credits = cls.objects.filter(employee=employee, policy_id=employee.leave_policy_id,
            date__year=year, status="Approved").aggregate(total=m.Sum("days"))["total"] or 0
        return employee.leave_policy.days_per_year + credits


class ShiftSignal(m.Model):
    shift = m.OneToOneField(MobileShift, on_delete=m.CASCADE)
    state = m.CharField(max_length=20, choices=options("Sharing","GPS off","No fix","Stopped"))
    updated = m.DateTimeField(auto_now=True)

    class Meta:
        default_permissions = ()


class ShiftPoint(m.Model):
    shift = m.ForeignKey(MobileShift, on_delete=m.CASCADE)
    captured = m.DateTimeField(db_index=True)
    latitude = m.DecimalField(max_digits=9, decimal_places=6)
    longitude = m.DecimalField(max_digits=9, decimal_places=6)
    accuracy = m.PositiveIntegerField()

    class Meta:
        default_permissions = ()
        constraints = [m.UniqueConstraint(fields=["shift","captured"], name="shift_capture_once")]
