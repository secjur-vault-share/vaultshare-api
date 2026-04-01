from django.contrib import admin
from django.urls import include, path

from apps.sharing.views import SharedWithMeView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/files/", include("apps.storage.urls")),
    path("api/v1/audit/", include("apps.audit.urls")),
    path("api/v1/shares/", include("apps.sharing.urls")),
    path("api/v1/shared-with-me/", SharedWithMeView.as_view(), name="shared-with-me"),
]
