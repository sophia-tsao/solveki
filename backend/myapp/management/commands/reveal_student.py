"""Break-glass: show one student's name, with a written reason, and audit it.

Run as a Cloud Run job under the service account (only it can use the KMS key
that protects names), e.g.:

    python manage.py reveal_student 123 --reason "Ticket 45: parent deletion request"

Writes an admin AccessEvent and an audit log line before printing the name.
See "Student privacy" in DESIGN.md.
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from myapp import privacy


class Command(BaseCommand):
    help = "Reveal one user's name for a stated reason (audited)."

    def add_arguments(self, parser):
        parser.add_argument("user_id", type=int)
        parser.add_argument("--reason", required=True, help="Why the name is needed (ticket, request).")
        parser.add_argument("--operator", default="", help="Who is running this.")

    def handle(self, *args, user_id, reason, operator, **options):
        if not reason.strip():
            raise CommandError("--reason must not be empty.")
        user = get_user_model().objects.filter(id=user_id).select_related("settings").first()
        if user is None:
            raise CommandError(f"No user {user_id}.")
        self.stdout.write(privacy.reveal_for_admin(user, reason, operator=operator))
