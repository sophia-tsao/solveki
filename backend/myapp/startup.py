"""Work done once at server startup so the first request doesn't pay for it.

config/wsgi.py calls these while gunicorn imports the app (``--preload``): that
happens inside Cloud Run's startup CPU boost and before the instance takes
traffic. On 2026-12-22 the first /auth/me/ on an instance took 14.3 s, paying
to open a database connection (and maybe wake Neon) and to unwrap the
name-encryption key with KMS. Each warm-up here logs and carries on if it
fails: a database or KMS outage must not stop the server from starting, and the
first request that needs the thing will retry it and report the real error.
"""
import logging

from django.db import connections

logger = logging.getLogger('myapp.startup')


def warm_database():
    """Open a database connection and run one query; return whether it worked.

    Wakes a suspended Neon compute and pays for the TLS handshake before any
    student is waiting. The connection is closed again by `close_connections`
    (it belongs to gunicorn's master process, which forks the worker).
    """
    try:
        with connections['default'].cursor() as cursor:
            cursor.execute('SELECT 1')
        return True
    except Exception:  # noqa: BLE001 - warm-up must never stop the server
        logger.warning('Warm-up: could not reach the database', exc_info=True)
        return False


def warm_name_key():
    """Load the name-encryption key into this process; return whether it worked.

    The key is cached per process (privacy._dek), and gunicorn's forked worker
    inherits the cache, so no request has to call KMS.
    """
    from . import privacy

    try:
        privacy._dek()
        return True
    except Exception:  # noqa: BLE001 - warm-up must never stop the server
        logger.warning('Warm-up: could not load the name-encryption key', exc_info=True)
        return False


def close_connections():
    """Close every database connection the warm-ups opened.

    With ``--preload`` this code runs in gunicorn's master before it forks the
    worker; a connection left open would be shared by both processes, which
    corrupts it. The worker opens its own on its first query.
    """
    connections.close_all()
