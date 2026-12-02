from django.urls import path

from email_outbound.views import InstitutionContactCreateView, SendInstitutionEmailView

urlpatterns = [
    path("email/contacts/", InstitutionContactCreateView.as_view(), name="email-contacts"),
    path("email/send/", SendInstitutionEmailView.as_view(), name="email-send"),
]
