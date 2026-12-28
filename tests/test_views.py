from datetime import timedelta
from unittest.mock import patch

from django.contrib.sites.models import Site
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth import get_user_model

from profile657.models import Key, PasswordDelegation
from profile657.tokens import create_login_token

User = get_user_model()


class AuthenticationViewsTest(TestCase):
    def setUp(self):
        self.signup_url = reverse('profile657:signup')
        self.login_url = reverse('profile657:login')

        self.username = 'testuser'
        self.email = 'testuser@example.com'
        self.password = 'SuperSecretPassword123!'

        self.user = User.objects.create_user(
            username='existinguser',
            email='existing@example.com',
            password=self.password,
        )

    @override_settings(PROFILE657_SIGNUP_LOCKED=False)
    def test_signup_view_get(self):
        """Tests that the registration page loads correctly (HTTP 200)."""
        response = self.client.get(self.signup_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'profile657/signup.html')

    @override_settings(PROFILE657_SIGNUP_LOCKED=False)
    def test_signup_view_post_success(self):
        """Tests that a new user is created when the form is filled out correctly."""
        data = {
            'username': self.username,
            'email': self.email,
            'password1': self.password,
            'password2': self.password,
        }
        response = self.client.post(self.signup_url, data)
        user_exists = User.objects.filter(username=self.username).exists()
        self.assertTrue(user_exists)
        self.assertEqual(response.status_code, 302)

    @override_settings(PROFILE657_SIGNUP_LOCKED=False)
    def test_signup_view_post_missing_email(self):
        """Tests that registration fails if the required email field is missing/blank."""
        data = {
            'username': 'noemailuser',
            'email': '',  # Invalid: blank email
            'password1': self.password,
            'password2': self.password,
        }
        response = self.client.post(self.signup_url, data)
        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context['form'], 'email', 'This field is required.'
        )
        self.assertTemplateUsed(response, 'profile657/signup.html')
        user_exists = User.objects.filter(username='noemailuser').exists()
        self.assertFalse(user_exists)

    @override_settings(PROFILE657_SIGNUP_LOCKED=False)
    def test_signup_view_post_invalid_data(self):
        """Tests that no user is created if the form is invalid (e.g. no password)."""
        data = {
            'username': 'newuser',
            'email': 'newuser@example.com',
            'password1': '',  # Invalid: blank password
        }
        response = self.client.post(self.signup_url, data)
        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context['form'], 'password1', 'This field is required.'
        )
        self.assertTemplateUsed(response, 'profile657/signup.html')
        user_exists = User.objects.filter(username='newuser').exists()
        self.assertFalse(user_exists)

    def test_login_view_get(self):
        """Tests that the login page loads correctly (HTTP 200)."""
        response = self.client.get(self.login_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'profile657/login.html')

    def test_login_view_post_success(self):
        """Tests login with correct credentials."""
        data = {'username': 'existinguser', 'password': self.password}
        response = self.client.post(self.login_url, data)
        self.assertEqual(response.status_code, 302)
        # Verify that the user is actually logged into the session
        # Django saves the user's ID in the session during the '_auth_user_id'
        self.assertEqual(str(self.client.session['_auth_user_id']), str(self.user.pk))

    def test_login_view_post_failure(self):
        """Testing login with the wrong password."""
        data = {'username': 'existinguser', 'password': 'WrongPassword!'}
        response = self.client.post(self.login_url, data)
        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context['form'],
            None,
            'Please enter a correct username and password. Note that both fields may be case-sensitive.',
        )
        self.assertTemplateUsed(response, 'profile657/login.html')

        # Verify that the user is NOT logged in
        self.assertNotIn('_auth_user_id', self.client.session)


class UpdateEmailTests(TestCase):
    def setUp(self):
        self.update_email_url = reverse('profile657:update_email')
        self.password = 'SuperSecret123!'
        self.user = User.objects.create_user(
            username='testuser', email='old@example.com', password=self.password
        )
        self.other_user = User.objects.create_user(
            username='otheruser',
            email='taken@example.com',
            password='AnotherPassword123!',
        )

    def test_update_email_view_requires_login(self):
        """Tests that you have to be logged in to reach the view."""
        response = self.client.get(self.update_email_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_update_email_view_get(self):
        """Tests that logged-in users can load the page correctly."""
        self.client.login(username='testuser', password=self.password)
        response = self.client.get(self.update_email_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'profile657/update_email.html')

    def test_update_email_success(self):
        """Trying to change the email address to a valid and available one."""
        self.client.login(username='testuser', password=self.password)
        data = {'email': 'new_awesome_email@example.com'}
        response = self.client.post(self.update_email_url, data)
        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'new_awesome_email@example.com')

    def test_update_email_taken(self):
        """Tests that you can't switch to an email that's already in use."""
        self.client.login(username='testuser', password=self.password)
        data = {'email': 'taken@example.com'}
        response = self.client.post(self.update_email_url, data)
        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context['form'], 'email', 'The e-mailadress is wrong.'
        )
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'old@example.com')


class PasswordDelegationTests(TestCase):
    def setUp(self):
        self.signup_url = reverse('profile657:signup')
        self.managed_users_url = reverse('profile657:managed_users')

        self.manager_password = 'ManagerPassword123!'
        self.manager = User.objects.create_user(
            username='manageruser',
            email='manager@example.com',
            password=self.manager_password,
        )

        self.other_user = User.objects.create_user(
            username='otheruser',
            email='other@example.com',
            password='OtherPassword123!',
        )

    @override_settings(
        PROFILE657_PASSWORD_DELEGATION=True, PROFILE657_SIGNUP_LOCKED=False
    )
    def test_signup_with_valid_trusted_manager_email(self):
        """Tests that a delegation is created when signing up with a valid manager email."""
        data = {
            'username': 'newsubuser',
            'email': 'newsub@example.com',
            'password1': 'SubPassword123!',
            'password2': 'SubPassword123!',
            'trusted_manager_email': self.manager.email,
        }
        response = self.client.post(self.signup_url, data)
        self.assertEqual(response.status_code, 302)
        new_user = User.objects.get(username='newsubuser')
        delegation_exists = PasswordDelegation.objects.filter(
            user=new_user, trusted_user=self.manager
        ).exists()
        self.assertTrue(delegation_exists)

    @override_settings(
        PROFILE657_PASSWORD_DELEGATION=True, PROFILE657_SIGNUP_LOCKED=False
    )
    def test_signup_with_non_existing_trusted_manager_email(self):
        """Tests that sign up fails if the provided manager email does not exist."""
        data = {
            'username': 'newsubuser',
            'email': 'newsub@example.com',
            'password1': 'SubPassword123!',
            'password2': 'SubPassword123!',
            'trusted_manager_email': 'nonexistent@example.com',
        }
        response = self.client.post(self.signup_url, data)
        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context['form'],
            'trusted_manager_email',
            'No user was found with this email address.',
        )
        self.assertFalse(User.objects.filter(username='newsubuser').exists())

    @override_settings(
        PROFILE657_PASSWORD_DELEGATION=False, PROFILE657_SIGNUP_LOCKED=False
    )
    def test_signup_when_delegation_disabled(self):
        """Tests that the delegation field is ignored and no delegation is created when disabled in settings."""
        data = {
            'username': 'newsubuser',
            'email': 'newsub@example.com',
            'password1': 'SubPassword123!',
            'password2': 'SubPassword123!',
            'trusted_manager_email': self.manager.email,
        }
        response = self.client.post(self.signup_url, data)
        self.assertEqual(response.status_code, 302)
        new_user = User.objects.get(username='newsubuser')
        self.assertFalse(PasswordDelegation.objects.filter(user=new_user).exists())

    # ------------------------------------------------------------------
    # Tests for Views (Managing Users & Password Reset)
    # ------------------------------------------------------------------

    @override_settings(PROFILE657_PASSWORD_DELEGATION=True)
    def test_managed_users_view_authenticated(self):
        """Tests that a logged in manager can view their list of managed users."""
        sub_user = User.objects.create_user(
            username='subuser', email='subuser@example.com', password='SubPassword123!'
        )
        PasswordDelegation.objects.create(user=sub_user, trusted_user=self.manager)

        self.client.login(username='manageruser', password=self.manager_password)

        response = self.client.get(self.managed_users_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'profile657/managed_users.html')
        self.assertContains(response, 'subuser')

    @override_settings(PROFILE657_PASSWORD_DELEGATION=True)
    def test_reset_delegated_password_success(self):
        """Tests that a manager can reset the password for a delegated user."""
        sub_user = User.objects.create_user(
            username='subuser', email='subuser@example.com', password='OldPassword123!'
        )
        PasswordDelegation.objects.create(user=sub_user, trusted_user=self.manager)

        self.client.login(username='manageruser', password=self.manager_password)

        reset_url = reverse(
            'profile657:reset_delegated_password', kwargs={'user_id': sub_user.id}
        )

        new_password = 'BrandNewPassword123!'
        data = {
            'new_password1': new_password,
            'new_password2': new_password,
        }
        response = self.client.post(reset_url, data)

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, self.managed_users_url)

        sub_login_success = self.client.login(username='subuser', password=new_password)
        self.assertTrue(sub_login_success)

    @override_settings(PROFILE657_PASSWORD_DELEGATION=True)
    def test_reset_delegated_password_unauthorized(self):
        """Tests that a user cannot reset password for someone who hasn't delegated to them."""
        sub_user = User.objects.create_user(
            username='subuser', email='subuser@example.com', password='Password123!'
        )
        PasswordDelegation.objects.create(user=sub_user, trusted_user=self.manager)

        self.client.login(username='otheruser', password='OtherPassword123!')

        reset_url = reverse(
            'profile657:reset_delegated_password', kwargs={'user_id': sub_user.id}
        )
        response = self.client.get(reset_url)

        self.assertEqual(response.status_code, 404)

    @override_settings(PROFILE657_PASSWORD_DELEGATION=False)
    def test_views_return_404_when_disabled(self):
        """Tests that delegation views return 404 HTTP status when the setting is False."""
        self.client.login(username='manageruser', password=self.manager_password)

        response = self.client.get(self.managed_users_url)
        self.assertEqual(response.status_code, 404)

        reset_url = reverse(
            'profile657:reset_delegated_password',
            kwargs={'user_id': self.other_user.id},
        )
        response = self.client.get(reset_url)
        self.assertEqual(response.status_code, 404)


class MagicLoginVerifyTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='magicuser',
            email='magic@example.com',
            password='MagicPassword123!',
        )

    def verify(self, token):
        return self.client.get(
            reverse('profile657:magic_login_verify', args=[token]), follow=True
        )

    def test_invalid_token_redirects_to_login(self):
        """Tests that an invalid link shows an error instead of a server error."""
        response = self.verify('invalid-token')
        self.assertRedirects(response, reverse('profile657:login'))
        self.assertContains(response, 'The login link is invalid or expired.')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_expired_token_redirects_to_login(self):
        """Tests that an expired link shows an error and does not log the user in."""
        token = create_login_token(self.user.pk)
        with patch('profile657.tokens.MAX_AGE_SECONDS', -1):
            response = self.verify(token)
        self.assertRedirects(response, reverse('profile657:login'))
        self.assertContains(response, 'The login link is invalid or expired.')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_valid_token_logs_in(self):
        """Tests that a valid link still logs the user in."""
        response = self.verify(create_login_token(self.user.pk))
        self.assertRedirects(response, reverse('profile657:profile'))
        self.assertEqual(str(self.client.session['_auth_user_id']), str(self.user.pk))


@override_settings(PROFILE657_SIGNUP_LOCKED=True)
class LockedSignupPostTest(TestCase):
    """Tests that a direct POST obeys the same lock as the signup page."""

    def setUp(self):
        self.signup_url = reverse('profile657:signup')
        self.login_url = reverse('profile657:login')
        self.site = Site.objects.create(domain='signup.test', name='signup.test')
        patcher = patch('profile657.views.get_django_site', return_value=self.site)
        patcher.start()
        self.addCleanup(patcher.stop)

    def create_key(self, **kwargs):
        kwargs.setdefault('startdate', timezone.now() - timedelta(days=1))
        return Key.objects.create(site=self.site, **kwargs)

    def post(self, url=None):
        data = {
            'username': 'directpost',
            'email': 'directpost@example.com',
            'password1': 'SuperSecretPassword123!',
            'password2': 'SuperSecretPassword123!',
        }
        return self.client.post(url or self.signup_url, data)

    def assert_signup(self, response, created):
        self.assertRedirects(response, self.login_url)
        self.assertEqual(User.objects.filter(username='directpost').exists(), created)

    def test_post_without_key_is_rejected(self):
        self.assert_signup(self.post(), created=False)

    def test_post_with_expired_key_is_rejected(self):
        self.create_key(enddate=timezone.now() - timedelta(hours=1))
        self.assert_signup(self.post(), created=False)

    def test_post_without_key_password_is_rejected(self):
        self.create_key(password='secret')
        self.assert_signup(self.post(), created=False)

    def test_post_with_wrong_key_password_is_rejected(self):
        self.create_key(password='secret')
        url = reverse('profile657:signup', kwargs={'password': 'wrong'})
        self.assert_signup(self.post(url), created=False)

    def test_post_with_exhausted_invites_is_rejected(self):
        self.create_key(invites=0)
        self.assert_signup(self.post(), created=False)

    def test_post_with_correct_key_password_creates_user(self):
        self.create_key(password='secret')
        url = reverse('profile657:signup', kwargs={'password': 'secret'})
        self.assert_signup(self.post(url), created=True)

    def test_post_with_open_key_creates_user_and_uses_invite(self):
        key = self.create_key(invites=2)
        self.assert_signup(self.post(), created=True)
        key.refresh_from_db()
        self.assertEqual(key.invites, 1)


@override_settings(PROFILE657_SIGNUP_LOCKED=False, PROFILE657_PASSWORD_DELEGATION=True)
class CancelButtonTest(TestCase):
    """Tests that Cancel is a plain button that does not submit the form."""

    def assert_cancel_does_not_submit(self, url):
        self.assertContains(
            self.client.get(url),
            '<button type="button" onclick="window.history.back()">Cancel</button>',
            html=True,
        )

    def test_anonymous_pages(self):
        for name in ('signup', 'password_reset'):
            with self.subTest(name):
                self.assert_cancel_does_not_submit(reverse(f'profile657:{name}'))

    def test_logged_in_pages(self):
        manager = User.objects.create_user(username='cancelmanager')
        managed = User.objects.create_user(username='cancelmanaged')
        PasswordDelegation.objects.create(user=managed, trusted_user=manager)
        self.client.force_login(manager)
        for url in (
            reverse('profile657:update_email'),
            reverse('profile657:reset_delegated_password', args=[managed.pk]),
        ):
            with self.subTest(url):
                self.assert_cancel_does_not_submit(url)
