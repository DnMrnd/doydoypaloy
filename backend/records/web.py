import csv
from functools import wraps

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import APIException

from accounts.models import StudentProfile, User
from documents.models import DocumentType, ReleaseMethod
from . import query, services
from .api import attachment_response
from .models import RequestAttachment, Status
from .policies import require_staff, staff_flag, visible_requests
from .serializers import (AssignmentInputSerializer, NoteInputSerializer, ProcessSerializer,
                          ReadySerializer, ReleaseInputSerializer, RemarksSerializer)


class OfficeAuthenticationForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.records_staff:
            from django.core.exceptions import ValidationError
            raise ValidationError("Sign in using your Records Office account.")


class OfficeLoginView(LoginView):
    template_name = "office/login.html"
    authentication_form = OfficeAuthenticationForm
    redirect_authenticated_user = False


def office_view(view):
    @login_required
    @wraps(view)
    def secured(request, *args, **kwargs):
        require_staff(request.user)
        return view(request, *args, **kwargs)
    return secured


def dashboard_context(request, queryset):
    return {
        "statistics": query.statistics(queryset),
        "status_labels": Status.choices,
        "students": StudentProfile.objects.count() if request.user.records_admin else None,
        "recent": queryset.order_by("-updated_at")[:8],
        "assigned": queryset.filter(assignee=request.user).count(),
    }


@office_view
def dashboard(request):
    return render(request, "office/dashboard.html", dashboard_context(request, visible_requests(request.user)))


def filters_context(request, queryset):
    return {
        "page": Paginator(queryset, 20).get_page(request.GET.get("page")),
        "status_choices": Status.choices,
        "documents": DocumentType.objects.all(),
        "filters": request.GET,
        "filter_query": request.GET.copy(),
    }


@office_view
def requests(request):
    queryset = query.filter_requests(visible_requests(request.user), request.GET)
    context = filters_context(request, queryset)
    context["filter_query"].pop("page", None)
    return render(request, "office/requests.html", context)


@office_view
def request_detail(request, pk):
    item = get_object_or_404(visible_requests(request.user).prefetch_related(
        "attachments", "history__actor", "assignments__actor", "assignments__assignee", "notes__actor",
    ), pk=pk)
    return render(request, "office/request.html", {
        "item": item,
        "staff": User.objects.filter(is_active=True, role=User.Role.RECORDS).order_by("username"),
        "can_assign": staff_flag(request.user, "can_assign"),
        "methods": ReleaseMethod.objects.filter(active=True),
    })


ACTIONS = {
    "verify": (RemarksSerializer, "Verification started."),
    "process": (ProcessSerializer, "Verification accepted."),
    "reject": (RemarksSerializer, "Request rejected and student notified."),
    "ready-for-release": (ReadySerializer, "Release instructions sent."),
    "release": (ReleaseInputSerializer, "Release recorded."),
    "assign": (AssignmentInputSerializer, "Assignment saved."),
    "note": (NoteInputSerializer, "Internal note added."),
}


def error_messages(detail):
    if isinstance(detail, dict):
        for values in detail.values():
            yield from error_messages(values)
    elif isinstance(detail, list):
        for value in detail:
            yield from error_messages(value)
    else:
        yield str(detail)


@office_view
@require_POST
def request_action(request, pk, action):
    if action not in ACTIONS:
        return HttpResponseBadRequest("Unknown request action.")
    serializer_class, feedback = ACTIONS[action]
    serializer = serializer_class(data=request.POST)
    try:
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if action == "assign":
            services.assign(request.user, pk, **data)
        elif action == "note":
            services.add_note(request.user, pk, **data)
        else:
            services.transition(request.user, pk, action, **data)
    except APIException as exc:
        for message in error_messages(exc.detail):
            messages.error(request, message)
    else:
        messages.success(request, feedback)
    if not visible_requests(request.user).filter(pk=pk).exists():
        return redirect("office-requests")
    return redirect("office-request", pk=pk)


@office_view
def download(request, pk):
    attachment = get_object_or_404(RequestAttachment, pk=pk, request__in=visible_requests(request.user))
    return attachment_response(attachment)


def csv_cell(value):
    value = str(value)
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


@office_view
def reports(request):
    queryset = query.filter_requests(visible_requests(request.user), request.GET)
    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="document-request-report.csv"'
        writer = csv.writer(response)
        writer.writerow(("Request number", "Document", "Status", "Copies", "Submitted at",
                         "Assigned personnel", "Released at", "Release method", "Rejection reason"))
        for item in queryset.select_related("release__method", "verification").iterator():
            release = getattr(item, "release", None)
            verification = getattr(item, "verification", None)
            writer.writerow(map(csv_cell, (
                item.request_number, item.document.name, item.get_status_display(), item.copies,
                item.submitted_at.isoformat(), item.assignee.username if item.assignee else "",
                release.released_at.isoformat() if release else "", release.method.name if release else "",
                verification.remarks if verification and not verification.accepted else "",
            )))
        return response
    context = dashboard_context(request, queryset) | filters_context(request, queryset)
    context["filter_query"].pop("page", None)
    context["filter_query"].pop("export", None)
    return render(request, "office/reports.html", context)


@office_view
def account(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        Token.objects.filter(user=user).delete()
        services.audit(user, "password_changed", user.pk)
        update_session_auth_hash(request, user)
        messages.success(request, "Password changed.")
        return redirect("office-account")
    return render(request, "office/account.html", {"form": form})
