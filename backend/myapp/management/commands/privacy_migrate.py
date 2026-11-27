"""One-off: bring existing accounts in line with the student-privacy design.

For every account it:
- rewrites a raw Google `sub` username to its keyed hash;
- fills `email_lookup` from the stored email (for the audited `find_user`);
- moves a student's plain-text name into the encrypted field;
- blanks the stored email, and a student's plain-text first/last name.

Teachers keep their plain-text name. Safe to re-run. Run it as a Cloud Run
job under the service account (it needs the KMS key), then purge the old
plain-text copies from Neon's history (DESIGN.md, "Rollout").
"""
import re

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from myapp import privacy
from myapp.models import Settings

# Google `sub` values are long decimal strings.
RAW_SUB = re.compile(r"^\d{10,}$")


class Command(BaseCommand):
    help = "Hash usernames, encrypt student names and drop stored emails."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Count what would change.")

    def handle(self, *args, dry_run, **options):
        rehashed = scrubbed = 0
        for user in get_user_model().objects.order_by("id").iterator():
            needs_hash = bool(RAW_SUB.match(user.username))
            needs_scrub = bool(user.email or user.first_name or user.last_name)
            if dry_run:
                rehashed += needs_hash
                scrubbed += needs_scrub
                continue
            with transaction.atomic():
                if needs_hash:
                    user.username = privacy.login_key(user.username)
                    user.save(update_fields=["username"])
                    rehashed += 1
                if user.email:
                    settings = Settings.load(user)
                    settings.email_lookup = privacy.email_lookup_key(user.email)
                    settings.save(update_fields=["email_lookup"])
                if privacy.scrub_legacy_identity(user):
                    scrubbed += 1
        verb = "Would update" if dry_run else "Updated"
        self.stdout.write(f"{verb}: {rehashed} usernames hashed, {scrubbed} accounts scrubbed.")
