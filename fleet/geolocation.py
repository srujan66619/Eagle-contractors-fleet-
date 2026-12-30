"""Employee location sharing is separate from attendance and trip tracking."""
import csv
from datetime import timedelta

from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils.timezone import localtime, now
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .advanced import Position
from .models import EmployeePosition, MobileShift, Site
from .owner import csv_row
from .views import Period


@login_required
@require_POST
@transaction.atomic
def position(request, pk):
    shift = get_object_or_404(MobileShift.objects.select_for_update(), pk=pk, user=request.user,
                              profile__user=request.user, departed=None, status__in=["Pending", "Approved"])
    if shift.duty_gps:
        return HttpResponse(status=403)
    if request.POST.get("action") == "stop":
        EmployeePosition.objects.filter(shift=shift).delete()
        return HttpResponse(status=204)
    form = Position(request.POST)
    if (request.POST.get("action") != "share" or not form.is_valid()
            or not shift.profile.active or not shift.employee.active
            or shift.arrived < now()-timedelta(hours=24)):
        return HttpResponse(status=400)
    EmployeePosition.objects.update_or_create(shift=shift, defaults=form.cleaned_data)
    return HttpResponse(status=204)


@login_required
@permission_required(["fleet.view_employeeposition", "fleet.view_site"], raise_exception=True)
@never_cache
def locations(request):
    if "minutes" not in request.GET:
        return render(request, "locations.html", {"key":"locations"})
    minutes = request.GET["minutes"]
    if minutes not in ("5", "10", "30"):
        return HttpResponse(status=400)
    current = now()
    records = EmployeePosition.objects.select_related("shift__employee").filter(
        updated__gte=current-timedelta(minutes=int(minutes)), shift__departed=None,
        shift__arrived__gte=current-timedelta(hours=24), shift__user__is_active=True,
        shift__profile__active=True, shift__employee__active=True,
        shift__status__in=["Pending","Approved"]).order_by("-updated")
    people = [dict(name=str(row.shift.employee), lat=float(row.latitude), lng=float(row.longitude),
                   radius=row.accuracy, time=localtime(row.updated).strftime("%H:%M:%S")) for row in records if not row.shift.duty_gps or row.updated>=current-timedelta(seconds=150)]
    sites = [dict(name=s.name, lat=float(s.latitude), lng=float(s.longitude), radius=s.radius_metres)
             for s in Site.objects.order_by("name")]
    from .shift_tracking import alerts
    return JsonResponse(dict(people=people, sites=sites, alerts=alerts(current)))


@login_required
@permission_required("fleet.view_mobileshift", raise_exception=True)
def punches(request):
    period = Period(request.GET)
    name = request.GET.get("q","").strip()[:100]
    status = request.GET.get("status","")
    from django.db.models import Q
    shifts = period.restrict(MobileShift.objects.select_related("employee","site").defer("photo"))
    if name:
        shifts = shifts.filter(Q(employee__name__icontains=name) | Q(employee__code__icontains=name))
    shifts=shifts.select_related("shiftsignal")
    headers = ["Employee","Code","Date","Day","Check in","Check out","Duration","Shift","Status","Source","Site","In distance","Out distance"]
    rows = []
    for shift in shifts.order_by("-arrived"):
        if status and shift.attendance_status!=status:
            continue
        duration = ""
        if shift.departed:
            hours, minutes = divmod(int((shift.departed-shift.arrived).total_seconds()//60),60)
            duration = f"{hours}:{minutes:02d}"
        rows.append([shift.employee.name, shift.employee.code, shift.date, shift.date.strftime("%a"),
                     localtime(shift.arrived).strftime("%H:%M"),
                     localtime(shift.departed).strftime("%d %b %H:%M") if shift.departed else "",
                     duration, shift.shift_name, shift.attendance_status, "Mobile", shift.site.name,
                     f"{shift.distance} m", f"{shift.exit_distance} m" if shift.exit_distance is not None else ""])
    if "csv" in request.GET and period.is_valid():
        response = HttpResponse(content_type="text/csv",headers={"Content-Disposition":"attachment; filename=punches.csv"})
        writer = csv.writer(response)
        writer.writerow(headers)
        writer.writerows(csv_row(row) for row in rows)
        return response
    return render(request, "punches.html", dict(key="punches",period=period,q=name,status=status,
                  statuses=["Approved","Pending","Present","Rejected"],headers=headers,rows=rows))
