from rest_framework import serializers

from .models import (DocumentRequest, Notification, ProcessingNote, ReleaseTransaction,
                     RequestAssignment, RequestAttachment, RequestStatusHistory)


class AttachmentSerializer(serializers.ModelSerializer):
    download = serializers.HyperlinkedIdentityField(view_name="attachment", lookup_url_kwarg="pk")

    class Meta:
        model = RequestAttachment
        fields = ("id", "filename", "content_type", "size", "requirement_id_snapshot",
                  "uploaded_at", "download")


class HistorySerializer(serializers.ModelSerializer):
    label = serializers.CharField(source="get_current_display")
    actor = serializers.SerializerMethodField()

    def get_actor(self, entry) -> str | None:
        return entry.actor.username if self.context["request"].user.records_staff else None

    class Meta:
        model = RequestStatusHistory
        fields = ("previous", "current", "label", "actor", "remarks", "created_at")


class RequestSerializer(serializers.ModelSerializer):
    document_name = serializers.CharField(source="document.name")
    status_label = serializers.CharField(source="get_status_display")
    attachments = AttachmentSerializer(many=True)
    history = HistorySerializer(many=True)
    student = serializers.SerializerMethodField()
    assignee = serializers.SerializerMethodField()

    def get_student(self, item) -> dict | None:
        if not self.context["request"].user.records_staff:
            return None
        profile = item.student
        return {"name": profile.user.get_full_name(), "student_id": profile.student_id,
                "email": profile.user.email, "program": profile.program, "year_level": profile.year_level,
                "department": profile.department, "contact_number": profile.contact_number}

    def get_assignee(self, item) -> str | None:
        if self.context["request"].user.records_staff and item.assignee_id:
            return item.assignee.username
        return None

    class Meta:
        model = DocumentRequest
        fields = ("id", "request_number", "document", "document_name", "copies", "purpose", "remarks",
                  "status", "status_label", "release_instructions", "requirements", "corrected_from",
                  "submitted_at", "updated_at", "attachments", "history", "student", "assignee")


class RequestListSerializer(RequestSerializer):
    class Meta(RequestSerializer.Meta):
        fields = tuple(field for field in RequestSerializer.Meta.fields
                       if field not in {"attachments", "history", "requirements"})


class EditRequestSerializer(serializers.Serializer):
    copies = serializers.IntegerField(min_value=1, max_value=32767)
    purpose = serializers.CharField(max_length=500)
    remarks = serializers.CharField(max_length=2000, allow_blank=True, required=False)


class SubmissionSerializer(EditRequestSerializer):
    document = serializers.IntegerField(min_value=1, max_value=9223372036854775807)
    idempotency_key = serializers.UUIDField()
    corrected_from = serializers.IntegerField(min_value=1, max_value=9223372036854775807, required=False)
    files = serializers.ListField(child=serializers.FileField(max_length=255), max_length=5, required=False)
    requirement_ids = serializers.JSONField(required=False, help_text="JSON array aligned with the uploaded files.")

    def validate_requirement_ids(self, value):
        if not isinstance(value, list) or any(
            item is not None and (type(item) is not int or item < 1) for item in value
        ):
            raise serializers.ValidationError("Enter a JSON array of requirement IDs or nulls.")
        return value


class AttachmentInputSerializer(serializers.Serializer):
    file = serializers.FileField(max_length=255)
    requirement_id = serializers.IntegerField(min_value=1, required=False)


class RemarksSerializer(serializers.Serializer):
    remarks = serializers.CharField(max_length=2000, allow_blank=True, required=False)


class ProcessSerializer(RemarksSerializer):
    complete = serializers.BooleanField()


class ReadySerializer(serializers.Serializer):
    release_instructions = serializers.CharField(max_length=2000)


class ReleaseInputSerializer(RemarksSerializer):
    recipient = serializers.CharField(max_length=150)
    recipient_identification = serializers.CharField(max_length=150, allow_blank=True, required=False)
    method = serializers.IntegerField(min_value=1)
    confirmed = serializers.BooleanField()


class AssignmentInputSerializer(serializers.Serializer):
    assignee = serializers.IntegerField(min_value=1)


class NoteInputSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=2000)


class NotificationSerializer(serializers.ModelSerializer):
    request_number = serializers.CharField(source="request.request_number")

    class Meta:
        model = Notification
        fields = ("id", "request", "request_number", "title", "message", "created_at", "read_at")


class ReleaseSerializer(serializers.ModelSerializer):
    method_name = serializers.CharField(source="method.name")
    actor_name = serializers.CharField(source="actor.username")

    class Meta:
        model = ReleaseTransaction
        fields = ("id", "request", "recipient", "method", "method_name", "actor_name", "remarks", "released_at")


class AssignmentSerializer(serializers.ModelSerializer):
    assignee_name = serializers.CharField(source="assignee.username")
    actor_name = serializers.CharField(source="actor.username")

    class Meta:
        model = RequestAssignment
        fields = ("id", "request", "assignee", "assignee_name", "actor_name", "created_at")


class NoteSerializer(serializers.ModelSerializer):
    actor = serializers.CharField(source="actor.username")

    class Meta:
        model = ProcessingNote
        fields = ("id", "actor", "text", "created_at")
