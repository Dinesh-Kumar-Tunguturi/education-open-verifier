from django.core.management.base import BaseCommand

from accounts.models import Role, User


class Command(BaseCommand):
    help = "Create an initial admin user if missing (dev/bootstrap only)."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="admin")
        parser.add_argument("--password", default="admin-change-me-now")
        parser.add_argument("--email", default="admin@example.com")

    def handle(self, *args, **options):
        username = options["username"]
        if User.objects.filter(username=username).exists():
            self.stdout.write(self.style.WARNING(f"User {username} already exists"))
            return
        User.objects.create_superuser(
            username=username,
            email=options["email"],
            password=options["password"],
            role=Role.ADMIN,
        )
        self.stdout.write(self.style.SUCCESS(f"Created admin user {username}"))
