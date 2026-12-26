"""Private employee cards. Link self-service to an account, never to a name."""
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .branding import validate_png
from .models import Employee, EmployeePortrait


def employee_for(request, pk):
    staff = Employee.objects.select_related("department")
    if pk is None:
        return get_object_or_404(staff, active=True, mobileprofile__active=True, mobileprofile__user=request.user)
    if not request.user.has_perm("fleet.view_employee"):
        raise PermissionDenied
    return get_object_or_404(staff, pk=pk)


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def card(request, pk=None):
    employee = employee_for(request, pk)
    can_edit = pk is not None and request.user.has_perm("fleet.change_employee")
    error = ""
    if request.method == "POST":
        if not can_edit:
            raise PermissionDenied
        if request.POST.get("action") == "remove":
            EmployeePortrait.objects.filter(employee=employee).delete()
            return redirect(request.path)
        upload = request.FILES.get("portrait")
        try:
            if not upload or upload.size > 512*1024:
                raise ValidationError("Select a photo up to 512 KB after cropping.")
            image = validate_png(upload.read())
            EmployeePortrait.objects.update_or_create(employee=employee, defaults={"image": image})
            return redirect(request.path)
        except ValidationError as exc:
            error = " ".join(exc.messages)
    names = employee.name.split()
    initials = (names[0][:1] + (names[-1][:1] if len(names)>1 else names[0][1:2])).upper() if names else "?"
    return render(request, "employee_card.html", dict(
        key="employees" if pk else "myid", employee=employee, initials=initials,
        has_photo=EmployeePortrait.objects.filter(employee=employee).exists(),
        can_edit=can_edit, error=error, personal=pk is None))


@login_required
@never_cache
def portrait(request, pk=None):
    employee = employee_for(request, pk)
    photo = get_object_or_404(EmployeePortrait, employee=employee)
    return HttpResponse(bytes(photo.image), content_type="image/png",
                        headers={"X-Content-Type-Options":"nosniff","Content-Security-Policy":"default-src 'none'; sandbox"})
