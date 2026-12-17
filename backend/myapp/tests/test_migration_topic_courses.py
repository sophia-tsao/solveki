"""Migration 0034 turns each topic's one course into a many-to-many link.

Production topics are already linked to their courses, so the migration must
carry every link over, keep the old column for the revision still running
during a deploy, and the reverse must put each topic back in one course.
"""
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

BEFORE = [("myapp", "0033_activity_signals")]
AFTER = [("myapp", "0034_topic_courses_many_to_many")]


class TopicCoursesMigrationTests(TransactionTestCase):
    def _migrate(self, target):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(target)
        return executor.loader.project_state(target).apps

    def tearDown(self):
        # Leave the schema at the latest migration for the tests that follow.
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_existing_links_are_carried_over_and_back(self):
        old = self._migrate(BEFORE)
        Course, Topic = old.get_model("myapp", "Course"), old.get_model("myapp", "Topic")
        algebra = Course.objects.create(course_name="Algebra I", grade_level=9)
        linked = Topic.objects.create(topic_name="Factoring Quadratic", course=algebra)
        unlinked = Topic.objects.create(topic_name="Stray")

        new = self._migrate(AFTER)
        Topic = new.get_model("myapp", "Topic")
        Course = new.get_model("myapp", "Course")
        self.assertEqual(
            list(Topic.objects.get(id=linked.id).courses.values_list("id", flat=True)),
            [algebra.id],
        )
        self.assertFalse(Topic.objects.get(id=unlinked.id).courses.exists())
        self.assertFalse(Course.objects.get(id=algebra.id).is_exam_prep)
        # The old column survives for the previous revision, still filled in.
        self.assertEqual(Topic.objects.get(id=linked.id).legacy_course_id, algebra.id)

        # Going back keeps the curriculum course over a test-prep one.
        sat = Course.objects.create(course_name="SAT Math", grade_level=8, is_exam_prep=True)
        Topic.objects.get(id=linked.id).courses.add(sat)
        old = self._migrate(BEFORE)
        Topic = old.get_model("myapp", "Topic")
        self.assertEqual(Topic.objects.get(id=linked.id).course_id, algebra.id)
        self.assertIsNone(Topic.objects.get(id=unlinked.id).course_id)
