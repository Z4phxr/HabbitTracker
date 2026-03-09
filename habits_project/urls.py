from django.conf import settings
from django.contrib import admin
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import (SpectacularAPIView, SpectacularRedocView,
                                   SpectacularSwaggerView)

from base import auth_views, views


def health_check(request):
    """Health check endpoint for monitoring and load balancers"""
    try:
        # Check database connection
        connection.ensure_connection()

        return JsonResponse(
            {
                "status": "healthy",
                "database": "connected",
            }
        )
    except Exception as e:
        return JsonResponse(
            {
                "status": "unhealthy",
                "error": str(e),
            },
            status=503,
        )


urlpatterns = [
    # Public pages
    path("", views.homepage, name="home"),
    path("health/", health_check, name="health"),
    path("privacy-policy/", views.privacy_policy, name="privacy_policy"),
    path("terms/", views.terms_of_service, name="terms_of_service"),
    # Authentication pages
    path("login/", auth_views.login_view, name="login"),
    path("register/", auth_views.register_view, name="register"),
    path("logout/", auth_views.logout_view, name="logout"),
    # Admin
    path("admin/", admin.site.urls),
    # API endpoints (v1)
    path("api/v1/", include("api.urls")),
    # API Documentation
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    # Protected pages (require login)
    path("dashboard/", views.dashboard_home, name="dashboard"),
    path("settings/", views.settings_view, name="settings"),
    path(
        "settings/appearance/",
        views.settings_appearance_view,
        name="settings_appearance",
    ),
    path("settings/delete/", views.delete_account_view, name="delete_account"),
    path("track/<str:section>/<str:period>/", views.tracker, name="tracker"),
    path("track/edit/", views.edit_habits, name="edit_habits"),
]

# Django Debug Toolbar URLs (dev only)
if settings.DEBUG and not getattr(settings, "TESTING", False):
    try:
        import debug_toolbar

        urlpatterns = [
            path("__debug__/", include(debug_toolbar.urls)),
        ] + urlpatterns
    except ImportError:
        pass
