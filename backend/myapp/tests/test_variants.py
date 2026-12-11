import random

from django.test import SimpleTestCase

from myapp.generators import LOCAL_GENERATORS
from myapp.generators._variants import (
    AP, AP_SHARE, CLASSIC, CLASSIC_SHARE, OTHER_SHARE, _draw_weights, iter_variants, with_variants,
)
from myapp.management.commands.seed_courses import CURRICULUM
from myapp.management.commands.seed_topics import TOPICS


def _make():
    """A throwaway dispatcher with one extra variant (never registered)."""
    @with_variants
    def gen(max_n=5):
        return f"classic {max_n}", "1", []

    @gen.variant("other")
    def _other():
        return "other", "2", []

    return gen


class WithVariantsTests(SimpleTestCase):
    def test_no_argument_call_still_works(self):
        problem, solution, steps = _make()()
        self.assertIn(solution, {"1", "2"})

    def test_variant_can_be_forced(self):
        gen = _make()
        self.assertEqual(gen(variant=CLASSIC)[0], "classic 5")
        self.assertEqual(gen(variant="other")[0], "other")

    def test_params_reach_only_variants_that_accept_them(self):
        gen = _make()
        self.assertEqual(gen(variant=CLASSIC, max_n=9)[0], "classic 9")
        self.assertEqual(gen(variant="other", max_n=9)[0], "other")

    def test_unknown_variant_raises(self):
        with self.assertRaises(KeyError):
            _make()(variant="bogus")

    def test_duplicate_or_weightless_variant_rejected(self):
        gen = _make()
        with self.assertRaises(ValueError):
            gen.variant("other")
        with self.assertRaises(ValueError):
            gen.variant("free", weight=0)

    def test_random_pick_reaches_every_variant_and_is_seedable(self):
        gen = _make()
        random.seed(0)
        first = [gen()[0] for _ in range(200)]
        random.seed(0)
        self.assertEqual(first, [gen()[0] for _ in range(200)])
        self.assertEqual(set(first), {"classic 5", "other"})

    def test_classic_only_dispatcher_draws_no_randomness(self):
        @with_variants
        def solo():
            return "p", "s", []
        random.seed(0)
        solo()
        after = random.random()
        random.seed(0)
        self.assertEqual(after, random.random())

    def test_iter_variants(self):
        gen = _make()
        labels = [label for label, _ in iter_variants(gen)]
        self.assertEqual(labels, ["[classic]", "[other]"])
        plain = LOCAL_GENERATORS["addition"]
        if not hasattr(plain, "variants"):
            self.assertEqual(iter_variants(plain), [("", plain)])


class RegisteredVariantsTests(SimpleTestCase):
    def test_variant_functions_are_not_registered_generators(self):
        registered = set(map(id, LOCAL_GENERATORS.values()))
        for name, gen in LOCAL_GENERATORS.items():
            for variant, (fn, weight) in getattr(gen, "variants", {}).items():
                with self.subTest(generator=name, variant=variant):
                    self.assertGreater(weight, 0)
                    if variant != CLASSIC:
                        self.assertNotIn(id(fn), registered)


def _make_ap(n_other):
    """A throwaway dispatcher with one AP-style variant and `n_other` others."""
    @with_variants
    def gen():
        return "classic", "1", []

    @gen.ap_variant("ap_style")
    def _ap():
        return "ap", "1", []

    for i in range(n_other):
        gen.variant(f"other{i}")(lambda i=i: (f"other{i}", "1", []))
    return gen


class APTierTests(SimpleTestCase):
    def shares(self, gen):
        weights = _draw_weights(gen.variants, gen.tiers)
        total = sum(weights)
        return dict(zip(gen.variants, (w / total for w in weights)))

    def test_no_ap_variant_keeps_classic_weight_two(self):
        gen = _make()
        self.assertEqual(_draw_weights(gen.variants, gen.tiers), [2, 1])

    def test_fixed_shares_with_other_variants(self):
        for n_other in (1, 3):
            with self.subTest(n_other=n_other):
                shares = self.shares(_make_ap(n_other))
                self.assertAlmostEqual(shares["ap_style"], AP_SHARE)
                self.assertAlmostEqual(shares[CLASSIC], CLASSIC_SHARE)
                for i in range(n_other):
                    self.assertAlmostEqual(shares[f"other{i}"], OTHER_SHARE / n_other)

    def test_shares_renormalise_without_other_variants(self):
        shares = self.shares(_make_ap(0))
        self.assertAlmostEqual(shares["ap_style"], 0.625)
        self.assertAlmostEqual(shares[CLASSIC], 0.375)

    def test_ap_share_splits_across_ap_variants(self):
        gen = _make_ap(2)
        gen.ap_variant("ap_second")(lambda: ("ap2", "1", []))
        shares = self.shares(gen)
        self.assertAlmostEqual(shares["ap_style"], AP_SHARE / 2)
        self.assertAlmostEqual(shares["ap_second"], AP_SHARE / 2)

    def test_ap_names_are_checked(self):
        gen = _make_ap(1)
        with self.assertRaises(ValueError):
            gen.ap_variant("table")
        with self.assertRaises(ValueError):
            gen.ap_variant("ap_style")
        with self.assertRaises(ValueError):
            gen.variant("ap_sneaky")

    def test_served_frequency_order(self):
        gen = _make_ap(4)
        random.seed(0)
        counts = {}
        for _ in range(10000):
            problem = gen()[0]
            counts[problem] = counts.get(problem, 0) + 1
        others = [counts.get(f"other{i}", 0) for i in range(4)]
        self.assertGreater(counts["ap"], counts["classic"])
        self.assertGreater(counts["classic"], max(others))
        self.assertGreater(counts["ap"], sum(others))


class APCoverageTests(SimpleTestCase):
    def test_every_ap_course_topic_has_an_ap_style_variant(self):
        generator_of = dict(TOPICS)
        courses = {name: topics for name, _grade, topics in CURRICULUM}
        missing = []
        for course in ("Pre-Calculus", "AP Calculus"):
            for topic in courses[course]:
                gen = LOCAL_GENERATORS.get(generator_of.get(topic))
                tiers = getattr(gen, "tiers", {})
                if AP not in tiers.values():
                    missing.append(f"{course}: {topic} ({generator_of.get(topic)})")
        self.assertEqual(missing, [], "Topics without an AP-style variant:\n" + "\n".join(missing))
