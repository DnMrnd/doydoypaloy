from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from documents.models import DocumentRequirement, DocumentType, ReleaseMethod


class Command(BaseCommand):
    help = "Add sample document types and release methods without overwriting current settings."

    @transaction.atomic
    def handle(self, *args, **options):
        catalog = {
            "Certificate of Enrollment": "Confirms current enrollment.",
            "Certificate of Grades": "Request a certified record of grades.",
            "Transcript of Records": "Request the official transcript from the records office.",
            "Good Moral Character Certificate": "Request a good moral character certificate.",
            "Certificate of Graduation": "Confirms completion of a degree or program.",
        }
        for name, description in catalog.items():
            document, created = DocumentType.objects.get_or_create(name=name, defaults={
                "description": description,
                "guidelines": "Wait for the release instructions before visiting the Records Office.",
            })
            if created and settings.ATTACHMENT_UPLOADS_ENABLED:
                DocumentRequirement.objects.create(
                    document=document, name="School ID",
                    instructions="Upload a readable copy of your school ID.",
                )
        for name, required in (("In-person collection", False),
                               ("Authorized representative", True), ("Approved delivery", True)):
            ReleaseMethod.objects.get_or_create(name=name, defaults={"identification_required": required})
        self.stdout.write(self.style.SUCCESS("Sample catalog and release methods are available."))
