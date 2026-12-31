"""Performance budgets for the requests students and teachers wait on.

Each database query costs about 30 ms in production (Cloud Run us-central1 to
Neon us-east-2), so a query budget is a latency budget that doesn't depend on
how fast the CI machine is. The time limits are loose backstops for a sudden
jump in computation (e.g. a slow sympy call in a generator); CI runners vary
too much for tight ones. Real latency is measured on staging by
scripts/perf_check.py.

Raising a budget is fine when it's deliberate: change the number in the same
PR, so the cost shows up in review. When a test fails, its message lists the
queries that ran.
"""
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from unittest import mock

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from myapp.generators import LOCAL_GENERATORS
from myapp.models import Settings, TopicReview
from .factories import make_course, make_topic, make_user, select

# queries: the most the request may run (measured 2026-12-08, plus 1-2 for
# headroom). ms: a loose time limit on a CI runner with a local Postgres.
BUDGETS = {
    "google_login": {"queries": 14, "ms": 1000},  # measured 13
    "auth_me": {"queries": 5, "ms": 300},  # measured 4
    "deck_build": {"queries": 30, "ms": 3000},  # measured 28, 10 topics
    "deck_load": {"queries": 15, "ms": 1000},  # measured 14
    "deck_check": {"queries": 6, "ms": 1000},  # measured 5
    "deck_advance": {"queries": 39, "ms": 1500},  # measured 37
}

TODAY = datetime.date(2026, 7, 21)
BACKEND = Path(__file__).resolve().parents[2]


class PerfBudgetMixin:
    def assert_budget(self, name, request):
        """Run `request()` and fail if it exceeds `BUDGETS[name]`; return its response."""
        budget = BUDGETS[name]
        with CaptureQueriesContext(connection) as queries:
            start = time.perf_counter()
            response = request()
            ms = (time.perf_counter() - start) * 1000
        self.assertLess(response.status_code, 400, f"{name}: HTTP {response.status_code}")
        listing = "\n".join(f"  {q['sql'][:200]}" for q in queries.captured_queries)
        self.assertLessEqual(
            len(queries), budget["queries"],
            f"{name} ran {len(queries)} queries, budget {budget['queries']} "
            f"(~{(len(queries) - budget['queries']) * 30} ms more in production):\n{listing}",
        )
        self.assertLess(ms, budget["ms"], f"{name} took {ms:.0f} ms, budget {budget['ms']} ms")
        return response


def _student_with_topics(count):
    """A student with `count` selected topics on real generators and some review history."""
    user = make_user()
    Settings.objects.create(user=user, role=Settings.STUDENT, role_chosen=True)
    course = make_course()
    names = sorted(LOCAL_GENERATORS)[:count]
    for i, name in enumerate(names):
        topic = make_topic(course, topic_name=f"Topic {i}", generator_name=name)
        select(user, topic)
        if i % 2:  # half reviewed before, due on different days; half new
            TopicReview.objects.create(
                user=user, topic=topic, ease=2.5, interval=i, repetitions=1,
                due_date=TODAY + datetime.timedelta(days=i % 5 - 2),
            )
    return user


class LoginBudgetTests(PerfBudgetMixin, TestCase):
    @mock.patch("myapp.views.google_id_token.verify_oauth2_token")
    def test_google_login_returning_user(self, verify):
        verify.return_value = {"email": "a@example.com", "email_verified": True, "sub": "4242"}

        def post():
            return self.client.post(
                "/auth/google/", json.dumps({"credential": "x"}), content_type="application/json"
            )

        with self.settings(GOOGLE_OAUTH_CLIENT_ID="test-client-id"):
            post()  # the first sign-in creates the account
            self.client.logout()
            self.assert_budget("google_login", post)

    def test_auth_me(self):
        self.client.force_login(_student_with_topics(1))
        self.assert_budget("auth_me", lambda: self.client.get("/auth/me/"))


class DeckBudgetTests(PerfBudgetMixin, TestCase):
    url = f"/deck/?review=1&today={TODAY}"

    def setUp(self):
        self.client.force_login(_student_with_topics(10))

    def test_build_todays_deck(self):
        self.assert_budget("deck_build", lambda: self.client.get(self.url))

    def test_load_existing_deck(self):
        self.client.get(self.url)
        self.assert_budget("deck_load", lambda: self.client.get(self.url))

    def test_check_an_answer(self):
        self.client.get(self.url)
        self.assert_budget("deck_check", lambda: self.client.post(
            f"/deck/check/?review=1&today={TODAY}",
            json.dumps({"answer": "0", "from_number": 1}), content_type="application/json",
        ))

    def test_advance_past_a_card(self):
        self.client.get(self.url)
        self.assert_budget("deck_advance", lambda: self.client.post(
            f"/deck/advance/?review=1&today={TODAY}",
            json.dumps({"outcome": "correct_first"}), content_type="application/json",
        ))


class DeckScalingTests(TestCase):
    """A deck's query count must not grow with the student's number of topics.

    Growth means a query per topic (an N+1), which costs ~30 ms per topic in
    production and only shows up for students with many topics.
    """

    def _queries_to_build(self, topic_count):
        self.client.force_login(_student_with_topics(topic_count))
        with CaptureQueriesContext(connection) as queries:
            self.client.get(f"/deck/?review=1&today={TODAY}")
        return len(queries)

    def test_query_count_is_flat_in_topic_count(self):
        few, many = self._queries_to_build(3), self._queries_to_build(15)
        self.assertEqual(
            few, many, f"3 topics: {few} queries, 15 topics: {many}; something queries per topic"
        )


class ColdStartBudgetTests(TestCase):
    """The first deck on a fresh server must not pay for loading the generators.

    Loading sympy and mathgenerator on a student's first /deck/ request took
    ~17 s on a fresh Cloud Run instance (2026-12-03 and 2026-12-08), so
    config/wsgi.py loads them at startup (problems.warm_generators). This
    starts a new Python process the way the server does and times the first
    problem made after config.wsgi loads.
    """

    def test_first_problem_after_startup_is_fast(self):
        script = (
            "import time\n"
            "import config.wsgi\n"
            "from types import SimpleNamespace\n"
            "from myapp.views.problems import _make_problem_for_topic\n"
            "start = time.perf_counter()\n"
            f"_make_problem_for_topic(SimpleNamespace(generator_name={sorted(LOCAL_GENERATORS)[-1]!r}, id=None))\n"
            "print('FIRST_PROBLEM_MS', (time.perf_counter() - start) * 1000)\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", script], cwd=BACKEND, env=os.environ.copy(),
            capture_output=True, text=True, timeout=300,
        )
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        line = next(l for l in result.stdout.splitlines() if l.startswith("FIRST_PROBLEM_MS"))
        ms = float(line.split()[1])
        self.assertLess(
            ms, 250,
            f"The first problem after startup took {ms:.0f} ms: are the generators loaded lazily again?",
        )


class SeedPerfAccountTests(TestCase):
    """seed_perf_account builds the account the staging check signs in as.

    staging-deploy.yml runs it on every deploy, so a schema change that breaks
    it (as `Topic.course` -> `Topic.courses` once did) must fail here first.
    """

    def test_seeds_and_reseeds_the_perf_account(self):
        from django.contrib.auth import get_user_model
        from django.core.management import call_command

        course = make_course()
        for name in sorted(LOCAL_GENERATORS)[:15]:
            make_topic(course, topic_name=name, generator_name=name)
        for _ in range(2):  # a re-run resets rather than duplicates
            call_command("seed_perf_account", stdout=open(os.devnull, "w"))
        user = get_user_model().objects.get(username="seed_perf_stu")
        self.assertEqual(user.topic_selections.count(), 12)
        self.assertEqual(TopicReview.objects.filter(user=user).count(), 10)
        self.assertEqual(Settings.load(user).role, Settings.STUDENT)
