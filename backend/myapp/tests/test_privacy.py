"""Student privacy: encrypted names, access-checked reveals, the audit trail,
the admin commands and the KMS-wrapped key (see "Student privacy" in DESIGN.md).
"""
import base64
from io import StringIO
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase, override_settings

from myapp import privacy
from myapp.models import AccessEvent, Classroom, ClassEnrollment, Settings, WrappedKey
from .factories import make_user

User = get_user_model()


def make_teacher(**kwargs):
    user = make_user(**kwargs)
    s = Settings.load(user)
    s.role, s.role_chosen = Settings.TEACHER, True
    s.save()
    return user


def make_student(first, last):
    user = make_user()
    privacy.set_display_name(user, first, last)
    return user


class NameEncryptionTests(TestCase):
    def test_round_trip(self):
        blob = privacy.encrypt_name(7, "Ada Lovelace")
        self.assertNotIn(b"Ada", blob)
        self.assertEqual(privacy.decrypt_name(7, blob), "Ada Lovelace")

    def test_nonce_differs_each_time(self):
        self.assertNotEqual(privacy.encrypt_name(7, "Ada"), privacy.encrypt_name(7, "Ada"))

    def test_ciphertext_is_bound_to_its_user(self):
        # Copying one student's ciphertext onto another row doesn't decrypt.
        ada, ben = make_student("Ada", "L"), make_student("Ben", "K")
        ben_settings = Settings.objects.get(user=ben)
        ben_settings.display_name_ct = Settings.objects.get(user=ada).display_name_ct
        ben_settings.save()
        ben = User.objects.select_related("settings").get(id=ben.id)
        self.assertEqual(privacy.own_name(ben), f"Student {ben.id}")

    def test_student_name_is_not_stored_in_plain_text(self):
        ada = make_student("Ada", "Lovelace")
        ada.refresh_from_db()
        self.assertEqual((ada.first_name, ada.last_name), ("", ""))
        self.assertEqual(privacy.own_name(ada), "Ada Lovelace")


class RevealNamesTests(TestCase):
    def setUp(self):
        self.teacher = make_teacher(first_name="Ms", last_name="T")
        self.other_teacher = make_teacher()
        self.ada = make_student("Ada", "Lovelace")
        self.ben = make_student("Ben", "Ko")  # not in the teacher's class
        cls = Classroom.objects.create(teacher=self.teacher, name="P1", join_code="PRIV01")
        ClassEnrollment.objects.create(classroom=cls, student=self.ada)

    def test_teacher_sees_only_their_students_and_is_audited(self):
        names = privacy.reveal_names(self.teacher, [self.ada.id, self.ben.id], "class_roster")
        self.assertEqual(names, {self.ada.id: "Ada Lovelace"})
        event = AccessEvent.objects.get()
        self.assertEqual(
            (event.actor_id, event.actor_kind, event.purpose, event.student_ids),
            (self.teacher.id, "teacher", "class_roster", [self.ada.id]),
        )

    def test_reveal_writes_an_audit_log_line(self):
        with self.assertLogs("myapp.audit", level="INFO") as logs:
            privacy.reveal_names(self.teacher, [self.ada.id], "class_roster")
        self.assertIn('"name_reveal"', logs.output[0])
        self.assertNotIn("Ada", logs.output[0])

    def test_other_teacher_sees_nothing_and_nothing_is_audited(self):
        self.assertEqual(privacy.reveal_names(self.other_teacher, [self.ada.id], "class_roster"), {})
        self.assertFalse(AccessEvent.objects.exists())

    def test_own_name_is_not_audited(self):
        self.assertEqual(privacy.reveal_names(self.ada, [self.ada.id], "self"), {self.ada.id: "Ada Lovelace"})
        self.assertFalse(AccessEvent.objects.exists())

    def test_one_event_per_batch(self):
        cls2 = Classroom.objects.create(teacher=self.teacher, name="P2", join_code="PRIV02")
        ClassEnrollment.objects.create(classroom=cls2, student=self.ben)
        privacy.reveal_names(self.teacher, [self.ada.id, self.ben.id], "class_roster")
        self.assertEqual(AccessEvent.objects.get().student_ids, sorted([self.ada.id, self.ben.id]))

    def test_teacher_views_record_access(self):
        client = Client()
        client.force_login(self.teacher)
        cls = Classroom.objects.get(join_code="PRIV01")
        roster = client.get(f"/classes/{cls.id}/students/").json()["students"]
        self.assertEqual(roster[0]["name"], "Ada Lovelace")
        detail = client.get(f"/teacher/students/{self.ada.id}/").json()
        self.assertEqual(detail["student"]["name"], "Ada Lovelace")
        self.assertEqual(
            sorted(AccessEvent.objects.values_list("purpose", flat=True)),
            ["class_roster", "student_detail"],
        )

    def test_students_see_their_teachers_name(self):
        client = Client()
        client.force_login(self.ada)
        classes = client.get("/classes/mine/").json()["classes"]
        self.assertEqual(classes[0]["teacher"], "Ms T")


class AccessEventAppendOnlyTests(TestCase):
    def test_rows_cannot_be_edited_or_deleted(self):
        event = AccessEvent.objects.create(actor_id=1, actor_kind="admin", purpose="x", student_ids=[2])
        event.reason = "changed"
        with self.assertRaises(ValueError):
            event.save()
        with self.assertRaises(ValueError):
            event.delete()


class AdminCommandTests(TestCase):
    def setUp(self):
        self.ada = make_student("Ada", "Lovelace")

    def test_reveal_student_requires_a_reason(self):
        with self.assertRaises(CommandError):
            call_command("reveal_student", self.ada.id, "--reason", "  ")
        self.assertFalse(AccessEvent.objects.exists())

    def test_reveal_student_prints_the_name_and_audits(self):
        out = StringIO()
        call_command("reveal_student", self.ada.id, "--reason", "Ticket 45", "--operator", "op1", stdout=out)
        self.assertEqual(out.getvalue().strip(), "Ada Lovelace")
        event = AccessEvent.objects.get()
        self.assertEqual((event.actor_kind, event.student_ids), ("admin", [self.ada.id]))
        self.assertIn("Ticket 45", event.reason)
        self.assertIn("op1", event.reason)

    def test_find_user_by_email_is_audited_without_the_email(self):
        s = Settings.load(self.ada)
        s.email_lookup = privacy.email_lookup_key("ada@example.org")
        s.save()
        out = StringIO()
        call_command("find_user", "--email", " Ada@Example.org ", "--reason", "Ticket 46", stdout=out)
        self.assertEqual(out.getvalue().strip(), str(self.ada.id))
        event = AccessEvent.objects.get()
        self.assertEqual((event.purpose, event.student_ids), ("find_user_by_email", [self.ada.id]))
        self.assertNotIn("ada@example.org", event.reason.lower())

    def test_find_user_with_no_match_is_still_audited(self):
        out = StringIO()
        call_command("find_user", "--email", "nobody@example.org", "--reason", "Ticket 47", stdout=out)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(AccessEvent.objects.get().student_ids, [])


class PrivacyMigrateTests(TestCase):
    def test_migrates_legacy_rows(self):
        student = User.objects.create_user(
            username="104857600012345678901", email="s@example.org", first_name="Ada", last_name="L",
        )
        teacher = User.objects.create_user(
            username="104857600012345678902", email="t@example.org", first_name="Ms", last_name="T",
        )
        s = Settings.load(teacher)
        s.role = Settings.TEACHER
        s.save()
        e2e = User.objects.create_user(username="e2e-user")

        call_command("privacy_migrate", stdout=StringIO())

        student.refresh_from_db()
        teacher.refresh_from_db()
        e2e.refresh_from_db()
        self.assertEqual(student.username, privacy.login_key("104857600012345678901"))
        self.assertEqual((student.email, student.first_name, student.last_name), ("", "", ""))
        self.assertEqual(privacy.own_name(User.objects.get(id=student.id)), "Ada L")
        self.assertEqual(Settings.objects.get(user=student).email_lookup, privacy.email_lookup_key("s@example.org"))
        # Teachers keep their plain-text name but lose the email.
        self.assertEqual((teacher.email, teacher.get_full_name()), ("", "Ms T"))
        self.assertEqual(e2e.username, "e2e-user")

        # Re-running changes nothing.
        out = StringIO()
        call_command("privacy_migrate", stdout=out)
        self.assertIn("0 usernames hashed", out.getvalue())


class KmsWrappedKeyTests(TestCase):
    """With NAME_KMS_KEY set, the data key is made in-service and stored wrapped."""

    KEY = "projects/p/locations/l/keyRings/r/cryptoKeys/k"

    def setUp(self):
        privacy._reset_key_cache()
        self.addCleanup(privacy._reset_key_cache)

    @staticmethod
    def fake_kms(key_name, op, payload):
        # A reversible stand-in for KMS: "wrap" by prefixing.
        if op == "encrypt":
            raw = base64.b64decode(payload["plaintext"])
            return {"ciphertext": base64.b64encode(b"wrapped:" + raw).decode()}
        raw = base64.b64decode(payload["ciphertext"])
        assert raw.startswith(b"wrapped:")
        return {"plaintext": base64.b64encode(raw[len(b"wrapped:"):]).decode()}

    @override_settings(NAME_KMS_KEY=KEY, ALLOW_DEV_NAME_KEY=False)
    def test_key_is_created_once_then_unwrapped(self):
        with mock.patch.object(privacy, "_kms_post", side_effect=self.fake_kms) as kms:
            blob = privacy.encrypt_name(1, "Ada")
            row = WrappedKey.objects.get()
            self.assertEqual(row.kms_key, self.KEY)
            self.assertEqual([c.args[1] for c in kms.call_args_list], ["encrypt"])

            privacy._reset_key_cache()  # a new instance starts up
            self.assertEqual(privacy.decrypt_name(1, blob), "Ada")
            self.assertEqual([c.args[1] for c in kms.call_args_list], ["encrypt", "decrypt"])
        self.assertEqual(WrappedKey.objects.count(), 1)

    @override_settings(NAME_KMS_KEY="", ALLOW_DEV_NAME_KEY=False)
    def test_refuses_without_a_key_outside_dev(self):
        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured):
            privacy.encrypt_name(1, "Ada")


@override_settings(STORAGES={
    **settings.STORAGES,
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class PrivateAdminTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_superuser(username="admin", password="pw")
        self.client.force_login(admin_user)
        self.ada = make_student("Ada", "Lovelace")
        User.objects.filter(id=self.ada.id).update(email="ada@example.org")

    def test_user_list_shows_no_email_or_name(self):
        res = self.client.get("/admin/auth/user/")
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, "ada@example.org")
        self.assertNotContains(res, "Lovelace")

    def test_text_search_does_not_crash(self):
        for url in ("/admin/auth/user/?q=ada", "/admin/myapp/settings/?q=ada",
                    "/admin/myapp/problemreport/?q=ada"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_settings_page_hides_ciphertext(self):
        res = self.client.get(f"/admin/myapp/settings/{Settings.objects.get(user=self.ada).id}/change/")
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, "display_name_ct")
        self.assertNotContains(res, "email_lookup")

    def test_access_events_are_read_only(self):
        event = AccessEvent.objects.create(actor_id=1, actor_kind="admin", purpose="x", student_ids=[2])
        self.assertEqual(self.client.get("/admin/myapp/accessevent/").status_code, 200)
        self.assertEqual(self.client.get("/admin/myapp/accessevent/add/").status_code, 403)
        res = self.client.post(f"/admin/myapp/accessevent/{event.id}/delete/", {"post": "yes"})
        self.assertEqual(res.status_code, 403)
        self.assertTrue(AccessEvent.objects.filter(id=event.id).exists())


class SeedDemoLookupTests(TestCase):
    """seed_demo_sm2 finds a demo account whose email was blanked by the privacy
    change, through the keyed `email_lookup` hash, and never picks an admin."""

    EMAIL = "demo.student@example.com"

    def setUp(self):
        from .factories import make_course, make_topic

        course = make_course(course_name="Grade 5", grade_level=5)
        for i in range(34):
            make_topic(course, topic_name=f"Demo topic {i}")
        lookup = privacy.email_lookup_key(self.EMAIL)
        # An admin sharing the email (lower id) must be skipped.
        self.admin = make_user(email="", is_staff=True)
        Settings.objects.update_or_create(user=self.admin, defaults={"email_lookup": lookup})
        self.student = make_user(email="")
        Settings.objects.update_or_create(user=self.student, defaults={"email_lookup": lookup})

    def test_seeds_the_account_found_by_email_lookup(self):
        from myapp.management.commands import seed_demo_sm2
        from myapp.models import DailyPractice, TopicReview, UserTopicSelection

        out = StringIO()
        with mock.patch.object(seed_demo_sm2, "DEMO_ACCOUNTS",
                               [(self.EMAIL, "test", {5: 34})]):
            call_command("seed_demo_sm2", "--today", "2026-08-18", stdout=out)

        self.assertEqual(UserTopicSelection.objects.filter(user=self.student).count(), 34)
        self.assertEqual(TopicReview.objects.filter(user=self.student).count(), 34)
        self.assertTrue(DailyPractice.objects.filter(user=self.student).exists())
        self.assertFalse(UserTopicSelection.objects.filter(user=self.admin).exists())
        self.assertIn(f"(id {self.student.id})", out.getvalue())

    def test_unknown_email_is_an_error(self):
        with mock.patch("myapp.management.commands.seed_demo_sm2.DEMO_ACCOUNTS",
                        [("nobody@example.com", "test", {5: 34})]):
            with self.assertRaises(CommandError):
                call_command("seed_demo_sm2", stdout=StringIO())
