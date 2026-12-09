"""Data steps run after every deploy, once the new code is serving.

The release pipeline (.github/workflows/deploy-backend.yml) runs `migrate`
*before* sending traffic to new code and this command *after*. Seeds come
second because a new topic names a generator only the new code has: seeding it
while the old code still serves would offer students a topic that errors.

Both seed commands are safe to re-run: they create what's missing and refresh
code-owned fields (a topic's generator) without touching admin-owned ones (its
"Learn more" link).

    python manage.py post_deploy                  # production
    python manage.py post_deploy --perf-account   # staging: also reset the perf account
"""

from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Seed topics and courses after a deploy (and, on staging, the perf account)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--perf-account",
            action="store_true",
            help="Also create or reset the staging performance-check account.",
        )

    def handle(self, *args, perf_account=False, **options):
        # seed_topics must run first: seed_courses links existing topics.
        steps = ["seed_topics", "seed_courses"]
        if perf_account:
            steps.append("seed_perf_account")
        for name in steps:
            self.stdout.write(f"== {name}")
            call_command(name, stdout=self.stdout, stderr=self.stderr)
