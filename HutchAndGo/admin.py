from django.contrib import admin
from .models import Shipment, UserProfile

@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):
    list_display = (
        'tracking_number', 'sender_name', 'sender_city', 'sender_pincode',
        'recipient_name', 'destination_city', 'destination_country', 'destination_pincode',
        'transport_mode', 'weight_kg', 'quoted_cost', 'status', 'created_at'
    )
    list_filter = ('status', 'transport_mode', 'destination_country', 'service_type')
    search_fields = (
        'tracking_number', 'sender_name', 'sender_city', 'sender_pincode',
        'recipient_name', 'destination_city', 'destination_pincode', 'destination_country'
    )

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'profile_picture')
    search_fields = ('user__username', 'user__email')
