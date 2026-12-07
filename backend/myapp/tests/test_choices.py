"""Worded answers from a fixed set are picked from a dropdown (generators/_accept.choice).

A generator marks such an answer with `accept.choice`; `_make_problem_for_topic`
stores the options as the card's `choices`, the deck payload sends them so the
client shows a dropdown, and grading is unchanged (the picked option is the
answer).
"""
import json
from unittest import mock

from django.test import Client, SimpleTestCase, TestCase

from myapp.generators import LOCAL_GENERATORS
from myapp.generators import _accept as accept
from myapp.generators._steps import Steps
from myapp.models import Settings
from myapp.views.problems import _make_problem_for_topic
from .factories import make_course, make_topic, make_user, select

TODAY = "2026-03-02"
OPTIONS = ["removable", "jump", "infinite"]


def _classify():
    forms = accept.choice("jump", OPTIONS, "jump discontinuity")
    steps = Steps().step("The one-sided limits differ.").answer(forms[0]).done()
    return "What type of discontinuity does $f$ have at $x = 1$?", forms[0], steps, forms[1:]


def _typed():
    return "$1 + 1$", "2", Steps().step("Add.").answer("2").done()


class _Topic:
    id = 1

    def __init__(self, generator_name):
        self.generator_name = generator_name


class ChoiceFormsTests(SimpleTestCase):
    def test_options_survive_slicing_off_the_solution(self):
        forms = accept.choice("no", ["yes", "no"])
        self.assertEqual(forms[1:].options, ["yes", "no"])
        self.assertEqual(accept.yes_no(True)[0], "yes")

    def test_correct_answer_must_be_an_option(self):
        with self.assertRaises(ValueError):
            accept.choice("maybe", ["yes", "no"])


class ServedChoicesTests(SimpleTestCase):
    def _serve(self, generator):
        with mock.patch.dict(LOCAL_GENERATORS, {"fake_gen": generator}):
            return _make_problem_for_topic(_Topic("fake_gen"))

    def test_card_carries_the_options(self):
        made = self._serve(_classify)
        self.assertEqual(made["solution"], "jump")
        self.assertEqual(made["choices"], OPTIONS)
        self.assertIn("jump discontinuity", made["alternatives"])

    def test_typed_answers_have_no_choices(self):
        self.assertNotIn("choices", self._serve(_typed))

    def test_a_solution_outside_its_options_is_refused(self):
        forms = accept.choice("yes", ["yes", "no"])

        def broken():
            return "Q?", "maybe", Steps().step("x").answer("maybe").done(), forms[1:]
        with self.assertRaises(ValueError):
            self._serve(broken)


class DeckChoicesTests(TestCase):
    def setUp(self):
        patcher = mock.patch.dict(LOCAL_GENERATORS, {"fake_choice": _classify, "fake_typed": _typed})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        Settings.objects.update_or_create(user=self.user, defaults={"questions_per_day": 1})

    def _deck(self):
        return self.client.get(f"/deck/?today={TODAY}").json()

    def _check(self, answer):
        return self.client.post(
            f"/deck/check/?today={TODAY}&review=1",
            data=json.dumps({"answer": answer, "from_number": 1}),
            content_type="application/json",
        ).json()

    def test_payload_sends_the_options_and_the_pick_is_graded(self):
        select(self.user, make_topic(make_course(), generator_name="fake_choice"))
        data = self._deck()
        self.assertEqual(data["choices"], OPTIONS)
        self.assertNotIn("solution", data)
        self.assertFalse(self._check("removable")["correct"])
        self.assertTrue(self._check("jump")["correct"])

    def test_typed_card_payload_has_no_choices(self):
        select(self.user, make_topic(make_course(), generator_name="fake_typed"))
        self.assertNotIn("choices", self._deck())
