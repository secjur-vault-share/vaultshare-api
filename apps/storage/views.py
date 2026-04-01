import uuid

from django.http import StreamingHttpResponse
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.utils import get_client_ip
from apps.sharing.constants import PermissionLevel
from apps.sharing.services import PermissionService

from .models import File, Folder
from .serializers import FileSerializer, UploadSerializer
from .services import FileService


class FileListCreateView(APIView):  # type: ignore[misc]
    def get(self, request: Request) -> Response:
        folder_id = request.query_params.get("folder")
        files = FileService.list(user=request.user, folder_id=folder_id)
        return Response({"data": FileSerializer(files, many=True).data})

    def post(self, request: Request) -> Response:
        serializer = UploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uploaded_file = serializer.validated_data["file"]
        name = serializer.validated_data.get("name") or uploaded_file.name
        folder_id = serializer.validated_data.get("folder")

        folder = None
        if folder_id:
            try:
                folder = Folder.objects.get(
                    pk=folder_id, owner=request.user, deleted_at__isnull=True
                )
            except Folder.DoesNotExist:
                raise PermissionDenied("Folder not found or access denied.") from None

        file = FileService.upload(
            owner=request.user,
            file_obj=uploaded_file.file,
            name=name,
            folder=folder,
            ip=get_client_ip(request),
        )

        return Response(
            {"data": FileSerializer(file).data},
            status=status.HTTP_201_CREATED,
        )


class FileDetailView(APIView):  # type: ignore[misc]
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        try:
            file = File.objects.select_related("current_version").get(
                pk=pk, deleted_at__isnull=True
            )
        except File.DoesNotExist:
            raise NotFound("File not found.") from None

        PermissionService.require(request.user, file, PermissionLevel.VIEWER)

        return Response({"data": FileSerializer(file).data})

    def delete(self, request: Request, pk: uuid.UUID) -> Response:
        FileService.soft_delete(
            user=request.user,
            file_id=pk,
            ip=get_client_ip(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class FileDownloadView(APIView):  # type: ignore[misc]
    def get(self, request: Request, pk: uuid.UUID) -> StreamingHttpResponse:
        file, version, stream = FileService.download(
            user=request.user,
            file_id=pk,
            ip=get_client_ip(request),
        )
        response = StreamingHttpResponse(
            stream, content_type=file.mime_type or "application/octet-stream"
        )
        response["Content-Disposition"] = f'attachment; filename="{file.name}"'
        return response
