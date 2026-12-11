"""Math-correctness tests for the AP Calculus Units 6-8 generators (calculus_integrals.py).

Each test forces one variant, parses the problem text back into numbers and
functions, recomputes the answer independently (numerical integration and
differentiation, ODE stepping, brute-force search), and checks the served
solution. Acceptance tests serve real cards and type the answer other ways.
"""
import math
import random
import re
from fractions import Fraction

from django.test import SimpleTestCase

from myapp.answers import answer_matches
from myapp.generators import LOCAL_GENERATORS
from myapp.generators import calculus_integrals  # noqa: F401 - registers the generators
from myapp.views.problems import _make_problem_for_topic

SAMPLES = 400
TOL = 0.0005 + 1e-9
INT = r"(-?\d+)"
NUM = r"(-?\d+(?:\.\d+)?)"

_INNER = [
    (re.compile(r"\\frac\{([^{}]*)\}\{([^{}]*)\}"), r"((\1)/(\2))"),
    (re.compile(r"\\sqrt\{([^{}]*)\}"), r"S(\1)"),
    (re.compile(r"\^\{([^{}]*)\}"), r"**(\1)"),
]


def to_python(tex):
    """A Python expression from the LaTeX the generators print (fractions, roots, powers, e, ln)."""
    s = tex.replace(r"\left", "").replace(r"\right", "").replace(r"\,", "").replace(r"\ln x", "N(x)")
    s = s.replace("P", "p")
    changed = True
    while changed:
        changed = False
        for pattern, repl in _INNER:
            new = pattern.sub(repl, s)
            if new != s:
                s, changed = new, True
    s = s.replace("^", "**").replace(" ", "")
    s = re.sub(r"(?<=[0-9a-z)])(?=[a-z(SN])", "*", s)
    return s


_NS = {"S": math.sqrt, "N": math.log, "e": math.e}


def fn(tex, *names):
    """A callable of `names` (e.g. "x", "y") from LaTeX."""
    return eval(f"lambda {','.join(names)}: {to_python(tex)}", dict(_NS))  # noqa: S307 - test-only


def simpson(f, a, b, n=400):
    h = (b - a) / n
    s = f(a) + f(b)
    for i in range(1, n):
        s += (4 if i % 2 else 2) * f(a + i * h)
    return s * h / 3


def value_of(text):
    text = text.strip()
    return float(Fraction(text)) if re.fullmatch(r"-?\d+(/\d+)?", text) else float(text)


class _Base(SimpleTestCase):
    name = variant = None
    count = SAMPLES

    def samples(self):
        random.seed(0)
        gen = LOCAL_GENERATORS[self.name]
        for _ in range(self.count):
            # variant None = the classic question (AP-style variants have their own tests).
            problem, solution, _steps, accepted = gen(variant=self.variant or "classic")
            yield problem, solution.strip(), accepted

    def search(self, pattern, text):
        m = re.search(pattern, text)
        self.assertIsNotNone(m, f"{pattern!r} not in {text}")
        return m

    def close(self, solution, value, problem, tol=TOL):
        self.assertAlmostEqual(value_of(solution), float(value), delta=tol, msg=problem)


def _integral_fn(lower, upper, f):
    """x -> the definite integral of f from lower(x) to upper(x), numerically."""
    return lambda x: simpson(f, lower(x), upper(x))


# --- 1. FTC -------------------------------------------------------------------------------------

class FtcAtPoint(_Base):
    """g'(c) by central-differencing the numerically integrated accumulation function."""
    name = "calc_ftc_derivative"

    def check(self, problem, solution, func):
        lo, hi, body = self.search(r"\\int_\{(.+?)\}\^\{(.+?)\} (.+?) \\, dt", problem).groups()
        c = int(self.search(r"'\(" + INT + r"\)\$", problem)[1])
        f = fn(body, "t")
        G = _integral_fn(fn(lo, "x"), fn(hi, "x"), f)
        h = 1e-4
        self.close(solution, (G(c + h) - G(c - h)) / (2 * h), problem, 1e-3)
        self.assertRegex(solution, r"^-?\d+$")


class FtcClassic(FtcAtPoint):
    variant = "classic"

    def test(self):
        for problem, solution, _ in self.samples():
            self.check(problem, solution, "g")


class FtcChainRule(FtcAtPoint):
    variant = "chain_rule"

    def test(self):
        for problem, solution, _ in self.samples():
            self.check(problem, solution, "h")


class FtcLowerLimit(FtcAtPoint):
    variant = "lower_limit"

    def test(self):
        for problem, solution, _ in self.samples():
            self.assertIn(r"\int_{x}", problem)
            self.check(problem, solution, "g")


def _accumulation_grid(problem, search):
    a, body = search(r"\\int_\{" + INT + r"\}\^\{x\} \\left\((.+?)\\right\) dt", problem).groups()
    f = fn(body, "t")
    xs = [i / 100 for i in range(-800, 801)]
    a = int(a)
    start = simpson(f, a, xs[0])
    G, total = [start], start
    for x0, x1 in zip(xs, xs[1:]):
        total += simpson(f, x0, x1, 2)
        G.append(total)
    return xs, G


class FtcRelativeExtremum(_Base):
    name, variant = "calc_ftc_derivative", "relative_extremum"
    count = 200

    def test(self):
        for problem, solution, accepted in self.samples():
            xs, G = _accumulation_grid(problem, self.search)
            want = self.search(r"relative (maximum|minimum)", problem)[1]
            better = (lambda u, v: u > v) if want == "maximum" else (lambda u, v: u < v)
            found = [xs[i] for i in range(1, len(xs) - 1) if better(G[i], G[i - 1]) and better(G[i], G[i + 1])]
            self.assertEqual(len(found), 1, problem)
            self.assertAlmostEqual(found[0], int(solution), delta=0.011, msg=problem)
            self.assertIn(f"x = {solution}", accepted)


class FtcIncreasingInterval(_Base):
    name, variant = "calc_ftc_derivative", "increasing_interval"
    count = 200

    def test(self):
        for problem, solution, accepted in self.samples():
            self.assertIn("interval notation", problem)
            xs, G = _accumulation_grid(problem, self.search)
            want = self.search(r"is \$g\$ (increasing|decreasing)", problem)[1]
            pieces = []
            for part in solution.split(" U "):
                lo, hi = self.search(r"^\((-?\w+), (-?\w+)\)$", part).groups()
                pieces.append((-math.inf if lo == "-inf" else int(lo), math.inf if hi == "inf" else int(hi)))
            for i in range(0, len(xs) - 1, 7):
                mid = (xs[i] + xs[i + 1]) / 2
                if any(abs(mid - end) < 0.02 for piece in pieces for end in piece):
                    continue
                rising = G[i + 1] > G[i]
                inside = any(lo < mid < hi for lo, hi in pieces)
                self.assertEqual(inside, rising if want == "increasing" else not rising, f"{problem} at {mid}")


# --- 2. Partial fractions ----------------------------------------------------------------------

class PartialFractionsClassic(_Base):
    name, variant = "calc_partial_fractions", "classic"

    def test(self):
        for problem, solution, accepted in self.samples():
            self.assertIn("ordered pair (A, B)", problem)
            top, bottom = self.search(r"\\frac\{([^{}]+)\}\{([^{}]+(?:\{\d\}[^{}]*)*)\}", problem).groups()
            N, D = fn(top, "x"), fn(bottom, "x")
            p, q = [fn(arg, "x")(0) * -1 for arg in re.findall(r"\|([^|]+)\|", problem)] if r"\ln|" in problem else \
                [-fn(arg, "x")(0) for arg in re.findall(r"\\frac\{[AB]\}\{([^{}]+)\}", problem)]
            self.assertAlmostEqual(D(p), 0)
            self.assertAlmostEqual(D(q), 0)
            A, B = (int(v) for v in self.search(r"^\((-?\d+), (-?\d+)\)$", solution).groups())
            for x in (0.37, 1.91, -2.73, 7.1):
                self.assertAlmostEqual(N(x) / D(x), A / (x - p) + B / (x - q), places=9, msg=problem)
            self.assertIn(f"A = {A}, B = {B}", accepted)


class PartialFractionsDefinite(_Base):
    name, variant = "calc_partial_fractions", "definite"

    def test(self):
        for problem, solution, _ in self.samples():
            self.assertIn("nearest thousandth", problem)
            c, d = (int(v) for v in self.search(r"\\int_\{" + INT + r"\}\^\{" + INT + r"\}", problem).groups())
            body = self.search(r"\\int_\{-?\d+\}\^\{-?\d+\} (.+?) \\, dx", problem)[1]
            f = fn(body, "x")
            self.close(solution, simpson(f, c, d, 2000), problem)


# --- 3. Improper integrals ---------------------------------------------------------------------

DIVERGES = "diverges"


class _Improper(_Base):
    name = "calc_improper_integral"

    def check_answer(self, problem, solution, accepted, value, diverge_size):
        self.assertIn("type diverges", problem)
        if solution == DIVERGES:
            self.assertGreater(diverge_size, 50, problem)
            for word in ("divergent", "DNE", "infinity", "inf"):
                self.assertIn(word, accepted)
        else:
            self.assertRegex(solution, r"^\d+(/\d+)?$")
            self.close(solution, value, problem, 1e-6)


class ImproperClassic(_Improper):
    variant = "classic"

    def test(self):
        for problem, solution, accepted in self.samples():
            L, body = self.search(r"\\int_\{(\d+)\}\^\{\\infty\} (.+?) \\, dx", problem).groups()
            f, L = fn(body, "x"), int(L)
            # x = L e^u over u in [0, 92]: out to about 10^40.
            total = simpson(lambda u: f(L * math.exp(u)) * L * math.exp(u), 0, 92, 4000)
            self.check_answer(problem, solution, accepted, total, total)


class ImproperExponential(_Improper):
    variant = "exponential"

    def test(self):
        for problem, solution, accepted in self.samples():
            body = self.search(r"\\int_\{0\}\^\{\\infty\} (.+?) \\, dx", problem)[1]
            f = fn(body, "x")
            if solution == DIVERGES:
                self.check_answer(problem, solution, accepted, None, simpson(f, 0, 10, 2000))
            else:
                self.check_answer(problem, solution, accepted, simpson(f, 0, 40, 4000), 0)


class ImproperInfiniteIntegrand(_Improper):
    variant = "infinite_integrand"

    def test(self):
        for problem, solution, accepted in self.samples():
            L, body = self.search(r"\\int_\{0\}\^\{(\d+)\} (.+?) \\, dx", problem).groups()
            f, L = fn(body, "x"), int(L)
            # x = L e^-u over u in [0, 200]: down to about 10^-87.
            total = simpson(lambda u: f(L * math.exp(-u)) * L * math.exp(-u), 0, 200, 6000)
            self.check_answer(problem, solution, accepted, total, total)


# --- 4. Slope fields ---------------------------------------------------------------------------

def _rhs(problem, search):
    return fn(search(r"\\frac\{dy\}\{dx\} = (.+?)\$", problem)[1], "x", "y")


class SlopeFieldClassic(_Base):
    name, variant = "calc_slope_field", "classic"

    def test(self):
        for problem, solution, _ in self.samples():
            f = _rhs(problem, self.search)
            x, y = (int(v) for v in self.search(r"point \$\(" + INT + ", " + INT + r"\)\$", problem).groups())
            self.assertEqual(int(solution), f(x, y), problem)


class SlopeFieldHorizontal(_Base):
    name, variant = "calc_slope_field", "horizontal_segments"

    def test(self):
        for problem, solution, accepted in self.samples():
            self.assertIn("y = mx + b", problem)
            f = _rhs(problem, self.search)
            lhs, rhs = solution.split(" = ")
            g = fn(rhs, "x")
            for t in (-2.5, 0.3, 4.0):
                if lhs == "y":
                    self.assertAlmostEqual(f(t, g(t)), 0, places=9, msg=problem)
                else:
                    self.assertEqual(lhs, "x")
                    self.assertAlmostEqual(f(g(0), t), 0, places=9, msg=problem)
            for alt in accepted:  # every alternative is the same line
                self.assertAlmostEqual(fn(alt.split(" = ")[1], "x")(1.7), g(1.7), places=9, msg=alt)


class SlopeFieldConcavity(_Base):
    name, variant = "calc_slope_field", "concavity"

    def test(self):
        for problem, solution, accepted in self.samples():
            f = _rhs(problem, self.search)
            x, y = (int(v) for v in self.search(r"point \$\(" + INT + ", " + INT + r"\)\$", problem).groups())
            h = 1e-5
            fx = (f(x + h, y) - f(x - h, y)) / (2 * h)
            fy = (f(x, y + h) - f(x, y - h)) / (2 * h)
            second = fx + fy * f(x, y)
            if "concave up or concave down" in problem:
                self.assertEqual(solution, "concave up" if second > 0 else "concave down", problem)
                self.assertNotAlmostEqual(second, 0, places=3)
                self.assertNotIn("Answer", problem)
            else:
                self.assertAlmostEqual(int(solution), second, delta=1e-4, msg=problem)


# --- 5. Euler's method -------------------------------------------------------------------------

class EulerClassic(_Base):
    name, variant = "calc_euler_method", "classic"

    def test(self):
        for problem, solution, _ in self.samples():
            self.assertIn("exact value", problem)
            f = _rhs(problem, self.search)
            x0, y0 = (int(v) for v in self.search(r"f\(" + INT + r"\) = " + INT, problem).groups())
            n = int(self.search(r"with (\d) steps", problem)[1])
            h = float(self.search(r"h = " + NUM, problem)[1])
            target = float(self.search(r"approximate \$f\(" + NUM + r"\)", problem)[1])
            x, y = x0, y0
            for _ in range(n):
                x, y = x + h, y + h * f(x, y)
            self.assertAlmostEqual(x, target, places=9)
            self.close(solution, y, problem, 1e-9)
            self.assertRegex(solution, r"^-?\d+(\.\d{1,3})?$")


class EulerFindInitial(_Base):
    name, variant = "calc_euler_method", "find_initial"

    def test(self):
        for problem, solution, _ in self.samples():
            f = _rhs(problem, self.search)
            h = float(self.search(r"h = " + NUM, problem)[1])
            x0 = int(self.search(r"starting at \$x = " + INT, problem)[1])
            y1 = float(self.search(r"\\approx " + NUM, problem)[1])
            y0 = int(solution)
            self.assertAlmostEqual(y0 + h * f(x0, y0), y1, places=9, msg=problem)


# --- 6. Logistic growth ------------------------------------------------------------------------

def _rate(problem, search):
    return fn(search(r"\\frac\{dP\}\{dt\} = (.+?)\$", problem)[1], "p")


def _rk4_limit(rate, p0, t_end=400, dt=0.05):
    p = p0
    for _ in range(int(t_end / dt)):
        k1 = rate(p)
        k2 = rate(p + dt * k1 / 2)
        k3 = rate(p + dt * k2 / 2)
        k4 = rate(p + dt * k3)
        p += dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    return p


class LogisticClassic(_Base):
    name, variant = "calc_logistic_growth", "classic"
    count = 150

    def test(self):
        for problem, solution, accepted in self.samples():
            rate = _rate(problem, self.search)
            p0 = int(self.search(r"P\(0\) = (\d+)", problem)[1])
            self.assertAlmostEqual(_rk4_limit(rate, p0), int(solution), delta=0.01, msg=problem)
            self.assertIn(f"P = {solution}", accepted)


class LogisticFastest(_Base):
    name, variant = "calc_logistic_growth", "fastest_growth"

    def test(self):
        for problem, solution, _ in self.samples():
            rate = _rate(problem, self.search)
            best = max(range(0, 5001), key=rate)
            self.assertEqual(best, int(solution), problem)


class LogisticRateAt(_Base):
    name, variant = "calc_logistic_growth", "rate_at_value"

    def test(self):
        for problem, solution, _ in self.samples():
            rate = _rate(problem, self.search)
            P = int(self.search(r"when \$P = (\d+)\$", problem)[1])
            self.close(solution, rate(P), problem, 1e-9)
            self.assertRegex(solution, r"^-?\d+(\.\d{1,3})?$")


class LogisticExplicit(_Base):
    name, variant = "calc_logistic_growth", "explicit_solution"

    def test(self):
        for problem, solution, _ in self.samples():
            self.assertIn("nearest thousandth", problem)
            M, k = self.search(r"\\frac\{(\d+)\}\{1 \+ Ae\^\{-(\d*(?:\.\d+)?)t\}\}", problem).groups()
            M, k = int(M), float(k or 1)
            p0 = int(self.search(r"P\(0\) = (\d+)", problem)[1])
            A = M / p0 - 1
            P = lambda t: M / (1 + A * math.exp(-k * t))  # noqa: E731
            m = re.search(r"Find \$P\((\d+)\)\$", problem)
            if m:
                self.close(solution, P(int(m[1])), problem)
            else:
                # Fastest growth: maximise the numerical derivative of P by ternary search.
                dP = lambda t: (P(t + 1e-6) - P(t - 1e-6)) / 2e-6  # noqa: E731
                lo, hi = 0.0, 100.0
                for _ in range(200):
                    a, b = lo + (hi - lo) / 3, hi - (hi - lo) / 3
                    lo, hi = (a, hi) if dP(a) < dP(b) else (lo, b)
                self.close(solution, (lo + hi) / 2, problem, 1e-3)


# --- 7. Washer volumes -------------------------------------------------------------------------

def _pi_value(form):
    """K*pi from a typed exact form such as '81pi', '64pi/15', 'pi/6'."""
    m = re.fullmatch(r"(\d*)\*?pi(?:/(\d+))?", form)
    return (int(m[1] or 1) / int(m[2] or 1)) * math.pi


class _Washer(_Base):
    name = "calc_washer_volume"

    def test(self):
        for problem, solution, accepted in self.samples():
            self.assertIn("Round your answer to the nearest thousandth.", problem)
            top, bottom = self.search(r"\$y = (.+?)\$ and \$y = (.+?)\$", problem).groups()
            f, g = fn(top, "x"), fn(bottom, "x")
            # The region runs from x = 0 to where the curves cross again: scan for it.
            xs = [i / 1000 for i in range(1, 10001)]
            end = round(next(x for x in xs if f(x) - g(x) > 0 >= f(x + 0.001) - g(x + 0.001)))
            if "the y-axis" in problem:
                # Shell method, independent of the generator's washers in y.
                volume = 2 * math.pi * simpson(lambda x: x * (f(x) - g(x)), 0, end, 4000)
            else:
                k = 0 if "the x-axis" in problem else int(self.search(r"the line \$y = " + INT, problem)[1])
                volume = math.pi * simpson(lambda x: abs((f(x) - k) ** 2 - (g(x) - k) ** 2), 0, end, 4000)
            self.close(solution, volume, problem, 2e-3 if "sqrt" in top else TOL)
            exact = next(a for a in accepted if re.fullmatch(r"\d*\*?pi(/\d+)?", a))
            self.assertFalse(answer_matches(exact.split("pi")[0].rstrip("*") or "1", exact), exact)
            self.assertAlmostEqual(_pi_value(exact), volume, delta=2e-3, msg=problem)


class WasherClassic(_Washer):
    variant = "classic"


class WasherYAxis(_Washer):
    variant = "y_axis"


class WasherHorizontalLine(_Washer):
    variant = "horizontal_line"


# --- 8. Arc length -----------------------------------------------------------------------------

def _chord_length(f, a, b, n=20000):
    xs = [a + (b - a) * i / n for i in range(n + 1)]
    ys = [f(x) for x in xs]
    return sum(math.hypot(x1 - x0, y1 - y0) for x0, x1, y0, y1 in zip(xs, xs[1:], ys, ys[1:]))


class _Arc(_Base):
    name = "calc_arc_length"
    count = 150

    def test(self):
        for problem, solution, _ in self.samples():
            body, a, b = self.search(r"\$y = (.+?)\$ from \$x = " + INT + r"\$ to \$x = " + INT, problem).groups()
            length = _chord_length(fn(body, "x"), int(a), int(b))
            if "nearest thousandth" in problem:
                self.close(solution, length, problem)
            else:
                self.assertIn("fraction in the form a/b", problem)
                self.assertRegex(solution, r"^\d+(/\d+)?$")
                self.close(solution, length, problem, 1e-5)


class ArcClassic(_Arc):
    variant = "classic"

    def test_small_denominators(self):
        # Regression: x^4/8 + 1/(4x^2) on [2, 3] gave 1175/144. Sample enough
        # draws to hit every (curve, interval) pair, and check every exact
        # length has a denominator of at most 12.
        random.seed(0)
        gen = LOCAL_GENERATORS[self.name]
        seen = set()
        for _ in range(2000):
            problem, solution = gen(variant="classic")[:2]
            m = re.search(r"\$y = (.+?)\$ from \$x = (\d+)\$ to \$x = (\d+)\$", problem)
            seen.add(m.groups())
            self.assertLessEqual(Fraction(solution).denominator, 12, problem)
        # 10 + 6 + 3 + 1 (curve, interval) pairs; all of them were drawn.
        self.assertEqual(len(seen), 20, sorted(seen))


class ArcLine(_Arc):
    variant = "line"


class ArcNumeric(_Arc):
    variant = "numeric"


# --- Acceptance: real cards, typed other ways ----------------------------------------------------

class _Topic:
    id = 1

    def __init__(self, name):
        self.generator_name = name


class Acceptance(SimpleTestCase):
    def card(self, name, variant, want=lambda card: True):
        random.seed(1)
        for _ in range(500):
            card = _make_problem_for_topic(_Topic(name), variant=variant)
            if want(card):
                return card
        self.fail(f"no matching {name}[{variant}] card")

    def accepts(self, card, typed):
        return any(answer_matches(typed, s) for s in [card["solution"], *card["alternatives"]])

    def test_interval_forms(self):
        card = self.card("calc_ftc_derivative", "increasing_interval", lambda c: " U " not in c["solution"])
        lo, hi = re.fullmatch(r"\((-?\d+), (-?\d+)\)", card["solution"]).groups()
        for typed in (f"({lo},{hi})", f"[{lo}, {hi}]", f"{lo} < x < {hi}", f"{lo}<=x<={hi}"):
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, f"({hi}, {lo})"))
        card = self.card("calc_ftc_derivative", "increasing_interval", lambda c: " U " in c["solution"])
        p, q = re.fullmatch(r"\(-inf, (-?\d+)\) U \((-?\d+), inf\)", card["solution"]).groups()
        for typed in (f"x < {p} or x > {q}", f"(-infinity, {p}) U ({q}, infinity)", f"({q}, inf) U (-inf, {p})"):
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, f"({p}, {q})"))

    def test_extremum_value(self):
        card = self.card("calc_ftc_derivative", "relative_extremum")
        self.assertTrue(self.accepts(card, f"x={card['solution']}"))
        self.assertFalse(self.accepts(card, str(int(card["solution"]) + 1)))

    def test_partial_fraction_pair(self):
        card = self.card("calc_partial_fractions", "classic", lambda c: len(set(re.findall(r"-?\d+", c["solution"]))) == 2)
        A, B = re.findall(r"-?\d+", card["solution"])
        for typed in (f"({A},{B})", f"A = {A}, B = {B}", f"a={A}, b={B}", f"B = {B}, A = {A}", f"{A}, {B}"):
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, f"({B}, {A})"))

    def test_partial_fraction_truncated(self):
        card = self.card("calc_partial_fractions", "definite", lambda c: len(c["alternatives"]) > 0)
        self.assertTrue(self.accepts(card, card["alternatives"][0]))

    def test_improper_divergence_words(self):
        card = self.card("calc_improper_integral", "classic", lambda c: c["solution"] == "diverges")
        for typed in ("Diverges", "divergent", "diverge", "DNE", "inf", "infinity", "∞"):
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, "0"))
        self.assertFalse(self.accepts(card, "converges"))

    def test_improper_value(self):
        card = self.card("calc_improper_integral", "classic", lambda c: "/" in c["solution"])
        v = card["solution"]
        self.assertTrue(self.accepts(card, f"converges to {v}"))
        self.assertTrue(self.accepts(card, str(round(float(Fraction(v)), 3))))
        self.assertFalse(self.accepts(card, "diverges"))

    def test_horizontal_line_forms(self):
        card = self.card("calc_slope_field", "horizontal_segments",
                         lambda c: re.fullmatch(r"y = -?\d+/\d+x [+-] \d+(/\d+)?", c["solution"]) is not None)
        m, sign, b = re.fullmatch(r"y = (-?\d+/\d+)x ([+-]) (\S+)", card["solution"]).groups()
        p, q = m.lstrip("-").split("/")
        neg = "-" if m.startswith("-") else ""
        b_signed = b if sign == "+" else f"-{b}"
        for typed in (f"y={m}x{sign}{b}", f"y = {neg}({p}/{q})x {sign} {b}", f"y = {neg}{p}x/{q} {sign} {b}",
                      f"y = {b_signed} {'-' if neg else '+'} {p}/{q}x"):
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, f"y = {b_signed}"))

    def test_concavity_words(self):
        card = self.card("calc_slope_field", "concavity", lambda c: c["solution"] == "concave up")
        for typed in ("concave up", "Up", "concave upward"):
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, "concave down"))

    def test_concavity_dropdown(self):
        """Only the concave up/down cards are dropdowns; the d2y/dx2 value cards stay typed."""
        random.seed(0)
        seen = set()
        for _ in range(200):
            card = _make_problem_for_topic(_Topic("calc_slope_field"), variant="concavity")
            if "concave up or concave down" in card["problem"]:
                self.assertEqual(card["choices"], ["concave up", "concave down"], card["problem"])
                self.assertIn(card["solution"], card["choices"])
                seen.add(card["solution"])
            else:
                self.assertNotIn("choices", card)
                seen.add("value")
        self.assertEqual(seen, {"concave up", "concave down", "value"})

    def test_logistic_capacity(self):
        card = self.card("calc_logistic_growth", "classic")
        self.assertTrue(self.accepts(card, f"P = {card['solution']}"))
        self.assertFalse(self.accepts(card, str(int(card["solution"]) // 2)))

    def test_washer_exact_pi(self):
        card = self.card("calc_washer_volume", "classic", lambda c: "64pi/15" in c["alternatives"])
        for typed in ("13.404", "64pi/15", "64/15pi", "64/15 pi", "64π/15", "(64/15)pi", "64*pi/15", "64/15*pi"):
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, "64/15"))
        card = self.card("calc_washer_volume", "y_axis", lambda c: "pi/6" in c["alternatives"])
        for typed in ("0.524", "0.523", "pi/6", "π/6", "(1/6)pi", "1/6pi"):
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, "1/6"))
        card = self.card("calc_washer_volume", "classic", lambda c: "81pi" in c["alternatives"])
        for typed in ("81pi", "81 pi", "81π", "81*pi", "254.469"):
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, "81"))

    def test_euler_exact_decimal(self):
        card = self.card("calc_euler_method", "classic", lambda c: "." in c["solution"])
        self.assertTrue(self.accepts(card, card["solution"]))
        self.assertFalse(self.accepts(card, str(float(card["solution"]) + 0.1)))


# A unit coefficient ("1t^{2}", "-1x^{-1}", "1\cos^2(4\theta)", "1P") or a doubled
# sign ("+ -", "- -", "+ +") anywhere in a problem or step.
_GLITCH = re.compile(
    r"(?<![\w.{(^])-?1(?:[a-zA-Z]|\\(?:sqrt|sin|cos|tan|sec|csc|cot|ln|log|theta|pi|arc)|e\^)"
    r"|\+\s*-|-\s*-|\+\s*\+")


class NoCoefficientGlitches(SimpleTestCase):
    def test_pattern_catches_known_glitches(self):
        for text in [r"\int -1x^{-1} \, dx", r"\frac{dP}{dt} = 1P - 0.001P^{2}", "= -1y_0 + 1.5"]:
            self.assertIsNotNone(_GLITCH.search(text), text)
        for text in (r"x^{-1}", r"\frac{1}{x}", "11x", "0.1x", r"1 - \cos x", "x + 1"):
            self.assertIsNone(_GLITCH.search(text), text)

    def test_every_variant(self):
        for name, gen in LOCAL_GENERATORS.items():
            if getattr(gen, "__module__", "") != calculus_integrals.__name__:
                continue
            for variant in getattr(gen, "variants", [None]):
                random.seed(0)
                for _ in range(300):
                    out = gen(variant=variant) if variant else gen()
                    problem, steps = out[0], out[2]
                    for text in [problem, *(s["text"] for s in steps), *(s["math"] or "" for s in steps)]:
                        self.assertIsNone(_GLITCH.search(text), f"{name}[{variant}]: {text}")
