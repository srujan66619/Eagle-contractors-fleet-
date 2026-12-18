import csv
from datetime import timedelta
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.http import Http404,HttpResponse
from django.shortcuts import render,redirect,get_object_or_404
from django.utils.timezone import localdate
from .models import Vehicle,Driver,Trip,Expense,Document,Invoice,Receipt,Attendance

modules={"vehicles":Vehicle,"drivers":Driver,"trips":Trip,"expenses":Expense,"documents":Document,"invoices":Invoice,"receipts":Receipt,"attendance":Attendance}

def access(request,key,action="view"):
    if key not in modules: raise Http404
    if not request.user.has_perm(f"fleet.{action}_{modules[key]._meta.model_name}"):
        raise PermissionDenied
    return modules[key]

@login_required
def home(request):
    today=localdate()
    due=today+timedelta(days=30)
    alerts=[]
    for key in ("documents","drivers"):
        model=modules[key]
        if request.user.has_perm("fleet.view_"+model._meta.model_name):
            for obj in model.objects.filter(expiry__lte=due).select_related():
                label=f"{obj.vehicle} · {obj.kind}" if key=="documents" else f"{obj.name} · Licence"
                alerts.append((obj.expiry,label,f"/{key}/{obj.pk}/"))
    alerts.sort()
    trips=Trip.objects.select_related().order_by("-date","-id") if request.user.has_perm("fleet.view_trip") else Trip.objects.none()
    active=trips.filter(status="On road")
    total=Expense.objects.exclude(review="Rejected").filter(date__range=(today.replace(day=1),today)).aggregate(Sum("amount"))["amount__sum"] if request.user.has_perm("fleet.view_expense") else None
    vehicles=Vehicle.objects.count() if request.user.has_perm("fleet.view_vehicle") else None
    return render(request,"home.html",dict(nav=modules,today=today,alerts=alerts,active=active,vehicles=vehicles,total=total or 0))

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
    if model is Invoice: fields.append("balance")
    if model is Trip:
        fields=["id","date","status","vehicle","driver","origin","destination","client","distance","fare"] + [f for f in fields if f not in ("date","status","vehicle","driver","origin","destination","client")]
    items=model.objects.select_related().order_by("-id")
    period=None
    for field in ("date","expiry","due"):
        if field in fields:
            period=Period(request.GET)
            items=period.restrict(items,field)
            break
    query=request.GET.get("q","").lower().strip()
    rows=[]
    for obj in items:
        values=[str(getattr(obj,f)) if getattr(obj,f)!=None else "" for f in fields]
        if model is Trip: values[0]=str(obj)
        if query in " ".join(values).lower(): rows.append((obj.pk,values))
    if "csv" in request.GET:
        response=HttpResponse(content_type="text/csv",headers={"Content-Disposition":f'attachment; filename="{key}.csv"'})
        writer=csv.writer(response)
        writer.writerow(fields)
        for _,row in rows:
            writer.writerow(["'"+v if v.lstrip().startswith(("=","+","-","@")) else v for v in row])
        return response
    return render(request,"list.html",dict(nav=modules,key=key,fields=fields,rows=rows,q=query,period=period,
        add=request.user.has_perm("fleet.add_"+model._meta.model_name),
        edit=model is not Receipt and request.user.has_perm("fleet.change_"+model._meta.model_name)))

@login_required
@transaction.atomic
def editor(request,key,pk=None):
    model=access(request,key,"change" if pk else "add")
    if model is Receipt and pk: raise PermissionDenied
    obj=get_object_or_404(model,pk=pk) if pk else None
    Form=forms.modelform_factory(model,fields="__all__",widgets={k:forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"}) for k in ("date","expiry","due")})
    form=Form(request.POST if request.method=="POST" else None,instance=obj)
    if model in (Receipt,Expense) and not pk and request.GET.get("trip","").isdigit() and request.user.has_perm("fleet.view_trip"):
        trip=get_object_or_404(Trip,pk=request.GET["trip"])
        form.initial.update(trip=trip.pk,vehicle=trip.vehicle_id)
        if model is Receipt:
            form.initial["amount"]=trip.fare-trip.paid
    if form.is_valid():
        try:
            with transaction.atomic():
                if model is Expense:
                    form.instance.review="Pending"
                    form.instance.reviewer=""
                form.save()
        except IntegrityError:
            form.add_error(None,"Conflicting entry. Refresh and check existing records.")
        else:
            if model in (Expense,Receipt) and form.instance.trip_id and request.user.has_perm("fleet.view_trip"):
                return redirect(f"/trips/{form.instance.trip_id}/sheet/")
            return redirect(f"/{key}/")
    return render(request,"edit.html",dict(nav=modules,key=key,form=form,pk=pk,kind=model.__name__))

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
    return Signer().signature(str([str(getattr(item,f.attname)) for f in Expense._meta.fields]))

@login_required
def sheet(request, pk):
    trip = get_object_or_404(access(request,"trips"),pk=pk)
    context = dict(nav=modules, key="trips", trip=trip)
    if request.user.has_perm("fleet.view_receipt"):
        context.update(receipts=trip.receipt_set.all(), balance=trip.fare-trip.paid)
    if request.user.has_perm("fleet.view_expense"):
        context["costs"]=trip.expense_set.all()
    return render(request,"sheet.html",context)


@login_required
def cashbook(request):
    period=Period(request.GET)
    receipts=period.restrict(access(request,"receipts").objects.select_related())
    costs=period.restrict(access(request,"expenses").objects.select_related())
    entries=[(r.date,str(r.trip),r.method,r.reference,r.amount) for r in receipts]
    entries.extend((e.date,str(e.trip or "—"),e.payment_account,e.category,-e.amount)
                   for e in costs.filter(review="Approved"))
    entries.sort(key=lambda row:row[0],reverse=True)
    income=sum(r.amount for r in receipts)
    expense=sum(-row[-1] for row in entries if row[-1]<0)
    pending=costs.filter(review="Pending").aggregate(total=Sum("amount"))["total"] or 0
    return render(request,"cashbook.html",dict(nav=modules,key="cashbook",period=period,
        entries=entries,income=income,expense=expense,net=income-expense,pending=pending))
