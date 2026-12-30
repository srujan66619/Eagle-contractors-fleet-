from contextvars import ContextVar
from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.shortcuts import render
from django.core.paginator import Paginator
from .models import AuditEvent

actor = ContextVar("actor", default=None)


def capture(get_response):
    def handle(request):
        if request.method != "POST" or not request.user.is_authenticated:
            return get_response(request)
        token = actor.set(request.user.get_username())
        try:
            with transaction.atomic():
                response = get_response(request)
                if response.status_code >= 500:
                    transaction.set_rollback(True)
                return response
        finally:
            actor.reset(token)
    return handle


@receiver(post_save, dispatch_uid="fleet.audit.save")
@receiver(post_delete, dispatch_uid="fleet.audit.delete")
def record(sender, instance, signal, created=False, **kwargs):
    if not actor.get() or sender._meta.app_label != "fleet" or sender._meta.model_name in ("auditevent","loginwindow","shiftpoint","shiftsignal"):
        return
    action = "Delete" if signal == post_delete else ("Create" if created else "Update")
    AuditEvent.objects.create(actor=actor.get(), entity=sender.__name__,
                              object_id=instance.pk, action=action)


@login_required
@permission_required("fleet.view_auditevent", raise_exception=True)
def history(request):
    from .views import Period
    period = Period(request.GET)
    events = period.restrict(AuditEvent.objects.order_by("-pk"), "recorded__date")
    for field in ("actor","entity","action"):
        if request.GET.get(field):
            events = events.filter(**{field+"__iexact":request.GET[field]})
    query = request.GET.copy()
    query.pop("page",None)
    return render(request,"history.html",dict(key="history",period=period,query=query.urlencode(),
        page=Paginator(events,50).get_page(request.GET.get("page"))))
