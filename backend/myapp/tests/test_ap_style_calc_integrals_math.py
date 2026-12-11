"""Math-correctness tests for the AP-style integral, differential-equation and BC variants
(generators/ap_style_calc_integrals.py).

Each test forces one variant, parses the problem text and recomputes the answer
independently: numeric integration (composite Gauss-Legendre, not the
generator's Simpson), Runge-Kutta for differential equations, brute force, or
Fraction arithmetic. 2000 seeded samples each.
"""
import math
import random
import re
from fractions import Fraction

from django.test import SimpleTestCase

from myapp.answers import answer_matches
from myapp.generators import LOCAL_GENERATORS
from myapp.generators import ap_style_calc_integrals  # noqa: F401 - attaches the variants
from myapp.tests.test_prealgebra_variants_math import frac

SAMPLES = 2000
TOL = 0.0005 + 1e-9
INT = r"(-?\d+)"
NUM = r"(-?\d+(?:\.\d+)?)"

# 5-point Gauss-Legendre nodes and weights on [-1, 1].
_GL = [(0.0, 128 / 225),
       (-math.sqrt(5 - 2 * math.sqrt(10 / 7)) / 3, (322 + 13 * math.sqrt(70)) / 900),
       (math.sqrt(5 - 2 * math.sqrt(10 / 7)) / 3, (322 + 13 * math.sqrt(70)) / 900),
       (-math.sqrt(5 + 2 * math.sqrt(10 / 7)) / 3, (322 - 13 * math.sqrt(70)) / 900),
       (math.sqrt(5 + 2 * math.sqrt(10 / 7)) / 3, (322 - 13 * math.sqrt(70)) / 900)]


def integrate(f, a, b, panels=200):
    """Composite 5-point Gauss-Legendre quadrature of f on [a, b]."""
    a, b = float(a), float(b)
    h = (b - a) / panels
    total = 0.0
    for i in range(panels):
        mid = a + (i + 0.5) * h
        total += sum(w * f(mid + 0.5 * h * x) for x, w in _GL)
    return total * h / 2


def poly(tex, var="x"):
    """A LaTeX polynomial (``-x^{2} + \\frac{3}{2}x - 4``) as ``{exponent: Fraction}``."""
    s = tex.replace(" ", "")
    out = {}
    for term in re.findall(r"[+-]?[^+-]+", s):
        m = re.fullmatch(r"([+-]?)(\\frac\{(\d+)\}\{(\d+)\}|\d+)?(" + var + r"(?:\^\{(\d+)\})?)?", term)
        assert m and (m.group(2) or m.group(5)), (tex, term)
        if m.group(3):
            coef = Fraction(int(m.group(3)), int(m.group(4)))
        else:
            coef = Fraction(int(m.group(2))) if m.group(2) else Fraction(1)
        if m.group(1) == "-":
            coef = -coef
        exp = 0 if not m.group(5) else int(m.group(6) or 1)
        out[exp] = out.get(exp, 0) + coef
    return out


def peval(p, x):
    return sum(float(c) * x ** e for e, c in p.items())


def pint(p):
    return {e + 1: Fraction(c) / (e + 1) for e, c in p.items()}


def peval_exact(p, x):
    return sum(Fraction(c) * Fraction(x) ** e for e, c in p.items())


def tables(problem):
    """Every two-row table in the problem, as (top cells, bottom cells) without the labels."""
    out = []
    for body in re.findall(r"\\begin\{array\}\{c\|c+\}(.*?)\\end\{array\}", problem):
        top, bottom = body.split(r"\\ \hline")
        out.append(([c.strip() for c in top.split("&")][1:], [c.strip() for c in bottom.split("&")][1:]))
    return out


def points(problem):
    return [(int(x), int(y)) for x, y in re.findall(r"\$\((-?\d+), (-?\d+)\)\$", problem)]


def interp(pts, x):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    raise ValueError(x)


def bisect(f, lo, hi, n=200):
    flo = f(lo)
    for _ in range(n):
        mid = (lo + hi) / 2
        if (f(mid) > 0) == (flo > 0):
            lo, flo = mid, f(mid)
        else:
            hi = mid
    return (lo + hi) / 2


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


class RateInTank(_Base):
    name, variant = "calc_definite_integral_poly", "ap_rate_in_tank"

    def test(self):
        for problem, solution in self.samples():
            r = poly(self.search(r"\$r\(t\) = ([^$]+)\$", problem)[1], "t")
            T = int(self.search(r"\$0 \\le t \\le (\d+)\$", problem)[1])
            start = int(self.search(r"contains \$(\d+)\$", problem)[1])
            change = integrate(lambda t: peval(r, t), 0, T, 2)
            want = start - change if "drains out of" in problem else start + change
            self.close(solution, want, problem, 1e-6)
            self.assertGreaterEqual(int(solution), 0, problem)


class FromSecondDerivative(_Base):
    name, variant = "calc_indefinite_integral_poly", "ap_from_second_derivative"

    def test(self):
        for problem, solution in self.samples():
            second = poly(self.search(r"\$f''\(x\) = ([^$]+)\$", problem)[1])
            x0, v = map(int, self.search(r"\$f'\(" + INT + r"\) = " + INT + r"\$", problem).groups())
            d = int(self.search(r"\$f\(0\) = " + INT + r"\$", problem)[1])
            x1 = int(self.search(r"value of \$f\(" + INT + r"\)\$", problem)[1])
            first = pint(second)
            first[0] = first.get(0, 0) + v - peval_exact(first, x0)
            f = pint(first)
            f[0] = f.get(0, 0) + d
            self.assertEqual(Fraction(solution), peval_exact(f, x1), problem)


class AbstractSubstitution(_Base):
    name, variant = "calc_usub_integral", "ap_abstract_substitution"

    def test(self):
        for problem, solution in self.samples():
            lo, hi, A = map(int, self.search(r"\\int_\{" + INT + r"\}\^\{" + INT + r"\} f\(u\)\\,du = " + INT, problem).groups())
            p, q, body = self.search(r"value of \$\\int_\{" + INT + r"\}\^\{" + INT + r"\} (.+?)\\,dx\$", problem).groups()
            p, q = int(p), int(q)
            # Any f with the stated integral gives the same answer: try a constant and a linear one.
            mid = (lo + hi) / 2
            for slope in (0.0, 1.7):
                f = (lambda u, s=slope: A / (hi - lo) + s * (u - mid))  # noqa: E731
                m = re.fullmatch(r"(\d*)x\\,f\(x\^\{2\}\)", body)
                if m:
                    k = int(m[1] or 1)
                    value = integrate(lambda x: k * x * f(x * x), p, q, 4)
                else:
                    inner = poly(re.fullmatch(r"f\((.+)\)", body)[1])
                    value = integrate(lambda x: f(peval(inner, x)), p, q, 4)
                self.close(solution, value, problem, 1e-6)


class RegionAndYAxis(_Base):
    name, variant = "calc_area_between_curves", "ap_region_and_y_axis"

    def test(self):
        for problem, solution in self.samples():
            f = poly(self.search(r"\$f\(x\) = ([^$]+)\$", problem)[1])
            g = poly(self.search(r"\$g\(x\) = ([^$]+)\$", problem)[1])
            h = lambda x: peval(f, x) - peval(g, x)  # noqa: E731
            self.assertGreater(h(0), 0, problem)
            meet = bisect(h, 0.0, 20.0)
            # The region is in the first quadrant: g >= 0 on [0, meet].
            self.assertTrue(all(peval(g, meet * i / 50) >= 0 for i in range(51)), problem)
            self.close(solution, integrate(h, 0, meet, 4), problem, 1e-6)


class AveragePiecewise(_Base):
    name, variant = "calc_average_value", "ap_piecewise_linear_graph"

    def test(self):
        for problem, solution in self.samples():
            pts = points(problem)
            a, b = map(int, self.search(r"average value of \$f\$ on \$\[" + INT + ", " + INT + r"\]\$", problem).groups())
            self.assertEqual((a, b), (pts[0][0], pts[-1][0]))
            total = sum(integrate(lambda x: interp(pts, x), x0, x1, 4) for (x0, _), (x1, _) in zip(pts, pts[1:]))
            self.close(solution, total / (b - a), problem, 1e-9)


class MidpointTable(_Base):
    name, variant = "calc_riemann_sum", "ap_midpoint_from_table"

    def test(self):
        for problem, solution in self.samples():
            (ts, rs), = tables(problem)
            rate = dict(zip(map(int, ts), map(int, rs)))
            end = int(self.search(r"0 \\le t \\le (\d+)", problem)[1])
            w = Fraction(end, 3)
            mids = [w * (i + Fraction(1, 2)) for i in range(3)]
            self.assertEqual(int(solution), sum(w * rate[int(m)] for m in mids), problem)


class TotalDistance(_Base):
    name, variant = "calc_particle_motion", "ap_total_distance_traveled"

    def test(self):
        for problem, solution in self.samples():
            v = poly(self.search(r"\$v\(t\) = ([^$]+)\$", problem)[1], "t")
            T = int(self.search(r"for \$0 \\le t \\le (\d+)\$", problem)[1])
            # Split at the sign changes of v, then integrate |v| (a polynomial on each piece).
            A2, B1, C0 = (float(v.get(e, 0)) for e in (2, 1, 0))
            disc = math.sqrt(B1 * B1 - 4 * A2 * C0)
            roots = sorted(r for r in ((-B1 - disc) / (2 * A2), (-B1 + disc) / (2 * A2)) if 0 < r < T)
            cuts = [0.0] + roots + [float(T)]
            value = sum(abs(integrate(lambda t: peval(v, t), a, b, 2)) for a, b in zip(cuts, cuts[1:]))
            self.close(solution, value, problem, 1e-6)


class CrossSections(_Base):
    name, variant = "calc_volume_revolution", "ap_known_cross_sections"

    def test(self):
        for problem, solution in self.samples():
            f = poly(self.search(r"\$f\(x\) = ([^$]+)\$", problem)[1])
            right = bisect(lambda x: peval(f, x), 0.01, 50.0)
            area = (math.pi / 8) if "semicircles" in problem else (math.sqrt(3) / 4)
            self.close(solution, area * integrate(lambda x: peval(f, x) ** 2, 0, right, 4), problem)


class PartsTable(_Base):
    name, variant = "calc_integration_by_parts", "ap_parts_from_table"

    def test(self):
        for problem, solution in self.samples():
            (xs, fs), = tables(problem)
            fx = dict(zip(map(int, xs), map(int, fs)))
            a, b, K = map(int, self.search(r"If \$\\int_\{" + INT + r"\}\^\{" + INT + r"\} f\(x\)\\,dx = " + INT, problem).groups())
            # Build a concrete quadratic f = c0 + c1 x + c2 x^2 with f(a), f(b) and the integral as given.
            rows = [[Fraction(1), Fraction(a), Fraction(a * a), Fraction(fx[a])],
                    [Fraction(1), Fraction(b), Fraction(b * b), Fraction(fx[b])],
                    [Fraction(b - a), Fraction(b * b - a * a, 2), Fraction(b ** 3 - a ** 3, 3), Fraction(K)]]
            for i in range(3):
                piv = next(r for r in range(i, 3) if rows[r][i] != 0)
                rows[i], rows[piv] = rows[piv], rows[i]
                for r in range(3):
                    if r != i and rows[r][i]:
                        factor = rows[r][i] / rows[i][i]
                        rows[r] = [x - factor * y for x, y in zip(rows[r], rows[i])]
            c0, c1, c2 = (float(rows[i][3] / rows[i][i]) for i in range(3))
            value = integrate(lambda x: x * (c1 + 2 * c2 * x), a, b, 2)
            self.close(solution, value, problem, 1e-6)


class TrapezoidTank(_Base):
    name, variant = "calc_trapezoidal_rule", "ap_tank_rate_table"

    def test(self):
        for problem, solution in self.samples():
            (ts, rs), = tables(problem)
            ts, rs = list(map(int, ts)), list(map(int, rs))
            self.assertGreater(len(set(b - a for a, b in zip(ts, ts[1:]))), 1, problem)
            start = int(self.search(r"contains \$(\d+)\$ gallons", problem)[1])
            want = start + sum(Fraction((t1 - t0) * (r0 + r1), 2) for t0, t1, r0, r1 in zip(ts, ts[1:], rs, rs[1:]))
            self.assertEqual(Fraction(solution), want, problem)


class ParticularSolution(_Base):
    name, variant = "calc_separable_ode", "ap_particular_solution"

    def test(self):
        for problem, solution in self.samples():
            top, bottom = self.search(r"\\frac\{dy\}\{dx\} = \\frac\{([^}]+)\}\{(y|y\^\{2\})\}", problem).groups()
            g = poly(top)
            n = 1 if bottom == "y" else 2
            y0 = int(self.search(r"f\(0\) = (\d+)", problem)[1])
            x1 = int(self.search(r"Find \$f\(" + INT + r"\)\$", problem)[1])
            # Runge-Kutta 4 from x = 0 to x1.
            steps = 400
            h, x, y = x1 / steps, 0.0, float(y0)
            rhs = lambda x, y: peval(g, x) / y ** n  # noqa: E731
            for _ in range(steps):
                k1 = rhs(x, y)
                k2 = rhs(x + h / 2, y + h * k1 / 2)
                k3 = rhs(x + h / 2, y + h * k2 / 2)
                k4 = rhs(x + h, y + h * k3)
                y += h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
                x += h
                self.assertGreater(y, 0.3, problem)
            self.close(solution, y, problem)


def parse_union(text):
    return [tuple(int(v) for v in m) for m in re.findall(r"\((-?\d+), (-?\d+)\)", text)]


class ConcavityFromFprime(_Base):
    name, variant = "calc_concavity_interval", "ap_from_derivative_graph"

    def test(self):
        for problem, solution in self.samples():
            pts = points(problem)
            word = self.search(r"concave (up|down)\?", problem)[1]
            # Sample the slope of f' just inside each unit step; group the x's where f'' has the asked sign.
            want, current = [], None
            lo, hi = pts[0][0], pts[-1][0]
            for x in range(lo, hi):
                d = interp(pts, x + 0.6) - interp(pts, x + 0.4)
                good = d < 0 if word == "down" else d > 0
                if good:
                    current = (current[0], x + 1) if current and current[1] == x else (x, x + 1)
                    if want and want[-1][0] == current[0]:
                        want[-1] = current
                    else:
                        want.append(current)
                else:
                    current = None
            self.assertEqual(parse_union(solution), want, problem)


class TaylorTable(_Base):
    name, variant = "calc_taylor_coefficient", "ap_derivative_table"

    def test(self):
        for problem, solution in self.samples():
            (ns, vals), = tables(problem)
            c = int(self.search(r"at \$x = " + INT + r"\$, where", problem)[1])
            shift, n = self.search(r"coefficient of \$\((x(?: [+-] \d+)?)\)\^\{(\d)\}\$", problem).groups()
            self.assertEqual(shift, "x" if c == 0 else (f"x - {c}" if c > 0 else f"x + {-c}"))
            n = int(n)
            self.assertEqual(Fraction(solution), Fraction(int(vals[ns.index(str(n))]), math.factorial(n)), problem)


class FtcGraph(_Base):
    name, variant = "calc_ftc_derivative", "ap_graph_of_integrand"

    def test(self):
        for problem, solution in self.samples():
            pts = points(problem)
            start = int(self.search(r"g\(x\) = \\int_\{" + INT + r"\}\^\{x\}", problem)[1])
            asked, c = self.search(r"Find \$(g''|g')\(" + INT + r"\)\$", problem).groups()
            c = int(c)

            def g(x):
                lo, hi, sign = (start, x, 1) if x >= start else (x, start, -1)
                cuts = [lo] + [v for v, _ in pts if lo < v < hi] + [hi]
                return sign * sum(integrate(lambda t: interp(pts, t), u, w, 1) for u, w in zip(cuts, cuts[1:]))
            h = 1e-3
            # g is built only from f's graph, then differentiated numerically.
            if asked == "g'":
                value = (g(c + h) - g(c - h)) / (2 * h)
            else:
                value = (g(c + h) - 2 * g(c) + g(c - h)) / (h * h)
            self.close(solution, value, problem, 1e-3)


def _option_function(option):
    """A plain-text antiderivative option (``2ln|x - 3| - (1/2)ln|x^2 + x| + C``) as a float function."""
    terms = re.findall(r"([+-]?)\s*(\(-?\d+/\d+\)|-?\d*)ln\|([^|]+)\|", option.replace(" + C", ""))
    parsed = []
    for sign, coef, inner in terms:
        coef = coef.strip("()")
        value = Fraction(coef) if coef not in ("", "-") else Fraction(-1 if coef == "-" else 1)
        if sign == "-":
            value = -value
        expr = re.sub(r"(\d)x", r"\1*x", inner.replace("^", "**"))
        parsed.append((float(value), expr))
    return lambda x: sum(c * math.log(abs(eval(e, {"x": x}))) for c, e in parsed)  # noqa: S307


class PartialFractionsChoice(_Base):
    name, variant = "calc_partial_fractions", "ap_choose_antiderivative"

    def test(self):
        random.seed(0)
        gen = LOCAL_GENERATORS[self.name]
        for _ in range(SAMPLES):
            problem, solution, _steps, forms = gen(variant=self.variant)
            top, bottom = self.search(r"\\int \\frac\{([^{}]+)\}\{(.+)\}\\,dx", problem).groups()
            numer, denom = poly(top), poly(bottom)
            integrand = lambda x: peval(numer, x) / peval(denom, x)  # noqa: E731
            right = []
            for option in forms.options:
                F = _option_function(option)
                ok = all(abs((F(x + 1e-5) - F(x - 1e-5)) / 2e-5 - integrand(x)) < 1e-5 for x in (10.3, 13.7, -11.1))
                right.append(option) if ok else self.assertFalse(answer_matches(option, solution), (problem, option))
            self.assertEqual(right, [solution], problem)
            self.assertEqual(len(set(forms.options)), 4, problem)


class Dropdowns(SimpleTestCase):
    """The worded-answer variants serve a dropdown whose options include the answer."""

    def test_served_as_dropdown(self):
        from myapp.views.problems import _make_problem_for_topic

        class Topic:
            id = 1
            generator_name = "calc_partial_fractions"

        random.seed(0)
        for _ in range(200):
            made = _make_problem_for_topic(Topic(), variant="ap_choose_antiderivative")
            self.assertTrue(made.get("choices"), made)
            self.assertIn(made["solution"], made["choices"])


class ImproperSubstitution(_Base):
    name, variant = "calc_improper_integral", "ap_substitution_to_infinity"

    def test(self):
        for problem, solution in self.samples():
            L, body = self.search(r"\\int_\{(\d+)\}\^\{\\infty\} (.+?)\\,dx\$", problem).groups()
            L = int(L)
            rational = re.fullmatch(r"\\frac\{(\d*)x\}\{\(x\^\{2\} \+ (\d+)\)\^\{(\d+)\}\}", body)
            log = re.fullmatch(r"\\frac\{(\d*)x\}\{x\^\{2\} \+ (\d+)\}", body)
            gauss = re.fullmatch(r"(\d*)xe\^\{-(\d*)x\^\{2\}\}", body)
            if rational:
                k, c, n = int(rational[1] or 1), int(rational[2]), int(rational[3])
                f = lambda x: k * x / (x * x + c) ** n  # noqa: E731
            elif log:
                k, c = int(log[1] or 1), int(log[2])
                f = lambda x: k * x / (x * x + c)  # noqa: E731
            else:
                self.assertIsNotNone(gauss, problem)
                k, b = int(gauss[1] or 1), int(gauss[2] or 1)
                f = lambda x: k * x * math.exp(-b * x * x)  # noqa: E731
            if log:
                # Growth without bound: the integral up to X keeps increasing like a log.
                self.assertGreater(sum(integrate(f, 10 ** e, 10 ** (e + 1), 10) for e in (2, 3)), 1, problem)
                self.assertEqual(solution, "diverges", problem)
                continue
            # Map [L, inf) onto [0, 1) with x = L + u/(1 - u).
            value = integrate(lambda u: f(L + u / (1 - u)) / (1 - u) ** 2, 0, 1 - 1e-12, 100)
            self.close(solution, value, problem, 1e-6)


class SlopeFieldLine(_Base):
    name, variant = "calc_slope_field", "ap_linear_solution_curve"

    def test(self):
        for problem, solution in self.samples():
            de = self.search(r"\\frac\{dy\}\{dx\} = ([^$]+)\$", problem)[1].replace(" ", "")
            coef = {"x": 0, "y": 0, "": 0}
            for sign, digits, var in re.findall(r"([+-]?)(\d*)([xy]?)", de):
                if not (digits or var):
                    continue
                value = int(digits or 1) * (-1 if sign == "-" else 1)
                coef[var] += value
            m_text = self.search(r"\$y = (-?\d*)x \+ b\$", problem)[1]
            m = int(m_text) if m_text not in ("", "-") else (-1 if m_text == "-" else 1)
            works = [b for b in range(-60, 61)
                     if all(coef["x"] * x + coef["y"] * (m * x + b) + coef[""] == m for x in (0, 1, 2))]
            self.assertEqual(works, [int(solution)], problem)


class EulerContext(_Base):
    name, variant = "calc_euler_method", "ap_two_steps_in_context"

    def test(self):
        for problem, solution in self.samples():
            k, A = map(int, self.search(r"\\frac\{1\}\{(\d+)\}\(W - (\d+)\)", problem).groups())
            t0, W0 = map(int, self.search(r"\$W\((\d+)\) = (\d+)\$", problem).groups())
            t2 = int(self.search(r"approximate \$W\((\d+)\)\$", problem)[1])
            h, W = Fraction(t2 - t0, 2), Fraction(W0)
            for _ in range(2):
                W += h * (W - A) / k
            self.assertEqual(Fraction(solution), W, problem)


class LogisticExpanded(_Base):
    name, variant = "calc_logistic_growth", "ap_expanded_form"

    def test(self):
        for problem, solution in self.samples():
            r, c = self.search(r"\\frac\{dP\}\{dt\} = (\d*\.?\d*)P - (\d*\.\d+)P\^\{2\}", problem).groups()
            r, c = Fraction(r or 1), Fraction(c)
            rate = lambda P: r * P - c * P * P  # noqa: E731
            if "growing the fastest" in problem:
                # Brute force the P that maximizes dP/dt.
                best = max(range(0, 5001), key=lambda P: float(r) * P - float(c) * P * P)
                self.assertEqual(int(solution), best, problem)
            else:
                # Any P(0) > 0 tends to the stable equilibrium: dP/dt > 0 just below it, < 0 just above it.
                rf, cf = float(r), float(c)
                eq = bisect(lambda P: rf * P - cf * P * P, 0.5, 1e6)
                self.assertAlmostEqual(eq, int(solution), delta=1e-6, msg=problem)
                self.assertGreater(rate(Fraction(solution) - 1), 0, problem)
                self.assertLess(rate(Fraction(solution) + 1), 0, problem)
                self.assertGreater(int(self.search(r"P\(0\) = (\d+)", problem)[1]), 0)


class WasherBelow(_Base):
    name, variant = "calc_washer_volume", "ap_line_below_region"

    def test(self):
        for problem, solution in self.samples():
            f_tex, g_tex = self.search(r"graphs of \$y = ([^$]+)\$ and \$y = ([^$]+)\$", problem).groups()
            f, g = poly(f_tex), poly(g_tex)
            d = int(self.search(r"line \$y = -(\d+)\$", problem)[1])
            meet = bisect(lambda x: peval(f, x) - peval(g, x), 0.01, 20.0)
            value = math.pi * integrate(lambda x: (peval(f, x) + d) ** 2 - (peval(g, x) + d) ** 2, 0, meet, 4)
            self.close(solution, value, problem)


class ArcFromDerivative(_Base):
    name, variant = "calc_arc_length", "ap_from_derivative"

    def test(self):
        for problem, solution in self.samples():
            g = poly(self.search(r"f'\(x\) = \\sqrt\{(.+?)\}\$", problem)[1])
            lo, hi = map(int, self.search(r"from \$x = (\d+)\$ to \$x = (\d+)\$", problem).groups())
            self.assertTrue(all(peval(g, lo + (hi - lo) * i / 50) >= 0 for i in range(51)), problem)
            self.close(solution, integrate(lambda x: math.sqrt(1 + peval(g, x)), lo, hi, 20), problem, 1e-6)


class ParametricTable(_Base):
    name, variant = "calc_parametric_derivative", "ap_rates_from_table"

    def test(self):
        for problem, solution in self.samples():
            (ts, xs), (ts2, ys) = tables(problem)
            self.assertEqual(ts, ts2)
            t0 = self.search(r"at time \$t = (\d+)\$", problem)[1]
            i = ts.index(t0)
            self.assertEqual(Fraction(solution), Fraction(int(ys[i]), int(xs[i])), problem)


class VectorDistance(_Base):
    name, variant = "calc_vector_motion", "ap_distance_from_velocity"

    def test(self):
        for problem, solution in self.samples():
            xt, yt = self.search(r"\\langle (.+?), (.+?) \\rangle", problem).groups()
            vx, vy = poly(xt, "t"), poly(yt, "t")
            T = int(self.search(r"0 \\le t \\le (\d+)\$", problem)[1])
            value = integrate(lambda t: math.hypot(peval(vx, t), peval(vy, t)), 0, T, 60)
            self.close(solution, value, problem)


class PolarFirstQuadrant(_Base):
    name, variant = "calc_polar_calculus", "ap_first_quadrant_region"

    def test(self):
        trig = {r"\cos\theta": math.cos, r"\sin\theta": math.sin, r"\sin(2\theta)": lambda t: math.sin(2 * t)}
        for problem, solution in self.samples():
            a, sign, b, func = self.search(r"\$r = (\d+) ([+-]) (\d*)(\\cos\\theta|\\sin\\theta|\\sin\(2\\theta\))\$",
                                           problem).groups()
            b = int(b or 1) * (-1 if sign == "-" else 1)
            r = lambda t: int(a) + b * trig[func](t)  # noqa: E731
            self.assertTrue(all(r(math.pi / 2 * i / 50) > 0 for i in range(51)), problem)
            self.close(solution, 0.5 * integrate(lambda t: r(t) ** 2, 0, math.pi / 2, 20), problem)


class GeometricShifted(_Base):
    name, variant = "calc_geometric_series", "ap_shifted_index"

    def test(self):
        for problem, solution in self.samples():
            k, top, q, shift = self.search(r"\\sum_\{n=(\d)\}\^\{\\infty\} \\frac\{(.+?)\}\{(\d+)\^\{n( \+ 1)?\}\}", problem).groups()
            k, q, s = int(k), int(q), 1 if shift else 0
            m = re.fullmatch(r"(?:(\d+)(?:\\cdot )?)?(?:\(?(-?\d+)\)?\^\{n\})?", top)
            self.assertIsNotNone(m, top)
            c = int(m[1] or 1)
            p = int(m[2]) if m[2] else 1
            terms = [Fraction(c * p ** n, q ** (n + s)) for n in range(k, k + 6)]
            if abs(p) >= q:
                self.assertEqual(solution, "diverges", problem)
                self.assertTrue(all(abs(t) >= abs(terms[0]) for t in terms), problem)
                continue
            partial = sum(c * (p / q) ** n / q ** s for n in range(k, k + 2000))
            self.close(solution, partial, problem, 1e-9)


class PSeriesParameter(_Base):
    name, variant = "calc_series_convergence", "ap_p_series_parameter"

    def test(self):
        for problem, solution in self.samples():
            term = self.search(r"\\sum_\{n=1\}\^\{\\infty\} (\\frac\{[^$]+\})\$", problem)[1]
            m = re.fullmatch(r"\\frac\{(1|n\^\{(\d+)\})\}\{n\^\{(\d*)p(?: - (\d+))?\}\}", term)
            self.assertIsNotNone(m, term)
            top = int(m[2] or 0)
            k, a = int(m[3] or 1), int(m[4] or 0)
            exponent = lambda p: k * p - a - top  # noqa: E731 - the power of n in the denominator
            bound = Fraction(self.search(r"^p > (\d+(?:/\d+)?)$", solution)[1])
            # The series is a p-series in that exponent: it converges exactly when the exponent is above 1.
            self.assertEqual(exponent(bound), 1, problem)
            self.assertGreater(exponent(bound + Fraction(1, 1000)), 1)
            self.assertLess(exponent(bound - Fraction(1, 1000)), 1)


class RadiusTwist(_Base):
    name, variant = "calc_radius_of_convergence", "ap_ratio_test_twist"

    def test(self):
        N = 10 ** 7
        for problem, solution in self.samples():
            even = re.search(r"\^\{2n\}\}\{\(n \+ 1\)(\d+)\^\{n\}\}", problem)
            if even:
                b = int(even[1])
                # Coefficient of (x - c)^(2n) is 1/((n+1) b^n); radius = lim |coef|^(-1/(2n)).
                log_radius = (math.log(N + 1) + N * math.log(b)) / (2 * N)
            else:
                k, b = self.search(r"\((\d)x(?: [+-] \d+)?\)\^\{n\}\}\{n(?:\\cdot (\d+)\^\{n\})?\}", problem).groups()
                k, b = int(k), int(b or 1)
                # (kx - c)^n = k^n (x - c/k)^n, so the coefficient is k^n / (n b^n).
                log_radius = (math.log(N) + N * math.log(b) - N * math.log(k)) / N
            self.close(solution, math.exp(log_radius), problem, 1e-4)


class TaylorError(_Base):
    name, variant = "calc_series_error_bound", "ap_taylor_polynomial_error"

    def test(self):
        for problem, solution in self.samples():
            d, sq, b = self.search(r"\(n \+ (\d)\)(\^\{2\})?(?:\\cdot (\d)\^\{n\})?\}\$", problem).groups()
            d, power, b = int(d), 2 if sq else 1, int(b or 1)
            k = int(self.search(r"degree-(\d) Taylor", problem)[1])
            x0 = frac(self.search(r"\|P_\{\d\}\((.+?)\) - f", problem)[1])
            radius = int(self.search(r"\$\|x\| < (\d)\$", problem)[1])
            self.assertEqual(radius, b)
            self.assertLess(x0, b)
            term = lambda n: Fraction((-1) ** n) * x0 ** n / (Fraction(n + d) ** power * b ** n)  # noqa: E731
            # Alternating with decreasing magnitudes, so the bound is the first omitted term ...
            self.assertTrue(all(abs(term(n + 1)) < abs(term(n)) for n in range(0, 30)))
            bound = Fraction(solution)
            self.assertEqual(bound, abs(term(k + 1)), problem)
            # ... and it really bounds the error.
            f = sum(float(term(n)) for n in range(0, 400))
            P = sum(float(term(n)) for n in range(0, k + 1))
            self.assertLessEqual(abs(P - f), float(bound) + 1e-15, problem)


# ------------------------------------ round 2 ------------------------------------

def tex_fn(tex, var="t"):
    """A LaTeX expression (fractions, powers, sin/cos/arctan, e^) as a Python function of `var`."""
    from myapp.tests.test_ap_style_calc_limits_apps_math import NAMES, py

    code = compile(py(tex.replace(r"\arctan", "ATAN")), "<tex>", "eval")
    names = {**NAMES, "ATAN": math.atan}
    return lambda v: eval(code, {"__builtins__": {}}, {**names, var: v})  # noqa: S307 - test-only input


_HEIGHT_FACTORS = {"half its base": 0.5, "twice its base": 2, "three times its base": 3, "one third of its base": 1 / 3}


def sign_changes(f, lo, hi, n=4000):
    """The points in (lo, hi) where f changes sign, located on a fine grid and rounded to 1e-6."""
    xs = [lo + (hi - lo) * i / n for i in range(n + 1)]
    out = []
    for a, b in zip(xs, xs[1:]):
        if f(a) * f(b) < 0:
            out.append(round(bisect(f, a, b), 6))
    return out


class RectangleCrossSections(_Base):
    name, variant = "calc_volume_revolution", "ap_rectangle_cross_sections"

    def test(self):
        for problem, solution in self.samples():
            f = poly(self.search(r"\$f\(x\) = ([^$]+)\$", problem)[1])
            g_m = re.search(r"\$g\(x\) = ([^$]+)\$", problem)
            g = poly(g_m[1]) if g_m else {}
            base = lambda x: peval(f, x) - peval(g, x)  # noqa: E731
            ends = re.search(r"from \$x = " + INT + r"\$ to \$x = " + INT + r"\$", problem)
            if ends:
                a, b = int(ends[1]), int(ends[2])
            else:
                roots = sign_changes(base, -20.00037, 20.00041)
                self.assertEqual(len(roots), 2, problem)
                a, b = roots
            self.assertGreater(base((a + b) / 2), 0, problem)
            if "with height $x$" in problem:
                area = lambda x: x * base(x)  # noqa: E731
                self.assertGreaterEqual(a, 0, problem)
            else:
                words = self.search(r"height equal to (.*?) in region", problem)[1]
                k = _HEIGHT_FACTORS[words]
                area = lambda x: k * base(x) ** 2  # noqa: E731
            want = integrate(area, a, b)
            self.close(solution, want, problem, 1e-6 * max(1, want))


class OppositeDirections(_Base):
    name, variant = "calc_particle_motion", "ap_opposite_directions"

    def test(self):
        for problem, solution in self.samples():
            x_h = poly(self.search(r"x_H\(t\) = ([^$]+)\$", problem)[1], "t")
            v_j = tex_fn(self.search(r"v_J\(t\) = ([^$]+)\$", problem)[1])
            T = int(self.search(r"for \$0 < t < (\d+)\$", problem)[1])
            v_h = lambda t: (peval(x_h, t + 1e-6) - peval(x_h, t - 1e-6)) / 2e-6  # noqa: E731
            # March through (0, T) on a fine grid; collect maximal runs where the velocities have opposite signs.
            runs, start, n = [], None, 2000
            for i in range(n):
                t = T * (i + 0.5) / n
                opposite = v_h(t) * v_j(t) < 0
                if opposite and start is None:
                    start = T * i / n
                if not opposite and start is not None:
                    runs.append((start, T * i / n))
                    start = None
            if start is not None:
                runs.append((start, T))
            want = [(round(lo), round(hi)) for lo, hi in runs]
            self.assertTrue(all(abs(lo - a) < 0.01 and abs(hi - b) < 0.01 for (lo, hi), (a, b) in zip(runs, want)))
            self.assertEqual(parse_union(solution), want, problem)


class InflectionFromGraph(_Base):
    name, variant = "calc_ftc_derivative", "ap_inflection_from_graph"

    def test(self):
        for problem, solution in self.samples():
            pts = points(problem)
            L, R = pts[0][0], pts[-1][0]
            self.assertIn(f"${L} < x < {R}$", problem)
            # g'' = f'; sample the slope of f on both sides of every candidate x.
            want = []
            for x in range(L + 1, R):
                left = interp(pts, x) - interp(pts, x - 0.25)
                right = interp(pts, x + 0.25) - interp(pts, x)
                if left * right < 0:
                    want.append(x)
            self.assertTrue(want, problem)
            self.assertEqual([int(v) for v in solution.split(",")], want, problem)


class ModelAverage(_Base):
    name, variant = "calc_average_value", "ap_model_average"

    def test(self):
        for problem, solution in self.samples():
            W = tex_fn(self.search(r"W\(t\) = ([^$]+)\$ models", problem)[1])
            T = int(self.search(r"time interval \$0 \\le t \\le (\d+)\$", problem)[1])
            want = integrate(W, 0, T, 400) / T
            self.close(solution, want, problem)
            self.assertEqual(len(solution.split(".")[-1]) <= 3, True, solution)
            if re.search(r"\\(sin|cos|arctan)", problem):
                self.assertIn("radian mode", problem)
