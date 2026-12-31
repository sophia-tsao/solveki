"""Student-privacy primitives: pseudonymous identity, encrypted names, audited reveals.

See "Student privacy" in DESIGN.md. In short:

- A user's login key (`User.username`) is a keyed hash of their Google `sub`,
  never the raw `sub` and never their email (`login_key`).
- A student's display name is stored only as AES-GCM ciphertext
  (`Settings.display_name_ct`), sealed with a data key. In production that
  data key is generated inside the service, wrapped by Cloud KMS, and stored
  wrapped in `WrappedKey`, so no person ever handles the plaintext key.
- Names are decrypted in one place, `reveal_names`, for the student themself or
  a teacher who has them in a class. Each reveal of someone else's name writes
  an append-only `AccessEvent` and an audit log line.
"""
import base64
import hashlib
import hmac
import json
import logging
import os
import threading
import time

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings as django_settings
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError, transaction

logger = logging.getLogger(__name__)
# Audit lines go to their own logger so a Cloud Logging sink can route exactly
# these to the locked-retention bucket.
audit_logger = logging.getLogger("myapp.audit")

_CT_VERSION = b"\x01"
_NONCE_BYTES = 12
NAME_KEY_LABEL = "display_names"
KMS_SCOPE = "https://www.googleapis.com/auth/cloudkms"


# --- Keyed hashes ---------------------------------------------------------

def _pepper():
    pepper = getattr(django_settings, "IDENTITY_PEPPER", "")
    if not pepper:
        raise ImproperlyConfigured("IDENTITY_PEPPER is not configured.")
    return pepper.encode()


def _keyed_hash(label, value):
    return hmac.new(_pepper(), f"{label}:{value}".encode(), hashlib.sha256).hexdigest()


def login_key(google_sub):
    """The `User.username` for a Google account: an HMAC of its `sub`.

    Google's `sub` is the same in every app the person signs in to, so storing
    it raw would link their Solveki record to other services. The `g_` prefix
    tells hashed usernames apart from legacy raw-`sub` rows.
    """
    return "g_" + _keyed_hash("google-sub", google_sub)


def email_lookup_key(email):
    """Keyed hash of a normalized email, used only by the audited `find_user`."""
    return _keyed_hash("email", email.strip().lower())


# --- The name-encryption data key -----------------------------------------

_dek_lock = threading.Lock()
_dek_cache = None


def _kms_post(key_name, op, payload):
    """Call Cloud KMS `encrypt`/`decrypt` over REST as the runtime service account."""
    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    creds, _ = google.auth.default(scopes=[KMS_SCOPE])
    resp = AuthorizedSession(creds).post(
        f"https://cloudkms.googleapis.com/v1/{key_name}:{op}", json=payload, timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def _kms_wrap(key_name, dek):
    out = _kms_post(key_name, "encrypt", {"plaintext": base64.b64encode(dek).decode()})
    return base64.b64decode(out["ciphertext"])


def _kms_unwrap(key_name, wrapped):
    out = _kms_post(key_name, "decrypt", {"ciphertext": base64.b64encode(wrapped).decode()})
    return base64.b64decode(out["plaintext"])


def _load_kms_dek(key_name):
    """Unwrap the stored data key, creating and wrapping one on first use."""
    from .models import WrappedKey

    row = WrappedKey.objects.filter(label=NAME_KEY_LABEL).first()
    if row is None:
        dek = AESGCM.generate_key(bit_length=256)
        try:
            with transaction.atomic():
                WrappedKey.objects.create(
                    label=NAME_KEY_LABEL, kms_key=key_name, wrapped=_kms_wrap(key_name, dek),
                )
            logger.info("Created a new wrapped name-encryption key")
            return dek
        except IntegrityError:
            # Another instance created it first; use theirs.
            row = WrappedKey.objects.get(label=NAME_KEY_LABEL)
    # Timed because it runs once per server process, inside whichever request
    # first needs a name (normally /auth/me/), unless startup loaded it already.
    start = time.perf_counter()
    dek = _kms_unwrap(row.kms_key, bytes(row.wrapped))
    logger.info("Unwrapped the name-encryption key with KMS in %.1fms", (time.perf_counter() - start) * 1000)
    return dek


def _dev_dek():
    # Local development, tests and CI only (settings refuses this without DEBUG).
    return hashlib.sha256(f"solveki-dev-name-key:{django_settings.SECRET_KEY}".encode()).digest()


def _dek():
    global _dek_cache
    if _dek_cache is None:
        with _dek_lock:
            if _dek_cache is None:
                key_name = getattr(django_settings, "NAME_KMS_KEY", "")
                if key_name:
                    _dek_cache = _load_kms_dek(key_name)
                elif getattr(django_settings, "ALLOW_DEV_NAME_KEY", False):
                    _dek_cache = _dev_dek()
                else:
                    raise ImproperlyConfigured("NAME_KMS_KEY is not configured.")
    return _dek_cache


def _reset_key_cache():
    """For tests: forget the cached data key."""
    global _dek_cache
    _dek_cache = None


# --- Encrypting and decrypting names --------------------------------------

def _aad(user_id):
    # Binds the ciphertext to its row, so it can't be copied onto another user.
    return f"solveki:display_name:user:{user_id}".encode()


def encrypt_name(user_id, name):
    nonce = os.urandom(_NONCE_BYTES)
    ct = AESGCM(_dek()).encrypt(nonce, name.encode(), _aad(user_id))
    return _CT_VERSION + nonce + ct


def decrypt_name(user_id, blob):
    blob = bytes(blob)
    if blob[:1] != _CT_VERSION:
        raise ValueError("Unknown display-name ciphertext version")
    nonce, ct = blob[1:1 + _NONCE_BYTES], blob[1 + _NONCE_BYTES:]
    return AESGCM(_dek()).decrypt(nonce, ct, _aad(user_id)).decode()


def fallback_name(user, settings=None):
    if settings is not None and settings.role == settings.TEACHER:
        return "Teacher"
    return f"Student {user.id}"


def _name_of(user, fresh=False):
    """Decrypt a user's name. No access check and no audit: callers must do both.

    `fresh` re-reads the Settings row instead of trusting `user.settings`, which
    can be a stale cached copy when the name was saved earlier in the request.
    """
    from .models import Settings

    if fresh:
        settings = Settings.objects.filter(user=user).first()
    else:
        try:
            settings = user.settings
        except Settings.DoesNotExist:
            settings = None
    if settings is not None and settings.display_name_ct:
        try:
            return decrypt_name(user.id, settings.display_name_ct)
        except Exception:
            logger.error("Could not decrypt the display name of user %s", user.id)
            return fallback_name(user, settings)
    # Teachers' names are stored in plain text (their class sees them anyway).
    # Students migrated by `privacy_migrate` have blank first/last names.
    return user.get_full_name() or fallback_name(user, settings)


def set_display_name(user, first, last):
    """Store a user's name: encrypted for students, plain text for teachers."""
    from .models import Settings

    name = " ".join(p for p in (str(first or "").strip()[:150], str(last or "").strip()[:150]) if p)
    settings = Settings.load(user)
    if settings.role == Settings.TEACHER:
        user.first_name = str(first or "").strip()[:150]
        user.last_name = str(last or "").strip()[:150]
        user.save(update_fields=["first_name", "last_name"])
        if settings.display_name_ct is not None:
            settings.display_name_ct = None
            settings.save(update_fields=["display_name_ct"])
        return
    settings.display_name_ct = encrypt_name(user.id, name) if name else None
    settings.save(update_fields=["display_name_ct"])
    if user.first_name or user.last_name:
        user.first_name = user.last_name = ""
        user.save(update_fields=["first_name", "last_name"])


def scrub_legacy_identity(user):
    """Bring an account made before the privacy change in line with it.

    Drops the stored email, and moves a student's plain-text name into the
    encrypted field. Teachers keep their plain-text name. Returns True if
    anything changed. Used at login and by the `privacy_migrate` command.
    """
    from .models import Settings

    changed = False
    settings = Settings.load(user)
    if user.email:
        user.email = ""
        user.save(update_fields=["email"])
        changed = True
    if settings.role != Settings.TEACHER and (user.first_name or user.last_name):
        if not settings.display_name_ct:
            set_display_name(user, user.first_name, user.last_name)
        else:
            user.first_name = user.last_name = ""
            user.save(update_fields=["first_name", "last_name"])
        changed = True
    return changed


def own_name(user):
    """The signed-in user's own name. Seeing your own name isn't audited."""
    return _name_of(user, fresh=True)


def teacher_name(user):
    """A teacher's display name, as their students see it."""
    return user.get_full_name() or "Your teacher"


# --- Audited reveals ------------------------------------------------------

def record_access(actor_id, actor_kind, purpose, student_ids, request_path="", reason=""):
    from .models import AccessEvent

    ids = sorted(set(student_ids))
    AccessEvent.objects.create(
        actor_id=actor_id, actor_kind=actor_kind, purpose=purpose,
        student_ids=ids, request_path=request_path[:500], reason=reason,
    )
    audit_logger.info(json.dumps({
        "event": "name_reveal", "actor_id": actor_id, "actor_kind": actor_kind,
        "purpose": purpose, "student_ids": ids, "request_path": request_path[:500],
        "reason": reason,
    }))


def reveal_names(viewer, student_ids, purpose, request=None):
    """Map each student id the viewer may see to their name.

    The viewer may see their own name and the names of students enrolled in a
    class they teach. Other ids are left out, so callers fall back to a
    placeholder. Revealing anyone other than the viewer writes one
    `AccessEvent` for the whole batch.
    """
    from django.contrib.auth import get_user_model
    from .models import ClassEnrollment

    ids = {int(i) for i in student_ids}
    if not ids:
        return {}
    allowed = set(
        ClassEnrollment.objects.filter(classroom__teacher=viewer, student_id__in=ids)
        .values_list("student_id", flat=True)
    )
    if viewer.id in ids:
        allowed.add(viewer.id)
    if not allowed:
        return {}
    users = get_user_model().objects.filter(id__in=allowed).select_related("settings")
    names = {u.id: _name_of(u) for u in users}
    others = [i for i in names if i != viewer.id]
    if others:
        record_access(
            viewer.id, "teacher", purpose, others,
            request_path=request.get_full_path() if request is not None else "",
        )
    return names


def reveal_for_admin(user, reason, operator=""):
    """Break-glass reveal of one user's name, with a mandatory written reason."""
    reason = (reason or "").strip()
    if not reason:
        raise ValueError("A reason is required to reveal a name.")
    name = _name_of(user, fresh=True)
    full_reason = f"{reason} (operator: {operator})" if operator else reason
    record_access(None, "admin", "break_glass_reveal", [user.id], reason=full_reason)
    return name
