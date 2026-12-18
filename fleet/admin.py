from django.contrib import admin
from .models import Vehicle, Driver, Trip, Expense, Document, Invoice
admin.site.site_header="Fleet administration"
for model in (Vehicle,Driver,Trip,Document,Invoice):
    admin.site.register(model,type("RecordAdmin",(admin.ModelAdmin,),{"list_display":[f.name for f in model._meta.fields]}))
