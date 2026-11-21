from uuid import uuid4

from django.conf import settings
from django.db import models

from accounts.models import StudentProfile
from documents.models import DocumentType, ReleaseMethod


class Status(models.TextChoices):
    SUBMITTED = "submitted", "Submitted"
    VERIFICATION = "under_verification", "Under Verification"
    PROCESSING = "for_processing", "For Processing"
    READY = "ready_for_release", "Ready for Release"
    RELEASED = "released", "Released"
    REJECTED = "rejected", "Rejected"


class DocumentRequest(models.Model):
    student = models.ForeignKey(StudentProfile, on_delete=models.PROTECT, related_name="requests")
    document = models.ForeignKey(DocumentType, on_delete=models.PROTECT)
    request_number = models.CharField(max_length=32, unique=True, null=True, editable=False)
    copies = models.PositiveSmallIntegerField()
    purpose = models.CharField(max_length=500)
    remarks = models.TextField(blank=True)
    status = models.CharField(max_length=24, choices=Status, default=Status.SUBMITTED, db_index=True)
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
                                 blank=True, related_name="assigned_requests")
    release_instructions = models.TextField(blank=True)
    requirements = models.JSONField(default=list)
    idempotency_key = models.UUIDField()
    submission_fingerprint = models.CharField(max_length=64)
    corrected_from = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True,
                                       related_name="corrections")
    submitted_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    processing_at = models.DateTimeField(null=True, blank=True)
    ready_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-submitted_at", "-pk")
        constraints = [
            models.UniqueConstraint(fields=("student", "idempotency_key"), name="request_idempotency"),
            models.CheckConstraint(condition=models.Q(copies__gte=1), name="request_positive_copies"),
            models.CheckConstraint(condition=models.Q(status__in=Status.values), name="request_valid_status"),
        ]
        indexes = [models.Index(fields=("assignee", "status")), models.Index(fields=("student", "-submitted_at"))]

    def __str__(self):
        return self.request_number or str(self.pk)


def attachment_path(instance, filename):
    return f"requests/{instance.request_id}/{uuid4().hex}"


class RequestAttachment(models.Model):
    request = models.ForeignKey(DocumentRequest, on_delete=models.CASCADE, related_name="attachments")
    requirement_id_snapshot = models.PositiveBigIntegerField(null=True, blank=True)
    file = models.FileField(upload_to=attachment_path)
    filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=40)
    size = models.PositiveIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("pk",)


class RequestAssignment(models.Model):
    request = models.ForeignKey(DocumentRequest, on_delete=models.CASCADE, related_name="assignments")
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")


class RequestStatusHistory(models.Model):
    request = models.ForeignKey(DocumentRequest, on_delete=models.CASCADE, related_name="history")
    previous = models.CharField(max_length=24, choices=Status, blank=True)
    current = models.CharField(max_length=24, choices=Status)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "pk")


class RequestVerification(models.Model):
    request = models.OneToOneField(DocumentRequest, on_delete=models.PROTECT, related_name="verification")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    accepted = models.BooleanField()
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ProcessingNote(models.Model):
    request = models.ForeignKey(DocumentRequest, on_delete=models.CASCADE, related_name="notes")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")


class ReleaseTransaction(models.Model):
    request = models.OneToOneField(DocumentRequest, on_delete=models.PROTECT, related_name="release")
    recipient = models.CharField(max_length=150)
    recipient_identification = models.CharField(max_length=150, blank=True)
    method = models.ForeignKey(ReleaseMethod, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    remarks = models.TextField(blank=True)
    released_at = models.DateTimeField(auto_now_add=True, db_index=True)


class Notification(models.Model):
    student = models.ForeignKey(StudentProfile, on_delete=models.PROTECT, related_name="notifications")
    request = models.ForeignKey(DocumentRequest, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=120)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        indexes = [models.Index(fields=("student", "read_at"))]
