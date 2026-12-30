import csv
from decimal import Decimal, ROUND_HALF_UP

from django import forms
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import localdate, now
from django.views.decorators.http import require_POST

from .documents import validate_upload
from .models import Employee, Leave, LeaveCredit, MobileProfile, Payroll, Timesheet
from .owner import csv_row

ACCESS = ["fleet.view_leavecredit","fleet.view_employee","fleet.view_leave"]


class CreditForm(forms.ModelForm):
    attachment = forms.FileField(required=False, label="Proof · PDF, JPG or PNG up to 5 MB")

    class Meta:
        model = LeaveCredit
        fields = ["employee","kind","date","days","reason"]
        widgets = {"date": forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["employee"].queryset = Employee.objects.filter(active=True,leave_policy__isnull=False).order_by("name")

    def clean_attachment(self):
        file = self.cleaned_data["attachment"]
        if file:
            self.instance.extension = validate_upload(file)
            self.instance.proof = file.read()
        return file


class CreditFilter(forms.Form):
    employee = forms.ModelChoiceField(Employee.objects.select_related("leave_policy").order_by("name"),
                                      required=False, empty_label="All employees")
    year = forms.IntegerField(min_value=1,max_value=9999)
    status = forms.ChoiceField(choices=[("","All statuses"),("Pending","Pending"),
                                       ("Approved","Approved"),("Rejected","Rejected")],required=False)


@login_required
@permission_required(ACCESS, raise_exception=True)
@transaction.atomic
def credits(request):
    if request.method=="POST" and not request.user.has_perm("fleet.add_leavecredit"):
        raise PermissionDenied
    filters = CreditFilter(request.GET or {"year":localdate().year},auto_id="filter_%s")
    rows = LeaveCredit.objects.select_related("employee","policy","requested_by","reviewer").defer("proof")
    employee = None
    balance = None
    if filters.is_valid():
        employee,year,status = (filters.cleaned_data[k] for k in ("employee","year","status"))
        rows = rows.filter(date__year=year)
        if employee:
            rows = rows.filter(employee=employee)
            policy = employee.leave_policy
            if policy:
                granted = LeaveCredit.allowance(employee,year)
                used = sum(policy.days(r.date,r.until) for r in Leave.objects.filter(
                    employee=employee, date__year=year, status="Approved"))
                balance = dict(policy=policy, credits=granted-policy.days_per_year, used=used, remaining=granted-used)
        if status:
            rows = rows.filter(status=status)
    else:
        rows = rows.none()
    form = CreditForm(request.POST if request.method=="POST" else None, request.FILES or None,
                      initial={"employee":employee, "days":1})
    if form.is_valid():
        row = form.instance
        row.policy = row.employee.leave_policy
        row.requested_by = request.user
        try:
            with transaction.atomic():
                row.full_clean()
                row.save()
            return redirect(f"/credits/?year={row.date.year}&employee={row.employee_id}")
        except (IntegrityError,ValidationError):
            form.add_error(None,"Check the details. Only one open or approved credit per type and work date is allowed.")
    own = MobileProfile.objects.filter(user=request.user).values_list("employee_id",flat=True).first()
    return render(request,"credits.html",dict(key="credits",form=form,filters=filters,balance=balance,
                  rows=rows.order_by("-pk"),own=own,selected=employee))


@login_required
@permission_required(ACCESS+["fleet.change_leavecredit"], raise_exception=True)
@require_POST
@transaction.atomic
def decide(request, pk):
    row = get_object_or_404(LeaveCredit.objects.select_for_update(),pk=pk)
    if row.status!="Pending":
        return HttpResponse("This request was already reviewed.",status=409)
    if row.requested_by_id==request.user.pk or MobileProfile.objects.filter(employee=row.employee,user=request.user).exists():
        raise PermissionDenied
    row.status = request.POST.get("status","")
    row.decision = request.POST.get("decision","").strip()
    if row.status not in ("Approved","Rejected") or not 1<=len(row.decision)<=180:
        return HttpResponse("Choose a decision and enter a reason.",status=400)
    if row.status=="Approved":
        try:
            row.full_clean()
        except ValidationError as exc:
            return HttpResponse(" ".join(exc.messages),content_type="text/plain",status=409)
    row.reviewer = request.user
    row.reviewed = now()
    row.save()
    return redirect(f"/credits/?year={row.date.year}&employee={row.employee_id}")


@login_required
@permission_required(ACCESS,raise_exception=True)
def proof(request, pk):
    row = get_object_or_404(LeaveCredit,pk=pk,proof__isnull=False)
    return HttpResponse(bytes(row.proof),content_type="application/octet-stream",headers={
        "Content-Disposition":f'attachment; filename="credit-{row.pk}.{row.extension}"',
        "X-Content-Type-Options":"nosniff"})


class HoursForm(forms.Form):
    month = forms.DateField(input_formats=["%Y-%m"],widget=forms.DateInput(format="%Y-%m",attrs={"type":"month"}))
    employee = forms.ModelChoiceField(Employee.objects.order_by("name"),required=False,empty_label="All employees")
    target = forms.DecimalField(label="Target hours",max_digits=5,decimal_places=2,min_value=Decimal("0.01"),max_value=744)
    factor = forms.DecimalField(label="Overtime multiplier",max_digits=4,decimal_places=2,min_value=0,required=False)
    day = forms.DecimalField(label="Hours per credit day",max_digits=4,decimal_places=2,
                             min_value=Decimal("0.01"),max_value=24,required=False)


@login_required
@permission_required(["fleet.view_employee","fleet.view_timesheet","fleet.view_payroll"],raise_exception=True)
def monthly(request):
    form = HoursForm(request.GET or None, initial={"month":localdate()})
    heads = ["Employee","Code","Target h","Worked h","Under h","Extra h","Base gross ₹",
             "Possible loss ₹","Overtime ₹","Projected gross ₹","Alternative credit days"]
    rows = []
    if form.is_valid():
        values = form.cleaned_data
        month, target, factor, day = (values[k] for k in ("month","target","factor","day"))
        staff = Employee.objects.order_by("name","pk")
        if values["employee"]:
            staff = staff.filter(pk=values["employee"].pk)
        worked = dict(Timesheet.objects.filter(date__month=month.month,date__year=month.year,
                      status__in=["Present","Half day"]).values_list("employee_id").annotate(total=Sum("hours")))
        pay = {p.employee_id:p.basic+p.allowance for p in Payroll.objects.filter(date=month)}
        def rounded(value):
            return value.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
        for person in staff:
            if not person.active and person.pk not in worked and person.pk not in pay:
                continue
            hours = worked.get(person.pk,Decimal(0))
            under,extra = max(target-hours,0),max(hours-target,0)
            gross = pay.get(person.pk)
            loss = overtime = projected = ""
            if gross is not None:
                loss = rounded(gross*under/target)
                if factor is not None:
                    overtime = rounded(gross*extra*factor/target)
                    projected = gross-loss+overtime
            rows.append([person.name,person.code,target,hours,under,extra,gross if gross is not None else "",
                         loss,overtime,projected,rounded(extra/day) if day else ""])
        if "csv" in request.GET:
            response=HttpResponse(content_type="text/csv",headers={"Content-Disposition":"attachment; filename=monthly-hours.csv"})
            writer=csv.writer(response)
            writer.writerow(heads)
            writer.writerows(csv_row(row) for row in rows)
            return response
    return render(request,"monthlyhours.html",dict(key="monthlyhours",form=form,heads=heads,rows=rows))
