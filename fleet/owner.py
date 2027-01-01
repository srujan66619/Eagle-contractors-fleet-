import csv
from calendar import monthrange
from collections import defaultdict
from decimal import Decimal

from django import forms
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import Prefetch, Sum
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import render
from django.utils.timezone import localdate

from .models import Expense, Overhead, Receipt, Trip

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


class Window(forms.Form):
    date = forms.DateField(widget=forms.DateInput(attrs={"type":"date"}))
    period = forms.ChoiceField(choices=[("day","Day"),("month","Month")])


def amount(query):
    return query.aggregate(total=Sum("amount"))["total"] or ZERO


def csv_row(values):
    for value in values:
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            value = "'" + value
        yield value


@login_required
@permission_required(["fleet.owner_report","fleet.view_trip","fleet.view_expense",
                      "fleet.view_receipt","fleet.view_overhead"], raise_exception=True)
def report(request):
    today=localdate()
    form=Window({"period":request.GET.get("period","day"),"date":request.GET.get("date",today)})
    if not form.is_valid():
        return render(request,"owner.html",{"form":form,"key":"owner"},status=400)
    anchor=form.cleaned_data["date"]
    start=end=anchor
    if form.cleaned_data["period"]=="month":
        start=anchor.replace(day=1)
        end=anchor.replace(day=monthrange(anchor.year,anchor.month)[1])
    dates=(start,end)
    receipts=Receipt.objects.filter(posting__reversal__isnull=True)
    completed=(Trip.objects.filter(status="Completed")
               .annotate(earned=Coalesce("completed_on","date"))
               .filter(earned__range=dates).select_related("driver","vehicle")
               .prefetch_related(Prefetch("receipt_set",queryset=receipts,to_attr="payments"))
               .order_by("-earned","-pk"))
    vehicles=defaultdict(lambda: [ZERO, ZERO, ZERO])
    daily=defaultdict(lambda: ZERO)
    drivers=defaultdict(lambda: [0, ZERO, ZERO])
    revenue=outstanding=ZERO
    for trip in completed:
        trip.due_now=trip.fare-sum((r.amount for r in trip.payments),ZERO)
        vehicles[trip.vehicle.registration][0]+=trip.fare
        daily[trip.earned]+=trip.fare
        revenue+=trip.fare
        outstanding+=trip.due_now
        summary=drivers[trip.driver]
        summary[0]+=1
        summary[1]+=trip.distance or ZERO
        summary[2]+=trip.fare
    entries=Expense.objects.filter(date__range=dates,posting__reversal__isnull=True)
    approved=entries.filter(review="Approved")
    direct=amount(approved)
    pending=amount(entries.filter(review="Pending"))
    overheads=Overhead.objects.filter(date__range=dates)
    overhead=amount(overheads)
    from .models import Posting, Transaction
    journals=Posting.objects.filter(date__range=dates)
    wages=amount(journals.filter(payroll__isnull=False))
    stock=amount(journals.filter(movement__kind="Issue"))-amount(journals.filter(movement__kind="Return"))
    manual=Transaction.objects.filter(date__range=dates,posting__isnull=False,posting__reversal__isnull=True)
    extra=amount(manual.filter(kind="Revenue"))
    costs=amount(manual.filter(kind="Expense"))
    gross=revenue-direct-stock
    net=gross-overhead-wages+extra-costs
    for name,total in approved.values_list("vehicle__registration").annotate(total=Sum("amount")):
        vehicles[name][1]+=total
    for name,total in journals.filter(movement__kind="Issue").values_list(
            "movement__vehicle__registration").annotate(total=Sum("amount")):
        vehicles[name or "Unassigned"][2]+=total
    for name,total in journals.filter(movement__kind="Return").values_list(
            "movement__vehicle__registration").annotate(total=Sum("amount")):
        vehicles[name or "Unassigned"][2]-=total
    margins=sorted([(name,fare,expense,parts,fare-expense-parts)
                    for name,(fare,expense,parts) in vehicles.items()],key=lambda row:-row[-1])
    high=max([abs(row[-1]) for row in margins]+[CENT])
    bars=[(*row,int(abs(row[-1])*100/high)) for row in margins]
    for query,sign in [(approved,-1),(overheads,-1),(journals.filter(payroll__isnull=False),-1),
                       (journals.filter(movement__kind="Issue"),-1),(journals.filter(movement__kind="Return"),1),(manual.filter(kind="Revenue"),1),
                       (manual.filter(kind="Expense"),-1)]:
        for date,total in query.values_list("date").annotate(total=Sum("amount")):
            daily[date]+=sign*total
    scale=max([abs(value) for value in daily.values()]+[CENT])
    trend=[(date,value,int(abs(value)*100/scale)) for date,value in sorted(daily.items())]
    collected=amount(receipts.filter(date__range=dates))
    metrics={"Completed fares":revenue,"Approved vehicle costs":direct,"Gross margin":gross,
             "Stock issued":stock,"Net payroll paid":wages,"Manual revenue":extra,"Manual costs":costs,"Overheads":overhead,"Estimated net":net,"Pending expenses":pending,
             "Received in period":collected,"Still due on these trips":outstanding}
    if "csv" in request.GET:
        response=HttpResponse(content_type="text/csv; charset=utf-8",
            headers={"Content-Disposition":f'attachment; filename="owner-{start}-{end}.csv"'})
        writer=csv.writer(response)
        writer.writerow(["From",start,"To",end])
        writer.writerows(metrics.items())
        writer.writerow(["Date","Trip","Driver","Vehicle","From","To","Km","Fare","Due now"])
        for t in completed:
            writer.writerow(csv_row([t.earned,str(t),t.driver.name,t.vehicle.registration,t.origin,
                                     t.destination,t.distance,t.fare,t.due_now]))
        writer.writerow(["Vehicle","Fares","Approved costs","Parts","Margin"])
        writer.writerows(csv_row(row) for row in margins)
        return response
    def grouped(items):
        return items.values("category").annotate(total=Sum("amount")).order_by("-total")
    return render(request,"owner.html",dict(
        key="owner",bars=bars,trend=trend,form=form,start=start,end=end,today=today,completed=completed,
        drivers=drivers.items(),wages=wages,stock=stock,extra=extra,costs=costs,revenue=revenue,gross=gross,net=net,pending=pending,
        collected=collected,outstanding=outstanding,direct=direct,overhead=overhead,
        breakdown=grouped(approved),other=grouped(overheads),after_pending=net-pending,
        open_trips=Trip.objects.filter(status__in=["Scheduled","On road"])
            .select_related("vehicle","driver").order_by("status","date","scheduled_time")))
