from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.utils.timezone import localdate
from django.shortcuts import render
from .navigation import navigation
from .views import modules
from .models import Posting, MobileShift, Employee, Timesheet, Leave
from django import forms


class AttendanceDay(forms.Form):
    day = forms.DateField(widget=forms.DateInput(attrs={"type":"date"}))
    employee = forms.ModelChoiceField(Employee.objects.order_by("name","pk"),
                                      required=False,empty_label="All employees")


def attendance_summary(request, today):
    """One status per employee. Only recorded absences count as absent."""
    from collections import Counter
    form = AttendanceDay(request.GET if "day" in request.GET else {"day":today})
    if not form.is_valid():
        return form, []
    day = form.cleaned_data["day"]
    staff = Employee.objects.filter(joined__lte=day,active=True)
    if form.cleaned_data["employee"]:
        staff=staff.filter(pk=form.cleaned_data["employee"].pk)
    codes=staff.values_list("pk",flat=True)
    statuses=dict.fromkeys(codes,"No record")
    for pk in Leave.objects.filter(employee_id__in=codes,status="Approved",date__lte=day,
                                   until__gte=day).values_list("employee_id",flat=True):
        statuses[pk]="Leave"
    for shift in MobileShift.objects.filter(employee_id__in=codes,date=day).exclude(
            status="Rejected").select_related("shiftsignal").defer("photo"):
        statuses[shift.employee_id]="Pending" if shift.attendance_status=="Pending" else "Present"
    statuses.update(Timesheet.objects.filter(employee_id__in=codes,date=day).values_list("employee_id","status"))
    counts=Counter(statuses.values())
    return form,[(k,counts[k]) for k in ("Present","Pending","Absent","Half day","Leave","No record")]



@login_required
def dashboard(request,key):
    panel=next((p for p in navigation(request)["panels"] if p["slug"]==key),None)
    if not panel:
        raise PermissionDenied
    today=localdate()
    stats=[]
    tables=[]
    for path,label in panel["links"]:
        if path not in modules:
            continue
        rows=modules[path].objects.select_related().order_by("-pk")
        if path=="items":
            low=[(str(i),f"{i.available} {i.unit}",f"Minimum {i.reorder}") for i in rows if i.available<=i.reorder]
            stats.append((path,"Low stock",len(low)))
            tables.append((path,"Reorder list",low[:8]))
        if path=="timesheets":
            rows=rows.filter(date=today,status="Present")
            label="Present timesheets today"
        if path=="leaves":
            rows=rows.filter(status="Pending")
            label="Pending leave"
        if path=="payroll":
            rows=rows.filter(date=today.replace(day=1))
            stats.append((path,"Month net pay",f"₹{sum(r.net for r in rows):,.2f}"))
        elif path in ("employees","timesheets","leaves","items","suppliers","warehouses","transactions","receipts","invoices","expenses"):
            stats.append((path,label,rows.count()))
        columns={"employees":("name","designation","department"),"leaves":("employee","date","until"),
                 "payroll":("employee","net","status"),"movements":("item","kind","quantity"),
                 "expenses":("category","amount","review"),"receipts":("reference","method","amount")}
        if path in columns:
            tables.append((path,label,[[getattr(r,col) for col in columns[path]] for r in rows[:6]]))
    attendance=None
    summary=[]
    if key=="hrm" and request.user.has_perms(
            ["fleet.view_employee","fleet.view_mobileshift","fleet.view_timesheet","fleet.view_leave"]):
        attendance,summary=attendance_summary(request,today)
    if key=="hrm" and request.user.has_perm("fleet.view_mobileshift"):
        shifts = MobileShift.objects.filter(date=today).exclude(status="Rejected").select_related(
            "employee","shiftsignal","site").defer("photo").order_by("-arrived")
        present, pending = [], []
        for shift in shifts:
            state = shift.attendance_status
            if state=="Pending":
                pending.append((shift.employee,shift.site,state))
            elif not shift.departed and state in ("Approved","Present"):
                present.append((shift.employee,shift.shift_name,state))
        stats.extend([("punches","Mobile on duty today",len(present)),
                      ("shiftreview","Pending mobile today",len(pending))])
        if pending:
            tables.insert(0,("shiftreview","Pending mobile today",pending[:8]))
        if present:
            tables.insert(0,("punches","Mobile on duty today",present[:8]))
    if any(path=="ledger" for path,_ in panel["links"]) and key=="finance":
        entries=Posting.objects.filter(date__range=(today.replace(day=1),today))
        income=cost=0
        for row in entries:
            for account,value in ((row.credit,row.amount),(row.debit,-row.amount)):
                if account.startswith(("Trip revenue","Revenue · ")):
                    income+=value
                if account.startswith("Expense · "):
                    cost-=value
        stats=[("ledger",title,f"₹{amount:,.2f}") for title,amount in
               (("Posted revenue",income),("Posted expenses",cost),("Posted net",income-cost))]
        tables.insert(0,("ledger","Month journal",entries.order_by("-date","-pk").values_list("reference","debit","amount")[:8]))
    return render(request,"dashboard.html",dict(key=key,panel=panel,stats=stats,tables=tables,attendance=attendance,summary=summary))


@login_required
def calendar_view(request):
    import calendar
    from datetime import date
    from .models import Employee, Timesheet, Leave
    if not request.user.has_perms(["fleet.view_employee","fleet.view_timesheet","fleet.view_leave"]):
        raise PermissionDenied
    try:
        month=date.fromisoformat(request.GET.get("month",localdate().strftime("%Y-%m"))+"-01")
    except ValueError:
        month=localdate().replace(day=1)
    days=range(1,calendar.monthrange(month.year,month.month)[1]+1)
    end=month.replace(day=days[-1])
    marks={}
    for row in Leave.objects.filter(status="Approved",date__lte=end,until__gte=month):
        for day in range(max(row.date,month).day,min(row.until,end).day+1):
            marks[row.employee_id,day]="L"
    for row in Timesheet.objects.filter(date__range=(month,end)):
        marks[row.employee_id,row.date.day]=row.status[0]
    if request.user.has_perm("fleet.view_mobileshift"):
        for shift in MobileShift.objects.filter(date__range=(month,end), timesheet=None).exclude(
                status="Rejected").select_related("shiftsignal").defer("photo"):
            mark = "?" if shift.attendance_status=="Pending" else "D"
            marks.setdefault((shift.employee_id,shift.date.day),mark)
    rows=[]
    suggestions=[]
    from .models import AttendancePolicy, Holiday
    if request.user.has_perms(["fleet.view_attendancepolicy","fleet.view_mobileshift"]):
        policies={p.shift:p for p in AttendancePolicy.objects.filter(active=True)}
        holidays=set(Holiday.objects.filter(date__range=(month,end)).values_list("date",flat=True))
        missing=set(MobileShift.objects.filter(date__range=(month,end),departed=None)
                    .exclude(status="Rejected").values_list("employee_id","date"))
    else:
        policies={}
    today=localdate()
    for employee in Employee.objects.filter(joined__lte=end).order_by("name"):
        rows.append((employee,[marks.get((employee.pk,d),"·") for d in days]))
        policy=policies.get(employee.shift)
        if not policy or not employee.active:
            continue
        for d in days:
            day=month.replace(day=d)
            if not employee.joined<=day<today:
                continue
            if (employee.pk,day) in missing:
                suggestions.append((employee,day,"Missing checkout",policy.missing_checkout))
            elif (employee.pk,d) not in marks and day not in holidays and not policy.off(day):
                suggestions.append((employee,day,"No punch",policy.no_punch))
    return render(request,"calendar.html",dict(key="calendar",month=month,days=days,rows=rows,suggestions=suggestions))


@login_required
def daybook(request):
    from collections import defaultdict
    from .views import Period
    if not request.user.has_perms(["fleet.view_posting","fleet.view_receipt","fleet.view_expense"]):
        raise PermissionDenied
    period=Period(request.GET)
    selected=period.restrict(Posting.objects.all()).order_by("date","id")
    balances=defaultdict(int)
    daily={}
    for entry in selected:
        for name,value in ((entry.debit,entry.amount),(entry.credit,-entry.amount)):
            daily.setdefault((entry.date,name),[0,0])[0 if value>0 else 1]+=abs(value)
    start=period.cleaned_data.get("start")
    if start:
        for entry in Posting.objects.filter(date__lt=start):
            balances[entry.debit]+=entry.amount
            balances[entry.credit]-=entry.amount
    rows=[]
    for (date,name),(debit,credit) in sorted(daily.items()):
        opening=balances[name]
        balances[name]+=debit-credit
        rows.append((date,name,opening,debit,credit,balances[name]))
    return render(request,"daybook.html",dict(key="daybook",period=period,rows=rows))
