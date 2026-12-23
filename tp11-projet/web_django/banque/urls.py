from django.contrib import admin
from django.urls import path
from fraude.views import verifier

urlpatterns = [path("", verifier, name="verifier"), path("admin/", admin.site.urls)]
