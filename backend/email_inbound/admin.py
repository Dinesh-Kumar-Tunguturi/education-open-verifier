from django.contrib import admin

from email_inbound.models import EmailThread, InboundMessage


admin.site.register(EmailThread)
admin.site.register(InboundMessage)
