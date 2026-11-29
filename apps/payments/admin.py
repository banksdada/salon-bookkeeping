from django.contrib import admin

from .models import (
    Invoice,
    PaymentMethod,
    PricingTier,
    SubscriptionUsage,
    TenantSubscription,
    WebhookEvent,
)


@admin.register(WebhookEvent)
class WebhookEventAdmin(admin.ModelAdmin):
    list_display = ('event_id', 'event_type', 'tenant', 'status', 'created_at')
    list_filter = ('status', 'event_type')
    search_fields = ('event_id', 'event_type')
    readonly_fields = ('event_id', 'event_type', 'tenant', 'payload', 'error', 'created_at')


admin.site.register(PricingTier)
admin.site.register(TenantSubscription)
admin.site.register(PaymentMethod)
admin.site.register(Invoice)
admin.site.register(SubscriptionUsage)
