from drf_spectacular.utils import extend_schema
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter
from rest_framework.response import Response

from .models import DocumentRequirement, DocumentType, ReleaseMethod


class RequirementSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentRequirement
        fields = ("id", "name", "instructions", "attachment_required")


class DocumentSerializer(serializers.ModelSerializer):
    requirements = RequirementSerializer(many=True, read_only=True)

    class Meta:
        model = DocumentType
        fields = ("id", "name", "description", "guidelines", "processing_days",
                  "fee", "max_copies", "active", "requirements")


class DocumentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DocumentType.objects.filter(active=True).prefetch_related("requirements")
    serializer_class = DocumentSerializer
    search_fields = ("name", "description")
    filter_backends = (SearchFilter,)

    @extend_schema(responses=RequirementSerializer(many=True))
    @action(detail=True, serializer_class=RequirementSerializer)
    def requirements(self, request, pk=None):
        return Response(self.get_serializer(self.get_object().requirements.all(), many=True).data)


class ReleaseMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReleaseMethod
        fields = ("id", "name", "instructions", "identification_required")
