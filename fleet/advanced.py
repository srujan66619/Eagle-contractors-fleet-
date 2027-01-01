import csv
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from django import forms
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models.functions import Coalesce
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, get_object_or_404
from django.utils.timezone import localdate, now
from django.views.decorators.http import require_POST
from .models import Payroll, Posting, Trip, TrackPoint
from .owner import csv_row
from .views import Period


def document(company, pays):
    """Generate one self-contained PDF page per selected payroll record."""
    pages = []
    for pay in pays:
        lines = [company, "PAYSLIP    /    "+pay.date.strftime("%B %Y"), str(pay.employee),
                 pay.employee.designation, pay.status, "", "Basic", "Allowance",
                 "Deductions", "Advance recovery", "NET PAY"]
        values = [pay.basic,pay.allowance,pay.deductions,pay.advance_recovery,pay.net]
        content = ["0.06 0.15 0.25 rg","40 702 510 2 re f","40 370 510 2 re f"]
        def label(text,x,y,size):
            data=text.encode("cp1252","replace").hex()
            content.append(f"BT /F {size} Tf {x} {y} Td <{data}> Tj ET")
        for i,line in enumerate(lines):
            label(line,42,760-i*38,min(19,820/max(1,len(line))))
        for i,value in enumerate(values):
            label(f"INR {value:,.2f}",345,532-i*38,14)
        pages.append("\n".join(content).encode())
    ids=" ".join(f"{4+2*i} 0 R" for i in range(len(pages)))
    objects=[b"<< /Type /Catalog /Pages 2 0 R >>",
             f"<< /Type /Pages /Count {len(pages)} /Kids [{ids}] >>".encode(),
             b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    for page in pages:
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F 3 0 R >> >> /Contents {len(objects)+2} 0 R >>".encode())
        objects.append(f"<< /Length {len(page)} >>\nstream\n".encode()+page+b"\nendstream")
    data=bytearray(b"%PDF-1.4\n")
    offsets=[]
    for i,obj in enumerate(objects,1):
        offsets.append(len(data))
        data.extend(f"{i} 0 obj\n".encode()+obj+b"\nendobj\n")
    start=len(data)
    data.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    for pos in offsets:
        data.extend(f"{pos:010} 00000 n \n".encode())
    data.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF".encode())
    return HttpResponse(bytes(data),content_type="application/pdf",headers={"Content-Disposition":"attachment; filename=payslips.pdf"})


@login_required
@permission_required("fleet.view_payroll",raise_exception=True)
def payslips(request):
    period=Period(request.GET)
    rows=period.restrict(Payroll.objects.select_related("employee")).order_by("-date","employee__name")
    if request.GET.get("employee"):
        rows=rows.filter(employee__code=request.GET["employee"])
    if request.method=="POST":
        ids=[int(v) for v in request.POST.getlist("selected") if v.isdecimal() and len(v)<16]
        if not 1<=len(ids)<=200:
            return HttpResponse("Select 1 to 200 records.",status=400)
        selected=list(rows.filter(pk__in=ids))
        if selected:
            return document(request.brand.name,selected)
        return HttpResponse("No matching records.",status=400)
    return render(request,"payslips.html",dict(rows=rows,period=period,key="payslips"))


@login_required
@permission_required(["fleet.view_posting","fleet.view_trip","fleet.view_expense","fleet.view_receipt"],raise_exception=True)
def analysis(request):
    today=localdate()
    period=Period(request.GET if "start" in request.GET or "end" in request.GET else dict(start=today.replace(day=1),end=today))
    totals=defaultdict(Decimal)
    for entry in period.restrict(Posting.objects.all()):
        for name,value in ((entry.credit,entry.amount),(entry.debit,-entry.amount)):
            if name=="Trip revenue" or name.startswith(("Revenue · ","Expense · ")):
                totals[name]+=value
    parties=defaultdict(lambda:[0,Decimal(0),Decimal(0)])
    trips=Trip.objects.filter(status="Completed").annotate(done=Coalesce("completed_on","date"))
    for trip in period.restrict(trips,"done").prefetch_related("expense_set__posting__reversal"):
        group=parties[trip.client or "Unassigned"]
        group[0]+=1
        group[1]+=trip.fare
        group[2]+=sum(e.amount for e in trip.expense_set.all() if e.review=="Approved" and not hasattr(getattr(e,"posting",None),"reversal"))
    rows=[(name,n,fare,cost,fare-cost) for name,(n,fare,cost) in sorted(parties.items())]
    if "csv" in request.GET and not period.is_valid():
        return HttpResponse("Check the report dates.", status=400)
    if request.GET.get("csv")=="profit":
        response=HttpResponse(content_type="text/csv",headers={"Content-Disposition":"attachment; filename=profit-loss.csv"})
        writer=csv.writer(response)
        writer.writerow(["Posted account","Income less expense (INR)"])
        writer.writerows(csv_row(row) for row in sorted(totals.items()))
        writer.writerow(["Net",sum(totals.values())])
        return response
    if "csv" in request.GET and period.is_valid():
        response=HttpResponse(content_type="text/csv",headers={"Content-Disposition":"attachment; filename=parties.csv"})
        writer=csv.writer(response)
        writer.writerow(["Party","Trips","Fares","Direct expenses","Margin"])
        writer.writerows(csv_row(row) for row in rows)
        return response
    return render(request,"analysis.html",dict(period=period,rows=rows,totals=sorted(totals.items()),
        net=sum(totals.values()),key="analysis",quarter=today.replace(month=3*((today.month-1)//3)+1,day=1),
        year=today.replace(month=4,day=1,year=today.year-int(today.month<4)),today=today))


class Position(forms.Form):
    latitude=forms.DecimalField(min_value=-90,max_value=90,decimal_places=6)
    longitude=forms.DecimalField(min_value=-180,max_value=180,decimal_places=6)
    accuracy=forms.IntegerField(min_value=0,max_value=100000)


@login_required
@require_POST
def locate(request,pk):
    trip=get_object_or_404(Trip,pk=pk,tracker=request.user,status="On road")
    form=Position(request.POST)
    if not form.is_valid():
        return HttpResponse(status=400)
    if not trip.trackpoint_set.filter(recorded__gt=now()-timedelta(seconds=10)).exists():
        TrackPoint.objects.create(trip=trip,**form.cleaned_data)
    return HttpResponse(status=204)


@login_required
def routes(request):
    trips=Trip.objects.filter(status="On road").select_related("vehicle","driver")
    manager=request.user.has_perms(["fleet.view_trackpoint","fleet.view_trip"])
    day=request.GET.get("day","")
    if day:
        if not manager:
            return HttpResponse(status=403)
        from datetime import date
        try:
            day=date.fromisoformat(day)
        except ValueError:
            return HttpResponse("Invalid date.",status=400)
        trips=Trip.objects.filter(trackpoint__recorded__date=day).distinct().select_related("vehicle","driver")
    elif not manager:
        trips=trips.filter(tracker=request.user)
    if "points" in request.GET:
        trip=get_object_or_404(trips,pk=request.GET["points"] if request.GET["points"].isdigit() else 0)
        points=trip.trackpoint_set.all()
        if day:
            points=points.filter(recorded__date=day)
        points=points.order_by("-pk").values("latitude","longitude","recorded","accuracy")[:500]
        return JsonResponse(dict(points=list(points)[::-1]))
    return render(request,"routes.html",dict(trips=trips,key="routes",manager=manager,day=day))
