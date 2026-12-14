"""One-command email verification (global_test.md #7).

Usage: python manage.py send_test_email you@example.com
"""
from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Send one test email to verify delivery end-to-end."

    def add_arguments(self, parser):
        parser.add_argument("email", help="Recipient address for the test email.")

    def handle(self, *args, **options):
        to = options["email"]
        send_mail(
            subject="Test email — please ignore",
            message=(
                "This is a test email from Beauty Booked Up "
                "(global_test.md #7). If you received this, submission "
                "works. Check the message headers for SPF/DKIM/DMARC results."
            ),
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
            recipient_list=[to],
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Test email sent to {to} via {settings.EMAIL_BACKEND} "
                f"(from {getattr(settings, 'DEFAULT_FROM_EMAIL', '?')})."
            )
        )
