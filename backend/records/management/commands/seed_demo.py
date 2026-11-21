import getpass
import os

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import StaffProfile, StudentProfile, User


class Command(BaseCommand):
    help = "Create sample accounts and catalog records for a local demonstration."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("The demonstration setup requires DJANGO_DEBUG=1.")
        usernames = ("demo_student", "demo_records", "demo_admin")
        if User.objects.filter(username__in=usernames).exists():
            raise CommandError("A demonstration username already exists. Existing accounts were preserved.")
        password = os.getenv("RECORDS_DEMO_PASSWORD") or getpass.getpass("Local demo password: ")
        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc

        student = User.objects.create_user(
            usernames[0], password=password, first_name="Maria", last_name="Reyes",
            email="maria@example.test",
        )
        StudentProfile.objects.create(
            user=student, student_id="DEMO-001", program="BS Information Technology",
            year_level=2, department="College of Computing",
        )
        records = User.objects.create_user(
            usernames[1], password=password, first_name="Alex", last_name="Santos",
            role=User.Role.RECORDS,
        )
        StaffProfile.objects.create(user=records, can_review_queue=True, can_assign=True)
        User.objects.create_user(usernames[2], password=password, role=User.Role.ADMIN)
        call_command("seed_catalog")
        self.stdout.write(self.style.SUCCESS("Created demo_student, demo_records and demo_admin."))
