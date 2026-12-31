"""Startup warm-ups (myapp/startup.py) and the per-request timing they're judged by.

On 2026-12-22 the first /auth/me/ on an instance took 14.3 s: it opened the
database connection and unwrapped the name key with KMS. config/wsgi.py now does
both at startup. These tests pin that the warm-ups work, never stop startup when
they fail, and leave no connection open across gunicorn's fork.
"""
from unittest import mock

from django.conf import settings
from django.db import connection, connections
from django.test import Client, TestCase, TransactionTestCase

from myapp import privacy, startup


class WarmUpTests(TestCase):
    def tearDown(self):
        privacy._reset_key_cache()

    def test_warm_database_runs_a_query(self):
        self.assertTrue(startup.warm_database())

    def test_warm_database_failure_is_logged_not_raised(self):
        with mock.patch.object(connections["default"], "cursor", side_effect=RuntimeError("down")), \
                self.assertLogs("myapp.startup", "WARNING"):
            self.assertFalse(startup.warm_database())

    def test_warm_name_key_caches_the_key(self):
        privacy._reset_key_cache()
        self.assertTrue(startup.warm_name_key())
        self.assertIsNotNone(privacy._dek_cache)

    def test_warm_name_key_failure_is_logged_not_raised(self):
        # E.g. KMS unreachable: the server must still start.
        privacy._reset_key_cache()
        with mock.patch.object(privacy, "_dek", side_effect=RuntimeError("kms down")), \
                self.assertLogs("myapp.startup", "WARNING"):
            self.assertFalse(startup.warm_name_key())


class CloseConnectionsTests(TransactionTestCase):
    # A TransactionTestCase: TestCase's wrapping transaction won't let a
    # connection be closed.

    def test_close_connections_leaves_none_open(self):
        # gunicorn --preload forks the worker after the warm-ups; a connection
        # opened before the fork would be shared by both processes.
        startup.warm_database()
        self.assertIsNotNone(connection.connection)
        startup.close_connections()
        self.assertIsNone(connection.connection)


def _client_with_bogus_session():
    # An unknown session key makes Django look the session up: one real query.
    client = Client()
    client.cookies["sessionid"] = "bogus-session-key"  # 8+ chars, or Django skips the lookup
    return client


class RequestTimingTests(TransactionTestCase):
    def test_server_timing_splits_out_the_database(self):
        header = Client().get("/auth/me/")["Server-Timing"]
        self.assertRegex(header, r"^app;dur=[\d.]+, db;dur=[\d.]+, connect;dur=[\d.]+$")

    def test_log_line_counts_queries(self):
        with self.assertLogs("myapp.request", "INFO") as logs:
            _client_with_bogus_session().get("/auth/me/")
        self.assertRegex(logs.output[-1], r"\(db [\d.]+ms in [1-9]\d* queries, connect [\d.]+ms\)$")

    def test_a_new_connection_is_timed(self):
        if settings.DATABASES["default"]["ENGINE"] != "config.db":
            self.skipTest("connection timing is Postgres-only")
        connection.close()
        with self.assertLogs("myapp.db", "INFO"):
            response = _client_with_bogus_session().get("/auth/me/")
        connect_ms = float(response["Server-Timing"].split("connect;dur=")[1])
        self.assertGreater(connect_ms, 0)

    def test_postgres_uses_the_timed_backend(self):
        if connection.vendor != "postgresql":
            self.skipTest("Postgres only")
        self.assertEqual(settings.DATABASES["default"]["ENGINE"], "config.db")
