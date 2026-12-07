"""Switching a card between degrees and radians (generators/_angles.py, deck.set_angle_unit).

A fake local generator stands in for a real trig topic so each card's problem
and answer are predictable: it numbers its problems and says which unit it
was asked for.
"""
import itertools
import json
from unittest import mock

from django.test import Client, TestCase

from myapp.generators import LOCAL_GENERATORS
from myapp.generators._angles import RADIANS, angle_unit, angle_units
from myapp.generators._variants import with_variants
from myapp.models import DailyDeck, Settings
from myapp.views.problems import _make_problem_for_topic
from .factories import make_course, make_topic, make_user, select

TODAY = "2026-07-21"


def _fake_generators():
    """``fake_angle`` (either unit, degrees by default) and ``fake_plain`` (no angles)."""
    counter = itertools.count(1)

    def fake_angle():
        unit = angle_unit()
        n = next(counter)
        return f"Q{n} in {unit}", f"${n}$"

    def fake_plain():
        n = next(counter)
        return f"P{n}", f"${n}$"

    return {"fake_angle": fake_angle, "fake_plain": fake_plain}


class MakeProblemAngleUnitTests(TestCase):
    def setUp(self):
        patcher = mock.patch.dict(LOCAL_GENERATORS, _fake_generators())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.course = make_course()

    def test_switchable_problem_records_its_unit(self):
        topic = make_topic(self.course, generator_name="fake_angle")
        made = _make_problem_for_topic(topic)
        self.assertEqual(made["angle_unit"], "degrees")
        self.assertIsNone(made["variant"])
        made = _make_problem_for_topic(topic, angle_unit=RADIANS)
        self.assertEqual(made["angle_unit"], "radians")
        self.assertIn("in radians", made["problem"])

    def test_problem_without_angles_has_no_unit(self):
        made = _make_problem_for_topic(make_topic(self.course, generator_name="fake_plain"), angle_unit=RADIANS)
        self.assertNotIn("angle_unit", made)
        self.assertNotIn("variant", made)

    def test_records_the_question_type_picked(self):
        @with_variants
        def fake_typed():
            return f"Q in {angle_unit()}", "$1$"

        @fake_typed.variant("other")
        def _other():
            return f"Q2 in {angle_unit()}", "$2$"

        topic = make_topic(self.course, generator_name="fake_typed")
        with mock.patch.dict(LOCAL_GENERATORS, {"fake_typed": fake_typed}):
            made = _make_problem_for_topic(topic, variant="other", angle_unit=RADIANS)
            self.assertEqual((made["variant"], made["problem"]), ("other", "Q2 in radians"))
            with mock.patch("myapp.generators._variants.random.choices", return_value=["other"]):
                self.assertEqual(_make_problem_for_topic(topic)["variant"], "other")

    def test_generators_keep_their_default_outside_a_request(self):
        self.assertEqual(angle_unit(), "degrees")
        self.assertEqual(angle_unit(RADIANS), "radians")
        with angle_units(None) as record:
            self.assertEqual(angle_unit(RADIANS), "radians")
        self.assertEqual(record["used"], "radians")


class SetAngleUnitTests(TestCase):
    def setUp(self):
        patcher = mock.patch.dict(LOCAL_GENERATORS, _fake_generators())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.topic = make_topic(make_course(), generator_name="fake_angle")
        select(self.user, self.topic)
        Settings.objects.update_or_create(user=self.user, defaults={"questions_per_day": 3})

    def _deck(self):
        return self.client.get(f"/deck/?today={TODAY}").json()

    def _switch(self, unit, from_number=1):
        return self.client.post(
            f"/deck/angle-unit/?today={TODAY}&review=1",
            data=json.dumps({"unit": unit, "from_number": from_number}),
            content_type="application/json",
        )

    def _check(self, answer, from_number=1):
        return self.client.post(
            f"/deck/check/?today={TODAY}&review=1",
            data=json.dumps({"answer": answer, "from_number": from_number}),
            content_type="application/json",
        ).json()

    def _card(self):
        deck = DailyDeck.objects.get(user=self.user, date=TODAY)
        return deck.problems[deck.current_index]

    def test_payload_says_which_unit_the_problem_is_in(self):
        data = self._deck()
        self.assertEqual(data["angle_unit"], "degrees")
        self.assertIn("in degrees", data["problem"])

    def test_payload_has_no_unit_for_a_problem_without_angles(self):
        plain = make_topic(make_course(), topic_name="Plain", generator_name="fake_plain")
        self.topic.delete()
        select(self.user, plain)
        self.assertNotIn("angle_unit", self._deck())

    def test_switch_remakes_the_card_in_the_new_unit(self):
        before = self._deck()
        response = self._switch("radians")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["angle_unit"], "radians")
        self.assertIn("in radians", data["problem"])
        self.assertNotEqual(data["problem"], before["problem"])
        self.assertEqual(data["current_number"], 1)
        self.assertEqual(Settings.objects.get(user=self.user).angle_unit, "radians")
        # The new problem's own answer is the one graded.
        card = self._card()
        self.assertEqual(card["problem"], data["problem"])
        self.assertTrue(self._check(card["solution"])["correct"])

    def test_switch_keeps_the_cards_topic_and_kind(self):
        self._deck()
        before = self._card()
        self._switch("radians")
        after = self._card()
        self.assertEqual(after["topic_id"], before["topic_id"])
        self.assertEqual(after.get("kind"), before.get("kind"))

    def test_attempts_already_used_still_count(self):
        self._deck()
        self._check("wrong")
        data = self._switch("radians").json()
        self.assertEqual(data["attempt"], 2)

    def test_a_revealed_card_cant_switch(self):
        self._deck()
        self._check("wrong")
        self._check("wrong")
        self.assertEqual(self._switch("radians").status_code, 409)
        self.assertIn("in degrees", self._card()["problem"])

    def test_a_card_without_angles_cant_switch(self):
        plain = make_topic(make_course(), topic_name="Plain", generator_name="fake_plain")
        self.topic.delete()
        select(self.user, plain)
        self._deck()
        self.assertEqual(self._switch("radians").status_code, 409)

    def test_unknown_unit_is_refused(self):
        self._deck()
        self.assertEqual(self._switch("gradians").status_code, 400)
        self.assertEqual(Settings.objects.get(user=self.user).angle_unit, "")

    def test_stale_card_is_refused(self):
        self._deck()
        self.assertEqual(self._switch("radians", from_number=2).status_code, 409)
        self.assertIn("in degrees", self._card()["problem"])

    def test_later_cards_follow_the_choice(self):
        self._deck()
        self._switch("radians")
        data = self.client.post(
            f"/deck/advance/?today={TODAY}",
            data=json.dumps({"from_number": 1, "outcome": "correct_first"}),
            content_type="application/json",
        ).json()
        self.assertEqual(data["current_number"], 2)
        self.assertEqual(data["angle_unit"], "radians")
        self.assertIn("in radians", data["problem"])

    def test_a_tried_card_keeps_its_problem_when_the_choice_changes_elsewhere(self):
        first = self._deck()
        self._check("wrong")
        Settings.objects.filter(user=self.user).update(angle_unit="radians")
        self.assertEqual(self._deck()["problem"], first["problem"])

    def test_switching_back_to_the_same_unit_changes_nothing(self):
        first = self._deck()
        data = self._switch("degrees").json()
        self.assertEqual(data["problem"], first["problem"])
        self.assertEqual(Settings.objects.get(user=self.user).angle_unit, "degrees")

    def test_settings_expose_the_choice(self):
        self._deck()
        self._switch("radians")
        self.assertEqual(self.client.get("/settings/").json()["angle_unit"], "radians")
        response = self.client.patch(
            "/settings/", data=json.dumps({"angle_unit": "sideways"}), content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
