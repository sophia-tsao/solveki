"""Math-correctness tests for the AP Calculus BC generators (calculus_bc.py).

Each test forces one variant, parses the problem text, recomputes the answer
independently (its own polynomial arithmetic, numerical calculus, shoelace
areas, brute force, or the convergence theorems applied to the parsed series),
and checks the served solution. A few acceptance tests check that realistic
alternate typings are graded correct and a wrong one isn't.
"""
import math
import random
import re
from fractions import Fraction
from types import SimpleNamespace

from django.test import SimpleTestCase

from myapp.answers import answer_matches
from myapp.generators import LOCAL_GENERATORS
from myapp.generators import calculus_bc  # noqa: F401 - registers the generators
from myapp.views.problems import _make_problem_for_topic

SAMPLES = 2000
TOL = 0.0005 + 1e-9
MAX_DENOMINATOR = 2000  # answers stay short fractions
INT = r"(-?\d+)"
NUM = r"(-?\d+(?:\.\d+)?)"


# --- parsing helpers ------------------------------------------------------------------------

def frac(text):
    """A typed or LaTeX number as a Fraction: '3/4', '-2', '0.25', '-\\frac{3}{4}'."""
    text = text.replace("$", "").strip()
    m = re.fullmatch(r"(-?)\\frac\{(\d+)\}\{(\d+)\}", text)
    if m:
        value = Fraction(int(m[2]), int(m[3]))
        return -value if m[1] else value
    return Fraction(text)


def poly(text, var="t"):
    """Exact {exponent: coefficient} of a LaTeX polynomial like '-\\frac{3}{2}t^{2} + 3t - 1'."""
    t = text.replace(" ", "")
    out, used = {}, 0
    pattern = r"([+-]?)(?:\\frac\{(\d+)\}\{(\d+)\}|(\d+))?(" + var + r")?(?:\^\{(\d+)\})?"
    for m in re.finditer(pattern, t):
        if m[2] is None and m[4] is None and m[5] is None:
            continue
        used += len(m[0])
        coef = Fraction(int(m[2]), int(m[3])) if m[2] else Fraction(int(m[4])) if m[4] else Fraction(1)
        if m[1] == "-":
            coef = -coef
        exp = (int(m[6]) if m[6] else 1) if m[5] else 0
        out[exp] = out.get(exp, 0) + coef
    assert used == len(t), text
    return out


def ev(p, x):
    return sum(c * x ** e for e, c in p.items())


def d(p):
    return {e - 1: c * e for e, c in p.items() if e}


def integral(p, a, b):
    anti = {e + 1: c / (e + 1) for e, c in p.items()}
    return ev(anti, Fraction(b)) - ev(anti, Fraction(a))


def fev(p):
    """A fast float evaluator for an exact polynomial."""
    items = [(e, float(c)) for e, c in p.items()]
    return lambda x: sum(c * x ** e for e, c in items)


def simpson(f, a, b, n=400):
    h = (b - a) / n
    s = f(a) + f(b)
    for i in range(1, n):
        s += (4 if i % 2 else 2) * f(a + i * h)
    return s * h / 3


def pair(text):
    m = re.fullmatch(r"\((-?[\d/]+), (-?[\d/]+)\)", text)
    assert m, text
    return Fraction(m[1]), Fraction(m[2])


def angle(text):
    """A LaTeX multiple of pi: '0', '\\pi', '\\frac{\\pi}{6}', '\\frac{3\\pi}{4}'."""
    if text == "0":
        return 0.0
    if text == r"\pi":
        return math.pi
    m = re.fullmatch(r"\\frac\{(\d*)\\pi\}\{(\d+)\}", text)
    assert m, text
    return int(m[1] or 1) * math.pi / int(m[2])


def polar(r_tex):
    """A callable r(theta) from LaTeX such as '2 - 3\\cos\\theta' or '-\\sin(2\\theta)'."""
    expr = r_tex.replace(" ", "")
    expr = re.sub(r"\\(sin|cos)\((\d+)\\theta\)", r"math.\1(\2*th)", expr)
    expr = re.sub(r"\\(sin|cos)\\theta", r"math.\1(th)", expr)
    expr = re.sub(r"(\d)math", r"\1*math", expr)
    return eval(f"lambda th: {expr}", {"math": math})  # noqa: S307 - test-only, generated input


def shoelace(f, a, b, n=1000):
    """Area of the polar region traced from a to b, by the shoelace formula (Richardson-extrapolated)."""
    return (4 * _shoelace(f, a, b, 2 * n) - _shoelace(f, a, b, n)) / 3


def _shoelace(f, a, b, n):
    pts = [(f(a + (b - a) * i / n) * math.cos(a + (b - a) * i / n),
            f(a + (b - a) * i / n) * math.sin(a + (b - a) * i / n)) for i in range(n + 1)]
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))) / 2


def zero_near(f, start, direction):
    """The first zero of f from `start` in `direction` (+1/-1), by scanning then bisection."""
    step = 1e-3 * direction
    a = start + step * 1e-3
    fa = f(a)
    while True:
        b = a + step
        fb = f(b)
        if fa == 0 or fa * fb <= 0:
            break
        a, fa = b, fb
    lo, hi = a, b
    for _ in range(60):
        mid = (lo + hi) / 2
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


# --- log-magnitude of series terms built from simple factors --------------------------------

def log_factor(f, n):
    """log|factor| at n for the factors the generators use, plus its sign."""
    f = f.strip()
    if f in ("", "1"):
        return 0.0, 1
    if f == "(-1)^{n}":
        return 0.0, (-1) ** n
    if f == "(-1)^{n+1}":
        return 0.0, (-1) ** (n + 1)
    if f == "n":
        return math.log(n), 1
    if f == r"\sqrt{n}":
        return 0.5 * math.log(n), 1
    if f == "n!":
        return math.lgamma(n + 1), 1
    if f == "(2n)!":
        return math.lgamma(2 * n + 1), 1
    if f == "(n!)^{2}":
        return 2 * math.lgamma(n + 1), 1
    m = re.fullmatch(r"n\^\{(\d+)\}", f)
    if m:
        return int(m[1]) * math.log(n), 1
    m = re.fullmatch(r"(\d+)\^\{n\}", f)
    if m:
        return n * math.log(int(m[1])), 1
    m = re.fullmatch(r"(\d+)", f)
    if m:
        return math.log(int(m[1])), 1
    raise AssertionError(f"unknown factor {f!r}")


def log_product(text, n):
    total, sign = 0.0, 1
    for f in re.split(r"\s*\\cdot\s*|\\,", text):
        lg, sg = log_factor(f, n)
        total, sign = total + lg, sign * sg
    return total, sign


def log_term(tex, n):
    """log|a_n| and sign of a term '\\frac{A}{B}' or a bare product."""
    m = re.fullmatch(r"\\frac\{(.*)\}\{(.*)\}", tex)
    if m:
        (la, sa), (lb, sb) = log_product(m[1], n), log_product(m[2], n)
        return la - lb, sa * sb
    return log_product(tex, n)


class _Base(SimpleTestCase):
    name = variant = None
    count = SAMPLES

    def samples(self):
        random.seed(0)
        gen = LOCAL_GENERATORS[self.name]
        for _ in range(self.count):
            problem, solution, _steps, accepted = gen(variant=self.variant)
            yield problem, solution, accepted

    def search(self, pattern, problem):
        m = re.search(pattern, problem)
        self.assertIsNotNone(m, problem)
        return m

    def close(self, solution, value, problem, tol=TOL):
        self.assertAlmostEqual(float(frac(solution)), float(value), delta=tol, msg=problem)


# --- 1. Parametric derivatives --------------------------------------------------------------

def xy(problem):
    m = re.search(r"\$x\(t\) = ([^$]+)\$(?: and |, )\$y\(t\) = ([^$]+)\$", problem)
    return poly(m[1]), poly(m[2])


class ParametricSlope(_Base):
    name, variant = "calc_parametric_derivative", "classic"

    def test(self):
        for problem, solution, _ in self.samples():
            x, y = xy(problem)
            t0 = int(self.search(r"at \$t = " + INT, problem)[1])
            self.assertEqual(frac(solution), ev(d(y), t0) / ev(d(x), t0), problem)
            self.assertLessEqual(frac(solution).denominator, 60, problem)
            self.assertIn("fraction in the form a/b", problem)


class ParametricSecondDerivative(_Base):
    name, variant = "calc_parametric_derivative", "second_derivative"

    def test(self):
        for problem, solution, _ in self.samples():
            x, y = xy(problem)
            t0 = int(self.search(r"at \$t = " + INT, problem)[1])
            slope = lambda t: float(ev(d(y), t) / ev(d(x), t))  # noqa: E731
            h = 1e-4
            numeric = (slope(t0 + h) - slope(t0 - h)) / (2 * h) / float(ev(d(x), t0))
            self.assertLessEqual(frac(solution).denominator, MAX_DENOMINATOR, problem)
            self.assertAlmostEqual(float(frac(solution)), numeric, delta=1e-4 * max(1, abs(numeric)), msg=problem)


class ParametricArcLength(_Base):
    name, variant = "calc_parametric_derivative", "arc_length"

    def test(self):
        for problem, solution, _ in self.samples():
            x, y = xy(problem)
            t1, t2 = map(int, self.search(r"\$" + INT + r" \\le t \\le " + INT + r"\$", problem).groups())
            dx, dy = fev(d(x)), fev(d(y))
            speed = lambda t: math.hypot(dx(t), dy(t))  # noqa: E731
            self.close(solution, simpson(speed, t1, t2), problem, 1e-6)


class ParametricTangent(_Base):
    name, variant = "calc_parametric_derivative", "horizontal_vertical_tangent"

    def test(self):
        for problem, solution, _ in self.samples():
            x, y = xy(problem)
            kind = self.search(r"a (horizontal|vertical) tangent", problem)[1]
            zero, other = (y, x) if kind == "horizontal" else (x, y)
            ts = [Fraction(t, 2) for t in range(-40, 41) if ev(d(zero), Fraction(t, 2)) == 0]
            ts = [t for t in ts if ev(d(other), t) != 0]
            self.assertEqual(len(ts), 1, problem)
            self.assertEqual(pair(solution), (ev(x, ts[0]), ev(y, ts[0])), problem)


# --- 2. Vector motion -----------------------------------------------------------------------

def velocity(problem):
    m = re.search(r"\\langle (.+?), (.+?) \\rangle", problem)
    return poly(m[1]), poly(m[2])


class VectorSpeed(_Base):
    name, variant = "calc_vector_motion", "classic"

    def test(self):
        integers = 0
        for problem, solution, _ in self.samples():
            t0 = int(self.search(r"at \$t = " + INT, problem)[1])
            if "position" in problem:
                x, y = xy(problem)
                vx, vy = d(x), d(y)
            else:
                vx, vy = velocity(problem)
            speed = math.hypot(float(ev(vx, t0)), float(ev(vy, t0)))
            if float(speed).is_integer():
                integers += 1
                self.assertEqual(solution, str(int(speed)), problem)
            else:
                self.close(solution, speed, problem)
            self.assertIn("round it to the nearest thousandth", problem)
        self.assertGreater(integers, self.count // 4)


class VectorPosition(_Base):
    name, variant = "calc_vector_motion", "position"

    def test(self):
        for problem, solution, accepted in self.samples():
            vx, vy = velocity(problem)
            x0, y0 = map(int, self.search(r"is at \$\(" + INT + ", " + INT + r"\)\$", problem).groups())
            T = int(self.search(r"position at \$t = " + INT, problem)[1])
            X, Y = pair(solution)
            self.assertAlmostEqual(float(X), x0 + simpson(fev(vx), 0, T), delta=1e-7, msg=problem)
            self.assertAlmostEqual(float(Y), y0 + simpson(fev(vy), 0, T), delta=1e-7, msg=problem)
            self.assertIn("ordered pair", problem)


class VectorDisplacement(_Base):
    name, variant = "calc_vector_motion", "displacement"

    def test(self):
        for problem, solution, _ in self.samples():
            vx, vy = velocity(problem)
            a, b = map(int, self.search(r"from \$t = " + INT + r"\$ to \$t = " + INT, problem).groups())
            self.assertEqual(pair(solution), (integral(vx, a, b), integral(vy, a, b)), problem)


class VectorAcceleration(_Base):
    name, variant = "calc_vector_motion", "acceleration"

    def test(self):
        for problem, solution, _ in self.samples():
            t0 = int(self.search(r"at \$t = " + INT + r"\$\.", problem)[1])
            if "position" in problem:
                x, y = xy(problem)
                ax, ay = d(d(x)), d(d(y))
            else:
                vx, vy = velocity(problem)
                ax, ay = d(vx), d(vy)
            self.assertEqual(pair(solution), (ev(ax, t0), ev(ay, t0)), problem)


# --- 3. Polar ---------------------------------------------------------------------------------

def pi_alternative(text):
    """The value of an exact form like '25pi/16', '(9/4)pi' or '36π'."""
    t = text.replace("π", "pi").replace("*", "")
    m = re.fullmatch(r"\((\d+)/(\d+)\)pi", t) or re.fullmatch(r"\((\d+)pi\)/(\d+)", t)
    if m:
        return int(m[1]) * math.pi / int(m[2])
    m = re.fullmatch(r"(\d*)pi(?:/(\d+))?", t) or re.fullmatch(r"pi(\d+)()", t)
    assert m, text
    return int(m[1] or 1) * math.pi / int(m[2] or 1)


class PolarPetal(_Base):
    name, variant = "calc_polar_calculus", "classic"
    count = 800

    def test(self):
        for problem, solution, accepted in self.samples():
            r = polar(self.search(r"\$r = ([^$]+)\$", problem)[1])
            if abs(r(0)) < 1e-12:
                a, b = 0.0, zero_near(r, 0.0, 1)
            else:
                a, b = zero_near(r, 0.0, -1), zero_near(r, 0.0, 1)
            self.close(solution, shoelace(r, a, b), problem)
            self.assertIn("nearest thousandth", problem)
            for alt in accepted:
                self.close(solution, pi_alternative(alt), problem)


class PolarEnclosedArea(_Base):
    name, variant = "calc_polar_calculus", "enclosed_area"
    count = 800

    def test(self):
        for problem, solution, accepted in self.samples():
            r = polar(self.search(r"\$r = ([^$]+)\$", problem)[1])
            # A circle through the pole is traced once on [0, pi]; a limacon once on [0, 2pi].
            end = math.pi if "circle" in problem else 2 * math.pi
            if "circle" not in problem:
                self.assertTrue(all(r(2 * math.pi * i / 500) >= -1e-12 for i in range(500)), problem)
            self.close(solution, shoelace(r, 0.0, end), problem)
            for alt in accepted:
                self.close(solution, pi_alternative(alt), problem)


class PolarSlope(_Base):
    name, variant = "calc_polar_calculus", "slope"

    def test(self):
        for problem, solution, _ in self.samples():
            r = polar(self.search(r"curve \$r = ([^$]+)\$", problem)[1])
            th = angle(self.search(r"\\theta = ([^$]+)\$", problem)[1])
            x = lambda t: r(t) * math.cos(t)  # noqa: E731
            y = lambda t: r(t) * math.sin(t)  # noqa: E731
            h = 1e-6
            dx, dy = (x(th + h) - x(th - h)) / (2 * h), (y(th + h) - y(th - h)) / (2 * h)
            self.assertGreater(abs(dx), 1e-6, problem)
            self.close(solution, dy / dx, problem, TOL + 1e-5 * abs(dy / dx))


class PolarDrDtheta(_Base):
    name, variant = "calc_polar_calculus", "dr_dtheta"

    def test(self):
        for problem, solution, _ in self.samples():
            r = polar(self.search(r"curve \$r = ([^$]+)\$", problem)[1])
            th = angle(self.search(r"\\theta = ([^$]+)\$", problem)[1])
            h = 1e-6
            self.close(solution, (r(th + h) - r(th - h)) / (2 * h), problem, TOL + 1e-6)


# --- 4. Geometric series --------------------------------------------------------------------

class GeometricSum(_Base):
    name, variant = "calc_geometric_series", "classic"

    def test(self):
        diverged = 0
        for problem, solution, accepted in self.samples():
            m = self.search(r"\\sum_\{n=(\d)\}\^\{\\infty\} (-?\d*)(?:\\left\((.+?)\\right\)|\((-?\d+)\))\^\{(n|n-1)\}\$",
                            problem)
            start, coef, rfrac, rint, exp = m.groups()
            a = {"": 1, "-": -1}.get(coef, None) or int(coef)
            r = frac(rfrac) if rfrac else Fraction(int(rint))
            if abs(r) >= 1:
                diverged += 1
                self.assertEqual(solution, "diverges", problem)
                self.assertIn("divergent", accepted)
                continue
            shift = 1 if exp == "n-1" else 0
            total = sum(a * float(r) ** (n - shift) for n in range(int(start), 3000))
            self.assertAlmostEqual(float(frac(solution)), total, delta=1e-9, msg=problem)
        self.assertGreater(diverged, 0)


def interval_contains(text, x):
    """Whether x lies in a typed interval: '(a, b)', 'a <= x < b', '(-inf, inf)'."""
    if text == "(-inf, inf)":
        return True
    m = re.fullmatch(r"\((-?\d+), (-?\d+)\)", text)
    if m:
        return int(m[1]) < x < int(m[2])
    m = re.fullmatch(r"(-?\d+) (<=?) x (<=?) (-?\d+)", text)
    assert m, text
    lo, op1, op2, hi = int(m[1]), m[2], m[3], int(m[4])
    return (lo <= x if op1 == "<=" else lo < x) and (x <= hi if op2 == "<=" else x < hi)


def center(text):
    if text.startswith("x"):
        return 0
    m = re.search(r"\(x ([+-]) (\d+)\)", text)
    return int(m[2]) * (1 if m[1] == "-" else -1)


class GeometricInterval(_Base):
    name, variant = "calc_geometric_series", "interval_of_convergence"

    def test(self):
        for problem, solution, accepted in self.samples():
            m = self.search(r"\\frac\{(.+?)\^\{n\}\}\{(\d+)\^\{n\}\}", problem)
            c, k = center(m[1]), int(m[2])
            for i in range(-40, 41):
                x = c + Fraction(i, 4)
                self.assertEqual(interval_contains(solution, x), abs(Fraction(x - c, k)) < 1, problem)
            self.assertIn("interval notation", problem)


# --- 5. Convergence tests -------------------------------------------------------------------

def p_of(den):
    """The power p of a denominator 'n', '\\sqrt{n}', 'n^{2}', 'n^{\\frac{3}{2}}'."""
    if den == "n":
        return Fraction(1)
    if den == r"\sqrt{n}":
        return Fraction(1, 2)
    return frac(re.fullmatch(r"n\^\{(.+)\}", den)[1])


def classify(term):
    """Converges? for each series family, from the convergence theorems."""
    m = re.fullmatch(r"\\frac\{\d+\}\{(n|\\sqrt\{n\}|n\^\{[^ ]+\})\}", term)
    if m:
        return p_of(m[1]) > 1                                          # p-series
    m = re.fullmatch(r"\\frac\{\d+\}\{n(?:\^\{(\d)\})? \+ \d+\}", term)
    if m:
        return int(m[1] or 1) > 1                                      # compare with 1/n^p
    if re.fullmatch(r"\\frac\{\d+\}\{\d\^\{n\} \+ \d+\}", term):
        return True                                                    # compare with geometric
    if re.fullmatch(r"\\frac\{\d\^\{n\}\}\{n!\}", term):
        return True
    if re.fullmatch(r"\\frac\{n!\}\{\d\^\{n\}\}", term):
        return False
    m = re.fullmatch(r"\\frac\{n(?:\^\{\d\})?\}\{(\d)\^\{n\}\}", term)
    if m:
        return int(m[1]) > 1
    m = re.fullmatch(r"\\frac\{(\d)\^\{n\}\}\{n(?:\^\{\d\})?\}", term)
    if m:
        return int(m[1]) <= 1
    m = re.fullmatch(r"\\frac\{\(-1\)\^\{n\}\}\{(.+)\}", term)
    if m:
        return True                                                    # AST: 1/den decreases to 0
    if re.fullmatch(r"\\frac\{\(-1\)\^\{n\} \\cdot \d*n\}\{\d*n \+ \d+\}", term):
        return False                                                   # |a_n| -> a/c != 0
    m = re.fullmatch(r"\\frac\{1\}\{n (\\ln n|\\sqrt\{\\ln n\}|\(\\ln n\)\^\{(\d)\})\}", term)
    if m:
        p = Fraction(1, 2) if "sqrt" in m[1] else int(m[2] or 1)
        return p > 1                                                   # integral test
    if re.fullmatch(r"\\frac\{n\}\{n\^\{2\} \+ \d+\}", term):
        return False
    if term == r"n e^{-n^{2}}":
        return True
    m = re.fullmatch(r"\\frac\{(.+)\}\{(.+)\}", term)
    top, bot = poly(m[1], "n"), poly(m[2], "n")
    assert max(top) == max(bot), term                                  # nth-term: limit a/c != 0
    return False


class SeriesConvergence(_Base):
    name, variant = "calc_series_convergence", "classic"

    def test(self):
        seen = set()
        for problem, solution, accepted in self.samples():
            term = self.search(r"\\sum_\{n=\d\}\^\{\\infty\} (.+)\$ converge or", problem)[1]
            ok = classify(term)
            seen.add(ok)
            self.assertEqual(solution, "converges" if ok else "diverges", problem)
            self.assertIn("convergent" if ok else "divergent", accepted)
        self.assertEqual(seen, {True, False})


class SeriesAbsoluteConditional(_Base):
    name, variant = "calc_series_convergence", "absolute_or_conditional"

    def test(self):
        seen = set()
        for problem, solution, _ in self.samples():
            term = self.search(r"\\sum_\{n=1\}\^\{\\infty\} (.+)\$ absolutely", problem)[1]
            term = term.replace("(-1)^{n+1}", "(-1)^{n}")
            m = re.fullmatch(r"\\frac\{\(-1\)\^\{n\}\}\{(n|\\sqrt\{n\}|n\^\{[^ ]+\})\}", term)
            if m:
                expected = "absolutely convergent" if p_of(m[1]) > 1 else "conditionally convergent"
            elif re.fullmatch(r"\\frac\{\(-1\)\^\{n\}\}\{\d*n \+ \d+\}", term):
                expected = "conditionally convergent"
            elif re.fullmatch(r"\\frac\{\(-1\)\^\{n\}\}\{n\^\{2\} \+ \d+\}", term):
                expected = "absolutely convergent"
            elif re.fullmatch(r"\\frac\{\(-1\)\^\{n\} \\cdot \d\^\{n\}\}\{n!\}", term):
                expected = "absolutely convergent"
            else:
                self.assertRegex(term, r"\\frac\{\(-1\)\^\{n\} \\cdot \d*n\}\{\d*n \+ \d+\}")
                expected = "divergent"
            seen.add(expected)
            self.assertEqual(solution, expected, problem)
            self.assertNotIn("Answer", problem)
        self.assertEqual(len(seen), 3)


class SeriesRatioLimit(_Base):
    name, variant = "calc_series_convergence", "ratio_limit"

    def test(self):
        for problem, solution, _ in self.samples():
            term = self.search(r"\\sum_\{n=1\}\^\{\\infty\} (.+)\$, find", problem)[1]
            ratio = lambda n: math.exp(log_term(term, n + 1)[0] - log_term(term, n)[0])  # noqa: E731
            n = 20000
            L = 2 * ratio(2 * n) - ratio(n)  # Richardson: removes the 1/n error
            self.close(solution, L, problem, 1e-5)
            self.assertNotEqual(frac(solution), 1, problem)


# --- 6. Radius and interval of convergence --------------------------------------------------

def coefficient(term):
    """The coefficient LaTeX c_n of a power series term, with (x - c)^n replaced by 1, and c."""
    m = re.search(r"\(x [+-] \d+\)\^\{n\}|x\^\{n\}", term)
    c = center(m[0])
    coef = term.replace(m[0], "1").replace("n1", "n").replace(r"!\,1", "!")
    coef = re.sub(r"\}1\}", "}}", coef)
    return coef, c


def log_coef(coef, n):
    """log|c_n| and sign of a power series coefficient (see `coefficient`)."""
    return log_term(coef, n)


class RadiusOfConvergence(_Base):
    name, variant = "calc_radius_of_convergence", "classic"

    def test(self):
        seen = set()
        for problem, solution, accepted in self.samples():
            term = self.search(r"\\sum_\{n=\d\}\^\{\\infty\} (.+)\$\. Type", problem)[1]
            coef, _c = coefficient(term)
            # R = lim |c_n / c_{n+1}|, extrapolated.
            r = lambda n: math.exp(log_coef(coef, n)[0] - log_coef(coef, n + 1)[0])  # noqa: E731
            n = 20000
            R = 2 * r(2 * n) - r(n)
            if R > 1000:
                seen.add("inf")
                self.assertEqual(solution, "inf", problem)
                self.assertIn("∞", accepted)
            elif R < 1e-3:
                seen.add("0")
                self.assertEqual(solution, "0", problem)
            else:
                seen.add("k")
                self.close(solution, R, problem, 1e-4)
                self.assertIn(f"R = {solution}", accepted)
        self.assertEqual(seen, {"inf", "0", "k"})


def endpoint_converges(coef, R, side):
    """Whether sum c_n (side*R)^n converges, from the size and sign pattern of its terms."""
    def log_b(n):
        lg, sign = log_coef(coef, n)
        return lg + n * math.log(R), sign * (side ** n)
    n = 10 ** 6
    lg, _ = log_b(n)
    if lg > -5:                      # terms don't go to 0: nth-term test
        return False
    signs = {log_b(m)[1] * log_b(m + 1)[1] for m in range(1, 8)}
    if signs == {-1}:                # alternating with terms decreasing to 0: AST
        return True
    p = -(log_b(2 * n)[0] - lg) / math.log(2)
    return p > 1 + 1e-3              # positive terms ~ C/n^p: p-series comparison


class IntervalOfConvergence(_Base):
    name, variant = "calc_radius_of_convergence", "interval"

    def test(self):
        kinds = set()
        for problem, solution, accepted in self.samples():
            term = self.search(r"\\sum_\{n=\d\}\^\{\\infty\} (.+)\$\. Give", problem)[1]
            coef, c = coefficient(term)
            r = lambda n: math.exp(log_coef(coef, n)[0] - log_coef(coef, n + 1)[0])  # noqa: E731
            R = 2 * r(40000) - r(20000)
            if R > 1000:
                self.assertEqual(solution, "(-inf, inf)", problem)
                self.assertIn("all real numbers", accepted)
                continue
            R = round(R)
            right, left = endpoint_converges(coef, R, 1), endpoint_converges(coef, R, -1)
            kinds.add((left, right))
            for x in [c - R - 1, c - R, c - R + Fraction(1, 2), c, c + R - Fraction(1, 2), c + R, c + R + 1]:
                expected = (c - R < x < c + R) or (x == c - R and left) or (x == c + R and right)
                self.assertEqual(interval_contains(solution, x), expected, problem)
            if left or right:
                self.assertIn("[" if left else "]", "".join(accepted))
        self.assertEqual(len(kinds), 4)


# --- 7. Error bounds ------------------------------------------------------------------------

def b_term(tex):
    """b(n) (exact) from the LaTeX '\\frac{k}{...}' of an alternating series' b_n."""
    m = re.fullmatch(r"\\frac\{(\d+)\}\{(.+)\}", tex)
    k, den = int(m[1]), m[2]
    if den == "n!":
        return lambda n: Fraction(k, math.factorial(n))
    if den == "2n + 1":
        return lambda n: Fraction(k, 2 * n + 1)
    if den == r"n \cdot 2^{n}":
        return lambda n: Fraction(k, n * 2 ** n)
    m = re.fullmatch(r"n\^\{(\d)\}", den)
    if m:
        return lambda n: Fraction(k, n ** int(m[1]))
    m = re.fullmatch(r"(\d)\^\{n\}", den)
    return lambda n: Fraction(k, int(m[1]) ** n)


class AlternatingErrorBound(_Base):
    name, variant = "calc_series_error_bound", "classic"
    count = 500

    def test(self):
        for problem, solution, _ in self.samples():
            b = b_term(self.search(r"\(-1\)\^\{n\+1\} (.+?)\$ is approximated", problem)[1])
            N = int(self.search(r"first \$(\d+)\$ terms", problem)[1])
            self.assertEqual(frac(solution), b(N + 1), problem)
            self.assertLessEqual(frac(solution).denominator, MAX_DENOMINATOR, problem)
            # The true error really is within the bound (sum to many terms; tail is tiny or alternating).
            S_N = sum((-1) ** (n + 1) * float(b(n)) for n in range(1, N + 1))
            S, n = 0.0, 1
            while n < 4000 and (n < 30 or float(b(n)) > 1e-15):
                S += (-1) ** (n + 1) * float(b(n))
                n += 1
            self.assertLessEqual(abs(S - S_N), float(b(N + 1)) + 1e-3 * float(b(N + 1)), problem)


class TermsNeeded(_Base):
    name, variant = "calc_series_error_bound", "terms_needed"

    def test(self):
        for problem, solution, _ in self.samples():
            b = b_term(self.search(r"\(-1\)\^\{n\+1\} (.+?)\$ is approximated", problem)[1])
            tol = Fraction(self.search(r"< ([\d.]+)\$\?", problem)[1])
            N = next(n for n in range(1, 5000) if b(n + 1) < tol)
            self.assertEqual(solution, str(N), problem)


class LagrangeErrorBound(_Base):
    name, variant = "calc_series_error_bound", "lagrange"

    def test(self):
        for problem, solution, _ in self.samples():
            n = int(self.search(r"P_(\d)\(x\)", problem)[1])
            f = self.search(r"f\(x\) = (e\^\{x\}|\\sin x|\\cos x)\$", problem)[1]
            x = Fraction(self.search(r"\|f\(([\d.]+)\)", problem)[1])
            M = int(self.search(r"\\le (\d)\$", problem)[1])
            bound = M * x ** (n + 1) / math.factorial(n + 1)
            self.assertEqual(frac(solution), bound, problem)
            self.assertLessEqual(frac(solution).denominator, MAX_DENOMINATOR, problem)
            # M really bounds the (n+1)th derivative on [0, x], and the true error is within the bound.
            if f == "e^{x}":
                self.assertLessEqual(math.exp(float(x)), M)
                taylor = sum(float(x) ** k / math.factorial(k) for k in range(n + 1))
                true = math.exp(float(x))
            elif f == r"\sin x":
                taylor = sum((-1) ** (k // 2) * float(x) ** k / math.factorial(k) for k in range(1, n + 1, 2))
                true = math.sin(float(x))
            else:
                taylor = sum((-1) ** (k // 2) * float(x) ** k / math.factorial(k) for k in range(0, n + 1, 2))
                true = math.cos(float(x))
            self.assertLessEqual(abs(true - taylor), float(bound) * (1 + 1e-9), problem)
            self.assertIn("fraction in the form a/b", problem)


# --- acceptance: realistic alternate typings ------------------------------------------------

class Acceptance(SimpleTestCase):
    def card(self, name, variant, seed=0, until=None):
        random.seed(seed)
        topic = SimpleNamespace(id=1, generator_name=name)
        for _ in range(500):
            card = _make_problem_for_topic(topic, variant=variant)
            if until is None or until(card):
                return card
        raise AssertionError("no matching card")

    def accepts(self, card, typed):
        return any(answer_matches(typed, s) for s in [card["solution"], *card["alternatives"]])

    def test_converges_synonyms(self):
        card = self.card("calc_series_convergence", "classic", until=lambda c: c["solution"] == "converges")
        for typed in ["converges", "Convergent", "converge", "it converges"]:
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, "diverges"))

    def test_absolute_conditional_synonyms(self):
        card = self.card("calc_series_convergence", "absolute_or_conditional",
                         until=lambda c: c["solution"] == "conditionally convergent")
        for typed in ["conditionally", "conditional", "conditionally convergent", "converges conditionally"]:
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, "absolutely"))
        self.assertFalse(self.accepts(card, "converges"))

    def test_dropdowns(self):
        """Both convergence questions are served as dropdowns with fixed options."""
        for variant, options in [("classic", ["converges", "diverges"]),
                                 ("absolute_or_conditional",
                                  ["absolutely convergent", "conditionally convergent", "divergent"])]:
            random.seed(0)
            seen = set()
            for _ in range(200):
                card = _make_problem_for_topic(SimpleNamespace(id=1, generator_name="calc_series_convergence"),
                                               variant=variant)
                self.assertEqual(card["choices"], options, variant)
                self.assertIn(card["solution"], options, variant)
                self.assertNotIn("Answer", card["problem"])
                seen.add(card["solution"])
            self.assertEqual(seen, set(options), variant)

    def test_geometric_diverges(self):
        card = self.card("calc_geometric_series", "classic", until=lambda c: c["solution"] == "diverges")
        for typed in ["diverges", "divergent", "diverge"]:
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, "0"))

    def test_vector_angle_brackets(self):
        card = self.card("calc_vector_motion", "acceleration")
        a, b = pair(card["solution"])
        for typed in [f"({a},{b})", f"<{a}, {b}>", f"⟨{a},{b}⟩"]:
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, f"({b + 1}, {a})"))

    def test_position_names(self):
        card = self.card("calc_vector_motion", "position")
        X, Y = pair(card["solution"])
        self.assertTrue(self.accepts(card, f"x = {X}, y = {Y}"))
        self.assertTrue(self.accepts(card, f"<{X}, {Y}>"))

    def test_polar_area_exact_and_truncated(self):
        card = self.card("calc_polar_calculus", "classic", until=lambda c: "25pi/16" in c["alternatives"])
        for typed in ["4.909", "25pi/16", "25π/16", "(25/16)pi", "4.908"]:
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, "25pi/8"))

    def test_interval_brackets_and_inequality(self):
        card = self.card("calc_radius_of_convergence", "interval",
                         until=lambda c: re.fullmatch(r"-?\d+ <= x < -?\d+", c["solution"]))
        lo, hi = re.fullmatch(r"(-?\d+) <= x < (-?\d+)", card["solution"]).groups()
        for typed in [f"[{lo}, {hi})", f"{lo} <= x < {hi}", f"{lo}<=x<{hi}"]:
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, f"({lo}, {hi})"))
        self.assertFalse(self.accepts(card, f"[{lo}, {hi}]"))

    def test_all_reals_and_infinite_radius(self):
        card = self.card("calc_radius_of_convergence", "interval", until=lambda c: c["solution"] == "(-inf, inf)")
        for typed in ["(-inf, inf)", "all real numbers", "(-infinity, infinity)", "(-∞, ∞)"]:
            self.assertTrue(self.accepts(card, typed), typed)
        card = self.card("calc_radius_of_convergence", "classic", until=lambda c: c["solution"] == "inf")
        for typed in ["inf", "infinity", "∞", "R = inf"]:
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, "0"))

    def test_radius_and_ratio_named(self):
        card = self.card("calc_radius_of_convergence", "classic", until=lambda c: c["solution"] not in ("inf", "0"))
        self.assertTrue(self.accepts(card, f"R = {card['solution']}"))
        card = self.card("calc_series_convergence", "ratio_limit", until=lambda c: "/" in c["solution"])
        self.assertTrue(self.accepts(card, f"L = {card['solution']}"))

    def test_geometric_interval_inequality(self):
        card = self.card("calc_geometric_series", "interval_of_convergence")
        lo, hi = pair(card["solution"])
        self.assertTrue(self.accepts(card, f"{lo} < x < {hi}"))
        self.assertFalse(self.accepts(card, f"{lo} <= x <= {hi}"))


# A unit coefficient ("1t^{2}", "-1x^{-1}", "1\cos^2(4\theta)", "1P") or a doubled
# sign ("+ -", "- -", "+ +") anywhere in a problem or step.
_GLITCH = re.compile(
    r"(?<![\w.{(^])-?1(?:[a-zA-Z]|\\(?:sqrt|sin|cos|tan|sec|csc|cot|ln|log|theta|pi|arc)|e\^)"
    r"|\+\s*-|-\s*-|\+\s*\+")


class NoCoefficientGlitches(SimpleTestCase):
    def test_pattern_catches_known_glitches(self):
        for text in [r"A = \int 1\cos^2(4\theta) \, d\theta", "3 + -2"]:
            self.assertIsNotNone(_GLITCH.search(text), text)
        for text in (r"x^{-1}", r"\frac{1}{x}", "11x", "0.1x", r"1 - \cos x", "x + 1"):
            self.assertIsNone(_GLITCH.search(text), text)

    def test_every_variant(self):
        for name, gen in LOCAL_GENERATORS.items():
            if getattr(gen, "__module__", "") != calculus_bc.__name__:
                continue
            for variant in getattr(gen, "variants", [None]):
                random.seed(0)
                for _ in range(300):
                    out = gen(variant=variant) if variant else gen()
                    problem, steps = out[0], out[2]
                    for text in [problem, *(s["text"] for s in steps), *(s["math"] or "" for s in steps)]:
                        self.assertIsNone(_GLITCH.search(text), f"{name}[{variant}]: {text}")
