from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.http import HttpResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from rest_framework.authtoken.models import TokenProxy

from records import web

if admin.site.is_registered(TokenProxy):
    admin.site.unregister(TokenProxy)

urlpatterns = [
    path("", web.dashboard, name="dashboard"),
    path("login/", web.OfficeLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("requests/", web.requests, name="office-requests"),
    path("requests/<int:pk>/", web.request_detail, name="office-request"),
    path("requests/<int:pk>/<slug:action>/", web.request_action, name="office-action"),
    path("files/<int:pk>/", web.download, name="office-download"),
    path("reports/", web.reports, name="office-reports"),
    path("account/", web.account, name="office-account"),
    path("management/", admin.site.urls),
    path("health/", lambda request: HttpResponse("ok", content_type="text/plain")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger"),
    path("api/", include("config.api_urls")),
]
