from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from django.urls import re_path
    
schema_permissions = (
    (permissions.AllowAny,) if settings.DEBUG else (permissions.IsAdminUser,)
)

schema_view = get_schema_view(
    openapi.Info(
        title="Curious Chronicle Blog API",
        default_version="v1",
        description="API documentation for Curious Chronicle Blog Backend",
        terms_of_service="https://curiouschronicle.com/policies/",
        contact=openapi.Contact(email=settings.DEFAULT_FROM_EMAIL),
        license=openapi.License(name="BSD License"),
    ),
    public=settings.DEBUG,
    permission_classes=schema_permissions,
)

from ai.views import HealthView

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    re_path(r'^swagger(?P<format>\.json|\.yaml)$', schema_view.without_ui(cache_timeout=0), name='schema-json'),
    re_path(r'^swagger/$', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    re_path(r'^redoc/$', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
    path("", schema_view.with_ui('swagger', cache_timeout=0), name="schema-swagger-ui"),
    path("admin/", admin.site.urls),
    path("api/ai/", include("ai.urls")),
    path("api/v1/", include("api.urls"))
]

# Uploaded media is served by Django only in local development. Production
# deployments must serve MEDIA_URL from object storage/CDN or a web server.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)