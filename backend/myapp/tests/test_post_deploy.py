from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import SimpleTestCase

COMMAND = "myapp.management.commands.post_deploy.call_command"


class PostDeployTests(SimpleTestCase):
    def run_command(self, *args):
        with mock.patch(COMMAND) as inner:
            call_command("post_deploy", *args, stdout=StringIO())
        return [c.args[0] for c in inner.call_args_list]

    def test_seeds_topics_before_courses(self):
        self.assertEqual(self.run_command(), ["seed_topics", "seed_courses"])

    def test_perf_account_only_when_asked(self):
        self.assertEqual(
            self.run_command("--perf-account"),
            ["seed_topics", "seed_courses", "seed_perf_account"],
        )
