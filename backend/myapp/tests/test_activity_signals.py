"""Tests for the unusual-activity signals and the teacher check-in notes.

Covers classifying a card's page-focus measurements (a side-panel-like resize
counts; time away and look-alikes must not), raising one
`ActivityFlag` per deck-day with `Settings.flag_count` bumped once, wiring
through the deck advance, the teacher home's `check_in` item and the student
page's notes, and that none of it reaches the student.
"""
import datetime
import json
from unittest import mock

from django.contrib.admin.sites import site
from django.test import Client, TestCase

from myapp import activity_signals as sig
from myapp.models import ActivityFlag, AnswerRecord, Settings
from .factories import make_course, make_topic, make_user, select
from .test_classes_assignments import make_teacher
from .test_teacher_dashboard import TODAY, enroll, make_class

# Google Lens on desktop Chrome, as measured: ~2s after the page lost focus it
# narrowed by about half inside an unchanged window.
LENS = {"after_blur_ms": 2000, "dw": -0.473, "dh": -0.012, "outer": False, "zoom": False}


def focus(**fields):
    return {"hidden_ms": 0, "blur_ms": 0, "blurs": 0, "resizes": [], **fields}


def record(user, outcome="correct_first", unusual=False, date=TODAY, assignment=None, topic=None):
    return AnswerRecord.objects.create(
        user=user, topic=topic, date=date, outcome=outcome, unusual=unusual, assignment=assignment,
    )


class ClassifyTests(TestCase):
    def test_side_panel_resize_counts(self):
        self.assertEqual(sig.count_panel_opens(sig.parse_focus(focus(resizes=[LENS]))), 1)

    def test_look_alikes_do_not_count(self):
        look_alikes = [
            {**LENS, "outer": True},            # window snapped or resized
            {**LENS, "zoom": True},             # zoom
            {**LENS, "after_blur_ms": 9000},    # long after leaving focus
            {**LENS, "after_blur_ms": None},    # no focus loss at all
            {**LENS, "dw": -0.05},              # barely narrower
            {**LENS, "dw": 0.47},               # wider: a panel closing
        ]
        self.assertEqual(sig.count_panel_opens(sig.parse_focus(focus(resizes=look_alikes))), 0)

    def test_unusual_needs_a_correct_answer(self):
        panel = sig.parse_focus(focus(resizes=[LENS]))
        self.assertTrue(sig.is_unusual_card(panel, "correct_first"))
        self.assertTrue(sig.is_unusual_card(panel, "correct_second"))
        self.assertFalse(sig.is_unusual_card(panel, "incorrect"))

    def test_time_away_alone_is_not_unusual(self):
        # Switching tabs or apps, however long, is not a panel opening.
        away = sig.parse_focus(focus(hidden_ms=600_000, blur_ms=600_000, blurs=50))
        self.assertFalse(sig.is_unusual_card(away, "correct_first"))
        self.assertEqual(sig.card_signals(away, "correct_first")["unusual"], False)

    def test_garbage_reads_as_nothing(self):
        for raw in (None, "x", 5, [], {"hidden_ms": "lots", "blur_ms": True, "resizes": "no"}):
            self.assertEqual(sig.card_signals(raw, "correct_first"),
                             {"hidden_ms": 0, "blur_ms": 0, "panel_opens": 0, "unusual": False})

    def test_malformed_resize_entries_never_pass_as_panels(self):
        parsed = sig.parse_focus(focus(resizes=[
            "x", {"dw": -0.5}, {"dw": -0.5, "dh": 0, "after_blur_ms": 100},  # outer/zoom missing
        ] + [LENS] * 20))
        # Only the first 10 entries are read; of those, 2 are dropped as malformed.
        self.assertEqual(len(parsed["resizes"]), 8)
        self.assertEqual(sig.count_panel_opens(parsed), 7)

    def test_values_are_clamped(self):
        parsed = sig.parse_focus(focus(hidden_ms=10**12, blur_ms=-5, blurs=10**9))
        self.assertEqual((parsed["hidden_ms"], parsed["blur_ms"], parsed["blurs"]), (600_000, 0, 1000))


class MaybeFlagTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.topic = make_topic(make_course())

    def answer(self, *unusual):
        for u in unusual:
            record(self.user, unusual=u, topic=self.topic)
        return sig.maybe_flag(self.user, TODAY, None)

    def test_below_the_thresholds_raises_nothing(self):
        self.assertIsNone(self.answer(True, True, False))                  # only 2 unusual
        self.assertIsNone(self.answer(*[False] * 8))                       # 2 of 11 < 30%
        self.assertFalse(ActivityFlag.objects.exists())
        self.assertEqual(Settings.load(self.user).flag_count, 0)

    def test_flag_is_raised_once_and_kept_up_to_date(self):
        flag = self.answer(True, True, True)
        self.assertEqual((flag.unusual_cards, flag.graded_cards), (3, 3))
        self.answer(True, False)
        self.assertEqual(ActivityFlag.objects.count(), 1)
        flag.refresh_from_db()
        self.assertEqual((flag.unusual_cards, flag.graded_cards), (4, 5))
        self.assertEqual(Settings.load(self.user).flag_count, 1)

    def test_each_day_and_deck_counts_separately(self):
        self.answer(True, True, True)
        for _ in range(3):
            record(self.user, unusual=True, topic=self.topic, date=TODAY - datetime.timedelta(days=1))
        sig.maybe_flag(self.user, TODAY - datetime.timedelta(days=1), None)
        self.assertEqual(ActivityFlag.objects.count(), 2)
        self.assertEqual(Settings.load(self.user).flag_count, 2)


@mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
class AdvanceSignalsTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.topic = make_topic(make_course(), generator_name="gcd")
        select(self.user, self.topic)
        Settings.objects.update_or_create(user=self.user, defaults={"questions_per_day": 6})
        self.day = "2026-07-21"

    def advance(self, body):
        return self.client.post(
            f"/deck/advance/?today={self.day}", data=json.dumps(body), content_type="application/json",
        )

    def test_advance_stores_the_card_signals(self, _gen):
        self.client.get(f"/deck/?today={self.day}")
        self.advance({"outcome": "correct_first", "seconds": 20,
                      "focus": focus(blur_ms=8000, blurs=1, resizes=[LENS])})
        row = AnswerRecord.objects.get(user=self.user)
        self.assertEqual((row.hidden_ms, row.blur_ms, row.panel_opens, row.unusual), (0, 8000, 1, True))

    def test_older_bodies_still_advance(self, _gen):
        self.client.get(f"/deck/?today={self.day}")
        self.advance({"outcome": "correct_first", "from_number": 1, "seconds": 5})
        row = AnswerRecord.objects.get(user=self.user)
        self.assertEqual((row.panel_opens, row.unusual), (0, False))

    def test_student_is_never_told(self, _gen):
        self.client.get(f"/deck/?today={self.day}")
        quiet = self.advance({"outcome": "correct_first", "focus": focus()}).json()
        bodies = [quiet]
        for _ in range(3):
            bodies.append(self.advance({"outcome": "correct_first", "focus": focus(resizes=[LENS])}).json())
        self.assertEqual(Settings.load(self.user).flag_count, 1)
        # The responses look the same as for a student nothing was noted for.
        self.assertEqual({k for b in bodies for k in b}, set(quiet))
        me = self.client.get("/auth/me/").content.decode()
        for text in [*(json.dumps(b) for b in bodies), me]:
            for word in ("flag", "unusual", "check_in", "panel"):
                self.assertNotIn(word, text)


class TeacherCheckInTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.teacher = make_teacher()
        self.topic = make_topic(make_course())
        self.p1 = make_class(self.teacher)
        self.ada = make_user(first_name="Ada")
        enroll(self.p1, self.ada)
        ActivityFlag.objects.create(user=self.ada, date=TODAY, unusual_cards=4, graded_cards=6)
        self.client.force_login(self.teacher)

    def test_teacher_home_suggests_a_check_in_without_accusing(self):
        data = self.client.get("/teacher/overview/summary/", {"today": TODAY.isoformat()}).json()
        item = next(i for i in data["needs_attention"] if i["type"] == "check_in")
        self.assertEqual((item["student_id"], item["name"], item["severity"]), (self.ada.id, "Ada", "info"))
        self.assertEqual(item["headline"], "Worth a check-in: Ada")
        self.assertIn("4 of 6 answers were correct right after opening a browser side panel", item["note"])
        self.assertIn("not as proof", item["note"])
        for word in ("cheat", "suspicious", "flag"):
            self.assertNotIn(word, (item["headline"] + item["note"]).lower())

    def test_old_flags_drop_off_the_home(self):
        ActivityFlag.objects.all().update(date=TODAY - datetime.timedelta(days=8))
        data = self.client.get("/teacher/overview/summary/", {"today": TODAY.isoformat()}).json()
        self.assertFalse(any(i["type"] == "check_in" for i in data["needs_attention"]))

    def test_student_page_lists_check_ins(self):
        data = self.client.get(f"/teacher/students/{self.ada.id}/?today={TODAY}").json()
        self.assertEqual(len(data["check_ins"]), 1)
        self.assertEqual(data["check_ins"][0]["headline"], "Worth a check-in")

    def test_students_cannot_read_teacher_views(self):
        self.client.force_login(self.ada)
        self.assertIn(self.client.get("/teacher/overview/summary/").status_code, (403, 404))
        self.assertIn(self.client.get(f"/teacher/students/{self.ada.id}/").status_code, (403, 404))


class AdminTests(TestCase):
    def test_flag_count_is_listed_next_to_the_user_id_only(self):
        admin = site._registry[Settings]
        self.assertIn("flag_count", admin.list_display)
        self.assertIn(ActivityFlag, site._registry)
        self.assertNotIn("user", site._registry[ActivityFlag].list_display)


class PanelDelayBoundaryTests(TestCase):
    """PANEL_MAX_DELAY_MS is inclusive: 4000 ms after the blur counts, 4001 doesn't."""

    def opens(self, after_blur_ms):
        resize = {**LENS, "after_blur_ms": after_blur_ms}
        return sig.count_panel_opens(sig.parse_focus(focus(resizes=[resize])))

    def test_boundary(self):
        self.assertEqual(sig.PANEL_MAX_DELAY_MS, 4000)
        self.assertEqual(self.opens(4000), 1)
        self.assertEqual(self.opens(4000.5), 0)
        self.assertEqual(self.opens(4001), 0)
        self.assertEqual(self.opens(0), 1)


class ActivityFlagUniquenessTests(TestCase):
    """One flag per (user, date, deck), the review deck (assignment NULL) included."""

    def setUp(self):
        self.user = make_user()
        self.topic = make_topic(make_course())

    def test_second_review_deck_flag_for_a_day_is_rejected(self):
        # A plain unique constraint lets NULLs repeat; nulls_distinct=False
        # (Postgres 15+) makes the review deck's NULL assignment collide too.
        from django.db import IntegrityError, transaction

        ActivityFlag.objects.create(user=self.user, date=TODAY, assignment=None,
                                    unusual_cards=3, graded_cards=3)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ActivityFlag.objects.create(user=self.user, date=TODAY, assignment=None,
                                        unusual_cards=3, graded_cards=3)
        self.assertEqual(ActivityFlag.objects.count(), 1)

    def _rival_already_flagged(self):
        """Another advance's request created today's flag and bumped the count."""
        for _ in range(4):
            record(self.user, unusual=True, topic=self.topic)
        rival = ActivityFlag.objects.create(user=self.user, date=TODAY, assignment=None,
                                            unusual_cards=3, graded_cards=3)
        Settings.load(self.user)
        Settings.objects.filter(user=self.user).update(flag_count=1)
        return rival

    def test_lost_create_race_does_not_double_count(self):
        # This request's lookup ran before the rival committed, so its INSERT
        # hits the unique constraint (a real IntegrityError) and must reuse the
        # rival's flag without bumping flag_count again.
        from django.db.models.query import QuerySet

        rival = self._rival_already_flagged()
        real_get = QuerySet.get
        stale = []

        def stale_get(qs, *args, **kwargs):
            if qs.model is ActivityFlag and not stale:
                stale.append(True)
                raise ActivityFlag.DoesNotExist
            return real_get(qs, *args, **kwargs)

        with mock.patch.object(QuerySet, "get", autospec=True, side_effect=stale_get):
            flag = sig.maybe_flag(self.user, TODAY, None)

        self.assertEqual(stale, [True], "race was not simulated")
        self.assertEqual(flag.id, rival.id)
        self.assertEqual((flag.unusual_cards, flag.graded_cards), (4, 4))
        self.assertEqual(ActivityFlag.objects.count(), 1)
        self.assertEqual(Settings.load(self.user).flag_count, 1)

    def test_integrity_error_from_get_or_create_is_absorbed(self):
        # The outer `except IntegrityError` in maybe_flag: the create raises
        # straight out of get_or_create.
        from django.db import IntegrityError

        rival = self._rival_already_flagged()
        with mock.patch.object(ActivityFlag.objects, "get_or_create",
                               side_effect=IntegrityError("duplicate key")):
            flag = sig.maybe_flag(self.user, TODAY, None)

        self.assertEqual(flag.id, rival.id)
        self.assertEqual((flag.unusual_cards, flag.graded_cards), (4, 4))
        self.assertEqual(Settings.load(self.user).flag_count, 1)
