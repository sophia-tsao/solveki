"""Tests for authentication endpoints and the shared auth guard.

The Google login flow is exercised with `verify_oauth2_token` mocked, so no
network call or real Google token is needed.
"""
import json
from unittest import mock

from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model

from myapp import privacy
from myapp.models import Settings
from .factories import make_user

User = get_user_model()


class MeTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_me_anonymous(self):
        response = self.client.get("/auth/me/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"authenticated": False})

    def test_me_authenticated(self):
        user = make_user(first_name="Ada", last_name="Lovelace")
        self.client.force_login(user)
        response = self.client.get("/auth/me/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["authenticated"])
        self.assertNotIn("email", data["user"])
        self.assertEqual(data["user"]["name"], "Ada Lovelace")
        self.assertEqual(data["user"]["id"], user.id)  # the Support ID


@override_settings(GOOGLE_OAUTH_CLIENT_ID="test-client-id")
class GoogleLoginTests(TestCase):
    def setUp(self):
        self.client = Client()

    def _post(self, body):
        return self.client.post(
            "/auth/google/",
            data=json.dumps(body),
            content_type="application/json",
        )

    def test_missing_credential(self):
        response = self._post({})
        self.assertEqual(response.status_code, 400)

    def test_invalid_json(self):
        response = self.client.post(
            "/auth/google/", data="not json", content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    @override_settings(GOOGLE_OAUTH_CLIENT_ID="")
    def test_not_configured(self):
        response = self._post({"credential": "abc"})
        self.assertEqual(response.status_code, 500)

    @mock.patch("myapp.views.google_id_token.verify_oauth2_token")
    def test_invalid_token(self, mock_verify):
        mock_verify.side_effect = ValueError("bad token")
        response = self._post({"credential": "abc"})
        self.assertEqual(response.status_code, 401)

    @mock.patch("myapp.views.google_id_token.verify_oauth2_token")
    def test_unverified_email(self, mock_verify):
        mock_verify.return_value = {
            "email": "user@example.com",
            "email_verified": False,
            "sub": "google-sub-1",
        }
        response = self._post({"credential": "abc"})
        self.assertEqual(response.status_code, 401)

    @mock.patch("myapp.views.google_id_token.verify_oauth2_token")
    def test_creates_user_on_first_login_keeping_no_google_identity(self, mock_verify):
        mock_verify.return_value = {
            "email": "new@example.com",
            "email_verified": True,
            "sub": "google-sub-42",
            "given_name": "New",
            "family_name": "User",
            "picture": "https://example.com/p.png",
        }
        response = self._post({"credential": "abc"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["authenticated"])
        self.assertTrue(data["is_new_user"])
        self.assertNotIn("email", data["user"])
        user = User.objects.get(username=privacy.login_key("google-sub-42"))
        self.assertTrue(user.username.startswith("g_"))
        self.assertNotIn("google-sub-42", user.username)
        self.assertEqual((user.email, user.first_name, user.last_name), ("", "", ""))
        self.assertEqual(
            Settings.objects.get(user=user).email_lookup, privacy.email_lookup_key("NEW@example.com"),
        )
        self.assertFalse(User.objects.filter(username="google-sub-42").exists())

    @mock.patch("myapp.views.google_id_token.verify_oauth2_token")
    def test_returning_user_is_the_same_account(self, mock_verify):
        mock_verify.return_value = {"email": "a@example.com", "email_verified": True, "sub": "s-7"}
        first = self._post({"credential": "abc"}).json()["user"]["id"]
        mock_verify.return_value = {"email": "b@example.com", "email_verified": True, "sub": "s-7"}
        response = self._post({"credential": "abc"})
        self.assertFalse(response.json()["is_new_user"])
        self.assertEqual(response.json()["user"]["id"], first)
        self.assertEqual(
            Settings.objects.get(user_id=first).email_lookup, privacy.email_lookup_key("b@example.com"),
        )

    @mock.patch("myapp.views.google_id_token.verify_oauth2_token")
    def test_legacy_account_is_migrated_on_login(self, mock_verify):
        # An account made before the privacy change: raw sub, email, plain name.
        legacy = User.objects.create_user(
            username="google-sub-42", email="old@example.com", first_name="Ada", last_name="Lovelace",
        )
        mock_verify.return_value = {
            "email": "fresh@example.com", "email_verified": True, "sub": "google-sub-42",
        }
        response = self._post({"credential": "abc"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["is_new_user"])
        self.assertEqual(response.json()["user"]["name"], "Ada Lovelace")
        legacy.refresh_from_db()
        self.assertEqual(legacy.username, privacy.login_key("google-sub-42"))
        self.assertEqual((legacy.email, legacy.first_name, legacy.last_name), ("", "", ""))
        self.assertIsNotNone(Settings.objects.get(user=legacy).display_name_ct)
        self.assertEqual(User.objects.count(), 1)

    @mock.patch("myapp.views.google_id_token.verify_oauth2_token")
    def test_login_logs_contain_no_email_or_name(self, mock_verify):
        mock_verify.return_value = {
            "email": "secret@example.com", "email_verified": True, "sub": "google-sub-9",
            "given_name": "Secret", "family_name": "Person",
        }
        with self.assertLogs("myapp", level="DEBUG") as logs:
            self._post({"credential": "the-token"})
        text = " | ".join(logs.output)
        for leaked in ("secret@example.com", "Secret", "Person", "the-token", "google-sub-9"):
            self.assertNotIn(leaked, text)


class TestLoginTests(TestCase):
    """The E2E test-login endpoint is invisible unless explicitly enabled."""

    def setUp(self):
        self.client = Client()

    def test_disabled_by_default(self):
        # ENABLE_TEST_LOGIN is off by default, so the route 404s.
        response = self.client.post("/auth/test-login/")
        self.assertEqual(response.status_code, 404)
        self.assertFalse(self.client.get("/auth/me/").json()["authenticated"])

    @override_settings(ENABLE_TEST_LOGIN=True)
    def test_logs_in_when_enabled(self):
        response = self.client.post("/auth/test-login/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["authenticated"])
        self.assertEqual(data["user"]["name"], "E2E User")
        # A real session is established: the follow-up request is authenticated.
        self.assertTrue(self.client.get("/auth/me/").json()["authenticated"])

    @override_settings(ENABLE_TEST_LOGIN=True)
    def test_reuses_same_user(self):
        self.client.post("/auth/test-login/")
        self.client.post("/auth/test-login/")
        self.assertEqual(User.objects.filter(username="e2e-user").count(), 1)

    @override_settings(ENABLE_TEST_LOGIN=True)
    def test_resets_state_on_login(self):
        from myapp.models import Course, Topic, UserTopicSelection, Settings, DailyDeck
        from django.utils import timezone

        # First login creates the user; seed some state onto it.
        self.client.post("/auth/test-login/")
        user = User.objects.get(username="e2e-user")
        course = Course.objects.create(course_name="C", grade_level=1)
        topic = Topic.objects.create(topic_name="T", course=course, generator_name="addition")
        UserTopicSelection.objects.create(user=user, topic=topic)
        Settings.objects.update_or_create(user=user, defaults={"questions_per_day": 3})
        DailyDeck.objects.create(user=user, date=timezone.localdate(), problems=[], current_index=0)

        # A fresh login wipes selections, decks, and resets settings to defaults,
        # except that the user is a student who has already chosen that role.
        self.client.post("/auth/test-login/")
        self.assertFalse(UserTopicSelection.objects.filter(user=user).exists())
        self.assertFalse(DailyDeck.objects.filter(user=user).exists())
        reset = Settings.objects.get(user=user)
        self.assertEqual(reset.questions_per_day, 10)
        self.assertEqual(reset.role, Settings.STUDENT)
        self.assertTrue(reset.role_chosen)

    @override_settings(ENABLE_TEST_LOGIN=True)
    def test_test_user_skips_the_role_picker(self):
        # The app shows only the role picker until role_chosen is true, which
        # would block every E2E test; the test user must enter the student app.
        user = self.client.post("/auth/test-login/").json()["user"]
        self.assertEqual(user["role"], "student")
        self.assertTrue(user["role_chosen"])


class LogoutAndDeleteTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_logout(self):
        user = make_user()
        self.client.force_login(user)
        response = self.client.post("/auth/logout/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        # Subsequent request is anonymous.
        self.assertFalse(self.client.get("/auth/me/").json()["authenticated"])

    def test_delete_account_requires_auth(self):
        response = self.client.delete("/auth/delete/")
        self.assertEqual(response.status_code, 401)

    def test_delete_account(self):
        user = make_user()
        self.client.force_login(user)
        response = self.client.delete("/auth/delete/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(id=user.id).exists())


class AuthGuardTests(TestCase):
    """Every protected endpoint must 401 for anonymous callers."""

    def setUp(self):
        self.client = Client()

    def test_protected_endpoints_reject_anonymous(self):
        cases = [
            ("get", "/deck/"),
            ("post", "/deck/advance/"),
            ("get", "/settings/"),
            ("get", "/courses/"),
            ("get", "/courses/1/topics"),
        ]
        for method, url in cases:
            with self.subTest(url=url):
                response = getattr(self.client, method)(url)
                self.assertEqual(response.status_code, 401)


@override_settings(PERF_LOGIN_TOKEN="s3cret")
class PerfLoginTests(TestCase):
    """auth/perf-login/ signs in only the perf account, only with the token."""

    def setUp(self):
        self.client = Client()
        self.perf_user = make_user(username="seed_perf_stu")

    def _post(self, token):
        headers = {"X-Perf-Token": token} if token is not None else {}
        return self.client.post("/auth/perf-login/", headers=headers)

    def test_right_token_signs_in_the_perf_account(self):
        response = self._post("s3cret")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/auth/me/").json()["user"]["id"], self.perf_user.id)

    def test_wrong_or_missing_token_is_404(self):
        self.assertEqual(self._post("nope").status_code, 404)
        self.assertEqual(self._post(None).status_code, 404)
        self.assertFalse(self.client.get("/auth/me/").json()["authenticated"])

    @override_settings(PERF_LOGIN_TOKEN="")
    def test_off_without_a_configured_token(self):
        # Production has no token: even an empty header must not match.
        self.assertEqual(self._post("").status_code, 404)

    def test_missing_perf_account_is_404(self):
        self.perf_user.delete()
        self.assertEqual(self._post("s3cret").status_code, 404)

    def test_keeps_history_but_clears_decks(self):
        # Unlike test-login, perf-login keeps the seeded history; it only drops
        # the decks, so the check's next /deck/ builds one from scratch.
        import datetime
        from myapp.models import DailyDeck
        Settings.objects.create(user=self.perf_user, questions_per_day=25)
        DailyDeck.objects.create(user=self.perf_user, date=datetime.date.today(), problems=[])
        self._post("s3cret")
        self.assertEqual(Settings.load(self.perf_user).questions_per_day, 25)
        self.assertFalse(DailyDeck.objects.filter(user=self.perf_user).exists())
