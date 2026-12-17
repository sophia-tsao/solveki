"""Let a topic belong to several courses.

Adds ``Topic.courses`` (many courses per topic), so test-prep courses such as
SAT Math and ACT Math can list curriculum topics without copying them. Every
existing ``Topic.course`` link is copied into it, so each topic stays in the
course it was in. Also adds ``Course.is_exam_prep``.

The old one-course column is not dropped yet. A deploy migrates before the new
revision takes traffic, so the previous revision keeps reading
``myapp_topic.course_id`` for a while. The field is renamed to
``legacy_course`` (same column) so new code can't use it by mistake, and a
later migration drops it. ``is_exam_prep`` gets a ``db_default`` for the same
reason: the previous revision inserts courses without it.
"""

import django.db.models.deletion
from django.db import migrations, models


def copy_course_links(apps, schema_editor):
    Topic = apps.get_model("myapp", "Topic")
    Through = Topic.courses.through
    Through.objects.bulk_create(
        [
            Through(topic_id=topic_id, course_id=course_id)
            for topic_id, course_id in Topic.objects.filter(legacy_course__isnull=False)
            .values_list("id", "legacy_course_id")
        ],
        ignore_conflicts=True,
    )


def restore_course_links(apps, schema_editor):
    # Going back to one course per topic keeps each topic's home course: its
    # curriculum course if it has one, else its lowest-grade course.
    Topic = apps.get_model("myapp", "Topic")
    for topic in Topic.objects.prefetch_related("courses"):
        courses = list(topic.courses.all())
        if courses:
            topic.legacy_course = min(courses, key=lambda c: (c.is_exam_prep, c.grade_level, c.id))
            topic.save(update_fields=["legacy_course"])


class Migration(migrations.Migration):

    dependencies = [
        ("myapp", "0033_activity_signals"),
    ]

    operations = [
        migrations.AddField(
            model_name="course",
            name="is_exam_prep",
            field=models.BooleanField(db_default=False, default=False),
        ),
        # Pin the column name and free the "topics" reverse name; then rename
        # the field. Neither changes the database (the column stays course_id).
        migrations.AlterField(
            model_name="topic",
            name="course",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name="+", db_column="course_id", to="myapp.course",
            ),
        ),
        migrations.RenameField(
            model_name="topic",
            old_name="course",
            new_name="legacy_course",
        ),
        migrations.AddField(
            model_name="topic",
            name="courses",
            field=models.ManyToManyField(blank=True, related_name="topics", to="myapp.course"),
        ),
        migrations.RunPython(copy_course_links, restore_course_links),
    ]
