import io

from django.core.management.base import BaseCommand

from apps.accounts.models import User
from apps.audit.models import AuditAction
from apps.audit.services import AuditService
from apps.storage.services import FileService

DEMO_EMAIL = "demo@vaultshare.io"
DEMO_PASSWORD = "demo1234"

SEED_FILES = [
    ("readme.txt", b"Welcome to VaultShare. This is a sample text file."),
    ("report.pdf", b"%PDF-1.4 fake pdf content for seeding purposes"),
    ("logo.png", b"\x89PNG\r\n\x1a\nfake png content for seeding"),
    ("data.csv", b"id,name,value\n1,alpha,100\n2,beta,200\n3,gamma,300"),
    ("notes.txt", b"Phase 3 seed data - minimal demo data for acceptance tests."),
]


class Command(BaseCommand):
    help = "Seed the database with demo data (Phase 3: minimal)"

    def add_arguments(self, parser):  # type: ignore[no-untyped-def]
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Wipe existing seed data and re-seed cleanly",
        )

    def handle(self, *args, **options):  # type: ignore[no-untyped-def]
        if options["reset"]:
            self._reset()

        user = self._ensure_user()
        self._seed_files(user)

        self.stdout.write(
            self.style.SUCCESS("Seed v1: minimal demo data — full seed available after Phase 6")
        )

    def _reset(self) -> None:
        from apps.storage.models import File, FileVersion, Folder

        FileVersion.objects.all().delete()
        File.objects.all().delete()
        Folder.objects.all().delete()
        # AuditLog cannot be deleted via ORM — use raw SQL for reset only
        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM audit_auditlog")
        User.objects.filter(email=DEMO_EMAIL).delete()
        self.stdout.write(self.style.WARNING("Reset: cleared all seed data."))

    def _ensure_user(self) -> User:
        obj, created = User.objects.get_or_create(
            email=DEMO_EMAIL,
            defaults={"username": "demo"},
        )
        user: User = obj
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save()
            self.stdout.write(f"  Created user: {DEMO_EMAIL}")
        else:
            self.stdout.write(f"  User exists: {DEMO_EMAIL}")
        return user

    def _seed_files(self, user: User) -> None:
        from apps.storage.models import File

        for name, content in SEED_FILES:
            if File.objects.filter(owner=user, name=name, deleted_at__isnull=True).exists():
                self.stdout.write(f"  Skipping (exists): {name}")
                continue

            file_obj = io.BytesIO(content)
            file = FileService.upload(
                owner=user,
                file_obj=file_obj,
                name=name,
                folder=None,
                ip="127.0.0.1",
            )
            self.stdout.write(f"  Uploaded: {name}")

            AuditService.append(
                actor=user,
                action=AuditAction.DOWNLOAD,
                target_type="file",
                target_id=file.id,
                target_name=file.name,
                ip="127.0.0.1",
            )
