import base64
import io
import json
import struct
import zipfile
import zlib

from django import forms
from django.conf import settings
from django.utils.timezone import localdate
from datetime import timedelta
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import FileResponse, HttpResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Company

IMAGES = ("logo", "favicon", "letterhead")
IDENTITY = ("name","product","contact","address","gstin","theme","light_sidebar","dark_mode")
TERMS = ("plan","fee","billing","renewal","finance","hr","inventory","support")
MODULES = {
    "finance": {"orchestration","tripreport","trial","paymentaccounts","accounts","analysis","statement","daybook","finance","transactions","invoices","ledger","cashbook","receipts","expenses","manager","invoice","performance","owner","overheads"},
    "inventory": {"inventory","warehouses","suppliers","items","movements"},
    "hr": {"shiftpolicies","credits","monthlyhours","myid","locations","punches","mobileprofiles","mobileattendance","shiftreview","organization","payslips","holidays","policies","salaries","calendar","hrm","departments","employees","timesheets","leaves","payroll","attendance","checkins","sites"},
    "support": {"tickets"},
}


def validate_png(data):
    if len(data)>512*1024 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValidationError("Choose a PNG smaller than 512 KB.")
    offset=8
    compressed=bytearray()
    while offset+12<=len(data):
        size,kind=struct.unpack(">I4s",data[offset:offset+8])
        end=offset+8+size
        payload=data[offset+8:end]
        if data[end:end+4]!=struct.pack(">I",zlib.crc32(kind+payload)):
            break
        if offset==8:
            if kind!=b"IHDR" or size!=13:
                break
            w,h,depth,color,compression,filtering,interlace=struct.unpack(">IIBBBBB",payload)
            if not (0<w<=2048 and 0<h<=2048 and depth==8 and color in (2,6)
                    and not any((compression,filtering,interlace))):
                raise ValidationError("Use a non-interlaced RGB or RGBA PNG up to 2048 × 2048.")
        elif kind==b"IDAT":
            compressed.extend(payload)
        elif kind==b"IEND" and not size and end+4==len(data):
            limit=h*(1+w*(3 if color==2 else 4))
            try:
                decoder=zlib.decompressobj()
                raw=decoder.decompress(compressed,limit+1)
                if decoder.eof and len(raw)==limit:
                    return data
            except zlib.error:
                pass
            break
        offset=end+4
    raise ValidationError("Invalid PNG file.")


class BrandForm(forms.ModelForm):
    class Meta:
        model=Company
        fields=IDENTITY+TERMS
        widgets={"renewal":forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"})}

    def __init__(self,*args,customer=False,**kwargs):
        super().__init__(*args,**kwargs)
        if not customer:
            for field in TERMS:
                self.fields.pop(field)
        for field in IMAGES:
            self.fields[field]=forms.FileField(required=False)
            self.fields["remove_"+field]=forms.BooleanField(required=False)

    def clean(self):
        data=super().clean()
        for field in IMAGES:
            upload=data.get(field)
            if upload:
                try:
                    setattr(self.instance,field,validate_png(upload.read(524289)))
                except ValidationError as error:
                    self.add_error(field,error)
            elif data.get("remove_"+field):
                setattr(self.instance,field,None)
        return data


def company_context(request):
    return {"practice":settings.FLEET_DEMO,"brand":request.brand,"seller":settings.SELLER_MODE}


def company_middleware(get_response):
    def handle(request):
        request.brand,_=Company.objects.defer(*IMAGES).get_or_create(pk=1)
        parts=request.path.strip("/").split("/")
        for flag,pages in MODULES.items():
            if not getattr(request.brand,flag) and (parts[0] in pages or
                    parts[:3]==["admin","fleet","invoice"] and flag=="finance"):
                return HttpResponse("Module unavailable for this plan.",status=403)
        return get_response(request)
    return handle


def owner(request, seller=False):
    if not request.user.is_superuser or (seller and not settings.SELLER_MODE):
        raise PermissionDenied


@login_required
def configure(request,pk=1):
    owner(request,pk!=1)
    entity=get_object_or_404(Company,pk=pk) if pk else Company(name="")
    form=BrandForm(request.POST if request.method=="POST" else None,request.FILES or None,
                   instance=entity,customer=pk!=1)
    if form.is_valid():
        entity=form.save()
        return redirect(("/branding/" if pk==1 else f"/clients/{entity.pk}/")+"?saved=1")
    return render(request,"branding.html",dict(form=form,company=entity,customer=pk!=1,
        identity=IDENTITY,terms=TERMS,images=IMAGES,key="clients" if pk!=1 else "branding"))


@login_required
def clients(request):
    owner(request,True)
    items=Company.objects.exclude(pk=1).defer(*IMAGES).order_by("name")
    today=localdate()
    query=request.GET.get("q","").strip()
    summary={
        "count":items.count(),
        "due":items.filter(renewal__range=(today,today+timedelta(days=30))).count(),
        "expired":items.filter(renewal__lt=today).count(),
        "lifetime":items.filter(renewal=None).count(),
    }
    if query:
        items=items.filter(name__icontains=query)
    return render(request,"clients.html",dict(items=items,key="clients",summary=summary,q=query))


def image(request,pk,field):
    if field not in IMAGES:
        raise Http404
    if pk!=1:
        owner(request,True)
    if field=="letterhead" and not request.user.is_authenticated:
        raise PermissionDenied
    data=getattr(get_object_or_404(Company,pk=pk),field)
    if not data:
        raise Http404
    return HttpResponse(bytes(data),content_type="image/png",headers={
        "Cache-Control":"private, no-store","Content-Security-Policy":"default-src 'none'; sandbox"})


def customer_config(company):
    values={k:getattr(company,k) for k in IDENTITY+TERMS+("code",)}
    for field in IMAGES:
        data=getattr(company,field)
        values[field]=base64.b64encode(data).decode() if data else None
    return json.dumps(values,default=str,ensure_ascii=False)


@login_required
@require_POST
def export(request,pk):
    owner(request,True)
    company=get_object_or_404(Company.objects.exclude(pk=1),pk=pk)
    source=settings.BASE_DIR/"client-base.zip"
    if not source.exists():
        return HttpResponse("Install the complete Seller bundle to export clients.",status=503)
    # Only append this customer's preset to the pristine release archive.
    output=io.BytesIO(source.read_bytes())
    with zipfile.ZipFile(output,"a",compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("client.json",customer_config(company))
    output.seek(0)
    return FileResponse(output,as_attachment=True,filename=f"Fleet-{company.code}.zip",
                        headers={"Cache-Control":"no-store"})
