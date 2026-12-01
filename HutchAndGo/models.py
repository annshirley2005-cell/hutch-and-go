from django.db import models
from django.contrib.auth.models import User
from django.templatetags.static import static
from django.db.models.signals import post_save
from django.dispatch import receiver


class Shipment(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('In Transit', 'In Transit'),
        ('Out for Delivery', 'Out for Delivery'),
        ('Delivered', 'Delivered'),
    ]

    SERVICE_CHOICES = [
        ('Express Delivery', 'Express Delivery'),
        ('Doorstep Pickup', 'Doorstep Pickup'),
        ('Cross-Border Cargo', 'Cross-Border Cargo'),
        ('Standard Delivery', 'Standard Delivery'),
    ]

    TRANSPORT_CHOICES = [
        ('Road', 'Road Transport'),
        ('Air', 'Air Express'),
        ('Sea', 'Sea Cargo'),
    ]

    tracking_number = models.CharField(max_length=30, unique=True)
    sender_name = models.CharField(max_length=100)
    sender_city = models.CharField(max_length=100, blank=True, default='')
    sender_pincode = models.CharField(max_length=20, blank=True, default='')
    recipient_name = models.CharField(max_length=100)
    destination = models.CharField(max_length=200)
    destination_city = models.CharField(max_length=100, blank=True, default='')
    destination_pincode = models.CharField(max_length=20, blank=True, default='')
    destination_country = models.CharField(max_length=100, default='India')
    transport_mode = models.CharField(max_length=50, choices=TRANSPORT_CHOICES, default='Road')
    service_type = models.CharField(max_length=50, choices=SERVICE_CHOICES, default='Express Delivery')
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='Pending')
    current_location = models.CharField(max_length=200, blank=True, default='')
    weight_kg = models.FloatField(default=1.0)
    zone = models.CharField(max_length=10, blank=True, default='')  # e.g. 'Z4' for international
    quoted_cost = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.tracking_number} - {self.recipient_name} ({self.status})"

    @property
    def is_cross_border(self):
        """True when the parcel leaves India."""
        return self.destination_country.strip().lower() != 'india'

    def compute_quote(self):
        """Price this shipment using weight, destination, and transport mode."""
        from . import services
        quote = services.quote_shipping(
            sender_city=self.sender_city,
            sender_pincode=self.sender_pincode,
            destination_city=self.destination_city,
            destination_pincode=self.destination_pincode,
            destination_country=self.destination_country,
            dropoff=self.destination,
            weight_raw=self.weight_kg,
            transport_mode=self.transport_mode,
            service=self.service_type,
        )
        if quote.get('state') == 'success':
            self.quoted_cost = quote['cost']
            self.save(update_fields=['quoted_cost'])
        return quote


class ShipmentLog(models.Model):
    """A single timestamped milestone/location event for a shipment.

    Powers the live tracking timeline: each row is one step in the
    'Ordered -> In Transit -> Out for Delivery -> Delivered' journey.
    """
    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name='logs')
    status = models.CharField(max_length=50, choices=Shipment.STATUS_CHOICES)
    location = models.CharField(max_length=200, blank=True, default='')
    note = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']  # oldest first = timeline order

    def __str__(self):
        return f"{self.shipment.tracking_number} | {self.status} @ {self.created_at:%d %b %H:%M}"


class UserProfile(models.Model):
    """Stores profile information including profile picture for a User."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    profile_picture = models.ImageField(upload_to='profile_pics/', blank=True, null=True)

    def __str__(self):
        return f"{self.user.username}'s Profile"

    @property
    def image_url(self):
        """Return the uploaded picture URL or fallback to the generic default avatar."""
        if self.profile_picture and hasattr(self.profile_picture, 'url'):
            return self.profile_picture.url
        return static('images/default-avatar.svg')


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """Automatically create UserProfile whenever a new User is created."""
    if created:
        UserProfile.objects.get_or_create(user=instance)
