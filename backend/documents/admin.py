from django.contrib import admin

from accounts.admin import AdminAccess
from .models import DocumentRequirement, DocumentType, ReleaseMethod


@admin.register(DocumentType)
class DocumentAdmin(AdminAccess, admin.ModelAdmin):
    list_display = ("name", "active", "processing_days", "fee", "max_copies")
    list_filter = ("active",)
    search_fields = ("name", "description")


@admin.register(DocumentRequirement)
class RequirementAdmin(AdminAccess, admin.ModelAdmin):
    list_display = ("name", "document", "attachment_required")
    list_filter = ("document", "attachment_required")
    search_fields = ("name", "instructions")


@admin.register(ReleaseMethod)
class ReleaseMethodAdmin(AdminAccess, admin.ModelAdmin):
    list_display = ("name", "active", "identification_required")
    list_filter = ("active",)
