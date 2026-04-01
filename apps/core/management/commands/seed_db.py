import io

from django.core.management.base import BaseCommand

from apps.accounts.models import User
from apps.sharing.constants import PermissionLevel
from apps.sharing.services import ShareService
from apps.storage.models import Folder
from apps.storage.services import FileService

# ---------------------------------------------------------------------------
# Users (5 minimum, demo@vaultshare.io with password demo1234 required)
# ---------------------------------------------------------------------------
USERS = [
    ("demo@vaultshare.io", "demo1234", "demo"),
    ("alice@vaultshare.io", "alice1234", "alice"),
    ("bob@vaultshare.io", "bob1234", "bob"),
    ("charlie@vaultshare.io", "charlie1234", "charlie"),
    ("diana@vaultshare.io", "diana1234", "diana"),
]

# ---------------------------------------------------------------------------
# Folder hierarchies per user  (parent_key → child_key mapping)
# ---------------------------------------------------------------------------
FOLDER_TREES: dict[str, list[tuple[str, str | None]]] = {
    "demo@vaultshare.io": [
        ("Projects", None),
        ("Q1 2025", "Projects"),
        ("Reports", "Q1 2025"),
        ("Personal", None),
        ("Notes", "Personal"),
    ],
    "alice@vaultshare.io": [
        ("Engineering", None),
        ("Backend", "Engineering"),
        ("Specs", "Backend"),
        ("Archive", None),
    ],
    "bob@vaultshare.io": [
        ("Design", None),
        ("Mockups", "Design"),
        ("Assets", "Design"),
    ],
    "charlie@vaultshare.io": [
        ("Finance", None),
        ("Q1 2025", "Finance"),
        ("Invoices", "Q1 2025"),
        ("Budgets", "Finance"),
    ],
    "diana@vaultshare.io": [
        ("Marketing", None),
        ("Campaigns", "Marketing"),
        ("Spring 2025", "Campaigns"),
        ("Analytics", "Marketing"),
    ],
}

# ---------------------------------------------------------------------------
# Lorem-ipsum helper for realistic file content
# ---------------------------------------------------------------------------
LOREM = (
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod "
    "tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim "
    "veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea "
    "commodo consequat. Duis aute irure dolor in reprehenderit in voluptate "
    "velit esse cillum dolore eu fugiat nulla pariatur. Excepteur sint "
    "occaecat cupidatat non proident, sunt in culpa qui officia deserunt "
    "mollit anim id est laborum."
)


def _lorem_bytes(repeat: int = 1) -> bytes:
    # Scale up the content to reach KB ranges faster
    # 1 LOREM is ~450 chars. 10 LOREM is ~4.5 KB.
    return (LOREM * repeat).encode()


# ---------------------------------------------------------------------------
# Files: (owner_email, folder_name | None, filename, content)
# ---------------------------------------------------------------------------
_CSV_ROWS_50 = b"".join(
    f"{i},metric_{i},{i * 100}\n".encode() for i in range(1, 51)
)
_TRAFFIC_CSV = b"".join(
    f"2025-01-{d:02d},{1000 + d * 50},{20 + d}\n".encode()
    for d in range(1, 32)
)

SEED_FILES: list[tuple[str, str | None, str, bytes]] = [
    # demo - root
    ("demo@vaultshare.io", None, "welcome.txt",
     _lorem_bytes(5)),
    # demo - Reports folder
    ("demo@vaultshare.io", "Reports", "q1-summary.pdf",
     b"%PDF-1.4 " + _lorem_bytes(15)),
    ("demo@vaultshare.io", "Reports", "q1-data.csv",
     b"id,metric,value\n" + _CSV_ROWS_50),
    ("demo@vaultshare.io", "Reports", "chart.png",
     b"\x89PNG\r\n\x1a\n" + _lorem_bytes(10)),
    # demo - Notes folder
    ("demo@vaultshare.io", "Notes", "meeting-notes.txt",
     _lorem_bytes(8)),
    ("demo@vaultshare.io", "Notes", "ideas.md",
     b"# Ideas\n\n" + _lorem_bytes(6)),
    ("demo@vaultshare.io", "Reports", "inherited-file.txt",
     b"This file is only accessible to others via folder sharing.\n" + _lorem_bytes(10)),
    # alice - Specs folder
    ("alice@vaultshare.io", "Specs", "api-spec.yaml",
     b"openapi: 3.0.0\n" + _lorem_bytes(10)),
    ("alice@vaultshare.io", "Specs", "schema.json",
     b'{"type": "object", "properties": {}}\n'
     + _lorem_bytes(5)),
    # alice - Archive
    ("alice@vaultshare.io", "Archive", "old-readme.txt",
     _lorem_bytes(5)),
    ("alice@vaultshare.io", None, "todo.txt",
     _lorem_bytes(5)),
    # bob - Mockups
    ("bob@vaultshare.io", "Mockups", "homepage-v1.png",
     b"\x89PNG\r\n\x1a\n" + _lorem_bytes(15)),
    ("bob@vaultshare.io", "Mockups", "homepage-v2.png",
     b"\x89PNG\r\n\x1a\n" + _lorem_bytes(20)),
    # bob - Assets
    ("bob@vaultshare.io", "Assets", "logo.svg",
     b"<svg></svg>" + _lorem_bytes(5)),
    ("bob@vaultshare.io", "Assets", "brand-guide.pdf",
     b"%PDF-1.4 " + _lorem_bytes(15)),
    ("bob@vaultshare.io", None, "notes.txt",
     _lorem_bytes(3)),
    # charlie - Invoices
    ("charlie@vaultshare.io", "Invoices", "inv-001.pdf",
     b"%PDF-1.4 " + _lorem_bytes(8)),
    ("charlie@vaultshare.io", "Invoices", "inv-002.pdf",
     b"%PDF-1.4 " + _lorem_bytes(10)),
    ("charlie@vaultshare.io", "Invoices", "inv-003.csv",
     b"date,amount,desc\n"
     b"2025-01-15,5000,Consulting\n"
     b"2025-02-01,3200,Hosting\n"
     + _lorem_bytes(2)),
    # charlie - Budgets
    ("charlie@vaultshare.io", "Budgets", "q1-budget.csv",
     b"category,planned,actual\n"
     b"Eng,50000,48000\nMkt,30000,31000\n"
     + _lorem_bytes(5)),
    ("charlie@vaultshare.io", None, "readme.txt",
     _lorem_bytes(5)),
    # diana - Spring 2025
    ("diana@vaultshare.io", "Spring 2025", "campaign-brief.pdf",
     b"%PDF-1.4 " + _lorem_bytes(12)),
    ("diana@vaultshare.io", "Spring 2025", "assets-list.csv",
     b"asset,status\nbanner,done\nvideo,pending\nsocial,done\n"
     + _lorem_bytes(2)),
    # diana - Analytics
    ("diana@vaultshare.io", "Analytics", "traffic-report.csv",
     b"date,visits,conversions\n" + _TRAFFIC_CSV),
    ("diana@vaultshare.io", "Analytics", "dashboard.json",
     b'{"widgets": ["traffic", "funnel", "cohort"]}\n'
     + _lorem_bytes(5)),
    ("diana@vaultshare.io", None, "onboarding.md",
     b"# Onboarding\n\n" + _lorem_bytes(8)),
]

# ---------------------------------------------------------------------------
# Versioned files  (owner_email, folder_name | None, filename, [extra version contents])
# At least 3 files must end up with multiple versions.
# ---------------------------------------------------------------------------
VERSIONED_FILES: list[tuple[str, str | None, str, list[bytes]]] = [
    (
        "demo@vaultshare.io", "Reports", "q1-summary.pdf",
        [
            b"%PDF-1.4 v2 - updated executive summary "
            + _lorem_bytes(5),
            b"%PDF-1.4 v3 - final approved version "
            + _lorem_bytes(5),
        ],
    ),
    (
        "demo@vaultshare.io", "Notes", "meeting-notes.txt",
        [
            _lorem_bytes(5),  # v2 with more content
        ],
    ),
    (
        "alice@vaultshare.io", "Specs", "api-spec.yaml",
        [
            b"openapi: 3.0.0\n# v2 - added /users endpoint\n"
            + _lorem_bytes(5),
            b"openapi: 3.0.0\n# v3 - added /files endpoint\n"
            + _lorem_bytes(6),
        ],
    ),
    (
        "bob@vaultshare.io", "Mockups", "homepage-v2.png",
        [
            b"\x89PNG\r\n\x1a\n v2 - revised layout "
            + _lorem_bytes(6),
        ],
    ),
    (
        "charlie@vaultshare.io", "Budgets", "q1-budget.csv",
        [
            b"category,planned,actual\n"
            b"Eng,50000,49500\nMkt,30000,30500\nOps,20000,19800\n"
            + _lorem_bytes(2),
        ],
    ),
]

# ---------------------------------------------------------------------------
# Shares: (owner_email, folder_name | None, filename, recipient_email, permission)
# ---------------------------------------------------------------------------
SEED_SHARES: list[tuple[str, str | None, str, str, PermissionLevel]] = [
    # demo shares reports with alice (VIEWER) and bob (EDITOR)
    ("demo@vaultshare.io", "Reports", "q1-summary.pdf", "alice@vaultshare.io", PermissionLevel.VIEWER),
    ("demo@vaultshare.io", "Reports", "q1-summary.pdf", "bob@vaultshare.io", PermissionLevel.EDITOR),
    ("demo@vaultshare.io", "Reports", "q1-data.csv", "charlie@vaultshare.io", PermissionLevel.VIEWER),
    ("demo@vaultshare.io", "Notes", "meeting-notes.txt", "diana@vaultshare.io", PermissionLevel.VIEWER),
    ("demo@vaultshare.io", None, "welcome.txt", "alice@vaultshare.io", PermissionLevel.VIEWER),
    # alice shares specs with demo and charlie
    ("alice@vaultshare.io", "Specs", "api-spec.yaml", "demo@vaultshare.io", PermissionLevel.EDITOR),
    ("alice@vaultshare.io", "Specs", "schema.json", "demo@vaultshare.io", PermissionLevel.VIEWER),
    ("alice@vaultshare.io", "Specs", "api-spec.yaml", "charlie@vaultshare.io", PermissionLevel.VIEWER),
    # bob shares design work
    ("bob@vaultshare.io", "Mockups", "homepage-v2.png", "demo@vaultshare.io", PermissionLevel.VIEWER),
    ("bob@vaultshare.io", "Assets", "brand-guide.pdf", "diana@vaultshare.io", PermissionLevel.EDITOR),
    ("bob@vaultshare.io", "Assets", "logo.svg", "alice@vaultshare.io", PermissionLevel.VIEWER),
    # charlie shares finance docs
    ("charlie@vaultshare.io", "Invoices", "inv-001.pdf", "demo@vaultshare.io", PermissionLevel.VIEWER),
    ("charlie@vaultshare.io", "Budgets", "q1-budget.csv", "alice@vaultshare.io", PermissionLevel.VIEWER),
    ("charlie@vaultshare.io", "Invoices", "inv-002.pdf", "diana@vaultshare.io", PermissionLevel.VIEWER),
    # diana shares marketing content
    ("diana@vaultshare.io", "Spring 2025", "campaign-brief.pdf", "demo@vaultshare.io", PermissionLevel.EDITOR),
    ("diana@vaultshare.io", "Analytics", "traffic-report.csv", "charlie@vaultshare.io", PermissionLevel.VIEWER),
    ("diana@vaultshare.io", "Analytics", "dashboard.json", "bob@vaultshare.io", PermissionLevel.VIEWER),
    ("diana@vaultshare.io", None, "onboarding.md", "alice@vaultshare.io", PermissionLevel.EDITOR),
]

# ---------------------------------------------------------------------------
# Folder Shares: (owner_email, folder_name, recipient_email, permission)
# ---------------------------------------------------------------------------

SEED_FOLDER_SHARES: list[tuple[str, str, str, PermissionLevel]] = [
    ("demo@vaultshare.io", "Projects", "alice@vaultshare.io", PermissionLevel.EDITOR),
    ("demo@vaultshare.io", "Personal", "bob@vaultshare.io", PermissionLevel.VIEWER),
    ("alice@vaultshare.io", "Engineering", "charlie@vaultshare.io", PermissionLevel.VIEWER),
    ("bob@vaultshare.io", "Design", "diana@vaultshare.io", PermissionLevel.EDITOR),
    ("charlie@vaultshare.io", "Finance", "demo@vaultshare.io", PermissionLevel.VIEWER),
    ("diana@vaultshare.io", "Marketing", "alice@vaultshare.io", PermissionLevel.VIEWER),
]

# ---------------------------------------------------------------------------
# Revokes: (owner_email, folder_name | None, filename, recipient_email)
# Creates a share then immediately revokes it — generates 2 audit entries each.
# ---------------------------------------------------------------------------
SEED_REVOKES: list[tuple[str, str | None, str, str]] = [
    ("demo@vaultshare.io", "Reports", "chart.png", "bob@vaultshare.io"),
    ("alice@vaultshare.io", "Archive", "old-readme.txt", "diana@vaultshare.io"),
    ("bob@vaultshare.io", "Mockups", "homepage-v1.png", "charlie@vaultshare.io"),
    ("charlie@vaultshare.io", "Invoices", "inv-003.csv", "alice@vaultshare.io"),
    ("diana@vaultshare.io", "Spring 2025", "assets-list.csv", "bob@vaultshare.io"),
]

# ---------------------------------------------------------------------------
# Downloads: (actor_email, owner_email, folder_name | None, filename)
# Each generates a DOWNLOAD audit entry.
# ---------------------------------------------------------------------------
SEED_DOWNLOADS: list[tuple[str, str, str | None, str]] = [
    # demo downloads
    ("demo@vaultshare.io", "demo@vaultshare.io", "Reports", "q1-summary.pdf"),
    ("demo@vaultshare.io", "demo@vaultshare.io", "Reports", "q1-data.csv"),
    ("demo@vaultshare.io", "demo@vaultshare.io", "Notes", "meeting-notes.txt"),
    ("demo@vaultshare.io", "demo@vaultshare.io", None, "welcome.txt"),
    ("demo@vaultshare.io", "alice@vaultshare.io", "Specs", "api-spec.yaml"),
    ("demo@vaultshare.io", "alice@vaultshare.io", "Specs", "schema.json"),
    ("demo@vaultshare.io", "charlie@vaultshare.io", "Invoices", "inv-001.pdf"),
    ("demo@vaultshare.io", "charlie@vaultshare.io", "Budgets", "q1-budget.csv"),
    ("demo@vaultshare.io", "diana@vaultshare.io", "Spring 2025", "campaign-brief.pdf"),
    ("demo@vaultshare.io", "bob@vaultshare.io", "Mockups", "homepage-v2.png"),
    ("demo@vaultshare.io", "charlie@vaultshare.io", "Invoices", "inv-001.pdf"), # repeat
    ("demo@vaultshare.io", "alice@vaultshare.io", "Specs", "api-spec.yaml"), # repeat
    # alice downloads
    ("alice@vaultshare.io", "alice@vaultshare.io", "Specs", "api-spec.yaml"),
    ("alice@vaultshare.io", "alice@vaultshare.io", "Specs", "schema.json"),
    ("alice@vaultshare.io", "alice@vaultshare.io", "Archive", "old-readme.txt"),
    ("alice@vaultshare.io", "alice@vaultshare.io", None, "todo.txt"),
    ("alice@vaultshare.io", "demo@vaultshare.io", "Reports", "q1-summary.pdf"),
    ("alice@vaultshare.io", "demo@vaultshare.io", "Reports", "q1-data.csv"),
    ("alice@vaultshare.io", "demo@vaultshare.io", None, "welcome.txt"),
    ("alice@vaultshare.io", "bob@vaultshare.io", "Assets", "logo.svg"),
    ("alice@vaultshare.io", "charlie@vaultshare.io", "Budgets", "q1-budget.csv"),
    ("alice@vaultshare.io", "diana@vaultshare.io", None, "onboarding.md"),
    ("alice@vaultshare.io", "demo@vaultshare.io", "Reports", "chart.png"),
    ("alice@vaultshare.io", "bob@vaultshare.io", "Assets", "brand-guide.pdf"),
    # Test inheritance
    ("alice@vaultshare.io", "demo@vaultshare.io", "Reports", "inherited-file.txt"),
    # bob downloads
    ("bob@vaultshare.io", "bob@vaultshare.io", "Mockups", "homepage-v1.png"),
    ("bob@vaultshare.io", "bob@vaultshare.io", "Mockups", "homepage-v2.png"),
    ("bob@vaultshare.io", "bob@vaultshare.io", "Assets", "brand-guide.pdf"),
    ("bob@vaultshare.io", "bob@vaultshare.io", "Assets", "logo.svg"),
    ("bob@vaultshare.io", "bob@vaultshare.io", None, "notes.txt"),
    ("bob@vaultshare.io", "demo@vaultshare.io", "Reports", "q1-summary.pdf"),
    ("bob@vaultshare.io", "demo@vaultshare.io", "Notes", "ideas.md"),
    ("bob@vaultshare.io", "diana@vaultshare.io", "Analytics", "dashboard.json"),
    ("bob@vaultshare.io", "diana@vaultshare.io", "Analytics", "traffic-report.csv"),
    ("bob@vaultshare.io", "alice@vaultshare.io", "Specs", "api-spec.yaml"),
    ("bob@vaultshare.io", "charlie@vaultshare.io", "Invoices", "inv-002.pdf"),
    ("bob@vaultshare.io", "demo@vaultshare.io", "Reports", "chart.png"),
    # charlie downloads
    ("charlie@vaultshare.io", "charlie@vaultshare.io", "Invoices", "inv-001.pdf"),
    ("charlie@vaultshare.io", "charlie@vaultshare.io", "Invoices", "inv-002.pdf"),
    ("charlie@vaultshare.io", "charlie@vaultshare.io", "Budgets", "q1-budget.csv"),
    ("charlie@vaultshare.io", "charlie@vaultshare.io", None, "readme.txt"),
    ("charlie@vaultshare.io", "demo@vaultshare.io", "Reports", "q1-data.csv"),
    ("charlie@vaultshare.io", "demo@vaultshare.io", "Reports", "q1-summary.pdf"),
    ("charlie@vaultshare.io", "alice@vaultshare.io", "Specs", "api-spec.yaml"),
    ("charlie@vaultshare.io", "diana@vaultshare.io", "Analytics", "traffic-report.csv"),
    ("charlie@vaultshare.io", "bob@vaultshare.io", "Mockups", "homepage-v2.png"),
    ("charlie@vaultshare.io", "alice@vaultshare.io", "Specs", "schema.json"),
    ("charlie@vaultshare.io", "demo@vaultshare.io", "Reports", "chart.png"),
    ("charlie@vaultshare.io", "bob@vaultshare.io", "Assets", "logo.svg"),
    # diana downloads
    ("diana@vaultshare.io", "diana@vaultshare.io", "Spring 2025", "campaign-brief.pdf"),
    ("diana@vaultshare.io", "diana@vaultshare.io", "Spring 2025", "assets-list.csv"),
    ("diana@vaultshare.io", "diana@vaultshare.io", "Analytics", "traffic-report.csv"),
    ("diana@vaultshare.io", "diana@vaultshare.io", "Analytics", "dashboard.json"),
    ("diana@vaultshare.io", "diana@vaultshare.io", None, "onboarding.md"),
    ("diana@vaultshare.io", "demo@vaultshare.io", "Notes", "meeting-notes.txt"),
    ("diana@vaultshare.io", "demo@vaultshare.io", "Notes", "ideas.md"),
    ("diana@vaultshare.io", "bob@vaultshare.io", "Assets", "brand-guide.pdf"),
    ("diana@vaultshare.io", "bob@vaultshare.io", "Mockups", "homepage-v1.png"),
    ("diana@vaultshare.io", "alice@vaultshare.io", "Archive", "old-readme.txt"),
    ("diana@vaultshare.io", "charlie@vaultshare.io", "Invoices", "inv-002.pdf"),
    ("diana@vaultshare.io", "demo@vaultshare.io", "Reports", "q1-summary.pdf"),
]


class Command(BaseCommand):
    help = "Seed the database with realistic demo data"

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
        folders = self._seed_folders(users)
        self._seed_files(users, folders)
        self._seed_versions(users, folders)
        self._seed_shares(users, folders)
        self._seed_folder_shares(users, folders)
        self._seed_revokes(users, folders)
        self._seed_downloads(users, folders)

        # Print audit entry counts per user
        from apps.audit.models import AuditLog

        self.stdout.write("\n  Audit log counts per user:")
        for email in [u[0] for u in USERS]:
            user = users[email]
            count = AuditLog.objects.filter(actor=user).count()
            self.stdout.write(f"    {email}: {count} entries")

        self.stdout.write(self.style.SUCCESS("\nSeed complete."))

    # ------------------------------------------------------------------
    # Reset
    # ------------------------------------------------------------------
    def _reset(self) -> None:
        from apps.sharing.models import FileShare, FolderShare
        from apps.storage.models import File, FileVersion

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

    # ------------------------------------------------------------------
    # Users
    # ------------------------------------------------------------------
    def _ensure_users(self) -> dict[str, User]:
        created_users: dict[str, User] = {}
        for email, password, username in USERS:
            user, created = User.objects.get_or_create(
                email=email,
                defaults={"username": username},
            )
            if created:
                user.set_password(password)
                user.save()
                self.stdout.write(f"  Created user: {email}")
            else:
                self.stdout.write(f"  User exists: {email}")
            created_users[email] = user
        return created_users

    # ------------------------------------------------------------------
    # Folders
    # ------------------------------------------------------------------
    def _seed_folders(
        self, users: dict[str, User]
    ) -> dict[str, dict[str, Folder]]:
        """Returns {email: {folder_name: Folder}} mapping."""
        all_folders: dict[str, dict[str, Folder]] = {}

        for email, tree in FOLDER_TREES.items():
            user = users[email]
            user_folders: dict[str, Folder] = {}

            for folder_name, parent_name in tree:
                parent = user_folders.get(parent_name) if parent_name else None
                folder, created = Folder.objects.get_or_create(
                    name=folder_name,
                    owner=user,
                    parent=parent,
                    defaults={"deleted_at": None},
                )
                user_folders[folder_name] = folder
                if created:
                    self.stdout.write(f"  Created folder: {email}/{folder_name}")

            all_folders[email] = user_folders

        return all_folders

    # ------------------------------------------------------------------
    # Files
    # ------------------------------------------------------------------
    def _seed_files(
        self,
        users: dict[str, User],
        folders: dict[str, dict[str, Folder]],
    ) -> None:
        from apps.storage.models import File

        for owner_email, folder_name, filename, content in SEED_FILES:
            user = users[owner_email]
            folder = folders.get(owner_email, {}).get(folder_name) if folder_name else None

            if File.objects.filter(
                owner=user, name=filename, folder=folder, deleted_at__isnull=True
            ).exists():
                self.stdout.write(f"    Skipping (exists): {filename} for {owner_email}")
                continue

            FileService.upload(
                owner=user,
                file_obj=io.BytesIO(content),
                name=filename,
                folder=folder,
                ip="127.0.0.1",
            )
            self.stdout.write(f"    Uploaded: {filename} -> {owner_email}/{folder_name or 'root'}")

    # ------------------------------------------------------------------
    # Versions
    # ------------------------------------------------------------------
    def _seed_versions(
        self,
        users: dict[str, User],
        folders: dict[str, dict[str, Folder]],
    ) -> None:
        from apps.storage.models import File

        for owner_email, folder_name, filename, version_contents in VERSIONED_FILES:
            owner = users[owner_email]
            folder = folders.get(owner_email, {}).get(folder_name) if folder_name else None

            file = File.objects.filter(
                owner=owner, name=filename, folder=folder, deleted_at__isnull=True
            ).first()
            if file is None:
                self.stdout.write(f"  Skipping versions: {filename} not found for {owner_email}")
                continue

            existing_count = file.versions.count()
            expected_count = len(version_contents) + 1
            if existing_count >= expected_count:
                self.stdout.write(f"  Versions already seeded for: {filename}")
                continue

            for content in version_contents:
                FileService.upload(
                    owner=owner,
                    file_obj=io.BytesIO(content),
                    name=filename,
                    folder=folder,
                    ip="127.0.0.1",
                )
                self.stdout.write(f"    Version uploaded: {filename} for {owner_email}")

    # ------------------------------------------------------------------
    # Shares
    # ------------------------------------------------------------------
    def _seed_shares(
        self,
        users: dict[str, User],
        folders: dict[str, dict[str, Folder]],
    ) -> None:
        from apps.sharing.models import FileShare
        from apps.storage.models import File

        for owner_email, folder_name, filename, recipient_email, permission in SEED_SHARES:
            owner = users[owner_email]
            folder = folders.get(owner_email, {}).get(folder_name) if folder_name else None

            file = File.objects.filter(
                owner=owner, name=filename, folder=folder, deleted_at__isnull=True
            ).first()
            if file is None:
                self.stdout.write(
                    f"  Share skip (file not found): {filename} for {owner_email}"
                )
                continue

            # Skip if already shared with this recipient
            if FileShare.objects.filter(
                file=file,
                shared_with=users[recipient_email],
                revoked_at__isnull=True,
            ).exists():
                self.stdout.write(
                    f"  Share exists: {filename} -> {recipient_email}"
                )
                continue

            ShareService.share(
                owner=owner,
                target=file,
                recipient_email=recipient_email,
                permission=permission,
                ip="127.0.0.1",
            )
            self.stdout.write(
                f"  Shared: {filename} ({owner_email} -> {recipient_email}, {permission})"
            )

    # ------------------------------------------------------------------
    # Folder Shares
    # ------------------------------------------------------------------
    def _seed_folder_shares(
        self,
        users: dict[str, User],
        folders: dict[str, dict[str, Folder]],
    ) -> None:
        from apps.sharing.models import FolderShare

        for owner_email, folder_name, recipient_email, permission in SEED_FOLDER_SHARES:
            owner = users[owner_email]
            recipient = users[recipient_email]
            folder = folders.get(owner_email, {}).get(folder_name)

            if folder is None:
                self.stdout.write(
                    f"  Folder share skip (folder not found): {folder_name} for {owner_email}"
                )
                continue

            if FolderShare.objects.filter(
                folder=folder,
                shared_with=recipient,
                revoked_at__isnull=True,
            ).exists():
                self.stdout.write(
                    f"  Folder share exists: {folder_name} -> {recipient_email}"
                )
                continue

            ShareService.share(
                owner=owner,
                target=folder,
                recipient_email=recipient_email,
                permission=permission,
                ip="127.0.0.1",
            )
            self.stdout.write(
                f"  Folder Shared: {folder_name} ({owner_email} -> {recipient_email}, {permission})"
            )

    # ------------------------------------------------------------------
    # Revokes (share then immediately revoke — 2 audit entries each)
    # ------------------------------------------------------------------
    def _seed_revokes(
        self,
        users: dict[str, User],
        folders: dict[str, dict[str, Folder]],
    ) -> None:
        from apps.storage.models import File

        for owner_email, folder_name, filename, recipient_email in SEED_REVOKES:
            owner = users[owner_email]
            folder = folders.get(owner_email, {}).get(folder_name) if folder_name else None

            file = File.objects.filter(
                owner=owner, name=filename, folder=folder, deleted_at__isnull=True
            ).first()
            if file is None:
                continue

            try:
                share = ShareService.share(
                    owner=owner,
                    target=file,
                    recipient_email=recipient_email,
                    permission=PermissionLevel.VIEWER,
                    ip="127.0.0.1",
                )
                ShareService.revoke(
                    owner=owner,
                    share_id=share.id,
                    target_type="file",
                    ip="127.0.0.1",
                )
                self.stdout.write(
                    f"  Shared & revoked: {filename} ({owner_email} -> {recipient_email})"
                )
            except Exception as e:
                self.stdout.write(f"  Revoke skipped ({filename}): {e}")

    # ------------------------------------------------------------------
    # Downloads (generates DOWNLOAD audit entries)
    # ------------------------------------------------------------------
    def _seed_downloads(
        self,
        users: dict[str, User],
        folders: dict[str, dict[str, Folder]],
    ) -> None:
        from apps.storage.models import File

        for actor_email, owner_email, folder_name, filename in SEED_DOWNLOADS:
            actor = users[actor_email]
            owner = users[owner_email]
            folder = folders.get(owner_email, {}).get(folder_name) if folder_name else None

            file = File.objects.filter(
                owner=owner, name=filename, folder=folder, deleted_at__isnull=True
            ).first()
            if file is None:
                self.stdout.write(f"  Download skip: {filename} not found")
                continue

            try:
                FileService.download(
                    user=actor,
                    file_id=file.id,
                    ip="127.0.0.1",
                )
                self.stdout.write(f"    Download: {actor_email} -> {filename}")
            except Exception as e:
                self.stdout.write(f"    Download skip ({filename}): {e}")
