"""
WSGI config for the solveki backend (config project).

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.0/howto/deployment/wsgi/
"""

import logging
import os
import time

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

# --- Cold-start instrumentation -------------------------------------------
# Each gunicorn worker imports this module once. On Cloud Run (scale-to-zero,
# 1 throttled vCPU) that import is the dominant slice of the first request's
# latency, so we time each stage and log a single line the Cloud Run logs will
# show (myapp logger -> console at INFO in production). Costs nothing on the
# warm path; only runs once per worker at startup.
_t_start = time.perf_counter()

from django.core.wsgi import get_wsgi_application

_t_import = time.perf_counter()

# Loads settings and populates the app registry (equivalent to django.setup()).
application = get_wsgi_application()
_t_setup = time.perf_counter()

# The root URLconf (and therefore every view + problem generator) otherwise
# imports lazily on the first request, inflating its latency. Force it now so
# the cost is paid at worker startup and shows up as its own measured stage.
from django.urls import get_resolver

get_resolver().url_patterns
_t_urls = time.perf_counter()

# Problem generators (sympy, mathgenerator) load on first use. Load them here,
# while startup still has the boosted CPU and before Cloud Run routes traffic to
# this instance, instead of in the first student's /deck/ request (that took
# ~17 s on a fresh instance). See problems.warm_generators.
from myapp.views.problems import warm_generators

_warmed = warm_generators()
_t_warm = time.perf_counter()

# The first request also paid to open a database connection (and wake Neon)
# and to unwrap the name-encryption key with KMS: /auth/me/ took 14.3 s on
# 2026-12-22. Do both now, then close the connection before gunicorn forks the
# worker. Neither stops startup if it fails; see myapp/startup.py.
from myapp import startup

_db_ok = startup.warm_database()
_t_db = time.perf_counter()
_key_ok = startup.warm_name_key()
_t_key = time.perf_counter()
startup.close_connections()

logging.getLogger('myapp.startup').info(
    'cold start (pid %d): import django=%.3fs, get_wsgi_application=%.3fs, '
    'URLconf+views import=%.3fs, generator warm-up (%d)=%.3fs, '
    'database warm-up (%s)=%.3fs, name key warm-up (%s)=%.3fs, total wsgi load=%.3fs',
    os.getpid(),
    _t_import - _t_start,
    _t_setup - _t_import,
    _t_urls - _t_setup,
    _warmed,
    _t_warm - _t_urls,
    'ok' if _db_ok else 'failed',
    _t_db - _t_warm,
    'ok' if _key_ok else 'failed',
    _t_key - _t_db,
    _t_key - _t_start,
)
