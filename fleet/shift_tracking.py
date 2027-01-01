"""Shift-bound GPS samples from the opt-in Android foreground service."""
import json
from datetime import date, datetime, timedelta, timezone
from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils.timezone import localdate, localtime, now
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from .advanced import Position
from .models import EmployeePosition, MobileProfile, MobileShift, ShiftPoint, ShiftSignal


def prune():
    ShiftPoint.objects.filter(captured__lt=now()-timedelta(days=7)).delete()


@login_required
@require_POST
@transaction.atomic
def track(request, pk):
    current = now()
    shift = get_object_or_404(MobileShift.objects.select_for_update(), pk=pk, user=request.user,
        profile__user=request.user, profile__active=True, employee__active=True, departed=None,
        arrived__gte=current-timedelta(hours=24), status__in=["Pending","Approved"])
    if request.content_type != "application/json" or len(request.body)>64000:
        return HttpResponse(status=400)
    try:
        payload=json.loads(request.body)
        state=payload["state"]
        batch=payload["points"]
        if (state not in ("Sharing","GPS off","No fix","Stopped") or not isinstance(batch,list)
                or len(batch)>120 or state=="Stopped" and batch):
            raise ValueError
        points=[]
        for sample in batch:
            if not isinstance(sample,dict) or type(sample.get("time")) is not int:
                raise ValueError
            stamp=datetime.fromtimestamp(sample["time"]/1000,timezone.utc)
            form=Position(sample)
            if not form.is_valid() or stamp<shift.arrived or stamp>current+timedelta(seconds=30):
                raise ValueError
            points.append(ShiftPoint(shift=shift,captured=stamp,**form.cleaned_data))
    except (TypeError,KeyError,ValueError,OverflowError,OSError):
        return HttpResponse(status=400)
    signal,created=ShiftSignal.objects.update_or_create(shift=shift, defaults={"state":state})
    if created or points and not ShiftPoint.objects.filter(shift=shift).exists():
        prune()
    ShiftPoint.objects.bulk_create(points,ignore_conflicts=True)
    # A delayed offline batch must never look like a current location.
    latest=ShiftPoint.objects.filter(shift=shift).order_by("-captured").first()
    if state=="Sharing" and latest and latest.captured>=current-timedelta(seconds=150):
        EmployeePosition.objects.update_or_create(shift=shift,defaults=dict(
            latitude=latest.latitude,longitude=latest.longitude,accuracy=latest.accuracy))
        EmployeePosition.objects.filter(shift=shift).update(updated=min(current,latest.captured))
        ShiftSignal.objects.filter(pk=signal.pk).update(updated=min(current,latest.captured))
    else:
        if state=="Sharing":
            signal.state="No fix"
            signal.save()
        EmployeePosition.objects.filter(shift=shift).delete()
    return HttpResponse(status=204)


def alerts(current):
    rows=ShiftSignal.objects.filter(shift__departed=None,shift__employee__active=True,
        shift__profile__active=True,shift__user__is_active=True,
        shift__status__in=["Approved","Pending"]).select_related("shift__employee")
    return [dict(name=str(r.shift.employee),state=(
        "No updates" if r.state!="Stopped" and current-r.updated>timedelta(seconds=150) else r.state),
        time=localtime(r.updated).strftime("%H:%M:%S")) for r in rows]


@login_required
@permission_required(["fleet.view_employeeposition","fleet.view_site"],raise_exception=True)
@never_cache
def history(request):
    return route_view(request)


@login_required
@never_cache
def my_route(request):
    profile = get_object_or_404(MobileProfile, user=request.user, active=True, employee__active=True)
    return route_view(request, profile)


def route_view(request, profile=None):
    today=localdate()
    try:
        day=date.fromisoformat(request.GET.get("day",today.isoformat()))
        if not today-timedelta(days=7)<=day<=today:
            raise ValueError
    except ValueError:
        return HttpResponse("Choose a date within the past seven days.", status=400)
    samples=ShiftPoint.objects.filter(captured__date=day,captured__gte=now()-timedelta(days=7))
    shifts=MobileShift.objects.filter(pk__in=samples.values("shift_id")).select_related(
        "employee").defer("photo").order_by("-arrived")
    if profile:
        shifts=shifts.filter(profile=profile,user=request.user,employee_id=profile.employee_id)
    selected=None
    points=[]
    if request.GET.get("shift") and not request.GET.get("load"):
        code=request.GET["shift"]
        if not code.isascii() or not code.isdigit() or len(code)>18:
            return HttpResponse(status=400)
        selected=get_object_or_404(shifts,pk=code)
    elif profile:
        selected = shifts.first()
    if selected:
        points=[dict(lat=float(p.latitude),lng=float(p.longitude),accuracy=p.accuracy,
                     time=localtime(p.captured).strftime("%H:%M:%S")) for p in
                samples.filter(shift=selected).order_by("captured")]
    return render(request,"shift_route.html",dict(key="mobileattendance" if profile else "locations",
                  personal=bool(profile),day=day,shifts=shifts,
                  selected=selected,points=points,today=today,first=today-timedelta(days=7)))
