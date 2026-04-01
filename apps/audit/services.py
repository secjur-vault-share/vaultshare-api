import uuid
from typing import Any

from apps.accounts.models import User

from .models import AuditAction, AuditLog


class AuditService:
    @staticmethod
    def append(
        *,
        actor: User | None,
        action: AuditAction,
        target_type: str,
        target_id: uuid.UUID,
        target_name: str,
        ip: str | None,
        **metadata: Any,
    ) -> AuditLog:
        return AuditLog.objects.create(
            actor=actor,
            action=action,
            target_type=target_type,
            target_id=target_id,
            target_name=target_name,
            ip_address=ip,
            metadata=metadata,
        )
