"""Tests for the seed_courses management command.

seed_courses creates Course rows and links each already-seeded Topic to its
courses by matching on topic_name (a topic can be in several: SAT Math and ACT
Math reuse curriculum topics). That match is a silent contract: if a name in
seed_courses' CURRICULUM drifts from the name seed_topics writes, the topic is
simply never linked (it lands in the command's "not found" list) and disappears
from every course listing. The contract test below catches that drift the moment
it ships; the behaviour tests exercise the command's create/link/idempotency
logic against the real models.
"""
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from myapp.management.commands.seed_courses import CURRICULUM, EXAM_PREP_COURSES
from myapp.management.commands.seed_topics import TOPICS
from myapp.models import Course, Topic


class CurriculumContractTests(TestCase):
    def test_every_curriculum_topic_is_seeded_by_seed_topics(self):
        # A course topic name that seed_topics never creates would be silently
        # dropped by seed_courses, so guard the two lists against drifting apart.
        seeded_names = {name for name, _generator in TOPICS}
        curriculum_names = {
            name for _course, _grade, names in CURRICULUM for name in names
        }
        orphaned = sorted(curriculum_names - seeded_names)
        self.assertEqual(orphaned, [], f"Curriculum topics not seeded: {orphaned}")

    def test_curriculum_has_no_duplicate_topic_names(self):
        # Each curriculum topic is taught in exactly one school course (its home
        # course). Only test-prep courses share topics with others.
        all_names = [name for _c, _g, names in CURRICULUM for name in names]
        duplicates = sorted({n for n in all_names if all_names.count(n) > 1})
        self.assertEqual(duplicates, [], f"Duplicate curriculum topics: {duplicates}")

    def test_curriculum_course_names_are_unique(self):
        course_names = [name for name, _grade, _topics in CURRICULUM + EXAM_PREP_COURSES]
        self.assertEqual(len(course_names), len(set(course_names)))

    def test_exam_prep_courses_only_reuse_curriculum_topics(self):
        # SAT/ACT borrow topics from the curriculum rather than defining their
        # own, so a student's progress on a topic carries across both. A name
        # that isn't a curriculum topic would be a typo (or a topic with no
        # home course).
        curriculum_names = {name for _c, _g, names in CURRICULUM for name in names}
        for course_name, _grade, names in EXAM_PREP_COURSES:
            self.assertTrue(names, f"{course_name} has no topics")
            self.assertEqual(len(names), len(set(names)), f"{course_name} repeats a topic")
            strays = sorted(set(names) - curriculum_names)
            self.assertEqual(strays, [], f"{course_name} topics not in the curriculum: {strays}")

    def test_sat_and_act_cover_their_core_domains(self):
        # Spot-check one staple topic per exam domain, so a slip in the unit
        # lists that empties a domain fails loudly.
        courses = {name: set(names) for name, _g, names in EXAM_PREP_COURSES}
        for topic in ("Solve a System of Equations", "Factoring Quadratic",
                      "Percent Increase or Decrease", "Special Right Triangles"):
            self.assertIn(topic, courses["SAT Math"])
        for topic in ("Unit Rate", "Multiplication of 2 complex numbers",
                      "Absolute-Value Inequality", "Evaluate a Logarithm",
                      "Law of Sines", "Permutations"):
            self.assertIn(topic, courses["ACT Math"])


class SeedCoursesBehaviourTests(TestCase):
    def _run(self):
        out = StringIO()
        call_command("seed_courses", stdout=out, stderr=StringIO())
        return out.getvalue()

    def test_seeding_after_topics_creates_courses_and_links_every_topic(self):
        call_command("seed_topics", stdout=StringIO())
        output = self._run()

        self.assertEqual(Course.objects.count(), len(CURRICULUM) + len(EXAM_PREP_COURSES))
        # With topics seeded first, nothing should be reported as missing.
        self.assertNotIn("Topics not found", output)
        # Every course lists exactly the topics named for it.
        for course_name, _g, names in CURRICULUM + EXAM_PREP_COURSES:
            course = Course.objects.get(course_name=course_name)
            self.assertEqual(
                set(course.topics.values_list("topic_name", flat=True)), set(names), course_name,
            )

    def test_links_topic_to_the_course_for_its_grade(self):
        call_command("seed_topics", stdout=StringIO())
        self._run()

        grade1 = Course.objects.get(course_name="Grade 1")
        topic = Topic.objects.get(topic_name="Addition of two numbers")
        self.assertEqual(list(topic.courses.all()), [grade1])
        self.assertEqual(grade1.grade_level, 1)

    def test_exam_prep_courses_share_topics_with_the_curriculum(self):
        call_command("seed_topics", stdout=StringIO())
        self._run()

        sat = Course.objects.get(course_name="SAT Math")
        act = Course.objects.get(course_name="ACT Math")
        algebra1 = Course.objects.get(course_name="Algebra I")
        self.assertTrue(sat.is_exam_prep)
        self.assertTrue(act.is_exam_prep)
        self.assertFalse(algebra1.is_exam_prep)
        # One Topic row in three courses, not three copies of it.
        topic = Topic.objects.get(topic_name="Factoring Quadratic")
        self.assertEqual(set(topic.courses.all()), {algebra1, sat, act})
        # Its home course is the curriculum course, never the test prep.
        self.assertEqual(topic.home_course, algebra1)

    def test_reseeding_unlinks_a_topic_no_longer_listed(self):
        # The lists are the source of truth: a stale link (a topic since moved
        # to another course) is removed on the next run, as reassigning the
        # old single course used to do.
        call_command("seed_topics", stdout=StringIO())
        self._run()
        sat = Course.objects.get(course_name="SAT Math")
        stray = Topic.objects.get(topic_name="Addition of two numbers")
        sat.topics.add(stray)
        self._run()
        self.assertNotIn(stray, sat.topics.all())

    def test_missing_topics_are_reported_not_fatal(self):
        # Run seed_courses with no topics seeded: it must not raise, and it must
        # surface the names it could not link rather than failing silently.
        output = self._run()
        self.assertEqual(Course.objects.count(), len(CURRICULUM) + len(EXAM_PREP_COURSES))
        self.assertIn("Topics not found", output)
        self.assertFalse(Topic.courses.through.objects.exists())

    def test_is_idempotent(self):
        call_command("seed_topics", stdout=StringIO())
        self._run()
        self._run()
        # Re-running must not duplicate courses (get_or_create keyed on name)
        # or links.
        self.assertEqual(Course.objects.count(), len(CURRICULUM) + len(EXAM_PREP_COURSES))
        expected_links = sum(len(n) for _c, _g, n in CURRICULUM + EXAM_PREP_COURSES)
        self.assertEqual(Topic.courses.through.objects.count(), expected_links)
        self.assertEqual(
            Course.objects.filter(course_name="Grade 1").count(), 1
        )
