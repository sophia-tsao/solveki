"""Math-correctness tests for the ``lib_geometry_gen`` library overrides.

For each overridden generator we run it many times under a fixed seed, parse
the inputs back out of the PROBLEM string with a regex, independently recompute
the expected answer, and assert the generator's stated solution matches. We
also assert every solution is typeable: no banned LaTeX/notation tokens and no
decimal carrying more than three fractional digits.
"""
import itertools
import math
import random
import re
from fractions import Fraction
from unittest.mock import patch

from django.test import TestCase

# Importing the module runs its @register side effects.
from myapp.generators import lib_geometry_gen  # noqa: F401
from myapp.generators import LOCAL_GENERATORS
from myapp.generators._angles import angle_units
from myapp.generators._variants import classic

SAMPLES = 500

# Tokens that must never appear in a typeable solution.
_BANNED = ["\\frac", "\\sqrt", "\\langle", "\\rangle", "\\geq", "\\leq",
           "\\neq", "\\times", "\\cdot", "\\infty", "\\begin", "[", "]",
           "{", "}"]

# A decimal with 4+ fractional digits (evidence of unrounded output).
_LONG_DECIMAL = re.compile(r"\d+\.\d{4,}")


def _assert_typeable(test, solution):
    for tok in _BANNED:
        test.assertNotIn(tok, solution, f"banned token {tok!r} in {solution!r}")
    test.assertIsNone(
        _LONG_DECIMAL.search(solution),
        f"solution has >3 decimal places: {solution!r}",
    )
    # No trailing '.0' style integers rendered as floats.
    for number in re.findall(r"-?\d+\.\d+", solution):
        test.assertNotEqual(number[-2:], ".0", f"trailing .0 in {solution!r}")


def _num(value, places=3):
    """Mirror of _format.num for independent expected-value comparison."""
    rounded = round(float(value), places)
    if rounded == int(rounded):
        return str(int(rounded))
    text = f"{rounded:.{places}f}".rstrip("0").rstrip(".")
    return text if text else "0"


class AreaOfCircleTests(TestCase):
    PROBLEM = re.compile(r"radius \$(?P<r>\d+)\$")

    def test_area_matches(self):
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["area_of_circle"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            r = int(m.group("r"))
            self.assertEqual(solution, _num(math.pi * r * r), problem)
            _assert_typeable(self, solution)


class AreaGivenCenterPointTests(TestCase):
    PROBLEM = re.compile(
        r"center \$\((?P<cx>-?\d+), (?P<cy>-?\d+)\)\$ that passes through "
        r"the point \$\((?P<px>-?\d+), (?P<py>-?\d+)\)\$"
    )

    def test_area_matches(self):
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["area_of_circle_given_center_and_point"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            cx, cy = int(m.group("cx")), int(m.group("cy"))
            px, py = int(m.group("px")), int(m.group("py"))
            r2 = (px - cx) ** 2 + (py - cy) ** 2
            self.assertNotEqual(r2, 0, f"zero radius: {problem!r}")
            self.assertEqual(solution, _num(math.pi * r2), problem)
            _assert_typeable(self, solution)


class CircumferenceTests(TestCase):
    PROBLEM = re.compile(r"radius \$(?P<r>\d+)\$")

    def test_circumference_matches(self):
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["circumference"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            r = int(m.group("r"))
            self.assertEqual(solution, _num(2 * math.pi * r), problem)
            _assert_typeable(self, solution)


class SectorAreaTests(TestCase):
    PROBLEM = re.compile(
        r"radius \$(?P<r>\d+)\$ and central angle \$(?P<theta>\d+)\$ degrees"
    )

    def test_sector_area_matches(self):
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["sector_area"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            r = int(m.group("r"))
            theta = int(m.group("theta"))
            expected = (theta / 360) * math.pi * r * r
            self.assertEqual(solution, _num(expected), problem)
            _assert_typeable(self, solution)


class DistanceTwoPointsTests(TestCase):
    PROBLEM = re.compile(
        r"points \$\((?P<x1>-?\d+), (?P<y1>-?\d+)\)\$ and "
        r"\$\((?P<x2>-?\d+), (?P<y2>-?\d+)\)\$"
    )

    def test_distance_matches(self):
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["distance_two_points"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            x1, y1 = int(m.group("x1")), int(m.group("y1"))
            x2, y2 = int(m.group("x2")), int(m.group("y2"))
            expected = math.hypot(x2 - x1, y2 - y1)
            self.assertEqual(solution, _num(expected), problem)
            _assert_typeable(self, solution)

    def test_points_always_differ(self):
        # Regression: both points could be the same, giving distance 0.
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["distance_two_points"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            m = self.PROBLEM.search(problem)
            self.assertNotEqual((m.group("x1"), m.group("y1")),
                                (m.group("x2"), m.group("y2")), problem)
            self.assertGreater(float(solution), 0, problem)

    def test_identical_draw_is_redrawn(self):
        # Force the first four draws to name the same point twice.
        draws = itertools.chain([3, 4, 3, 4], itertools.cycle([1, 2, 7, 9]))
        gen = classic(LOCAL_GENERATORS["distance_two_points"])
        with patch.object(lib_geometry_gen.random, "randint",
                          side_effect=lambda lo, hi: next(draws)):
            problem, solution = gen()[:2]
        self.assertGreater(float(solution), 0, problem)


class MidpointTests(TestCase):
    PROBLEM = re.compile(
        r"points \$\((?P<x1>-?\d+), (?P<y1>-?\d+)\)\$ and "
        r"\$\((?P<x2>-?\d+), (?P<y2>-?\d+)\)\$"
    )
    SOLUTION = re.compile(
        r"^\((?P<mx>-?\d+(?:\.\d+)?), (?P<my>-?\d+(?:\.\d+)?)\)$"
    )

    def test_midpoint_matches(self):
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["midpoint_of_two_points"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            x1, y1 = int(m.group("x1")), int(m.group("y1"))
            x2, y2 = int(m.group("x2")), int(m.group("y2"))
            sm = self.SOLUTION.match(solution)
            self.assertIsNotNone(sm, f"bad pair format: {solution!r}")
            self.assertEqual(sm.group("mx"), _num((x1 + x2) / 2), problem)
            self.assertEqual(sm.group("my"), _num((y1 + y2) / 2), problem)
            _assert_typeable(self, solution)


class EuclidianNormTests(TestCase):
    PROBLEM = re.compile(r"vector \$\((?P<vec>[-\d, ]+)\)\$")

    def test_norm_matches(self):
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["euclidian_norm"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            components = [int(v) for v in m.group("vec").split(", ")]
            self.assertGreaterEqual(len(components), 2)
            self.assertLessEqual(len(components), 4)
            self.assertTrue(any(components), f"zero vector: {problem!r}")
            expected = math.sqrt(sum(c * c for c in components))
            self.assertEqual(solution, _num(expected), problem)
            _assert_typeable(self, solution)


def _parse_frac(text):
    text = text.strip()
    if "/" in text:
        n, d = text.split("/")
        return Fraction(int(n), int(d))
    return Fraction(int(text))


class EquationOfLineTests(TestCase):
    PROBLEM = re.compile(
        r"points \$\((?P<x1>-?\d+), (?P<y1>-?\d+)\)\$ and "
        r"\$\((?P<x2>-?\d+), (?P<y2>-?\d+)\)\$"
    )
    # y = <slope>x [+|- <intercept>]; slope may be '', '-', int, or a/b.
    SOLUTION = re.compile(
        r"^y = (?P<slope>-?\d+/\d+|-?\d+|-?)x"
        r"(?: (?P<sign>[+-]) (?P<b>\d+/\d+|\d+))?$"
    )

    def test_line_matches(self):
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["equation_of_line_from_two_points"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            x1, y1 = int(m.group("x1")), int(m.group("y1"))
            x2, y2 = int(m.group("x2")), int(m.group("y2"))
            self.assertNotEqual(x2, x1, f"vertical line: {problem!r}")
            self.assertNotEqual(y2, y1, f"horizontal line: {problem!r}")

            sm = self.SOLUTION.match(solution)
            self.assertIsNotNone(sm, f"bad line format: {solution!r}")
            slope_raw = sm.group("slope")
            if slope_raw in ("", "+"):
                got_m = Fraction(1)
            elif slope_raw == "-":
                got_m = Fraction(-1)
            else:
                got_m = _parse_frac(slope_raw)
            if sm.group("b") is None:
                got_b = Fraction(0)
            else:
                mag = _parse_frac(sm.group("b"))
                got_b = mag if sm.group("sign") == "+" else -mag

            expected_m = Fraction(y2 - y1, x2 - x1)
            expected_b = Fraction(y1) - expected_m * x1
            self.assertEqual(got_m, expected_m, f"slope wrong: {problem!r} -> {solution!r}")
            self.assertEqual(got_b, expected_b, f"intercept wrong: {problem!r} -> {solution!r}")
            _assert_typeable(self, solution)


NEW_SAMPLES = 2000


class PerimeterOfPolygonsTests(TestCase):
    PROBLEM = re.compile(r"has \$(?P<n>\d+)\$ sides with lengths (?P<lengths>.+?)\. What")

    def test_perimeter_matches(self):
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["perimeter_of_polygons"])
        for _ in range(NEW_SAMPLES):
            problem, solution = gen()[:2]
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            sides = [int(v) for v in re.findall(r"\$(\d+)\$ cm", m.group("lengths"))]
            self.assertEqual(len(sides), int(m.group("n")), problem)
            self.assertEqual(solution, str(sum(sides)), problem)


class ValidTriangleTests(TestCase):
    PROBLEM = re.compile(
        r"side lengths \$(?P<a>\d+)\$, \$(?P<b>\d+)\$, and \$(?P<c>\d+)\$\?$"
    )

    def test_validity_matches(self):
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["valid_triangle"])
        seen = set()
        for _ in range(NEW_SAMPLES):
            problem, solution = gen()[:2]
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            a, b, c = (int(m.group(k)) for k in "abc")
            exists = a + b > c and b + c > a and a + c > b
            self.assertEqual(solution, "yes" if exists else "no", problem)
            seen.add(solution)
        self.assertEqual(seen, {"yes", "no"})

    def test_degenerate_triangle_is_no(self):
        with patch("random.randint", side_effect=[3, 4, 7]):
            self.assertEqual(classic(LOCAL_GENERATORS["valid_triangle"])()[1], "no")


class ArcLengthTests(TestCase):
    PROBLEM = re.compile(
        r"radius \$(?P<r>\d+)\$ and central angle \$(?P<theta>\d+)\^\\circ\$"
    )

    def test_arc_length_matches(self):
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["arc_length"])
        for _ in range(NEW_SAMPLES):
            problem, solution = gen()[:2]
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            self.assertIn("nearest thousandth", problem)
            r, theta = int(m.group("r")), int(m.group("theta"))
            expected = theta / 360 * 2 * math.pi * r
            self.assertEqual(solution, _num(expected), problem)
            _assert_typeable(self, solution)


class RadianSectorAndArcTests(TestCase):
    """Sector area and arc length with the central angle in radians (see generators/_angles.py)."""

    def _samples(self, name, pattern):
        random.seed(0)
        gen = classic(LOCAL_GENERATORS[name])
        for _ in range(SAMPLES):
            with angle_units("radians") as record:
                problem, solution = gen()[:2]
            self.assertEqual(record["used"], "radians")
            m = re.search(pattern, problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            r, theta = int(m.group(1)), Fraction(m.group(2))
            self.assertTrue(0 < theta < 2 * math.pi, problem)
            _assert_typeable(self, solution)
            yield problem, solution, r, theta

    def test_sector_area_in_radians(self):
        for problem, solution, r, theta in self._samples(
                "sector_area", r"radius \$(\d+)\$ and central angle \$([\d.]+)\$ radians"):
            self.assertEqual(solution, _num(Fraction(1, 2) * r * r * theta), problem)

    def test_arc_length_in_radians(self):
        for problem, solution, r, theta in self._samples(
                "arc_length", r"radius \$(\d+)\$ and central angle \$([\d.]+)\$ radians"):
            self.assertEqual(solution, _num(r * theta), problem)


# ------------------------------ word answers are dropdowns ------------------------------

class WordAnswerDropdownTests(TestCase):
    """Word answers are served as a fixed dropdown, and the solution is one of its options."""

    CASES = [
        ("valid_triangle", "classic", ("yes", "no")),
    ]

    def test_cards_are_dropdowns(self):
        import random
        import re
        from types import SimpleNamespace

        from myapp.views.problems import _make_problem_for_topic

        for name, variant, options in self.CASES:
            random.seed(0)
            seen = set()
            for _ in range(200):
                card = _make_problem_for_topic(SimpleNamespace(id=1, generator_name=name), variant=variant)
                self.assertEqual(card["choices"], list(options), card["problem"])
                self.assertIn(card["solution"], options, card["problem"])
                self.assertIsNone(re.search(r"\b(Answer|Type) ", card["problem"]), card["problem"])
                seen.add(card["solution"])
            self.assertEqual(seen, set(options), f"{name}[{variant}]")
