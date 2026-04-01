from django.urls import path

from apps.sharing.views import FileShareView, FolderShareView, ShareRevokeView

urlpatterns = [
    path("files/<uuid:file_id>/", FileShareView.as_view(), name="file-share"),
    path("folders/<uuid:folder_id>/", FolderShareView.as_view(), name="folder-share"),
    path("<uuid:share_id>/", ShareRevokeView.as_view(), name="share-revoke"),
]
