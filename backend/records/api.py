from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from accounts.models import StudentProfile
from documents.api import ReleaseMethodSerializer
from documents.models import ReleaseMethod
from . import query, services
from .models import DocumentRequest, Notification, ReleaseTransaction, RequestAssignment, RequestAttachment
from .policies import require_admin, require_staff, visible_requests
from .serializers import (
    AssignmentInputSerializer, AssignmentSerializer, AttachmentInputSerializer, AttachmentSerializer,
    EditRequestSerializer, HistorySerializer, NoteInputSerializer, NoteSerializer, NotificationSerializer,
    ProcessSerializer, ReadySerializer, ReleaseInputSerializer, ReleaseSerializer, RemarksSerializer,
    RequestListSerializer, RequestSerializer, SubmissionSerializer,
)

FILTERS = [OpenApiParameter(name, str) for name in ("q", "status", "document", "start", "end", "mine")]


def validated(serializer_class, data, **kwargs):
    serializer = serializer_class(data=data, **kwargs)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class RequestViewSet(viewsets.GenericViewSet):
    queryset = DocumentRequest.objects.none()
    serializer_class = RequestSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        user = getattr(self.request, "user", None)
        if user is None or not user.is_authenticated:
            return self.queryset
        queryset = visible_requests(user)
        if self.action == "retrieve":
            queryset = queryset.prefetch_related("attachments", "history__actor")
        return queryset

    @extend_schema(parameters=FILTERS, responses=RequestListSerializer(many=True))
    def list(self, request):
        queryset = query.filter_requests(self.get_queryset(), request.query_params)
        if request.query_params.get("mine") == "1" and request.user.records_staff:
            queryset = queryset.filter(assignee=request.user)
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(RequestListSerializer(
            page, many=True, context=self.get_serializer_context(),
        ).data)

    def retrieve(self, request, pk=None):
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(request=SubmissionSerializer, responses={200: RequestSerializer, 201: RequestSerializer})
    def create(self, request):
        item, created = services.submit(request.user, **validated(SubmissionSerializer, request.data))
        return Response(self.get_serializer(item).data, status=201 if created else 200)

    @extend_schema(request=EditRequestSerializer)
    def partial_update(self, request, pk=None):
        changes = validated(EditRequestSerializer, request.data, partial=True)
        return Response(self.get_serializer(services.edit_submission(request.user, pk, changes)).data)

    @extend_schema(responses=HistorySerializer(many=True))
    @action(detail=True)
    def history(self, request, pk=None):
        return Response(HistorySerializer(self.get_object().history.select_related("actor"), many=True,
                                          context=self.get_serializer_context()).data)

    @extend_schema(responses=AttachmentSerializer(many=True))
    @action(detail=True)
    def attachments(self, request, pk=None):
        return Response(AttachmentSerializer(self.get_object().attachments.all(), many=True,
                                             context=self.get_serializer_context()).data)

    @extend_schema(request=AttachmentInputSerializer, responses={201: AttachmentSerializer})
    @attachments.mapping.post
    def upload_attachment(self, request, pk=None):
        data = validated(AttachmentInputSerializer, request.data)
        item = services.add_attachment(request.user, pk, **data)
        return Response(AttachmentSerializer(item, context=self.get_serializer_context()).data, status=201)

    @extend_schema(request=AssignmentInputSerializer)
    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        item = services.assign(request.user, pk, **validated(AssignmentInputSerializer, request.data))
        return Response(self.get_serializer(item).data)

    @extend_schema(methods=["GET"], responses=NoteSerializer(many=True))
    @extend_schema(methods=["POST"], request=NoteInputSerializer, responses={201: NoteSerializer})
    @action(detail=True, methods=["get", "post"])
    def notes(self, request, pk=None):
        require_staff(request.user)
        if request.method == "GET":
            notes = self.get_object().notes.select_related("actor")
            return Response(NoteSerializer(notes, many=True).data)
        note = services.add_note(request.user, pk, **validated(NoteInputSerializer, request.data))
        return Response(NoteSerializer(note).data, status=201)

    def run_transition(self, request, pk, action_name, serializer):
        item = services.transition(request.user, pk, action_name, **validated(serializer, request.data))
        return Response(self.get_serializer(item).data)

    @extend_schema(request=RemarksSerializer, responses=RequestSerializer)
    @action(detail=True, methods=["post"], url_path="verify")
    def verify(self, request, pk=None):
        return self.run_transition(request, pk, "verify", RemarksSerializer)

    @extend_schema(request=ProcessSerializer, responses=RequestSerializer)
    @action(detail=True, methods=["post"], url_path="process")
    def process(self, request, pk=None):
        return self.run_transition(request, pk, "process", ProcessSerializer)

    @extend_schema(request=RemarksSerializer, responses=RequestSerializer)
    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        return self.run_transition(request, pk, "reject", RemarksSerializer)

    @extend_schema(request=ReadySerializer, responses=RequestSerializer)
    @action(detail=True, methods=["post"], url_path="ready-for-release")
    def ready_for_release(self, request, pk=None):
        return self.run_transition(request, pk, "ready-for-release", ReadySerializer)

    @extend_schema(request=ReleaseInputSerializer, responses=RequestSerializer)
    @action(detail=True, methods=["post"], url_path="release")
    def release(self, request, pk=None):
        return self.run_transition(request, pk, "release", ReleaseInputSerializer)


def attachment_response(attachment):
    try:
        stream = attachment.file.open("rb")
    except FileNotFoundError:
        from django.http import Http404
        raise Http404("The attachment is no longer available.")
    response = FileResponse(stream, as_attachment=True, filename=attachment.filename,
                            content_type=attachment.content_type)
    response["Cache-Control"] = "private, no-store"
    return response


class AttachmentView(generics.GenericAPIView):
    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request, pk):
        item = get_object_or_404(RequestAttachment, pk=pk, request__in=visible_requests(request.user))
        return attachment_response(item)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.delete_attachment(request.user, pk)
        return Response(status=204)


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Notification.objects.none()
    serializer_class = NotificationSerializer

    def get_queryset(self):
        if not getattr(self.request.user, "student", False):
            raise PermissionDenied("Student access is required.")
        return Notification.objects.filter(student__user=self.request.user).select_related("request")

    @extend_schema(request=None)
    @action(detail=True, methods=["patch"])
    def read(self, request, pk=None):
        item = self.get_object()
        if not item.read_at:
            item.read_at = timezone.now()
            item.save(update_fields=("read_at",))
        return Response(self.get_serializer(item).data)

    @extend_schema(request=None, responses={204: None})
    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request):
        self.get_queryset().filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response(status=204)

    @extend_schema(responses={200: {"type": "object", "properties": {"count": {"type": "integer"}}}})
    @action(detail=False, url_path="unread-count")
    def unread_count(self, request):
        return Response({"count": self.get_queryset().filter(read_at__isnull=True).count()})


class AssignmentList(generics.ListAPIView):
    serializer_class = AssignmentSerializer

    def get_queryset(self):
        require_staff(self.request.user)
        return RequestAssignment.objects.filter(request__in=visible_requests(self.request.user)).select_related(
            "assignee", "actor",
        )


class ReleaseList(generics.ListAPIView):
    serializer_class = ReleaseSerializer

    def get_queryset(self):
        require_staff(self.request.user)
        return ReleaseTransaction.objects.filter(request__in=visible_requests(self.request.user)).select_related(
            "method", "actor",
        ).order_by("-released_at")


class ReleaseMethodList(generics.ListAPIView):
    serializer_class = ReleaseMethodSerializer
    queryset = ReleaseMethod.objects.filter(active=True)
    pagination_class = None

    def list(self, request, *args, **kwargs):
        require_staff(request.user)
        return super().list(request, *args, **kwargs)


class StatisticsView(generics.GenericAPIView):
    section = "dashboard"
    admin_required = False

    @extend_schema(parameters=FILTERS, responses={200: {"type": "object", "additionalProperties": True}})
    def get(self, request):
        require_admin(request.user) if self.admin_required else require_staff(request.user)
        queryset = query.filter_requests(visible_requests(request.user), request.query_params)
        if self.section == "processing-time":
            data = query.timing(queryset)
        elif self.section == "document-types":
            data = {"results": query.breakdown(queryset, "document__name")}
        elif self.section == "staff-workload":
            data = {"results": query.workload(queryset)}
        else:
            data = query.statistics(queryset)
            if self.admin_required:
                data["students"] = StudentProfile.objects.count()
            if self.section == "dashboard":
                data["assigned"] = queryset.filter(assignee=request.user).count()
                data["recent"] = RequestListSerializer(
                    queryset.order_by("-updated_at")[:5], many=True, context=self.get_serializer_context(),
                ).data
        return Response(data)
