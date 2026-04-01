from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.storage.models import File

from .models import AuditLog
from .serializers import AuditLogSerializer


class AuditLogListView(APIView):  # type: ignore[misc]
    def get(self, request: Request) -> Response:
        target_id = request.query_params.get("target_id")
        target_type = request.query_params.get("target_type")

        if not target_id or not target_type:
            raise ValidationError("Both 'target_id' and 'target_type' are required.")

        if target_type == "file":
            if not File.objects.filter(pk=target_id, owner=request.user).exists():
                raise PermissionDenied("You do not have access to this resource.")
        elif target_type in ("folder", "public_link"):
            raise PermissionDenied("Audit access for this target_type is not yet implemented.")
        else:
            raise ValidationError(f"Unknown target_type: {target_type}")

        logs = AuditLog.objects.filter(target_id=target_id, target_type=target_type).select_related(
            "actor"
        )

        return Response({"data": AuditLogSerializer(logs, many=True).data})
