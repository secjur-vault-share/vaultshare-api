import uuid

from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.utils import get_client_ip
from apps.sharing.constants import PermissionLevel
from apps.sharing.serializers import (
    FileShareSerializer,
    FolderShareSerializer,
    ShareCreateSerializer,
)
from apps.sharing.services import ShareService
from apps.storage.models import File, Folder


class FileShareView(APIView):  # type: ignore[misc]
    permission_classes = [IsAuthenticated]

    def post(self, request: Request, file_id: uuid.UUID) -> Response:
        serializer = ShareCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        file = File.objects.filter(pk=file_id, deleted_at__isnull=True).first()
        if file is None:
            raise NotFound("File not found.")

        share = ShareService.share(
            owner=request.user,
            target=file,
            recipient_email=serializer.validated_data["recipient_email"],
            permission=PermissionLevel[serializer.validated_data["permission"]],
            ip=get_client_ip(request),
        )
        return Response(
            {"data": FileShareSerializer(share).data},
            status=status.HTTP_201_CREATED,
        )


class FolderShareView(APIView):  # type: ignore[misc]
    permission_classes = [IsAuthenticated]

    def post(self, request: Request, folder_id: uuid.UUID) -> Response:
        serializer = ShareCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        folder = Folder.objects.filter(pk=folder_id, deleted_at__isnull=True).first()
        if folder is None:
            raise NotFound("Folder not found.")

        share = ShareService.share(
            owner=request.user,
            target=folder,
            recipient_email=serializer.validated_data["recipient_email"],
            permission=PermissionLevel[serializer.validated_data["permission"]],
            ip=get_client_ip(request),
        )
        return Response(
            {"data": FolderShareSerializer(share).data},
            status=status.HTTP_201_CREATED,
        )


class ShareRevokeView(APIView):  # type: ignore[misc]
    permission_classes = [IsAuthenticated]

    def delete(self, request: Request, share_id: uuid.UUID) -> Response:
        target_type = request.query_params.get("type")
        if target_type not in ("file", "folder"):
            raise ValidationError({"type": ["Query parameter 'type' must be 'file' or 'folder'."]})

        ShareService.revoke(
            owner=request.user,
            share_id=share_id,
            target_type=target_type,
            ip=get_client_ip(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class SharedWithMeView(APIView):  # type: ignore[misc]
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        result = ShareService.list_shared_with_me(user=request.user)
        return Response(
            {
                "data": {
                    "files": FileShareSerializer(result["files"], many=True).data,
                    "folders": FolderShareSerializer(result["folders"], many=True).data,
                }
            }
        )
