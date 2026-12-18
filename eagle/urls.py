from fleet.checkins import checkins, photo
from fleet.finance import ledger
from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from fleet.views import home, records, editor, manager, sheet, cashbook
urlpatterns=[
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
