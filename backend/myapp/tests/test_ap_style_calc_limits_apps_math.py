"""Math-correctness tests for the AP-style limits, derivatives and applications variants
(ap_style_calc_limits_apps.py).

Each test forces one variant, parses the problem text, recomputes the answer
independently (numerical limits and derivatives, brute force, root finding),
and checks the served solution, over 2000 seeded samples.
"""
import math
import random
import re
from fractions import Fraction
from types import SimpleNamespace

from django.test import SimpleTestCase

from myapp.generators import LOCAL_GENERATORS
from myapp.generators import ap_style_calc_limits_apps  # noqa: F401 - attaches the variants

SAMPLES = 2000
TOL = 0.0005 + 1e-9
INT = r"(-?\d+)"
NUM = r"(-?\d+(?:\.\d+)?)"


# ------------------------------------ parsing helpers ------------------------------------

def _group(s, i):
    """The contents of the brace group starting at s[i] == '{', and the index after it."""
    assert s[i] == "{", (s, i)
    depth = 0
    for j in range(i, len(s)):
        depth += {"{": 1, "}": -1}.get(s[j], 0)
        if depth == 0:
            return s[i + 1:j], j + 1
    raise ValueError(s)


def _convert(s):
    out, i = "", 0
    while i < len(s):
        if s.startswith(r"\frac", i):
            a, j = _group(s, i + 5)
            b, j = _group(s, j)
            out += f"(({_convert(a)})/({_convert(b)}))"
            i = j
        elif s.startswith(r"\sqrt[3]", i):
            a, i = _group(s, i + 8)
            out += f"CBRT({_convert(a)})"
        elif s.startswith(r"\sqrt", i):
            a, i = _group(s, i + 5)
            out += f"SQRT({_convert(a)})"
        elif s.startswith(r"\ln", i):
            j = i + 3
            if s[j] == "(":
                out += "LOG"
                i = j
            else:
                out += f"LOG({s[j]})"
                i = j + 1
        elif s.startswith((r"\sin", r"\cos", r"\tan"), i):
            out += s[i + 1:i + 4].upper()
            i += 4
        elif s.startswith("e^", i):
            a, i = _group(s, i + 2)
            out += f"EXP({_convert(a)})"
        elif s[i] == "^":
            a, i = _group(s, i + 1)
            out += f"**({_convert(a)})"
        elif s[i] == "\\":
            raise ValueError(f"unknown command in {s!r}")
        else:
            out += s[i]
            i += 1
    return out


def py(tex):
    """A restricted LaTeX expression as Python source over x, y, t and SIN/LOG/... names."""
    s = tex.replace(r"\left", "").replace(r"\right", "").replace(" ", "")
    s = _convert(s)
    while "|" in s:
        s = re.sub(r"\|([^|]*)\|", r"ABS(\1)", s, count=1)
    s = re.sub(r"(?<=[0-9xyt)])(?=[(xytA-Z])", "*", s)
    return s


NAMES = {"SIN": math.sin, "COS": math.cos, "TAN": math.tan, "LOG": math.log, "EXP": math.exp,
         "SQRT": math.sqrt, "ABS": abs, "CBRT": lambda v: math.copysign(abs(v) ** (1 / 3), v)}


def fn(tex, *args):
    """``tex`` as a Python function of the named variables."""
    code = compile(py(tex), "<tex>", "eval")
    return lambda *vals: eval(code, {"__builtins__": {}}, {**NAMES, **dict(zip(args, vals))})  # noqa: S307


def grid(problem):
    """The rows of the problem's LaTeX table: [(label, [cells])]."""
    body = re.search(r"\\begin\{array\}\{c\|c+\}(.*?)\\end\{array\}", problem).group(1)
    rows = []
    for row in body.split(r"\\ \hline"):
        cells = [c.strip() for c in row.split("&")]
        rows.append((cells[0], cells[1:]))
    return rows


def deriv(f, x, h=1e-5):
    return (f(x + h) - f(x - h)) / (2 * h)


def extreme(f, lo, hi, biggest, n=400):
    """Brute-force max (or min) of a unimodal-near-its-optimum f on [lo, hi]: a grid, then ternary search."""
    sign = 1 if biggest else -1
    xs = [lo + (hi - lo) * i / n for i in range(n + 1)]
    i = max(range(n + 1), key=lambda k: sign * f(xs[k]))
    a, b = xs[max(i - 1, 0)], xs[min(i + 1, n)]
    for _ in range(100):
        m1, m2 = a + (b - a) / 3, b - (b - a) / 3
        a, b = (m1, b) if sign * f(m1) < sign * f(m2) else (a, m2)
    return max(f(xs[i]), f((a + b) / 2), key=lambda v: sign * v)


def frac(text):
    return Fraction(text.replace(" ", ""))


class _Base(SimpleTestCase):
    name = variant = None

    def samples(self):
        random.seed(0)
        gen = LOCAL_GENERATORS[self.name]
        for _ in range(SAMPLES):
            problem, solution, _steps = gen(variant=self.variant)[:3]
            yield problem, solution.replace("$", "").strip()

    def search(self, pattern, problem):
        m = re.search(pattern, problem)
        self.assertIsNotNone(m, problem)
        return m

    def close(self, solution, value, problem, tol=TOL):
        self.assertAlmostEqual(float(Fraction(solution)), float(value), delta=tol, msg=problem)


# ------------------------------------ limits and continuity ------------------------------------

class LimitOfCombination(_Base):
    name, variant = "calc_limit_from_table", "ap_limit_of_combination"

    def test(self):
        for problem, solution in self.samples():
            a = int(self.search(r"near \$x = " + INT, problem)[1])
            expr = self.search(r"\\lim_\{x \\to -?\d+\} \\left\((.*?)\\right\)\$", problem)[1]
            (_, xs), (_, ys) = grid(problem)
            near = [float(y) for x, y in zip(xs, ys) if abs(abs(float(x) - a) - 0.001) < 1e-9]
            self.assertEqual(len(near), 2, problem)
            L = round(sum(near) / 2)
            self.assertTrue(all(abs(v - L) < 0.05 for v in near), problem)
            want = eval(py(expr.replace("f(x)", f"({L})")), {"__builtins__": {}}, NAMES)  # noqa: S307
            self.assertEqual(int(solution), want, problem)


class AbsoluteValueQuotient(_Base):
    name, variant = "calc_piecewise_limit", "ap_absolute_value_quotient"

    def test(self):
        for problem, solution in self.samples():
            body = self.search(r"f\(x\) = (.*?)\$ for", problem)[1]
            a, side = self.search(r"\\lim_\{x \\to (-?\d+)\^\{([-+])\}\}", problem).groups()
            f = fn(body, "x")
            x = int(a) + (1e-7 if side == "+" else -1e-7)
            self.assertAlmostEqual(int(solution), f(x), delta=1e-4, msg=problem)


class ComplexFractionContinuity(_Base):
    name, variant = "calc_limit_complex_fraction", "ap_value_for_continuity"

    def test(self):
        for problem, solution in self.samples():
            body = self.search(r"f\(x\) = (.*?)\$ for \$x \\ne (-?\d+)\$", problem)
            f, a = fn(body[1], "x"), int(body[2])
            value = (f(a + 1e-6) + f(a - 1e-6)) / 2
            self.close(solution, value, problem, 1e-6)


class SineOverTangent(_Base):
    name, variant = "calc_squeeze_theorem", "ap_sine_over_tangent"

    def test(self):
        for problem, solution in self.samples():
            expr = self.search(r"\\lim_\{x \\to 0\} (.*?)\$", problem)[1]
            f = fn(expr, "x")
            self.close(solution, f(1e-6), problem, 1e-6)


def _lim_value(text):
    return {r"\infty": math.inf, r"-\infty": -math.inf}.get(text, None) if "infty" in text else int(text)


class ClassifyFromFacts(_Base):
    name, variant = "calc_classify_discontinuity", "ap_from_limit_facts"

    def test(self):
        for problem, solution in self.samples():
            left = _lim_value(self.search(r"\^\{-\}\} f\(x\) = (.*?)\$", problem)[1])
            right = _lim_value(self.search(r"\^\{\+\}\} f\(x\) = (.*?)\$", problem)[1])
            value = re.search(r"\$f\(-?\d+\) = (-?\d+)\$", problem)
            value = int(value[1]) if value else None
            if math.isinf(left) or math.isinf(right):
                want = "infinite"
            elif left != right:
                want = "jump"
            else:
                self.assertNotEqual(value, left, problem)  # it must be a discontinuity
                want = "removable"
            self.assertEqual(solution, want, problem)


class ContinuityCount(_Base):
    name, variant = "calc_continuity", "ap_count_from_table"

    def test(self):
        for problem, solution in self.samples():
            rows = dict(grid(problem))
            lefts = rows[r"\lim_{x \to c^{-}} f(x)"]
            rights = rows[r"\lim_{x \to c^{+}} f(x)"]
            values = rows["f(c)"]
            bad = sum(not (l == r == v) for l, r, v in zip(lefts, rights, values))
            self.assertEqual(int(solution), bad, problem)


class ExponentialLogPieces(_Base):
    name, variant = "calc_remove_discontinuity", "ap_exponential_log_pieces"

    def test(self):
        for problem, solution in self.samples():
            m = self.search(r"\\begin\{cases\} (.*?) & x < (-?\d+) \\\\ (.*?) & x \\ge", problem)
            left, a, right = m[1], int(m[2]), m[3]
            g = fn(left.replace("k", "(K)"), "x", "K")
            h = fn(right, "x")
            x = a - 1e-9
            # The left piece is linear in k: solve left(a; k) = right(a).
            k = (h(a) - g(x, 0)) / (g(x, 1) - g(x, 0))
            self.assertAlmostEqual(int(solution), k, delta=1e-6, msg=problem)


class InfiniteAbstract(_Base):
    name, variant = "calc_infinite_limit", "ap_abstract_quotient"

    def test(self):
        for problem, solution in self.samples():
            a, fa = map(int, self.search(r"\$f\((-?\d+)\) = (-?\d+)\$", problem).groups())
            side, top, den = self.search(r"\^\{([-+])\}\} \\frac\{(.*?)\}\{(.*?)\}\$", problem).groups()
            # Any continuous f with this f(a) will do.
            q = fn(rf"\frac{{{top.replace('f(x)', '(F)')}}}{{{den}}}", "x", "F")
            for h in (1e-4, 1e-6):
                x = a + (h if side == "+" else -h)
                value = q(x, fa + 2 * (x - a))
                self.assertGreater(abs(value), 1e3, problem)
            self.assertEqual(solution, "inf" if value > 0 else "-inf", problem)


class ConjugateAtInfinity(_Base):
    name, variant = "calc_limit_at_infinity", "ap_conjugate_difference"

    def test(self):
        for problem, solution in self.samples():
            expr = self.search(r"\\lim_\{x \\to \\infty\} \\left\((.*?)\\right\)\$", problem)[1]
            f = fn(expr, "x")
            self.close(solution, f(1e5), problem, 1e-3)


class IvtTwoFunctions(_Base):
    name, variant = "calc_ivt", "ap_two_functions_equal"

    def test(self):
        for problem, solution in self.samples():
            rows = dict(grid(problem))
            xs, fs, gs = (list(map(int, rows[k])) for k in ("x", "f(x)", "g(x)"))
            hs = [f - g for f, g in zip(fs, gs)]
            self.assertNotIn(0, hs, problem)
            changes = [(xs[i], xs[i + 1]) for i in range(len(xs) - 1) if hs[i] * hs[i + 1] < 0]
            self.assertEqual(len(changes), 1, problem)
            self.assertEqual(solution, f"({changes[0][0]}, {changes[0][1]})", problem)


# ------------------------------------------ derivatives ------------------------------------------

class InstantaneousVsAverage(_Base):
    name, variant = "calc_average_rate_of_change", "ap_instantaneous_vs_average"

    def test(self):
        for problem, solution in self.samples():
            body = self.search(r"\$[A-Z]\(t\) = (.*?)\$", problem)[1]
            T = int(self.search(r"For \$0 \\le t \\le (\d+)\$", problem)[1])
            t0 = int(self.search(r"at \$t = (\d+)\$", problem)[1])
            W = fn(body, "t")
            self.assertTrue(all(W(t) > 0 for t in range(T + 1)), problem)
            want = deriv(W, t0) - (W(T) - W(0)) / T
            self.close(solution, want, problem, 1e-5)


class SecondDerivativeFromRates(_Base):
    name, variant = "calc_estimate_derivative_table", "ap_second_derivative_from_rates"

    def test(self):
        for problem, solution in self.samples():
            (_, ts), (_, rs) = grid(problem)
            ts, rs = list(map(int, ts)), list(map(int, rs))
            t_star = int(self.search(r"just after \$t = (\d+)\$", problem)[1])
            i = next(i for i in range(len(ts) - 1) if ts[i] < t_star < ts[i + 1])
            self.assertEqual(frac(solution), Fraction(rs[i + 1] - rs[i], ts[i + 1] - ts[i]), problem)


class DifferentiabilityFromFacts(_Base):
    name, variant = "calc_differentiability", "ap_from_one_sided_facts"

    def test(self):
        for problem, solution in self.samples():
            vals = [int(v) for v in re.findall(r"= (-?\d+)\$", problem)]
            left, right, value, d1, d2 = vals[:5]
            if not left == right == value:
                want = "not continuous"
            elif d1 == d2:
                want = "differentiable"
            else:
                want = "continuous but not differentiable"
            self.assertEqual(solution, want, problem)


class TwoRadicalTerms(_Base):
    name, variant = "calc_power_rule_rational_exponent", "ap_two_radical_terms"

    def test(self):
        for problem, solution in self.samples():
            body, x0 = self.search(r"f\(x\) = (.*?)\$, what is \$f'\((\d+)\)", problem).groups()
            f = fn(body, "x")
            x0 = int(x0)
            want = deriv(f, x0, 1e-4 * x0)
            self.assertLessEqual(frac(solution).denominator, 12, problem)
            self.close(solution, want, problem, 1e-5 * max(1, abs(want)))


class NormalInterceptFromTable(_Base):
    name, variant = "calc_normal_line", "ap_normal_intercept_from_table"

    def test(self):
        for problem, solution in self.samples():
            a = int(self.search(r"at \$x = (-?\d+)\$\?", problem)[1])
            rows = dict(grid(problem))
            i = rows["x"].index(str(a))
            fa, m = int(rows["f(x)"][i]), int(rows["f'(x)"][i])
            slope = -1 / m
            # y = fa + slope (x - a) crosses y = 0 at:
            self.close(solution, a - fa / slope, problem, 1e-9)


class RadicalOrReciprocalPiece(_Base):
    name, variant = "calc_piecewise_differentiable", "ap_radical_or_reciprocal_piece"

    def test(self):
        for problem, solution in self.samples():
            m = self.search(r"ax\^\{2\} \+ b & x \\le (\d+) \\\\ (.*?) & x > \d+", problem)
            c, g = int(m[1]), fn(m[2], "x")
            ask = self.search(r"the value of \$([ab])\$", problem)[1]
            # a c^2 + b = g(c) and 2 a c = g'(c).
            a = deriv(g, c, 1e-6) / (2 * c)
            b = g(c) - a * c * c
            self.close(solution, a if ask == "a" else b, problem, 1e-6)


class InverseTranscendental(_Base):
    name, variant = "calc_inverse_function_derivative", "ap_transcendental_by_inspection"

    def test(self):
        for problem, solution in self.samples():
            body = self.search(r"Let \$f\(x\) = (.*?)\$", problem)[1]
            y0 = int(self.search(r"g'\((-?\d+)\)", problem)[1])
            f = fn(body, "x")
            lo, hi = (1e-9, 50.0) if "ln" in body else (-50.0, 50.0)
            for _ in range(200):  # bisection: f is increasing
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if f(mid) < y0 else (lo, mid)
            self.close(solution, 1 / deriv(f, lo, 1e-6), problem, 1e-6)


class ArctanOfTableFunction(_Base):
    name, variant = "calc_inverse_trig_derivative", "ap_arctan_of_table_function"

    def test(self):
        for problem, solution in self.samples():
            a = int(self.search(r"h'\((-?\d+)\)", problem)[1])
            rows = dict(grid(problem))
            i = rows["x"].index(str(a))
            g, gp = int(rows["g(x)"][i]), int(rows["g'(x)"][i])
            # Near a, g is its tangent line; differentiate arctan of it numerically.
            h = lambda x: math.atan(g + gp * (x - a))  # noqa: E731
            self.close(solution, deriv(h, a, 1e-6), problem, 1e-6)


# ------------------------------------ applications ------------------------------------

class RateOfARate(_Base):
    name, variant = "calc_derivative_in_context", "ap_rate_of_a_rate"

    def test(self):
        for problem, solution in self.samples():
            body = self.search(r"R\(t\) = (.*?)\$", problem)[1]
            t0 = int(self.search(r"Find \$R'\((\d+)\)", problem)[1])
            R = fn(body, "t")
            self.close(solution, deriv(R, t0), problem)


class LinearApproxFromDE(_Base):
    name, variant = "calc_linear_approximation", "ap_from_differential_equation"

    def test(self):
        for problem, solution in self.samples():
            rhs = self.search(r"\\frac\{dy\}\{dx\} = (.*?)\$", problem)[1]
            x0, y0 = map(int, self.search(r"\$f\((-?\d+)\) = (-?\d+)\$", problem).groups())
            x1 = float(self.search(r"approximate \$f\(" + NUM + r"\)\$", problem)[1])
            F = fn(rhs, "x", "y")
            self.close(solution, y0 + F(x0, y0) * (x1 - x0), problem, 1e-9)


class IncreasingFromTable(_Base):
    name, variant = "calc_increasing_decreasing", "ap_from_derivative_table"

    def test(self):
        for problem, solution in self.samples():
            L, R = map(int, self.search(r"interval \$\[(-?\d+), (-?\d+)\]\$", problem).groups())
            zeros = [int(z) for z in re.findall(r"\$x = (-?\d+)\$", problem)]
            want = 1 if "is $f$ increasing" in problem else -1
            self.assertIn(want, (1, -1))
            rows = dict(grid(problem))
            tests, vals = list(map(int, rows["x"])), list(map(int, rows["f'(x)"]))
            bounds = [L] + zeros + [R]
            pieces = []
            for lo, hi in zip(bounds, bounds[1:]):
                inside = [v for t, v in zip(tests, vals) if lo < t < hi]
                self.assertEqual(len(inside), 1, problem)
                if inside[0] * want > 0:
                    pieces.append(f"({lo}, {hi})")
            self.assertEqual(solution, " U ".join(pieces), problem)


class FirstTestGraphWords(_Base):
    name, variant = "calc_first_derivative_test", "ap_graph_of_derivative"

    def test(self):
        for problem, solution in self.samples():
            c1, c2 = map(int, self.search(r"crosses the \$x\$-axis at \$x = (-?\d+)\$ and \$x = (-?\d+)\$", problem).groups())
            touch = int(self.search(r"without crossing it at \$x = (-?\d+)\$", problem)[1])
            rel, z0 = self.search(r"\$f'\(x\) ([<>]) 0\$ for \$x < (-?\d+)\$", problem).groups()
            kind = self.search(r"relative (maximum|minimum)\?", problem)[1]
            zeros = sorted([c1, c2, touch])
            self.assertEqual(int(z0), zeros[0], problem)

            # A model f' with exactly these zeros, signed to match the stated sign left of them all.
            def fp(x):
                return (x - c1) * (x - c2) * (x - touch) ** 2
            lead = (1 if rel == ">" else -1) * (1 if fp(zeros[0] - 1) > 0 else -1)
            want = []
            for z in zeros:
                left, right = lead * fp(z - 0.01), lead * fp(z + 0.01)
                if (kind == "maximum" and left > 0 > right) or (kind == "minimum" and left < 0 < right):
                    want.append(z)
            self.assertEqual(solution, ", ".join(map(str, want)), problem)


class SecondTestTable(_Base):
    name, variant = "calc_second_derivative_test", "ap_from_table"

    def test(self):
        for problem, solution in self.samples():
            c = self.search(r"about \$f\$ at \$x = (-?\d+)\$", problem)[1]
            rows = dict(grid(problem))
            i = rows["x"].index(c)
            self.assertEqual(rows["f'(x)"][i], "0", problem)
            d2 = int(rows["f''(x)"][i])
            want = "relative minimum" if d2 > 0 else "relative maximum" if d2 < 0 else "inconclusive"
            self.assertEqual(solution, want, problem)


class AbsoluteExtremaLog(_Base):
    name, variant = "calc_absolute_extrema", "ap_logarithmic_on_interval"

    def test(self):
        for problem, solution in self.samples():
            kind, body, L, R = self.search(r"absolute (minimum|maximum) value of \$f\(x\) = (.*?)\$ on the closed "
                                           r"interval \$\[(\d+), (\d+)\]\$", problem).groups()
            f = fn(body, "x")
            L, R = int(L), int(R)
            want = extreme(f, L, R, kind == "maximum")
            self.close(solution, want, problem, TOL + 1e-6)


class RectangleUnderParabola(_Base):
    name, variant = "calc_optimization", "ap_rectangle_under_parabola"

    def test(self):
        for problem, solution in self.samples():
            body = self.search(r"\$y = (.*?)\$", problem)[1]
            g = fn(body, "x")
            width = 2 if "base on the $x$-axis" in problem else 1
            right = next(x / 100 for x in range(1, 2000) if g(x / 100) <= 0)
            best = extreme(lambda x: width * x * g(x), 0, right, True)
            self.close(solution, best, problem, 1e-3)


def _curve(case, problem):
    """(F, K, dy/dx) of an "It can be shown that dy/dx = ..." curve: F(x, y) = K and the stated derivative."""
    lhs, K = case.search(r"defined by the equation \$(.*?) = (-?\d+)\$", problem).groups()
    stated = case.search(r"\\frac\{dy\}\{dx\} = (.*?)\$", problem)[1]
    F, dydx = fn(lhs, "x", "y"), fn(stated, "x", "y")
    # The stated derivative must be -F_x / F_y (checked at a few points off the singular set).
    for x, y in ((0.37, 1.21), (-1.13, 0.58), (2.07, -0.91)):
        Fx = deriv(lambda u: F(u, y), x, 1e-5)
        Fy = deriv(lambda v: F(x, v), y, 1e-5)
        if abs(Fy) > 1e-3:
            case.assertAlmostEqual(dydx(x, y), -Fx / Fy, delta=1e-5 * max(1, abs(Fx / Fy)), msg=problem)
    return F, int(K), dydx


class TangentLineCheck(_Base):
    name, variant = "calc_implicit_curve_behavior", "ap_tangent_line_check"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            F, K, _ = _curve(self, problem)
            if "horizontal line" in problem:
                k = int(self.search(r"horizontal line \$y = (-?\d+)\$", problem)[1])
                # F(x, k) - K is a quadratic in x: recover its coefficients and solve.
                g = lambda x: F(x, k) - K  # noqa: E731
                c0 = g(0)
                a2 = (g(1) + g(-1)) / 2 - c0
                a1 = (g(1) - g(-1)) / 2
                self.assertNotEqual(a2, 0, problem)
                disc = a1 * a1 - 4 * a2 * c0
                roots = [] if disc < -1e-9 else [(-a1 + sg * math.sqrt(max(disc, 0))) / (2 * a2) for sg in (1, -1)]
                tangent = False
                for x in roots:
                    Fx = deriv(lambda u: F(u, k), x, 1e-5)
                    Fy = deriv(lambda v: F(x, v), k, 1e-5)
                    tangent |= abs(Fx) < 1e-4 and abs(Fy) > 1e-3
                want = "yes" if tangent else "no"
                kind = "h"
            else:
                a = int(self.search(r"at the point \$\((\d+), 0\)\$", problem)[1])
                self.assertAlmostEqual(F(a, 0), K, delta=1e-9, msg=problem)
                Fx = deriv(lambda u: F(u, 0), a, 1e-5)
                Fy = deriv(lambda v: F(a, v), 0, 1e-5)
                self.assertGreater(abs(Fx), 1e-3, problem)
                want = "yes" if abs(Fy) < 1e-6 else "no"
                kind = "v"
            self.assertEqual(solution, want, problem)
            seen.add((kind, want))
        self.assertEqual(len(seen), 4, seen)


class ImplicitTangentEstimate(_Base):
    name, variant = "calc_linear_approximation", "ap_implicit_tangent_estimate"

    def test(self):
        for problem, solution in self.samples():
            F, K, _ = _curve(self, problem)
            x0, y0 = map(int, self.search(r"near \$\((-?\d+), (-?\d+)\)\$", problem).groups())
            x1 = Fraction(self.search(r"\$x\$-coordinate \$" + NUM + r"\$", problem)[1])
            self.assertAlmostEqual(F(x0, y0), K, delta=1e-9, msg=problem)
            Fx = deriv(lambda u: F(u, y0), x0, 1e-5)
            Fy = deriv(lambda v: F(x0, v), y0, 1e-5)
            want = y0 - Fx / Fy * float(x1 - x0)
            self.close(solution, want, problem, 1e-6)
            # A point of the curve with that x-coordinate really is near the estimate.
            ys = [want - 0.6 + 1.2 * i / 300 for i in range(301)]
            vals = [F(float(x1), y) - K for y in ys]
            self.assertTrue(any(v * w <= 0 for v, w in zip(vals, vals[1:])), problem)


# ------------------------------ word answers are dropdowns ------------------------------

class WordAnswerDropdownTests(SimpleTestCase):
    """Word answers are served as a fixed dropdown, and the solution is one of its options."""

    CASES = [
        ("calc_classify_discontinuity", "ap_from_limit_facts", ("removable", "jump", "infinite")),
        ("calc_differentiability", "ap_from_one_sided_facts",
         ("differentiable", "continuous but not differentiable", "not continuous")),
        ("calc_second_derivative_test", "ap_from_table", ("relative minimum", "relative maximum", "inconclusive")),
        ("calc_implicit_curve_behavior", "ap_tangent_line_check", ("yes", "no")),
    ]

    def test_cards_are_dropdowns(self):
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
