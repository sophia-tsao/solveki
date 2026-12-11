"""Math-correctness tests for the AP-style AP Calculus variants (ap_style_calc_ab.py).

Each test forces one variant, parses the problem text, recomputes the answer
independently (numerical calculus, local linear models built from the table
values, or brute force), and checks the served solution, over 2000 seeded
samples.
"""
import math
import random
import re
from fractions import Fraction

from django.test import SimpleTestCase

from myapp.generators import LOCAL_GENERATORS
from myapp.generators import ap_style_calc_ab  # noqa: F401 - attaches the variants
from myapp.tests.test_prealgebra_variants_math import INT, frac, parse_line

SAMPLES = 2000
TOL = 0.0005 + 1e-9
_FUNCS = {"L": math.log, "S": math.sin, "C": math.cos, "Q": math.sqrt, "pi": math.pi, "e": math.e}


def py(tex):
    """A Python expression from the LaTeX the generators write (polynomials, fractions, ln, sin, sqrt, pi)."""
    e = tex.replace(r"\left", "").replace(r"\right", "").replace(r"\,", "")
    e = re.sub(r"\\ln (\d+)", r"L(\1)", e)
    e = e.replace(r"\ln x", "L(x)").replace(r"\sin t", "S(t)").replace(r"\cos t", "C(t)")
    e = e.replace(r"\ln", "L").replace(r"\sin", "S").replace(r"\cos", "C").replace(r"\pi", "(pi)")
    e = e.replace(" ", "")
    e = re.sub(r"\^\{([^{}]+)\}", r"**(\1)", e)
    e = re.sub(r"\\sqrt\{([^{}]+)\}", r"Q(\1)", e)
    while True:
        new = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"((\1)/(\2))", e)
        if new == e:
            break
        e = new
    assert "\\" not in e and "{" not in e, (tex, e)
    # Implicit multiplication: 3x, 2(x + 1), )(, xy, 4L(x).
    e = re.sub(r"(?<=[\dxyt)])(?=[xyt(LSCQ])", "*", e)
    return e


def fn(tex, *names):
    expr = py(tex)
    return lambda *vals: eval(expr, dict(_FUNCS), dict(zip(names, vals)))  # noqa: S307 - test-only input


def deriv(f, x, h=1e-5):
    return (f(x + h) - f(x - h)) / (2 * h)


def second(f, x, h=1e-3):
    return (f(x + h) - 2 * f(x) + f(x - h)) / (h * h)


def simpson(f, a, b, n=200):
    """Simpson's rule (exact for cubics)."""
    h = (b - a) / n
    s = f(a) + f(b)
    for i in range(1, n):
        s += (4 if i % 2 else 2) * f(a + i * h)
    return s * h / 3


def grid(problem):
    """{row label: [ints]} of the problem's AP "selected values" table."""
    body = re.search(r"\\begin\{array\}\{[^}]*\}(.*?)\\end\{array\}", problem).group(1)
    rows = [r.split("&") for r in body.split(r"\\ \hline")]
    return {r[0].strip(): [int(v) for v in r[1:]] for r in rows}


def at(table, key, x):
    return dict(zip(table["x"], table[key]))[x]


def pi_value(tex):
    """A served multiple of pi (``\\frac{5\\pi}{6}``, ``\\pi``) as a float."""
    return eval(py(tex), dict(_FUNCS))  # noqa: S307


# A brace-balanced group, one level deep: "x^{2} + 3".
BR = r"((?:[^{}]|\{[^{}]*\})*)"


class _Base(SimpleTestCase):
    name = variant = None

    def samples(self):
        random.seed(0)
        gen = LOCAL_GENERATORS[self.name]
        for _ in range(SAMPLES):
            out = gen(variant=self.variant)
            yield out[0], out[1].replace("$", "").strip()

    def search(self, pattern, problem):
        m = re.search(pattern, problem)
        self.assertIsNotNone(m, problem)
        return m

    def close(self, solution, value, problem, tol=TOL):
        self.assertAlmostEqual(float(frac(solution)), float(value), delta=tol, msg=problem)


# --- Library-backed topics ------------------------------------------------------------------

class PowerNegativeExponent(_Base):
    name, variant = "power_rule_differentiation", "ap_negative_exponent_at_point"

    def test(self):
        for problem, solution in self.samples():
            f_tex, x0 = self.search(r"f\(x\) = ([^$]+)\$\. What is the value of \$f'\(" + INT, problem).groups()
            self.assertIn(r"\frac", f_tex)
            f = fn(f_tex, "x")
            self.assertAlmostEqual(deriv(f, int(x0)), int(solution), delta=1e-4, msg=problem)


class PowerIntegrationRate(_Base):
    name, variant = "power_rule_integration", "ap_rate_in_context"

    def test(self):
        for problem, solution in self.samples():
            rate = fn(self.search(r"R\(t\) = ([^$]+)\$", problem)[1], "t")
            t1, w1 = map(int, self.search(r"At time \$t = (\d+)\$, [^$]+\$(\d+)\$", problem).groups())
            t2 = int(self.search(r"at time \$t = (\d+)\$\?", problem)[1])
            self.assertGreater(t2, t1)
            self.assertAlmostEqual(int(solution), w1 + simpson(rate, t1, t2), delta=1e-6, msg=problem)


class DefiniteDisplacementDistance(_Base):
    name, variant = "definite_integral", "ap_displacement_or_distance"

    def test(self):
        for problem, solution in self.samples():
            v = fn(self.search(r"v\(t\) = ([^$]+)\$", problem)[1], "t")
            ask = self.search(r"What is the (displacement|total distance traveled)", problem)[1]
            a, b = map(int, self.search(r"interval \$(\d+) \\le t \\le (\d+)\$", problem).groups())
            # Split at every integer: the velocity's sign change is at one, so |v| is smooth on each piece.
            if ask == "displacement":
                want = simpson(v, a, b)
            else:
                want = sum(simpson(lambda t: abs(v(t)), k, k + 1) for k in range(a, b))
                self.assertNotAlmostEqual(want, abs(simpson(v, a, b)), delta=1e-6, msg=problem)
            self.close(solution, want, problem, tol=1e-6)


class TrigSpringVelocity(_Base):
    name, variant = "trig_differentiation", "ap_spring_velocity"

    def test(self):
        for problem, solution in self.samples():
            s_tex = self.search(r"s\(t\) = ([^$]+)\$", problem)[1]
            t = pi_value(self.search(r"at time \$t = ([^$]+)\$\?", problem)[1])
            self.close(solution, deriv(fn(s_tex, "t"), t), problem)


# --- Limits -----------------------------------------------------------------------------

class LimitPiecewiseTrap(_Base):
    name, variant = "calc_limit_rational", "ap_piecewise_value_trap"

    def test(self):
        for problem, solution in self.samples():
            n_tex, d_tex, a, k, a2 = self.search(
                r"\\begin\{cases\} \\frac\{" + BR + r"\}\{" + BR + r"\} & \\text\{for \} x \\ne " + INT
                + r" \\\\ " + INT + r" & \\text\{for \} x = " + INT, problem).groups()
            self.assertEqual(a, a2)
            N, D = fn(n_tex, "x"), fn(d_tex, "x")
            a = int(a)
            self.assertAlmostEqual(N(a), 0, delta=1e-9)
            self.assertAlmostEqual(D(a), 0, delta=1e-9)
            h = 1e-6
            near = (N(a + h) / D(a + h) + N(a - h) / D(a - h)) / 2
            self.close(solution, near, problem, tol=1e-5)
            self.assertNotEqual(frac(solution), int(k), problem)


class ConjugateRadicalDenominator(_Base):
    name, variant = "calc_limit_conjugate", "ap_radical_in_denominator"

    def test(self):
        for problem, solution in self.samples():
            expr = self.search(r"\\lim_\{x \\to 0\} (\\frac.*)\$\?", problem)[1]
            f = fn(expr, "x")
            h = 1e-5
            self.close(solution, (f(h) + f(-h)) / 2, problem, tol=1e-5)


# --- Derivative rules ----------------------------------------------------------------------

class PolynomialParallelTangents(_Base):
    name, variant = "calc_derivative_polynomial", "ap_parallel_tangents"

    def test(self):
        for problem, solution in self.samples():
            f = fn(self.search(r"f\(x\) = ([^$]+)\$", problem)[1], "x")
            line = self.search(r"parallel to the line \$y = ([^$]+)\$", problem)[1]
            m = deriv(fn(line, "x"), 0)
            hits = [x for x in range(-30, 31) if abs(deriv(f, x) - m) < 1e-4]
            # f' - m is a quadratic, so two integer roots are all of them.
            self.assertEqual(len(hits), 2, problem)
            self.assertEqual(solution, ", ".join(map(str, hits)), problem)


class _TableBase(_Base):
    """A local linear model of f with the table's value and derivative at a point."""

    def model(self, table, x0, f="f(x)", fp="f'(x)"):
        y0, s0 = at(table, f, x0), at(table, fp, x0)
        return lambda x: y0 + s0 * (x - x0)


class ProductExplicitTimesTable(_TableBase):
    name, variant = "calc_product_rule", "ap_explicit_times_table"

    def test(self):
        for problem, solution in self.samples():
            table = grid(problem)
            p_tex, a = self.search(r"h\(x\) = ([^$]*)f\(x\)\$\. What is the value of \$h'\(" + INT, problem).groups()
            a = int(a)
            p, f = fn(p_tex, "x"), self.model(table, a)
            self.assertAlmostEqual(deriv(lambda x: p(x) * f(x), a), int(solution), delta=1e-4, msg=problem)


class QuotientExplicitAndTable(_TableBase):
    name, variant = "calc_quotient_rule", "ap_explicit_and_table"

    def test(self):
        for problem, solution in self.samples():
            table = grid(problem)
            top, bottom, a = self.search(r"k\(x\) = \\frac\{" + BR + r"\}\{" + BR + r"\}\$\. What is the value of "
                                         r"\$k'\(" + INT, problem).groups()
            a = int(a)
            f = self.model(table, a)
            part = {t: (f if t == "f(x)" else fn(t, "x")) for t in (top, bottom)}
            self.assertIn("f(x)", (top, bottom))
            k = lambda x: part[top](x) / part[bottom](x)  # noqa: E731
            self.close(solution, deriv(k, a, 1e-6), problem, tol=1e-5)


class ChainTableComposite(_TableBase):
    name, variant = "calc_chain_rule", "ap_table_composite"

    def test(self):
        for problem, solution in self.samples():
            table = grid(problem)
            h_tex, a = self.search(r"h\(x\) = ([^$]+)\$\. What is the value of \$h'\(" + INT, problem).groups()
            a = int(a)
            power = re.fullmatch(r"\\left\(f\(x\)\\right\)\^\{(\d)\}", h_tex)
            if power:
                f = self.model(table, a)
                h = lambda x: f(x) ** int(power[1])  # noqa: E731
            else:
                u = fn(re.fullmatch(r"f\\left\((.*)\\right\)", h_tex)[1], "x")
                ua = round(u(a))
                f = self.model(table, ua)
                h = lambda x: f(u(x))  # noqa: E731
            self.assertAlmostEqual(deriv(h, a), int(solution), delta=1e-4, msg=problem)


class ExpLogOfTable(_TableBase):
    name, variant = "calc_derivative_exp_log_trig", "ap_exp_or_log_of_table"

    def test(self):
        for problem, solution in self.samples():
            table = grid(problem)
            h_tex, a = self.search(r"h\(x\) = ([^$]+)\$\. What is the value of \$h'\(" + INT, problem).groups()
            a = int(a)
            g = self.model(table, a, "g(x)", "g'(x)")
            outer = math.exp if h_tex == "e^{g(x)}" else math.log
            self.assertIn(h_tex, ("e^{g(x)}", r"\ln\left(g(x)\right)"))
            self.close(solution, deriv(lambda x: outer(g(x)), a, 1e-6), problem)


class SecondDerivativeLogPower(_Base):
    name, variant = "calc_higher_order_derivative", "ap_second_derivative_log_power"

    def test(self):
        for problem, solution in self.samples():
            y_tex, x0 = self.search(r"If \$y = ([^$]+)\$, .* at \$x = " + INT, problem).groups()
            self.close(solution, second(fn(y_tex, "x"), int(x0)), problem, tol=1e-4)


class TangentXIntercept(_TableBase):
    name, variant = "calc_tangent_line", "ap_tangent_x_intercept"

    def test(self):
        for problem, solution in self.samples():
            table = grid(problem)
            a = int(self.search(r"graph of \$f\$ at \$x = " + INT, problem)[1])
            line = self.model(table, a)
            # Bisect for the zero of the tangent line.
            lo, hi = -1000.0, 1000.0
            sign = line(hi) > 0
            for _ in range(200):
                mid = (lo + hi) / 2
                if (line(mid) > 0) == sign:
                    hi = mid
                else:
                    lo = mid
            self.close(solution, lo, problem, tol=1e-6)


# --- Applications of derivatives -----------------------------------------------------------

class ExtremaFprimeGraph(_Base):
    name, variant = "calc_extrema", "ap_fprime_graph_in_words"

    def test(self):
        for problem, solution in self.samples():
            pts = [(int(x), int(y)) for x, y in re.findall(r"\$\((-?\d+), (-?\d+)\)\$", problem)]
            word = self.search(r"relative (maximum|minimum)\?", problem)[1]
            xs = [x for x, _ in pts]

            def fprime(x):
                for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                    if x1 <= x <= x2:
                        return y1 + (y2 - y1) * (x - x1) / (x2 - x1)

            # Scan a fine grid for sign changes of f' (+ to - is a max, - to + a min).
            found = []
            step = 1 / 64
            for i in range(int((xs[-1] - xs[0]) / step) - 1):
                left, right = xs[0] + i * step + step / 3, xs[0] + (i + 1) * step + step / 3
                if right >= xs[-1]:
                    break
                fl, fr = fprime(left), fprime(right)
                if (word == "maximum" and fl > 0 > fr) or (word == "minimum" and fl < 0 < fr):
                    found.append((left + right) / 2)
            self.assertEqual(len(found), 1, problem)
            self.close(solution, found[0], problem, tol=step)


class InflectionFactoredSecondDerivative(_Base):
    name, variant = "calc_inflection_point", "ap_factored_second_derivative"

    def test(self):
        for problem, solution in self.samples():
            f2 = fn(self.search(r"f''\(x\) = ([^$]+)\$", problem)[1], "x")
            hits = [c for c in range(-12, 13) if f2(c - 0.01) * f2(c + 0.01) < 0]
            self.assertEqual(solution, ", ".join(map(str, hits)), problem)


class ImplicitTangentLine(_Base):
    name, variant = "calc_implicit_differentiation", "ap_tangent_line_to_curve"

    def test(self):
        for problem, solution in self.samples():
            lhs, k = self.search(r"curve given by \$([^$=]+) = " + INT + r"\$", problem).groups()
            x0, y0 = map(int, self.search(r"The point \$\(" + INT + ", " + INT + r"\)\$", problem).groups())
            F = fn(lhs, "x", "y")
            self.assertAlmostEqual(F(x0, y0), int(k), delta=1e-9, msg=problem)

            def y_at(x):
                # Newton's method on F(x, y) = k, starting at the given point.
                y = float(y0)
                for _ in range(50):
                    dy = (F(x, y + 1e-7) - F(x, y - 1e-7)) / 2e-7
                    y -= (F(x, y) - int(k)) / dy
                return y
            h = 1e-5
            slope = (y_at(x0 + h) - y_at(x0 - h)) / (2 * h)
            flat = re.fullmatch(r"y = (-?[\d/]+)", solution)
            m, b = (Fraction(0), Fraction(flat[1])) if flat else parse_line(solution)
            self.assertAlmostEqual(float(m), slope, delta=1e-5, msg=problem)
            self.assertEqual(m * x0 + b, y0, problem)


class LhopitalTable(_TableBase):
    name, variant = "calc_lhopital", "ap_table_zero_over_zero"

    def test(self):
        for problem, solution in self.samples():
            table = grid(problem)
            a = int(self.search(r"\\lim_\{x \\to " + INT, problem)[1])
            self.assertEqual((at(table, "f(x)", a), at(table, "g(x)", a)), (0, 0), problem)
            f, g = self.model(table, a), self.model(table, a, "g(x)", "g'(x)")
            self.close(solution, f(a + 1e-6) / g(a + 1e-6), problem, tol=1e-6)


class DefinitionRecognizeTranscendental(_Base):
    name, variant = "calc_limit_definition_derivative", "ap_recognize_transcendental"

    def test(self):
        for problem, solution in self.samples():
            expr = self.search(r"\\lim_\{h \\to 0\} (\\frac.*)\$\?", problem)[1]
            q = fn(expr, "h")
            h = 1e-5
            self.close(solution, (q(h) + q(-h)) / 2, problem)


class RelatedRatesParticleOnCurve(_Base):
    name, variant = "calc_related_rates", "ap_particle_on_curve"

    def test(self):
        for problem, solution in self.samples():
            y = fn(self.search(r"curve \$y = ([^$]+)\$", problem)[1], "x")
            given, rate = self.search(r"\\frac\{d([xy])\}\{dt\} = " + INT + r"\$ units per second", problem).groups()
            x0 = int(self.search(r"instant when \$x = " + INT, problem)[1])
            slope = deriv(y, x0)
            want = slope * int(rate) if given == "x" else int(rate) / slope
            self.close(solution, want, problem, tol=1e-6)


class RelatedRatesImplicitCurve(_Base):
    name, variant = "calc_related_rates", "ap_implicit_curve_rates"

    def test(self):
        for problem, solution in self.samples():
            lhs, K = self.search(r"defined by the equation \$(.*?) = " + INT + r"\$", problem).groups()
            F = fn(lhs, "x", "y")
            x0, y0 = map(int, self.search(r"point \$\(" + INT + ", " + INT + r"\)\$", problem).groups())
            self.assertAlmostEqual(F(x0, y0), int(K), delta=1e-9, msg=problem)
            worded = re.search(r"the \$([xy])\$-coordinate of the particle's position is (increasing|decreasing) at "
                               r"a rate of \$(\d+)\$", problem)
            if worded:
                given, rate = worded[1], int(worded[3]) * (1 if worded[2] == "increasing" else -1)
            else:
                given, rate = self.search(r"\\frac\{d([xy])\}\{dt\} = " + INT + r"\$ units", problem).groups()
                rate = int(rate)
            # Move along the curve: F(x(t), y(t)) stays K, so F_x x' + F_y y' = 0.
            Fx = deriv(lambda u: F(u, y0), x0)
            Fy = deriv(lambda v: F(x0, v), y0)
            want = -Fx * rate / Fy if given == "x" else -Fy * rate / Fx
            self.close(solution, want, problem, tol=1e-6 * max(1, abs(want)))


class MvtExponentialModel(_Base):
    name, variant = "calc_mvt_find_c", "ap_exponential_model"

    def test(self):
        for problem, solution in self.samples():
            A, B, k = self.search(r"\(t\) = (?:(\d+) \+ )?(\d+)e\^\{(-?[\d.]+)t\}\$", problem).groups()
            A, B, k = int(A or 0), int(B), float(k)
            a, b = map(int, self.search(r"with \$(\d+) < c < (\d+)\$", problem).groups())
            model = lambda t: A + B * math.exp(k * t)  # noqa: E731
            avg = (model(b) - model(a)) / (b - a)
            # The model's derivative is monotonic, so bisect for where it equals the average rate.
            lo, hi = float(a), float(b)
            g = lambda t: deriv(model, t, 1e-6) - avg  # noqa: E731
            self.assertLess(g(lo) * g(hi), 0, problem)
            for _ in range(100):
                mid = (lo + hi) / 2
                if g(lo) * g(mid) <= 0:
                    hi = mid
                else:
                    lo = mid
            self.close(solution, lo, problem)
