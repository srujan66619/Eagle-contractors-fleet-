from datetime import timedelta
from hashlib import sha256
from pathlib import Path

from django import forms
from django.contrib.auth.decorators import permission_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils.timezone import localdate
from django.views.decorators.cache import never_cache

from .models import Document, DocumentScan

TYPES = {"pdf": b"%PDF-", "jpg": b"\xff\xd8\xff", "png": b"\x89PNG\r\n\x1a\n"}
LABELS = {"Registration":"Registration (RC)", "Pollution":"Pollution (PUC)"}


def validate_upload(upload):
    ext = Path(upload.name).suffix.lower()[1:]
    extension = "jpg" if ext == "jpeg" else ext
    if upload.size > 5*1024*1024:
        raise forms.ValidationError("Maximum file size is 5 MB.")
    if extension not in TYPES or not upload.read(8).startswith(TYPES[extension]):
        raise forms.ValidationError("Choose a PDF, JPG or PNG matching its extension.")
    upload.seek(0)
    return extension


class Paperwork(forms.ModelForm):
    scan = forms.FileField(required=False, label="Upload document",
        widget=forms.FileInput(attrs={"accept":".pdf,.jpg,.jpeg,.png"}))

    class Meta:
        model = Document
        fields = ["vehicle","kind","number","issuer","issued","expiry"]
        widgets = {name:forms.DateInput(format="%Y-%m-%d", attrs={"type":"date"})
                   for name in ("issued","expiry")}

    def __init__(self, *args, fixed_kind=None, **kwargs):
        super().__init__(*args, **kwargs)
        if fixed_kind:
            self.instance.kind = fixed_kind
            self.title = LABELS.get(fixed_kind, fixed_kind)
            del self.fields["kind"], self.fields["vehicle"]
        elif self.instance.pk:
            for name in ("kind","vehicle"):
                self.fields[name].disabled = True

    def clean_scan(self):
        upload = self.cleaned_data.get("scan")
        if upload:
            self.extension = validate_upload(upload)
        return upload

    def save_with_scan(self):
        doc = self.save()
        upload = self.cleaned_data.get("scan")
        if upload:
            DocumentScan.objects.create(document=doc, number=doc.number, expiry=doc.expiry,
                                        extension=self.extension, data=upload.read())
        return doc


def vehicle_papers(request, vehicle):
    existing = []
    forms = []
    if request.user.has_perm("fleet.view_document"):
        if vehicle:
            existing = list(vehicle.document_set.order_by("expiry"))
        if request.user.has_perm("fleet.add_document"):
            used = {doc.kind for doc in existing}
            for kind, _ in Document._meta.get_field("kind").choices:
                if kind not in used:
                    forms.append(Paperwork(request.POST if request.method=="POST" else None,
                        request.FILES if request.method=="POST" else None, prefix=kind, fixed_kind=kind, empty_permitted=True,
                        use_required_attribute=False))
    return existing, forms


def status(expiry, today):
    days = (expiry-today).days
    if days < 0:
        return f"Expired {abs(days)} day{'s' if days != -1 else ''} ago"
    if not days:
        return "Expires today"
    return f"{days} day{'s' if days != 1 else ''} left"


def upcoming():
    return Document.objects.filter(expiry__lte=localdate()+timedelta(days=30)).order_by("expiry","pk")


@permission_required("fleet.view_document", raise_exception=True)
@never_cache
def notifications(request):
    today = localdate()
    docs = upcoming()
    if "count" in request.GET:
        # Changing which policy is due must refresh the reminder even at equal counts.
        revision = sha256()
        total = expired = 0
        for pk, vehicle, kind, expiry in docs.values_list("pk", "vehicle_id", "kind", "expiry").iterator():
            revision.update(f"{pk}:{vehicle}:{kind}:{expiry};".encode())
            total += 1
            expired += expiry < today
        return JsonResponse({"count":total, "expired":expired, "revision":revision.hexdigest(),
                             "today":today.isoformat()})
    rows = [(doc,status(doc.expiry,today)) for doc in docs.select_related("vehicle")]
    return render(request,"renewals.html",dict(rows=rows,today=today,key="renewals"))


@permission_required("fleet.view_document", raise_exception=True)
@never_cache
def detail(request, pk):
    doc = get_object_or_404(Document, pk=pk)
    return render(request,"paper.html",dict(doc=doc, key="documents",
        scans=doc.scans.defer("data").order_by("-pk"), status=status(doc.expiry,localdate())))


@permission_required("fleet.view_document", raise_exception=True)
@never_cache
def download(request, pk):
    scan = get_object_or_404(DocumentScan, pk=pk)
    return HttpResponse(bytes(scan.data), content_type="application/octet-stream", headers={
        "Content-Disposition":f'attachment; filename="document-{pk}.{scan.extension}"',
        "X-Content-Type-Options":"nosniff"})
