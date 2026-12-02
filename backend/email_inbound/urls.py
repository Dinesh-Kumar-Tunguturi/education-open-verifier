from django.urls import path

from email_inbound.views import InboundPollView, InboundWebhookView

urlpatterns = [
    path("email/inbound/webhook/", InboundWebhookView.as_view(), name="email-inbound-webhook"),
    path("email/inbound/poll/", InboundPollView.as_view(), name="email-inbound-poll"),
]
