"""Math-correctness tests for the derivative-applications generators (calculus_applications.py).

Each test forces one variant, parses the problem text, recomputes the answer
independently (numerical derivatives, brute-force search, sign checks on a grid),
and checks the served solution. Acceptance tests serve real cards and check that
other correct typings are graded right and a wrong one isn't.
"""
import math
import random
import re
from fractions import Fraction

from django.test import SimpleTestCase

from myapp.answers import answer_matches
from myapp.generators import LOCAL_GENERATORS
from myapp.generators import calculus_applications  # noqa: F401 - registers the generators
from myapp.views.problems import _make_problem_for_topic

SAMPLES = 800
TOL = 0.0005 + 1e-9
NUM = r"(-?\d+(?:\.\d+)?)"
INT = r"(-?\d+)"

_FUNCS = {"S": math.sqrt, "E": math.exp, "C": lambda v: math.copysign(abs(v) ** (1 / 3), v),
          "L": math.log, "N": math.sin}


def py(tex, var="x"):
    """A callable from a LaTeX expression in `var` (polynomials, sqrt, e^{...}, ln, sin, \\frac)."""
    s = tex.replace(" ", "").replace(r"\left", "").replace(r"\right", "")
    s = re.sub(r"\\sqrt\[3\]\{([^{}]*)\}", r"C(\1)", s)
    s = re.sub(r"\\sqrt\{([^{}]*)\}", r"S(\1)", s)
    s = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"((\1)/(\2))", s)
    s = re.sub(r"(?<![a-zA-Z])e\^\{([^{}]*)\}", r"E(\1)", s)
    s = s.replace(r"\ln", "L").replace(r"\sin", "N")
    s = s.replace("^{", "**(").replace("{", "(").replace("}", ")")
    s = re.sub(r"L" + var, f"L({var})", s)
    s = re.sub(r"N" + var, f"N({var})", s)
    s = re.sub(r"(?<=[\d" + var + r")])(?=[(" + var + "SECLN])", "*", s)
    code = compile(s, "<expr>", "eval")
    return lambda v: eval(code, {**_FUNCS, var: v})  # noqa: S307 - test-only, generated input


def deriv(f, x, h=1e-5):
    return (f(x + h) - f(x - h)) / (2 * h)


def deriv2(f, x, h=1e-4):
    return (f(x + h) - 2 * f(x) + f(x - h)) / (h * h)


def value(text):
    text = text.strip()
    return Fraction(text)


def argopt(f, lo, hi, maximize=True, iters=200):
    """Ternary search for the optimum of a unimodal f on [lo, hi]."""
    sign = 1 if maximize else -1
    for _ in range(iters):
        m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        if sign * f(m1) < sign * f(m2):
            lo = m1
        else:
            hi = m2
    return (lo + hi) / 2


def parse_union(text):
    """'(-inf, -1) U (3, inf)' -> [(lo, hi)] with floats (inf allowed)."""
    pieces = []
    for part in text.split(" U "):
        a, b = part.strip()[1:-1].split(",")
        conv = lambda t: {"-inf": -math.inf, "inf": math.inf}.get(t.strip(), None)  # noqa: E731
        lo = conv(a) if conv(a) is not None else float(Fraction(a.strip()))
        hi = conv(b) if conv(b) is not None else float(Fraction(b.strip()))
        pieces.append((lo, hi))
    return pieces


def values_list(text):
    return sorted(Fraction(v.strip()) for v in text.split(","))


class _Base(SimpleTestCase):
    name = variant = None
    count = SAMPLES

    def samples(self, count=None):
        random.seed(0)
        gen = LOCAL_GENERATORS[self.name]
        for _ in range(count or self.count):
            problem, solution, _steps, _alts = gen(variant=self.variant)
            yield problem, solution.replace("$", "").strip()

    def search(self, pattern, problem):
        m = re.search(pattern, problem)
        self.assertIsNotNone(m, problem)
        return m

    def close(self, solution, expected, problem, tol=TOL):
        self.assertAlmostEqual(float(value(solution)), float(expected), delta=tol, msg=problem)

    def fx(self, problem, label="f(x)"):
        return py(self.search(re.escape(label) + r" = ([^$]+)\$", problem)[1])


# ------------------------------ derivatives in context ------------------------------

class ContextUnits(_Base):
    name, variant = "calc_derivative_in_context", "classic"

    def test(self):
        for problem, solution in self.samples():
            fu = self.search(r", in ([a-zA-Z ]+?), ", problem)[1]
            tu = self.search(r"\$[tx]\$ ([a-z]+?)s?[ .]", problem)[1]
            self.assertEqual(solution, f"{fu} per {tu}", problem)
            self.assertNotIn("Type the units", problem)


class ContextEstimate(_Base):
    name, variant = "calc_derivative_in_context", "estimate_from_rate"

    def test(self):
        for problem, solution in self.samples():
            f, a, base = self.search(r"\$(\w)\(" + NUM + r"\) = " + NUM + r"\$ and", problem).groups()
            rate = self.search(re.escape(f) + r"'\(" + re.escape(a) + r"\) = " + NUM + r"\$", problem)[1]
            x1 = self.search(r"estimate \$" + re.escape(f) + r"\(" + NUM + r"\)\$", problem)[1]
            expected = Fraction(base) + Fraction(rate) * (Fraction(x1) - Fraction(a))
            self.assertEqual(value(solution), expected, problem)


class ContextModelRate(_Base):
    name, variant = "calc_derivative_in_context", "model_rate"

    def test(self):
        for problem, solution in self.samples():
            label, var, body = self.search(r"\$(\w)\((\w)\) = ([^$]+)\$", problem).groups()
            f = py(body, var)
            if label == "C" and var == "x":
                at = float(self.search(r"C'\(" + NUM + r"\)", problem)[1])
            else:
                at = float(self.search(r"at \$" + var + r" = " + NUM + r"\$", problem)[1])
            rate = deriv(f, at, 1e-4)
            if "Round" in problem:
                self.close(solution, rate, problem)
            else:
                self.assertAlmostEqual(float(value(solution)), rate, delta=1e-5, msg=problem)
                if "/" in solution:
                    self.assertIn("fraction in the form a/b", problem)


# ------------------------------ local linear approximation ------------------------------

class LinearApproxPoly(_Base):
    name, variant = "calc_linear_approximation", "classic"

    def test(self):
        for problem, solution in self.samples():
            f = self.fx(problem)
            a = float(self.search(r"at \$x = " + INT + r"\$", problem)[1])
            x1 = float(self.search(r"approximate \$f\(" + NUM + r"\)\$", problem)[1])
            self.assertAlmostEqual(float(value(solution)), f(a) + deriv(f, a) * (x1 - a), delta=1e-6, msg=problem)


class LinearApproxRoot(_Base):
    name, variant = "calc_linear_approximation", "root"

    def test(self):
        for problem, solution in self.samples():
            cube = r"\sqrt[3]{x}" in problem
            a = int(self.search(r"at \$x = (\d+)\$", problem)[1])
            n = int(self.search(r"approximate \$\\sqrt(?:\[3\])?\{(\d+)\}\$", problem)[1])
            f = (lambda v: v ** (1 / 3)) if cube else math.sqrt
            # The tangent-line value, plus a sanity bound: it's close to the true root.
            expected = f(a) + deriv(f, a, 1e-4) * (n - a)
            self.assertAlmostEqual(float(value(solution)), expected, delta=1e-7, msg=problem)
            self.assertLess(abs(expected - f(n)), 0.1, problem)
            self.assertIn("fraction in the form a/b", problem)


class LinearApproxTranscendental(_Base):
    name, variant = "calc_linear_approximation", "transcendental"

    def test(self):
        for problem, solution in self.samples():
            f = self.fx(problem)
            a = float(self.search(r"at \$x = " + INT + r"\$", problem)[1])
            target = self.search(r"approximate \$(.+?)\$\.", problem)[1]
            x1 = float(re.findall(NUM, target)[-1])
            # Small numbers: a terminating decimal with at most 3 places, never a fraction.
            self.assertRegex(solution, r"^-?\d+(\.\d{1,3})?$", problem)
            self.assertAlmostEqual(float(value(solution)), f(a) + deriv(f, a) * (x1 - a), delta=1e-7, msg=problem)


class LinearApproxOverUnder(_Base):
    name, variant = "calc_linear_approximation", "over_or_under"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            a = float(self.search(r"at \$x = " + INT + r"\$", problem)[1])
            x1 = float(self.search(r"approximate \$f\(" + NUM + r"\)\$", problem)[1])
            if "f''(x) = " in problem:
                f2 = py(self.search(r"f''\(x\) = ([^$]+)\$", problem)[1])
                grid = [a + (x1 - a) * k / 50 for k in range(51)]
                signs = {f2(x) > 0 for x in grid}
                self.assertEqual(len(signs), 1, problem)
                over = not signs.pop()
            else:
                f = self.fx(problem)
                tangent = f(a) + deriv(f, a, 1e-6) * (x1 - a)
                self.assertGreater(abs(tangent - f(x1)), 1e-6, problem)
                over = tangent > f(x1)
            self.assertEqual(solution, "overestimate" if over else "underestimate", problem)
            seen.add(solution)
        self.assertEqual(seen, {"overestimate", "underestimate"})


# ------------------------------ increasing / decreasing ------------------------------

class _IncDec(_Base):
    def check(self, fp):
        for problem, solution in self.samples():
            want = 1 if "increasing?" in problem else -1
            f = fp(problem)
            pieces = parse_union(solution)
            for k in range(2400):
                x = -11.995 + 0.01 * k
                inside = any(lo < x < hi for lo, hi in pieces)
                self.assertEqual(inside, want * f(x) > 0, f"{problem} at x={x}: {solution}")
            self.assertIn("interval notation", problem)


class IncDecCubic(_IncDec):
    name, variant = "calc_increasing_decreasing", "classic"

    def test(self):
        self.check(lambda problem: (lambda g: (lambda x: deriv(g, x)))(self.fx(problem)))


class IncDecFromDerivative(_IncDec):
    name, variant = "calc_increasing_decreasing", "from_derivative"
    count = 500

    def test(self):
        self.check(lambda problem: self.fx(problem, "f'(x)"))


# ------------------------------ first / second derivative tests ------------------------------

def classify_by_sign(fp, c, eps=0.01):
    left, right = fp(c - eps), fp(c + eps)
    if left > 0 > right:
        return "relative maximum"
    if left < 0 < right:
        return "relative minimum"
    return "neither"


class FirstDerivativeClassify(_Base):
    name, variant = "calc_first_derivative_test", "classic"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            fp = self.fx(problem, "f'(x)")
            c = int(self.search(r"At \$x = " + INT + r"\$", problem)[1])
            self.assertAlmostEqual(fp(c), 0, delta=1e-9, msg=problem)
            self.assertEqual(solution, classify_by_sign(fp, c), problem)
            seen.add(solution)
        self.assertEqual(seen, {"relative maximum", "relative minimum", "neither"})


class FirstDerivativeLocate(_Base):
    name, variant = "calc_first_derivative_test", "locate"

    def test(self):
        for problem, solution in self.samples():
            fp = self.fx(problem, "f'(x)")
            kind = self.search(r"relative (maximum|minimum)\?", problem)[1]
            # Brute force: scan for sign changes of f' on a fine grid.
            xs = []
            for k in range(-700, 700):
                x = k / 100 + 0.005
                if fp(x) * fp(x + 0.01) < 0:
                    if (kind == "maximum") == (fp(x) > 0):
                        xs.append(Fraction(round((x + 0.005) * 2), 2))
            self.assertEqual(values_list(solution), sorted(xs), problem)


class SecondDerivativeCubic(_Base):
    name, variant = "calc_second_derivative_test", "classic"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            f = self.fx(problem)
            c = int(self.search(r"critical point at \$x = " + INT + r"\$", problem)[1])
            self.assertAlmostEqual(deriv(f, c), 0, delta=1e-5, msg=problem)
            second = deriv2(f, c, 1e-3)
            expected = ("inconclusive" if abs(second) < 1e-3 else
                        "relative minimum" if second > 0 else "relative maximum")
            self.assertEqual(solution, expected, problem)
            self.assertNotIn("Answer", problem)
            seen.add(solution)
        self.assertEqual(seen, {"relative maximum", "relative minimum", "inconclusive"})


class SecondDerivativeFromDerivative(_Base):
    name, variant = "calc_second_derivative_test", "from_derivative"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            fp = self.fx(problem, "f'(x)")
            c = int(self.search(r"f'\(" + INT + r"\) = 0", problem)[1])
            self.assertAlmostEqual(fp(c), 0, delta=1e-9, msg=problem)
            second = deriv(fp, c, 1e-4)
            expected = ("inconclusive" if abs(second) < 1e-4 else
                        "relative minimum" if second > 0 else "relative maximum")
            self.assertEqual(solution, expected, problem)
            seen.add(solution)
        self.assertEqual(seen, {"relative maximum", "relative minimum", "inconclusive"})


# ------------------------------ absolute extrema ------------------------------

class _Absolute(_Base):
    def best(self, problem):
        f = self.fx(problem)
        lo, hi = map(int, self.search(r"\$\[" + INT + ", " + INT + r"\]\$", problem).groups())
        grid = [lo + k / 100 for k in range(int((hi - lo) * 100) + 1)]
        pick = max if "maximum" in problem else min
        x = pick(grid, key=f)
        return x, f(x)


class AbsoluteValue(_Absolute):
    name, variant = "calc_absolute_extrema", "classic"

    def test(self):
        endpoint = interior = 0
        for problem, solution in self.samples():
            x, v = self.best(problem)
            self.assertAlmostEqual(float(value(solution)), v, delta=1e-6, msg=problem)
            lo, hi = map(int, self.search(r"\[" + INT + ", " + INT + r"\]", problem).groups())
            endpoint += abs(x - lo) < 1e-9 or abs(x - hi) < 1e-9
            interior += not (abs(x - lo) < 1e-9 or abs(x - hi) < 1e-9)
        self.assertGreater(endpoint, 50)
        self.assertGreater(interior, 50)


class AbsoluteLocation(_Absolute):
    name, variant = "calc_absolute_extrema", "location"

    def test(self):
        for problem, solution in self.samples():
            x, v = self.best(problem)
            self.assertAlmostEqual(float(value(solution)), x, delta=1e-6, msg=problem)


# ------------------------------ optimization ------------------------------

class OptimizationBox(_Base):
    name, variant = "calc_optimization", "classic"

    def test(self):
        for problem, solution in self.samples():
            side = int(self.search(r"a \$(\d+)\$ cm by", problem)[1])
            vol = lambda x: x * (side - 2 * x) ** 2  # noqa: E731
            x = argopt(vol, 0, side / 2)
            expected = vol(x) if "volume of the box" in problem else x
            self.assertAlmostEqual(float(value(solution)), expected, delta=1e-4, msg=problem)


class OptimizationFencing(_Base):
    name, variant = "calc_optimization", "fencing"

    def test(self):
        for problem, solution in self.samples():
            L = int(self.search(r"\$(\d+)\$ (?:meters of fencing|meters of fencing is)", problem)[1])
            if "river" in problem:
                area = lambda x: x * (L - 2 * x)  # noqa: E731
                x = argopt(area, 0, L / 2)
            else:
                area = lambda x: x * (L - 3 * x) / 2  # noqa: E731
                x = argopt(area, 0, L / 3)
            expected = area(x) if re.search(r"largest (total )?area (that|the pen)", problem) else x
            self.assertAlmostEqual(float(value(solution)), expected, delta=1e-4, msg=problem)


class OptimizationNumbers(_Base):
    name, variant = "calc_optimization", "numbers"

    def test(self):
        for problem, solution in self.samples():
            S = int(self.search(r"sum of \$(\d+)\$", problem)[1])
            q = (lambda x: x * (S - x) ** 2) if "xy^{2}" in problem else (lambda x: x * (S - x))
            self.assertAlmostEqual(float(value(solution)), q(argopt(q, 0, S)), delta=1e-4, msg=problem)


class OptimizationSurface(_Base):
    name, variant = "calc_optimization", "surface_area"

    def test(self):
        for problem, solution in self.samples():
            V = int(self.search(r"hold \$(\d+)\$ cubic inches", problem)[1])
            top = 2 if "closed" in problem else 1
            area = lambda x: top * x * x + 4 * V / x  # noqa: E731
            x = argopt(area, 0.01, 100, maximize=False)
            expected = area(x) if "surface area of the box" in problem else x
            self.assertAlmostEqual(float(value(solution)), expected, delta=1e-4, msg=problem)


class OptimizationDistance(_Base):
    name, variant = "calc_optimization", "distance"

    def test(self):
        for problem, solution in self.samples():
            a = int(self.search(r"the point \$\((\d+), 0\)\$", problem)[1])
            dist = lambda x: math.hypot(x - a, math.sqrt(x))  # noqa: E731
            x = argopt(dist, 0, 20, maximize=False)
            if "x-coordinate" in problem:
                self.assertAlmostEqual(float(value(solution)), x, delta=1e-6, msg=problem)
                self.assertIn("fraction in the form a/b", problem)
            else:
                self.close(solution, dist(x), problem)
                self.assertIn("nearest thousandth", problem)


# ------------------------------ implicit curves ------------------------------

def conic(text):
    """'2x^{2} + y^{2} + 4x - 6y = 21' -> F(x, y) = LHS - RHS, and the coefficient dict."""
    lhs, rhs = text.split("=")
    coef = {}
    for sign, k, body in re.findall(r"([+-]?)\s*(\d*)\s*(x\^\{2\}|y\^\{2\}|xy|x|y)", lhs):
        coef[body] = (-1 if sign == "-" else 1) * (int(k) if k else 1)
    R = int(rhs)
    terms = {"x^{2}": lambda x, y: x * x, "y^{2}": lambda x, y: y * y, "xy": lambda x, y: x * y,
             "x": lambda x, y: x, "y": lambda x, y: y}
    return (lambda x, y: sum(c * terms[b](x, y) for b, c in coef.items()) - R), coef, R


class _Tangents(_Base):
    def found(self, problem, horizontal):
        F, coef, R = conic(self.search(r"curve \$([^$]+)\$", problem)[1])
        A, B, C = coef.get("x^{2}", 0), coef.get("xy", 0), coef.get("y^{2}", 0)
        D, E = coef.get("x", 0), coef.get("y", 0)
        out = set()
        for k in range(-60, 61):
            x = k / 2
            # Points on the curve at this x: C y^2 + (Bx + E) y + (Ax^2 + Dx - R) = 0.
            b, c = B * x + E, A * x * x + D * x - R
            disc = b * b - 4 * C * c
            if disc < -1e-9:
                continue
            for y in {(-b + math.sqrt(max(disc, 0))) / (2 * C), (-b - math.sqrt(max(disc, 0))) / (2 * C)}:
                Fx = (F(x + 1e-6, y) - F(x - 1e-6, y)) / 2e-6
                Fy = (F(x, y + 1e-6) - F(x, y - 1e-6)) / 2e-6
                small, big = (Fx, Fy) if horizontal else (Fy, Fx)
                if abs(small) < 1e-5 and abs(big) > 1e-3:
                    out.add(Fraction(k, 2))
        return sorted(out)


class ImplicitHorizontal(_Tangents):
    name, variant = "calc_implicit_curve_behavior", "classic"

    def test(self):
        for problem, solution in self.samples():
            self.assertEqual(values_list(solution), self.found(problem, True), problem)


class ImplicitVertical(_Tangents):
    name, variant = "calc_implicit_curve_behavior", "vertical_tangent"

    def test(self):
        for problem, solution in self.samples():
            self.assertEqual(values_list(solution), self.found(problem, False), problem)


class ImplicitSecondDerivative(_Base):
    name, variant = "calc_implicit_curve_behavior", "second_derivative"

    def test(self):
        for problem, solution in self.samples():
            x0, y0 = map(int, self.search(r"point \$\(" + INT + ", " + INT + r"\)\$", problem).groups())
            m = re.search(r"\$xy = " + INT + r"\$", problem)
            if m:
                K = int(m[1])
                self.assertEqual(x0 * y0, K, problem)
                y = lambda x: K / x  # noqa: E731
            else:
                F, coef, R = conic(self.search(r"curve \$([^$]+)\$", problem)[1])
                p, q = coef.get("x^{2}", 0), coef.get("y^{2}", 0)
                self.assertEqual(F(x0, y0), 0, problem)
                y = lambda x: math.copysign(math.sqrt((R - p * x * x) / q), y0)  # noqa: E731
            want = deriv2(y, x0, 1e-4)
            self.assertLessEqual(value(solution).denominator, 100, problem)
            self.assertAlmostEqual(float(value(solution)), want, delta=1e-5 * max(1, abs(want)), msg=problem)
            self.assertIn("fraction in the form a/b", problem)


# ------------------------------ every typed form is graded right ------------------------------

class _Topic:
    id = 1

    def __init__(self, name):
        self.generator_name = name


class Acceptance(SimpleTestCase):
    def card(self, name, variant, want=lambda card: True, tries=400):
        random.seed(1)
        for _ in range(tries):
            card = _make_problem_for_topic(_Topic(name), variant=variant)
            if want(card):
                return card
        self.fail(f"no matching card for {name}[{variant}]")

    def ok(self, card, typed):
        return any(answer_matches(typed, s) for s in [card["solution"], *card["alternatives"]])

    def assertAccepts(self, card, *typed):
        for t in typed:
            self.assertTrue(self.ok(card, t), f"{t!r} rejected for {card['problem']} ({card['solution']})")

    def assertRejects(self, card, *typed):
        for t in typed:
            self.assertFalse(self.ok(card, t), f"{t!r} accepted for {card['problem']} ({card['solution']})")

    def dropdown(self, name, variant, options, count=200):
        """Every card is a dropdown of `options` (fixed, so its options don't give the answer away)."""
        random.seed(0)
        seen = set()
        for _ in range(count):
            card = _make_problem_for_topic(_Topic(name), variant=variant)
            self.assertEqual(card["choices"], list(options), card["problem"])
            self.assertIn(card["solution"], card["choices"])
            self.assertNotIn("Answer", card["problem"])
            seen.add(card["solution"])
        return seen

    def test_dropdowns(self):
        tests = [("calc_first_derivative_test", "classic", ["relative minimum", "relative maximum", "neither"]),
                 ("calc_second_derivative_test", "classic", ["relative minimum", "relative maximum", "inconclusive"]),
                 ("calc_second_derivative_test", "from_derivative",
                  ["relative minimum", "relative maximum", "inconclusive"]),
                 ("calc_linear_approximation", "over_or_under", ["overestimate", "underestimate"])]
        for name, variant, options in tests:
            self.assertEqual(self.dropdown(name, variant, options), set(options), f"{name}[{variant}]")

    def test_units_dropdown(self):
        """The units options are the card's rate, its inverse, the bare unit, and the rate's rate, sorted."""
        random.seed(0)
        for _ in range(200):
            card = _make_problem_for_topic(_Topic("calc_derivative_in_context"), variant="classic")
            rate = card["solution"]
            fu, tu = rate.split(" per ")
            choices = card["choices"]
            self.assertEqual(len(choices), 4, choices)
            self.assertEqual(choices, sorted(choices, key=str.lower))
            self.assertIn(rate, choices)
            self.assertIn(fu, choices)
            self.assertIn(f"{rate} per {tu}", choices)
            inverse = [c for c in choices if c.startswith(f"{tu}s per ")]
            self.assertEqual(len(inverse), 1, choices)
            self.assertNotIn("Type the units", card["problem"])
            for wrong in choices:
                if wrong != rate:
                    self.assertRejects(card, wrong)
        card = self.card("calc_derivative_in_context", "classic", lambda c: "in liters" in c["problem"])
        self.assertEqual(card["choices"], ["liters", "liters per minute", "liters per minute per minute",
                                           "minutes per liter"])

    def test_units(self):
        card = self.card("calc_derivative_in_context", "classic", lambda c: "in liters" in c["problem"])
        self.assertAccepts(card, "liters per minute", "L/min", "liters/minute", "liters per min", "Liters / Min")
        self.assertRejects(card, "liters", "minutes per liter", "liters per hour")
        card = self.card("calc_derivative_in_context", "classic", lambda c: "in miles" in c["problem"])
        self.assertAccepts(card, "mph", "mi/hr", "miles/h", "miles per hour")

    def test_estimate_with_units(self):
        card = self.card("calc_derivative_in_context", "estimate_from_rate", lambda c: "in gallons" in c["problem"])
        self.assertAccepts(card, card["solution"], f"{card['solution']} gallons", f"{card['solution']} gal")

    def test_linear_approximation(self):
        card = self.card("calc_linear_approximation", "root", lambda c: c["solution"] == "83/27")
        self.assertAccepts(card, "83/27", "3.074")
        self.assertRejects(card, "3.07", "3")
        card = self.card("calc_linear_approximation", "classic", lambda c: "." in c["solution"])
        self.assertAccepts(card, str(Fraction(card["solution"])))

    def test_over_under(self):
        over = self.card("calc_linear_approximation", "over_or_under", lambda c: c["solution"] == "overestimate")
        self.assertAccepts(over, "over", "Overestimate", "too high", "too large", "an overestimate")
        self.assertRejects(over, "under", "too low", "underestimate")
        under = self.card("calc_linear_approximation", "over_or_under", lambda c: c["solution"] == "underestimate")
        self.assertAccepts(under, "under", "too low", "too small")

    def test_intervals(self):
        card = self.card("calc_increasing_decreasing", "classic", lambda c: " U " in c["solution"])
        pieces = parse_union(card["solution"])
        a, b = int(pieces[0][1]), int(pieces[1][0])
        self.assertAccepts(card, f"(-inf, {a}] U [{b}, inf)", f"({b}, inf) U (-inf, {a})", f"x < {a} or x > {b}",
                           f"(-infinity, {a}) u ({b}, infinity)")
        self.assertRejects(card, f"({a}, {b})")
        card = self.card("calc_increasing_decreasing", "from_derivative", lambda c: " U " not in c["solution"]
                         and "inf" not in c["solution"])
        a, b = parse_union(card["solution"])[0]
        self.assertAccepts(card, f"[{int(a)}, {int(b)}]", f"{int(a)} < x < {int(b)}")

    def test_first_derivative_words(self):
        card = self.card("calc_first_derivative_test", "classic", lambda c: c["solution"] == "relative minimum")
        self.assertAccepts(card, "min", "local min", "Relative Minimum", "rel min", "local minimum", "minimum")
        self.assertRejects(card, "max", "neither", "relative maximum")
        card = self.card("calc_first_derivative_test", "classic", lambda c: c["solution"] == "neither")
        self.assertAccepts(card, "none", "neither max nor min", "no extremum")
        self.assertRejects(card, "min", "max")

    def test_locate_values(self):
        card = self.card("calc_first_derivative_test", "locate", lambda c: "," in c["solution"])
        xs = [v.strip() for v in card["solution"].split(",")]
        self.assertAccepts(card, ", ".join(reversed(xs)), " or ".join(f"x = {v}" for v in xs))
        self.assertRejects(card, xs[0])

    def test_second_derivative_words(self):
        card = self.card("calc_second_derivative_test", "from_derivative", lambda c: c["solution"] == "inconclusive")
        self.assertAccepts(card, "test fails", "no conclusion", "Inconclusive")
        self.assertRejects(card, "neither", "relative minimum")
        card = self.card("calc_second_derivative_test", "classic", lambda c: c["solution"] == "relative maximum")
        self.assertAccepts(card, "max", "local max", "rel. max")
        self.assertRejects(card, "min")

    def test_extrema_and_optimization(self):
        card = self.card("calc_absolute_extrema", "location")
        self.assertAccepts(card, f"x = {card['solution']}")
        card = self.card("calc_optimization", "classic", lambda c: "volume of the box" in c["problem"])
        self.assertAccepts(card, f"{card['solution']} cm^3", f"{card['solution']} cubic centimeters")
        self.assertRejects(card, str(int(card["solution"]) + 1))
        card = self.card("calc_optimization", "distance", lambda c: "x-coordinate" in c["problem"])
        self.assertAccepts(card, str(float(Fraction(card["solution"]))), f"x = {card['solution']}")

    def test_implicit(self):
        card = self.card("calc_implicit_curve_behavior", "vertical_tangent", lambda c: "," in c["solution"])
        a, b = [v.strip() for v in card["solution"].split(",")]
        self.assertAccepts(card, f"{b}, {a}", f"x = {a}, x = {b}", f"x = {b} or x = {a}")
        self.assertRejects(card, a)
        card = self.card("calc_implicit_curve_behavior", "second_derivative", lambda c: "/" in c["solution"])
        self.assertAccepts(card, card["solution"])
        self.assertRejects(card, "-" + card["solution"] if not card["solution"].startswith("-") else card["solution"][1:])


# A unit coefficient ("1t^{2}", "-1x") or a doubled sign ("+ -") anywhere in a problem or step.
_GLITCH = re.compile(r"(?<![\w.{(^])-?1(?:[xyt]|\sqrt|e\^)|\+\s*-|-\s*-|\+\s*\+")


class NoCoefficientGlitches(SimpleTestCase):
    def test(self):
        for name, gen in LOCAL_GENERATORS.items():
            if getattr(gen, "__module__", "") != calculus_applications.__name__:
                continue
            for variant in gen.variants:
                random.seed(0)
                for _ in range(300):
                    problem, _sol, steps, _alts = gen(variant=variant)
                    for text in [problem, *(s["text"] for s in steps), *(s["math"] or "" for s in steps)]:
                        self.assertIsNone(_GLITCH.search(text), f"{name}[{variant}]: {text}")
