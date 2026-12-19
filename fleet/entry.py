"""Field groups shared by create and edit screens."""
from django import forms
from .models import Movement, Booking, Vehicle, Trip, Employee, Expense, Maintenance, Transaction, Party, Rate

GROUPS = {
    Movement: [("Stock movement","kind reference date item quantity"),
               ("Purchase or issue","supplier unit_cost vehicle"),
               ("Return or transfer","original_issue destination")],
    Vehicle: [("Vehicle details", "registration model vehicle_type category capacity active")],
    Trip: [
        ("Schedule & route", "date scheduled_time emergency origin pickup_reference destination drop_reference"),
        ("Patient details", "patient_name patient_phone patient_email reference_type reference purpose notes"),
        ("Dispatch", "vehicle driver status completed_on client tracker"),
        ("Additional services", "services service_charges"),
        ("Distance & waiting", "start_km end_km manual_distance waiting_minutes"),
        ("Pricing · INR", "base_fare per_km per_minute_waiting fare_override"),
    ],
    Employee: [
        ("Employee", "code name phone email joined active"),
        ("Personal details", "date_of_birth gender marital_status spouse_name blood_group personal_phone personal_email father_name mother_name aadhaar_last4 pan_last4"),
        ("Emergency contact", "emergency_contact emergency_phone emergency_relation"),
        ("Office", "department designation grade location cost_center manager effective_from shift"),
        ("Salary & leave", "salary_plan leave_policy"),
        ("Previous employment", "previous_company previous_job_title employment_type previous_location from_date to_date previous_employment"),
        ("Documents & verification", "documents verification"),
    ],
    Expense: [("Vehicle expense", "vehicle date category payment_account amount odometer description vendor reference notes trip litres")],
    Maintenance: [("Schedule maintenance", "vehicle due work status current_odometer next_due_date next_due_odometer workshop notes")],
    Transaction: [("Transaction details", "kind head account party amount date description reference")],
    Rate: [("Rate card", "name vehicle_type base_fare per_km per_minute_waiting is_default active")],
}

GROUPS[Booking] = GROUPS[Trip][:2] + [("Billing", "client")]

LABELS = {
    Trip: dict(date="Scheduled date", origin="Pickup location", destination="Drop location",
               emergency="Emergency trip", patient_phone="Phone number", patient_email="Email"),
    Expense: dict(category="Expense head", odometer="Odometer reading"),
    Maintenance: dict(due="Schedule date", work="Service type", workshop="Vendor"),
    Transaction: dict(kind="Transaction type", head="Revenue / expense head", account="Payment account"),
    Rate: dict(is_default="Default for vehicle type", per_minute_waiting="Per minute rate (waiting)"),
}


def configure(form, model):
    for name, label in LABELS.get(model, {}).items():
        form.fields[name].label = label
    if model in (Trip,Booking):
        form.fields["scheduled_time"].widget = forms.TimeInput(format="%H:%M", attrs={"type":"time"})
        form.fields["reference"].widget.attrs["list"] = "party-list"
    if model in (Party, Trip, Booking):
        form.fields["kind" if model is Party else "reference_type"].widget.attrs["list"] = "party-types"
    if model not in GROUPS:
        return []
    return [(title, [form[name] for name in names.split()]) for title, names in GROUPS[model]]
