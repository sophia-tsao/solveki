"""Django's Postgres backend, plus a timer on every new connection.

Opening a connection to Neon costs a TLS handshake across regions and, if the
compute has suspended, waking it. That cost hides inside whichever request
happens to open the connection; on 2026-12-22 a plain /auth/me/ took 14 s after
a long quiet spell and the logs couldn't say why. Each connect now adds its time
to `connect_ms`, which RequestLoggingMiddleware reports per request, and logs
one line of its own.

settings.py swaps this in for `django.db.backends.postgresql`; everything else
(vendor, operations, features) is the stock backend's.
"""
import logging
import time

from django.db.backends.postgresql import base

logger = logging.getLogger('myapp.db')


class DatabaseWrapper(base.DatabaseWrapper):
    # Milliseconds spent connecting since the middleware last reset it. The
    # wrapper is per thread, so this counts only the current request's connects.
    connect_ms = 0.0

    def connect(self):
        start = time.perf_counter()
        try:
            super().connect()
        finally:
            ms = (time.perf_counter() - start) * 1000
            self.connect_ms += ms
            logger.info('Opened a database connection in %.1fms', ms)
