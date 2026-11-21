import hashlib
import json
from contextlib import contextmanager

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from accounts.models import AuditLog, StudentProfile, User
from documents.models import DocumentType, ReleaseMethod
from .models import (DocumentRequest, Notification, ProcessingNote, ReleaseTransaction,
                     RequestAssignment, RequestAttachment, RequestStatusHistory,
                     RequestVerification, Status)
from .policies import require_staff, staff_flag, visible_requests
from .uploads import inspect_upload


class Conflict(APIException):
    status_code = 409
    default_detail = "The request has changed. Refresh and try again."


def audit(actor, action, target):
    AuditLog.objects.create(actor=actor, action=action, target=str(target))


def history(request, actor, previous="", remarks=""):
    RequestStatusHistory.objects.create(
        request=request, actor=actor, previous=previous, current=request.status, remarks=remarks,
    )
    title = "Requirements incomplete" if request.status == Status.REJECTED else request.get_status_display()
    message = f"{request.request_number} is {request.get_status_display().lower()}."
    if remarks:
        message = f"{message} {remarks}"
    Notification.objects.create(student=request.student, request=request, title=title, message=message)


def validate_attachments(requirements, supplied_ids, existing_ids=()):
    allowed = {item["id"] for item in requirements}
    required = {item["id"] for item in requirements if item["attachment_required"]}
    if set(supplied_ids) - allowed - {None}:
        raise ValidationError({"requirement_ids": "Select requirements from this request."})
    if required - set(supplied_ids) - set(existing_ids):
        raise ValidationError({"files": "Attach a file for each required item."})


@contextmanager
def attachment_transaction():
    saved = []
    try:
        with transaction.atomic():
            yield saved
    except Exception:
        for storage, name in saved:
            storage.delete(name)
        raise


def save_files(request, files, requirement_ids, checked, saved):
    attachments = []
    for file, requirement_id, (mime, _) in zip(files, requirement_ids, checked, strict=True):
        attachment = RequestAttachment(request=request, filename=file.name, size=file.size,
                                       content_type=mime, requirement_id_snapshot=requirement_id)
        attachment.file.save(file.name, file, save=False)
        saved.append((attachment.file.storage, attachment.file.name))
        attachment.save()
        attachments.append(attachment)
    return attachments


def submit(user, *, document, copies, purpose, remarks="", idempotency_key, files=(),
           requirement_ids=None, corrected_from=None):
    if not user.student:
        raise PermissionDenied("Student access is required.")
    if len(files) > settings.UPLOAD_MAX_FILES:
        raise ValidationError({"files": "Attach a maximum of five files."})
    ids = [None] * len(files) if requirement_ids is None else requirement_ids
    if len(ids) != len(files):
        raise ValidationError({"requirement_ids": "Provide one requirement entry per attachment."})
    checked = [inspect_upload(file) for file in files]
    fingerprint = hashlib.sha256(json.dumps([
        document, copies, purpose, remarks, corrected_from,
        [(file.name, requirement_id, check[1]) for file, requirement_id, check in
         zip(files, ids, checked, strict=True)],
    ], ensure_ascii=False).encode()).hexdigest()

    with attachment_transaction() as saved:
        student = get_object_or_404(StudentProfile.objects.select_for_update(), user=user)
        previous = student.requests.filter(idempotency_key=idempotency_key).first()
        if previous:
            if previous.submission_fingerprint != fingerprint:
                raise Conflict("This submission key has already been used for different data.")
            return previous, False
        catalog = get_object_or_404(DocumentType.objects.select_for_update(), pk=document, active=True)
        if not 1 <= copies <= catalog.max_copies:
            raise ValidationError({"copies": f"Enter between 1 and {catalog.max_copies} copies."})
        requirements = list(catalog.requirements.values("id", "name", "instructions", "attachment_required"))
        validate_attachments(requirements, ids)
        if corrected_from is not None:
            get_object_or_404(student.requests, pk=corrected_from, status=Status.REJECTED, document=catalog)
        request = DocumentRequest.objects.create(
            student=student, document=catalog, copies=copies, purpose=purpose, remarks=remarks,
            requirements=requirements, idempotency_key=idempotency_key,
            submission_fingerprint=fingerprint, corrected_from_id=corrected_from,
        )
        request.request_number = f"SDR-{timezone.localtime(request.submitted_at).year}-{request.pk:06d}"
        request.save(update_fields=("request_number",))
        save_files(request, files, ids, checked, saved)
        history(request, user)
        return request, True


def locked_request(user, pk):
    return get_object_or_404(visible_requests(user).select_for_update(of=("self",)), pk=pk)


def editable_request(user, pk):
    if not user.student:
        raise PermissionDenied("Student access is required.")
    request = locked_request(user, pk)
    if request.status != Status.SUBMITTED:
        raise Conflict("Changes are allowed until verification starts.")
    return request


@transaction.atomic
def edit_submission(user, pk, changes):
    request = editable_request(user, pk)
    if "copies" in changes and changes["copies"] > request.document.max_copies:
        raise ValidationError({"copies": f"Maximum is {request.document.max_copies} copies."})
    for key, value in changes.items():
        setattr(request, key, value)
    request.save(update_fields=(*changes, "updated_at"))
    audit(user, "submission_updated", request)
    return request


def add_attachment(user, pk, file, requirement_id=None):
    checked = inspect_upload(file)
    with attachment_transaction() as saved:
        request = editable_request(user, pk)
        if request.attachments.count() >= settings.UPLOAD_MAX_FILES:
            raise ValidationError({"files": "Attach a maximum of five files."})
        validate_attachments(
            request.requirements, [requirement_id],
            request.attachments.values_list("requirement_id_snapshot", flat=True),
        )
        return save_files(request, [file], [requirement_id], [checked], saved)[0]


@transaction.atomic
def delete_attachment(user, pk):
    attachment = get_object_or_404(RequestAttachment, pk=pk, request__in=visible_requests(user))
    request = editable_request(user, attachment.request_id)
    attachment = get_object_or_404(request.attachments, pk=pk)
    validate_attachments(request.requirements, [],
                         request.attachments.exclude(pk=pk).values_list("requirement_id_snapshot", flat=True))
    storage, name = attachment.file.storage, attachment.file.name
    attachment.delete()
    transaction.on_commit(lambda: storage.delete(name), robust=True)


TRANSITIONS = {
    "verify": (Status.SUBMITTED, Status.VERIFICATION),
    "process": (Status.VERIFICATION, Status.PROCESSING),
    "reject": (Status.VERIFICATION, Status.REJECTED),
    "ready-for-release": (Status.PROCESSING, Status.READY),
    "release": (Status.READY, Status.RELEASED),
}


@transaction.atomic
def assign(user, pk, assignee):
    if not staff_flag(user, "can_assign"):
        raise PermissionDenied("Assignment permission is required.")
    request = locked_request(user, pk)
    if request.status in (Status.RELEASED, Status.REJECTED):
        raise Conflict("Closed requests cannot be reassigned.")
    staff = get_object_or_404(User, pk=assignee, is_active=True, role=User.Role.RECORDS)
    if request.assignee_id != staff.pk:
        request.assignee = staff
        request.save(update_fields=("assignee", "updated_at"))
        RequestAssignment.objects.create(request=request, assignee=staff, actor=user)
        audit(user, "request_assigned", request)
    return request


@transaction.atomic
def add_note(user, pk, text):
    require_staff(user)
    request = locked_request(user, pk)
    note = ProcessingNote.objects.create(request=request, actor=user, text=text)
    audit(user, "processing_note_added", request)
    return note


@transaction.atomic
def transition(user, pk, action, *, remarks="", complete=False, release_instructions="",
               recipient="", recipient_identification="", method=None, confirmed=False):
    require_staff(user)
    request = locked_request(user, pk)
    previous, current = TRANSITIONS[action]
    if request.status != previous:
        raise Conflict(f"This action requires {Status(previous).label.lower()} status.")
    if action == "process":
        if not complete:
            raise ValidationError({"complete": "Confirm that you verified every requirement."})
        validate_attachments(request.requirements, [],
                             request.attachments.values_list("requirement_id_snapshot", flat=True))
        request.processing_at = timezone.now()
    if action == "reject" and not remarks.strip():
        raise ValidationError({"remarks": "Provide a rejection reason."})
    if action in ("process", "reject"):
        RequestVerification.objects.create(request=request, reviewer=user, accepted=complete, remarks=remarks)
    if action == "ready-for-release":
        if not release_instructions.strip():
            raise ValidationError({"release_instructions": "Enter collection or delivery instructions."})
        request.ready_at = timezone.now()
        request.release_instructions = release_instructions
    if action == "release":
        if not confirmed or not recipient.strip():
            raise ValidationError({"confirmed": "Enter the recipient and confirm the actual handover."})
        release_method = get_object_or_404(ReleaseMethod.objects.select_for_update(), pk=method, active=True)
        if release_method.identification_required and not recipient_identification.strip():
            raise ValidationError({"recipient_identification": "Identification is required for this method."})
        ReleaseTransaction.objects.create(
            request=request, actor=user, recipient=recipient, method=release_method,
            recipient_identification=recipient_identification, remarks=remarks,
        )
    request.status = current
    request.save(update_fields=("status", "updated_at", "processing_at", "ready_at", "release_instructions"))
    history(request, user, previous, remarks if action == "reject" else "")
    audit(user, f"request_{action}", request)
    return request
