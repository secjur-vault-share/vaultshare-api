import io

from django.core.management.base import BaseCommand

from apps.accounts.models import User
from apps.sharing.constants import PermissionLevel
from apps.sharing.services import ShareService
from apps.storage.services import FileService

USERS = [
    ("demo@vaultshare.io", "demo1234", "demo"),
    ("alice@vaultshare.io", "alice1234", "alice"),
    ("bob@vaultshare.io", "bob1234", "bob"),
]

SEED_FILES = [
    ("readme.txt", b"Welcome to VaultShare. This is a sample text file."),
    ("report.pdf", b"%PDF-1.4 fake pdf content for seeding purposes"),
    ("logo.png", b"\x89PNG\r\n\x1a\nfake png content for seeding"),
    ("data.csv", b"id,name,value\n1,alpha,100\n2,beta,200\n3,gamma,300"),
    ("notes.txt", b"Phase 4 seed data - sharing and permissions demo."),
]

VERSIONED_FILES = [
    # (owner_email, filename, [version_contents])
    (
        "demo@vaultshare.io",
        "readme.txt",
        [
            b"Welcome to VaultShare. This is version 2 of the readme.",
            b"Welcome to VaultShare. Version 3 \u2014 final draft.",
        ],
    ),
    (
        "demo@vaultshare.io",
        "report.pdf",
        [
            b"%PDF-1.4 updated report content \u2014 version 2",
        ],
    ),
    (
        "alice@vaultshare.io",
        "data.csv",
        [
            b"id,name,value\n1,alpha,110\n2,beta,210\n3,gamma,310\n4,delta,400",
        ],
    ),
]


class Command(BaseCommand):
    help = "Seed the database with demo data (Phase 4: sharing)"

    def add_arguments(self, parser):  # type: ignore[no-untyped-def]
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Wipe existing seed data and re-seed cleanly",
        )

    def handle(self, *args, **options):  # type: ignore[no-untyped-def]
        if options["reset"]:
            self._reset()

        users = self._ensure_users()
        demo = users["demo@vaultshare.io"]
        alice = users["alice@vaultshare.io"]
        bob = users["bob@vaultshare.io"]

        self._seed_files(demo, SEED_FILES[:3])
        self._seed_files(alice, SEED_FILES[3:4])
        self._seed_files(bob, SEED_FILES[4:])

        self._seed_shares(demo, alice, bob)
        self._seed_versions(users)

        self.stdout.write(self.style.SUCCESS("Seed v3: Phase 5 versioning data seeded."))

    def _reset(self) -> None:
        from apps.sharing.models import FileShare, FolderShare
        from apps.storage.models import File, FileVersion, Folder

        FileShare.objects.all().delete()
        FolderShare.objects.all().delete()
        FileVersion.objects.all().delete()
        File.objects.all().delete()
        Folder.objects.all().delete()

        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM audit_auditlog")

        emails = [u[0] for u in USERS]
        User.objects.filter(email__in=emails).delete()
        self.stdout.write(self.style.WARNING("Reset: cleared all seed data."))

    def _ensure_users(self) -> dict[str, User]:
        created_users = {}
        for email, password, username in USERS:
            obj, created = User.objects.get_or_create(
                email=email,
                defaults={"username": username},
            )
            user: User = obj
            if created:
                user.set_password(password)
                user.save()
                self.stdout.write(f"  Created user: {email}")
            else:
                self.stdout.write(f"  User exists: {email}")
            created_users[email] = user
        return created_users

    def _seed_files(self, user: User, files: list[tuple[str, bytes]]) -> None:
        from apps.storage.models import File

        for name, content in files:
            if File.objects.filter(owner=user, name=name, deleted_at__isnull=True).exists():
                self.stdout.write(f"    Skipping (exists): {name} for {user.email}")
                continue

            file_obj = io.BytesIO(content)
            FileService.upload(
                owner=user,
                file_obj=file_obj,
                name=name,
                folder=None,
                ip="127.0.0.1",
            )
            self.stdout.write(f"    Uploaded: {name} for {user.email}")

    def _seed_shares(self, demo: User, alice: User, bob: User) -> None:
        from apps.storage.models import File

        # demo shares 'readme.txt' with alice as VIEWER
        readme = File.objects.filter(owner=demo, name="readme.txt").first()
        if readme:
            ShareService.share(
                owner=demo,
                target=readme,
                recipient_email=alice.email,
                permission=PermissionLevel.VIEWER,
                ip="127.0.0.1",
            )
            self.stdout.write(f"  Shared: {readme.name} (demo -> alice, VIEWER)")

        # demo shares 'report.pdf' with bob as EDITOR
        report = File.objects.filter(owner=demo, name="report.pdf").first()
        if report:
            ShareService.share(
                owner=demo,
                target=report,
                recipient_email=bob.email,
                permission=PermissionLevel.EDITOR,
                ip="127.0.0.1",
            )
            self.stdout.write(f"  Shared: {report.name} (demo -> bob, EDITOR)")

        # alice shares 'data.csv' with demo as VIEWER
        data = File.objects.filter(owner=alice, name="data.csv").first()
        if data:
            ShareService.share(
                owner=alice,
                target=data,
                recipient_email=demo.email,
                permission=PermissionLevel.VIEWER,
                ip="127.0.0.1",
            )
            self.stdout.write(f"  Shared: {data.name} (alice -> demo, VIEWER)")

        # demo shares 'logo.png' with bob, then revokes it
        logo = File.objects.filter(owner=demo, name="logo.png").first()
        if logo:
            share = ShareService.share(
                owner=demo,
                target=logo,
                recipient_email=bob.email,
                permission=PermissionLevel.VIEWER,
                ip="127.0.0.1",
            )
            self.stdout.write(f"  Shared: {logo.name} (demo -> bob, VIEWER) - temporary")
            ShareService.revoke(
                owner=demo,
                share_id=share.id,
                target_type="file",
                ip="127.0.0.1",
            )
            self.stdout.write(f"  Revoked: {logo.name} share (demo -> bob)")

    def _seed_versions(self, users: dict[str, User]) -> None:
        from apps.storage.models import File

        for owner_email, filename, version_contents in VERSIONED_FILES:
            owner = users[owner_email]
            file = File.objects.filter(owner=owner, name=filename, deleted_at__isnull=True).first()
            if file is None:
                self.stdout.write(f"  Skipping versions: {filename} not found for {owner_email}")
                continue

            existing_count = file.versions.count()
            expected_count = len(version_contents) + 1  # +1 for initial upload from phase 4
            if existing_count >= expected_count:
                self.stdout.write(f"  Versions already seeded for: {filename}")
                continue

            for content in version_contents:
                FileService.upload(
                    owner=owner,
                    file_obj=io.BytesIO(content),
                    name=filename,
                    folder=None,
                    ip="127.0.0.1",
                )
                self.stdout.write(f"  Uploaded new version of: {filename} for {owner_email}")
