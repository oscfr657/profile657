from django.urls import path, re_path
from django.contrib.auth import views as auth_views

from .forms import DynamicDomainPasswordResetForm
from .views import (
    SignUpView,
    CustomLoginView,
    profile_view,
    update_email_view,
    managed_users_view,
    reset_delegated_password_view,
    magic_login_verify,
)

app_name = 'profile657'

urlpatterns = [
    path('signup/', SignUpView.as_view(), name='signup'),
    re_path(
        r'signup/(?P<password>[a-zA-Z0-9-]*)/$', SignUpView.as_view(), name='signup'
    ),
    path('login/', CustomLoginView.as_view(), name='login'),
    path(
        'login/magic/<str:token>/',
        magic_login_verify,
        name='magic_login_verify',
    ),
    path('profile/', profile_view, name='profile'),
    path('update-email/', update_email_view, name='update_email'),
    path('managed-users/', managed_users_view, name='managed_users'),
    path(
        'managed-users/<int:user_id>/reset-password/',
        reset_delegated_password_view,
        name='reset_delegated_password',
    ),
    path(
        'password_reset/',
        auth_views.PasswordResetView.as_view(
            template_name='profile657/password_reset_form.html',
            form_class=DynamicDomainPasswordResetForm,
        ),
        name='password_reset',
    ),
    path(
        'password_reset/done/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='profile657/password_reset_done.html'
        ),
        name='password_reset_done',
    ),
    path(
        'reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='profile657/password_reset_confirm.html'
        ),
        name='password_reset_confirm',
    ),
    path(
        'reset/done/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='profile657/password_reset_complete.html'
        ),
        name='password_reset_complete',
    ),
    path(
        'logout/',
        auth_views.LogoutView.as_view(template_name='profile657/logged_out.html'),
        name='logout',
    ),
]
