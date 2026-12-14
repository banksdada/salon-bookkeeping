import logging

from django.contrib.auth.models import User
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core.mail import EmailMultiAlternatives
from django.shortcuts import render
from django.templatetags.static import static
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.generic import TemplateView

logger = logging.getLogger(__name__)


class EmailConfirmationTokenGenerator(PasswordResetTokenGenerator):
    """Django's token generator with its own salt.

    The separate salt stops password-reset tokens being accepted as
    confirmation tokens. Links are made single-use by confirm_email() stamping
    last_login on activation, which is part of the token hash, so a used link
    cannot re-activate an account that was later suspended.
    """

    key_salt = 'apps.frontend.email_confirmation'


email_confirmation_token_generator = EmailConfirmationTokenGenerator()


def send_confirmation_email(request, user):
    # Per-email 10-min cooldown + global daily mail cap (global_test.md
    # #1): when limited, log and skip silently — the caller still shows
    # the check-your-email page either way.
    from django.core.cache import cache

    from apps.core.mail_guard import DailyMailCap

    cooldown_key = f"confirm-mail-cooldown:{user.pk}"
    if cache.get(cooldown_key):
        logger.warning(
            "[ALERT] Confirmation email suppressed by cooldown for user %s", user.pk
        )
        return
    if not DailyMailCap.allow():
        return
    cache.set(cooldown_key, 1, timeout=600)

    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = email_confirmation_token_generator.make_token(user)
    link = request.build_absolute_uri(
        reverse('confirm_email', kwargs={'uidb64': uid, 'token': token})
    )
    logo_url = request.build_absolute_uri(static('img/logo.jpg'))
    text_body = render_to_string('registration/confirm_email.txt', {'link': link})
    html_body = render_to_string('registration/confirm_email.html', {'link': link, 'logo_url': logo_url})
    message = EmailMultiAlternatives(
        'Confirm your Beauty Booked Up account', text_body, None, [user.email],
    )
    message.attach_alternative(html_body, 'text/html')
    try:
        message.send()
    except Exception:
        logger.exception('Could not send confirmation email to user %s', user.pk)


class SignupCheckEmailView(TemplateView):
    template_name = 'registration/signup_check_email.html'


def confirm_email(request, uidb64, token):
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uidb64)))
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None
    if user is None or not email_confirmation_token_generator.check_token(user, token):
        return render(request, 'registration/confirm_email_invalid.html', status=400)
    user.is_active = True
    user.last_login = timezone.now()  # invalidates this token (single use)
    user.save(update_fields=['is_active', 'last_login'])
    return render(request, 'registration/confirm_email_done.html')
