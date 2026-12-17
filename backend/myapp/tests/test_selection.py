"""Tests for course/topic listing and per-user topic selection."""
import json
from unittest import mock

from django.test import TestCase, Client
from django.utils import timezone

from myapp.models import (
    Assignment, AssignmentClass, AssignmentTopic, ClassEnrollment, Classroom,
    UserTopicSelection, Settings, DailyDeck,
)
from .factories import make_user, make_course, make_topic, select


class ViewCoursesTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.course = make_course()
        self.t1 = make_topic(self.course, topic_name="Linear")
        self.t2 = make_topic(self.course, topic_name="Quadratic")

    def test_course_selected_only_when_all_topics_selected(self):
        select(self.user, self.t1)
        courses = self.client.get("/courses/").json()["courses"]
        self.assertNotEqual(courses[0]["topic_selection_status"], "all")

        select(self.user, self.t2)
        courses = self.client.get("/courses/").json()["courses"]
        self.assertEqual(courses[0]["topic_selection_status"], "all")

    def test_course_with_no_topics_is_not_selected(self):
        empty = make_course(course_name="Empty", grade_level=5)
        courses = {c["id"]: c for c in self.client.get("/courses/").json()["courses"]}
        self.assertEqual(courses[empty.id]["topic_selection_status"], "none")

    def test_course_selection_state_tracks_topic_selection(self):
        # Nothing selected.
        course = self.client.get("/courses/").json()["courses"][0]
        self.assertEqual(course["topic_selection_status"], "none")

        # One of two topics selected: partial.
        select(self.user, self.t1)
        course = self.client.get("/courses/").json()["courses"][0]
        self.assertEqual(course["topic_selection_status"], "partial")

        # Both selected: fully selected.
        select(self.user, self.t2)
        course = self.client.get("/courses/").json()["courses"][0]
        self.assertEqual(course["topic_selection_status"], "all")

    def test_course_with_no_topics_is_not_partial(self):
        empty = make_course(course_name="Empty", grade_level=5)
        courses = {c["id"]: c for c in self.client.get("/courses/").json()["courses"]}
        self.assertEqual(courses[empty.id]["topic_selection_status"], "none")


class ViewCourseTopicsTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.course = make_course()
        self.topic = make_topic(self.course, topic_name="Derivatives")

    def test_topics_include_selection_state(self):
        select(self.user, self.topic)
        data = self.client.get(f"/courses/{self.course.id}/topics").json()
        self.assertIn("selection_status", data["topics"][0])
        self.assertEqual(data["topics"][0]["selection_status"], "selected")

    def test_selection_is_per_user(self):
        other = make_user()
        select(other, self.topic)
        # Current user has not selected it, so it reads as unselected.
        data = self.client.get(f"/courses/{self.course.id}/topics").json()
        self.assertEqual(data["topics"][0]["selection_status"], "unselected")


class ViewTopicsTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.algebra = make_course(course_name="Algebra", grade_level=8)
        self.geometry = make_course(course_name="Geometry", grade_level=9)
        self.linear = make_topic(self.algebra, topic_name="Linear")
        self.triangles = make_topic(self.geometry, topic_name="Triangles")

    def test_returns_every_topic_with_course_id(self):
        topics = self.client.get("/topics/").json()["topics"]
        self.assertEqual(len(topics), 2)
        by_id = {t["id"]: t for t in topics}
        self.assertEqual(by_id[self.linear.id]["course_id"], self.algebra.id)
        self.assertEqual(by_id[self.triangles.id]["course_id"], self.geometry.id)

    def test_includes_per_user_selection_state(self):
        select(self.user, self.linear)
        by_id = {t["id"]: t for t in self.client.get("/topics/").json()["topics"]}
        self.assertEqual(by_id[self.linear.id]["selection_status"], "selected")
        self.assertEqual(by_id[self.triangles.id]["selection_status"], "unselected")

    def test_selection_is_per_user(self):
        other = make_user()
        select(other, self.linear)
        by_id = {t["id"]: t for t in self.client.get("/topics/").json()["topics"]}
        self.assertEqual(by_id[self.linear.id]["selection_status"], "unselected")


class SharedTopicTests(TestCase):
    """A topic in several courses (e.g. Algebra I and SAT Math) is one topic:
    listed under each course, selected once for all of them."""

    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.algebra = make_course(course_name="Algebra I", grade_level=9)
        self.sat = make_course(course_name="SAT Math", grade_level=11, is_exam_prep=True)
        self.factoring = make_topic(self.algebra, topic_name="Factoring Quadratic")
        self.factoring.courses.add(self.sat)
        self.percent = make_topic(None, topic_name="Percent Increase or Decrease")
        self.percent.courses.add(self.sat)

    def _topics(self):
        return self.client.get("/topics/").json()["topics"]

    def test_all_topics_lists_a_shared_topic_once_per_course(self):
        rows = [(t["id"], t["course_id"]) for t in self._topics()]
        self.assertEqual(sorted(rows), sorted([
            (self.factoring.id, self.algebra.id),
            (self.factoring.id, self.sat.id),
            (self.percent.id, self.sat.id),
        ]))

    def test_each_listing_carries_that_courses_unit(self):
        units = {t["course_id"]: t["unit_key"] for t in self._topics()
                 if t["id"] == self.factoring.id}
        self.assertEqual(units, {self.algebra.id: "alg1-u3", self.sat.id: "sat-u2"})

    def test_course_topics_report_the_requested_course(self):
        data = self.client.get(f"/courses/{self.sat.id}/topics").json()["topics"]
        self.assertEqual({t["id"] for t in data}, {self.factoring.id, self.percent.id})
        self.assertEqual({t["course_id"] for t in data}, {self.sat.id})
        self.assertEqual(
            [t["unit_name"] for t in data],
            ["Advanced Math", "Problem-Solving and Data Analysis"],
        )

    def test_selecting_it_in_one_course_selects_it_in_every_course(self):
        self.client.patch(
            f"/topics/{self.factoring.id}/select",
            data=json.dumps({"is_selected": True}), content_type="application/json",
        )
        self.assertEqual(
            {t["selection_status"] for t in self._topics() if t["id"] == self.factoring.id},
            {"selected"},
        )
        courses = {c["id"]: c for c in self.client.get("/courses/").json()["courses"]}
        self.assertEqual(courses[self.algebra.id]["topic_selection_status"], "all")
        self.assertEqual(courses[self.sat.id]["topic_selection_status"], "partial")

    def test_selecting_a_test_prep_course_selects_its_shared_topics_once(self):
        self.client.patch(
            f"/courses/{self.sat.id}/select",
            data=json.dumps({"is_selected": True}), content_type="application/json",
        )
        self.assertEqual(
            sorted(UserTopicSelection.objects.filter(user=self.user).values_list("topic_id", flat=True)),
            sorted([self.factoring.id, self.percent.id]),
        )
        courses = {c["id"]: c for c in self.client.get("/courses/").json()["courses"]}
        self.assertEqual(courses[self.algebra.id]["topic_selection_status"], "all")

    def test_courses_report_whether_they_are_test_prep(self):
        courses = {c["id"]: c for c in self.client.get("/courses/").json()["courses"]}
        self.assertTrue(courses[self.sat.id]["is_exam_prep"])
        self.assertFalse(courses[self.algebra.id]["is_exam_prep"])


class ToggleTopicTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.course = make_course()
        self.topic = make_topic(self.course)

    def _toggle(self, topic_id, is_selected):
        return self.client.patch(
            f"/topics/{topic_id}/select",
            data=json.dumps({"is_selected": is_selected}),
            content_type="application/json",
        )

    def test_select_topic(self):
        response = self._toggle(self.topic.id, True)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["is_selected"])
        self.assertTrue(
            UserTopicSelection.objects.filter(user=self.user, topic=self.topic).exists()
        )

    def test_select_is_idempotent(self):
        self._toggle(self.topic.id, True)
        self._toggle(self.topic.id, True)
        self.assertEqual(
            UserTopicSelection.objects.filter(user=self.user, topic=self.topic).count(), 1
        )

    def test_deselect_topic(self):
        select(self.user, self.topic)
        response = self._toggle(self.topic.id, False)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            UserTopicSelection.objects.filter(user=self.user, topic=self.topic).exists()
        )

    def test_toggle_nonexistent_topic(self):
        response = self._toggle(99999, True)
        self.assertEqual(response.status_code, 404)


class SetCourseTopicsSelectedTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.course = make_course(course_name="Geometry", grade_level=9)
        self.t1 = make_topic(self.course, topic_name="Triangles")
        self.t2 = make_topic(self.course, topic_name="Circles")

    def _set(self, course_id, is_selected):
        return self.client.patch(
            f"/courses/{course_id}/select",
            data=json.dumps({"is_selected": is_selected}),
            content_type="application/json",
        )

    def test_select_all(self):
        response = self._set(self.course.id, True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            UserTopicSelection.objects.filter(user=self.user).count(), 2
        )

    def test_select_all_is_idempotent(self):
        select(self.user, self.t1)
        response = self._set(self.course.id, True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            UserTopicSelection.objects.filter(user=self.user).count(), 2
        )

    def test_deselect_all(self):
        select(self.user, self.t1)
        select(self.user, self.t2)
        response = self._set(self.course.id, False)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            UserTopicSelection.objects.filter(user=self.user).count(), 0
        )

    def test_nonexistent_course(self):
        response = self._set(99999, True)
        self.assertEqual(response.status_code, 404)


class AssignedTopicsLockedTests(TestCase):
    """Topics a teacher assigned can't be deselected by the student."""

    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.course = make_course(course_name="Geometry", grade_level=9)
        self.assigned = make_topic(self.course, topic_name="Triangles")
        self.own = make_topic(self.course, topic_name="Circles")
        teacher = make_user()
        classroom = Classroom.objects.create(teacher=teacher, name="Period 1", join_code="LOCK01")
        ClassEnrollment.objects.create(classroom=classroom, student=self.user)
        assignment = Assignment.objects.create(teacher=teacher, title="HW")
        AssignmentTopic.objects.create(assignment=assignment, topic=self.assigned)
        AssignmentClass.objects.create(assignment=assignment, classroom=classroom)
        select(self.user, self.assigned)
        select(self.user, self.own)

    def _patch(self, url, is_selected):
        return self.client.patch(
            url, data=json.dumps({"is_selected": is_selected}), content_type="application/json",
        )

    def _selected_ids(self):
        return set(
            UserTopicSelection.objects.filter(user=self.user).values_list("topic_id", flat=True)
        )

    def test_topic_lists_flag_assigned_topics(self):
        for url in ("/topics/", f"/courses/{self.course.id}/topics"):
            by_id = {t["id"]: t for t in self.client.get(url).json()["topics"]}
            self.assertTrue(by_id[self.assigned.id]["assigned"])
            self.assertFalse(by_id[self.own.id]["assigned"])

    def test_deselecting_assigned_topic_is_refused(self):
        response = self._patch(f"/topics/{self.assigned.id}/select", False)
        self.assertEqual(response.status_code, 403)
        self.assertIn(self.assigned.id, self._selected_ids())

    def test_unassigned_topic_can_still_be_deselected(self):
        response = self._patch(f"/topics/{self.own.id}/select", False)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._selected_ids(), {self.assigned.id})

    def test_deselecting_course_keeps_assigned_topics(self):
        response = self._patch(f"/courses/{self.course.id}/select", False)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._selected_ids(), {self.assigned.id})

    def test_topic_unlocks_after_leaving_the_class(self):
        ClassEnrollment.objects.filter(student=self.user).delete()
        response = self._patch(f"/topics/{self.assigned.id}/select", False)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(self.assigned.id, self._selected_ids())


class TopicToggleDeckRegenerationTests(TestCase):
    """Toggling a topic regenerates today's unanswered cards on next deck load.

    A toggle only flags the deck stale (a cheap write); the unanswered tail is
    rebuilt lazily on the next `GET /deck` — the practice-page load — so these
    tests fetch the deck before asserting the regenerated contents.

    Two topics use distinct generators so a regenerated tail is recognisable
    by which generator produced its problems.
    """

    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.course = make_course()
        self.add_topic = make_topic(self.course, generator_name="gcd")
        self.sub_topic = make_topic(self.course, generator_name="hcf")
        Settings.objects.update_or_create(
            user=self.user, defaults={"questions_per_day": 4}
        )

    def _toggle(self, topic_id, is_selected):
        return self.client.patch(
            f"/topics/{topic_id}/select",
            data=json.dumps({"is_selected": is_selected}),
            content_type="application/json",
        )

    @mock.patch("myapp.views.mathgenerator.hcf", return_value=("$9-1=$", "$8$"))
    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_selecting_topic_builds_tail_from_new_set(self, mock_add, mock_sub):
        # Deck starts built from addition only.
        select(self.user, self.add_topic)
        self.client.get("/deck/")
        deck = DailyDeck.objects.get(user=self.user)
        self.assertTrue(all(p["solution"] == "2" for p in deck.problems))

        # Advance one, then add subtraction: on the next deck load the
        # unanswered tail is regenerated and can now include subtraction.
        self.client.post("/deck/advance/")
        self._toggle(self.sub_topic.id, True)
        self.client.get("/deck/")  # practice-page load triggers regeneration

        deck.refresh_from_db()
        self.assertEqual(len(deck.problems), 4)  # total preserved
        self.assertEqual(deck.current_index, 1)  # progress preserved
        self.assertEqual(deck.problems[0]["solution"], "2")  # answered card kept

    @mock.patch("myapp.views.mathgenerator.hcf", return_value=("$9-1=$", "$8$"))
    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_deselecting_topic_purges_it_from_unanswered_tail(self, mock_add, mock_sub):
        select(self.user, self.add_topic)
        select(self.user, self.sub_topic)
        self.client.get("/deck/")

        # Remove subtraction; on the next deck load the regenerated tail must
        # contain only addition.
        self._toggle(self.sub_topic.id, False)
        self.client.get("/deck/")  # practice-page load triggers regeneration

        deck = DailyDeck.objects.get(user=self.user)
        self.assertEqual(len(deck.problems), 4)
        self.assertTrue(all(p["solution"] == "2" for p in deck.problems))

    @mock.patch("myapp.views.mathgenerator.hcf", return_value=("$9-1=$", "$8$"))
    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_swapping_courses_via_transient_empty_state_keeps_full_deck(
        self, mock_add, mock_sub
    ):
        # A student works a few cards, then swaps their entire topic set:
        # deselect the old topic (leaving nothing selected) then select a new
        # one. The transient no-topics state must not strand them on a short,
        # already-"finished" deck. Regression for the "finished all 4" bug.
        select(self.user, self.add_topic)
        self.client.get("/deck/")  # 4-card deck (questions_per_day=4)
        self.client.post("/deck/advance/")
        self.client.post("/deck/advance/")  # answered 2

        self._toggle(self.add_topic.id, False)  # now nothing selected
        deck = DailyDeck.objects.get(user=self.user)
        # The deselect must NOT truncate the deck to the answered cards; the
        # unanswered tail is preserved until a topic is reselected.
        self.assertEqual(len(deck.problems), 4)
        self.assertEqual(deck.current_index, 2)
        # Viewing now, mid-swap, must not read as "finished".
        self.assertFalse(self.client.get("/deck/").json().get("completed"))

        self._toggle(self.sub_topic.id, True)  # pick the new topic

        # Loading the practice page is where the tail is rebuilt.
        data = self.client.get("/deck/").json()
        deck.refresh_from_db()
        self.assertEqual(len(deck.problems), 4)  # refilled to target
        self.assertEqual(deck.current_index, 2)  # progress preserved
        self.assertFalse(data.get("completed"))
        self.assertEqual(data["current_number"], 3)
        self.assertEqual(data["total"], 4)

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_reload_after_deselect_shows_no_topics(self, mock_add):
        # Reproduces the reported bug: after deselecting everything, reloading
        # the practice page (a fresh GET /deck/) must show the "pick a topic"
        # screen, never "finished all N".
        select(self.user, self.add_topic)
        self.client.get("/deck/")
        self.client.post("/deck/advance/")
        self.client.post("/deck/advance/")  # answered 2 of 4

        self._toggle(self.add_topic.id, False)  # deselect everything

        data = self.client.get("/deck/").json()
        self.assertTrue(data.get("no_topics"))
        self.assertFalse(data.get("completed"))

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_reload_reselect_refills_to_target(self, mock_add):
        # After deselect then reselect, a reload must present a full-size deck,
        # not a short one that reads as finished.
        select(self.user, self.add_topic)
        self.client.get("/deck/")
        self.client.post("/deck/advance/")  # answered 1 of 4
        self._toggle(self.add_topic.id, False)
        self._toggle(self.add_topic.id, True)

        data = self.client.get("/deck/").json()
        self.assertFalse(data.get("completed"))
        self.assertEqual(data["total"], 4)
        self.assertEqual(data["current_number"], 2)

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_short_deck_from_earlier_bug_is_healed_on_reload(self, mock_add):
        # A deck persisted shorter than questions_per_day (e.g. left over from
        # an earlier truncation bug) must top back up to the target on reload
        # instead of reporting "finished all <short count>".
        select(self.user, self.add_topic)
        DailyDeck.objects.create(
            user=self.user,
            date=timezone.localdate(),
            problems=[{"problem": "old", "solution": "1"}],
            current_index=1,  # already at the end of this 1-card deck
        )
        data = self.client.get("/deck/").json()
        self.assertFalse(data.get("completed"))
        self.assertEqual(data["total"], 4)
        self.assertEqual(data["current_number"], 2)

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_no_deck_yet_is_a_noop(self, mock_add):
        # No deck for today: toggling shouldn't create one.
        self._toggle(self.add_topic.id, True)
        self.assertFalse(DailyDeck.objects.filter(user=self.user).exists())

    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_finished_deck_is_left_alone(self, mock_add):
        select(self.user, self.add_topic)
        self.client.get("/deck/")
        for _ in range(4):
            self.client.post("/deck/advance/")  # finish the deck
        deck = DailyDeck.objects.get(user=self.user)
        self.assertEqual(deck.current_index, 4)

        self._toggle(self.sub_topic.id, True)

        deck.refresh_from_db()
        self.assertEqual(deck.current_index, 4)
        self.assertEqual(len(deck.problems), 4)

    @mock.patch("myapp.views.mathgenerator.hcf", return_value=("$9-1=$", "$8$"))
    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_course_level_toggle_regenerates_tail(self, mock_add, mock_sub):
        select(self.user, self.add_topic)
        self.client.get("/deck/")
        self.client.post("/deck/advance/")

        # Select the whole course (adds subtraction).
        self.client.patch(
            f"/courses/{self.course.id}/select",
            data=json.dumps({"is_selected": True}),
            content_type="application/json",
        )
        self.client.get("/deck/")  # practice-page load triggers regeneration

        deck = DailyDeck.objects.get(user=self.user)
        self.assertEqual(len(deck.problems), 4)
        self.assertEqual(deck.current_index, 1)

    @mock.patch("myapp.views.mathgenerator.hcf", return_value=("$9-1=$", "$8$"))
    @mock.patch("myapp.views.mathgenerator.gcd", return_value=("$1+1=$", "$2$"))
    def test_toggle_defers_regeneration_until_deck_load(self, mock_add, mock_sub):
        # A toggle only flags the deck stale — it must NOT rebuild the tail on
        # the request path. The heavy regeneration happens on the next GET
        # /deck. This is the perf fix: toggles stay cheap regardless of how
        # many problems the deck holds or how fast the user clicks.
        select(self.user, self.add_topic)
        self.client.get("/deck/")  # build a full addition-only deck
        deck = DailyDeck.objects.get(user=self.user)
        before = deck.problems

        self._toggle(self.sub_topic.id, True)

        # No regeneration yet: problems untouched, deck flagged for later.
        deck.refresh_from_db()
        self.assertTrue(deck.needs_regen)
        self.assertEqual(deck.problems, before)

        # The next practice-page load reconciles the deck and clears the flag.
        self.client.get("/deck/")
        deck.refresh_from_db()
        self.assertFalse(deck.needs_regen)


class TopicExampleTests(TestCase):
    """GET /topics/<id>/example/: a sample problem shown in the topic pickers."""

    def setUp(self):
        self.client = Client()
        self.user = make_user()
        self.client.force_login(self.user)
        self.course = make_course()

    def test_returns_problem_solution_and_steps(self):
        topic = make_topic(self.course, generator_name="gcd")
        res = self.client.get(f"/topics/{topic.id}/example/")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["problem"])
        self.assertTrue(data["solution"])
        self.assertNotIn("$", data["solution"])
        self.assertIsInstance(data["steps"], list)
        # Internal bookkeeping never reaches the client.
        self.assertNotIn("topic_id", data)
        self.assertNotIn("alternatives", data)

    def test_does_not_touch_selection_or_deck(self):
        topic = make_topic(self.course, generator_name="gcd")
        self.client.get(f"/topics/{topic.id}/example/")
        self.assertFalse(UserTopicSelection.objects.filter(user=self.user).exists())
        self.assertFalse(DailyDeck.objects.filter(user=self.user).exists())

    def test_topic_without_generator_is_404(self):
        topic = make_topic(self.course, generator_name="no_such_generator")
        res = self.client.get(f"/topics/{topic.id}/example/")
        self.assertEqual(res.status_code, 404)

    def test_unknown_topic_is_404(self):
        res = self.client.get("/topics/999999/example/")
        self.assertEqual(res.status_code, 404)

    def test_requires_login(self):
        topic = make_topic(self.course, generator_name="gcd")
        res = Client().get(f"/topics/{topic.id}/example/")
        self.assertIn(res.status_code, (401, 403))
