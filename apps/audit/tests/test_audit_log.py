import uuid

import pytest
from django.core.exceptions import ImproperlyConfigured

from apps.accounts.models import User
from apps.audit.models import AuditAction, AuditLog


@pytest.fixture
def actor() -> User:
    user: User = User.objects.create_user(
        email=f"audit-test-{uuid.uuid4().hex[:8]}@example.com",
        password="testpass123",
    )
    return user


def _create_log(actor: User) -> AuditLog:
    return AuditLog.objects.create(
        actor=actor,
        action=AuditAction.UPLOAD,
        target_type="file",
        target_id=uuid.uuid4(),
        target_name="test.txt",
        ip_address="127.0.0.1",
    )


def test_audit_log_is_append_only(actor: User) -> None:
    log = _create_log(actor)
    log.action = AuditAction.DOWNLOAD
    with pytest.raises(ImproperlyConfigured, match="append-only"):
        log.save()


def test_audit_log_delete_raises(actor: User) -> None:
    log = _create_log(actor)
    with pytest.raises(ImproperlyConfigured, match="cannot be deleted"):
        log.delete()


def test_audit_log_queryset_update_raises(actor: User) -> None:
    _create_log(actor)
    with pytest.raises(ImproperlyConfigured, match="append-only"):
        AuditLog.objects.filter(actor=actor).update(action=AuditAction.DELETE)


def test_audit_log_queryset_delete_raises(actor: User) -> None:
    _create_log(actor)
    with pytest.raises(ImproperlyConfigured, match="cannot be deleted"):
        AuditLog.objects.filter(actor=actor).delete()
