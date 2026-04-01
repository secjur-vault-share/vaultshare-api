from django.urls import path

from .views import (
    FileDetailView,
    FileDownloadView,
    FileListCreateView,
    FileVersionDownloadView,
    FileVersionListView,
)

urlpatterns = [
    path("", FileListCreateView.as_view(), name="file-list"),
    path("<uuid:pk>/", FileDetailView.as_view(), name="file-detail"),
    path("<uuid:pk>/download/", FileDownloadView.as_view(), name="file-download"),
    path("<uuid:pk>/versions/", FileVersionListView.as_view(), name="file-version-list"),
    path(
        "<uuid:pk>/versions/<int:version_number>/download/",
        FileVersionDownloadView.as_view(),
        name="file-version-download",
    ),
]
