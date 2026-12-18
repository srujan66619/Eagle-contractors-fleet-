"""Provision one offline database. Never load a client's business records from the seller."""
from base64 import b64decode
from django.db import transaction
from .branding import IDENTITY, TERMS, IMAGES, validate_png
from .models import Company


@transaction.atomic
def provision(profile):
    current=Company.objects.filter(pk=1).first()
    if current and str(current.code)!=profile["code"]:
        raise RuntimeError("The selected database belongs to another company.")
    company=current or Company(pk=1,code=profile["code"])
    if current is None:
        for field in IDENTITY:
            setattr(company,field,profile.get(field,True) if field=="inventory" else profile[field])
        for field in IMAGES:
            if profile[field]:
                setattr(company,field,validate_png(b64decode(profile[field],validate=True)))
    for field in TERMS:
        setattr(company,field,profile.get(field,True) if field=="inventory" else profile[field])
    company.full_clean()
    company.save()
