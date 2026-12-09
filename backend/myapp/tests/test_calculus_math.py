"""Math-correctness tests for the Solveki-local calculus generators.

Each test parses a generated problem, recomputes the expected answer
independently (with small polynomial helpers below), and asserts the stated
solution matches. Exact answers use ``assertEqual`` on ints/Fractions; floats
use ``assertAlmostEqual`` at 3 decimal places.
"""
import math
import random
import re
from fractions import Fraction
from decimal import Decimal, ROUND_HALF_UP

from django.test import TestCase

from myapp.generators import calculus  # noqa: F401  (import registers generators)
from myapp.generators import LOCAL_GENERATORS
from myapp.generators._variants import classic


def _half_up(value, places):
    """Round halves up, as served answers do (``round`` rounds them to even)."""
    exact = Decimal(repr(float(value)))
    return float(exact.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


SAMPLES = 2000


# ------------------------- polynomial parsing helpers ---------------------

# optional sign, optional magnitude, then x^n / x / bare constant.
_TERM = re.compile(r"([+-]?)(\d*)x\^(\d+)|([+-]?)(\d*)x(?!\^)|([+-]?\d+)(?!x)")


def parse_poly(s):
    """Parse a rendered polynomial string into ``{exponent: coefficient}``."""
    poly = {}
    for m in _TERM.finditer(s):
        if m.group(3) is not None:  # x^n
            sign = -1 if m.group(1) == "-" else 1
            mag = int(m.group(2)) if m.group(2) else 1
            exp = int(m.group(3))
            poly[exp] = poly.get(exp, 0) + sign * mag
        elif m.group(0).endswith("x"):  # linear
            sign = -1 if m.group(4) == "-" else 1
            mag = int(m.group(5)) if m.group(5) else 1
            poly[1] = poly.get(1, 0) + sign * mag
        elif m.group(6):  # constant
            poly[0] = poly.get(0, 0) + int(m.group(6))
    return poly


def poly_eval(poly, x):
    return sum(coeff * (x ** exp) for exp, coeff in poly.items())


def poly_deriv(poly):
    return {exp - 1: coeff * exp for exp, coeff in poly.items() if exp >= 1}


def poly_norm(poly):
    """Drop zero coefficients for equality comparison."""
    return {e: c for e, c in poly.items() if c != 0}


def poly_integrate_definite(poly, a, b):
    return sum(
        Fraction(coeff * (b ** (exp + 1) - a ** (exp + 1)), exp + 1)
        for exp, coeff in poly.items()
    )


def parse_frac(s):
    m = re.search(r"(-?\d+)(?:/(-?\d+))?", s)
    num = int(m.group(1))
    den = int(m.group(2)) if m.group(2) else 1
    return Fraction(num, den)


def synth_div_linear(poly, c):
    """Divide ``poly`` by ``(x - c)``; return (quotient dict, remainder)."""
    deg = max(poly)
    coeffs = [poly.get(i, 0) for i in range(deg, -1, -1)]
    out = []
    carry = 0
    for coef in coeffs:
        carry = coef + carry * c
        out.append(carry)
    rem = out.pop()
    quotient = {deg - 1 - i: val for i, val in enumerate(out)}
    return quotient, rem


def solve_deriv_roots(deriv):
    """Return sorted list of (rational) roots of a linear/quadratic deriv."""
    A, B, C = deriv.get(2, 0), deriv.get(1, 0), deriv.get(0, 0)
    if A == 0:  # linear: B x + C = 0
        return [Fraction(-C, B)]
    disc = B * B - 4 * A * C
    r = math.isqrt(disc)
    root1 = Fraction(-B - r, 2 * A)
    root2 = Fraction(-B + r, 2 * A)
    return sorted({root1, root2})


def gen(name):  # convenience; pinned to each generator's original question
    return classic(LOCAL_GENERATORS.get(name))


# --------------------------------- tests ----------------------------------

class LimitRationalTests(TestCase):
    P = re.compile(r"\\lim_\{x \\to (-?\d+)\} \\frac\{([^{}]+)\}\{([^{}]+)\}")

    def test_limit_matches(self):
        random.seed(0)
        g = gen("calc_limit_rational")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            c = int(m.group(1))
            num, den = parse_poly(m.group(2)), parse_poly(m.group(3))
            if poly_eval(den, c) != 0:
                expected = Fraction(poly_eval(num, c), poly_eval(den, c))
            else:
                qn, _ = synth_div_linear(num, c)
                qd, _ = synth_div_linear(den, c)
                expected = Fraction(poly_eval(qn, c), poly_eval(qd, c))
            self.assertEqual(parse_frac(solution), expected,
                             f"{problem!r} -> {solution!r}")


class DerivativePolynomialTests(TestCase):
    P = re.compile(r"f\(x\) = ([^$]+)\$")

    def test_derivative_matches(self):
        random.seed(0)
        g = gen("calc_derivative_polynomial")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            poly = parse_poly(self.P.search(problem).group(1))
            stated = parse_poly(solution)
            self.assertEqual(poly_norm(stated), poly_norm(poly_deriv(poly)),
                             f"{problem!r} -> {solution!r}")


class ProductRuleTests(TestCase):
    P = re.compile(r"f\(x\) = \(([^)]+)\)\(([^)]+)\)\$ at \$x = (-?\d+)\$")

    def test_product_rule_matches(self):
        random.seed(0)
        g = gen("calc_product_rule")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            f1, f2 = parse_poly(m.group(1)), parse_poly(m.group(2))
            c = int(m.group(3))
            product = {}
            for e1, c1 in f1.items():
                for e2, c2 in f2.items():
                    product[e1 + e2] = product.get(e1 + e2, 0) + c1 * c2
            expected = poly_eval(poly_deriv(product), c)
            self.assertEqual(int(parse_frac(solution)), expected,
                             f"{problem!r} -> {solution!r}")


class QuotientRuleTests(TestCase):
    P = re.compile(r"\\frac\{([^{}]+)\}\{([^{}]+)\}\$ at \$x = (-?\d+)\$")

    def test_quotient_rule_matches(self):
        random.seed(0)
        g = gen("calc_quotient_rule")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            num, den = parse_poly(m.group(1)), parse_poly(m.group(2))
            c = int(m.group(3))
            top = (poly_eval(poly_deriv(num), c) * poly_eval(den, c)
                   - poly_eval(num, c) * poly_eval(poly_deriv(den), c))
            expected = Fraction(top, poly_eval(den, c) ** 2)
            self.assertEqual(parse_frac(solution), expected,
                             f"{problem!r} -> {solution!r}")


class ChainRuleTests(TestCase):
    P = re.compile(r"f\(x\) = \(([^)]+)\)\^\{(\d+)\}\$ at \$x = (-?\d+)\$")

    def test_chain_rule_matches(self):
        random.seed(0)
        g = gen("calc_chain_rule")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            inner = parse_poly(m.group(1))
            n, c = int(m.group(2)), int(m.group(3))
            a = inner.get(1, 0)
            expected = n * a * (poly_eval(inner, c) ** (n - 1))
            self.assertEqual(int(parse_frac(solution)), expected,
                             f"{problem!r} -> {solution!r}")
            # A short review answer, never a trivial 0.
            self.assertLessEqual(abs(expected), 100, problem)
            self.assertNotEqual(poly_eval(inner, c), 0, problem)


class ExpLogTrigTests(TestCase):
    C = re.compile(r"at \$x = (-?\d+)\$")
    LN = re.compile(r"(-?\d+) \\ln\(x\)")
    EXP = re.compile(r"(-?\d+) e\^\{(-?\d+) x\}")
    SIN = re.compile(r"(-?\d+) \\sin\((-?\d+) x\)")
    COS = re.compile(r"(-?\d+) \\cos\((-?\d+) x\)")
    VAL = re.compile(r"\$(-?[\d.]+)\$")

    def test_exp_log_trig_matches(self):
        random.seed(0)
        g = gen("calc_derivative_exp_log_trig")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            c = int(self.C.search(problem).group(1))
            if self.LN.search(problem):
                a = int(self.LN.search(problem).group(1))
                value = a / c
            elif self.EXP.search(problem):
                a, k = map(int, self.EXP.search(problem).groups())
                value = a * k * math.exp(k * c)
            elif self.SIN.search(problem):
                a, k = map(int, self.SIN.search(problem).groups())
                value = a * k * math.cos(k * c)
            elif self.COS.search(problem):
                a, k = map(int, self.COS.search(problem).groups())
                value = -a * k * math.sin(k * c)
            else:
                self.fail(f"could not parse: {problem!r}")
            stated = float(self.VAL.search(solution).group(1))
            self.assertAlmostEqual(stated, _half_up(value, 3), places=6,
                                   msg=f"{problem!r} -> {solution!r}")


class HigherOrderTests(TestCase):
    P = re.compile(r"the (\d)(?:st|nd|rd|th) derivative of \$f\(x\) = "
                   r"([^$]+)\$ at \$x = (-?\d+)\$")

    def test_higher_order_matches(self):
        random.seed(0)
        g = gen("calc_higher_order_derivative")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            order = int(m.group(1))
            poly = parse_poly(m.group(2))
            c = int(m.group(3))
            d = poly
            for _ in range(order):
                d = poly_deriv(d)
            expected = poly_eval(d, c) if d else 0
            self.assertEqual(int(parse_frac(solution)), expected,
                             f"{problem!r} -> {solution!r}")


class TangentLineTests(TestCase):
    P = re.compile(r"to \$f\(x\) = ([^$]+)\$ at \$x = (-?\d+)\$")
    S = re.compile(r"\$y = ([^$]+)\$")

    def test_tangent_line_matches(self):
        random.seed(0)
        g = gen("calc_tangent_line")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            poly = parse_poly(m.group(1))
            c = int(m.group(2))
            m_exp = poly_eval(poly_deriv(poly), c)
            b_exp = poly_eval(poly, c) - m_exp * c
            line = parse_poly(self.S.search(solution).group(1))
            self.assertEqual(line.get(1, 0), m_exp,
                             f"slope wrong: {problem!r} -> {solution!r}")
            self.assertEqual(line.get(0, 0), b_exp,
                             f"intercept wrong: {problem!r} -> {solution!r}")


class ExtremaTests(TestCase):
    P = re.compile(r"critical points of \$f\(x\) = ([^$]+)\$")
    S = re.compile(r"\$x = ([^$]+)\$")

    def test_extrema_matches(self):
        random.seed(0)
        g = gen("calc_extrema")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            poly = parse_poly(self.P.search(problem).group(1))
            expected = solve_deriv_roots(poly_deriv(poly))
            stated = [Fraction(x.strip())
                      for x in self.S.search(solution).group(1).split(",")]
            self.assertEqual(stated, expected,
                             f"{problem!r} -> {solution!r}")
            # each stated x is genuinely a critical point.
            for x in stated:
                self.assertEqual(poly_eval(poly_deriv(poly), x), 0,
                                 f"not a critical point: {problem!r} -> {x}")


class InflectionTests(TestCase):
    P = re.compile(r"inflection point of \$f\(x\) = ([^$]+)\$")
    S = re.compile(r"\$x = ([^$]+)\$")

    def test_inflection_matches(self):
        random.seed(0)
        g = gen("calc_inflection_point")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            poly = parse_poly(self.P.search(problem).group(1))
            a, b = poly.get(3, 0), poly.get(2, 0)
            expected = Fraction(-b, 3 * a)
            self.assertEqual(parse_frac(self.S.search(solution).group(1)),
                             expected, f"{problem!r} -> {solution!r}")


class DefiniteIntegralTests(TestCase):
    P = re.compile(r"\\int_\{(-?\d+)\}\^\{(-?\d+)\} (.+?) \\, dx\$")

    def test_definite_integral_matches(self):
        random.seed(0)
        g = gen("calc_definite_integral_poly")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            a, b = int(m.group(1)), int(m.group(2))
            poly = parse_poly(m.group(3))
            expected = poly_integrate_definite(poly, a, b)
            self.assertEqual(parse_frac(solution), expected,
                             f"{problem!r} -> {solution!r}")


class IndefiniteIntegralTests(TestCase):
    P = re.compile(r"\\int (.+?) \\, dx\$")
    S = re.compile(r"\$(.+) \+ C\$")

    def test_indefinite_integral_matches(self):
        random.seed(0)
        g = gen("calc_indefinite_integral_poly")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            integrand = parse_poly(self.P.search(problem).group(1))
            anti = parse_poly(self.S.search(solution).group(1))
            self.assertEqual(poly_norm(poly_deriv(anti)), poly_norm(integrand),
                             f"{problem!r} -> {solution!r}")


class USubIntegralTests(TestCase):
    P = re.compile(r"\\int_\{(-?\d+)\}\^\{(-?\d+)\} \(([^)]+)\)\^\{(\d+)\} \\, dx")

    def test_usub_integral_matches(self):
        random.seed(0)
        g = gen("calc_usub_integral")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            p, q = int(m.group(1)), int(m.group(2))
            inner = parse_poly(m.group(3))
            n = int(m.group(4))
            a, b = inner.get(1, 0), inner.get(0, 0)
            expected = Fraction((a * q + b) ** (n + 1) - (a * p + b) ** (n + 1),
                                a * (n + 1))
            self.assertEqual(parse_frac(solution), expected,
                             f"{problem!r} -> {solution!r}")


class AreaBetweenCurvesTests(TestCase):
    P = re.compile(r"between \$f\(x\) = ([^$]+)\$ and \$g\(x\) = ([^$]+)\$ "
                   r"over \$\[(-?\d+), (-?\d+)\]\$")

    def test_area_matches(self):
        random.seed(0)
        g = gen("calc_area_between_curves")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            f = parse_poly(m.group(1))
            gpoly = parse_poly(m.group(2))
            a, b = int(m.group(3)), int(m.group(4))
            diff = dict(f)
            for e, c in gpoly.items():
                diff[e] = diff.get(e, 0) - c
            expected = abs(poly_integrate_definite(diff, a, b))
            self.assertEqual(parse_frac(solution), expected,
                             f"{problem!r} -> {solution!r}")

    def test_curves_do_not_cross_inside_the_interval(self):
        # Area is the integral of |f - g|; it only equals |integral of (f - g)|
        # when f - g keeps one sign on [a, b]. (A cubic f - g with a root at
        # x = 0 inside the interval used to make the served area wrong.)
        random.seed(0)
        g = gen("calc_area_between_curves")
        for _ in range(SAMPLES):
            problem, _ = g()[:2]
            m = self.P.search(problem)
            f, gpoly = parse_poly(m.group(1)), parse_poly(m.group(2))
            a, b = int(m.group(3)), int(m.group(4))
            diff = dict(f)
            for e, c in gpoly.items():
                diff[e] = diff.get(e, 0) - c
            for i in range(41):
                x = a + Fraction(i * (b - a), 40)
                self.assertGreaterEqual(poly_eval(diff, x), 0, f"{problem!r} at x={x}")


class AverageValueTests(TestCase):
    P = re.compile(r"average value of \$f\(x\) = ([^$]+)\$ on "
                   r"\$\[(-?\d+), (-?\d+)\]\$")

    def test_average_value_matches(self):
        random.seed(0)
        g = gen("calc_average_value")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            poly = parse_poly(m.group(1))
            a, b = int(m.group(2)), int(m.group(3))
            expected = poly_integrate_definite(poly, a, b) / (b - a)
            self.assertEqual(parse_frac(solution), expected,
                             f"{problem!r} -> {solution!r}")


class RiemannSumTests(TestCase):
    P = re.compile(r"the (left|right) Riemann sum of \$f\(x\) = ([^$]+)\$ on "
                   r"\$\[(-?\d+), (-?\d+)\]\$ using \$(\d+)\$ rectangles")

    def test_riemann_sum_matches(self):
        random.seed(0)
        g = gen("calc_riemann_sum")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            side = m.group(1)
            poly = parse_poly(m.group(2))
            a, b, n = int(m.group(3)), int(m.group(4)), int(m.group(5))
            dx = Fraction(b - a, n)
            indices = range(n) if side == "left" else range(1, n + 1)
            expected = dx * sum(poly_eval(poly, a + i * dx) for i in indices)
            self.assertEqual(parse_frac(solution), expected,
                             f"{problem!r} -> {solution!r}")


class LimitConjugateTests(TestCase):
    PROBLEM = re.compile(r"\\lim_\{x \\to (?P<c>\d+)\} \\frac\{(?P<num>[^{}]*(?:\{[^}]*\}[^{}]*)*)\}\{(?P<den>[^{}]*(?:\{[^}]*\}[^{}]*)*)\}")
    B = re.compile(r"\\sqrt\{x\}-(?P<b>\d+)")
    INT_SOL = re.compile(r"\$(?P<n>-?\d+)\$")
    FRAC_SOL = re.compile(r"\$(?P<n>-?\d+)/(?P<d>-?\d+)\$")

    def test_limit_matches(self):
        random.seed(0)
        gen = classic(LOCAL_GENERATORS["calc_limit_conjugate"])
        for _ in range(SAMPLES):
            problem, solution = gen()[:2]
            m = self.PROBLEM.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            c = int(m.group("c"))
            num, den = m.group("num"), m.group("den")
            bm = self.B.search(num) or self.B.search(den)
            self.assertIsNotNone(bm, f"no sqrt term: {problem!r}")
            b = int(bm.group("b"))
            self.assertEqual(c, b * b, f"point should be b^2: {problem!r}")
            fr = self.FRAC_SOL.search(solution)
            if fr:
                stated = Fraction(int(fr.group("n")), int(fr.group("d")))
            else:
                stated = Fraction(int(self.INT_SOL.search(solution).group("n")))
            if self.B.search(num):  # (sqrt(x)-b)/(x-b^2) -> 1/(2b)
                expected = Fraction(1, 2 * b)
            else:                    # (x-b^2)/(sqrt(x)-b) -> 2b
                expected = Fraction(2 * b)
            self.assertEqual(stated, expected, f"{problem!r} -> {solution!r}")


class ImplicitDifferentiationTests(TestCase):
    REL = re.compile(r"relation \$([^$]+) = (-?\d+)\$")
    PT = re.compile(r"point \$\((-?\d+), (-?\d+)\)\$")
    XX = re.compile(r"([+-]?)\s*(\d*)x\^2")
    XY = re.compile(r"([+-]?)\s*(\d*)xy")
    YY = re.compile(r"([+-]?)\s*(\d*)y\^2")

    @staticmethod
    def _coef(m):
        if m is None:
            return 0
        sign = -1 if m.group(1) == "-" else 1
        mag = int(m.group(2)) if m.group(2) else 1
        return sign * mag

    def test_implicit_matches(self):
        random.seed(0)
        g = gen("calc_implicit_differentiation")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            rel = self.REL.search(problem)
            self.assertIsNotNone(rel, f"could not parse: {problem!r}")
            lhs = rel.group(1)
            A = self._coef(self.XX.search(lhs))
            B = self._coef(self.XY.search(lhs))
            C = self._coef(self.YY.search(lhs))
            pt = self.PT.search(problem)
            x0, y0 = int(pt.group(1)), int(pt.group(2))
            expected = Fraction(-(2 * A * x0 + B * y0), B * x0 + 2 * C * y0)
            self.assertEqual(parse_frac(solution), expected,
                             f"{problem!r} -> {solution!r}")


class ParticleMotionTests(TestCase):
    S = re.compile(r"s\(t\) = ([^$]+)\$")
    ASK = re.compile(r"Find its (velocity|acceleration) at \$t = (-?\d+)\$")
    REST = re.compile(r"velocity is zero")

    def test_particle_motion_matches(self):
        random.seed(0)
        g = gen("calc_particle_motion")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            poly = parse_poly(self.S.search(problem).group(1).replace("t", "x"))
            if self.REST.search(problem):
                A, B = poly.get(2, 0), poly.get(1, 0)
                expected = Fraction(-B, 2 * A)
                self.assertEqual(parse_frac(solution), expected,
                                 f"{problem!r} -> {solution!r}")
            else:
                m = self.ASK.search(problem)
                self.assertIsNotNone(m, f"could not parse: {problem!r}")
                t = int(m.group(2))
                d = poly_deriv(poly)
                if m.group(1) == "acceleration":
                    d = poly_deriv(d)
                expected = poly_eval(d, t)
                self.assertEqual(int(parse_frac(solution)), expected,
                                 f"{problem!r} -> {solution!r}")


class VolumeRevolutionTests(TestCase):
    UNDER = re.compile(r"under \$y = ([^$]+)\$")
    BETWEEN = re.compile(r"between \$y = ([^$]+)\$ and \$y = ([^$]+)\$")
    BOUNDS = re.compile(r"from \$x = (-?\d+)\$ to \$x = (-?\d+)\$")

    @staticmethod
    def _sq_integral(poly, a, b):
        sq = {}
        for e1, c1 in poly.items():
            for e2, c2 in poly.items():
                sq[e1 + e2] = sq.get(e1 + e2, 0) + c1 * c2
        return poly_integrate_definite(sq, a, b)

    def test_volume_matches(self):
        random.seed(0)
        g = gen("calc_volume_revolution")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            bm = self.BOUNDS.search(problem)
            a, b = int(bm.group(1)), int(bm.group(2))
            btw = self.BETWEEN.search(problem)
            if btw:
                R = parse_poly(btw.group(1))
                r = parse_poly(btw.group(2))
                expected = self._sq_integral(R, a, b) - self._sq_integral(r, a, b)
            else:
                f = parse_poly(self.UNDER.search(problem).group(1))
                expected = self._sq_integral(f, a, b)
            self.assertEqual(parse_frac(solution), expected,
                             f"{problem!r} -> {solution!r}")


class LHopitalTests(TestCase):
    FRAC = re.compile(
        r"\\frac\{((?:[^{}]|\{[^{}]*\})*)\}\{((?:[^{}]|\{[^{}]*\})*)\}")

    @staticmethod
    def _coef(inner):
        inner = inner.strip()
        if inner == "x":
            return 1
        if inner == "-x":
            return -1
        return int(inner.replace("x", "").strip())

    def test_lhopital_matches(self):
        random.seed(0)
        g = gen("calc_lhopital")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.FRAC.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            num, den = m.group(1), m.group(2)
            if "x^2" in den:  # (1 - cos(a x)) / (c x^2) -> a^2 / (2c)
                a = self._coef(re.search(r"\\cos\(([^)]+)\)", num).group(1))
                c = self._coef(den.replace("^2", ""))
                expected = Fraction(a * a, 2 * c)
            else:
                b = self._coef(den)
                if "\\sin" in num:
                    a = self._coef(re.search(r"\\sin\(([^)]+)\)", num).group(1))
                elif "\\tan" in num:
                    a = self._coef(re.search(r"\\tan\(([^)]+)\)", num).group(1))
                else:  # e^{a x} - 1
                    a = self._coef(re.search(r"e\^\{([^}]+)\}", num).group(1))
                expected = Fraction(a, b)
            self.assertEqual(parse_frac(solution), expected,
                             f"{problem!r} -> {solution!r}")


class LimitDefinitionDerivativeTests(TestCase):
    P = re.compile(r"find \$f'\((-?\d+)\)\$ for \$f\(x\) = ([^$]+)\$")

    def test_limit_definition_matches(self):
        random.seed(0)
        g = gen("calc_limit_definition_derivative")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            p = int(m.group(1))
            poly = parse_poly(m.group(2))
            expected = poly_eval(poly_deriv(poly), p)
            self.assertEqual(int(parse_frac(solution)), expected,
                             f"{problem!r} -> {solution!r}")


class IntegrationByPartsTests(TestCase):
    P = re.compile(r"\\int_\{(-?\d+)\}\^\{(-?\d+)\} (.+?) \\, dx\$")

    @staticmethod
    def _simpson(f, a, b, n=2000):
        h = (b - a) / n
        total = f(a) + f(b)
        for i in range(1, n):
            total += (4 if i % 2 else 2) * f(a + i * h)
        return total * h / 3

    def test_by_parts_matches(self):
        random.seed(0)
        g = gen("calc_integration_by_parts")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            a, b = int(m.group(1)), int(m.group(2))
            integrand = m.group(3)
            if "\\ln" in integrand:
                f = lambda x: x * math.log(x)
            elif "\\sin" in integrand:
                f = lambda x: x * math.sin(x)
            elif "\\cos" in integrand:
                f = lambda x: x * math.cos(x)
            else:  # x e^{x}
                f = lambda x: x * math.exp(x)
            expected = self._simpson(f, a, b)
            stated = float(re.search(r"\$(-?[\d.]+)\$", solution).group(1))
            self.assertAlmostEqual(stated, expected, places=2,
                                   msg=f"{problem!r} -> {solution!r}")


# -------------------- calculus (chunk 2) correctness ----------------------

class RelatedRatesTests(TestCase):
    CIRCLE = re.compile(
        r"circle's radius grows at \$(\d+)\$ units per second.*radius is \$(\d+)\$")
    SPHERE = re.compile(
        r"sphere's radius grows at \$(\d+)\$ units per second.*radius is \$(\d+)\$")
    LADDER = re.compile(
        r"\$(\d+)\$ ft ladder.*at \$(\d+)\$ ft/s.*base is \$(\d+)\$ ft")

    def test_related_rates_matches(self):
        random.seed(0)
        g = gen("calc_related_rates")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            cm, sm, lm = (self.CIRCLE.search(problem),
                          self.SPHERE.search(problem),
                          self.LADDER.search(problem))
            if cm:
                dr, r = int(cm.group(1)), int(cm.group(2))
                expected = Fraction(2 * r * dr)
            elif sm:
                dr, r = int(sm.group(1)), int(sm.group(2))
                expected = Fraction(4 * r * r * dr)
            elif lm:
                c, v, a = int(lm.group(1)), int(lm.group(2)), int(lm.group(3))
                b = math.isqrt(c * c - a * a)
                self.assertEqual(a * a + b * b, c * c,
                                 f"not pythagorean: {problem!r}")
                expected = Fraction(-a * v, b)
            else:
                self.fail(f"could not parse: {problem!r}")
            self.assertEqual(parse_frac(solution), expected,
                             f"{problem!r} -> {solution!r}")


class MvtFindCTests(TestCase):
    P = re.compile(r"f\(x\) = ([^$]+)\$ on the interval "
                   r"\$\[(-?\d+), (-?\d+)\]\$")
    VAL = re.compile(r"\$(-?[\d.]+)\$")

    def test_mvt_matches(self):
        random.seed(0)
        g = gen("calc_mvt_find_c")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            poly = parse_poly(m.group(1))
            a, b = int(m.group(2)), int(m.group(3))
            slope = Fraction(poly_eval(poly, b) - poly_eval(poly, a), b - a)
            if 3 in poly:                       # f(x) = x^3 -> 3c^2 = slope
                c = math.sqrt(float(slope) / 3)
            else:                               # 2A c + B = slope
                A, B = poly.get(2, 0), poly.get(1, 0)
                c = float(Fraction(slope - B, 2 * A))
            stated = float(self.VAL.search(solution).group(1))
            self.assertAlmostEqual(stated, _half_up(c, 3), places=6,
                                   msg=f"{problem!r} -> {solution!r}")


class TrapezoidalRuleTests(TestCase):
    P = re.compile(r"n = (\d+)\$ subintervals.*?"
                   r"\\int_\{(-?\d+)\}\^\{(-?\d+)\} (.+?) \\, dx\$")
    VAL = re.compile(r"\$(-?[\d.]+)\$")

    def test_trapezoidal_matches(self):
        random.seed(0)
        g = gen("calc_trapezoidal_rule")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            n = int(m.group(1))
            a, b = int(m.group(2)), int(m.group(3))
            poly = parse_poly(m.group(4))
            dx = (b - a) / n
            total = 0.0
            for i in range(n + 1):
                x = a + i * dx
                w = 1 if (i == 0 or i == n) else 2
                total += w * poly_eval(poly, x)
            expected = dx / 2 * total
            stated = float(self.VAL.search(solution).group(1))
            self.assertAlmostEqual(stated, _half_up(expected, 3), places=6,
                                   msg=f"{problem!r} -> {solution!r}")


class SeparableOdeTests(TestCase):
    P = re.compile(r"dy/dx = (-?\d+)( x)? y\$ with \$y\((-?\d+)\) = (\d+)\$, "
                   r"then find \$y\((-?\d+)\)\$")
    VAL = re.compile(r"\$(-?[\d.]+)\$")

    def test_separable_matches(self):
        random.seed(0)
        g = gen("calc_separable_ode")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            k = int(m.group(1))
            has_x = m.group(2) is not None
            x0, y0, x1 = int(m.group(3)), int(m.group(4)), int(m.group(5))
            if has_x:
                expected = y0 * math.exp(k * (x1 * x1 - x0 * x0) / 2)
            else:
                expected = y0 * math.exp(k * (x1 - x0))
            stated = float(self.VAL.search(solution).group(1))
            self.assertAlmostEqual(stated, _half_up(expected, 3), places=6,
                                   msg=f"{problem!r} -> {solution!r}")


class ConcavityIntervalTests(TestCase):
    P = re.compile(r"f\(x\) = ([^$]+)\$ concave up")

    def test_concavity_matches(self):
        random.seed(0)
        g = gen("calc_concavity_interval")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            poly = parse_poly(self.P.search(problem).group(1))
            A, B = poly.get(3, 0), poly.get(2, 0)
            x_inf = Fraction(-B, 3 * A)
            interval = solution.strip("$")
            if A > 0:
                self.assertTrue(interval.endswith(", inf)"),
                                f"{problem!r} -> {solution!r}")
                endpoint = interval[1:].split(",")[0]
            else:
                self.assertTrue(interval.startswith("(-inf, "),
                                f"{problem!r} -> {solution!r}")
                endpoint = interval[:-1].split(", ")[1]
            self.assertEqual(Fraction(endpoint), x_inf,
                             f"{problem!r} -> {solution!r}")


class TaylorCoefficientTests(TestCase):
    P = re.compile(r"coefficient of \$x\^\{(\d+)\}\$ in the Maclaurin series "
                   r"of \$f\(x\) = (.+?)\$\.")

    def test_taylor_matches(self):
        random.seed(0)
        g = gen("calc_taylor_coefficient")
        for _ in range(SAMPLES):
            problem, solution = g()[:2]
            m = self.P.search(problem)
            self.assertIsNotNone(m, f"could not parse: {problem!r}")
            k = int(m.group(1))
            func = m.group(2)
            if func == "e^x":
                expected = Fraction(1, math.factorial(k))
            elif "\\sin" in func:
                expected = (Fraction(0) if k % 2 == 0
                            else Fraction((-1) ** ((k - 1) // 2),
                                          math.factorial(k)))
            elif "\\cos" in func:
                expected = (Fraction(0) if k % 2 == 1
                            else Fraction((-1) ** (k // 2), math.factorial(k)))
            elif "\\ln" in func:
                expected = Fraction((-1) ** (k + 1), k)
            else:                               # 1/(1-x)
                expected = Fraction(1)
            self.assertEqual(parse_frac(solution), expected,
                             f"{problem!r} -> {solution!r}")
