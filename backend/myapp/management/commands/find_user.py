"""Last-resort support lookup: find the Support ID for an email, audited.

For a student who can't sign in and has no teacher to read out their Support
ID. Run as a Cloud Run job under the service account (only it holds the
pepper), e.g.:

    python manage.py find_user --email student@example.org --reason "Ticket 46"

Prints the matching user id, or nothing. The lookup itself is recorded (the
email isn't); a match shows only that the account exists. Revealing the name
is a separate step, `reveal_student`.
"""
from django.core.management.base import BaseCommand, CommandError

from myapp import privacy
from myapp.models import AccessEvent, Settings


class Command(BaseCommand):
    help = "Find the user id for an email address (audited)."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--reason", required=True)
        parser.add_argument("--operator", default="")

    def handle(self, *args, email, reason, operator, **options):
        reason = reason.strip()
        if not reason:
            raise CommandError("--reason must not be empty.")
        ids = list(
            Settings.objects.filter(email_lookup=privacy.email_lookup_key(email))
            .values_list("user_id", flat=True)
        )
        full_reason = f"{reason} (operator: {operator})" if operator else reason
        privacy.record_access(None, AccessEvent.ADMIN, "find_user_by_email", ids, reason=full_reason)
        for user_id in ids:
            self.stdout.write(str(user_id))
