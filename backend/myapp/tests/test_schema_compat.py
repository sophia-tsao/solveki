"""Schema changes must stay compatible with the code that is still running.

A Cloud Run deploy migrates the database before the new revision takes
traffic, so for a while the *old* code writes to the *new* schema. A NOT NULL
column it doesn't know about must therefore have a database-side default
(`db_default`); a Python-side `default` alone does nothing for an INSERT that
leaves the column out. Sign-up broke this way on 2026-11-30 (Settings rows
failed to insert until 0030 gave `email_lookup` a db_default).

Columns on tables that existed before migration 0029 are covered; brand-new
tables (CreateModel) aren't, since old code never writes to them.
"""
from django.apps import apps
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.operations import AddField
from django.db.models import NOT_PROVIDED
from django.test import SimpleTestCase

# NOT NULL columns added to existing tables by migrations 0029-0035, read off
# the migration files on 2026-12-08 (0034 and 0035 on 2026-12-10) (nullable ones, e.g.
# settings.display_name_ct and answerrecord.assignment, need nothing).
# The derived check below catches anything added later.
COLUMNS_ADDED_SINCE_0029 = [
    ("settings", "email_lookup"),   # 0029 (db_default added in 0030)
    ("settings", "angle_unit"),     # 0031
    ("answerrecord", "blur_ms"),    # 0033
    ("answerrecord", "hidden_ms"),
    ("answerrecord", "panel_opens"),
    ("answerrecord", "unusual"),
    ("settings", "flag_count"),
    ("course", "is_exam_prep"),     # 0034
]

FIRST_CHECKED_MIGRATION = 29


def _added_not_null_columns():
    """(model_name, field_name) for each NOT NULL AddField in migrations >= 0029."""
    loader = MigrationLoader(None, ignore_no_migrations=True)  # no DB needed
    found = []
    for (app, name), migration in sorted(loader.disk_migrations.items()):
        if app != "myapp" or int(name.split("_", 1)[0]) < FIRST_CHECKED_MIGRATION:
            continue
        for op in migration.operations:
            # A many-to-many field adds a table, not a column, so old code
            # never writes to it.
            if isinstance(op, AddField) and not op.field.null and not op.field.many_to_many:
                found.append((op.model_name, op.name))
    return found


class DeployCompatibleColumnsTests(SimpleTestCase):
    def _assert_db_default(self, model_name, field_name):
        field = apps.get_model("myapp", model_name)._meta.get_field(field_name)
        self.assertFalse(field.null, f"{model_name}.{field_name} is listed but nullable")
        self.assertIsNot(
            field.db_default, NOT_PROVIDED,
            f"{model_name}.{field_name} is NOT NULL but has no db_default: old code "
            "inserting during a deploy would fail",
        )

    def test_listed_columns_have_db_default(self):
        for model_name, field_name in COLUMNS_ADDED_SINCE_0029:
            with self.subTest(column=f"{model_name}.{field_name}"):
                self._assert_db_default(model_name, field_name)

    def test_topic_keeps_the_course_id_column_the_previous_release_reads(self):
        # 0034 moved topics to many-to-many `courses`. The previous revision
        # still reads myapp_topic.course_id mid-deploy, so the column stays (as
        # `legacy_course`) until a later migration drops it.
        field = apps.get_model("myapp", "Topic")._meta.get_field("legacy_course")
        self.assertEqual(field.column, "course_id")
        self.assertTrue(field.null)

    def test_every_column_added_since_0029_has_db_default(self):
        derived = _added_not_null_columns()
        # The derivation must at least see the columns known today.
        self.assertTrue(set(COLUMNS_ADDED_SINCE_0029) <= set(derived), derived)
        for model_name, field_name in derived:
            with self.subTest(column=f"{model_name}.{field_name}"):
                self._assert_db_default(model_name, field_name)
