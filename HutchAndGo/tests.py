from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from HutchAndGo.models import Shipment

class AuthWorkflowTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.signup_url = reverse('signup')
        self.login_url = reverse('login')
        self.account_url = reverse('account')
        self.logout_url = reverse('logout')

    def test_signup_creates_user_visible_in_admin(self):
        """When an account is created, it is saved in User model (showing in Django Admin)."""
        response = self.client.post(self.signup_url, {
            'name': 'Alice Smith',
            'email': 'alice@example.com',
            'username': 'alicesmith',
            'password': 'SecurePassword123!',
            'confirm-password': 'SecurePassword123!',
        })
        # Should redirect to login page
        self.assertRedirects(response, self.login_url)

        # Check user exists in Django auth system (which Django Admin uses)
        user = User.objects.filter(username='alicesmith').first()
        self.assertIsNotNone(user)
        self.assertEqual(user.email, 'alice@example.com')
        self.assertEqual(user.first_name, 'Alice')
        self.assertEqual(user.last_name, 'Smith')
        self.assertTrue(user.check_password('SecurePassword123!'))

    def test_signup_password_mismatch(self):
        """Signup fails gracefully when passwords do not match."""
        response = self.client.post(self.signup_url, {
            'name': 'Bob Jones',
            'email': 'bob@example.com',
            'username': 'bobjones',
            'password': 'Password123!',
            'confirm-password': 'DifferentPassword123!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Passwords do not match.')
        self.assertFalse(User.objects.filter(username='bobjones').exists())

    def test_signup_duplicate_username(self):
        """Signup rejects duplicate usernames."""
        User.objects.create_user(username='existinguser', email='first@example.com', password='Password123!')
        response = self.client.post(self.signup_url, {
            'name': 'Second User',
            'email': 'second@example.com',
            'username': 'existinguser',
            'password': 'Password123!',
            'confirm-password': 'Password123!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already taken')

    def test_login_with_username_and_redirect_to_account_homepage(self):
        """User logs in with credentials and is redirected to their created account homepage."""
        User.objects.create_user(
            username='charlie',
            email='charlie@example.com',
            password='CharliePassword123!',
            first_name='Charlie',
            last_name='Brown'
        )

        response = self.client.post(self.login_url, {
            'username': 'charlie',
            'password': 'CharliePassword123!',
        })
        # Verifies redirection to the created account homepage
        self.assertRedirects(response, self.account_url)

        # Follow redirect and verify account homepage renders user details
        account_response = self.client.get(self.account_url)
        self.assertEqual(account_response.status_code, 200)
        self.assertContains(account_response, 'charlie')
        self.assertContains(account_response, 'Charlie Brown')
        self.assertContains(account_response, 'charlie@example.com')

    def test_login_with_email_and_redirect_to_account_homepage(self):
        """User can log in using their email address as well."""
        User.objects.create_user(
            username='diana',
            email='diana@example.com',
            password='DianaPassword123!',
            first_name='Diana'
        )

        response = self.client.post(self.login_url, {
            'username': 'diana@example.com',
            'password': 'DianaPassword123!',
        })
        self.assertRedirects(response, self.account_url)

    def test_login_invalid_credentials(self):
        """Login fails with invalid credentials and renders an error."""
        User.objects.create_user(username='elena', email='elena@example.com', password='Password123!')
        response = self.client.post(self.login_url, {
            'username': 'elena',
            'password': 'WrongPassword123!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid username/email or password.')

    def test_account_requires_authentication(self):
        """Unauthenticated user accessing account homepage is redirected to login."""
        response = self.client.get(self.account_url)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(self.login_url))

    def test_logout(self):
        """User can log out and is redirected to login."""
        user = User.objects.create_user(username='frank', email='frank@example.com', password='Password123!')
        self.client.force_login(user)

        response = self.client.get(self.logout_url)
        self.assertRedirects(response, self.login_url)

        # After logout, accessing account redirects to login
        account_response = self.client.get(self.account_url)
        self.assertEqual(account_response.status_code, 302)

    def test_simple_delivery_calculation_domestic_road(self):
        """Domestic Road delivery: Rs.50 base (up to 0.5kg) + Rs.50/kg."""
        from HutchAndGo.services import quote_shipping
        res = quote_shipping(weight_raw='0.5', transport_mode='Road', destination_country='India')
        self.assertEqual(res['state'], 'success')
        self.assertEqual(res['cost'], 50.0)

    def test_dtdc_australia_250gm_starts_at_3000(self):
        """DTDC rule: sending 250 gm parcel to Australia via Air starts from ₹3,000."""
        from HutchAndGo.services import quote_shipping
        res = quote_shipping(
            sender_city='Mumbai',
            sender_pincode='400001',
            destination_city='Sydney',
            destination_pincode='2000',
            destination_country='Australia',
            weight_raw='250 gm',
            transport_mode='Air',
        )
        self.assertEqual(res['state'], 'success')
        self.assertEqual(res['cost'], 3000.0)
        self.assertEqual(res['weight'], 0.25)

    def test_dtdc_australia_0_25kg_starts_at_3000(self):
        """DTDC rule: 0.25 kg to Australia via Air calculates ₹3,000."""
        from HutchAndGo.services import quote_shipping
        res = quote_shipping(
            sender_city='Delhi',
            sender_pincode='110001',
            destination_city='Melbourne',
            destination_pincode='3000',
            destination_country='Australia',
            weight_raw='0.25',
            weight_unit='kg',
            transport_mode='Air',
        )
        self.assertEqual(res['state'], 'success')
        self.assertEqual(res['cost'], 3000.0)

    def test_shipment_model_city_and_pincode_fields(self):
        """Shipment model stores sender_city, sender_pincode, destination_city, destination_pincode."""
        shipment = Shipment.objects.create(
            tracking_number='HNG-TEST-001',
            sender_name='Rajesh Kumar',
            sender_city='Bengaluru',
            sender_pincode='560001',
            recipient_name='John Doe',
            destination='Sydney, Australia',
            destination_city='Sydney',
            destination_pincode='2000',
            destination_country='Australia',
            transport_mode='Air',
            weight_kg=0.25,
        )
        shipment.compute_quote()
        self.assertEqual(shipment.sender_city, 'Bengaluru')
        self.assertEqual(shipment.sender_pincode, '560001')
        self.assertEqual(shipment.destination_city, 'Sydney')
        self.assertEqual(shipment.destination_pincode, '2000')
        self.assertEqual(float(shipment.quoted_cost), 3000.0)
        self.assertTrue(shipment.is_cross_border)

    def test_htmx_calculate_shipping_endpoint_australia(self):
        """HTMX calculate_shipping endpoint returns HTML partial with ₹3000 for 250 gm to Australia."""
        calc_url = reverse('calculate_shipping')
        response = self.client.post(calc_url, {
            'sender_city': 'Mumbai',
            'sender_pincode': '400001',
            'destination_city': 'Sydney',
            'destination_pincode': '2000',
            'destination_country': 'Australia',
            'weight': '250',
            'weight_unit': 'gm',
            'transport_mode': 'Air',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '3000.00')
        self.assertContains(response, 'Australia')
        self.assertContains(response, 'Air Express')


    def test_shipment_form_valid_and_crud(self):
        """Test ShipmentForm validation and CRUD views."""
        from HutchAndGo.forms import ShipmentForm

        user = User.objects.create_user(username='staffuser', password='Password123!')
        self.client.force_login(user)

        # Form validation
        form = ShipmentForm(data={
            'tracking_number': 'HNG-FORM-001',
            'sender_name': 'Sender One',
            'recipient_name': 'Receiver One',
            'destination': 'New York, USA',
            'transport_mode': 'Air',
            'service_type': 'Express Delivery',
            'status': 'Pending',
            'weight_kg': 2.0,
        })
        self.assertTrue(form.is_valid(), form.errors)
        shipment = form.save()
        self.assertEqual(shipment.tracking_number, 'HNG-FORM-001')

        # View: shipment_create
        create_url = reverse('shipment_create')
        res_create = self.client.post(create_url, {
            'tracking_number': 'HNG-FORM-002',
            'sender_name': 'Sender Two',
            'recipient_name': 'Receiver Two',
            'destination': 'Toronto, Canada',
            'transport_mode': 'Road',
            'service_type': 'Standard Delivery',
            'status': 'Pending',
            'weight_kg': 1.5,
        })
        self.assertRedirects(res_create, reverse('shipment_list'))
        created_shipment = Shipment.objects.filter(tracking_number='HNG-FORM-002').first()
        self.assertIsNotNone(created_shipment)

        # View: shipment_update
        update_url = reverse('shipment_update', args=[created_shipment.id])
        res_update = self.client.post(update_url, {
            'tracking_number': 'HNG-FORM-002',
            'sender_name': 'Sender Two Updated',
            'recipient_name': 'Receiver Two',
            'destination': 'Toronto, Canada',
            'transport_mode': 'Road',
            'service_type': 'Standard Delivery',
            'status': 'In Transit',
            'weight_kg': 1.5,
        })
        self.assertRedirects(res_update, reverse('shipment_list'))
        created_shipment.refresh_from_db()
        self.assertEqual(created_shipment.sender_name, 'Sender Two Updated')
        self.assertEqual(created_shipment.status, 'In Transit')

        # View: shipment_delete
        delete_url = reverse('shipment_delete', args=[created_shipment.id])
        res_delete = self.client.post(delete_url)
        self.assertRedirects(res_delete, reverse('shipment_list'))
        self.assertFalse(Shipment.objects.filter(id=created_shipment.id).exists())


    def test_tracking_fragment_rendering(self):
        """Test tracking_fragment HTMX partial rendering for empty, found, and not-found states."""
        tracking_url = reverse('tracking_fragment')

        # Empty state
        res_empty = self.client.get(tracking_url)
        self.assertEqual(res_empty.status_code, 200)
        self.assertContains(res_empty, 'Track your parcel')

        # Not found state
        res_not_found = self.client.get(tracking_url, {'tracking_number': 'NONEXISTENT'})
        self.assertEqual(res_not_found.status_code, 200)
        self.assertContains(res_not_found, 'Parcel not found')

        # Existing shipment state
        shipment = Shipment.objects.create(
            tracking_number='HNG-TRACK-001',
            sender_name='Origin Shipper',
            sender_city='Delhi',
            recipient_name='Destination Recipient',
            destination='Mumbai',
            destination_city='Mumbai',
            transport_mode='Air',
            status='In Transit',
            current_location='Jaipur Sorting Facility',
            weight_kg=1.5,
        )
        res_found = self.client.get(tracking_url, {'tracking_number': 'HNG-TRACK-001'})
        self.assertEqual(res_found.status_code, 200)
        self.assertContains(res_found, 'HNG-TRACK-001')
        self.assertContains(res_found, 'Jaipur Sorting Facility')
        self.assertContains(res_found, 'progress-fill')
        self.assertContains(res_found, 'Air Express')


    def test_user_profile_default_image(self):
        """A new user has a UserProfile with the generic default avatar image URL."""
        from HutchAndGo.models import UserProfile
        user = User.objects.create_user(username='avataruser', password='Password123!')
        profile, _ = UserProfile.objects.get_or_create(user=user)
        self.assertIn('default-avatar', profile.image_url)

    def test_profile_picture_upload_success(self):
        """User can upload a valid image (PNG/JPG) within 2MB limit."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        from HutchAndGo.models import UserProfile

        user = User.objects.create_user(username='uploaduser', password='Password123!')
        self.client.force_login(user)

        # Valid 1x1 PNG image bytes generated with PIL
        image_content = (
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
            b'\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc``\xf8\x0f\x00\x01\x03\x01\x00\x08\x89\xc2\xec\x00\x00\x00\x00IEND\xaeB`\x82'
        )
        test_image = SimpleUploadedFile('my_pic.png', image_content, content_type='image/png')

        response = self.client.post(self.account_url, {
            'action': 'upload_picture',
            'profile_picture': test_image,
        })
        self.assertRedirects(response, self.account_url)

        profile = UserProfile.objects.get(user=user)
        self.assertTrue(bool(profile.profile_picture))
        self.assertIn('my_pic', profile.profile_picture.name)

        # Clean up uploaded test file
        if profile.profile_picture:
            profile.profile_picture.delete(save=False)

    def test_profile_picture_invalid_extension_rejected(self):
        """Uploading non-image files (.pdf, .txt) is rejected with error."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        from HutchAndGo.forms import ProfilePictureForm
        from HutchAndGo.models import UserProfile

        user = User.objects.create_user(username='badextuser', password='Password123!')
        profile, _ = UserProfile.objects.get_or_create(user=user)

        bad_file = SimpleUploadedFile('document.pdf', b'sample pdf content', content_type='application/pdf')
        form = ProfilePictureForm(data={}, files={'profile_picture': bad_file}, instance=profile)

        self.assertFalse(form.is_valid())
        self.assertIn('Only JPG, JPEG, PNG, and WEBP', str(form.errors))

    def test_profile_picture_exceeding_size_limit_rejected(self):
        """Uploading an image larger than 2MB is rejected."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        from HutchAndGo.forms import ProfilePictureForm
        from HutchAndGo.models import UserProfile

        user = User.objects.create_user(username='bigfileuser', password='Password123!')
        profile, _ = UserProfile.objects.get_or_create(user=user)

        large_content = b'a' * (3 * 1024 * 1024)
        large_image = SimpleUploadedFile('large.jpg', large_content, content_type='image/jpeg')
        form = ProfilePictureForm(data={}, files={'profile_picture': large_image}, instance=profile)

        self.assertFalse(form.is_valid())
        self.assertIn('cannot exceed 2MB', str(form.errors))

    def test_profile_picture_removal(self):
        """User can remove their custom profile picture and revert to default."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        from HutchAndGo.models import UserProfile

        user = User.objects.create_user(username='removeuser', password='Password123!')
        profile, _ = UserProfile.objects.get_or_create(user=user)

        image_content = (
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
            b'\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc``\xf8\x0f\x00\x01\x03\x01\x00\x08\x89\xc2\xec\x00\x00\x00\x00IEND\xaeB`\x82'
        )
        profile.profile_picture = SimpleUploadedFile('to_remove.png', image_content, content_type='image/png')
        profile.save()

        self.client.force_login(user)
        response = self.client.post(self.account_url, {'action': 'remove_picture'})
        self.assertRedirects(response, self.account_url)

        profile.refresh_from_db()
        self.assertFalse(bool(profile.profile_picture))
        self.assertIn('default-avatar', profile.image_url)

    def test_account_view_full_name_fallback_to_username(self):
        """When user full name is empty (like admin), account page falls back to username."""
        admin_user = User.objects.create_superuser(
            username='adminboss',
            email='admin@example.com',
            password='Password123!',
        )
        self.client.force_login(admin_user)
        response = self.client.get(self.account_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['display_name'], 'adminboss')
        self.assertContains(response, 'Welcome to Your Account, adminboss!')
        self.assertContains(response, 'adminboss</h3>')

    def test_account_view_full_name_displayed_for_named_user(self):
        """When user provides first and last name, account page displays full name."""
        named_user = User.objects.create_user(
            username='jdoe',
            email='jdoe@example.com',
            password='Password123!',
            first_name='John',
            last_name='Doe',
        )
        self.client.force_login(named_user)
        response = self.client.get(self.account_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['display_name'], 'John Doe')
        self.assertContains(response, 'Welcome to Your Account, John Doe!')
        self.assertContains(response, 'John Doe</h3>')

    def test_testimonial_avatar_preserved_in_homepage(self):
        """Verify What Our Customers Say testimonial still uses avatar.png."""
        response = self.client.get(reverse('index'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'images/avatar.png')
        self.assertContains(response, 'What Our Customers Say')

    # -----------------------------------------------------------------------
    # Practical 8: Pagination Unit Tests
    # -----------------------------------------------------------------------

    def test_shipment_list_pagination_default(self):
        """Practical 8: shipment_list paginates records with 5 items per page by default."""
        user = User.objects.create_user(username='paguser1', password='Password123!')
        self.client.force_login(user)

        # Create 12 shipments to test multi-page distribution
        for i in range(12):
            Shipment.objects.create(
                tracking_number=f'PAG-TEST-{i:03d}',
                sender_name=f'Sender {i}',
                recipient_name=f'Recipient {i}',
                destination='Delhi, India',
                destination_country='India',
                transport_mode='Road',
                service_type='Standard Delivery',
                status='In Transit',
            )

        url = reverse('shipment_list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

        # Context checks
        self.assertIn('page_obj', response.context)
        page_obj = response.context['page_obj']
        self.assertEqual(len(page_obj.object_list), 5)
        self.assertEqual(page_obj.number, 1)
        self.assertTrue(page_obj.has_next())
        self.assertFalse(page_obj.has_previous())

        # HTML checks: check for pagination controls
        self.assertContains(response, 'Page <strong>1</strong> of')
        self.assertContains(response, 'Next &rsaquo;')

    def test_shipment_list_pagination_second_page(self):
        """Practical 8: Requesting ?page=2 delivers the second page of shipments."""
        user = User.objects.create_user(username='paguser2', password='Password123!')
        self.client.force_login(user)

        for i in range(12):
            Shipment.objects.create(
                tracking_number=f'PAG-PAGE2-{i:03d}',
                sender_name=f'Sender {i}',
                recipient_name=f'Recipient {i}',
                destination='Mumbai, India',
                destination_country='India',
                transport_mode='Air',
                service_type='Express Delivery',
                status='Pending',
            )

        url = reverse('shipment_list') + '?page=2'
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

        page_obj = response.context['page_obj']
        self.assertEqual(page_obj.number, 2)
        self.assertTrue(page_obj.has_previous())
        self.assertContains(response, '&lsaquo; Prev')

    def test_shipment_list_pagination_invalid_page_fallback(self):
        """Practical 8: Non-integer page query parameter gracefully falls back to page 1."""
        user = User.objects.create_user(username='paguser3', password='Password123!')
        self.client.force_login(user)

        url = reverse('shipment_list') + '?page=not-a-number'
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['page_obj'].number, 1)

    def test_shipment_list_pagination_out_of_bounds_fallback(self):
        """Practical 8: Out-of-range page number gracefully falls back to the last page."""
        user = User.objects.create_user(username='paguser4', password='Password123!')
        self.client.force_login(user)

        url = reverse('shipment_list') + '?page=99999'
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        page_obj = response.context['page_obj']
        self.assertEqual(page_obj.number, page_obj.paginator.num_pages)

    def test_shipment_list_custom_per_page(self):
        """Practical 8: ?per_page=3 changes page chunk size dynamically."""
        user = User.objects.create_user(username='paguser5', password='Password123!')
        self.client.force_login(user)

        for i in range(7):
            Shipment.objects.create(
                tracking_number=f'PAG-CUSTOM-{i:03d}',
                sender_name=f'Sender {i}',
                recipient_name=f'Recipient {i}',
                destination='Kolkata, India',
                destination_country='India',
                transport_mode='Road',
                status='Delivered',
            )

        url = reverse('shipment_list') + '?per_page=3'
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['page_obj'].object_list), 3)
        self.assertEqual(response.context['per_page'], 3)

    # -----------------------------------------------------------------------
    # Practical 9: Production Deployment & Health Status Unit Tests
    # -----------------------------------------------------------------------

    def test_health_check_json_endpoint(self):
        """Practical 9: /health/ returns 200 with healthy JSON diagnostic metrics."""
        url = reverse('health_check')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get('status'), 'healthy')
        self.assertIn('Hutch and Go', data.get('service', ''))
        self.assertEqual(data.get('database'), 'Connected')
        self.assertIn('tracked_shipments_count', data)

    def test_deployment_status_page(self):
        """Practical 9: /deployment/ renders the Courier Service Deployment Dashboard."""
        url = reverse('deployment_status')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Production Deployment Status')
        self.assertContains(response, 'Courier &amp; Logistics')
        self.assertContains(response, 'Operational &amp; Healthy')
        self.assertIn('shipment_count', response.context)
        self.assertIn('wsgi_app', response.context)

    def test_production_static_root_configured(self):
        """Practical 9: STATIC_ROOT is configured for production collectstatic."""
        from django.conf import settings
        self.assertTrue(hasattr(settings, 'STATIC_ROOT'))
        self.assertTrue(bool(settings.STATIC_ROOT))

    def test_production_allowed_hosts_configured(self):
        """Practical 9: ALLOWED_HOSTS is configured with localhost and cloud domains."""
        from django.conf import settings
        self.assertIn('localhost', settings.ALLOWED_HOSTS)
        self.assertIn('127.0.0.1', settings.ALLOWED_HOSTS)
        self.assertTrue(any('.onrender.com' in h or '*' in h for h in settings.ALLOWED_HOSTS))
