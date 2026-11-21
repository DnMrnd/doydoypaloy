from django.urls import path
from rest_framework.routers import DefaultRouter

from accounts.api import ChangePasswordView, LoginView, LogoutView, MeView, ProfileView, RegisterView
from documents.api import DocumentViewSet
from records.api import (AssignmentList, AttachmentView, NotificationViewSet, ReleaseList,
                         ReleaseMethodList, RequestViewSet, StatisticsView)

router = DefaultRouter()
router.register("documents", DocumentViewSet)
router.register("requests", RequestViewSet)
router.register("notifications", NotificationViewSet)

urlpatterns = [
    path("auth/register/", RegisterView.as_view()),
    path("auth/login/", LoginView.as_view()),
    path("auth/logout/", LogoutView.as_view()),
    path("auth/me/", MeView.as_view()),
    path("auth/change-password/", ChangePasswordView.as_view()),
    path("students/profile/", ProfileView.as_view()),
    path("attachments/<int:pk>/", AttachmentView.as_view(), name="attachment"),
    path("assignments/", AssignmentList.as_view()),
    path("releases/", ReleaseList.as_view()),
    path("release-methods/", ReleaseMethodList.as_view()),
    path("dashboard/admin/", StatisticsView.as_view(admin_required=True)),
    path("dashboard/records/", StatisticsView.as_view()),
    *[path(f"reports/{section}/", StatisticsView.as_view(section=section))
      for section in ("requests", "processing-time", "document-types", "staff-workload")],
    *router.urls,
]
