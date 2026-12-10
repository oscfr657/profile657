from django.core.mail import send_mail
from django.db.models import Q
from django.conf import settings
from django.http import Http404
from django.urls import reverse_lazy, reverse
from django.views.generic import CreateView
from django.shortcuts import redirect, render, get_object_or_404

from django.utils.http import url_has_allowed_host_and_scheme

from django.contrib.auth.views import LoginView
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required

from django.contrib.sites.models import Site
from django.contrib.sites.shortcuts import get_current_site

from django.contrib import messages

from urllib.parse import urlencode

from .models import PasswordDelegation, Service
from .forms import EmailUpdateForm, CustomUserCreationForm
from .utils import get_current_key
from .tokens import create_login_token, verify_login_token

try:
    from wagtail.models import Site as WagtailSite
except:
    pass


User = get_user_model()


def get_django_site(request):
    try:
        hostname = WagtailSite.find_for_request(request).hostname
        current_site = Site.objects.filter(domain__icontains=hostname).first()
    except:
        current_site = get_current_site(request)
    return current_site


def _build_magic_url(request, current_site, token: str, next_url: str = "") -> str:
    protocol = 'https' if request.is_secure() else 'http'
    base_domain = current_site.domain.split(":")
    if len(base_domain) > 1:
        host = f'{base_domain[0]}:{base_domain[1]}'
    else:
        port = request.get_port()
        host = f'{base_domain[0]}:{port}'
    path = reverse('profile657:magic_login_verify', args=[token])
    magic_url = f'{protocol}://{host}{path}'
    allowed_hosts = {request.get_host(), current_site.domain, host}
    if next_url and url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts=allowed_hosts,
        require_https=request.is_secure(),
    ):
        magic_url = f"{magic_url}?{urlencode({'next': next_url})}"
    return magic_url


class SignUpView(CreateView):
    form_class = CustomUserCreationForm
    success_url = reverse_lazy('login')
    template_name = 'profile657/signup.html'

    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(f'profile657:profile')
        PROFILE657_SIGNUP_LOCKED = getattr(settings, 'PROFILE657_SIGNUP_LOCKED', True)
        if PROFILE657_SIGNUP_LOCKED:
            current_site = get_django_site(request)
            current_key = get_current_key(current_site)
            if (
                current_key
                and current_key.invites is not None
                and current_key.invites <= 0
            ):
                messages.error(
                    request,
                    "Registration is currently closed because the invitation quota is exhausted.",
                )
                return redirect(f'{settings.LOGIN_URL}')
            if current_key:
                if current_key.password:
                    password = self.kwargs.get('password', None)
                    if password and password == current_key.password:
                        return super().get(request, *args, **kwargs)
                    else:
                        return redirect(f'{settings.LOGIN_URL}')
                else:
                    return super().get(request, *args, **kwargs)
            else:
                return redirect(f'{settings.LOGIN_URL}')
        return super().get(request, *args, **kwargs)

    def form_valid(self, form):
        current_site = get_django_site(self.request)
        current_key = get_current_key(current_site)

        if current_key and current_key.invites is not None:
            if current_key.invites <= 0:
                form.add_error(
                    None, "Unfortunately, the invitation quota has been exhausted."
                )
                return self.form_invalid(form)
            response = super().form_valid(form)
            current_key.invites -= 1
            current_key.save()
            return response
        return super().form_valid(form)


class CustomLoginView(LoginView):
    template_name = 'profile657/login.html'

    def get_context_data(self, **kwargs):
        PROFILE657_SIGNUP_LOCKED = getattr(settings, 'PROFILE657_SIGNUP_LOCKED', True)
        PROFILE657_MAGIC_LINK = getattr(settings, 'PROFILE657_MAGIC_LINK', False)
        context = super().get_context_data(**kwargs)
        is_signup_locked = True
        if PROFILE657_SIGNUP_LOCKED:
            current_site = get_django_site(self.request)
            current_key = get_current_key(current_site)
            if current_key:
                if current_key.invites is not None and current_key.invites <= 0:
                    is_signup_locked = True
                elif current_key.password:
                    is_signup_locked = True
                else:
                    is_signup_locked = False
            else:
                is_signup_locked = True
            context['is_signup_locked'] = is_signup_locked
        else:
            is_signup_locked = False
        context['is_signup_locked'] = is_signup_locked
        context['magic_link'] = PROFILE657_MAGIC_LINK
        return context

    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(f'profile657:profile')
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        if request.POST.get('action') == 'magic_link':
            username = request.POST.get('username', '').strip()
            if not username:
                messages.error(
                    request,
                    'Please enter your username or email address in the username field.',
                )
                return redirect('profile657:login')
            next_url = request.POST.get('next') or request.GET.get('next', '')
            matching_users = User.objects.filter(
                Q(email__iexact=username) | Q(username=username), is_active=True
            )
            if matching_users.count() == 1:
                user = matching_users.first()
                token = create_login_token(user.pk, next_url)
                current_site = get_django_site(request)
                magic_url = _build_magic_url(request, current_site, token, next_url)
                send_mail(
                    subject='Your time limited login link',
                    message=(
                        f'Click the link below to log in (valid for 15 minutes):\n\n'
                        f'{magic_url}'
                    ),
                    from_email=None,
                    recipient_list=[user.email],
                )
            messages.info(
                request,
                'If an active account is linked to that username or email address, a time limited login link has been sent.',
            )
            return redirect('profile657:login')
        return super().post(request, *args, **kwargs)


@login_required
def profile_view(request):
    current_site = get_django_site(request)
    services = Service.objects.filter(site=current_site, subscribers=request.user)
    delegation_on = PasswordDelegation.objects.filter(
        trusted_user=request.user
    ).exists() and getattr(settings, 'PROFILE657_PASSWORD_DELEGATION', False)
    return render(
        request,
        'profile657/profile.html',
        {'delegation_on': delegation_on, 'services': services},
    )


@login_required
def update_email_view(request):
    if request.method == 'POST':
        form = EmailUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your e-mail have been updated!")
            return redirect('profile657:update_email')
    else:
        form = EmailUpdateForm(instance=request.user)
    return render(request, 'profile657/update_email.html', {'form': form})


@login_required
def managed_users_view(request):
    if not getattr(settings, 'PROFILE657_PASSWORD_DELEGATION', False):
        raise Http404("This feature is disabled.")

    delegations = PasswordDelegation.objects.filter(trusted_user=request.user)
    return render(
        request, 'profile657/managed_users.html', {'delegations': delegations}
    )


@login_required
def reset_delegated_password_view(request, user_id):
    if not getattr(settings, 'PROFILE657_PASSWORD_DELEGATION', False):
        raise Http404("This feature is disabled.")

    delegation = get_object_or_404(
        PasswordDelegation, user_id=user_id, trusted_user=request.user
    )
    target_user = delegation.user

    if request.method == 'POST':
        form = SetPasswordForm(target_user, request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request, f"Password for {target_user.username} has been updated."
            )
            return redirect('profile657:managed_users')
    else:
        form = SetPasswordForm(target_user)

    return render(
        request,
        'profile657/reset_delegated_password.html',
        {'form': form, 'target_user': target_user},
    )


def magic_login_verify(request, token):
    if request.user.is_authenticated:
        return redirect('profile657:profile')
    user_id, next_url = verify_login_token(token)
    safe_next = (
        next_url
        if next_url
        and url_has_allowed_host_and_scheme(
            url=next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        )
        else None
    )
    if user_id is None:
        messages.error(request, 'The login link is invalid or expired.')
        return redirect('profile657:login')
    user = User.objects.filter(pk=user_id, is_active=True).first()
    if user is None:
        messages.error(request, 'The account could not be found or is inactive.')
        return redirect('profile657:login')
    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    return redirect(safe_next or 'profile657:profile')
