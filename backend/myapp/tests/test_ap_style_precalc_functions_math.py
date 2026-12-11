"""Math-correctness tests for the AP-style Precalculus variants (ap_style_precalc_functions.py).

Each test forces one AP variant, parses the problem text, recomputes the answer
independently (brute force, numeric root-finding, exact Fraction arithmetic or
Lagrange interpolation) and checks the served solution, over 2000 seeded
samples. Trig variants that serve either angle unit are also checked in radians.
"""
import math
import random
import re
from fractions import Fraction

from django.test import SimpleTestCase

from myapp.generators import LOCAL_GENERATORS
from myapp.generators._angles import angle_units
from myapp.generators import ap_style_precalc_functions  # noqa: F401 - attaches the variants
from myapp.tests.test_prealgebra_variants_math import table_rows

SAMPLES = 2000
TOL = 0.0005 + 1e-9
INT = r"(-?\d+)"
NUM = r"(-?\d+(?:\.\d+)?)"


def grid_rows(problem):
    """Every row of the first LaTeX array table, as ``[label, *cells]`` lists of strings."""
    body = re.search(r"\\begin\{array\}\{[^}]*\}(.*?)\\end\{array\}", problem).group(1)
    return [[cell.strip() for cell in row.split("&")] for row in body.split(r"\\ \hline")]


def coef(text):
    r"""A LaTeX coefficient: '' -> 1, '-' -> -1, '3' -> 3, '\frac{1}{2}' -> 1/2, '-\frac{1}{3}' -> -1/3."""
    text = text.strip()
    if text in ("", "+"):
        return Fraction(1)
    if text == "-":
        return Fraction(-1)
    m = re.fullmatch(r"(-?)\\frac\{(\d+)\}\{(\d+)\}", text)
    if m:
        value = Fraction(int(m[2]), int(m[3]))
        return -value if m[1] else value
    return Fraction(text)


def tail(text):
    """A trailing constant ' + 3' / ' - 3' / '' as a number."""
    text = text.replace(" ", "")
    return Fraction(text) if text else Fraction(0)


def angle(tex):
    r"""An angle as LaTeX ('45^\circ', '-\frac{\pi}{4}', '\pi', '0') in radians."""
    tex = tex.strip()
    m = re.fullmatch(r"(-?\d+)\^\\circ", tex)
    if m:
        return math.radians(int(m[1]))
    if tex == "0":
        return 0.0
    sign = -1 if tex.startswith("-") else 1
    tex = tex.lstrip("-")
    m = re.fullmatch(r"\\frac\{(\d*)\\pi\}\{(\d+)\}", tex)
    if m:
        return sign * int(m[1] or 1) * math.pi / int(m[2])
    m = re.fullmatch(r"(\d*)\\pi", tex)
    assert m, tex
    return sign * int(m[1] or 1) * math.pi


def poly_t(text):
    """Coefficients of a polynomial in t written like '2t^2-3t+4' (ap_precalc_matrices._poly), as a function."""
    code = compile(re.sub(r"(\d)t", r"\1*t", text.replace("^", "**")), "<poly>", "eval")
    return lambda t: eval(code, {"t": t})  # noqa: S307 - digits, t, + - * only


def lagrange(points, x):
    total = Fraction(0)
    for i, (xi, yi) in enumerate(points):
        term = Fraction(yi)
        for j, (xj, _) in enumerate(points):
            if i != j:
                term *= Fraction(x - xj, xi - xj)
        total += term
    return total


def bisect(f, lo, hi, steps=60):
    flo = f(lo)
    for _ in range(steps):
        mid = (lo + hi) / 2
        if (f(mid) > 0) == (flo > 0):
            lo, flo = mid, f(mid)
        else:
            hi = mid
    return (lo + hi) / 2


def behavior(f, lo, hi):
    """'increasing and concave up' etc. for f on (lo, hi), from finite differences at interior points."""
    xs = [lo + (hi - lo) * k / 10 for k in range(1, 10)]
    ys = [f(x) for x in xs]
    d1 = [b - a for a, b in zip(ys, ys[1:])]
    d2 = [b - a for a, b in zip(d1, d1[1:])]
    assert all(d > 0 for d in d1) or all(d < 0 for d in d1)
    assert all(d > 0 for d in d2) or all(d < 0 for d in d2)
    return f"{'increasing' if d1[0] > 0 else 'decreasing'} and {'concave up' if d2[0] > 0 else 'concave down'}"


class _Base(SimpleTestCase):
    name = variant = None
    unit = None

    def samples(self, count=SAMPLES):
        random.seed(0)
        gen = LOCAL_GENERATORS[self.name]
        for _ in range(count):
            with angle_units(self.unit) as record:
                problem, solution, _steps = gen(variant=self.variant)[:3]
            if self.unit:
                self.assertEqual(record["used"], self.unit, problem)
            yield problem, solution.replace("$", "").strip()

    def search(self, pattern, problem):
        m = re.search(pattern, problem)
        self.assertIsNotNone(m, problem)
        return m

    def close(self, solution, value, problem):
        self.assertAlmostEqual(float(solution), float(value), delta=TOL, msg=problem)


# ------------------------------ Unit 1 ------------------------------

class TandemUnequalIntervals(_Base):
    name, variant = "pc_change_in_tandem", "ap_unequal_intervals"

    def test(self):
        for problem, solution in self.samples():
            ts, vs = ([Fraction(v) for v in row] for row in table_rows(problem))
            widths = [b - a for a, b in zip(ts, ts[1:])]
            self.assertGreater(len(set(widths)), 1, problem)
            rates = [(vs[i + 1] - vs[i]) / widths[i] for i in range(4)]
            inc = all(r > 0 for r in rates)
            self.assertTrue(inc or all(r < 0 for r in rates), problem)
            up = all(b > a for a, b in zip(rates, rates[1:]))
            self.assertTrue(up or all(b < a for a, b in zip(rates, rates[1:])), problem)
            want = f"{'increasing' if inc else 'decreasing'}, and its rate of change is {'increasing' if up else 'decreasing'}"
            self.assertEqual(solution, want, problem)


class SecondDifferencesRates(_Base):
    name, variant = "pc_second_differences", "ap_equal_interval_rates"

    def test(self):
        for problem, solution in self.samples():
            ivs = [tuple(map(int, m)) for m in re.findall(r"interval \$\[(-?\d+), (-?\d+)\]\$", problem)]
            r1, r2 = (int(v) for v in re.findall(r"(?:is|it is) \$(-?\d+)\$", problem))
            (p1, q1), (p2, q2), (p3, q3) = ivs
            # Average rate of ax^2 + bx + c on [p, q] is a(p + q) + b: solve for a, b.
            a = Fraction(r2 - r1, (p2 + q2) - (p1 + q1))
            b = r1 - a * (p1 + q1)
            self.assertEqual(Fraction(solution), a * (p3 + q3) + b, problem)


class DegreeNextValue(_Base):
    name, variant = "pc_degree_from_differences", "ap_least_degree_next_value"

    def test(self):
        for problem, solution in self.samples():
            xs, ys = (list(map(int, row)) for row in table_rows(problem))
            target = int(self.search(r"value of \$p\(" + INT + r"\)\$", problem)[1])
            pts = list(zip(xs, ys))
            # The least-degree polynomial is the interpolant through all five points; it has degree <= 3 here.
            self.assertEqual(lagrange(pts[:4], xs[4]), ys[4], problem)
            self.assertEqual(Fraction(solution), lagrange(pts, target), problem)


class ConjugateValueFromZeros(_Base):
    name, variant = "pc_complex_conjugate_zeros", "ap_value_from_zeros"

    def test(self):
        for problem, solution in self.samples():
            a = int(self.search(r"leading coefficient \$" + INT, problem)[1])
            r = int(self.search(r"axis at \$x = " + INT, problem)[1])
            z_text = self.search(r"there, and \$([^$]+)\$ is a zero", problem)[1]
            z = complex(z_text.replace("i", "j") if re.search(r"\di", z_text) else z_text.replace("i", "1j"))
            c = int(self.search(r"value of \$p\(" + INT, problem)[1])
            value = a * (c - r) ** 2 * (c - z) * (c - z.conjugate())
            self.assertAlmostEqual(value.imag, 0, places=9)
            self.assertEqual(int(solution), round(value.real), problem)


class EvenOddTable(_Base):
    name, variant = "pc_even_odd_function", "ap_table_symmetry"

    def test(self):
        for problem, solution in self.samples():
            rows = grid_rows(problem)
            xs, f, g = ([int(v) for v in row[1:]] for row in rows)
            self.assertEqual(g[0], 0)
            a = -int(self.search(r"value of \$h\(" + INT, problem)[1])
            F = lambda x: f[xs.index(abs(x))]  # noqa: E731 - even extension
            G = lambda x: g[xs.index(abs(x))] * (1 if x >= 0 else -1)  # noqa: E731 - odd extension
            m = re.search(r"h\(x\) = (\d*)f\(x\) ([+-]) (\d*)g\(x\)", problem)
            if m:
                want = int(m[1] or 1) * F(-a) + (1 if m[2] == "+" else -1) * int(m[3] or 1) * G(-a)
            else:
                self.assertIn(r"h(x) = f(x)\,g(x)", problem)
                want = F(-a) * G(-a)
            self.assertEqual(int(solution), want, problem)


class TransformationTableValue(_Base):
    name, variant = "pc_function_transformation", "ap_table_value"

    def test(self):
        for problem, solution in self.samples():
            xs, ys = (list(map(int, row)) for row in table_rows(problem))
            m = self.search(r"g\(x\) = (.*?)f\\left\((.*?)\\right\)(.*?)\$", problem)
            a, inner, k = coef(m[1]), m[2], tail(m[3])
            c = int(self.search(r"value of \$g\(" + INT, problem)[1])
            im = re.fullmatch(r"(.*?)\(x ([+-]) (\d+)\)", inner) or re.fullmatch(r"(.*?)x", inner)
            b = coef(im[1])
            h = (int(im[3]) if im[2] == "-" else -int(im[3])) if im.lastindex == 3 else 0
            u = b * (c - h)
            self.assertIn(u, xs, problem)
            self.assertEqual(Fraction(solution), a * ys[xs.index(u)] + k, problem)


# ------------------------------ Unit 2 ------------------------------

class IdentifyFromRates(_Base):
    name, variant = "pc_identify_model", "ap_rates_pattern"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            rates = [Fraction(v) for v in self.search(
                r"are \$" + INT + r"\$, \$" + INT + r"\$, \$" + INT + r"\$, and \$" + INT + r"\$", problem).groups()]
            diffs = [b - a for a, b in zip(rates, rates[1:])]
            if all(d == 0 for d in diffs):
                want = "linear"
            elif len(set(diffs)) == 1:
                want = "quadratic"
            else:
                ratios = {b / a for a, b in zip(rates, rates[1:])}
                self.assertEqual(len(ratios), 1, problem)
                want = "exponential"
            self.assertEqual(solution, want, problem)
            seen.add(want)
        self.assertEqual(seen, {"linear", "quadratic", "exponential"})


class QuadraticAverageRate(_Base):
    name, variant = "pc_quadratic_model_predict", "ap_model_average_rate"

    def test(self):
        for problem, solution in self.samples():
            ts, vs = (list(map(int, row)) for row in table_rows(problem))
            t1, t2 = map(int, self.search(r"interval \$" + INT + r" \\le [a-z] \\le " + INT, problem).groups())
            pts = list(zip(ts, vs))
            want = (lagrange(pts, t2) - lagrange(pts, t1)) / (t2 - t1)
            self.assertEqual(Fraction(solution), want, problem)


class ExponentialPredict(_Base):
    name, variant = "pc_exponential_from_two_points", "ap_predict_from_two_values"

    def test(self):
        for problem, solution in self.samples():
            (t1, v1), (t2, v2) = [(int(t), float(v)) for t, v in re.findall(r"[A-Z]\(" + INT + r"\) = " + NUM, problem)]
            t3 = int(self.search(r"predict \$[A-Z]\(" + INT, problem)[1])
            b = (v2 / v1) ** (1 / (t2 - t1))
            a = v1 / b ** t1
            self.close(solution, a * b ** t3, problem)


class RewriteCombined(_Base):
    name, variant = "pc_rewrite_exponential", "ap_combined_rewrite"

    def test(self):
        for problem, solution in self.samples():
            m = self.search(r"g\(x\) = (?:(\d+) \\cdot )?(\d+)\^\{\\frac\{x ([+-]) (\d+)\}\{(\d+)\}\}", problem)
            c, big, h, n = int(m[1] or 1), int(m[2]), int(m[4]) * (1 if m[3] == "+" else -1), int(m[5])
            a = Fraction(solution)
            # a = g(0) = c * big^(h/n), so a^n = c^n * big^h exactly.
            self.assertEqual(a ** n, Fraction(c) ** n * Fraction(big) ** h, problem)
            self.assertGreater(a, 0)
            # And g(x) / a is an exponential with a constant ratio.
            g = lambda x: c * big ** ((x + h) / n)  # noqa: E731
            self.assertAlmostEqual(g(0), float(a), places=6)


class ResidualOverUnder(_Base):
    name, variant = "pc_residual", "ap_over_under"

    def test(self):
        for problem, solution in self.samples():
            ts, actual = ([float(v) for v in row] for row in table_rows(problem))
            t = int(self.search(r"value at \$t = " + INT, problem)[1])
            lin = re.search(r"\\hat\{y\} = " + NUM + r" \+ " + NUM + r"t\$", problem)
            if lin:
                pred = float(lin[1]) + float(lin[2]) * t
            else:
                m = self.search(r"\\hat\{y\} = (\d+)\(" + NUM + r"\)\^t\$", problem)
                pred = int(m[1]) * float(m[2]) ** t
            residual = actual[ts.index(t)] - pred
            self.assertGreater(abs(residual), 0.2, problem)
            self.assertEqual(solution, "underestimate" if residual > 0 else "overestimate", problem)


class InverseExponentialContext(_Base):
    name, variant = "pc_inverse_exponential", "ap_inverse_in_context"

    def test(self):
        for problem, solution in self.samples():
            a, b = self.search(r"\(t\) = (\d+)\(" + NUM + r"\)\^t", problem).groups()
            v = int(self.search(r"\^\{-1\}\((\d+)\)\$\?", problem)[1])
            M = lambda t: int(a) * float(b) ** t - v  # noqa: E731
            self.close(solution, bisect(M, 0, 60), problem)


class LogBehavior(_Base):
    name, variant = "pc_log_function_features", "ap_behavior"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            m = self.search(r"f\(x\) = (.*?)\\(?:ln|log_\{(\d+)\})\((.*?)\)(.*?)\$", problem)
            a, base, arg, k = coef(m[1]), float(m[2]) if m[2] else math.e, m[3], tail(m[4])
            code = compile(arg, "<arg>", "eval")
            u = lambda x: eval(code, {"x": x})  # noqa: E731,S307 - digits, x, + and -
            f = lambda x: float(a) * math.log(u(x), base) + float(k)  # noqa: E731
            # The domain is a half-line ending where the argument is 0.
            root = bisect(lambda x: u(x), -50, 50)
            lo, hi = (root + 0.5, root + 8) if u(root + 1) > 0 else (root - 8, root - 0.5)
            self.assertEqual(solution, behavior(f, lo, hi), problem)
            seen.add(solution)
        self.assertEqual(len(seen), 4)


class LogPowerQuotient(_Base):
    name, variant = "pc_solve_log_equation", "ap_power_quotient"

    def test(self):
        for problem, solution in self.samples():
            c = int(self.search(r"\(x \+ (\d+)\)\$", problem)[1])
            k = int(self.search(r"f\(x\) = \\(?:ln|log_\{\d+\}) (\d+)\$", problem)[1])
            f = lambda x: 2 * math.log(x) - math.log(x + c) - math.log(k)  # noqa: E731 - any base: same zeros
            # Scan the domain x > 0 for every sign change: exactly one solution.
            xs = [0.05 * i for i in range(1, 4001)]
            roots = [bisect(f, x0, x1) for x0, x1 in zip(xs, xs[1:]) if (f(x0) > 0) != (f(x1) > 0)]
            self.assertEqual(len(roots), 1, problem)
            self.close(solution, roots[0], problem)


class ModelThreshold(_Base):
    name, variant = "pc_exp_log_inequality", "ap_model_threshold"

    def test(self):
        for problem, solution in self.samples():
            m = re.search(r"\(t\) = (\d+)e\^\{" + NUM + r"t\}", problem)
            if m:
                A = lambda t: int(m[1]) * math.exp(float(m[2]) * t)  # noqa: E731
            else:
                m = self.search(r"\(t\) = (\d+)\(" + NUM + r"\)\^t", problem)
                A = lambda t: int(m[1]) * float(m[2]) ** t  # noqa: E731
            rel, target = self.search(r"[A-Z]\(t\) (>|<) (\d+)\$\?", problem).groups()
            holds = lambda t: (A(t) > int(target)) if rel == ">" else (A(t) < int(target))  # noqa: E731
            t_star = bisect(lambda t: A(t) - int(target), 0, 100)
            if solution.startswith("t > "):
                self.close(solution[4:], t_star, problem)
                self.assertTrue(holds(t_star + 0.01) and not holds(t_star - 0.01) and not holds(0), problem)
            else:
                bound = self.search(r"^0 <= t < " + NUM + "$", solution)[1]
                self.close(bound, t_star, problem)
                self.assertTrue(holds(0) and holds(t_star - 0.01) and not holds(t_star + 0.01), problem)


class LogModel(_Base):
    name, variant = "pc_log_model_context", "ap_log_model"

    def test(self):
        for problem, solution in self.samples():
            a, b = map(float, self.search(r"\(t\) = " + NUM + r" \+ " + NUM + r"\\ln\(t \+ 1\)", problem).groups())
            H = lambda t: a + b * math.log(t + 1)  # noqa: E731
            m = re.search(r"does \$[A-Z]\(t\) = " + NUM + r"\$", problem)
            if m:
                self.close(solution, bisect(lambda t: H(t) - float(m[1]), 0, 20), problem)
            else:
                t1, t2 = map(int, self.search(r"interval \$" + INT + r" \\le t \\le " + INT, problem).groups())
                self.close(solution, (H(t2) - H(t1)) / (t2 - t1), problem)


class SemilogTwoPoints(_Base):
    name, variant = "pc_semilog_model", "ap_two_points"

    def test(self):
        for problem, solution in self.samples():
            (x1, y1), (x2, y2) = [(int(x), float(y)) for x, y in re.findall(r"\(" + INT + ", " + NUM + r"\)", problem)]
            base = math.e if r"\ln y" in problem else 10
            slope = (y2 - y1) / (x2 - x1)
            intercept = y1 - slope * x1
            ask = self.search(r"value of \$([ab])\$", problem)[1]
            # Recover y = a b^x from two data points on the original scale.
            Y1, Y2 = base ** y1, base ** y2
            b = (Y2 / Y1) ** (1 / (x2 - x1))
            a = Y1 / b ** x1
            self.assertAlmostEqual(a, base ** intercept, places=6)
            self.close(solution, a if ask == "a" else b, problem)


# ------------------------------ Unit 3 ------------------------------

class PeriodicPiecewiseLinear(_Base):
    name, variant = "pc_periodic_values", "ap_piecewise_linear_period"

    def test(self):
        for problem, solution in self.samples():
            xs, ys = ([Fraction(v) for v in row] for row in table_rows(problem))
            period = int(self.search(r"period \$(\d+)\$", problem)[1])
            self.assertEqual(ys[0], ys[-1])
            x = Fraction(self.search(r"value of \$f\(" + NUM + r"\)\$", problem)[1])
            u = x % period
            i = max(k for k in range(4) if xs[k] <= u)
            value = ys[i] + (ys[i + 1] - ys[i]) * (u - xs[i]) / (xs[i + 1] - xs[i])
            self.assertEqual(Fraction(solution), value, problem)


class SinusoidalMaxMin(_Base):
    name, variant = "pc_sinusoidal_model", "ap_max_min_times"

    def test(self):
        for problem, solution in self.samples():
            t_max, high = map(int, self.search(r"At \$t = (\d+)\$ the \w+ reaches its maximum of \$(\d+)\$", problem).groups())
            low, t_min = map(int, self.search(r"minimum of \$(\d+)\$ .*? at \$t = (\d+)\$", problem).groups())
            t = int(self.search(r"value of \$[a-z]\((\d+)\)\$", problem)[1])
            h = (high + low) / 2 + (high - low) / 2 * math.cos(math.pi * (t - t_max) / (t_min - t_max))
            self.close(solution, h, problem)


class SinusoidFromTable(_Base):
    name, variant = "pc_sinusoid_transformations", "ap_table_transformed"

    def test(self):
        for problem, solution in self.samples():
            xs, ys = (list(map(int, row)) for row in table_rows(problem))
            x_max, x_min = map(int, self.search(r"maximum at \$x = " + INT + r"\$, and its next relative minimum is at "
                                                r"\$x = " + INT, problem).groups())
            period = 2 * (x_min - x_max)
            top, bottom = ys[xs.index(x_max)], ys[xs.index(x_min)]
            # The table matches a sinusoid with that period and range.
            for x, y in zip(xs, ys):
                want = (top + bottom) / 2 + (top - bottom) / 2 * math.cos(2 * math.pi * (x - x_max) / period)
                self.assertAlmostEqual(y, want, places=9)
            m = self.search(r"g\(x\) = (.*?)f\\left\((.*?)x\\right\)(.*?)\$", problem)
            A, B, K = coef(m[1]), coef(m[2]), tail(m[3])
            g_values = [A * v + K for v in (top, bottom)]
            if "period of $g$" in problem:
                want = Fraction(period) / B
            elif "maximum value" in problem:
                want = max(g_values)
            else:
                want = min(g_values)
            self.assertEqual(Fraction(solution), want, problem)


class TangentBehavior(_Base):
    name, variant = "pc_tangent_features", "ap_tangent_behavior"

    def test(self):
        seen = set()
        for problem, solution in self.samples(1000 if self.unit else SAMPLES):
            m = self.search(r"f\(\\theta\) = (.*?)\\tan\\left\((.*)\\right\)(.*?)\$, where", problem)
            A, inner, K = coef(m[1]), m[2], tail(m[3])
            im = re.fullmatch(r"(\d*)\\left\(\\theta ([+-]) (.+)\\right\)", inner) or re.fullmatch(r"()\\theta ([+-]) (.+)", inner)
            if im:
                B, h = int(im[1] or 1), angle(im[3]) * (1 if im[2] == "-" else -1)
            else:
                B, h = int(self.search(r"^(\d*)\\theta$", inner)[1] or 1), 0.0
            lo, hi = (angle(v) for v in self.search(r"interval \$(.+?) < \\theta < (.+?)\$", problem).groups())
            f = lambda t: float(A) * math.tan(B * (t - h)) + float(K)  # noqa: E731
            # No asymptote strictly inside the interval.
            u = [B * (lo + (hi - lo) * k / 50 - h) for k in range(1, 50)]
            self.assertTrue(all(abs(math.cos(v)) > 1e-9 for v in u))
            self.assertEqual(len({math.floor(v / math.pi + 0.5) for v in u}), 1, problem)
            self.assertEqual(solution, behavior(f, lo, hi), problem)
            seen.add(solution)
        self.assertEqual(len(seen), 4)


class TangentBehaviorRadians(TangentBehavior):
    unit = "radians"


class ReciprocalTerminalRay(_Base):
    name, variant = "pc_reciprocal_trig_values", "ap_terminal_ray"

    def test(self):
        for problem, solution in self.samples():
            x, y = map(int, self.search(r"point \$\(" + INT + ", " + INT + r"\)\$", problem).groups())
            name = self.search(r"value of \$\\(csc|sec|cot)\\theta", problem)[1]
            theta = math.atan2(y, x)
            want = {"csc": 1 / math.sin(theta), "sec": 1 / math.cos(theta), "cot": math.cos(theta) / math.sin(theta)}[name]
            self.assertAlmostEqual(float(Fraction(solution)), want, places=9)


class TrigInequalityModel(_Base):
    name, variant = "pc_trig_inequality", "ap_model_interval"

    def test(self):
        for problem, solution in self.samples():
            mid, sign, amp, func, k = self.search(r"\(t\) = (\d+) ([+-]) (\d+)\\(sin|cos)\\left\(\\frac\{\\pi t\}\{(\d+)\}",
                                                  problem).groups()
            period = int(self.search(r"for \$0 \\le t \\le (\d+)\$", problem)[1])
            self.assertEqual(period, 2 * int(k))
            rel, value = self.search(r"\(t\) (>|<) " + INT + r"\$\?", problem).groups()
            trig = math.sin if func == "sin" else math.cos
            T = lambda t: int(mid) + (1 if sign == "+" else -1) * int(amp) * trig(math.pi * t / int(k))  # noqa: E731
            holds = lambda t: T(t) > int(value) if rel == ">" else T(t) < int(value)  # noqa: E731
            n = 1200
            inside = [period * i / n for i in range(n + 1) if holds(period * i / n)]
            lo, hi = map(float, self.search(r"^" + NUM + r" < t < " + NUM + r"$", solution).groups())
            # One interval: every grid point strictly between the ends holds, none outside.
            self.assertAlmostEqual(min(inside), lo, delta=2 * period / n, msg=problem)
            self.assertAlmostEqual(max(inside), hi, delta=2 * period / n, msg=problem)
            # (Grid points within float error of an end, where T equals the value, are skipped.)
            away = [period * i / n for i in range(n + 1) if min(abs(period * i / n - lo), abs(period * i / n - hi)) > 1e-6]
            self.assertTrue(all(holds(t) == (lo < t < hi) for t in away), problem)


class PolarOriginAngle(_Base):
    name, variant = "pc_polar_graph_features", "ap_origin_angle"

    def test(self):
        for problem, solution in self.samples(1000 if self.unit else SAMPLES):
            a, sign, b, func = self.search(r"\$r = (-?\d+) ([+-]) (\d*)\\(sin|cos)\\theta\$", problem).groups()
            bb = int(b or 1) * (1 if sign == "+" else -1)
            trig = math.sin if func == "sin" else math.cos
            r = lambda t: int(a) + bb * trig(t)  # noqa: E731
            lo, hi = (angle(v) for v in self.search(r"interval \$(.+?) \\le \\theta \\le (.+?)\$", problem).groups())
            grid = [lo + (hi - lo) * i / 600 for i in range(601)]
            roots = [bisect(r, t0, t1) for t0, t1 in zip(grid, grid[1:]) if (r(t0) > 0) != (r(t1) > 0)]
            self.assertEqual(len(roots), 1, problem)
            want = roots[0] if "in radians" in problem else math.degrees(roots[0])
            self.close(solution, want, problem)


class PolarOriginAngleDegrees(PolarOriginAngle):
    unit = "degrees"


class PolarTableRate(_Base):
    name, variant = "pc_polar_rate_of_change", "ap_table_average_rate"

    def test(self):
        for problem, solution in self.samples():
            (_, *thetas), (_, *rs) = grid_rows(problem)
            thetas, rs = [angle(t) for t in thetas], [float(v) for v in rs]
            lo, hi = (angle(v) for v in self.search(r"interval \$(.+?) \\le \\theta \\le (.+?)\$\?", problem).groups())
            i, j = (min(range(5), key=lambda k: abs(thetas[k] - v)) for v in (lo, hi))
            self.close(solution, (rs[j] - rs[i]) / (thetas[j] - thetas[i]), problem)


# ------------------------------ Unit 4 ------------------------------

class ParametricDirection(_Base):
    name, variant = "pc_parametric_position", "ap_direction_on_interval"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            x = poly_t(self.search(r"\$x\(t\) = ([^$]+)\$", problem)[1])
            y = poly_t(self.search(r"\$y\(t\) = ([^$]+)\$", problem)[1])
            t1, t2 = map(int, self.search(r"For \$(\d+) < t < (\d+)\$", problem).groups())
            ts = [t1 + (t2 - t1) * k / 40 for k in range(41)]
            dx = [x(b) - x(a) for a, b in zip(ts, ts[1:])]
            dy = [y(b) - y(a) for a, b in zip(ts, ts[1:])]
            self.assertTrue(all(d > 0 for d in dx) or all(d < 0 for d in dx), problem)
            self.assertTrue(all(d > 0 for d in dy) or all(d < 0 for d in dy), problem)
            want = f"{'right' if dx[0] > 0 else 'left'} and {'up' if dy[0] > 0 else 'down'}"
            self.assertEqual(solution, want, problem)
            seen.add(want)
        self.assertEqual(len(seen), 4)


class ParametricTableSlope(_Base):
    name, variant = "pc_parametric_rate_of_change", "ap_table_slope"

    def test(self):
        for problem, solution in self.samples():
            ts, xs, ys = ([int(v) for v in row[1:]] for row in grid_rows(problem))
            t1, t2 = map(int, self.search(r"interval \$(\d+) \\le t \\le (\d+)\$", problem).groups())
            i, j = ts.index(t1), ts.index(t2)
            self.assertEqual(Fraction(solution), Fraction(ys[j] - ys[i], xs[j] - xs[i]), problem)


class BuildSegment(_Base):
    name, variant = "pc_parametric_circle_line", "ap_build_segment"

    def test(self):
        for problem, solution in self.samples():
            (x0, y0), (x1, y1) = [tuple(map(int, p)) for p in re.findall(r"\$\(" + INT + ", " + INT + r"\)\$", problem)]
            T = int(self.search(r"at time \$t = (\d+)\$ minutes", problem)[1])
            t = int(self.search(r"at time \$t = (\d+)\$\?", problem)[1])
            px, py = (Fraction(v) for v in self.search(r"^\((-?\d+(?:/\d+)?), (-?\d+(?:/\d+)?)\)$", solution).groups())
            # The position is on the segment, the right fraction of the way along it.
            self.assertEqual((px - x0) * T, (x1 - x0) * t, problem)
            self.assertEqual((py - y0) * T, (y1 - y0) * t, problem)


class ImplicitExtremeY(_Base):
    name, variant = "pc_implicit_curve_points", "ap_extreme_y"

    def test(self):
        for problem, solution in self.samples():
            curve, D = self.search(r"defined by \$(.+?) = (\d+)\$", problem).groups()
            code = compile(re.sub(r"(\d)([xy])", r"\1*\2", curve.replace("^", "**").replace("xy", "x*y")), "<c>", "eval")
            c = int(self.search(r"points with \$x = " + INT, problem)[1])
            F = lambda y: eval(code, {"x": c, "y": y}) - int(D)  # noqa: E731,S307
            grid = [-60 + 0.05 * i for i in range(2401)]
            roots = [bisect(F, a, b) for a, b in zip(grid, grid[1:]) if (F(a) > 0) != (F(b) > 0)]
            self.assertEqual(len(roots), 2, problem)
            self.close(solution, max(roots) if "the greater" in problem else min(roots), problem)


class EllipseDirection(_Base):
    name, variant = "pc_parametrize_ellipse", "ap_direction"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            parts = self.search(r"\$x\(t\) = (.+?)\$, \$y\(t\) = (.+?)\$", problem).groups()
            funcs = []
            for text in parts:
                m = re.fullmatch(r"(?:(-?\d+) ([+-]) )?(\d*)\\(sin|cos) t", text) or re.fullmatch(r"()()(-?\d*)\\(sin|cos) t", text)
                center = int(m[1]) if m[1] else 0
                k = coef(m[3]) if m[3] not in ("", "-") else (Fraction(1) if m[3] == "" else Fraction(-1))
                k = k if m[2] != "-" else -k
                trig = math.sin if m[4] == "sin" else math.cos
                funcs.append((center, float(k), trig))
            (h, p, fx), (k_, q, fy) = funcs
            # The sign of the cross product of (position - center) and velocity gives the direction.
            t, e = 0.7, 1e-6
            X = lambda t: h + p * fx(t)  # noqa: E731
            Y = lambda t: k_ + q * fy(t)  # noqa: E731
            vx, vy = (X(t + e) - X(t - e)) / (2 * e), (Y(t + e) - Y(t - e)) / (2 * e)
            cross = (X(t) - h) * vy - (Y(t) - k_) * vx
            self.assertEqual(solution, "counterclockwise" if cross > 0 else "clockwise", problem)
            seen.add(solution)
        self.assertEqual(seen, {"clockwise", "counterclockwise"})


class ConicCenter(_Base):
    name, variant = "pc_classify_conic", "ap_center"

    def test(self):
        for problem, solution in self.samples():
            eq = self.search(r"graph of \$(.+?) = 0\$", problem)[1]
            coeffs = {"x^2": 0, "y^2": 0, "x": 0, "y": 0, "": 0}
            for term in re.findall(r"[+-]?[^+-]+", eq):
                m = re.fullmatch(r"([+-]?)(\d*)(x\^2|y\^2|x|y|)", term)
                coeffs[m[3]] = (-1 if m[1] == "-" else 1) * int(m[2] or 1)
            A, C = coeffs["x^2"], coeffs["y^2"]
            # The center is where both partial derivatives vanish.
            h, k = Fraction(-coeffs["x"], 2 * A), Fraction(-coeffs["y"], 2 * C)
            self.assertEqual(solution, f"({h}, {k})", problem)
            kind = self.search(r"is an? (ellipse|hyperbola|circle)\.", problem)[1]
            self.assertEqual(kind, "circle" if A == C else ("ellipse" if A * C > 0 else "hyperbola"), problem)
            # Non-degenerate: the value at the center isn't 0, and an ellipse has real points.
            at_center = A * h * h + C * k * k + coeffs["x"] * h + coeffs["y"] * k + coeffs[""]
            self.assertNotEqual(at_center, 0, problem)
            if A * C > 0:
                self.assertTrue((at_center < 0) == (A > 0), problem)


class VectorAverageVelocity(_Base):
    name, variant = "pc_vector_valued_function", "ap_average_velocity"

    def test(self):
        for problem, solution in self.samples():
            ts, xs, ys = ([int(v) for v in row[1:]] for row in grid_rows(problem))
            t1, t2 = map(int, self.search(r"interval \$(\d+) \\le t \\le (\d+)\$", problem).groups())
            i, j = ts.index(t1), ts.index(t2)
            want = (Fraction(xs[j] - xs[i], t2 - t1), Fraction(ys[j] - ys[i], t2 - t1))
            self.assertEqual(solution, f"({want[0]}, {want[1]})", problem)


# ------------------------------ round 2: exam formats ------------------------------

class SinusoidalFindConstants(_Base):
    name, variant = "pc_sinusoidal_model", "ap_find_constants"

    def test(self):
        from myapp.answers import answer_matches

        gen = LOCAL_GENERATORS[self.name]
        random.seed(0)
        asked = set()
        for _ in range(SAMPLES):
            problem, solution, _steps, alts = gen(variant=self.variant)
            m = re.search(r"greatest at \$(-?\d+)\$ [a-z]+ and least at \$(-?\d+)\$", problem)
            if m:
                high, low = int(m[1]), int(m[2])
            else:
                r = int(self.search(r"At its farthest, [a-z ]+ is \$(\d+)\$", problem)[1])
                high, low = r, -r
            m = re.search(r"repeats \$(\d+)\$ times per second", problem)
            period = 1 / int(m[1]) if m else int(self.search(r"one full rotation every \$(\d+)\$ seconds", problem)[1])
            ask = self.search(r"What is the value of \$([abd])\$\?", problem)[1]
            asked.add(ask)
            if ask == "b":
                # sin(b(t + c)) repeats when b * period = 2pi.
                want = 2 * math.pi / period
                m = re.fullmatch(r"(\d*)pi(?:/(\d+))?", solution)
                self.assertIsNotNone(m, solution)
                self.assertAlmostEqual(int(m[1] or 1) * math.pi / int(m[2] or 1), want, delta=1e-9, msg=problem)
                for typed in (f"{want:.3f}", solution.replace("pi", "π")):
                    self.assertTrue(any(answer_matches(typed, alt) for alt in [solution, *alts]), (typed, problem))
            elif ask == "d":
                self.assertEqual(Fraction(solution), Fraction(high + low, 2), problem)
            else:
                self.assertIn("c = 0", problem)
                moving_up = re.search(r"moving (upward|forward)", problem) is not None
                self.assertTrue(moving_up or re.search(r"moving (downward|backward)", problem), problem)
                # With c = 0 the model is a sin(bt) + d: h(0) = d is the midline, and h'(0) = ab has a's sign.
                a = int(solution)
                d = (high + low) / 2
                b = 2 * math.pi / period
                h = lambda t: a * math.sin(b * t) + d  # noqa: E731
                self.assertAlmostEqual(max(h(period * k / 400) for k in range(400)), high, delta=1e-6, msg=problem)
                self.assertAlmostEqual(min(h(period * k / 400) for k in range(400)), low, delta=1e-6, msg=problem)
                self.assertEqual(h(period / 1000) > d, moving_up, problem)
        self.assertEqual(asked, {"a", "b", "d"})


class QuadraticSecantEstimate(_Base):
    name, variant = "pc_quadratic_model_predict", "ap_secant_estimate"

    def test(self):
        for problem, solution in self.samples():
            ts, vs = (list(map(int, row)) for row in table_rows(problem))
            lo, hi = map(int, self.search(r"interval \$" + INT + r" \\le [a-z] \\le " + INT, problem).groups())
            target = int(self.search(r"to estimate \$[A-Za-z]\((\d+)\)\$", problem)[1])
            self.assertEqual((lo, hi), (ts[0], ts[-1]), problem)
            self.assertTrue(lo < target < hi and target not in ts, problem)
            # The secant line through the first and last data points, evaluated at the target time.
            want = vs[0] + Fraction(vs[-1] - vs[0], ts[-1] - ts[0]) * (target - ts[0])
            self.close(solution, want, problem)


# ------------------------------ word answers are dropdowns ------------------------------

class WordAnswerDropdownTests(SimpleTestCase):
    """Word answers are served as a fixed dropdown, and the solution is one of its options."""

    BEHAVIOR = ("increasing and concave up", "increasing and concave down",
                "decreasing and concave up", "decreasing and concave down")
    CASES = [
        ("pc_change_in_tandem", "ap_unequal_intervals",
         ("increasing, and its rate of change is increasing", "increasing, and its rate of change is decreasing",
          "decreasing, and its rate of change is increasing", "decreasing, and its rate of change is decreasing")),
        ("pc_identify_model", "ap_rates_pattern", ("linear", "quadratic", "exponential")),
        ("pc_residual", "ap_over_under", ("overestimate", "underestimate")),
        ("pc_log_function_features", "ap_behavior", BEHAVIOR),
        ("pc_tangent_features", "ap_tangent_behavior", BEHAVIOR),
        ("pc_parametric_position", "ap_direction_on_interval", ("right and up", "right and down", "left and up", "left and down")),
        ("pc_parametrize_ellipse", "ap_direction", ("clockwise", "counterclockwise")),
    ]

    def test_cards_are_dropdowns(self):
        from types import SimpleNamespace

        from myapp.views.problems import _make_problem_for_topic

        for name, variant, options in self.CASES:
            random.seed(0)
            seen = set()
            for _ in range(300):
                card = _make_problem_for_topic(SimpleNamespace(id=1, generator_name=name), variant=variant)
                self.assertEqual(card["choices"], list(options), card["problem"])
                self.assertIn(card["solution"], options, card["problem"])
                self.assertIsNone(re.search(r"\b(Answer|Type) ", card["problem"]), card["problem"])
                seen.add(card["solution"])
            self.assertEqual(seen, set(options), f"{name}[{variant}]")
