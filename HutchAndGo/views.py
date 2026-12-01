import os
from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db import connection
from django.db.models import Case, When, Value, CharField
from django.http import JsonResponse

from .models import Shipment, UserProfile
from .forms import (
    SignUpForm,
    LoginForm,
    ShipmentForm,
    ShippingQuoteForm,
    TrackingLookupForm,
    ProfilePictureForm,
)

# Ordered -> In Transit -> Out for Delivery -> Delivered milestone chain
MILESTONES = ['Pending', 'In Transit', 'Out for Delivery', 'Delivered']
MILESTONE_LABELS = {
    'Pending': 'Ordered',
    'In Transit': 'In Transit',
    'Out for Delivery': 'Out for Delivery',
    'Delivered': 'Delivered',
}


def index(request):
    """Render the main landing page with template context data."""
    context = {
        'brand_name': 'Hutch and Go',
        'slogan': 'Your parcel, our promise.',
        'shipments': Shipment.objects.all().order_by('-created_at')[:5],
    }
    return render(request, 'index.html', context)


def signup_view(request):
    """Handle user account creation using SignUpForm."""
    if request.user.is_authenticated:
        return redirect('account')

    if request.method == 'POST':
        form = SignUpForm(request.POST)

        # Retain explicit check for empty fields for immediate user feedback
        if not (request.POST.get('name', '').strip() and
                request.POST.get('email', '').strip() and
                request.POST.get('username', '').strip() and
                request.POST.get('password', '')):
            messages.error(request, 'All fields are required.')
            return render(request, 'signup.html', {
                'form': form,
                'name': request.POST.get('name', '').strip(),
                'email': request.POST.get('email', '').strip(),
                'username': request.POST.get('username', '').strip(),
            })

        if form.is_valid():
            form.save()
            messages.success(request, 'Account created successfully! Please login with your credentials.')
            return redirect('login')

        for error_list in form.errors.values():
            for error in error_list:
                messages.error(request, error)

        return render(request, 'signup.html', {
            'form': form,
            'name': request.POST.get('name', '').strip(),
            'email': request.POST.get('email', '').strip(),
            'username': request.POST.get('username', '').strip(),
        })

    return render(request, 'signup.html', {'form': SignUpForm()})


def login_view(request):
    """Handle user login using LoginForm and redirect to account portal."""
    if request.user.is_authenticated:
        return redirect('account')

    if request.method == 'POST':
        form = LoginForm(request.POST)
        username_or_email = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        if not username_or_email or not password:
            messages.error(request, 'Please enter both username/email and password.')
            return render(request, 'login.html', {'form': form, 'username': username_or_email})

        user = form.authenticate_user(request)
        if user is not None:
            login(request, user)
            messages.success(request, f'Welcome back, {user.first_name or user.username}!')
            next_url = request.GET.get('next')
            return redirect(next_url if next_url else 'account')

        messages.error(request, 'Invalid username/email or password.')
        return render(request, 'login.html', {'form': form, 'username': username_or_email})

    return render(request, 'login.html', {'form': LoginForm()})


@login_required(login_url='login')
def account_view(request):
    """Render the customer account portal with their deliveries and profile image."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        action = request.POST.get('action', '')

        # Action: Remove Profile Picture
        if action == 'remove_picture':
            if profile.profile_picture:
                try:
                    profile.profile_picture.delete(save=False)
                except Exception:
                    pass
            profile.profile_picture = None
            profile.save()
            messages.success(request, 'Profile picture removed successfully.')
            return redirect('account')

        # Action: Upload / Update Profile Picture
        elif action == 'upload_picture' or 'profile_picture' in request.FILES:
            form = ProfilePictureForm(request.POST, request.FILES, instance=profile)
            if form.is_valid():
                form.save()
                messages.success(request, 'Profile picture updated successfully!')
                return redirect('account')
            else:
                for error_list in form.errors.values():
                    for error in error_list:
                        messages.error(request, error)

    search_name = request.user.first_name or request.user.username
    user_shipments = (
        Shipment.objects.filter(recipient_name__icontains=search_name)
        | Shipment.objects.filter(sender_name__icontains=search_name)
    )

    if not user_shipments.exists():
        shipments_qs = Shipment.objects.all().order_by('-created_at')
    else:
        shipments_qs = user_shipments.order_by('-created_at')

    shipments_qs = shipments_qs.annotate(
        route_type=Case(
            When(destination_country__iexact='India', then=Value('Domestic')),
            default=Value('Cross-Border'),
            output_field=CharField(),
        )
    )

    account_paginator = Paginator(shipments_qs, 5)
    page_number = request.GET.get('page', 1)
    try:
        shipments = account_paginator.get_page(page_number)
    except PageNotAnInteger:
        shipments = account_paginator.get_page(1)
    except EmptyPage:
        shipments = account_paginator.get_page(account_paginator.num_pages)

    # Gracefully determine display name: full name if provided, else fall back to username
    full_name = request.user.get_full_name().strip()
    display_name = full_name if full_name else request.user.username

    context = {
        'brand_name': 'Hutch and Go',
        'slogan': 'Your parcel, our promise.',
        'user': request.user,
        'profile': profile,
        'profile_form': ProfilePictureForm(instance=profile),
        'shipments': shipments,
        'shipment_page_obj': shipments,
        'display_name': display_name,
    }
    return render(request, 'account.html', context)


def logout_view(request):
    """Log out the user and redirect to login."""
    logout(request)
    messages.info(request, 'You have been logged out successfully.')
    return redirect('login')


# ---------------------------------------------------------------------------
# Shipment Management (CRUD)
# ---------------------------------------------------------------------------

@login_required(login_url='login')
def shipment_list(request):
    """Display all shipments using pagination (Practical 8: efficient multi-record display)."""
    shipment_qs = Shipment.objects.all().order_by('-created_at')

    # Practical 8: Pagination - default 5 records per page, customizable via ?per_page=
    per_page_param = request.GET.get('per_page', 5)
    try:
        per_page = int(per_page_param)
        if per_page < 1:
            per_page = 5
    except (ValueError, TypeError):
        per_page = 5

    paginator = Paginator(shipment_qs, per_page)
    page_number = request.GET.get('page', 1)

    try:
        page_obj = paginator.get_page(page_number)
    except PageNotAnInteger:
        page_obj = paginator.get_page(1)
    except EmptyPage:
        page_obj = paginator.get_page(paginator.num_pages)

    return render(request, 'shipment_list.html', {
        'page_obj': page_obj,
        'shipments': page_obj,
        'paginator': paginator,
        'per_page': per_page,
        'brand_name': 'Hutch and Go',
        'slogan': 'Your parcel, our promise.',
    })


@login_required(login_url='login')
def shipment_create(request):
    """Create a new Shipment using ShipmentForm."""
    if request.method == 'POST':
        form = ShipmentForm(request.POST)
        if form.is_valid():
            shipment = form.save()
            messages.success(request, f'Shipment {shipment.tracking_number} was created successfully.')
            return redirect('shipment_list')

        for error_list in form.errors.values():
            for error in error_list:
                messages.error(request, error)

        return render(request, 'shipment_form.html', {
            'form_title': 'Add New Shipment',
            'button_text': 'Create Shipment',
            'shipment': request.POST,
            'form': form,
            'brand_name': 'Hutch and Go',
            'slogan': 'Your parcel, our promise.',
        })

    form = ShipmentForm()
    return render(request, 'shipment_form.html', {
        'form_title': 'Add New Shipment',
        'button_text': 'Create Shipment',
        'form': form,
        'brand_name': 'Hutch and Go',
        'slogan': 'Your parcel, our promise.',
    })


@login_required(login_url='login')
def shipment_update(request, shipment_id):
    """Update an existing Shipment using ShipmentForm."""
    shipment = get_object_or_404(Shipment, id=shipment_id)

    if request.method == 'POST':
        form = ShipmentForm(request.POST, instance=shipment)
        if form.is_valid():
            shipment = form.save()
            messages.success(request, f'Shipment {shipment.tracking_number} was updated successfully.')
            return redirect('shipment_list')

        for error_list in form.errors.values():
            for error in error_list:
                messages.error(request, error)

        return render(request, 'shipment_form.html', {
            'form_title': 'Edit Shipment',
            'button_text': 'Update Shipment',
            'shipment': request.POST,
            'form': form,
            'brand_name': 'Hutch and Go',
            'slogan': 'Your parcel, our promise.',
        })

    form = ShipmentForm(instance=shipment)
    return render(request, 'shipment_form.html', {
        'form_title': 'Edit Shipment',
        'button_text': 'Update Shipment',
        'shipment': shipment,
        'form': form,
        'brand_name': 'Hutch and Go',
        'slogan': 'Your parcel, our promise.',
    })


@login_required(login_url='login')
def shipment_delete(request, shipment_id):
    """Delete an existing Shipment."""
    shipment = get_object_or_404(Shipment, id=shipment_id)

    if request.method == 'POST':
        tracking_number = shipment.tracking_number
        shipment.delete()
        messages.success(request, f'Shipment {tracking_number} was deleted successfully.')
        return redirect('shipment_list')

    return render(request, 'shipment_confirm_delete.html', {
        'shipment': shipment,
        'brand_name': 'Hutch and Go',
        'slogan': 'Your parcel, our promise.',
    })


# ---------------------------------------------------------------------------
# HTMX Endpoints
# ---------------------------------------------------------------------------

def calculate_shipping(request):
    """HTMX endpoint: calculates shipping estimate based on weight and transport mode."""
    if request.method == 'POST':
        form = ShippingQuoteForm(request.POST)
        if form.is_valid():
            result = form.get_quote()
        else:
            result = {'state': 'error', 'message': 'Invalid shipping parameters.'}
    else:
        result = {'state': 'idle'}
    return render(request, 'partials/_quote_result.html', result)


def track_page(request):
    """Render full page for parcel tracking."""
    return render(request, 'track.html', {
        'brand_name': 'Hutch and Go',
        'slogan': 'Your parcel, our promise.',
    })


def tracking_fragment(request):
    """HTMX endpoint: returns the live tracking timeline partial."""
    form = TrackingLookupForm(request.GET)
    tracking_number = form.cleaned_data['tracking_number'] if form.is_valid() else request.GET.get('tracking_number', '').strip()
    context = {'tracking_number': tracking_number}

    shipment = (
        Shipment.objects.filter(tracking_number__iexact=tracking_number).first()
        if tracking_number else None
    )

    if shipment is None:
        context['not_found'] = bool(tracking_number)
        return render(request, 'partials/_tracking_timeline.html', context)

    logs = list(shipment.logs.all())
    active_index = MILESTONES.index(shipment.status) if shipment.status in MILESTONES else 0

    context.update({
        'shipment': shipment,
        'logs': logs,
        'latest_log_id': logs[-1].id if logs else None,
        'milestones': [
            {
                'key': key,
                'label': MILESTONE_LABELS[key],
                'index': index,
                'done': index < active_index,
                'active': index == active_index,
            }
            for index, key in enumerate(MILESTONES)
        ],
        'progress_pct': round(active_index / (len(MILESTONES) - 1) * 100),
    })
    return render(request, 'partials/_tracking_timeline.html', context)


# ---------------------------------------------------------------------------
# HTMX Endpoints
# ---------------------------------------------------------------------------

def calculate_shipping(request):
    """HTMX endpoint: calculates shipping estimate based on weight and transport mode."""
    if request.method == 'POST':
        form = ShippingQuoteForm(request.POST)
        if form.is_valid():
            result = form.get_quote()
        else:
            result = {'state': 'error', 'message': 'Invalid shipping parameters.'}
    else:
        result = {'state': 'idle'}
    return render(request, 'partials/_quote_result.html', result)


def track_page(request):
    """Render full page for parcel tracking."""
    return render(request, 'track.html', {
        'brand_name': 'Hutch and Go',
        'slogan': 'Your parcel, our promise.',
    })


def tracking_fragment(request):
    """HTMX endpoint: returns the live tracking timeline partial."""
    form = TrackingLookupForm(request.GET)
    tracking_number = form.cleaned_data['tracking_number'] if form.is_valid() else request.GET.get('tracking_number', '').strip()
    context = {'tracking_number': tracking_number}

    shipment = (
        Shipment.objects.filter(tracking_number__iexact=tracking_number).first()
        if tracking_number else None
    )

    if shipment is None:
        context['not_found'] = bool(tracking_number)
        return render(request, 'partials/_tracking_timeline.html', context)

    logs = list(shipment.logs.all())
    active_index = MILESTONES.index(shipment.status) if shipment.status in MILESTONES else 0

    context.update({
        'shipment': shipment,
        'logs': logs,
        'latest_log_id': logs[-1].id if logs else None,
        'milestones': [
            {
                'key': key,
                'label': MILESTONE_LABELS[key],
                'index': index,
                'done': index < active_index,
                'active': index == active_index,
            }
            for index, key in enumerate(MILESTONES)
        ],
        'progress_pct': round(active_index / (len(MILESTONES) - 1) * 100),
    })
    return render(request, 'partials/_tracking_timeline.html', context)


# ---------------------------------------------------------------------------
# Practical 9: Production Deployment & Health Status Dashboard
# ---------------------------------------------------------------------------

def health_check(request):
    """JSON health check endpoint for production uptime monitoring (Practical 9)."""
    db_ok = True
    try:
        connection.ensure_connection()
    except Exception:
        db_ok = False

    return JsonResponse({
        'status': 'healthy' if db_ok else 'unhealthy',
        'service': 'Hutch and Go Courier & Parcel Tracking',
        'domain': 'Courier Service and Logistics',
        'environment': 'Production-Ready' if not settings.DEBUG else 'Development',
        'database': 'Connected' if db_ok else 'Disconnected',
        'tracked_shipments_count': Shipment.objects.count(),
        'media_storage': 'Active' if os.path.exists(settings.MEDIA_ROOT) else 'Not Initialized',
    }, status=200 if db_ok else 503)


def deployment_status(request):
    """Render the Courier Service Deployment & Operational Status Dashboard (Practical 9)."""
    db_ok = True
    try:
        connection.ensure_connection()
    except Exception:
        db_ok = False

    static_root_path = getattr(settings, 'STATIC_ROOT', None)
    static_root_exists = os.path.exists(str(static_root_path)) if static_root_path else False
    media_root_exists = os.path.exists(str(settings.MEDIA_ROOT))

    context = {
        'brand_name': 'Hutch and Go',
        'slogan': 'Your parcel, our promise.',
        'db_ok': db_ok,
        'debug_mode': settings.DEBUG,
        'static_root_exists': static_root_exists,
        'media_root_exists': media_root_exists,
        'shipment_count': Shipment.objects.count(),
        'user_count': User.objects.count(),
        'allowed_hosts': settings.ALLOWED_HOSTS,
        'wsgi_app': getattr(settings, 'WSGI_APPLICATION', 'mysite.wsgi.application'),
    }
    return render(request, 'deployment_status.html', context)