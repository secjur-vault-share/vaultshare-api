from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/files/", include("apps.storage.urls")),
    path("api/v1/audit/", include("apps.audit.urls")),
]
