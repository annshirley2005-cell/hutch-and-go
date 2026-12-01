"""Django forms for Hutch and Go.

Includes:
- SignUpForm: User registration with name splitting and validation.
- LoginForm: Authentication supporting both username and email.
- ShipmentForm: ModelForm for creating and editing shipments.
- ShippingQuoteForm: Delivery cost calculation form for HTMX calculator.
- TrackingLookupForm: Tracking number lookup form for HTMX timeline.
"""
from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

from .models import Shipment, UserProfile
from . import services


class SignUpForm(forms.Form):
    """Form handling user registration with name splitting and credential validation."""

    name = forms.CharField(
        max_length=100,
        required=True,
        label="Full Name",
        widget=forms.TextInput(attrs={
            'id': 'signup-name',
            'class': 'form-input',
            'placeholder': 'Enter your full name',
            'autocomplete': 'name',
        }),
    )
    email = forms.EmailField(
        required=True,
        label="Email Address",
        widget=forms.EmailInput(attrs={
            'id': 'signup-email',
            'class': 'form-input',
            'placeholder': 'Enter your email address',
            'autocomplete': 'email',
        }),
    )
    username = forms.CharField(
        max_length=50,
        required=True,
        label="Username",
        widget=forms.TextInput(attrs={
            'id': 'signup-username',
            'class': 'form-input',
            'placeholder': 'Create a username',
            'autocomplete': 'username',
        }),
    )
    password = forms.CharField(
        required=True,
        label="Password",
        widget=forms.PasswordInput(attrs={
            'id': 'signup-password',
            'class': 'form-input',
            'placeholder': 'Create a password',
            'autocomplete': 'new-password',
        }),
    )
    confirm_password = forms.CharField(
        required=True,
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={
            'id': 'signup-confirm',
            'class': 'form-input',
            'placeholder': 'Enter the password again',
            'autocomplete': 'new-password',
        }),
    )

    def __init__(self, *args, **kwargs):
        # Support 'confirm-password' (HTML hyphenated attribute) from request.POST
        if args and isinstance(args[0], dict):
            data = args[0].copy()
            if 'confirm-password' in data and 'confirm_password' not in data:
                data['confirm_password'] = data['confirm-password']
            args = (data,) + args[1:]
        elif 'data' in kwargs and kwargs['data']:
            data = kwargs['data'].copy()
            if 'confirm-password' in data and 'confirm_password' not in data:
                data['confirm_password'] = data['confirm-password']
            kwargs['data'] = data
        super().__init__(*args, **kwargs)

    def clean_username(self):
        username = self.cleaned_data.get('username', '').strip()
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError(f'Username "{username}" is already taken. Please choose another.')
        return username

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError(f'An account with email "{email}" already exists.')
        return email

    def clean_password(self):
        password = self.cleaned_data.get('password', '')
        if len(password) < 8:
            raise ValidationError('Password must be at least 8 characters long.')
        return password

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password and password != confirm_password:
            raise ValidationError('Passwords do not match.')
        return cleaned_data

    def save(self):
        """Create and return a new User from cleaned form data."""
        full_name = self.cleaned_data['name'].strip()
        email = self.cleaned_data['email'].strip()
        username = self.cleaned_data['username'].strip()
        password = self.cleaned_data['password']

        name_parts = full_name.split(' ', 1)
        first_name = name_parts[0]
        last_name = name_parts[1] if len(name_parts) > 1 else ''

        return User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
        )


class LoginForm(forms.Form):
    """Form handling user login with username or email authentication."""

    username = forms.CharField(
        required=True,
        label="Username / Email",
        widget=forms.TextInput(attrs={
            'id': 'login-username',
            'class': 'form-input',
            'placeholder': 'Enter your username or email',
            'autocomplete': 'username',
        }),
    )
    password = forms.CharField(
        required=True,
        label="Password",
        widget=forms.PasswordInput(attrs={
            'id': 'login-password',
            'class': 'form-input',
            'placeholder': 'Enter your password',
            'autocomplete': 'current-password',
        }),
    )

    def authenticate_user(self, request=None):
        """Authenticate user against username or email address."""
        if not self.is_valid():
            return None

        username_or_email = self.cleaned_data.get('username', '').strip()
        password = self.cleaned_data.get('password', '')

        # Attempt authentication directly by username
        user = authenticate(request, username=username_or_email, password=password)

        # If not found, attempt authentication by matching email
        if user is None:
            user_obj = User.objects.filter(email__iexact=username_or_email).first()
            if user_obj:
                user = authenticate(request, username=user_obj.username, password=password)

        return user


class ShipmentForm(forms.ModelForm):
    """ModelForm for creating and updating Shipment instances."""

    destination_country = forms.CharField(
        max_length=100,
        required=False,
        initial='India',
        widget=forms.TextInput(attrs={'class': 'form-input', 'id': 'destination_country'}),
    )

    class Meta:
        model = Shipment
        fields = [
            'tracking_number',
            'sender_name',
            'sender_city',
            'sender_pincode',
            'recipient_name',
            'destination',
            'destination_city',
            'destination_pincode',
            'destination_country',
            'transport_mode',
            'service_type',
            'status',
            'current_location',
            'weight_kg',
            'zone',
            'quoted_cost',
        ]
        widgets = {
            'tracking_number': forms.TextInput(attrs={'class': 'form-input', 'id': 'tracking_number', 'placeholder': 'Example: HNG-12345'}),
            'sender_name': forms.TextInput(attrs={'class': 'form-input', 'id': 'sender_name'}),
            'sender_city': forms.TextInput(attrs={'class': 'form-input', 'id': 'sender_city'}),
            'sender_pincode': forms.TextInput(attrs={'class': 'form-input', 'id': 'sender_pincode'}),
            'recipient_name': forms.TextInput(attrs={'class': 'form-input', 'id': 'recipient_name'}),
            'destination': forms.TextInput(attrs={'class': 'form-input', 'id': 'destination', 'placeholder': 'Example: London, United Kingdom'}),
            'destination_city': forms.TextInput(attrs={'class': 'form-input', 'id': 'destination_city'}),
            'destination_pincode': forms.TextInput(attrs={'class': 'form-input', 'id': 'destination_pincode'}),
            'transport_mode': forms.Select(attrs={'class': 'form-input', 'id': 'transport_mode'}),
            'service_type': forms.Select(attrs={'class': 'form-input', 'id': 'service_type'}),
            'status': forms.Select(attrs={'class': 'form-input', 'id': 'status'}),
            'current_location': forms.TextInput(attrs={'class': 'form-input', 'id': 'current_location'}),
            'weight_kg': forms.NumberInput(attrs={'class': 'form-input', 'id': 'weight_kg', 'step': '0.01', 'min': '0'}),
            'zone': forms.TextInput(attrs={'class': 'form-input', 'id': 'zone', 'placeholder': 'Example: Z4'}),
            'quoted_cost': forms.NumberInput(attrs={'class': 'form-input', 'id': 'quoted_cost', 'step': '0.01', 'min': '0'}),
        }

    def clean_destination_country(self):
        val = self.cleaned_data.get('destination_country', '').strip()
        return val or 'India'

    def clean_tracking_number(self):
        tracking_number = self.cleaned_data.get('tracking_number', '').strip()
        qs = Shipment.objects.filter(tracking_number__iexact=tracking_number)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError(f'Tracking number "{tracking_number}" already exists.')
        return tracking_number

    def clean_weight_kg(self):
        weight = self.cleaned_data.get('weight_kg')
        if weight is None or weight <= 0:
            return 1.0
        return weight


class ShippingQuoteForm(forms.Form):
    """Form to validate shipping calculator inputs and compute quote."""

    pickup = forms.CharField(required=False)
    dropoff = forms.CharField(required=False)
    sender_city = forms.CharField(required=False)
    sender_pincode = forms.CharField(required=False)
    destination_city = forms.CharField(required=False)
    destination_pincode = forms.CharField(required=False)
    destination_country = forms.CharField(required=False, initial='India')
    weight = forms.CharField(required=False, initial='1')
    weight_unit = forms.CharField(required=False, initial='kg')
    transport_mode = forms.CharField(required=False, initial='Road')
    service = forms.CharField(required=False)

    def get_quote(self):
        """Compute the quote using services.quote_shipping."""
        data = self.cleaned_data
        sender_city = data.get('sender_city') or data.get('pickup') or ''
        destination_city = data.get('destination_city') or data.get('dropoff') or ''
        destination_country = data.get('destination_country') or 'India'
        weight_raw = data.get('weight') or '1'
        weight_unit = data.get('weight_unit') or 'kg'
        transport_mode = data.get('transport_mode') or data.get('service') or 'Road'

        return services.quote_shipping(
            sender_city=sender_city,
            sender_pincode=data.get('sender_pincode') or '',
            destination_city=destination_city,
            destination_pincode=data.get('destination_pincode') or '',
            destination_country=destination_country,
            pickup=data.get('pickup') or '',
            dropoff=data.get('dropoff') or '',
            weight_raw=weight_raw,
            weight_unit=weight_unit,
            transport_mode=transport_mode,
        )


class TrackingLookupForm(forms.Form):
    """Form for parcel tracking lookups."""

    tracking_number = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-input',
            'id': 'tracking_number',
            'placeholder': 'e.g. HNG-89214',
            'autocomplete': 'off',
        }),
    )


class ProfilePictureForm(forms.ModelForm):
    """Form for uploading and updating user profile picture with validations."""

    profile_picture = forms.FileField(
        required=True,
        widget=forms.FileInput(attrs={
            'id': 'profile-image-input',
            'class': 'form-input',
            'accept': '.jpg,.jpeg,.png,.webp',
        }),
    )

    class Meta:
        model = UserProfile
        fields = ['profile_picture']

    def clean_profile_picture(self):
        image = self.cleaned_data.get('profile_picture')

        # If no file was uploaded
        if not image:
            raise ValidationError('Please select an image file to upload.')

        # 1. File Format / Extension Validation
        allowed_extensions = ['jpg', 'jpeg', 'png', 'webp', 'jfif']
        extension = image.name.split('.')[-1].lower() if '.' in image.name else ''
        if extension not in allowed_extensions:
            raise ValidationError('Invalid file type. Only JPG, JPEG, PNG, and WEBP formats are allowed.')

        # 2. File Size Validation (Max 2MB)
        max_size = 2 * 1024 * 1024
        if image.size > max_size:
            raise ValidationError('Image size cannot exceed 2MB. Please choose a smaller file.')

        # 3. Verify actual image validity using Pillow
        try:
            from PIL import Image
            if hasattr(image, 'seek'):
                image.seek(0)
            img = Image.open(image)
            img.verify()
            if hasattr(image, 'seek'):
                image.seek(0)
        except Exception:
            raise ValidationError('The uploaded file is not a valid image.')

        return image
