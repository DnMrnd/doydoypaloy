from django.contrib import admin

from accounts.admin import ReadOnlyAudit
from .models import Notification


@admin.register(Notification)
class NotificationAdmin(ReadOnlyAudit, admin.ModelAdmin):
    list_display = ("created_at", "request", "student", "title", "read_at")
    search_fields = ("request__request_number", "title", "student__student_id")
    list_filter = ("title",)
