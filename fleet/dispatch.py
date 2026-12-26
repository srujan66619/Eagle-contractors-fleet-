from collections import Counter, defaultdict
from decimal import Decimal
from django import forms
from django.conf import settings
from django.contrib.auth.decorators import permission_required
from django.core.exceptions import ValidationError
from django.db import transaction, IntegrityError
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import localdate
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from .models import Booking, Trip, Receipt, PaymentProof, Posting, Expense
from .documents import validate_upload

def warnings(trip):
    return trip.vehicle.document_set.filter(kind__in=["Insurance","Permit","Fitness","Pollution"],
                                             expiry__lt=max(localdate(),trip.date))


VIEW = "fleet.view_trip"
EDIT = "fleet.change_trip"


@permission_required(VIEW, raise_exception=True)
def live(request):
    from .views import Period, review_token
    period = Period(request.GET)
    q = request.GET.get("q","").strip()
    stage = request.GET.get("stage","")
    requests = period.restrict(Booking.objects.exclude(stage="Assigned").select_related("requested_by"))
    trips = period.restrict(Trip.objects.select_related("driver","vehicle","booking"))
    if q:
        common = Q(origin__icontains=q)|Q(destination__icontains=q)|Q(client__icontains=q)
        prefix,_,digits=q.upper().partition("-")
        if prefix in ("TRP","REQ") and digits.isascii() and digits.isdigit() and len(digits)<16:
            if prefix=="REQ":
                requests=requests.filter(pk=int(digits))
                trips=trips.filter(booking_id=int(digits))
            else:
                requests=requests.none()
                trips=trips.filter(pk=int(digits))
        else:
            if q.isascii() and q.isdigit() and len(q)<16:
                common |= Q(pk=int(q))
            requests = requests.filter(common)
            trips = trips.filter(common|Q(driver__name__icontains=q)|Q(vehicle__registration__icontains=q))
    for booking in requests:
        booking.review_token=review_token(booking)
    rows = sorted([*requests,*trips],key=lambda row:(row.date,row.pk),reverse=True)
    totals = Counter(row.stage for row in rows)
    totals["Active"] = sum(totals[k] for k in ("Draft","Approved","Assigned","Started","Reopened"))
    filters = [(k,totals[k]) for k in ("Active","Draft","Approved","Assigned","Started","Reopened","Completed","Closed","Cancelled")]
    if stage == "Active":
        rows = [row for row in rows if row.stage not in ("Completed","Cancelled","Closed")]
    elif stage:
        rows = [row for row in rows if row.stage==stage]
    if request.brand.finance and request.user.has_perm("fleet.view_expense"):
        costs = Expense.objects.filter(trip__in=trips, posting__reversal__isnull=True, review="Approved")
        amounts = dict(costs.values_list("trip_id").annotate(total=Sum("amount")))
        for row in rows:
            if isinstance(row,Trip):
                row.cost = amounts.get(row.pk,0)
    params=request.GET.copy()
    params.pop("stage",None)
    return render(request,"live.html",dict(key="live",rows=rows,filters=filters,period=period,
                  q=q,stage=stage,params=params.urlencode()))


@permission_required(VIEW,raise_exception=True)
@require_POST
@transaction.atomic
def review(request,pk):
    booking=get_object_or_404(Booking.objects.select_for_update(),pk=pk)
    from .views import review_token
    expected=review_token(booking)
    action=request.POST.get("action")
    if action=="approve" and booking.stage=="Draft":
        if not request.user.has_perm("fleet.approve_trip") or (
                booking.requested_by_id==request.user.pk and not (settings.FLEET_DEMO and request.user.is_superuser)):
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied
        booking.approved_by=request.user
        booking.stage="Approved"
    elif action=="cancel" and booking.stage in ("Draft","Approved"):
        if not request.user.has_perm(EDIT):
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied
        booking.stage="Cancelled"
    else:
        return HttpResponse("Request changed. Refresh Live trips.",status=409)
    if request.POST.get("token")!=expected:
        return HttpResponse("Request changed. Reload Live trips and review the latest details.",status=409)
    booking.save()
    return redirect("/live/")


@permission_required([VIEW,EDIT],raise_exception=True)
@transaction.atomic
def transition(request,pk,action):
    trip=get_object_or_404(Trip.objects.select_for_update(),pk=pk)
    configs={
        "start":(["Assigned"],"Start trip",["start_km"]),
        "complete":(["Started","Reopened"],"Complete trip",["end_km","manual_distance","waiting_minutes","fare_override"]),
        "reopen":(["Completed"],"Reopen trip",[]),
        "close":(["Completed"],"Close trip",[]),
        "cancel":(["Assigned"],"Cancel trip",[]),
    }
    if action not in configs or trip.stage not in configs[action][0]:
        return HttpResponse("Trip changed. Refresh Live trips.",status=409)
    _,title,fields=configs[action]
    Form=type("ActionForm",(forms.Form,),{name:Trip._meta.get_field(name).formfield() for name in fields})
    form=Form(request.POST if request.method=="POST" else None,
              initial={name:getattr(trip,name) for name in fields})
    if form.is_valid():
        for name,value in form.cleaned_data.items():
            setattr(trip,name,value)
        try:
            if action=="start":
                trip.status="On road"
            elif action=="complete":
                trip.status="Completed"
                trip.completed_on=localdate()
                trip.reopened=False
            elif action=="reopen":
                if trip.paid:
                    raise ValidationError("Reverse active receipts before reopening.")
                trip.status="On road"
                trip.reopened=True
            elif action=="close":
                if trip.fare != trip.paid:
                    raise ValidationError("Collect the outstanding balance before closing.")
                trip.closed=True
            else:
                trip.status="Cancelled"
            trip.full_clean()
            with transaction.atomic():
                trip.save()
        except ValidationError as exc:
            form.add_error(None,ValidationError(exc.messages))
        except IntegrityError:
            form.add_error(None,"Driver or vehicle is already on the road.")
        else:
            return redirect(f"/trips/{pk}/sheet/")
    return render(request,"transition.html",dict(key="live",trip=trip,form=form,title=title,action=action,warnings=warnings(trip)))


class PaymentForm(forms.ModelForm):
    proof=forms.FileField(label="Payment proof · PDF, JPG or PNG up to 5 MB",required=False,
                          widget=forms.FileInput(attrs={"accept":".pdf,.jpg,.jpeg,.png"}))

    class Meta:
        model=Receipt
        fields=["trip","date","method","payment_account","amount","reference","payment_notes"]
        widgets={"date":forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"})}

    def clean_proof(self):
        upload=self.cleaned_data.get("proof")
        if upload:
            self.extension=validate_upload(upload)
        return upload

    def save_payment(self):
        receipt=self.save()
        if self.cleaned_data["proof"]:
            PaymentProof.objects.create(receipt=receipt,extension=self.extension,data=self.cleaned_data["proof"].read())


@permission_required("fleet.view_receipt",raise_exception=True)
@never_cache
def receipt(request,pk,proof=False):
    if proof:
        file=get_object_or_404(PaymentProof,receipt_id=pk)
        return HttpResponse(bytes(file.data),content_type="application/octet-stream",headers={
            "Content-Disposition":f'attachment; filename="payment-{pk}.{file.extension}"',
            "X-Content-Type-Options":"nosniff"})
    item=get_object_or_404(Receipt,pk=pk)
    return render(request,"payment.html",dict(key="receipts",item=item,
        has_file=PaymentProof.objects.filter(receipt=item).exists(),
        reversed=hasattr(getattr(item,"posting",None),"reversal")))


@permission_required("fleet.view_posting",raise_exception=True)
def trial(request):
    from .views import Period
    period=Period(request.GET)
    balances=defaultdict(Decimal)
    for row in period.restrict(Posting.objects.all()):
        balances[row.debit]+=row.amount
        balances[row.credit]-=row.amount
    rows=[(name,max(net,0),max(-net,0)) for name,net in sorted(balances.items())]
    return render(request,"trial.html",dict(key="trial",period=period,rows=rows,
        debit=sum(d for _,d,c in rows),credit=sum(c for _,d,c in rows)))


@permission_required(["fleet.view_trip","fleet.view_driver"],raise_exception=True)
def drivers(request):
    from .models import Driver
    from .views import Period
    from datetime import timedelta
    period=Period(request.GET)
    today=localdate()
    shifts=defaultdict(list)
    for trip in period.restrict(Trip.objects.select_related("vehicle")).order_by("-date","-pk"):
        shifts[trip.driver_id].append(trip)
    rows=[]
    for driver in Driver.objects.filter(name__icontains=request.GET.get("q","")).order_by("name"):
        jobs=shifts[driver.pk]
        done=[job for job in jobs if job.status=="Completed"]
        state=("Inactive" if not driver.active else "Expired" if driver.expiry<today else
               "Expiring" if driver.expiry<=today+timedelta(days=30) else "Eligible")
        rows.append((driver,state,jobs,len(done),sum(job.distance or 0 for job in done),sum(job.fare for job in done)))
    return render(request,"drivers.html",dict(key="driverboard",period=period,rows=rows))


@permission_required(["fleet.view_trip","fleet.view_expense","fleet.view_receipt"],raise_exception=True)
def trip_totals(request):
    import csv
    from .views import Period
    from .owner import csv_row
    period=Period(request.GET)
    trips=period.restrict(Trip.objects.filter(status="Completed").select_related("driver","vehicle"))
    client = request.GET.get("client", "").strip()[:100]
    if client:
        trips = trips.filter(client__icontains=client)
    rows=[]
    for trip in trips.prefetch_related("expense_set__posting__reversal","receipt_set__posting__reversal").order_by("-date"):
        def valid(item):
            return not hasattr(getattr(item,"posting",None),"reversal")
        cost=sum(e.amount for e in trip.expense_set.all() if e.review=="Approved" and valid(e))
        paid=sum(r.amount for r in trip.receipt_set.all() if valid(r))
        rows.append([str(trip),trip.date,str(trip.driver),str(trip.vehicle),trip.client,trip.fare,
                     cost,trip.fare-cost,paid,trip.fare-paid])
    heads=["Trip","Dispatch","Driver","Vehicle","Client","Fare","Approved cost","Margin","Received","Due"]
    totals=[sum(row[i] for row in rows) for i in range(5,10)]
    grouped = request.GET.get("group") == "client"
    if grouped:
        by_client = {}
        for row in rows:
            name = row[4].strip()
            summary = by_client.setdefault(name, [name or "Unassigned", 0, 0, 0, 0, 0, 0])
            summary[1] += 1
            for i, value in enumerate(row[5:], 2):
                summary[i] += value
        rows = sorted(by_client.values(), key=lambda row: (-row[-1], row[0]))
        heads = ["Client", "Trips"] + heads[5:]
    if "csv" in request.GET:
        if not period.is_valid():
            return HttpResponse("Check the report dates.", status=400)
        filename = "client-balances" if grouped else "trip-report"
        response=HttpResponse(content_type="text/csv",headers={"Content-Disposition":f"attachment; filename={filename}.csv"})
        writer=csv.writer(response)
        writer.writerow(heads)
        for row in rows:
            writer.writerow(csv_row(row))
        return response
    return render(request,"trip_totals.html",dict(key="tripreport",period=period,rows=rows,heads=heads,totals=totals,grouped=grouped,client=client))


@permission_required(["fleet.view_posting","fleet.view_receipt","fleet.view_expense"],raise_exception=True)
def orchestration(request):
    from .views import Period, review_token
    period=Period(request.GET)
    rows=[]
    for kind,source in (("receipt",Receipt.objects.filter(posting=None)),
                        ("expense",Expense.objects.filter(posting=None,review="Approved"))):
        for item in period.restrict(source):
            rows.append(dict(date=item.date,kind=kind,pk=item.pk,status="Draft",token=review_token(item),
                             label=item.reference if kind=="receipt" else f"{item.category} #{item.pk}",
                             group="Revenue" if kind=="receipt" else "Expense",amount=item.amount))
    for item in period.restrict(Posting.objects.select_related("reversal")):
        status="Reversal" if item.reversal_of_id else "Reversed" if hasattr(item,"reversal") else "Posted"
        group=("Revenue" if item.credit=="Trip revenue" or item.credit.startswith("Revenue · ") else
               "Expense" if item.debit.startswith("Expense · ") else "Other")
        rows.append(dict(date=item.date,pk=item.pk,status=status,label=item.reference,amount=item.amount,
                         group=group,entry=item))
    statuses=["Draft","Posted","Reversed","Reversal"]
    totals=[(status,sum(1 for row in rows if row["status"]==status),
             sum(row["amount"] for row in rows if row["status"]==status)) for status in statuses]
    status=request.GET.get("status","")
    group=request.GET.get("group","")
    rows=[row for row in rows if (not status or status==row["status"]) and (not group or group==row["group"])]
    rows.sort(key=lambda row:(row["date"],row["pk"]),reverse=True)
    return render(request,"orchestration.html",dict(key="orchestration",period=period,rows=rows,statuses=statuses,
                  totals=totals,groups=["Revenue","Expense","Other"],status=status,group=group))
