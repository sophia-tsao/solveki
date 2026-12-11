"""Math-correctness tests for calculus_derivatives.py (AP Calculus Units 2-3).

Each test forces one variant, parses the problem text, recomputes the answer
independently (numerical differentiation, brute force, the problem's own
table), and checks the served solution over many seeded samples. The
acceptance tests serve real cards and type the answer in other correct ways.
"""
import math
import random
import re
from fractions import Fraction

from django.test import SimpleTestCase

from myapp.answers import answer_matches
from myapp.generators import LOCAL_GENERATORS
from myapp.generators import calculus_derivatives  # noqa: F401 - registers the generators
from myapp.views.problems import _make_problem_for_topic

SAMPLES = 1500
TOL = 0.0005 + 1e-9
INT = r"(-?\d+)"
FRACTION_HINT = "Express your answer as a fraction in the form a/b, or an integer."
ROUND = "Round your answer to the nearest thousandth."


# --- a small LaTeX -> Python evaluator for the expressions the problems print ---

def _group(s, i):
    """The ``{...}`` group starting at s[i] (or one character), and the index after it."""
    if s[i] != "{":
        return s[i], i + 1
    depth, j = 0, i
    while True:
        if s[j] == "{":
            depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1


def _paren(s, i):
    """The ``(...)`` group starting at s[i], and the index after it."""
    depth, j = 0, i
    while True:
        if s[j] == "(":
            depth += 1
        elif s[j] == ")":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1


_FUNCS = {r"\arcsin": "asin", r"\arccos": "acos", r"\arctan": "atan", r"\sin": "sin", r"\cos": "cos",
          r"\ln": "log"}


def _conv(s):
    out, i = "", 0
    while i < len(s):
        if s.startswith(r"\frac", i):
            a, i = _group(s, i + 5)
            b, i = _group(s, i)
            out += f"(({_conv(a)})/({_conv(b)}))"
        elif s.startswith(r"\sqrt[3]", i):
            a, i = _group(s, i + 8)
            out += f"cbrt({_conv(a)})"
        elif s.startswith(r"\sqrt", i):
            a, i = _group(s, i + 5)
            out += f"sqrt({_conv(a)})"
        elif s.startswith(r"\rp", i):
            a, i = _group(s, i + 3)
            p, i = _group(s, i)
            out += f"rp({_conv(a)},{p})"
        elif s.startswith(r"\pi", i):
            out += "pi"
            i += 3
        elif s.startswith(r"\cdot", i):
            out += "*"
            i += 5
        elif s[i] == "\\":
            name = next(n for n in sorted(_FUNCS, key=len, reverse=True) if s.startswith(n, i))
            i += len(name)
            power = None
            if s[i] == "^":
                power, i = _group(s, i + 1)
            if s[i] == "(":
                arg, i = _paren(s, i)
            else:  # \sin x
                arg, i = s[i], i + 1
            call = f"{_FUNCS[name]}({_conv(arg)})"
            out += call if power is None else f"({call})**({power})"
        elif s.startswith("e^", i):
            a, i = _group(s, i + 2)
            out += f"exp({_conv(a)})"
        elif s[i] == "^":
            a, i = _group(s, i + 1)
            out += f"**({_conv(a)})"
        elif s[i] == "|":
            j = s.index("|", i + 1)
            out += f"abs({_conv(s[i + 1:j])})"
            i = j + 1
        else:
            out += s[i]
            i += 1
    return out


def _cbrt(v):
    return math.copysign(abs(v) ** (1 / 3), v)


def _rp(v, p):
    """v^(p/3) for real v (odd root)."""
    return _cbrt(v) ** p


_NS = {"sqrt": math.sqrt, "cbrt": _cbrt, "rp": _rp, "asin": math.asin, "acos": math.acos, "atan": math.atan,
       "sin": math.sin, "cos": math.cos, "log": math.log, "exp": math.exp, "pi": math.pi, "abs": abs}


def to_python(tex):
    """Python source for a LaTeX expression in x."""
    tex = tex.replace(r"\left", "").replace(r"\right", "").replace(" ", "")
    # Odd roots of possibly negative bases: (x+2)^{1/3} -> \rp{x+2}{1}.
    tex = re.sub(r"(\([^()]*\)|x)\^\{(\d)/3\}", lambda m: rf"\rp{{{m[1]}}}{{{m[2]}}}", tex)
    src = _conv(tex)
    src = re.sub(r"(?<=[\d)])(?=[a-z(])", "*", src)
    src = re.sub(r"(?<=x)(?=[(\d])", "*", src)
    return src


def fn(tex):
    src = to_python(tex)
    return lambda x: eval(src, dict(_NS, x=x))  # noqa: S307 - test-only, generated input


def exact_fn(tex):
    """A polynomial in LaTeX evaluated exactly (Fractions in, Fractions out)."""
    src = re.sub(r"(?<![\w.])(\d+)", r"Fraction(\1)", to_python(tex))
    return lambda x: eval(src, {"Fraction": Fraction, "x": Fraction(x)})  # noqa: S307


def deriv(f, x, h=1e-5):
    return (f(x + h) - f(x - h)) / (2 * h)


def value(text):
    """A typed number ('3/4', '-2', '0.25') or a LaTeX one ('\\frac{\\pi}{6}', '-3')."""
    text = text.strip()
    if "\\" in text:
        return eval(to_python(text), dict(_NS))  # noqa: S307
    return Fraction(text)


def grid(problem):
    """The rows of the first LaTeX array table, as ``{label: [cells]}``."""
    body = re.search(r"\\begin\{array\}\{[^}]*\}(.*?)\\end\{array\}", problem).group(1)
    rows = [r.split("&") for r in body.split(r"\\ \hline")]
    return [(r[0].strip(), [int(v) for v in r[1:]]) for r in rows]


def cases(problem):
    m = re.search(r"\\begin\{cases\} (.+?), & x \\le (-?\d+) \\\\ (.+?), & x > -?\d+ \\end\{cases\}", problem)
    return m[1], int(m[2]), m[3]


def assert_dropdown(test, name, variant, options, count=200):
    """The served card is a dropdown of exactly `options`, and every option comes up."""
    random.seed(0)
    seen = set()
    for _ in range(count):
        card = _make_problem_for_topic(_Topic(name), variant=variant)
        test.assertEqual(card["choices"], options, card["problem"])
        test.assertIn(card["solution"], options, card["problem"])
        seen.add(card["solution"])
    test.assertEqual(seen, set(options))


class _Base(SimpleTestCase):
    name = variant = None
    count = SAMPLES

    def samples(self):
        random.seed(0)
        gen = LOCAL_GENERATORS[self.name]
        for _ in range(self.count):
            out = gen(variant=self.variant) if getattr(gen, "variants", None) else gen()
            self.assertEqual(len(out), 4)
            problem, solution, _steps, accepted = out
            self.assertIsInstance(accepted, list)
            yield problem, solution.replace("$", "").strip()

    def search(self, pattern, problem):
        m = re.search(pattern, problem)
        self.assertIsNotNone(m, problem)
        return m

    def f_of(self, problem):
        return self.search(r"f\(x\) = (.+?)\$", problem)[1]

    def exact(self, solution, expected, problem):
        self.assertIn(FRACTION_HINT, problem)
        self.assertEqual(Fraction(solution), Fraction(expected), problem)

    def near(self, solution, expected, problem, tol=1e-6):
        self.assertAlmostEqual(float(Fraction(solution)), expected, delta=tol * max(1, abs(expected)), msg=problem)


# --------------------------- 1. average / instantaneous rate ---------------------------

class AverageRate(_Base):
    name, variant = "calc_average_rate_of_change", "classic"

    def test(self):
        for problem, solution in self.samples():
            f = exact_fn(self.f_of(problem))
            a, b = map(int, self.search(r"\$\[" + INT + ", " + INT + r"\]\$", problem).groups())
            self.exact(solution, (f(b) - f(a)) / (b - a), problem)


class InstantaneousRate(_Base):
    name, variant = "calc_average_rate_of_change", "instantaneous"

    def test(self):
        for problem, solution in self.samples():
            f = fn(self.f_of(problem))
            c = int(self.search(r"at \$x = " + INT, problem)[1])
            self.assertEqual(int(solution), round(deriv(f, c)), problem)
            self.assertAlmostEqual(deriv(f, c), int(solution), delta=1e-4)


class RateFromTable(_Base):
    name, variant = "calc_average_rate_of_change", "from_table"

    def test(self):
        for problem, solution in self.samples():
            (_, ts), (_, vs) = grid(problem)
            t1, t2 = map(int, self.search(INT + r" \\le t \\le " + INT, problem).groups())
            v = dict(zip(ts, vs))
            self.exact(solution, Fraction(v[t2] - v[t1], t2 - t1), problem)
            self.assertRegex(problem, r"in [A-Za-z ]+ per [a-z]+\.")


# --------------------------- 2. estimate a derivative from a table ---------------------------

class EstimateBetween(_Base):
    name, variant = "calc_estimate_derivative_table", "classic"

    def test(self):
        for problem, solution in self.samples():
            (_, xs), (_, fs) = grid(problem)
            self.assertEqual(len(set(b - a for a, b in zip(xs, xs[1:]))) > 1, True, "unequal spacing")
            c = int(self.search(r"contains \$x = " + INT, problem)[1])
            self.assertNotIn(c, xs)
            lo = max(x for x in xs if x < c)
            hi = min(x for x in xs if x > c)
            f = dict(zip(xs, fs))
            self.exact(solution, Fraction(f[hi] - f[lo], hi - lo), problem)


class EstimateAtPoint(_Base):
    name, variant = "calc_estimate_derivative_table", "at_table_point"

    def test(self):
        for problem, solution in self.samples():
            (_, xs), (_, fs) = grid(problem)
            c = int(self.search(r"estimate \$f'\(" + INT + r"\)|Estimate \$f'\(" + INT, problem).group(2))
            i = xs.index(c)
            self.assertTrue(0 < i < len(xs) - 1)
            self.exact(solution, Fraction(fs[i + 1] - fs[i - 1], xs[i + 1] - xs[i - 1]), problem)


# --------------------------- 3. differentiability ---------------------------

def one_sided(f, c, h=1e-9):
    return (f(c) - f(c - h)) / h, (f(c + h) - f(c)) / h


class DifferentiabilityWhere(_Base):
    name, variant = "calc_differentiability", "classic"

    def test(self):
        for problem, solution in self.samples():
            f = fn(self.f_of(problem))
            c = int(solution)
            left, right = one_sided(f, c, 1e-7)
            self.assertTrue(abs(left - right) > 0.5 or max(abs(left), abs(right)) > 100, problem)
            # Every other integer point nearby is smooth.
            for x in range(c - 6, c + 7):
                if x != c:
                    l2, r2 = one_sided(f, x, 1e-6)
                    self.assertAlmostEqual(l2, r2, delta=1e-3, msg=problem)


class DifferentiabilityPiecewise(_Base):
    name, variant = "calc_differentiability", "piecewise_classify"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            left, c, right = cases(problem)
            p, q = exact_fn(left), exact_fn(right)
            if p(c) != q(c):
                expected = "not continuous"
            elif abs(deriv(fn(left), c) - deriv(fn(right), c)) < 1e-4:
                expected = "differentiable"
            else:
                expected = "continuous but not differentiable"
            self.assertEqual(solution, expected, problem)
            self.assertNotIn("Answer", problem)
            seen.add(expected)
        self.assertEqual(len(seen), 3)

    def test_dropdown(self):
        assert_dropdown(self, self.name, self.variant,
                        ["differentiable", "continuous but not differentiable", "not continuous"])


class DifferentiabilityFeature(_Base):
    name, variant = "calc_differentiability", "cusp_or_vertical_tangent"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            f = fn(self.f_of(problem))
            c = int(self.search(r"differentiable at \$x = " + INT, problem)[1])
            left, right = one_sided(f, c, 1e-9)
            if max(abs(left), abs(right)) < 100:
                self.assertGreater(abs(left - right), 0.5, problem)
                expected = "corner"
            elif left * right < 0:
                expected = "cusp"
            else:
                expected = "vertical tangent"
            self.assertEqual(solution, expected, problem)
            self.assertNotIn("Answer", problem)
            seen.add(expected)
        self.assertEqual(len(seen), 3)

    def test_dropdown(self):
        assert_dropdown(self, self.name, self.variant, ["corner", "cusp", "vertical tangent"])


# --------------------------- 4. normal line ---------------------------

def line(solution):
    """(slope, intercept) of a typed ``y = ...`` line, exactly."""
    rhs = solution.split("=", 1)[1].replace(" ", "")
    rhs = re.sub(r"(?<=[\d)])x", "*x", rhs)
    src = re.sub(r"(\d+)", r"Fraction(\1)", rhs)
    at = lambda x: eval(src, {"Fraction": Fraction, "x": Fraction(x)})  # noqa: E731,S307
    return at(1) - at(0), at(0)


class NormalLine(_Base):
    name, variant = "calc_normal_line", "classic"

    def test(self):
        vertical = 0
        for problem, solution in self.samples():
            tex = self.f_of(problem)
            c = int(self.search(r"at \$x = " + INT, problem)[1])
            m = round(deriv(fn(tex), c))
            y0 = exact_fn(tex)(c)
            if m == 0:
                vertical += 1
                self.assertEqual(solution, f"x = {c}", problem)
                continue
            slope, intercept = line(solution)
            self.assertEqual(slope, Fraction(-1, m), problem)
            self.assertEqual(intercept, y0 - slope * c, problem)
        self.assertGreater(vertical, 0)

    def test_normal_poly_caps(self):
        # _normal_poly keeps 1 <= |f'(c)| <= 6, |f(c)| <= 30 and the normal's
        # intercept numerator <= 40, so the intercept denominator divides f'(c)
        # and is at most 6.
        from myapp.generators.calculus_derivatives import (
            _normal_poly, _poly_deriv, _poly_eval)
        random.seed(0)
        for _ in range(SAMPLES):
            poly, c = _normal_poly(-3, 3)
            m = _poly_eval(_poly_deriv(poly), c)
            y0 = _poly_eval(poly, c)
            b = y0 + Fraction(c, m)
            self.assertTrue(1 <= abs(m) <= 6, (poly, c))
            self.assertLessEqual(abs(y0), 30, (poly, c))
            self.assertLessEqual(b.denominator, 6, (poly, c))
            self.assertLessEqual(abs(b.numerator), 40, (poly, c))

    def test_served_intercept_within_caps(self):
        for problem, solution in self.samples():
            if solution.startswith("x ="):
                continue
            slope, intercept = line(solution)
            self.assertLessEqual(slope.denominator, 6, problem)
            self.assertLessEqual(intercept.denominator, 6, problem)
            self.assertLessEqual(abs(intercept.numerator), 40, problem)


class NormalSlope(_Base):
    name, variant = "calc_normal_line", "slope_only"

    def test(self):
        for problem, solution in self.samples():
            c = int(self.search(r"at \$x = " + INT, problem)[1])
            m = round(deriv(fn(self.f_of(problem)), c))
            self.exact(solution, Fraction(-1, m), problem)


# --------------------------- 5. piecewise differentiable ---------------------------

def pair(solution):
    a, b = solution.strip("()").split(",")
    return Fraction(a), Fraction(b)


class PiecewiseLinearPiece(_Base):
    name, variant = "calc_piecewise_differentiable", "classic"

    def test(self):
        for problem, solution in self.samples():
            left, c, right = cases(problem)
            self.assertEqual(right, "ax + b")
            a, b = pair(solution)
            p = exact_fn(left)
            self.assertEqual(a * c + b, p(c), problem)  # continuous
            self.assertAlmostEqual(float(a), deriv(fn(left), c), delta=1e-4, msg=problem)  # smooth


class PiecewiseQuadraticPiece(_Base):
    name, variant = "calc_piecewise_differentiable", "quadratic_piece"

    def test(self):
        for problem, solution in self.samples():
            left, c, right = cases(problem)
            self.assertEqual(left, "ax^{2} + b")
            a, b = pair(solution)
            q = exact_fn(right)
            self.assertEqual(a * c * c + b, q(c), problem)
            self.assertAlmostEqual(float(2 * a * c), deriv(fn(right), c), delta=1e-4, msg=problem)


# --------------------------- 6. power rule ---------------------------

class PowerRuleRational(_Base):
    name, variant = "calc_power_rule_rational_exponent", "classic"

    def test(self):
        for problem, solution in self.samples():
            self.assertIn(FRACTION_HINT, problem)
            c = int(self.search(r"Find \$f'\(" + INT + r"\)", problem)[1])
            self.assertGreater(c, 0) if "sqrt" in problem else None
            self.near(solution, deriv(fn(self.f_of(problem)), c, 1e-6), problem, 1e-5)
            self.assertLessEqual(Fraction(solution).denominator, 200, problem)


# --------------------------- 7. inverse function ---------------------------

def solve_increasing(f, target, lo=-20.0, hi=20.0):
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


class InverseFunction(_Base):
    name, variant = "calc_inverse_function_derivative", "classic"

    def test(self):
        for problem, solution in self.samples():
            f = fn(self.search(r"f\(x\) = (.+?)\$, and", problem)[1])
            b = int(self.search(r"Find \$g'\(" + INT, problem)[1])
            a = solve_increasing(f, b)
            self.assertAlmostEqual(a, round(a), delta=1e-6, msg="the hint promises an integer")
            self.assertIn(FRACTION_HINT, problem)
            self.near(solution, 1 / deriv(f, a), problem)


class InverseFromTable(_Base):
    name, variant = "calc_inverse_function_derivative", "from_table"

    def test(self):
        for problem, solution in self.samples():
            (_, xs), (_, fs), (_, fps) = grid(problem)
            self.assertEqual(fs, sorted(set(fs)), "f is increasing")
            b = int(self.search(r"Find \$g'\(" + INT, problem)[1])
            self.exact(solution, Fraction(1, fps[fs.index(b)]), problem)


# --------------------------- 8. inverse trig ---------------------------

class InverseTrig(_Base):
    name, variant = "calc_inverse_trig_derivative", "classic"

    def test(self):
        for problem, solution in self.samples():
            x0 = int(self.search(r"Find \$f'\(" + INT, problem)[1])
            self.assertIn(FRACTION_HINT, problem)
            self.near(solution, deriv(fn(self.f_of(problem)), x0, 1e-6), problem, 1e-5)


class InverseTrigChain(InverseTrig):
    variant = "with_chain_rule"


# --------------------------- 9. chain rule variants ---------------------------

class _ChainPoint(_Base):
    name = "calc_chain_rule"

    def test(self):
        if self.variant is None:
            self.skipTest("base class")
        rounded = 0
        for problem, solution in self.samples():
            point = self.search(r"Find \$f'(?:\\left)?\((.+?)(?:\\right)?\)\$", problem)[1]
            x0 = float(value(point))
            expected = deriv(fn(self.f_of(problem)), x0, 1e-6)
            if ROUND in problem:
                rounded += 1
                self.assertAlmostEqual(float(solution), expected, delta=TOL, msg=problem)
            else:
                self.assertIn(FRACTION_HINT, problem) if "/" in solution else None
                self.near(solution, expected, problem, 1e-5)
                self.assertNotIn(".", solution)
        self.check_rounded(rounded)

    def check_rounded(self, rounded):
        pass


class ChainNestedTrigExp(_ChainPoint):
    variant = "nested_trig_exp"

    def check_rounded(self, rounded):
        self.assertTrue(0 < rounded < self.count)


class ChainLogRoot(_ChainPoint):
    variant = "log_or_root"

    def check_rounded(self, rounded):
        self.assertEqual(rounded, 0)


class ChainPowerOfTrig(_ChainPoint):
    variant = "power_of_trig"

    def check_rounded(self, rounded):
        self.assertTrue(0 < rounded < self.count)


# --------------------------- acceptance of other correct typings ---------------------------

class _Topic:
    id = 1

    def __init__(self, name):
        self.generator_name = name


class Acceptance(SimpleTestCase):
    def card(self, name, variant, where=lambda card: True):
        random.seed(1)
        for _ in range(500):
            card = _make_problem_for_topic(_Topic(name), variant=variant)
            if where(card):
                return card
        self.fail(f"no card for {name}[{variant}] matched")

    def accepts(self, card, typed):
        return any(answer_matches(typed, s) for s in [card["solution"], *card["alternatives"]])

    def test_normal_line_any_term_order(self):
        card = self.card("calc_normal_line", "classic", lambda c: c["solution"].startswith("y") and "/" in c["solution"])
        m, b = line(card["solution"])
        self.assertTrue(self.accepts(card, f"y = {b} + ({m})x".replace("+ (-", "- (")))
        self.assertTrue(self.accepts(card, f"y={m.numerator}x/{m.denominator}+{b}".replace("+-", "-")))
        self.assertFalse(self.accepts(card, f"y = {-1 / m}x + {b}"))

    def test_piecewise_named_pair(self):
        card = self.card("calc_piecewise_differentiable", "classic", lambda c: pair(c["solution"])[0] != pair(c["solution"])[1])
        a, b = pair(card["solution"])
        self.assertTrue(self.accepts(card, f"a = {a}, b = {b}"))
        self.assertTrue(self.accepts(card, f"b={b}, a={a}"))
        self.assertFalse(self.accepts(card, f"({b}, {a})"))

    def test_classification_synonyms(self):
        card = self.card("calc_differentiability", "piecewise_classify", lambda c: c["solution"] == "not continuous")
        for typed in ("discontinuous", "Neither", "not continuous"):
            self.assertTrue(self.accepts(card, typed), typed)
        self.assertFalse(self.accepts(card, "differentiable"))
        card = self.card("calc_differentiability", "piecewise_classify",
                         lambda c: c["solution"] == "continuous but not differentiable")
        self.assertTrue(self.accepts(card, "continuous, not differentiable"))
        self.assertFalse(self.accepts(card, "neither"))

    def test_feature_synonyms(self):
        card = self.card("calc_differentiability", "cusp_or_vertical_tangent", lambda c: c["solution"] == "vertical tangent")
        self.assertTrue(self.accepts(card, "a vertical tangent line"))
        self.assertFalse(self.accepts(card, "cusp"))
        card = self.card("calc_differentiability", "cusp_or_vertical_tangent", lambda c: c["solution"] == "corner")
        self.assertTrue(self.accepts(card, "sharp corner"))
        self.assertFalse(self.accepts(card, "vertical tangent"))

    def test_where_not_differentiable_as_equation(self):
        card = self.card("calc_differentiability", "classic")
        self.assertTrue(self.accepts(card, f"x = {card['solution']}"))
        self.assertFalse(self.accepts(card, f"x = {int(card['solution']) + 1}"))

    def test_rate_with_units(self):
        card = self.card("calc_average_rate_of_change", "from_table", lambda c: "liters" in c["problem"])
        self.assertTrue(self.accepts(card, f"{card['solution']} liters per hour"))
        self.assertTrue(self.accepts(card, f"{card['solution']} L/hr"))
        self.assertFalse(self.accepts(card, f"{card['solution']} liters per minute"))

    def test_fraction_as_decimal_and_rounded_truncation(self):
        card = self.card("calc_inverse_trig_derivative", "classic", lambda c: c["solution"] in ("1/4", "-1/4", "3/4"))
        self.assertTrue(self.accepts(card, str(float(Fraction(card["solution"])))))
        card = self.card("calc_chain_rule", "power_of_trig", lambda c: "." in c["solution"])
        exact = abs(float(card["solution"]))
        self.assertTrue(self.accepts(card, card["solution"]))
        self.assertFalse(self.accepts(card, str(round(exact + 0.01, 3))))


class ShortAnswers(SimpleTestCase):
    """Every @_short variant serves a friendly fraction: denominator <= 12 and
    numerator (or integer) at most its max_num. `_short` gives up after 1000
    redraws and serves whatever it last drew, so this catches a variant whose
    draws rarely meet the caps."""

    # (generator, variant, max_num) -- the caps on each @_short decorator.
    CASES = [
        ("calc_average_rate_of_change", "classic", 60),
        ("calc_average_rate_of_change", "instantaneous", 60),
        ("calc_average_rate_of_change", "from_table", 99),
        ("calc_power_rule_rational_exponent", None, 99),
        ("calc_inverse_function_derivative", "classic", 99),
        ("calc_inverse_trig_derivative", "classic", 99),
        ("calc_inverse_trig_derivative", "with_chain_rule", 99),
        ("calc_chain_rule", "log_or_root", 99),
    ]
    MAX_DEN = 12

    def test_caps(self):
        for name, variant, max_num in self.CASES:
            gen = LOCAL_GENERATORS[name]
            random.seed(0)
            for _ in range(500):
                problem, solution = (gen(variant=variant) if variant else gen())[:2]
                value = Fraction(solution.replace("$", "").strip())
                label = f"{name}[{variant}]: {problem}"
                self.assertLessEqual(value.denominator, self.MAX_DEN, label)
                self.assertLessEqual(abs(value.numerator), max_num, label)

    def test_caps_match_the_decorators(self):
        # Keep CASES honest: read the decorator caps from the source.
        import inspect
        source = inspect.getsource(calculus_derivatives)
        caps = re.findall(r"@_short\((?:max_num=(\d+))?\)\ndef (\w+)", source)
        by_fn = {fn: int(cap or 99) for cap, fn in caps}
        self.assertEqual(by_fn.get("calc_average_rate_of_change"), 60)
        self.assertEqual(by_fn.get("_rate_instantaneous"), 60)
        self.assertEqual(len(by_fn), len(self.CASES), by_fn)
