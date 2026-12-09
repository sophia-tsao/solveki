"""Tests for the per-user settings endpoint."""
import json
from unittest import mock

from django.test import TestCase, Client
from django.utils import timezone

from myapp.models import Settings, DailyDeck
from .factories import make_user, make_course, make_topic, select


class SettingsTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)

    def _patch(self, body):
        return self.client.patch(
            "/settings/", data=json.dumps(body), content_type="application/json"
        )

    def test_get_creates_defaults(self):
        response = self.client.get("/settings/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["language"], "en")
        self.assertEqual(data["questions_per_day"], 10)

    def test_update_language_and_count(self):
        response = self._patch({"language": "es", "questions_per_day": 5})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["language"], "es")
        self.assertEqual(data["questions_per_day"], 5)
        settings = Settings.load(self.user)
        self.assertEqual(settings.questions_per_day, 5)

    def test_questions_per_day_must_be_integer(self):
        response = self._patch({"questions_per_day": "lots"})
        self.assertEqual(response.status_code, 400)

    def test_questions_per_day_must_be_positive(self):
        response = self._patch({"questions_per_day": 0})
        self.assertEqual(response.status_code, 400)

    def test_questions_per_day_is_capped(self):
        self.assertEqual(self._patch({"questions_per_day": 100}).status_code, 200)
        response = self._patch({"questions_per_day": 101})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Settings.load(self.user).questions_per_day, 100)

    def test_partial_update_leaves_other_fields(self):
        self._patch({"language": "fr", "questions_per_day": 7})
        self._patch({"language": "de"})
        settings = Settings.load(self.user)
        self.assertEqual(settings.language, "de")
        self.assertEqual(settings.questions_per_day, 7)


class SettingsDeckResizeTests(TestCase):
    """Saving a new card count resizes today's deck immediately (grow only)."""

    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.course = make_course()
        self.topic = make_topic(self.course, generator_name="gcd")
        select(self.user, self.topic)
        Settings.objects.update_or_create(
            user=self.user, defaults={"questions_per_day": 10}
        )

    def _patch(self, body):
        return self.client.patch(
            "/settings/", data=json.dumps(body), content_type="application/json"
        )

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_increasing_count_grows_todays_deck(self, mock_gen):
        # Build today's deck at the current count of 10.
        self.assertEqual(self.client.get("/deck/").json()["total"], 10)

        self._patch({"questions_per_day": 15})

        deck = DailyDeck.objects.get(user=self.user)
        self.assertEqual(len(deck.problems), 15)
        self.assertEqual(self.client.get("/deck/").json()["total"], 15)

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_growth_preserves_progress(self, mock_gen):
        self.client.get("/deck/")  # build deck at 10
        self.client.post("/deck/advance/")
        self.client.post("/deck/advance/")  # now on problem 3 of 10

        self._patch({"questions_per_day": 15})

        deck = DailyDeck.objects.get(user=self.user)
        self.assertEqual(len(deck.problems), 15)
        self.assertEqual(deck.current_index, 2)  # progress untouched
        self.assertEqual(self.client.get("/deck/").json()["current_number"], 3)

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_decreasing_count_leaves_todays_deck_untouched(self, mock_gen):
        self.client.get("/deck/")  # build deck at 10

        self._patch({"questions_per_day": 5})

        deck = DailyDeck.objects.get(user=self.user)
        self.assertEqual(len(deck.problems), 10)  # not shrunk today
        self.assertEqual(deck.current_index, 0)

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_no_deck_yet_is_a_noop(self, mock_gen):
        # No deck built for today; saving should not create one.
        self._patch({"questions_per_day": 15})
        self.assertFalse(DailyDeck.objects.filter(user=self.user).exists())

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_decreasing_below_answered_reads_as_finished(self, mock_gen):
        # Reported bug: build a 15-card deck, answer 11, then lower the count to
        # 8. The practice page must read as finished (all 8 done), not keep
        # showing "12 of 15" as though nothing changed.
        self._patch({"questions_per_day": 15})
        self.client.get("/deck/")  # build 15-card deck
        for _ in range(11):
            self.client.post("/deck/advance/")  # answered 11 of 15

        self._patch({"questions_per_day": 8})

        data = self.client.get("/deck/").json()
        self.assertTrue(data.get("completed"))
        self.assertEqual(data["total"], 8)

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_decreasing_above_answered_caps_visible_total(self, mock_gen):
        # Lowering the count to a value still above progress caps the visible
        # total without losing the student's place.
        self._patch({"questions_per_day": 15})
        self.client.get("/deck/")
        for _ in range(3):
            self.client.post("/deck/advance/")  # on problem 4 of 15

        self._patch({"questions_per_day": 8})

        data = self.client.get("/deck/").json()
        self.assertFalse(data.get("completed"))
        self.assertEqual(data["current_number"], 4)
        self.assertEqual(data["total"], 8)

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_decreasing_then_increasing_restores_stored_cards(self, mock_gen):
        # The cap is display-only: the extra stored cards survive a decrease, so
        # bumping the count back up presents them again without regenerating.
        self._patch({"questions_per_day": 15})
        self.client.get("/deck/")
        self._patch({"questions_per_day": 8})
        self.assertEqual(self.client.get("/deck/").json()["total"], 8)

        self._patch({"questions_per_day": 15})

        deck = DailyDeck.objects.get(user=self.user)
        self.assertEqual(len(deck.problems), 15)  # never regenerated
        self.assertEqual(self.client.get("/deck/").json()["total"], 15)


# --- config/settings.py boot-time parsing and guards ----------------------
#
# These evaluate config/settings.py in a fresh interpreter with a controlled
# environment, so the module-level parsing and the "refuse to boot" guards run
# exactly as they do on Cloud Run. Every relevant variable is set explicitly
# (empty string = unset): _load_dotenv uses setdefault, so a developer's
# backend/.env can't fill in a variable the test means to leave out.
import os  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402

from django.conf import settings as django_settings  # noqa: E402
from django.test import SimpleTestCase, override_settings  # noqa: E402

_SETTINGS_VARS = (
    "DEBUG", "SECRET_KEY", "IDENTITY_PEPPER", "NAME_KMS_KEY",
    "CORS_ALLOWED_ORIGINS", "CSRF_TRUSTED_ORIGINS",
)


def _run_settings(code, **env_vars):
    env = {k: v for k, v in os.environ.items() if k != "DJANGO_SETTINGS_MODULE"}
    for name in _SETTINGS_VARS:
        env[name] = ""
    env.update(env_vars)
    return subprocess.run(
        [sys.executable, "-c", "import config.settings as s\n" + code],
        cwd=str(django_settings.BASE_DIR), env=env,
        capture_output=True, text=True, timeout=120,
    )


_PROD_OK = {
    "DEBUG": "0",
    "SECRET_KEY": "test-secret-key",
    "IDENTITY_PEPPER": "test-pepper",
    # Not validated at boot; privacy.py only hands it to Cloud KMS on first use.
    "NAME_KMS_KEY": "projects/p/locations/global/keyRings/r/cryptoKeys/k",
}


class CorsOriginsParsingTests(SimpleTestCase):
    """A trailing slash in CORS_ALLOWED_ORIGINS must not break the app.

    django-cors-headers rejects "https://host/" (corsheaders.E014), and system
    checks run before every management command, so one stray slash in the
    Cloud Run env var broke migrate, the seeders and the server itself.
    """

    def _origins(self, value):
        result = _run_settings(
            "import json; print(json.dumps([s.CORS_ALLOWED_ORIGINS, s.CSRF_TRUSTED_ORIGINS]))",
            DEBUG="1", CORS_ALLOWED_ORIGINS=value, CSRF_TRUSTED_ORIGINS=value,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout.strip().splitlines()[-1])

    def test_trailing_slash_is_stripped(self):
        cors, csrf = self._origins(" https://solveki.vercel.app/ ,http://localhost:5173//,")
        expected = ["https://solveki.vercel.app", "http://localhost:5173"]
        self.assertEqual(cors, expected)
        self.assertEqual(csrf, expected)

    def test_parsed_origins_pass_corsheaders_checks(self):
        from corsheaders.checks import check_settings

        cors, _ = self._origins("https://solveki.vercel.app/")
        with override_settings(CORS_ALLOWED_ORIGINS=cors):
            errors = check_settings()
        self.assertEqual([e.id for e in errors], [])


class ProductionSecretsRequiredTests(SimpleTestCase):
    """With DEBUG off, settings refuse to boot without the privacy secrets."""

    def _assert_refuses(self, missing):
        env = dict(_PROD_OK, **{missing: ""})
        result = _run_settings("print('booted')", **env)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("ImproperlyConfigured", result.stderr)
        self.assertIn(f"{missing} must be set", result.stderr)

    def test_missing_identity_pepper_refuses_to_boot(self):
        self._assert_refuses("IDENTITY_PEPPER")

    def test_missing_name_kms_key_refuses_to_boot(self):
        self._assert_refuses("NAME_KMS_KEY")

    def test_missing_secret_key_refuses_to_boot(self):
        self._assert_refuses("SECRET_KEY")

    def test_boots_when_all_are_set(self):
        result = _run_settings(
            "print(s.DEBUG, s.IDENTITY_PEPPER, s.ALLOW_DEV_NAME_KEY)", **_PROD_OK
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip().splitlines()[-1], "False test-pepper False")
