import hmac
import json
import logging

from django.http import JsonResponse, Http404
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings as django_settings
from django.contrib.auth import login, logout, get_user_model

import cachecontrol
import requests as requests_lib
from google.oauth2 import id_token as google_id_token
from google.auth.transport import requests as google_requests
from google.auth.exceptions import GoogleAuthError

from .. import privacy
from ..models import Settings

logger = logging.getLogger(__name__)

# Google signs tokens against its own clock. A small drift on the server clock
# is enough to make verify_oauth2_token reject every token with "Token used too
# early/late". Allow a modest tolerance so ordinary clock skew doesn't lock all
# users out.
GOOGLE_CLOCK_SKEW_SECONDS = 10

# verify_oauth2_token fetches Google's signing certs over HTTPS on every call.
# A fresh Request() per login pays that round trip each time (~1.5s), even
# though Google serves the certs with a multi-hour Cache-Control max-age.
# Reuse one cachecontrol-wrapped session process-wide so repeated logins hit
# the cached certs (and the pooled TLS connection) instead of the network.
# This is the caching transport pattern documented by google-auth.
_google_request = google_requests.Request(
    session=cachecontrol.CacheControl(requests_lib.session())
)


def _serialize_user(user):
    settings = Settings.load(user)
    return {
        # Also the user's Support ID: support works from this number, never
        # from a name or email (see "Student privacy" in DESIGN.md).
        "id": user.id,
        "name": privacy.own_name(user),
        "role": settings.role,
        "role_chosen": settings.role_chosen,
    }


def _find_or_create_google_user(google_sub):
    """Return (user, created) for a Google account, keyed by a hash of its `sub`.

    Accounts made before the privacy change have the raw `sub` as their
    username; the first login after the change rewrites it to the hash.
    """
    User = get_user_model()
    key = privacy.login_key(google_sub)
    user = User.objects.filter(username=key).first()
    if user is not None:
        return user, False
    legacy = User.objects.filter(username=google_sub).first()
    if legacy is not None:
        legacy.username = key
        legacy.save(update_fields=["username"])
        return legacy, False
    # get_or_create absorbs a race between two first logins for one account.
    user, created = User.objects.get_or_create(username=key)
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password"])
    return user, created


@csrf_exempt
@require_http_methods(["GET"])
def me(request):
    """Return the current user, or authenticated=False if not logged in."""
    if request.user.is_authenticated:
        return JsonResponse({"authenticated": True, "user": _serialize_user(request.user)})
    return JsonResponse({"authenticated": False})


@csrf_exempt
@require_http_methods(["POST"])
def google_login(request):
    """Verify a Google ID token and log the user in, creating them if needed."""
    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid request body"}, status=400)

    token = body.get("credential")
    if not token:
        return JsonResponse({"error": "Missing credential"}, status=400)

    client_id = getattr(django_settings, "GOOGLE_OAUTH_CLIENT_ID", None)
    if not client_id:
        return JsonResponse({"error": "Google login is not configured on the server"}, status=500)

    try:
        idinfo = google_id_token.verify_oauth2_token(
            token,
            _google_request,
            client_id,
            clock_skew_in_seconds=GOOGLE_CLOCK_SKEW_SECONDS,
        )
    except ValueError as exc:
        # Surface the underlying reason (bad audience, expiry, clock skew, ...)
        # to the logs; the client only gets a generic message.
        logger.warning("Google token verification failed: %s", exc)
        return JsonResponse({"error": "Invalid Google token"}, status=401)
    except GoogleAuthError as exc:
        # verify_oauth2_token first fetches Google's signing certs over HTTPS.
        # A transport/SSL failure there raises GoogleAuthError (not ValueError),
        # which is a server-side problem, not a bad token. Return JSON 502 so the
        # client shows a real message instead of choking on an HTML 500 page.
        logger.error("Could not verify Google token (transport error): %s", exc)
        return JsonResponse(
            {"error": "Could not reach Google to verify sign-in. Please try again."},
            status=502,
        )

    email = idinfo.get("email")
    if not email or not idinfo.get("email_verified", False):
        logger.warning("Rejected Google login: email missing or unverified")
        return JsonResponse({"error": "Google account email is not verified"}, status=401)
    google_sub = idinfo.get("sub")
    if not google_sub:
        logger.warning("Rejected Google login: token has no subject")
        return JsonResponse({"error": "Invalid Google token"}, status=401)

    # Keep nothing from the token but a keyed hash of the account ID and of the
    # email (for the audited support lookup). Google's name, email and picture
    # are dropped here; users type the name they want shown at sign-up.
    user, created = _find_or_create_google_user(google_sub)
    privacy.scrub_legacy_identity(user)
    settings = Settings.load(user)
    lookup = privacy.email_lookup_key(email)
    if settings.email_lookup != lookup:
        settings.email_lookup = lookup
        settings.save(update_fields=["email_lookup"])

    login(request, user)
    logger.info(
        "Google login succeeded for user %s (%s account)",
        user.id, "new" if created else "existing",
    )
    return JsonResponse(
        {"authenticated": True, "user": _serialize_user(user), "is_new_user": created}
    )


@csrf_exempt
@require_http_methods(["POST"])
def test_login(request):
    """Log in a fixed test user with a clean slate, for the E2E suite.

    Guarded by ENABLE_TEST_LOGIN: when the flag is off (the default, and always
    in production) this returns 404 so the route is invisible. The end-to-end
    run sets ENABLE_TEST_LOGIN=1 so Playwright can obtain a real session cookie.

    Each call resets the test user's practice state — topic selections, daily
    decks, and settings — so a test can call it (e.g. in beforeEach) to start
    from a known-clean state regardless of what earlier tests did. The single
    shared user means tests can't rely on the database for isolation otherwise.
    """
    if not getattr(django_settings, "ENABLE_TEST_LOGIN", False):
        raise Http404()
    User = get_user_model()
    user, _ = User.objects.get_or_create(username="e2e-user")
    # Reset to a clean slate: no selected topics, no deck, default settings.
    user.topic_selections.all().delete()
    user.decks.all().delete()
    Settings.objects.filter(user=user).delete()
    # The role lives on Settings, so the reset would leave the user as a
    # brand-new one who hasn't chosen a role, and the app would show only the
    # role picker. The suite tests the student app, so recreate the settings as
    # an already-chosen student (everything else at its default).
    Settings.objects.create(user=user, role=Settings.STUDENT, role_chosen=True)
    privacy.set_display_name(user, "E2E", "User")
    login(request, user)
    logger.info("Test login for user %s (ENABLE_TEST_LOGIN is on)", user.id)
    return JsonResponse({"authenticated": True, "user": _serialize_user(user)})


@csrf_exempt
@require_http_methods(["POST"])
def perf_login(request):
    """Sign in the performance-check account, for the staging performance check.

    Unlike `test_login`, this keeps the account's practice history: the check
    measures decks built from a realistic one (seeded by `manage.py
    seed_perf_account`). Only its decks are cleared, so the next /deck/ request
    builds today's deck from scratch, the slow path the check is there for. It only works when PERF_LOGIN_TOKEN is set
    (staging only) and the request's X-Perf-Token header matches it, and it
    only signs in PERF_LOGIN_USERNAME, which must already exist. Anything else
    is a 404, so the route is invisible.
    """
    expected = getattr(django_settings, "PERF_LOGIN_TOKEN", "")
    given = request.headers.get("X-Perf-Token", "")
    if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
        raise Http404()
    user = get_user_model().objects.filter(
        username=django_settings.PERF_LOGIN_USERNAME
    ).first()
    if user is None:
        raise Http404()
    user.decks.all().delete()
    login(request, user)
    logger.info("Perf login for user %s", user.id)
    return JsonResponse({"authenticated": True, "user": _serialize_user(user)})


@csrf_exempt
@require_http_methods(["POST"])
def logout_view(request):
    user_id = request.user.id if request.user.is_authenticated else None
    logout(request)
    logger.info("User %s logged out", user_id)
    return JsonResponse({"ok": True})


@csrf_exempt
@require_http_methods(["DELETE"])
def delete_account(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Not authenticated"}, status=401)
    user = request.user
    user_id = user.id
    logout(request)
    user.delete()  # Cascades to selections, settings, and decks.
    logger.info("Deleted account for user %s and all associated data", user_id)
    return JsonResponse({"ok": True})
