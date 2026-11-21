from django.core.exceptions import PermissionDenied
from django.db.models import Q

from .models import DocumentRequest


def staff_flag(user, name):
    return user.records_admin or (
        user.records_staff and getattr(getattr(user, "staff_profile", None), name, False)
    )


def visible_requests(user):
    requests = DocumentRequest.objects.select_related("student__user", "document", "assignee")
    if user.records_admin:
        return requests
    if user.records_staff:
        scope = Q(assignee=user)
        if staff_flag(user, "can_review_queue"):
            scope |= Q(assignee__isnull=True)
        return requests.filter(scope)
    if user.student:
        return requests.filter(student__user=user)
    return requests.none()


def require_staff(user):
    if not user.records_staff:
        raise PermissionDenied("Records Office access is required.")


def require_admin(user):
    if not user.records_admin:
        raise PermissionDenied("Administrator access is required.")
