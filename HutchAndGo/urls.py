from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('login/', views.login_view, name='login'),
    path('signup/', views.signup_view, name='signup'),
    path('account/', views.account_view, name='account'),
    path('logout/', views.logout_view, name='logout'),

    # Shipment CRUD
    path('shipments/', views.shipment_list, name='shipment_list'),
    path('shipments/create/', views.shipment_create, name='shipment_create'),
    path('shipments/<int:shipment_id>/edit/', views.shipment_update, name='shipment_update'),
    path('shipments/<int:shipment_id>/delete/', views.shipment_delete, name='shipment_delete'),

    # HTMX endpoints
    path('calculate/', views.calculate_shipping, name='calculate_shipping'),
    path('track/', views.track_page, name='track_page'),
    path('track/fragment/', views.tracking_fragment, name='tracking_fragment'),

    # Practical 9: Production Deployment & Health Status Dashboard
    path('health/', views.health_check, name='health_check'),
    path('deployment/', views.deployment_status, name='deployment_status'),
]
