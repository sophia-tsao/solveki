"""Math-correctness tests for the G5 sequence / integral / statistics overrides.

For each generator we parse the numeric inputs back out of the problem text,
recompute the expected answer with the same rounding the generator states, and
assert it matches over many random samples. We also guard typeability: no
banned LaTeX tokens, no braces/brackets, no number carrying more than three
decimals, and none of the library's original "arithmatic"/"mdian" typos.
"""
import math
import re
from fractions import Fraction
from decimal import Decimal, ROUND_HALF_UP

from django.test import TestCase

# Importing the module runs its @register side effects.
from myapp.generators import lib_seqstats_gen  # noqa: F401
from myapp.generators import LOCAL_GENERATORS
from myapp.generators._variants import classic
from myapp.generators._format import num, frac_from


def _half_up(value, places):
    """Round halves up, as served answers do (``round`` rounds them to even)."""
    exact = Decimal(repr(float(value)))
    return float(exact.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


SAMPLES = 400

# Tokens that must never appear in a typeable problem or solution.
_BANNED = [
    r"\frac", r"\sqrt", r"\geq", r"\leq", r"\neq", r"\times", r"\cdot",
    r"\infty", r"\begin", "{", "}", "[", "]",
]

# A number token with 4+ decimal places (would break the 3dp typeable rule).
_TOO_MANY_DECIMALS = re.compile(r"\d+\.\d{4,}")

NUM = r"-?\d+(?:\.\d+)?"
INT = r"-?\d+"
# An integer or reduced fraction a/b.
FRAC = r"-?\d+(?:/\d+)?"


def _median(values):
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def _parse_frac(text):
    if "/" in text:
        p, q = text.split("/")
        return Fraction(int(p), int(q))
    return Fraction(int(text))


class TypeabilityMixin:
    """Shared guards run against every generated (problem, solution)."""

    def _assert_typeable(self, problem, solution):
        for text in (problem, solution):
            for token in _BANNED:
                self.assertNotIn(
                    token, text, f"banned token {token!r} in {text!r}"
                )
            self.assertIsNone(
                _TOO_MANY_DECIMALS.search(text),
                f">3 decimals in {text!r}",
            )
            self.assertNotIn("arithmatic", text)
            self.assertNotIn("mdian", text)


class MeanMedianTests(TypeabilityMixin, TestCase):
    DATA = re.compile(r"series of numbers: (?P<data>[\d, ]+?)\.")
    SOLUTION = re.compile(rf"(?P<mean>{NUM}), (?P<median>{NUM})")

    def test_mean_median(self):
        import random
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["mean_median"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            self._assert_typeable(problem, solution)
            m = self.DATA.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            data = [int(v) for v in m.group("data").split(", ")]
            exp_mean = _half_up(sum(data) / len(data), 3)
            exp_median = _half_up(_median(data), 3)
            s = self.SOLUTION.search(solution)
            self.assertIsNotNone(s, f"could not parse solution: {solution!r}")
            self.assertAlmostEqual(float(s.group("mean")), exp_mean, places=3)
            self.assertAlmostEqual(
                float(s.group("median")), exp_median, places=3
            )


class DataSummaryTests(TypeabilityMixin, TestCase):
    DATA = re.compile(r"data set: (?P<data>[\d, ]+?)\.")
    SOLUTION = re.compile(rf"(?P<mean>{NUM}), (?P<sd>{NUM}), (?P<var>{NUM})")

    def test_data_summary(self):
        import random
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["data_summary"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            self._assert_typeable(problem, solution)
            m = self.DATA.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            data = [int(v) for v in m.group("data").split(", ")]
            n = len(data)
            mean = sum(data) / n
            variance = sum((x - mean) ** 2 for x in data) / n
            sd = math.sqrt(variance)
            s = self.SOLUTION.search(solution)
            self.assertIsNotNone(s, f"could not parse solution: {solution!r}")
            self.assertAlmostEqual(
                float(s.group("mean")), _half_up(mean, 3), places=3
            )
            self.assertAlmostEqual(
                float(s.group("sd")), _half_up(sd, 3), places=3
            )
            self.assertAlmostEqual(
                float(s.group("var")), _half_up(variance, 3), places=3
            )


    def test_data_summary_rounds_the_exact_values(self):
        # Exact comparison (no tolerance): each statistic is the half-up 3dp
        # rounding of its exact value. A variance over N = 12 can end in
        # ...0625, where a float that drifted to ...06249999 misrounds.
        import random
        from decimal import localcontext
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["data_summary"])
        for _ in range(2000):
            problem, solution = gen()[:2]
            data = [int(v) for v in self.DATA.search(problem).group("data").split(", ")]
            n = len(data)
            mean = Fraction(sum(data), n)
            variance = sum((x - mean) ** 2 for x in data) / n
            with localcontext() as ctx:
                ctx.prec = 50
                sd = (Decimal(variance.numerator) / Decimal(variance.denominator)).sqrt()
            self.assertEqual(solution, f"{num(mean)}, {num(sd)}, {num(variance)}", problem)

    def test_data_summary_variance_tie_rounds_up(self):
        # Data whose population variance is exactly 127.1875 (= 2035/16).
        import random
        from unittest import mock
        data = [46, 29, 23, 20, 35, 26, 22, 47, 44, 37, 32, 8]
        mean = Fraction(sum(data), 12)
        self.assertEqual(sum((x - mean) ** 2 for x in data) / 12, Fraction(2035, 16))
        draws = iter(data)
        with mock.patch.object(random, "choice", return_value=12),                 mock.patch.object(random, "randint", side_effect=lambda lo, hi: next(draws)):
            solution = classic(LOCAL_GENERATORS["data_summary"])()[1]
        self.assertTrue(solution.endswith(", 127.188"), solution)


class ArithmeticProgressionSumTests(TypeabilityMixin, TestCase):
    PROBLEM = re.compile(
        rf"first (?P<n>\d+) terms .* first term (?P<a>{INT}) and common "
        rf"difference (?P<d>{INT})"
    )

    def test_ap_sum(self):
        import random
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["arithmetic_progression_sum"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            self._assert_typeable(problem, solution)
            self.assertNotIn(".", solution)  # always an integer, no .0
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            n, a, d = int(m.group("n")), int(m.group("a")), int(m.group("d"))
            expected = n * (2 * a + (n - 1) * d) // 2
            self.assertEqual(int(solution), expected)


class GeometricProgressionTests(TypeabilityMixin, TestCase):
    PROBLEM = re.compile(
        rf"first term a = (?P<a>{INT}) and common ratio r = (?P<r>{INT})\. "
        rf"Find the (?P<n>\d+)(?:st|nd|rd|th) term"
    )

    def test_gp_term(self):
        import random
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["geometric_progression"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            self._assert_typeable(problem, solution)
            self.assertNotIn(".", solution)
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            a, r, n = int(m.group("a")), int(m.group("r")), int(m.group("n"))
            self.assertEqual(int(solution), a * r ** (n - 1))


class DefiniteIntegralTests(TypeabilityMixin, TestCase):
    PROBLEM = re.compile(
        rf"integral of (?P<p>{INT})x\^2 \+ (?P<q>{INT})x \+ (?P<s>{INT}) "
        rf"from x = (?P<a>{INT}) to x = (?P<b>{INT})"
    )

    def test_definite_integral(self):
        import random
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["definite_integral"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            self._assert_typeable(problem, solution)
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            p, q, s = int(m.group("p")), int(m.group("q")), int(m.group("s"))
            a, b = int(m.group("a")), int(m.group("b"))

            def antideriv(x):
                x = Fraction(x)
                return Fraction(p, 3) * x ** 3 + Fraction(q, 2) * x ** 2 + s * x

            expected = antideriv(b) - antideriv(a)
            self.assertEqual(_parse_frac(solution), expected)


class PowerRuleIntegrationTests(TypeabilityMixin, TestCase):
    # Match integrand terms like "9x^5", "3x" or "x" (a coefficient of 1 is omitted).
    TERM = re.compile(r"(?P<coef>\d*)x(?:\^(?P<exp>\d+))?")

    def test_power_rule(self):
        import random
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["power_rule_integration"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            self._assert_typeable(problem, solution)
            self.assertTrue(solution.endswith(" + C"), solution)

            # Parse the integrand from between "of " and the first ".".
            integrand_str = problem.split("of ", 1)[1].split(".", 1)[0]
            integrand = {}
            for tm in self.TERM.finditer(integrand_str):
                exp = int(tm.group("exp")) if tm.group("exp") else 1
                integrand[exp] = int(tm.group("coef") or 1)
            self.assertTrue(integrand, f"no terms parsed: {problem!r}")

            # Expected antiderivative, canonical descending.
            antideriv = {e + 1: Fraction(c, e + 1) for e, c in integrand.items()}
            expected_terms = [
                f"{'' if coef == 1 else frac_from(coef)}x^{ne}"
                for ne, coef in sorted(antideriv.items(), reverse=True)
            ]
            expected = " + ".join(expected_terms) + " + C"
            self.assertNotRegex(solution, r"(?<![\d/])1x", "unit coefficient should be omitted")
            self.assertEqual(solution, expected)


class ConfidenceIntervalTests(TypeabilityMixin, TestCase):
    PROBLEM = re.compile(
        rf"mean (?P<mean>{INT}), standard deviation (?P<s>{INT}), and size "
        rf"n = (?P<n>\d+)\. Using the critical value z = (?P<z>{NUM})"
    )
    SOLUTION = re.compile(rf"\((?P<low>{NUM}), (?P<high>{NUM})\)")

    def test_confidence_interval(self):
        import random
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["confidence_interval"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            self._assert_typeable(problem, solution)
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            mean = int(m.group("mean"))
            s = int(m.group("s"))
            n = int(m.group("n"))
            z = float(m.group("z"))
            margin = z * s / math.sqrt(n)
            sol = self.SOLUTION.search(solution)
            self.assertIsNotNone(sol, f"could not parse solution: {solution!r}")
            low, high = float(sol.group("low")), float(sol.group("high"))
            self.assertLess(low, high, f"endpoints out of order: {solution!r}")
            self.assertAlmostEqual(low, _half_up(mean - margin, 3), places=3)
            self.assertAlmostEqual(high, _half_up(mean + margin, 3), places=3)


class QuadraticEquationTests(TypeabilityMixin, TestCase):
    PROBLEM = re.compile(
        r"equation (?P<a>\d+)x\^2 (?P<bs>[+-]) (?P<b>\d+)x "
        r"(?P<cs>[+-]) (?P<c>\d+) = 0"
    )
    SOLUTION = re.compile(rf"(?P<r1>{FRAC}), (?P<r2>{FRAC})")

    def test_quadratic(self):
        import random
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["quadratic_equation"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            self._assert_typeable(problem, solution)
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            a = int(m.group("a"))
            b = int(m.group("b")) * (1 if m.group("bs") == "+" else -1)
            c = int(m.group("c")) * (1 if m.group("cs") == "+" else -1)

            s = self.SOLUTION.search(solution)
            self.assertIsNotNone(s, f"could not parse solution: {solution!r}")
            r1 = _parse_frac(s.group("r1"))
            r2 = _parse_frac(s.group("r2"))
            self.assertLessEqual(r1, r2, f"roots out of order: {solution!r}")
            # Each stated root must satisfy a x^2 + b x + c = 0 exactly.
            for r in (r1, r2):
                self.assertEqual(a * r * r + b * r + c, 0, f"{r} not a root")
