import base64
from io import BytesIO
from PIL import Image
import math
from django import forms
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.timezone import localdate, now
from .models import Driver, Attendance, Site, Checkin
from .views import modules


def distance_metres(site,data):
    lat1,lat2=map(math.radians,[float(site.latitude),data["latitude"]])
    delta=math.radians(data["longitude"]-float(site.longitude))
    h=math.sin((lat2-lat1)/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin(delta/2)**2
    return 12742000*math.asin(math.sqrt(min(1,h)))


class Arrival(forms.Form):
    driver = forms.ModelChoiceField(queryset=Driver.objects.filter(active=True))
    site = forms.ModelChoiceField(queryset=Site.objects.all())
    shift = forms.ChoiceField(choices=Attendance._meta.get_field("shift").choices)
    latitude = forms.FloatField(min_value=-90,max_value=90,widget=forms.HiddenInput)
    longitude = forms.FloatField(min_value=-180,max_value=180,widget=forms.HiddenInput)
    accuracy = forms.FloatField(min_value=0,widget=forms.HiddenInput)
    photo = forms.CharField(required=False,max_length=180000,widget=forms.HiddenInput)

    def clean_photo(self):
        raw=self.cleaned_data["photo"]
        if not raw:
            return None
        try:
            data=base64.b64decode(raw,validate=True)
        except ValueError:
            raise forms.ValidationError("Invalid camera data.")
        # Only the 240x180 camera canvas is accepted. Decode before storing
        # and create a clean JPEG without EXIF, comments or appended data.
        try:
            with Image.open(BytesIO(data), formats=("JPEG",)) as image:
                if image.size != (240, 180):
                    raise forms.ValidationError("Use the camera to take a fresh 240 × 180 photo.")
                image.load()
                clean=BytesIO()
                rgb=image.convert("RGB")
                rgb.info.clear()
                rgb.save(clean, format="JPEG", quality=90)
                return clean.getvalue()
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            raise forms.ValidationError("Invalid camera photo. Take a new photo.")

    def clean(self):
        data=super().clean()
        if self.errors:
            return data
        site=data["site"]
        distance=distance_metres(site,data)
        if distance+data["accuracy"]>site.radius_metres:
            raise forms.ValidationError("Outside the site or GPS accuracy too low. Try again or use manual attendance.")
        if Attendance.objects.filter(driver=data["driver"],date=localdate(),shift=data["shift"]).exists():
            raise forms.ValidationError("Already marked for this shift.")
        if Checkin.objects.filter(attendance__driver=data["driver"],departed=None).exists():
            raise forms.ValidationError("Check out the open shift first.")
        data["distance"]=round(distance)
        return data


@login_required
@permission_required("fleet.view_checkin",raise_exception=True)
@transaction.atomic
def checkins(request):
    user=request.user
    form=Arrival()
    if request.method=="POST":
        if "close" in request.POST:
            if not user.has_perm("fleet.change_checkin"):
                raise PermissionDenied
            code = request.POST["close"]
            if not code.isascii() or not code.isdigit() or len(code)>18:
                return HttpResponse("Invalid shift.",status=400)
            entry=get_object_or_404(Checkin,pk=code,departed=None)
            entry.departed=now()
            entry.save(update_fields=["departed"])
            return redirect("/checkins/")
        if not user.has_perms(["fleet.add_attendance","fleet.add_checkin"]):
            raise PermissionDenied
        form=Arrival(request.POST)
        if form.is_valid():
            data=form.cleaned_data
            attendance=Attendance.objects.create(driver=data["driver"],shift=data["shift"],status="Present")
            Checkin.objects.create(attendance=attendance,site=data["site"],photo=data["photo"],
                distance=data["distance"],recorded_by=user.username)
            return redirect("/checkins/")
    entries=Checkin.objects.select_related("attendance__driver","site").order_by("-arrived")
    return render(request,"checkins.html",dict(nav=modules,key="checkins",form=form,entries=entries))


@login_required
@permission_required(["fleet.view_photo","fleet.view_checkin"],raise_exception=True)
def photo(request,pk):
    entry=get_object_or_404(Checkin,pk=pk,photo__isnull=False)
    if request.method=="POST":
        if not request.user.has_perm("fleet.delete_checkin"):
            raise PermissionDenied
        entry.photo=None
        entry.save(update_fields=["photo"])
        return redirect("/checkins/")
    return HttpResponse(bytes(entry.photo),content_type="image/jpeg",headers={
        "Cache-Control":"private, no-store","Content-Security-Policy":"default-src 'none'; sandbox"})
