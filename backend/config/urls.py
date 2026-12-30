from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from apps.core.views import BeaconLoginView, register_view

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", BeaconLoginView.as_view(), name="login"),
    path("accounts/register/", register_view, name="register"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", include("apps.core.urls")),
]
