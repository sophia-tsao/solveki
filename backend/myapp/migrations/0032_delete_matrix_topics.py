"""Delete the matrix topics, which Solveki no longer teaches.

Removes the AP Calculus matrix topics (2x2 determinant, 2x2 matrix operations)
and the Pre-Calculus "Matrices & Linear Transformations" topics, matched by their
stable generator names. Deleting a Topic also deletes, by cascade, students'
selections, reviews, daily grades, answer records and assignment links for it;
problem reports keep their row with the topic cleared. Cards already stored in
a deck that name a deleted topic are still shown and are simply not graded
(see `advance_deck`). The generators are gone, so the reverse can't recreate
the topics: it's a no-op.
"""
from django.db import migrations

MATRIX_GENERATORS = [
    "int_matrix_22_determinant",
    "alg2_matrix_operation",
    "pc_inverse_matrix_entry",
    "pc_matrix_transform_point",
    "pc_matrix_composition",
    "pc_markov_transition",
]


def delete_matrix_topics(apps, schema_editor):
    Topic = apps.get_model("myapp", "Topic")
    Topic.objects.filter(generator_name__in=MATRIX_GENERATORS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("myapp", "0031_settings_angle_unit"),
    ]

    operations = [
        migrations.RunPython(delete_matrix_topics, migrations.RunPython.noop),
    ]
