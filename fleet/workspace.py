from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.utils.timezone import localdate
from django.shortcuts import render
from .navigation import navigation
from .views import modules
from .models import Posting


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
            label="Present today"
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
    return render(request,"dashboard.html",dict(key=key,panel=panel,stats=stats,tables=tables))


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
    rows=[(employee,[marks.get((employee.pk,d),"·") for d in days])
          for employee in Employee.objects.filter(joined__lte=end).order_by("name")]
    return render(request,"calendar.html",dict(key="calendar",month=month,days=days,rows=rows))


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
