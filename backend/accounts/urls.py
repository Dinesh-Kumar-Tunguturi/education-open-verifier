from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from accounts.views import AuditedTokenObtainPairView, HealthView, MeView, ReadyView, RegisterView

urlpatterns = [
    path("healthz", HealthView.as_view(), name="healthz"),
    path("readyz", ReadyView.as_view(), name="readyz"),
    path("auth/token/", AuditedTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("auth/me/", MeView.as_view(), name="me"),
    path("auth/register/", RegisterView.as_view(), name="register"),
]
