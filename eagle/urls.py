from fleet import advanced, documents
from fleet.audit import history
from fleet.accounting import statement
from fleet.workspace import dashboard, calendar_view, daybook
from fleet.mobile import manifest, worker
from fleet.owner import report
from fleet import branding
from fleet.checkins import checkins, photo
from fleet.finance import ledger
from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from fleet.views import home, records, editor, manager, sheet, cashbook, invoice, performance
from fleet import dispatch
from fleet import mobile_attendance
from fleet import geolocation
from fleet import identity
from fleet import staff_reports
from fleet import shift_tracking
urlpatterns=[
    path("mobileattendance/<int:pk>/track/",shift_tracking.track),
    path("mobileattendance/routes/",shift_tracking.my_route),
    path("locations/history/",shift_tracking.history),
    path("credits/",staff_reports.credits),
    path("credits/<int:pk>/review/",staff_reports.decide),
    path("credits/<int:pk>/proof/",staff_reports.proof),
    path("monthlyhours/",staff_reports.monthly),
    path("myid/",identity.card),
    path("myid/photo/",identity.portrait),
    path("employees/<int:pk>/id/",identity.card,name="employee_card"),
    path("employees/<int:pk>/id/photo/",identity.portrait),
    path("locations/", geolocation.locations),
    path("mobileattendance/<int:pk>/position/", geolocation.position),
    path("punches/", geolocation.punches),
    path("mobileattendance/",mobile_attendance.mobile),
    path("shiftreview/",mobile_attendance.reviews),
    path("shiftreview/<int:pk>/",mobile_attendance.decide),
    path("shiftreview/<int:pk>/photo/",mobile_attendance.photo),
    path("orchestration/",dispatch.orchestration),
    path("driverboard/",dispatch.drivers), path("tripreport/",dispatch.trip_totals),
    path("live/",dispatch.live),
    path("requests/<int:pk>/review/",dispatch.review),
    path("trips/<int:pk>/action/<slug:action>/",dispatch.transition),
    path("receipts/<int:pk>/print/",dispatch.receipt),
    path("receipts/<int:pk>/proof/",dispatch.receipt,{"proof":True}),
    path("trial/",dispatch.trial),
    path("renewals/",documents.notifications),
    path("documents/<int:pk>/view/",documents.detail),
    path("scans/<int:pk>/download/",documents.download),
    path("payslips/",advanced.payslips), path("analysis/",advanced.analysis),
    path("routes/",advanced.routes), path("routes/<int:pk>/",advanced.locate),
    path("history/",history),
    path("statement/",statement),
    path("daybook/",daybook), path("calendar/",calendar_view),
    path("fleet/",home),
    *[path(name+"/",dashboard,{"key":name}) for name in ("hrm","inventory","finance")],
    path("manifest.webmanifest",manifest),
    path("sw.js",worker),
    path("owner/",report),
    path("invoice/<int:pk>/",invoice),
    path("performance/",performance),
    path("branding/", branding.configure),
    path("clients/", branding.clients),
    path("clients/new/", branding.configure, {"pk":0}),
    path("clients/<int:pk>/", branding.configure),
    path("clients/<int:pk>/export/", branding.export),
    path("brand/<int:pk>/<slug:field>/", branding.image),
    path('admin/',admin.site.urls),
    path("trips/<int:pk>/sheet/",sheet),
    path("checkins/",checkins),
    path("checkins/<int:pk>/photo/",photo),
    path("ledger/",ledger),
    path("cashbook/",cashbook),
    path("manager/",manager),
    path('login/',LoginView.as_view(template_name="login.html")),
    path('logout/',LogoutView.as_view()),
    path('',home),
    path('<slug:key>/',records),
    path('<slug:key>/new/',editor),
    path('<slug:key>/<int:pk>/',editor),
]
