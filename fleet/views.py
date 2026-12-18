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
from .models import Vehicle,Driver,Trip,Expense,Document,Invoice

modules={"vehicles":Vehicle,"drivers":Driver,"trips":Trip,"expenses":Expense,"documents":Document,"invoices":Invoice}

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

@login_required
def records(request,key):
    model=access(request,key)
    fields=[f.name for f in model._meta.fields if not f.primary_key]
    if model is Invoice: fields.append("balance")
    query=request.GET.get("q","").lower().strip()
    rows=[]
    for obj in model.objects.select_related().order_by("-id"):
        values=[str(getattr(obj,f)) if getattr(obj,f)!=None else "" for f in fields]
        if query in " ".join(values).lower(): rows.append((obj.pk,values))
    if "csv" in request.GET:
        response=HttpResponse(content_type="text/csv",headers={"Content-Disposition":f'attachment; filename="{key}.csv"'})
        writer=csv.writer(response)
        writer.writerow(fields)
        for _,row in rows:
            writer.writerow(["'"+v if v.lstrip().startswith(("=","+","-","@")) else v for v in row])
        return response
    return render(request,"list.html",dict(nav=modules,key=key,fields=fields,rows=rows,q=query,
        add=request.user.has_perm("fleet.add_"+model._meta.model_name),
        edit=request.user.has_perm("fleet.change_"+model._meta.model_name)))

@login_required
def editor(request,key,pk=None):
    model=access(request,key,"change" if pk else "add")
    obj=get_object_or_404(model,pk=pk) if pk else None
    Form=forms.modelform_factory(model,fields="__all__",widgets={k:forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"}) for k in ("date","expiry")})
    form=Form(request.POST if request.method=="POST" else None,instance=obj)
    if form.is_valid():
        try:
            with transaction.atomic():
                if model is Expense:
                    form.instance.review="Pending"
                    form.instance.reviewer=""
                form.save()
        except IntegrityError:
            form.add_error(None,"Conflicting entry. Refresh and check existing records.")
        else: return redirect(f"/{key}/")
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
