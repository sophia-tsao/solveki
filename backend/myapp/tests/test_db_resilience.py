"""Guards for the database failures that broke sign-in and the deck.

1. Stale connections (2026-12-03): Neon closes idle connections when its compute
   suspends, and Django reused a dead one, so the first request after a quiet
   spell failed with "SSL connection has been closed unexpectedly". The fix is
   `conn_health_checks` plus a short `conn_max_age` (see DATABASES in
   config/settings.py). The Postgres tests here kill the connection from the
   server side, the way Neon does, and check sign-in still works.

2. Deck race: two requests building today's deck at once both inserted it, and
   the second hit `unique_user_date_deck` and returned a 500.
"""
import datetime
import json
import time
import unittest
from unittest import mock

import psycopg
from django.conf import settings
from django.db import OperationalError, close_old_connections, connection, connections
from django.test import Client, SimpleTestCase, TestCase, TransactionTestCase, override_settings

from myapp.models import DailyDeck
from myapp.views import deck as deck_views
from .factories import make_user

GOOGLE_IDINFO = {"email": "idle@example.com", "email_verified": True, "sub": "idle-sub-1"}


class ConnectionSettingsTests(SimpleTestCase):
    def test_reused_connections_are_health_checked(self):
        db = settings.DATABASES["default"]
        self.assertTrue(db["CONN_HEALTH_CHECKS"])
        # Shorter than Neon's ~5 min idle suspend, so most reused connections
        # are still alive and the health check rarely has to reconnect.
        self.assertLessEqual(db["CONN_MAX_AGE"], 60)


def _kill_from_server_side(pid):
    """Terminate backend `pid` from a separate session and wait until it's gone.

    This is what Neon does to an idle connection: the server drops it, and the
    Django process doesn't find out until it next uses the socket.
    """
    sd = connection.settings_dict
    with psycopg.connect(
        dbname=sd["NAME"], user=sd["USER"], password=sd["PASSWORD"],
        host=sd["HOST"], port=sd["PORT"] or None, autocommit=True,
        **sd.get("OPTIONS", {}),
    ) as admin:
        admin.execute("SELECT pg_terminate_backend(%s)", [pid])
        for _ in range(50):
            alive = admin.execute("SELECT 1 FROM pg_stat_activity WHERE pid = %s", [pid]).fetchone()
            if not alive:
                return
            time.sleep(0.1)
    raise AssertionError(f"backend {pid} was not terminated")


def _server_pid():
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_backend_pid()")
        return cursor.fetchone()[0]


@unittest.skipUnless(connection.vendor == "postgresql", "kills a Postgres backend")
@override_settings(GOOGLE_OAUTH_CLIENT_ID="test-client-id")
class DroppedConnectionTests(TransactionTestCase):
    """A connection the server dropped between requests must not fail the next one.

    TransactionTestCase, because the connection is killed for real and a
    TestCase's wrapping transaction would die with it.
    """

    def tearDown(self):
        # A test that fails (e.g. with the fix removed) leaves a dead
        # connection, and the table flush after each test would then fail too,
        # leaving rows behind for unrelated tests. Start the flush fresh.
        connection.close()
        super().tearDown()

    def _start_request(self):
        # Django runs this on every request (the request_started signal), and
        # it's where the health check is armed. The test client skips it, so
        # call it by hand, as the real server would.
        close_old_connections()

    def _login(self):
        with mock.patch("myapp.views.google_id_token.verify_oauth2_token", return_value=GOOGLE_IDINFO):
            return Client().post(
                "/auth/google/", data=json.dumps({"credential": "abc"}), content_type="application/json",
            )

    @unittest.skipIf("-pooler" in (connection.settings_dict["HOST"] or ""),
                     "a pooler reconnects for the client, so the drop isn't visible")
    def test_without_health_checks_a_dropped_connection_fails(self):
        """Control: proves this setup reproduces the 2026-12-03 failure."""
        pid = _server_pid()
        _kill_from_server_side(pid)
        with mock.patch.object(connections["default"], "health_check_enabled", False):
            self._start_request()
            with self.assertRaises(OperationalError):
                _server_pid()
        connection.close()

    def test_sign_in_after_the_server_dropped_the_connection(self):
        old_pid = _server_pid()
        _kill_from_server_side(old_pid)

        self._start_request()
        response = self._login()

        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()["authenticated"])
        self.assertNotEqual(_server_pid(), old_pid)  # it reconnected

    def test_sign_in_twice_with_a_drop_in_between(self):
        self._start_request()
        self.assertEqual(self._login().status_code, 200)
        _kill_from_server_side(_server_pid())

        self._start_request()
        response = self._login()

        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(response.json()["is_new_user"])


class ConcurrentDeckBuildTests(TestCase):
    """Two requests building today's deck at once must both get the same deck."""

    def test_losing_the_race_returns_the_saved_deck(self):
        user = make_user()
        today = datetime.date(2026, 12, 3)
        winner = {}

        def build_while_another_request_saves(*args, **kwargs):
            # The other request finishes first, while this one is still building.
            winner["deck"] = DailyDeck.objects.create(user=user, date=today, problems=[])
            return []

        with mock.patch.object(deck_views, "_build_cards", side_effect=build_while_another_request_saves):
            deck = deck_views._get_or_create_today_deck(user, today)

        self.assertEqual(deck.pk, winner["deck"].pk)
        self.assertEqual(DailyDeck.objects.filter(user=user, date=today).count(), 1)

    def test_deck_endpoint_survives_the_race(self):
        user = make_user()
        client = Client()
        client.force_login(user)

        def build_while_another_request_saves(u, today, *args, **kwargs):
            DailyDeck.objects.create(user=u, date=today, problems=[])
            return []

        with mock.patch.object(deck_views, "_build_cards", side_effect=build_while_another_request_saves):
            response = client.get("/deck/?today=2026-12-03")

        self.assertEqual(response.status_code, 200, response.content)
