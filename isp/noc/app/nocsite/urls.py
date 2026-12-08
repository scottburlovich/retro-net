from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path
from noc import views

admin.site.site_header = admin.site.site_title = "RetroNet NOC"
urlpatterns = [
    path("", views.portal, name="portal"),
    path("online/", views.online, name="online"),
    path("wallboard/", views.wallboard, name="wallboard"),
    path("kick/<str:user>/", views.kick, name="kick"),
    path("billing/", views.billing_page, name="billing"),
    path("billing/<str:user>/<str:month>/", views.invoice, name="invoice"),
    path("logs/", views.logs, name="logs"),
    path("flows/", views.flows, name="flows"),
    path("auth-check/", views.auth_check),
    path("accounts/login/", auth.LoginView.as_view(), name="login"),
    path("accounts/logout/", auth.LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
]
