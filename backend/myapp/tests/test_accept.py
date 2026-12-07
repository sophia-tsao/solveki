"""The equivalent answer forms generators list (generators/_accept.py).

Each case grades a typed answer against every form a helper returns, exactly
as the deck does against a card's solution and alternatives.
"""
from fractions import Fraction as F

from django.test import SimpleTestCase

from myapp.answers import answer_matches
from myapp.generators import _accept as accept


def _accepted(forms, typed):
    return any(answer_matches(typed, form) for form in forms)


class AcceptFormsTests(SimpleTestCase):
    def check(self, forms, right, wrong):
        for typed in right:
            self.assertTrue(_accepted(forms, typed), f"{typed!r} should match {forms[:3]}")
        for typed in wrong:
            self.assertFalse(_accepted(forms, typed), f"{typed!r} should not match {forms[:3]}")

    def test_canonical_form_comes_first_and_is_bracket_free(self):
        self.assertEqual(accept.interval(F(2), None)[0], "(2, inf)")
        self.assertEqual(accept.interval(1, 5, lo_closed=True)[0], "1 <= x < 5")
        self.assertEqual(accept.union([(None, -1), (3, None)])[0], "(-inf, -1) U (3, inf)")
        self.assertEqual(accept.values([3, -2], var="x")[0], "-2, 3")
        self.assertEqual(accept.linear(F(-1, 2), 3)[0], "y = -1/2x + 3")

    def test_half_line(self):
        self.check(accept.interval(F(2), None),
                   ["(2, inf)", "x>2", "(2,infinity)", "(2, ∞)", "2<x", "(2, oo)"],
                   ["[2, inf)", "x>=2", "(2, 3)", "x<2"])

    def test_closed_end_is_required_when_the_endpoint_belongs(self):
        self.check(accept.interval(1, 5, lo_closed=True),
                   ["1 <= x < 5", "[1, 5)", "5 > x >= 1"],
                   ["(1, 5)", "[1, 5]", "1 < x < 5"])

    def test_either_ends_accepts_open_or_closed(self):
        self.check(accept.interval(F(-1, 2), 3, either_ends=True),
                   ["(-1/2, 3)", "[-0.5, 3]", "-1/2 <= x < 3", "(-0.5,3]"],
                   ["(-1, 3)", "(1/2, 3)"])

    def test_union_in_any_order_and_spelling(self):
        self.check(accept.union([(None, F(-1)), (F(3), None)], either_ends=True),
                   ["(-inf,-1) U (3,inf)", "x<-1 or x>3", "(3, inf) U (-inf, -1)",
                    "(-infinity,-1]u[3,infinity)", "(-∞, -1) ∪ (3, ∞)"],
                   ["(-1, 3)", "(-inf, -1)", "x<-1 and x>3"])

    def test_list_in_any_order_with_or_without_the_variable(self):
        self.check(accept.values([3, -2], var="x"),
                   ["-2, 3", "3,-2", "x=3, x=-2", "x = -2 or x = 3", "x = -2, 3"],
                   ["-2", "2, 3", "-2, 3, 4"])

    def test_single_value_with_the_variable(self):
        self.check(accept.value(F(1, 2), var="x"), ["1/2", "0.5", "x = 1/2", "x=.5"], ["2", "y = 1/2"])

    def test_infinite_limits_and_dne(self):
        self.check(accept.limit("inf"), ["inf", "Infinity", "∞", "+inf", "positive infinity"],
                   ["-inf", "DNE"])
        self.check(accept.limit("-inf"), ["-inf", "-infinity", "-∞", "negative infinity"], ["inf"])
        self.check(accept.limit("DNE"), ["dne", "does not exist", "Doesn't exist"], ["0", "inf"])
        self.check(accept.limit(F(3, 4)), ["3/4", "0.75"], ["DNE"])

    def test_line_in_any_term_order_and_slope_spelling(self):
        self.check(accept.linear(F(-1, 2), 3),
                   ["y=-1/2x+3", "y = 3 - x/2", "y=-0.5x+3", "y=3-(1/2)x", "y = -(1/2)*x + 3"],
                   ["y=1/2x+3", "y=-1/2x-3", "y = 3"])
        self.check(accept.linear(2, 0), ["y=2x", "y = 2*x"], ["y=2"])
        self.check(accept.linear(0, -4), ["y=-4"], ["y=-4x"])

    def test_pair_with_names(self):
        self.check(accept.pair(2, -1, names=("a", "b")),
                   ["(2,-1)", "a=2, b=-1", "b=-1,a=2", "a = 2 and b = -1"],
                   ["(-1,2)", "a=-1, b=2"])

    def test_words(self):
        self.check(accept.words("removable", "hole"), ["Removable", "hole"], ["jump"])

    def test_forms_are_unique_and_capped(self):
        forms = accept.union([(None, -3), (-1, 1), (2, None)], either_ends=True)
        self.assertEqual(len(forms), len({"".join(f.split()).lower() for f in forms}))
        self.assertLessEqual(len(forms), 150)
