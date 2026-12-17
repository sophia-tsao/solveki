"""Tests for the diagnostic onboarding flow.

Two layers: the pure unit-taxonomy/seeding logic in ``myapp.diagnostic_config``
(no DB), and the three HTTP endpoints that resolve it against real courses/topics
and write selections + SM-2 schedule.
"""
import json
import random
from fractions import Fraction
from unittest import mock

from django.test import TestCase, SimpleTestCase, Client

from myapp.models import (
    Assignment, AssignmentClass, AssignmentTopic, ClassEnrollment, Classroom,
    UserTopicSelection, TopicReview,
)
from myapp.diagnostic_config import (
    COURSE_UNITS,
    NUM_CALIBRATION_PROBLEMS,
    assess_section,
    band_for_score,
    current_unit_topic_names,
    learned_unit_topic_names,
    learned_units,
    plan_calibration,
    seed_state_for_band,
    topic_order_key,
    units_for_course,
)
from myapp.generators._format import num
from myapp.management.commands.seed_courses import CURRICULUM, EXAM_PREP_COURSES
from .factories import make_user, make_course, make_topic


class SeedBandTests(SimpleTestCase):
    """The pure SM-2 seeding bands, exercised without a database."""

    def test_seed_state_lands_each_band_in_its_bucket(self):
        # Intervals must land each band in its dashboard mastery bucket
        # (New <=1, Learning 2-5, Familiar 6-20, Proficient >=21).
        self.assertEqual(seed_state_for_band("new"), (2.5, 0, 0))
        _, learning_interval, _ = seed_state_for_band("learning")
        self.assertTrue(2 <= learning_interval <= 5)
        _, familiar_interval, _ = seed_state_for_band("familiar")
        self.assertTrue(6 <= familiar_interval <= 20)
        _, proficient_interval, _ = seed_state_for_band("proficient")
        self.assertGreaterEqual(proficient_interval, 21)

    def test_bands_by_section(self):
        # The current unit is being learned now: never above "learning".
        self.assertEqual(band_for_score("current_unit", 1.0), "learning")
        self.assertEqual(band_for_score("current_unit", 0.5), "new")
        # Earlier reached units of the current course.
        self.assertEqual(band_for_score("current", 1.0), "familiar")
        self.assertEqual(band_for_score("current", 0.6), "learning")
        self.assertEqual(band_for_score("current", 0.0), "new")
        # The prior-year course spans the whole ladder.
        self.assertEqual(band_for_score("prior", 1.0), "proficient")
        self.assertEqual(band_for_score("prior", 0.6), "familiar")
        self.assertEqual(band_for_score("prior", 0.4), "learning")
        self.assertEqual(band_for_score("prior", 0.0), "new")
        # A solid foundation topic isn't selected at all; a weak one is.
        self.assertIsNone(band_for_score("foundation", 1.0))
        self.assertEqual(band_for_score("foundation", 0.5), "learning")
        self.assertEqual(band_for_score("foundation", 0.0), "new")


class CalibrationPlanTests(SimpleTestCase):
    """Which problems the diagnostic asks: pure, no database."""

    def _sections(self, current_unit="alg1-u3"):
        cur = [u["topics"] for u in learned_units("Algebra I", current_unit)]
        prior = [u["topics"] for u in COURSE_UNITS["Grade 8"]]
        foundation = [u["topics"] for u in COURSE_UNITS["Grade 7"]]
        return [("current", cur), ("prior", prior), ("foundation", foundation)]

    def test_full_run_is_about_45_questions_split_across_sections(self):
        plan = plan_calibration(self._sections(), NUM_CALIBRATION_PROBLEMS, random.Random(0))
        # Two profile questions + the problems = ~45.
        self.assertEqual(2 + len(plan), 45)
        counts = {k: sum(1 for s, _ in plan if s == k) for k in ("current", "prior", "foundation")}
        self.assertEqual(counts, {"current": 22, "prior": 15, "foundation": 6})
        # No topic is asked twice.
        self.assertEqual(len({t for _, t in plan}), len(plan))

    def test_every_unit_is_probed_before_any_is_probed_twice(self):
        plan = plan_calibration(self._sections(), NUM_CALIBRATION_PROBLEMS, random.Random(0))
        asked = {t for _, t in plan}
        for key, units in self._sections():
            for unit in units:
                self.assertTrue(asked & set(unit), f"a {key} unit was never probed")

    def test_ordered_foundation_then_prior_then_current(self):
        plan = plan_calibration(self._sections(), NUM_CALIBRATION_PROBLEMS, random.Random(0))
        order = [s for s, _ in plan]
        self.assertEqual(order, sorted(order, key=["foundation", "prior", "current"].index))

    def test_a_small_section_hands_its_share_to_the_others(self):
        # No foundation course and a one-unit current course: the budget spills
        # into the prior course instead of being wasted.
        cur = [learned_units("Algebra I", "alg1-u1")[0]["topics"]]  # 8 topics
        prior = [u["topics"] for u in COURSE_UNITS["Grade 8"]]      # 26 topics
        plan = plan_calibration([("current", cur), ("prior", prior)], 30, random.Random(0))
        self.assertEqual(len(plan), 30)
        self.assertEqual(sum(1 for s, _ in plan if s == "current"), 8)

    def test_never_asks_more_than_exist(self):
        plan = plan_calibration([("current", [["a", "b"], ["c"]])], 43, random.Random(0))
        self.assertEqual(sorted(t for _, t in plan), ["a", "b", "c"])


class AssessSectionTests(SimpleTestCase):
    """Per-topic / per-unit mastery estimates: pure, no database."""

    def test_tested_topic_scored_on_its_own_answer(self):
        topics, _ = assess_section("prior", [("u1", [1, 2])], {1: ["correct_second"]})
        self.assertEqual(topics[1], 0.5)

    def test_untested_topics_inherit_their_unit_not_the_whole_course(self):
        # Unit u1 bombed, unit u2 aced: the untested topics follow their own unit.
        units = [("u1", [1, 2, 3]), ("u2", [4, 5, 6])]
        outcomes = {1: ["incorrect"], 2: ["incorrect"], 4: ["correct_first"], 5: ["correct_first"]}
        topics, units_out = assess_section("prior", units, outcomes)
        self.assertEqual(band_for_score("prior", topics[3]), "new")
        self.assertEqual(band_for_score("prior", topics[6]), "proficient")
        self.assertEqual(units_out["u1"][1:], (0.0, 2))  # observed mean, problems asked
        self.assertEqual(units_out["u2"][1:], (1.0, 2))

    def test_untested_section_falls_back_to_its_default(self):
        topics, units_out = assess_section("prior", [("u1", [1])], {})
        self.assertEqual(band_for_score("prior", topics[1]), "proficient")
        self.assertEqual(units_out["u1"][1:], (None, 0))
        topics, _ = assess_section("current", [("u1", [1])], {})
        self.assertEqual(band_for_score("current", topics[1]), "learning")
        topics, _ = assess_section("foundation", [("u1", [1])], {})
        self.assertIsNone(band_for_score("foundation", topics[1]))

    def test_unfamiliar_counts_as_a_miss_and_garbage_is_ignored(self):
        topics, _ = assess_section("prior", [("u1", [1, 2])], {1: ["unfamiliar"], 2: ["bogus"]})
        self.assertEqual(topics[1], 0.0)
        self.assertEqual(band_for_score("prior", topics[1]), "new")
        # Topic 2's garbage outcome is ignored: it inherits the unit estimate.
        self.assertGreater(topics[2], 0.0)

    def test_one_miss_does_not_sink_an_otherwise_strong_unit(self):
        # Shrinkage: a unit with 1 miss in 4 stays solidly above "new".
        units = [("u1", [1, 2, 3, 4, 5])]
        outcomes = {1: ["incorrect"], 2: ["correct_first"], 3: ["correct_first"], 4: ["correct_first"]}
        topics, _ = assess_section("current", units, outcomes)
        self.assertIn(band_for_score("current", topics[5]), ("learning", "familiar"))


class UnitTaxonomyTests(SimpleTestCase):
    """The Georgia-curriculum unit taxonomy — pure, no database."""

    def test_every_curriculum_topic_lands_in_exactly_one_unit(self):
        # The taxonomy must stay in lockstep with the seeded curriculum: every
        # topic of every course belongs to exactly one unit, with no strays.
        for course_name, _grade, topic_names in CURRICULUM + EXAM_PREP_COURSES:
            units = COURSE_UNITS.get(course_name)
            self.assertIsNotNone(units, f"{course_name} has no authored units")
            unit_topics = [t for u in units for t in u["topics"]]
            self.assertEqual(
                len(unit_topics), len(set(unit_topics)),
                f"{course_name} lists a topic in more than one unit",
            )
            self.assertEqual(
                set(unit_topics), set(topic_names),
                f"{course_name} units don't cover its curriculum topics exactly",
            )

    def test_unit_keys_are_globally_unique(self):
        keys = [u["key"] for units in COURSE_UNITS.values() for u in units]
        self.assertEqual(len(keys), len(set(keys)))

    def test_learned_topics_accumulate_up_to_the_reported_unit(self):
        # The reported unit is the frontier: its topics and every earlier unit's
        # topics count as learned; later units do not.
        learned = learned_unit_topic_names("Grade 8", "g8-u2")
        self.assertIn("Square Root", learned)          # unit 1
        self.assertIn("Linear Equations", learned)     # unit 2 (the reported one)
        self.assertNotIn("Evaluate a Function", learned)   # unit 3, not yet reached
        self.assertNotIn("Pythagorean Theorem", learned)   # unit 4, not yet reached

    def test_current_unit_topics_are_just_the_reported_unit(self):
        current = current_unit_topic_names("Grade 8", "g8-u2")
        self.assertEqual(current, set(units_for_course("Grade 8")[1]["topics"]))
        self.assertIn("Linear Equations", current)         # unit 2
        self.assertNotIn("Square Root", current)           # unit 1, already behind

    def test_topic_order_key_follows_unit_sequence(self):
        # Topics sort by their flattened unit order: unit 1's topics before
        # unit 2's, regardless of how they'd sort alphabetically or by id.
        flat = [t for u in units_for_course("Grade 8") for t in u["topics"]]
        shuffled = sorted(flat, reverse=True)
        ordered = sorted(shuffled, key=lambda n: topic_order_key("Grade 8", n))
        self.assertEqual(ordered, flat)
        # A stray not in the taxonomy sorts after everything known.
        self.assertGreater(
            topic_order_key("Grade 8", "Not A Real Topic"),
            topic_order_key("Grade 8", flat[-1]),
        )

    def test_unknown_unit_treats_the_whole_course_as_learned(self):
        # A missing/blank unit key falls back to the whole course, so the current
        # course is never left empty.
        all_g8 = {t for u in units_for_course("Grade 8") for t in u["topics"]}
        self.assertEqual(learned_unit_topic_names("Grade 8", None), all_g8)
        self.assertEqual(learned_unit_topic_names("Grade 8", "nope"), all_g8)


# Grade 8 topics laid out across its four units, in unit order (ascending id =
# curriculum order), so the "learned up to unit N" slice is observable.
_G8_TOPICS = [
    "Square Root", "Cube Root",                      # g8-u1
    "Linear Equations", "Slope from Two Points",     # g8-u2
    "Evaluate a Function",                           # g8-u3
    "Pythagorean Theorem",                           # g8-u4
]


def _build_courses():
    """Create real-named courses/topics for the middle-school band the tests use.

    Topic names must match the unit taxonomy, so they're drawn verbatim from the
    curriculum. Grades 6 and 7 get a couple of topics each (review material);
    Grade 8 spans all four of its units so the learned-frontier slice is testable.
    """
    courses = {}
    specs = {
        "Grade 6": (6, ["Absolute difference between two numbers", "Percentage of a number"]),
        "Grade 7": (7, ["Solve a Proportion", "Simple Interest"]),
        "Grade 8": (8, _G8_TOPICS),
    }
    for name, (grade, topic_names) in specs.items():
        course = make_course(course_name=name, grade_level=grade)
        for tname in topic_names:
            make_topic(course, topic_name=tname, generator_name="gcd")
        courses[name] = course
    return courses


class DiagnosticConfigTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.courses = _build_courses()

    def test_returns_courses_and_units_per_course(self):
        data = self.client.get("/diagnostic/config/").json()
        self.assertTrue(any(c["course_name"] == "Grade 8" for c in data["courses"]))

        g8 = self.courses["Grade 8"]
        g8_units = data["units_by_course"][str(g8.id)]
        # All four Grade 8 units have a seeded topic, so all are offered, in order.
        self.assertEqual([u["key"] for u in g8_units],
                         ["g8-u1", "g8-u2", "g8-u3", "g8-u4"])
        self.assertEqual(g8_units[0]["name"], "Real Numbers, Exponents & Scientific Notation")

    def test_units_without_a_seeded_topic_are_omitted(self):
        # Grade 6 only seeds a topic in units 1 and 2, so units 3-5 are omitted.
        data = self.client.get("/diagnostic/config/").json()
        g6 = self.courses["Grade 6"]
        self.assertEqual([u["key"] for u in data["units_by_course"][str(g6.id)]],
                         ["g6-u1", "g6-u2"])

    def test_courses_ordered_by_curriculum_not_alphabet(self):
        # Add the grade-12 trio that alphabetizes wrongly (AP Calculus < Pre-Calculus).
        for name in ("Statistical Reasoning", "Pre-Calculus", "AP Calculus"):
            make_course(course_name=name, grade_level=12)
        names = [c["course_name"] for c in self.client.get("/diagnostic/config/").json()["courses"]]
        self.assertLess(names.index("Pre-Calculus"), names.index("AP Calculus"))
        self.assertLess(names.index("Statistical Reasoning"), names.index("Pre-Calculus"))

    def test_test_prep_courses_are_not_offered(self):
        # The diagnostic places a student by school course; SAT/ACT prep isn't one.
        sat = make_course(course_name="SAT Math", grade_level=11, is_exam_prep=True)
        sat.topics.add(*self.courses["Grade 8"].topics.all())
        data = self.client.get("/diagnostic/config/").json()
        self.assertNotIn("SAT Math", [c["course_name"] for c in data["courses"]])
        self.assertNotIn(str(sat.id), data["units_by_course"])

    def test_requires_auth(self):
        self.client.logout()
        self.assertEqual(self.client.get("/diagnostic/config/").status_code, 401)


class TopicOrderingTests(TestCase):
    """The topic-list endpoints serve topics in curriculum unit order."""

    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)

    def test_course_topics_returned_in_unit_order(self):
        # Seed Grade 8 topics in reverse unit order; the endpoint must still hand
        # them back in unit order (unit 1's topics first).
        unit_order = [t for u in units_for_course("Grade 8") for t in u["topics"]]
        course = make_course(course_name="Grade 8", grade_level=8)
        for tname in reversed(unit_order):
            make_topic(course, topic_name=tname, generator_name="gcd")

        data = self.client.get(f"/courses/{course.id}/topics").json()
        self.assertEqual([t["topic_name"] for t in data["topics"]], unit_order)

    def test_all_topics_endpoint_orders_within_each_course(self):
        g8_order = [t for u in units_for_course("Grade 8") for t in u["topics"]]
        course = make_course(course_name="Grade 8", grade_level=8)
        for tname in reversed(g8_order):
            make_topic(course, topic_name=tname, generator_name="gcd")

        rows = self.client.get("/topics/").json()["topics"]
        g8_names = [t["topic_name"] for t in rows if t["course_id"] == course.id]
        self.assertEqual(g8_names, g8_order)


class DiagnosticStartTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.courses = _build_courses()

    def _start(self, body):
        return self.client.post(
            "/diagnostic/start/", data=json.dumps(body), content_type="application/json"
        )

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_problems_cover_reached_units_and_the_two_prior_courses(self, _mock_add):
        # Current unit g8-u2 -> reached = units 1 and 2 (four topics); plus all of
        # Grade 7 (prior) and Grade 6 (foundation). Fewer than the budget exist,
        # so every one is asked once, never a not-yet-reached Grade 8 unit.
        learned_names = learned_unit_topic_names("Grade 8", "g8-u2")
        learned_ids = set(
            self.courses["Grade 8"].topics
            .filter(topic_name__in=learned_names)
            .values_list("id", flat=True)
        )
        earlier_ids = set(
            self.courses["Grade 7"].topics.values_list("id", flat=True)
        ) | set(self.courses["Grade 6"].topics.values_list("id", flat=True))
        body = {"current_course_id": self.courses["Grade 8"].id, "current_unit_key": "g8-u2"}
        problems = self._start(body).json()["problems"]

        ids = [p["topic_id"] for p in problems]
        self.assertEqual(sorted(ids), sorted(learned_ids | earlier_ids))
        for p in problems:
            self.assertTrue(p["problem"])
            self.assertIn("solution", p)
        # Warm-up order: older courses first, the current course last.
        self.assertEqual(set(ids[-len(learned_ids):]), learned_ids)

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_problem_count_capped_at_the_budget(self, _mock_add):
        course = make_course(course_name="Algebra I", grade_level=9)
        for unit in COURSE_UNITS["Algebra I"]:
            for tname in unit["topics"]:
                make_topic(course, topic_name=tname, generator_name="gcd")
        # Fill out Grade 8 (the prior course) so more topics exist than the budget.
        g8 = self.courses["Grade 8"]
        for unit in COURSE_UNITS["Grade 8"]:
            for tname in unit["topics"]:
                if tname not in _G8_TOPICS:
                    make_topic(g8, topic_name=tname, generator_name="gcd")
        body = {"current_course_id": course.id, "current_unit_key": "alg1-u5"}
        problems = self._start(body).json()["problems"]
        self.assertEqual(len(problems), NUM_CALIBRATION_PROBLEMS)
        self.assertEqual(len({p["topic_id"] for p in problems}), len(problems))

    def test_config_reports_the_problem_budget(self):
        data = self.client.get("/diagnostic/config/").json()
        self.assertEqual(data["num_calibration_problems"], NUM_CALIBRATION_PROBLEMS)


class DiagnosticSubmitTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.courses = _build_courses()

    def _submit(self, body):
        return self.client.post(
            "/diagnostic/submit/", data=json.dumps(body), content_type="application/json"
        )

    def _selected_course_names(self):
        rows = UserTopicSelection.objects.filter(user=self.user).prefetch_related("topic__courses")
        return {c.course_name for r in rows for c in r.topic.courses.all()}

    def _selected_in(self, course):
        return set(
            UserTopicSelection.objects
            .filter(user=self.user, topic__courses=course)
            .values_list("topic__topic_name", flat=True)
        )

    def test_selects_current_course_learned_units_plus_prior_year(self):
        body = {"current_course_id": self.courses["Grade 8"].id, "current_unit_key": "g8-u2"}
        data = self._submit(body).json()
        # Current course + the prior-year course (Grade 7) only. Grade 6 (two
        # years below) is not selected.
        self.assertEqual(self._selected_course_names(), {"Grade 7", "Grade 8"})
        # Grade 8: the learned units (4 topics); Grade 7 in full (2 topics).
        self.assertEqual(data["selected_count"], 4 + 2)
        self.assertEqual(data["by_course"], {"Grade 8": 4, "Grade 7": 2})

    def test_current_course_selects_only_learned_units(self):
        body = {"current_course_id": self.courses["Grade 8"].id, "current_unit_key": "g8-u2"}
        self._submit(body)
        selected = self._selected_in(self.courses["Grade 8"])
        # Only the seeded topics of the learned units (u1 + u2) — the taxonomy
        # names without a topic row in this test course don't appear.
        self.assertEqual(
            selected,
            {"Square Root", "Cube Root", "Linear Equations", "Slope from Two Points"},
        )
        # The not-yet-reached units are left out.
        self.assertNotIn("Evaluate a Function", selected)   # unit 3
        self.assertNotIn("Pythagorean Theorem", selected)   # unit 4

    def test_prior_year_course_is_fully_selected_and_two_below_is_not(self):
        body = {"current_course_id": self.courses["Grade 8"].id, "current_unit_key": "g8-u2"}
        self._submit(body)
        g7 = self.courses["Grade 7"]
        self.assertEqual(
            UserTopicSelection.objects.filter(user=self.user, topic__courses=g7).count(),
            g7.topics.count(),
        )
        self.assertEqual(self._selected_in(self.courses["Grade 6"]), set())

    def test_a_test_prep_course_is_never_the_prior_year(self):
        # ACT Math (grade 7 here, so it would otherwise be the closest course
        # below Grade 8) isn't a school year, so Grade 7 stays the prior course.
        act = make_course(course_name="ACT Math", grade_level=7, is_exam_prep=True)
        make_topic(act, topic_name="Law of Sines")
        body = {"current_course_id": self.courses["Grade 8"].id, "current_unit_key": "g8-u2"}
        data = self._submit(body).json()
        self.assertEqual(data["by_course"], {"Grade 8": 4, "Grade 7": 2})
        self.assertEqual(self._selected_in(act), set())

    def _tid(self, name):
        return next(
            t.id for c in self.courses.values() for t in c.topics.all() if t.topic_name == name
        )

    def _reviews(self):
        return {
            r.topic.topic_name: r
            for r in TopicReview.objects.filter(user=self.user).select_related("topic")
        }

    def test_current_unit_is_new_earlier_units_follow_results(self):
        # Ace the earlier unit's problems -> it lands in "familiar".
        results = [
            {"topic_id": self._tid("Square Root"), "outcome": "correct_first"},
            {"topic_id": self._tid("Cube Root"), "outcome": "correct_first"},
        ]
        body = {
            "current_course_id": self.courses["Grade 8"].id,
            "current_unit_key": "g8-u2",
            "results": results,
        }
        self._submit(body)
        reviews = {
            r.topic.topic_name: r
            for r in TopicReview.objects.filter(user=self.user).select_related("topic")
        }
        # Current unit (g8-u2) topics are seeded "new" (due now).
        self.assertEqual(reviews["Linear Equations"].interval, 0)
        self.assertEqual(reviews["Slope from Two Points"].interval, 0)
        # Earlier unit (g8-u1) topics land in the "familiar" band (interval 6..20).
        self.assertTrue(6 <= reviews["Square Root"].interval <= 20)
        # Prior-year course is proficient (interval >= 21).
        self.assertGreaterEqual(reviews["Solve a Proportion"].interval, 21)

    def test_bombed_results_push_earlier_units_to_new(self):
        results = [
            {"topic_id": self._tid("Square Root"), "outcome": "incorrect"},
            {"topic_id": self._tid("Cube Root"), "outcome": "unfamiliar"},
        ]
        body = {
            "current_course_id": self.courses["Grade 8"].id,
            "current_unit_key": "g8-u2",
            "results": results,
        }
        self._submit(body)
        review = TopicReview.objects.get(user=self.user, topic__topic_name="Square Root")
        self.assertEqual(review.interval, 0)  # "new" band

    def test_weak_prior_year_unit_is_downgraded_and_reported(self):
        # Missing the prior course's percent problem no longer hides behind a
        # blanket "proficient": that topic drops to "new" and its unit is a
        # focus area, while the aced proportion unit stays proficient.
        results = [
            {"topic_id": self._tid("Simple Interest"), "outcome": "incorrect"},
            {"topic_id": self._tid("Solve a Proportion"), "outcome": "correct_first"},
        ]
        data = self._submit({
            "current_course_id": self.courses["Grade 8"].id,
            "current_unit_key": "g8-u2",
            "results": results,
        }).json()
        reviews = self._reviews()
        self.assertEqual(reviews["Simple Interest"].interval, 0)
        self.assertGreaterEqual(reviews["Solve a Proportion"].interval, 21)
        self.assertEqual(data["focus_units"], [{
            "course_name": "Grade 7", "unit_name": "Percent Applications",
            "correct": 0.0, "asked": 1,
        }])

    def test_weak_foundation_topics_are_selected_strong_ones_are_not(self):
        results = [
            {"topic_id": self._tid("Absolute difference between two numbers"), "outcome": "incorrect"},
            {"topic_id": self._tid("Percentage of a number"), "outcome": "correct_first"},
        ]
        data = self._submit({
            "current_course_id": self.courses["Grade 8"].id,
            "current_unit_key": "g8-u2",
            "results": results,
        }).json()
        self.assertEqual(
            self._selected_in(self.courses["Grade 6"]),
            {"Absolute difference between two numbers"},
        )
        self.assertEqual(data["by_course"]["Grade 6"], 1)
        self.assertEqual(self._reviews()["Absolute difference between two numbers"].interval, 0)
        self.assertEqual(
            [f["unit_name"] for f in data["focus_units"]], ["The Number System"],
        )

    def test_acing_a_current_unit_topic_only_lifts_that_topic(self):
        results = [{"topic_id": self._tid("Linear Equations"), "outcome": "correct_first"}]
        self._submit({
            "current_course_id": self.courses["Grade 8"].id,
            "current_unit_key": "g8-u2",
            "results": results,
        })
        reviews = self._reviews()
        self.assertTrue(2 <= reviews["Linear Equations"].interval <= 5)  # learning
        self.assertEqual(reviews["Slope from Two Points"].interval, 0)    # still new

    def test_current_unit_struggles_are_not_reported_as_focus_areas(self):
        results = [{"topic_id": self._tid("Linear Equations"), "outcome": "unfamiliar"}]
        data = self._submit({
            "current_course_id": self.courses["Grade 8"].id,
            "current_unit_key": "g8-u2",
            "results": results,
        }).json()
        self.assertEqual(data["focus_units"], [])

    def test_results_for_unrelated_topics_are_ignored(self):
        algebra2 = make_course(course_name="Algebra II", grade_level=11)
        stray = make_topic(algebra2, topic_name="Logarithm", generator_name="gcd")
        data = self._submit({
            "current_course_id": self.courses["Grade 8"].id,
            "current_unit_key": "g8-u2",
            "results": [{"topic_id": stray.id, "outcome": "incorrect"},
                        {"topic_id": "junk", "outcome": "incorrect"}, "junk"],
        }).json()
        self.assertEqual(data["by_course"], {"Grade 8": 4, "Grade 7": 2})
        self.assertFalse(UserTopicSelection.objects.filter(user=self.user, topic=stray).exists())

    def test_rerun_is_idempotent_and_preserves_history(self):
        body = {"current_course_id": self.courses["Grade 8"].id, "current_unit_key": "g8-u2"}
        self._submit(body)
        # Simulate real practice moving a topic's schedule forward.
        review = TopicReview.objects.filter(user=self.user).first()
        review.interval = 99
        review.save(update_fields=["interval"])

        self._submit(body)  # run again
        self.assertEqual(UserTopicSelection.objects.filter(user=self.user).count(), 6)
        review.refresh_from_db()
        self.assertEqual(review.interval, 99)  # existing history untouched

    def test_retake_with_an_earlier_unit_shrinks_the_current_course_slice(self):
        # First run near the end of the course (unit 4 -> all six topics learned).
        self._submit({"current_course_id": self.courses["Grade 8"].id, "current_unit_key": "g8-u4"})
        self.assertEqual(len(self._selected_in(self.courses["Grade 8"])), 6)

        # Retake reporting an earlier unit (unit 1 -> only two topics learned). The
        # stale selections must be cleared, not accumulated.
        self._submit({"current_course_id": self.courses["Grade 8"].id, "current_unit_key": "g8-u1"})
        selected = self._selected_in(self.courses["Grade 8"])
        self.assertEqual(selected, {"Square Root", "Cube Root"})
        self.assertNotIn("Linear Equations", selected)  # unit 2, now beyond the frontier

    def test_retake_clears_a_manually_selected_topic(self):
        # A topic the user picked by hand outside the diagnostic's plan is cleared
        # on submit, since the diagnostic owns the whole selection set.
        algebra2 = make_course(course_name="Algebra II", grade_level=11)
        stray_topic = make_topic(algebra2, topic_name="Logarithm", generator_name="gcd")
        UserTopicSelection.objects.create(user=self.user, topic=stray_topic)

        self._submit({"current_course_id": self.courses["Grade 8"].id, "current_unit_key": "g8-u2"})
        self.assertFalse(
            UserTopicSelection.objects.filter(user=self.user, topic=stray_topic).exists()
        )

    def test_retake_keeps_teacher_assigned_topics(self):
        # A topic a teacher assigned isn't the diagnostic's to clear.
        algebra2 = make_course(course_name="Algebra II", grade_level=11)
        assigned = make_topic(algebra2, topic_name="Logarithm", generator_name="gcd")
        teacher = make_user()
        classroom = Classroom.objects.create(teacher=teacher, name="Period 1", join_code="DIAG01")
        ClassEnrollment.objects.create(classroom=classroom, student=self.user)
        assignment = Assignment.objects.create(teacher=teacher, title="HW")
        AssignmentTopic.objects.create(assignment=assignment, topic=assigned)
        AssignmentClass.objects.create(assignment=assignment, classroom=classroom)
        UserTopicSelection.objects.create(user=self.user, topic=assigned)

        self._submit({"current_course_id": self.courses["Grade 8"].id, "current_unit_key": "g8-u2"})
        self.assertTrue(
            UserTopicSelection.objects.filter(user=self.user, topic=assigned).exists()
        )


class DiagnosticStartRobustnessTests(TestCase):
    """diagnostic_start survives a broken generator and ships every accepted form."""

    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.courses = _build_courses()
        self.body = {"current_course_id": self.courses["Grade 8"].id, "current_unit_key": "g8-u2"}

    def _start(self):
        return self.client.post(
            "/diagnostic/start/", data=json.dumps(self.body), content_type="application/json"
        )

    @mock.patch("myapp.views.mathgenerator.diag_broken", create=True,
                side_effect=ZeroDivisionError("generator bug"))
    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_a_raising_generator_is_skipped_and_the_rest_served(self, _gcd, broken):
        broken_topic = self.courses["Grade 7"].topics.get(topic_name="Simple Interest")
        broken_topic.generator_name = "diag_broken"
        broken_topic.save(update_fields=["generator_name"])
        expected = {
            t.id for c in self.courses.values() for t in c.topics.all()
            if c.course_name != "Grade 8" or t.topic_name in learned_unit_topic_names("Grade 8", "g8-u2")
        } - {broken_topic.id}

        with self.assertLogs("myapp.views.diagnostic", level="ERROR"):
            response = self._start()

        self.assertEqual(response.status_code, 200)
        self.assertTrue(broken.called, "the broken generator was never asked")
        ids = [p["topic_id"] for p in response.json()["problems"]]
        self.assertEqual(sorted(ids), sorted(expected))

    @mock.patch("myapp.views.mathgenerator.gcd",
                side_effect=lambda: ("$8/3$", f"${num(Fraction(8, 3))}$"))
    def test_ships_truncation_alternatives(self, _gcd):
        # Grading is client-side, so the truncated form must travel with the
        # problem or "2.666" for 8/3 would be marked wrong in the diagnostic.
        problems = self._start().json()["problems"]
        self.assertTrue(problems)
        for p in problems:
            self.assertEqual(p["solution"], "2.667")
            self.assertIn("2.666", p["alternatives"])


class DiagnosticFocusUnitTests(TestCase):
    """Which probed units come back as focus areas, and in what order."""

    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.courses = _build_courses()

    def _focus(self, outcomes):
        tids = {t.topic_name: t.id for c in self.courses.values() for t in c.topics.all()}
        data = self.client.post(
            "/diagnostic/submit/",
            data=json.dumps({
                "current_course_id": self.courses["Grade 8"].id,
                "current_unit_key": "g8-u2",
                "results": [{"topic_id": tids[n], "outcome": o} for n, o in outcomes],
            }),
            content_type="application/json",
        ).json()
        return [(f["course_name"], f["unit_name"], f["correct"], f["asked"]) for f in data["focus_units"]]

    def test_weakest_unit_listed_first(self):
        # Grade 8 unit 1 averages 0.25; Grade 7's percent unit 0.0. Course order
        # alone would put Grade 8 first; the weaker unit must lead.
        focus = self._focus([
            ("Square Root", "correct_second"), ("Cube Root", "incorrect"),
            ("Simple Interest", "incorrect"),
        ])
        self.assertEqual(focus, [
            ("Grade 7", "Percent Applications", 0.0, 1),
            ("Grade 8", "Real Numbers, Exponents & Scientific Notation", 0.5, 2),
        ])

    def test_cutoff_is_strict_half_is_not_a_focus_unit(self):
        self.assertEqual(self._focus([("Square Root", "correct_second")]), [])

    def test_zero_is_a_focus_unit(self):
        self.assertEqual(
            self._focus([("Square Root", "incorrect")]),
            [("Grade 8", "Real Numbers, Exponents & Scientific Notation", 0.0, 1)],
        )


# Every diagnostic unit key that has ever shipped, frozen on 2026-12-08. A
# browser tab opened before a deploy sends back the `current_unit_key` it was
# given, and an unknown key silently counts the whole course as learned (see
# test_unknown_unit_treats_the_whole_course_as_learned). Add new keys freely;
# never edit or remove one from this list.
_SHIPPED_UNIT_KEYS = [
    "g1-u1", "g1-u2", "g2-u1", "g2-u2", "g2-u3",
    "g3-u1", "g3-u2", "g3-u3", "g3-u4", "g4-u1", "g4-u2", "g4-u3", "g4-u4",
    "g5-u1", "g5-u2", "g5-u3", "g5-u4", "g6-u1", "g6-u2", "g6-u3", "g6-u4", "g6-u5",
    "g7-u1", "g7-u2", "g7-u3", "g7-u4", "g7-u5", "g8-u1", "g8-u2", "g8-u3", "g8-u4",
    "alg1-u1", "alg1-u2", "alg1-u3", "alg1-u4", "alg1-u5",
    "geo-u1", "geo-u2", "geo-u3", "geo-u4", "geo-u5",
    "alg2-u1", "alg2-u2", "alg2-u3", "alg2-u4", "alg2-u5", "alg2-u6",
    "stat-u1", "stat-u2", "stat-u3", "stat-u4",
    "precalc-u1", "precalc-u2", "precalc-u3", "precalc-u4", "precalc-u5",
    "precalc-u6", "precalc-u7", "precalc-u8", "precalc-u9",
    "calc-u1", "calc-u2", "calc-u3", "calc-u4", "calc-u5", "calc-u6", "calc-u8", "calc-u9",
]


class UnitKeyStabilityTests(SimpleTestCase):
    def test_shipped_unit_keys_still_exist(self):
        current = {u["key"] for units in COURSE_UNITS.values() for u in units}
        self.assertEqual(sorted(set(_SHIPPED_UNIT_KEYS) - current), [])
