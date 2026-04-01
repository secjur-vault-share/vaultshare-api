from django.urls import path

from .views import FileDetailView, FileDownloadView, FileListCreateView

urlpatterns = [
    path("", FileListCreateView.as_view(), name="file-list"),
    path("<uuid:pk>/", FileDetailView.as_view(), name="file-detail"),
    path("<uuid:pk>/download/", FileDownloadView.as_view(), name="file-download"),
]
