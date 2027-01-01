import math
from decimal import Decimal, ROUND_HALF_UP
from django import forms
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction, IntegrityError
from django.db.models import Q, F
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import localdate, now
from django.views.decorators.http import require_POST
from .checkins import Arrival, distance_metres
from .models import MobileProfile, MobileShift, Timesheet, Leave


class Punch(forms.Form):
    latitude = forms.FloatField(min_value=-90,max_value=90)
    longitude = forms.FloatField(min_value=-180,max_value=180)
    accuracy = forms.FloatField(min_value=0,max_value=100000)
    photo = forms.CharField(required=False,max_length=180000)
    clean_photo = Arrival.clean_photo


def apply_policy(shift):
    from datetime import datetime, timedelta
    from django.utils.timezone import make_aware
    from .models import AttendancePolicy, Holiday
    policy=AttendancePolicy.objects.filter(shift=shift.shift_name,active=True).first()
    if not policy:
        return
    day=shift.date
    flags=[]
    for applies,kind,action in (
        (policy.off(day),"Weekly off",policy.weekend_punch),
        (Holiday.objects.filter(date=day).exists(),"Holiday",policy.holiday_punch),
    ):
        if applies and action=="Disallow":
            raise ValidationError(f"{kind} check-in is disabled for this shift. Contact HR.")
        if applies and action=="Review":
            flags.append(kind)
    start=make_aware(datetime.combine(day,policy.starts))
    end=make_aware(datetime.combine(day,policy.ends))
    if end<start:
        end+=timedelta(days=1)
    if shift.arrived>start+timedelta(minutes=policy.grace_in):
        flags.append("Late check-in")
    shift.earliest_exit=end-timedelta(minutes=policy.grace_out)
    if flags:
        shift.status="Pending"
        shift.policy_note=", ".join(flags)


def write_hours(shift):
    if shift.departed and shift.status=="Approved":
        duration=Decimal(str((shift.departed-shift.arrived).total_seconds()))/3600
        if not 0 <= duration <= 24:
            raise ValidationError("Shift exceeds 24 hours. Ask HR to resolve the shift.")
        sheet=Timesheet(employee=shift.employee,date=shift.date,status="Present",
                        hours=duration.quantize(Decimal(".01"),rounding=ROUND_HALF_UP))
        sheet.full_clean()
        sheet.save()
        shift.timesheet=sheet
    shift.save()
    if shift.departed or shift.status == "Rejected":
        from .models import EmployeePosition
        EmployeePosition.objects.filter(shift=shift).delete()


@login_required
def mobile(request):
    profile=MobileProfile.objects.select_related("site","employee").filter(
        user=request.user,active=True,employee__active=True).first()
    if not profile and not request.user.has_perm("fleet.view_mobileprofile"):
        raise PermissionDenied
    history=MobileShift.objects.filter(user=request.user).select_related("site","timesheet","shiftsignal").defer("photo").order_by("-pk")
    if profile:
        history=history.filter(profile=profile,employee_id=profile.employee_id)
    else:
        history=history.none()
    active=history.filter(departed=None).exclude(status="Rejected").first()
    error=""
    if request.method=="POST":
        if not profile:
            raise PermissionDenied
        try:
            with transaction.atomic():
                profile=get_object_or_404(MobileProfile.objects.select_for_update(),user=request.user,
                                          active=True,employee__active=True)
                if "close" in request.POST:
                    if not request.POST["close"].isascii() or not request.POST["close"].isdigit() or len(request.POST["close"])>18:
                        return HttpResponse("Invalid shift.",status=400)
                    shift=get_object_or_404(MobileShift.objects.select_for_update(),profile=profile,
                        user=request.user,departed=None,pk=request.POST["close"],status__in=["Approved","Pending"])
                    if shift.monitoring:
                        shift.status="Approved" if shift.attendance_status=="Present" else "Pending"
                        if not shift.zone_ok:
                            shift.reason="Arrival requires site review."
                        elif shift.status=="Pending":
                            shift.reason="Duty GPS missing or stale at checkout."
                        else:
                            from datetime import timedelta
                            last=shift.arrived
                            for stamp in shift.shiftpoint_set.order_by("captured").values_list("captured",flat=True):
                                if stamp-last>timedelta(seconds=150):
                                    shift.status="Pending"
                                    shift.reason="Duty GPS gap. Verify route before approval."
                                    break
                                last=stamp
                            if now()-last>timedelta(seconds=150):
                                shift.status="Pending"
                                shift.reason="Duty GPS stopped before checkout."
                    if "exception" in request.POST:
                        reason = request.POST["exception"].strip()
                        if not 1 <= len(reason) <= 140:
                            raise ValidationError("Provide a reason for missing GPS.")
                        shift.status = "Pending"
                        shift.reason = "Missing checkout GPS: " + reason
                        shift.reviewer = ""
                    else:
                        fix = Punch(request.POST)
                        if not fix.is_valid():
                            raise ValidationError("Check your location again before checking out.")
                        distance = distance_metres(shift.site, fix.cleaned_data)
                        accuracy = fix.cleaned_data["accuracy"]
                        shift.exit_distance = round(distance)
                        shift.exit_accuracy = math.ceil(accuracy)
                        if distance + accuracy > shift.radius:
                            shift.status = "Pending"
                            shift.reason = "Checkout outside zone or GPS uncertain."
                            shift.reviewer = ""
                    shift.departed=now()
                    if shift.earliest_exit and shift.departed < shift.earliest_exit:
                        shift.policy_note=", ".join(filter(None,(shift.policy_note,"Early checkout")))
                    if shift.policy_note:
                        shift.status="Pending"
                        shift.reviewer=""
                    if (shift.departed-shift.arrived).total_seconds()>86400:
                        shift.status="Pending"
                        shift.reason="Over 24 hours. Reject and correct manually."
                    write_hours(shift)
                else:
                    punch=Punch(request.POST)
                    if not punch.is_valid():
                        raise ValidationError("Refresh location and take the photo again.")
                    data=punch.cleaned_data
                    if profile.require_selfie and not data["photo"]:
                        raise ValidationError("Take a selfie to check in.")
                    site=profile.site
                    today=localdate()
                    if profile.employee.joined>today or Timesheet.objects.filter(employee=profile.employee,date=today).exists():
                        raise ValidationError("Check joining date or existing attendance.")
                    if Leave.objects.filter(employee=profile.employee,status="Approved",date__lte=today,until__gte=today).exists():
                        raise ValidationError("Approved leave covers today.")
                    distance=distance_metres(site,data)
                    inside=distance+data["accuracy"]<=site.radius_metres
                    shift=MobileShift(duty_gps=profile.requires_gps,zone_ok=inside,profile=profile,employee=profile.employee,user=request.user,site=site,
                        shift_name=profile.employee.shift, arrived=now(),date=today,distance=round(distance),accuracy=math.ceil(data["accuracy"]),
                        radius=site.radius_metres,photo=data["photo"],
                        status="Approved" if inside and not profile.requires_gps else "Pending")
                    apply_policy(shift)
                    shift.save()
                    if shift.duty_gps:
                        from .models import ShiftSignal
                        ShiftSignal.objects.create(shift=shift,state="No fix")
            return redirect("/mobileattendance/")
        except ValidationError as exc:
            error=" ".join(exc.messages)
        except IntegrityError:
            error="An open shift or attendance for today already exists."
    from .views import Period
    period=Period(request.GET)
    page=Paginator(period.restrict(history),31).get_page(request.GET.get("page"))
    return render(request,"mobileattendance.html",dict(profile=profile,active=active,history=page,period=period,
                  key="mobileattendance",error=error))


@login_required
@permission_required("fleet.view_mobileshift",raise_exception=True)
def reviews(request):
    from .views import Period
    period=Period(request.GET)
    can_selfie=can_review_photos(request.user)
    can_compare=can_selfie and request.user.has_perm("fleet.view_employee")
    shifts=period.restrict(MobileShift.objects.select_related("site","employee","timesheet","shiftsignal")
                           .defer("photo").order_by("-pk"))
    if can_selfie:
        shifts=shifts.annotate(has_selfie=Q(photo__isnull=False))
    if can_compare:
        shifts=shifts.annotate(portrait_updated=F("employee__portrait__updated"))
    status=request.GET.get("status","Pending")
    if status in ("Approved","Rejected"):
        shifts=shifts.filter(status=status)
    elif status:
        # A live GPS signal can temporarily turn a pending shift into Present.
        shifts=[s for s in shifts.filter(status="Pending") if s.attendance_status==status]
    rows=Paginator(shifts,20).get_page(request.GET.get("page"))
    return render(request,"shiftreview.html",dict(key="shiftreview",rows=rows,period=period,
        can_compare=can_compare,can_selfie=can_selfie,
        status=status,statuses=["Pending","Present","Approved","Rejected"]))


@permission_required("fleet.change_mobileshift",raise_exception=True)
@require_POST
@transaction.atomic
def decide(request,pk):
    shift=get_object_or_404(MobileShift.objects.select_for_update(),pk=pk,status="Pending")
    if shift.user_id==request.user.pk:
        raise PermissionDenied
    decision=request.POST.get("decision")
    reason=request.POST.get("reason","").strip()
    if decision not in ("Approved","Rejected") or not 1<=len(reason)<=180:
        return HttpResponse("Choose a decision and enter a reason.",status=400)
    if (shift.monitoring or shift.policy_note and not shift.departed) and decision=="Approved":
        return HttpResponse("Review this duty after checkout.",status=409)
    shift.status=decision
    shift.reviewer=request.user.username
    shift.reason=reason
    try:
        write_hours(shift)
    except ValidationError as exc:
        return HttpResponse(" ".join(exc.messages),content_type="text/plain",status=409)
    return redirect("/shiftreview/")


def can_review_photos(user):
    return user.has_perm("fleet.review_shift_photos") or user.has_perm("fleet.view_photo")


@permission_required("fleet.view_mobileshift",raise_exception=True)
def photo(request,pk):
    if not can_review_photos(request.user):
        raise PermissionDenied
    shift=get_object_or_404(MobileShift.objects.only("photo"),pk=pk,photo__isnull=False)
    return HttpResponse(bytes(shift.photo),content_type="image/jpeg",
        headers={"X-Content-Type-Options":"nosniff","Cache-Control":"private, no-store","Content-Security-Policy":"default-src 'none'; sandbox"})
