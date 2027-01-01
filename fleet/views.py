import csv
from datetime import timedelta
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Sum, Count, Q
from django.http import Http404,HttpResponse
from django.shortcuts import render,redirect,get_object_or_404
from django.utils.timezone import localdate
from . import documents, dispatch
from .models import MobileProfile, MobileShift, Booking, PaymentAccount, OrganizationEntry
from .models import Vehicle,Driver,Trip,Expense,Document,Invoice,Receipt,Attendance

from .models import AdditionalService, Maintenance, Rate, Ticket, Site, Checkin, Overhead

modules={"vehicles":Vehicle,"drivers":Driver,"trips":Trip,"expenses":Expense,"documents":Document,"invoices":Invoice,"receipts":Receipt,"attendance":Attendance,"maintenance":Maintenance,"rates":Rate,"tickets":Ticket,"sites":Site,"overheads":Overhead}

from .models import Department, Employee, Timesheet, Leave, Payroll, Warehouse, Supplier, Item, Movement, Transaction, Posting

from .models import AttendancePolicy, PartyType, RouteStop, Party, SalaryPlan, Holiday, LeavePolicy, Account
modules.update(shiftpolicies=AttendancePolicy,stops=RouteStop, partytypes=PartyType, mobileprofiles=MobileProfile, paymentaccounts=PaymentAccount, organization=OrganizationEntry, services=AdditionalService, parties=Party, salaries=SalaryPlan, holidays=Holiday, policies=LeavePolicy, accounts=Account)
modules.update(departments=Department, employees=Employee, timesheets=Timesheet,
               leaves=Leave, payroll=Payroll, warehouses=Warehouse, suppliers=Supplier,
               items=Item, movements=Movement, transactions=Transaction)
locked = (Receipt, Movement, Transaction)

def access(request,key,action="view"):
    if key not in modules: raise Http404
    if not request.user.has_perm(f"fleet.{action}_{modules[key]._meta.model_name}"):
        raise PermissionDenied
    return modules[key]

@login_required
def home(request):
    if request.path=="/" and "overview" not in request.GET and request.brand.finance and request.user.has_perm("fleet.owner_report") and not request.user.is_superuser:
        return redirect("/owner/")
    today=localdate()
    due=today+timedelta(days=30)
    alerts=[]
    for key in ("documents","drivers"):
        model=modules[key]
        if request.user.has_perm("fleet.view_"+model._meta.model_name):
            for obj in model.objects.filter(expiry__lte=due).select_related():
                label=f"{obj.vehicle} · {obj.kind}" if key=="documents" else f"{obj.name} · Licence"
                if key=="documents":
                    label += " · " + documents.status(obj.expiry,today)
                alerts.append((obj.expiry,label,f"/documents/{obj.pk}/view/" if key=="documents" else ""))
    if request.user.has_perm("fleet.view_maintenance"):
        for job in Maintenance.objects.filter(due__lte=due,status__in=["Scheduled","In service"]).select_related():
            alerts.append((job.due,f"{job.vehicle} · {job.work}",f"/maintenance/{job.pk}/"))
    alerts.sort()
    trips=Trip.objects.select_related().order_by("-date","-id") if request.user.has_perm("fleet.view_trip") else Trip.objects.none()
    active=trips.filter(status="On road")
    total=Expense.objects.filter(posting__reversal__isnull=True).exclude(review="Rejected").filter(date__range=(today.replace(day=1),today)).aggregate(Sum("amount"))["amount__sum"] if request.user.has_perm("fleet.view_expense") else None
    vehicles=Vehicle.objects.count() if request.user.has_perm("fleet.view_vehicle") else None
    overview={}
    if request.user.has_perm("fleet.view_trip"):
        from .activity import activity
        overview["activity"]=activity(trips,today,request.GET.get("days"))
        overview["upcoming"]=trips.filter(status="Scheduled").order_by("date","scheduled_time")[:6]
    if request.user.has_perm("fleet.view_attendance"):
        from django.db.models import Count
        overview["shifts"]=Attendance.objects.filter(date=today).values("status").annotate(count=Count("pk"))
    if request.user.has_perm("fleet.view_invoice"):
        overview["outstanding"]=sum(i.balance for i in Invoice.objects.all())
    if request.user.has_perm("fleet.view_expense"):
        overview["pending"]=Expense.objects.filter(review="Pending").count()
    return render(request,"home.html",dict(**overview,key="fleet" if request.path=="/fleet/" else "",nav=modules,today=today,alerts=alerts,active=active,vehicles=vehicles,total=total or 0))

def paginate(request, rows):
    from django.core.paginator import Paginator
    sizes = ("25","50","100")
    limit = request.GET.get("size")
    page = Paginator(rows,int(limit) if limit in sizes else 25).get_page(request.GET.get("page"))
    return dict(page=page, rows=page.object_list, sizes=sizes)


class Period(forms.Form):
    start = forms.DateField(required=False, widget=forms.DateInput(attrs={"type":"date"}))
    end = forms.DateField(required=False, widget=forms.DateInput(attrs={"type":"date"}))

    def clean(self):
        data = super().clean()
        if data.get("start") and data.get("end") and data["start"] > data["end"]:
            raise forms.ValidationError("Start must precede end.")
        return data

    def restrict(self, items, field="date"):
        if not self.is_valid():
            return items.none()
        for key,op in (("start","gte"),("end","lte")):
            if self.cleaned_data[key]:
                items = items.filter(**{field+"__"+op:self.cleaned_data[key]})
        return items


@login_required
def records(request,key):
    model=access(request,key)
    fields=[f.name for f in model._meta.fields if not f.primary_key]
    if model is Employee:
        fields = ["code","name","department","designation","location","shift","joined","active"]
    if model is Trip:
        fields = [f for f in fields if f not in ("patient_name","patient_phone","patient_email","notes","reference","pickup_reference","drop_reference","purpose")]
    if model is MobileProfile: fields[fields.index("duty_gps")]="requires_gps"
    if model is Item: fields.extend(["available","stock_value"])
    if model is Payroll: fields.append("net")
    if model is Transaction:
        fields.remove("posting")
        fields.append("posting_status")
    if model is Invoice: fields.append("balance")
    if model is Driver: fields.append("eligibility")
    if model is Trip:
        fields=["id","date","status","vehicle","driver","origin","destination","client","distance","fare"] + [f for f in fields if f not in ("date","status","vehicle","driver","origin","destination","client")]
    items=model.objects.select_related().order_by("-id")
    if model is Site and request.user.has_perm("fleet.view_mobileprofile"):
        items=items.annotate(assigned=Count("mobileprofile",filter=Q(mobileprofile__active=True,
            mobileprofile__employee__active=True,mobileprofile__user__is_active=True)))
        fields.append("assigned")
    if model is MobileProfile and request.GET.get("site"):
        code=request.GET["site"]
        if not code.isascii() or not code.isdigit() or len(code)>18:
            raise Http404
        items=items.filter(site_id=code)
    compliance = model is Vehicle and request.user.has_perm("fleet.view_document")
    if compliance:
        items = items.prefetch_related("document_set")
        today=localdate()
        expiry=request.GET.get("expiry")
        if expiry=="Expired":
            items=items.filter(document__expiry__lt=today).distinct()
        elif expiry=="Expiring":
            items=items.filter(document__expiry__range=(today,today+timedelta(days=30))).distinct()
        elif expiry=="Missing":
            items=items.filter(document__isnull=True)
        fields.insert(2,"compliance")
    if model is Driver:
        today=localdate()
        expiry=request.GET.get("expiry")
        if expiry=="Expired":
            items=items.filter(expiry__lt=today)
        if expiry=="Expiring":
            items=items.filter(expiry__range=(today,today+timedelta(days=30)))
        if expiry=="Current":
            items=items.filter(expiry__gt=today+timedelta(days=30))
    if model in (Expense,Receipt):
        items=items.select_related("posting__reversal")
        fields.append("posting_status")
    vehicle_filter = None
    if model is Document and request.GET.get("vehicle","").isdigit():
        vehicle_filter = get_object_or_404(Vehicle, pk=request.GET["vehicle"])
        items = items.filter(vehicle=vehicle_filter)
    options=[]
    state=request.GET.get("state","")
    if model in (Vehicle,Driver,AdditionalService,Rate,Party,PartyType,RouteStop,Account,OrganizationEntry,PaymentAccount):
        options=["Active","Inactive"]
        if state in options:
            items=items.filter(active=state=="Active")
    elif model is Transaction:
        options=["Draft","Posted","Reversed"]
        if state=="Draft":
            items=items.filter(posting=None)
        elif state in options:
            items=items.filter(posting__isnull=False,posting__reversal__isnull=state=="Posted")
        items=items.select_related("posting__reversal")
    elif model is Document:
        options=["Expired","Expiring","Current"]
        today=localdate()
        until=today+timedelta(days=30)
        if state=="Expired": items=items.filter(expiry__lt=today)
        if state=="Expiring": items=items.filter(expiry__range=(today,until))
        if state=="Current": items=items.filter(expiry__gt=until)
    elif "status" in fields or "review" in fields:
        attr="status" if "status" in fields else "review"
        options=[value for value,label in model._meta.get_field(attr).choices]
        if state in options:
            items=items.filter(**{attr:state})
    period=None
    for field in ("date","expiry","due"):
        if field in fields:
            period=Period(request.GET)
            items=period.restrict(items,field)
            break
    kinds = []
    if model is Transaction:
        kinds=[value for value,label in model._meta.get_field("kind").choices]
        if request.GET.get("kind") in kinds:
            items=items.filter(kind=request.GET["kind"])
    if model is Party:
        kinds = sorted(set(Party.objects.values_list("kind", flat=True)) |
                       set(PartyType.objects.filter(active=True).values_list("name", flat=True)))
        if request.GET.get("kind"):
            items = items.filter(kind=request.GET["kind"])
    query=request.GET.get("q","").lower().strip()
    rows=[]
    for obj in items:
        if compliance:
            today = localdate()
            dates = [d.expiry for d in obj.document_set.all()]
            obj.compliance = ("No documents" if not dates else "Expired" if min(dates)<today
                else "Expiring" if min(dates)<=today+timedelta(days=30) else "Recorded dates current")
        if model is Transaction:
            obj.posting_status="Draft" if not obj.posting_id else "Reversed" if hasattr(obj.posting,"reversal") else "Posted"
        if model is Driver:
            obj.eligibility="Eligible" if obj.active and obj.expiry>=localdate() else "Unavailable"
        if model in (Expense,Receipt):
            posted=getattr(obj,"posting",None)
            obj.posting_status=("Reversed" if hasattr(posted,"reversal") else "Posted") if posted else "Unposted"
        values=[str(getattr(obj,f)) if getattr(obj,f)!=None else "" for f in fields]
        if model is Trip: values[0]=str(obj)
        if model in (Driver,Vehicle): values[0]="Active" if obj.active else "Inactive"
        if query in " ".join(values).lower(): rows.append((obj.pk,values))
    if "csv" in request.GET:
        response=HttpResponse(content_type="text/csv",headers={"Content-Disposition":f'attachment; filename="{key}.csv"'})
        writer=csv.writer(response)
        writer.writerow(fields)
        for _,row in rows:
            writer.writerow(["'"+v if v.lstrip().startswith(("=","+","-","@")) else v for v in row])
        return response
    return render(request,"list.html",dict(nav=modules,key=key,vehicle_filter=vehicle_filter,record_name=model._meta.verbose_name,fields=fields,**paginate(request,rows),q=query,period=period,state=state,options=options,kinds=kinds,
        add=request.user.has_perm("fleet.add_"+model._meta.model_name),
        edit=model not in locked and request.user.has_perm("fleet.change_"+model._meta.model_name)))

@login_required
@transaction.atomic
def editor(request,key,pk=None):
    if key=="trips" and not pk and "request" not in request.GET:
        access(request,"trips")
        if not request.user.has_perm("fleet.quick_trip"):
            raise PermissionDenied
        model=Trip
    elif key=="requests":
        access(request,"trips","change" if pk else "add")
        access(request,"trips")
        model=Booking
    else:
        model=access(request,key,"change" if pk else "add")
    if model in locked and model is not Transaction and pk: raise PermissionDenied
    obj=get_object_or_404(model.objects.select_for_update(),pk=pk) if pk else None
    draft_token = None
    if model is Transaction and obj:
        if obj.posting_id or not request.user.has_perm("fleet.view_transaction"):
            raise PermissionDenied
        draft_token = review_token(obj)
        if request.method=="POST" and request.POST.get("token")!=draft_token:
            return HttpResponse("Draft changed. Refresh before saving.",status=409)
    if model is Timesheet and obj and hasattr(obj,"mobileshift"):
        return HttpResponse("Mobile timesheet is locked.",status=409)
    if model is Booking and pk and obj.stage!="Draft":
        return HttpResponse("Only drafts can be edited.",status=409)
    if model is Trip and obj and obj.closed:
        return HttpResponse("Closed trips are locked.",status=409)
    booking=None
    if model is Trip and not pk and "request" in request.GET:
        access(request,"trips")
        code=request.GET["request"]
        if not code.isdecimal() or len(code)>16:
            raise Http404
        booking=get_object_or_404(Booking.objects.select_for_update(),pk=code,stage="Approved")
    if model is Payroll and obj and obj.status == "Paid":
        return HttpResponse("Paid payroll is locked.",status=409)
    if model is Expense and obj and hasattr(obj,"posting"):
        return HttpResponse("Posted expense locked. Reverse it from Ledger before entering a replacement.",status=409)
    if model is Attendance and obj and hasattr(obj,"checkin"):
        return HttpResponse("Location check-ins cannot be edited.",status=409)
    Form=forms.modelform_factory(model,fields="__all__",widgets={k:forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"}) for k in ("date","expiry","due","completed_on","joined","until","next_due_date","date_of_birth","effective_from","from_date","to_date")})
    existing, papers = documents.vehicle_papers(request,obj) if model is Vehicle else ([],[])
    if model is Receipt:
        Form = dispatch.PaymentForm
    if model is Document:
        Form = documents.Paperwork
    form=Form(request.POST if request.method=="POST" else None,files=request.FILES if request.method=="POST" else None,instance=obj)
    if model is Document and not pk and request.GET.get("vehicle","").isdigit():
        form.initial["vehicle"] = request.GET["vehicle"]
    suggestions = {}
    warning_dates=[]
    if model is Trip:
        warning_dates=list(Document.objects.filter(kind__in=["Insurance","Permit","Fitness","Pollution"])
                           .values("vehicle_id","kind","expiry"))
        if obj and not request.user.has_perm("fleet.quick_trip"):
            if obj.status!="Scheduled":
                return HttpResponse("Use trip actions after dispatch.",status=409)
            for field in ("date","scheduled_time","origin","destination","client","status","emergency",
                          "pickup_reference","drop_reference","patient_name","patient_phone","patient_email",
                          "purpose","reference","reference_type","notes"):
                form.fields[field].disabled=True
    if model is MobileProfile:
        from django.contrib.auth.models import User
        form.fields["user"].queryset=User.objects.filter(is_active=True)
    if model is Movement:
        form.fields["kind"].choices=[("","Choose stock movement"),("Receive","Receive · purchase"),
            ("Issue","Issue to vehicle"),("Return","Return unused parts"),("Transfer","Transfer to warehouse")]
        form.fields["original_issue"].queryset=Movement.objects.filter(kind="Issue").select_related("item__warehouse","vehicle")
    if model is Movement and request.method=="POST":
        ids=[request.POST.get(k,"") for k in ("item","destination")]
        list(Item.objects.select_for_update().filter(pk__in=[int(i) for i in ids if i.isascii() and i.isdigit() and len(i)<18]).order_by("pk"))

    if model in (Trip, Booking) and not booking and request.user.has_perm("fleet.view_routestop"):
        for name, kind in (("origin", "Pickup"), ("destination", "Drop")):
            suggestions[name] = RouteStop.objects.filter(active=True, kind__in=["Both", kind])
            form.fields[name].widget.attrs["list"] = "choices-" + name
    if model is Employee and request.user.has_perm("fleet.view_organizationentry"):
        for name,kind in (("designation","Position"),("grade","Grade"),("location","Location"),
                          ("cost_center","Cost center"),("shift","Shift"),("documents","Document")):
            suggestions[name]=OrganizationEntry.objects.filter(kind=kind,active=True)
            form.fields[name].widget.attrs["list"]="choices-"+name
    linked_trip=None
    if model in (Receipt,Expense) and not pk and "trip" in request.GET:
        access(request,"trips")
        number=request.GET["trip"]
        if not number.isascii() or not number.isdigit() or len(number)>18:
            raise Http404
        linked_trip=get_object_or_404(Trip.objects.select_for_update(),pk=number)
        fixed={"trip":linked_trip.pk}
        if model is Expense:
            fixed["vehicle"]=linked_trip.vehicle_id
        for name,value in fixed.items():
            if name in request.POST and request.POST[name]!=str(value):
                return HttpResponse("Trip or vehicle changed. Reopen the entry from the correct trip.",status=409)
            form.initial[name]=value
            form.fields[name].disabled=True
        if model is Receipt:
            if linked_trip.status!="Completed" or linked_trip.closed or linked_trip.fare<=linked_trip.paid:
                return HttpResponse("No open balance on this trip.",status=409)
            form.initial["amount"]=linked_trip.fare-linked_trip.paid
    if model is Receipt:
        form.fields["payment_account"].queryset=PaymentAccount.objects.filter(active=True)
        if request.method=="POST" and not linked_trip and request.POST.get("trip","").isdigit() and len(request.POST["trip"])<=18:
            Trip.objects.select_for_update().filter(pk=request.POST["trip"]).first()
    if booking:
        form.initial.update({name:getattr(booking,name) for name in form.fields if hasattr(booking,name)})
        form.initial["status"]="Scheduled"
        for field in booking._meta.fields:
            if field.name in form.fields:
                form.fields[field.name].disabled=True
        form.fields["status"].disabled=True
        form.instance.booking=booking
    from .entry import configure
    sections = configure(form, model)
    if booking:
        # Assignment reuses the approved booking. Readings belong to start and finish.
        for name in ("start_km","end_km","waiting_minutes","manual_distance","completed_on"):
            form.fields[name].disabled=True
        sections=[
            ("Dispatch",[form["driver"],form["vehicle"],form["tracker"]]),
            ("Additional services",[form["services"],form["service_charges"]]),
            ("Pricing · INR",[form[n] for n in ("base_fare","per_km","per_minute_waiting","fare_override")]),
        ]
    if model is Trip:
        from django.contrib.auth.models import User
        form.fields["tracker"].queryset=User.objects.filter(is_active=True,is_staff=False)
    if model in (Trip,Booking,Invoice,Transaction) and request.user.has_perm("fleet.view_party"):
        name="party" if model is Transaction else "client"
        form.fields[name].widget.attrs["list"]="party-list"
    if model is AttendancePolicy:
        for name in ("starts","ends"):
            form.fields[name].widget=forms.TimeInput(format="%H:%M",attrs={"type":"time"})
    if model is Transaction:
        form.fields["head"].widget.attrs["list"]="account-list"
    rates=[]
    if model is Trip and request.user.has_perm("fleet.view_rate"):
        rates=list(Rate.objects.filter(active=True).order_by("-is_default","name").values("name","vehicle_type","is_default","base_fare","per_km","per_minute_waiting"))
    papers_valid = all([paper.is_valid() for paper in papers])
    if form.is_valid() and papers_valid:
        try:
            with transaction.atomic():
                if model is Booking:
                    form.instance.requested_by=request.user
                if model is Timesheet and MobileShift.objects.filter(employee=form.instance.employee,
                        date=form.instance.date).exclude(status="Rejected").exists():
                    raise forms.ValidationError("Mobile attendance already exists for that day.")
                if model is Expense:
                    form.instance.review="Pending"
                    form.instance.reviewer=""
                if model is Overhead:
                    form.instance.recorded_by=request.user.username
                if model is Ticket and not pk:
                    form.instance.raised_by=request.user.username
                if model is Movement:
                    form.instance.operator=request.user.username
                if model is Transaction:
                    from .finance import prepare_entry
                    prepare_entry(form.instance,request.user,post=request.POST.get("draft")!="1")
                if model in (Payroll,Movement):
                    from .accounting import integrate
                    integrate(form.instance,request.user.username)
                if model is Receipt:
                    form.save_payment()
                elif model is Document:
                    form.save_with_scan()
                else:
                    form.save()
                if booking:
                    booking.stage="Assigned"
                    booking.save()
                for paper in papers:
                    if paper.has_changed():
                        paper.instance.vehicle = form.instance
                        paper.save_with_scan()
        except forms.ValidationError as error:
            form.add_error(None,error)
        except IntegrityError:
            form.add_error(None,"Conflicting entry. Refresh and check existing records.")
        else:
            if model is Booking:
                return redirect("/live/")
            if booking:
                return redirect(f"/trips/{form.instance.pk}/sheet/")
            if model in (Expense,Receipt) and form.instance.trip_id and request.user.has_perm("fleet.view_trip"):
                return redirect(f"/trips/{form.instance.trip_id}/sheet/")
            return redirect(f"/{key}/")
    return render(request,"edit.html",dict(nav=modules,key=key,form=form,pk=pk,draft_token=draft_token,rates=rates,booking=booking,linked_trip=linked_trip,
        vehicle_categories=dict(Vehicle.objects.values_list("id","category")) if model is Trip else {},
        payment_methods=dict(PaymentAccount.objects.filter(active=True).values_list("id","method")) if model is Receipt else {},
        warning_dates=warning_dates,today=localdate(),suggestions=suggestions,existing=existing,papers=papers,kind=model._meta.verbose_name, sections=sections,
        extras=AdditionalService.objects.filter(active=True) if model is Trip else [],
        party_types=PartyType.objects.filter(active=True) if model in (Party, Booking, Trip) and request.user.has_perm("fleet.view_partytype") else [],
        parties=Party.objects.filter(active=True) if request.user.has_perm("fleet.view_party") else [],
        accounts=Account.objects.filter(active=True) if model is Transaction else [],
        plans=list(Employee.objects.filter(salary_plan__isnull=False).values("id","salary_plan__basic","salary_plan__allowance","salary_plan__deductions")) if model is Payroll else []))

@login_required
def manager(request):
    access(request,"expenses")
    if not request.user.has_perm("fleet.review_expense"):
        raise PermissionDenied
    if request.method=="POST":
        choice=request.POST.get("decision")
        if choice not in ("Approved","Rejected"): raise Http404
        with transaction.atomic():
            item=get_object_or_404(Expense,pk=request.POST.get("id"),review="Pending")
            if request.POST.get("token")!=review_token(item):
                return HttpResponse("Expense changed. Reload before reviewing.",status=409)
            item.review=choice
            item.reviewer=request.user.username
            item.save()
        return redirect("/manager/")
    pending=[(e,review_token(e)) for e in Expense.objects.filter(review="Pending").select_related()]
    return render(request,"manager.html",dict(nav=modules,pending=pending,key="manager"))

def review_token(item):
    from django.core.signing import Signer
    return Signer().signature(str([str(getattr(item,f.attname)) for f in item._meta.fields]))

@login_required
def sheet(request, pk):
    trip = get_object_or_404(access(request,"trips"),pk=pk)
    context = dict(nav=modules, key="trips", trip=trip,warnings=dispatch.warnings(trip))
    if request.user.has_perm("fleet.view_receipt"):
        context.update(receipts=trip.receipt_set.filter(posting__reversal__isnull=True), balance=trip.fare-trip.paid)
        if (request.brand.finance and trip.status=="Completed" and context["balance"]>0
                and request.user.has_perm("fleet.add_receipt")):
            from urllib.parse import urlencode, quote
            context["collection_options"]=[(account,"upi://pay?"+urlencode({
                "pa":account.upi_id,"pn":request.brand.name,"am":format(context["balance"],".2f"),
                "cu":"INR","tn":f"Trip {trip.pk}"},quote_via=quote))
                for account in PaymentAccount.objects.filter(method="UPI",active=True).exclude(upi_id="")]
    if request.user.has_perm("fleet.view_expense"):
        context["costs"]=trip.expense_set.filter(posting__reversal__isnull=True)
    return render(request,"sheet.html",context)


@login_required
def cashbook(request):
    period=Period(request.GET)
    receipts=period.restrict(access(request,"receipts").objects.select_related().filter(posting__reversal__isnull=True))
    costs=period.restrict(access(request,"expenses").objects.select_related().filter(posting__reversal__isnull=True))
    entries=[(r.date,str(r.trip),r.method,r.reference,r.amount) for r in receipts]
    entries.extend((e.date,str(e.trip or "—"),e.payment_account,e.category,-e.amount)
                   for e in costs.filter(review="Approved"))
    entries.sort(key=lambda row:row[0],reverse=True)
    income=sum(r.amount for r in receipts)
    expense=sum(-row[-1] for row in entries if row[-1]<0)
    pending=costs.filter(review="Pending").aggregate(total=Sum("amount"))["total"] or 0
    return render(request,"cashbook.html",dict(nav=modules,key="cashbook",period=period,
        entries=entries,income=income,expense=expense,net=income-expense,pending=pending))


@login_required
def invoice(request,pk):
    item=get_object_or_404(access(request,"invoices"),pk=pk)
    return render(request,"invoice.html",{"invoice":item,"key":"invoices"})


@login_required
def performance(request):
    from decimal import Decimal
    from collections import defaultdict
    period=Period(request.GET)
    trips=period.restrict(access(request,"trips").objects.filter(status="Completed")).select_related()
    costs=period.restrict(access(request,"expenses").objects.filter(
        review="Approved",posting__reversal__isnull=True)).select_related("vehicle")
    rows=defaultdict(lambda: [0,Decimal(0),Decimal(0),Decimal(0)])
    for t in trips:
        row=rows[t.vehicle.registration]
        row[0]+=1
        row[1]+=t.distance or 0
        row[2]+=t.fare
    for expense in costs:
        rows[expense.vehicle.registration][3]+=expense.amount
    report=[(name,*values,values[2]-values[3]) for name,values in sorted(rows.items())]
    if "csv" in request.GET and period.is_valid():
        response=HttpResponse(content_type="text/csv",headers={"Content-Disposition":'attachment; filename="performance.csv"'})
        writer=csv.writer(response)
        writer.writerow(["Registration","Completed trips","Distance (km)","Fare","Approved costs","Margin"])
        for name,*values in report:
            writer.writerow([("'"+name if name.startswith(("=","+","-","@")) else name),*values])
        return response
    totals=[sum(row[n] for row in report) for n in (1,3,4,5)]
    return render(request,"performance.html",dict(period=period,rows=report,totals=totals,key="performance"))
