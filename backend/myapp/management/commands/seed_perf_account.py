"""Create (or reset) the account the staging performance check signs in as.

scripts/perf/perf_check.py measures real requests on staging, and a deck's
cost depends on the student's history, so the account needs one that looks
like a real student's: a dozen selected topics on our own generators, SM-2
reviews spread from overdue to weeks out, and a month of answers and practice
days. Dates are relative to today, so a re-run brings the history up to date.

The account has no name (it shows as "Student <id>"): student names may only
be stored encrypted. It's only reachable through auth/perf-login/, which is
off unless PERF_LOGIN_TOKEN is set (staging only).

    python manage.py seed_perf_account            # against DATABASE_URL
    python manage.py seed_perf_account --dry-run
"""

import datetime
import random

from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from myapp.generators import LOCAL_GENERATORS
from myapp.models import (
    AnswerRecord, DailyPractice, Settings, Topic, TopicReview, UserTopicSelection,
)

TOPICS = 12
HISTORY_DAYS = 30
OUTCOMES = ["correct_first"] * 6 + ["correct_second"] * 2 + ["incorrect"] * 2


class Command(BaseCommand):
    help = "Create or reset the staging performance-check account (seed_perf_stu)."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Show the plan, write nothing.")

    def handle(self, *args, dry_run=False, **options):
        rng = random.Random(20261208)  # same history on every run
        today = timezone.localdate()
        topics = list(
            Topic.objects.filter(generator_name__in=list(LOCAL_GENERATORS), course__isnull=False)
            .order_by("course_id", "id")
        )
        if len(topics) < TOPICS:
            raise CommandError(f"Only {len(topics)} usable topics; run seed_topics and seed_courses first.")
        # Spread the picks across the list, so they come from several courses.
        step = len(topics) // TOPICS
        topics = topics[::step][:TOPICS]
        username = django_settings.PERF_LOGIN_USERNAME
        self.stdout.write(f"{'Would seed' if dry_run else 'Seeding'} {username} with {len(topics)} topics:")
        for t in topics:
            self.stdout.write(f"  {t.id} {t.topic_name} ({t.generator_name})")
        if dry_run:
            return

        with transaction.atomic():
            user, created = get_user_model().objects.get_or_create(username=username)
            user.set_unusable_password()
            user.save()
            # Start from a clean slate, then rebuild everything.
            user.topic_selections.all().delete()
            user.decks.all().delete()
            TopicReview.objects.filter(user=user).delete()
            AnswerRecord.objects.filter(user=user).delete()
            DailyPractice.objects.filter(user=user).delete()
            Settings.objects.filter(user=user).delete()
            Settings.objects.create(user=user, role=Settings.STUDENT, role_chosen=True)

            for i, topic in enumerate(topics):
                UserTopicSelection.objects.create(user=user, topic=topic)
                if i < 2:
                    continue  # two never-reviewed topics, as a student adding new ones has
                interval = [1, 6, 15, 30][i % 4]
                TopicReview.objects.create(
                    user=user, topic=topic, ease=round(rng.uniform(1.8, 2.8), 2),
                    interval=interval, repetitions=1 + i % 4,
                    # From 3 days overdue to weeks away.
                    due_date=today + datetime.timedelta(days=rng.randint(-3, interval)),
                )

            answers = []
            for back in range(HISTORY_DAYS, 0, -1):
                day = today - datetime.timedelta(days=back)
                if rng.random() < 0.3:
                    continue  # days off
                count = rng.randint(6, 14)
                for _ in range(count):
                    answers.append(AnswerRecord(
                        user=user, topic=rng.choice(topics), date=day,
                        outcome=rng.choice(OUTCOMES), seconds=rng.randint(20, 180),
                    ))
                DailyPractice.objects.create(user=user, date=day, answered=count, total=count)
            AnswerRecord.objects.bulk_create(answers)

        self.stdout.write(self.style.SUCCESS(
            f"{'Created' if created else 'Reset'} {username} (id {user.id}): "
            f"{len(topics)} topics, {len(answers)} answers over {HISTORY_DAYS} days."
        ))
