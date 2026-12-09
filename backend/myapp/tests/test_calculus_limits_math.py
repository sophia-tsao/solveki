"""Math-correctness tests for the AP Calculus Unit 1 generators (calculus_limits.py).

Each test forces one variant, parses the problem text, recomputes the answer
independently (evaluating the parsed expression numerically near the point, at
huge |x|, or by brute force over a table), and checks the served solution and
the answer-format sentence, over 2000 seeded samples. The acceptance tests
serve real cards and check that realistic alternate typings are graded right.
"""
import math
import random
import re
from fractions import Fraction

from django.test import SimpleTestCase

from myapp.answers import answer_matches
from myapp.generators import LOCAL_GENERATORS
from myapp.generators import calculus_limits  # noqa: F401 - registers the generators
from myapp.views.problems import _make_problem_for_topic

SAMPLES = 2000
INT = r"(-?\d+)"
FRACTION_HINT = "Express your answer as a fraction in the form a/b, or an integer."
INF = {"inf", "-inf"}


# --- a small LaTeX -> Python evaluator (test-only, for generated input) ---

def _braced(text, start):
    """The contents of the brace group opening at text[start], and the index after it."""
    assert text[start] == "{", text[start:]
    depth = 0
    for i in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return text[start + 1:i], i + 1
    raise ValueError(text)


def _fracs(text):
    out, i = "", 0
    while True:
        j = text.find(r"\frac", i)
        if j < 0:
            return out + text[i:]
        top, k = _braced(text, j + 5)
        bottom, k = _braced(text, k)
        out += text[i:j] + f"(({_fracs(top)})/({_fracs(bottom)}))"
        i = k


def to_py(tex):
    t = tex.replace(r"\left", "").replace(r"\right", "").replace(r"\cdot", "*").replace(" ", "")
    t = _fracs(t)
    t = t.replace(r"\sqrt", "Q").replace(r"\sin", "S").replace(r"\cos", "C").replace(r"\tan", "T")
    t = re.sub(r"e\^\{([^{}]*)\}", r"E(\1)", t)
    t = re.sub(r"\^\{([^{}]*)\}", r"**(\1)", t)
    t = t.replace("^", "**").replace("{", "(").replace("}", ")").replace("[", "(").replace("]", ")")
    t = re.sub(r"(?<=[\dx)])(?=[x(SCTQE])", "*", t)
    return t


FUNCS = {"S": math.sin, "C": math.cos, "T": math.tan, "Q": math.sqrt, "E": math.exp}


def fn(tex):
    code = compile(to_py(tex), "<tex>", "eval")
    return lambda v: eval(code, {**FUNCS, "x": v})  # noqa: S307 - test-only, generated input


def cases(problem):
    """The rows of the first piecewise definition as (callable, condition-callable, expr)."""
    body = re.search(r"\\begin\{cases\}(.*?)\\end\{cases\}", problem).group(1)
    rows = []
    for row in body.split(r"\\"):
        expr, cond = (part.strip() for part in row.split("&"))
        rows.append((fn(expr), condition(cond), expr))
    return rows


def condition(cond):
    m = re.fullmatch(INT + r" \\le x \\le " + INT, cond)
    if m:
        lo, hi = int(m[1]), int(m[2])
        return lambda v: lo <= v <= hi
    op, c = re.fullmatch(r"x (<|>|=|\\le|\\ge) " + INT, cond).groups()
    c = int(c)
    return {"<": lambda v: v < c, ">": lambda v: v > c, "=": lambda v: v == c,
            r"\le": lambda v: v <= c, r"\ge": lambda v: v >= c}[op]


def piecewise(rows):
    def f(v):
        hits = [g for g, cond, _ in rows if cond(v)]
        assert len(hits) <= 1
        return hits[0](v) if hits else None
    return f


def table(problem):
    """The (xs, ys) columns of the problem's two-row x | f(x) table."""
    body = re.search(r"\\begin\{array\}\{c\|c+\}(.*?)\\end\{array\}", problem).group(1)
    top, bottom = body.split(r"\\ \hline")
    xs = [c.strip() for c in top.split("&")]
    ys = [c.strip() for c in bottom.split("&")]
    assert xs[0] == "x" and ys[0] == "f(x)", body
    return xs[1:], ys[1:]


def value(text):
    """A typed number (int, fraction, decimal) as a Fraction."""
    return Fraction(text.strip())


def int_roots(f, lo=-12, hi=12):
    return [r for r in range(lo, hi + 1) if f(r) == 0]


def lim_point(problem):
    """(c, side) from the problem's limit, side '' / '-' / '+'."""
    m = re.search(r"\\lim_\{x \\to " + INT + r"(?:\^\{([-+])\})?\}", problem)
    return int(m[1]), m[2] or ""


def lim_body(problem):
    return re.search(r"\\lim_\{x \\to [^}]*(?:\})?\} (.+?)\$", problem).group(1)


def numeric_side(f, c, side, h=1e-7):
    return f(c - h) if side == "-" else f(c + h)


def classify_side(v, big=1e4):
    return "inf" if v > big else "-inf" if v < -big else v


class _Base(SimpleTestCase):
    name = variant = None

    def samples(self, count=SAMPLES):
        if self.variant is None:
            self.skipTest("shared base class")
        random.seed(0)
        gen = LOCAL_GENERATORS[self.name]
        for _ in range(count):
            problem, solution, steps, accepted = gen(variant=self.variant)
            self.assertIsInstance(accepted, list)
            yield problem, solution.replace("$", "").strip()

    def search(self, pattern, problem):
        m = re.search(pattern, problem)
        self.assertIsNotNone(m, problem)
        return m

    def exact(self, solution, expected, problem):
        if isinstance(expected, str):
            self.assertEqual(solution, expected, problem)
        else:
            self.assertEqual(value(solution), Fraction(expected), problem)
            self.assertNotIn(".", solution, problem)

    def close(self, solution, expected, problem, tol=1e-6):
        self.assertAlmostEqual(float(value(solution)), expected, delta=tol * max(1, abs(expected)), msg=problem)


# --- 1.4 limits from a table ---

class _Table(_Base):
    name = "calc_limit_from_table"

    def check(self):
        for problem, solution in self.samples():
            self.assertIn("type DNE", problem)
            a = int(self.search(r"near \$" + INT + r"\$", problem)[1])
            xs, ys = table(problem)
            pts = [(Fraction(x), Fraction(y)) for x, y in zip(xs, ys) if Fraction(x) != a]
            left = sorted((p for p in pts if p[0] < a), key=lambda p: a - p[0])
            right = sorted((p for p in pts if p[0] > a), key=lambda p: p[0] - a)
            self.assertEqual((len(left), len(right)), (2, 2), problem)

            def extrapolate(near, mid):
                # Values are linear in the distance h from a: L = y(h1) - (y(h2) - y(h1)) h1 / (h2 - h1).
                h1, h2 = abs(near[0] - a), abs(mid[0] - a)
                return near[1] - (mid[1] - near[1]) * h1 / (h2 - h1)
            lv, rv = extrapolate(left[0], left[1]), extrapolate(right[0], right[1])
            # The values really are approaching: the nearer one is closer to the limit.
            self.assertLess(abs(left[0][1] - lv), abs(left[1][1] - lv) + Fraction(1, 10**9))
            self.assertLess(abs(right[0][1] - rv), abs(right[1][1] - rv) + Fraction(1, 10**9))
            c, side = lim_point(problem)
            self.assertEqual(c, a)
            expected = lv if side == "-" else rv if side == "+" else (lv if lv == rv else "DNE")
            yield problem, solution, expected, side, lv == rv


class TableTwoSided(_Table):
    variant = "classic"

    def test(self):
        for problem, solution, expected, side, agree in self.check():
            self.assertTrue(agree and side == "")
            self.exact(solution, expected, problem)


class TableDne(_Table):
    variant = "dne"

    def test(self):
        for problem, solution, expected, side, agree in self.check():
            self.assertFalse(agree)
            self.assertEqual(solution, "DNE")
            self.assertEqual(expected, "DNE")


class TableOneSided(_Table):
    variant = "one_sided"

    def test(self):
        for problem, solution, expected, side, agree in self.check():
            self.assertIn(side, "-+")
            self.exact(solution, expected, problem)


# --- 1.5 piecewise limits and limit properties ---

def side_limits(rows, c):
    f = piecewise(rows)
    return round(f(c - 1e-9), 4), round(f(c + 1e-9), 4)


class PiecewiseOneSided(_Base):
    name, variant = "calc_piecewise_limit", "classic"

    def test(self):
        for problem, solution in self.samples():
            c, side = lim_point(problem)
            self.assertIn(side, "-+")
            lv, rv = side_limits(cases(problem), c)
            self.exact(solution, round(lv if side == "-" else rv), problem)


class PiecewiseTwoSided(_Base):
    name, variant = "calc_piecewise_limit", "two_sided"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            self.assertIn("type DNE", problem)
            c, side = lim_point(problem)
            self.assertEqual(side, "")
            lv, rv = side_limits(cases(problem), c)
            self.exact(solution, round(lv) if lv == rv else "DNE", problem)
            seen.add(solution == "DNE")
        self.assertEqual(seen, {True, False})


class LimitProperties(_Base):
    name, variant = "calc_piecewise_limit", "limit_properties"

    def test(self):
        for problem, solution in self.samples():
            self.assertIn(FRACTION_HINT, problem)
            A = int(self.search(r"f\(x\) = " + INT + r"\$", problem)[1])
            B = int(self.search(r"g\(x\) = " + INT + r"\$", problem)[1])
            expr = self.search(r"Find \$\\lim_\{x \\to -?\d+\} (.+?)\$", problem)[1]
            expr = expr.replace("f(x)", f"({A})").replace("g(x)", f"({B})")
            expected = eval(to_py(expr).replace("/", "*Fraction(1)/"), {"Fraction": Fraction})  # noqa: S307
            self.exact(solution, expected, problem)


# --- 1.7 complex fractions ---

class _NearPoint(_Base):
    def test(self):
        for problem, solution in self.samples():
            self.assertIn(FRACTION_HINT, problem)
            c, _ = lim_point(problem)
            f = fn(lim_body(problem))
            h = 1e-5
            self.close(solution, (f(c - h) + f(c + h)) / 2, problem, 1e-6)
            self.assertEqual(str(value(solution)), solution, problem)


class ComplexFraction(_NearPoint):
    name, variant = "calc_limit_complex_fraction", "classic"


class ComplexFractionShifted(_NearPoint):
    name, variant = "calc_limit_complex_fraction", "shifted"


class ComplexFractionSquares(_NearPoint):
    name, variant = "calc_limit_complex_fraction", "difference_of_squares"


# --- 1.8 squeeze theorem and special trig limits ---

class _AtZero(_Base):
    name = "calc_squeeze_theorem"
    hint = True

    def test(self):
        for problem, solution in self.samples():
            if self.hint:
                self.assertIn(FRACTION_HINT, problem)
            c, _ = lim_point(problem)
            self.assertEqual(c, 0)
            f = fn(lim_body(problem))
            h = 1e-4
            self.close(solution, (f(-h) + f(h)) / 2, problem, 1e-5)


class SqueezeSpecialSine(_AtZero):
    variant = "classic"


class SqueezeTangent(_AtZero):
    variant = "tangent"


class SqueezeOneMinusCos(_AtZero):
    variant = "one_minus_cosine"


class SqueezeOscillating(_AtZero):
    variant, hint = "oscillating", False


class SqueezeBounds(_Base):
    name, variant = "calc_squeeze_theorem", "bounding_functions"

    def test(self):
        for problem, solution in self.samples():
            g = fn(self.search(r"g\(x\) = ([^$]+)\$", problem)[1])
            h = fn(self.search(r"h\(x\) = ([^$]+)\$", problem)[1])
            c, _ = lim_point(problem)
            self.assertEqual(g(c), h(c), problem)
            for d in (0.5, 0.1, 0.01, -0.01, -0.1, -0.5):
                self.assertLessEqual(g(c + d), h(c + d) + 1e-12, problem)
            self.exact(solution, g(c), problem)


# --- 1.10 classify a discontinuity ---

def kind_at(f, c, defined):
    lv, rv = classify_side(f(c - 1e-7)), classify_side(f(c + 1e-7))
    if lv in INF or rv in INF:
        return "infinite"
    if abs(lv - rv) > 1e-4:
        return "jump"
    return "removable" if defined is None or abs(defined - lv) > 1e-4 else "continuous"


class ClassifyRational(_Base):
    name, variant = "calc_classify_discontinuity", "classic"

    def test(self):
        for problem, solution in self.samples():
            self.assertNotIn("Answer", problem)
            frac = self.search(r"f\(x\) = (\\frac.+)\$ have", problem)[1]
            top, k = _braced(frac, 5)
            bottom, _ = _braced(frac, k)
            N, D = fn(top), fn(bottom)
            c = int(self.search(r"at \$x = " + INT, problem)[1])
            self.assertEqual(D(c), 0)
            self.assertEqual(solution, kind_at(lambda v: N(v) / D(v), c, None), problem)


class ClassifyPiecewise(_Base):
    name, variant = "calc_classify_discontinuity", "piecewise"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            self.assertNotIn("Answer", problem)
            c = int(self.search(r"at \$x = " + INT, problem)[1])
            f = piecewise(cases(problem))
            self.assertEqual(solution, kind_at(f, c, f(c)), problem)
            seen.add(solution)
        self.assertEqual(seen, {"removable", "jump", "infinite"})


# --- 1.11-1.12 continuity ---

class ContinuityAtPoint(_Base):
    name, variant = "calc_continuity", "classic"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            self.assertNotIn("Answer", problem)
            c = int(self.search(r"continuous at \$x = " + INT, problem)[1])
            f = piecewise(cases(problem))
            self.assertIsNotNone(f(c))
            yes = kind_at(f, c, f(c)) == "continuous"
            self.assertEqual(solution, "yes" if yes else "no", problem)
            seen.add(solution)
        self.assertEqual(seen, {"yes", "no"})


def rational(problem, pattern):
    frac = re.search(pattern, problem).group(1)
    top, k = _braced(frac, 5)
    bottom, _ = _braced(frac, k)
    return fn(top), fn(bottom)


class ContinuityList(_Base):
    name, variant = "calc_continuity", "list_discontinuities"

    def test(self):
        for problem, solution in self.samples():
            self.assertIn("Type none", problem)
            N, D = rational(problem, r"f\(x\) = (\\frac.+?)\$ is discontinuous")
            roots = int_roots(D)
            if not roots:
                self.assertTrue(all(D(v / 10) > 0 for v in range(-200, 201)), problem)
                self.assertEqual(solution, "none")
            else:
                self.assertEqual(solution, ", ".join(str(r) for r in roots), problem)


class ContinuityInterval(_Base):
    name, variant = "calc_continuity", "interval"

    def test(self):
        for problem, solution in self.samples():
            self.assertIn("using inf for infinity", problem)
            k = int(self.search(r"containing \$x = " + INT, problem)[1])
            _, D = rational(problem, r"f\(x\) = (\\frac.+?)\$ is continuous")
            roots = int_roots(D)
            lo = max((r for r in roots if r < k), default=None)
            hi = min((r for r in roots if r > k), default=None)
            expected = f"({'-inf' if lo is None else lo}, {'inf' if hi is None else hi})"
            self.assertEqual(solution, expected, problem)


# --- 1.13 removing discontinuities ---

class RemoveFindK(_Base):
    name, variant = "calc_remove_discontinuity", "classic"

    def test(self):
        for problem, solution in self.samples():
            self.assertIn(FRACTION_HINT, problem)
            c = int(self.search(r"continuous at \$x = " + INT, problem)[1])
            body = re.search(r"\\begin\{cases\}(.*?)\\end\{cases\}", problem).group(1)
            exprs = [row.split("&")[0].strip() for row in body.split(r"\\")]
            with_k = next(e for e in exprs if "k" in e)
            known = next(e for e in exprs if "k" not in e)
            at = lambda kv: fn(with_k.replace("k", f"({kv})"))(c)  # noqa: E731
            A, B = at(0), at(1) - at(0)
            target = fn(known)(c)
            self.exact(solution, Fraction(round(target - A)) / round(B), problem)


class RemoveDefineValue(_Base):
    name, variant = "calc_remove_discontinuity", "define_value"

    def test(self):
        for problem, solution in self.samples():
            self.assertIn(FRACTION_HINT, problem)
            c = int(self.search(r"undefined at \$x = " + INT, problem)[1])
            N, D = rational(problem, r"f\(x\) = (\\frac.+?)\$ is undefined")
            self.assertEqual((N(c), D(c)), (0, 0))
            h = 1e-6
            self.close(solution, (N(c + h) / D(c + h) + N(c - h) / D(c - h)) / 2, problem, 1e-6)


class RemoveTwoConstants(_Base):
    name, variant = "calc_remove_discontinuity", "two_constants"

    def test(self):
        for problem, solution in self.samples():
            self.assertIn("ordered pair (a, b)", problem)
            rows = cases(problem)
            c1, c2 = map(int, self.search(INT + r" \\le x \\le " + INT, problem).groups())
            v1, v2 = rows[0][0](c1), rows[2][0](c2)
            # Brute force the integer pair (a, b) that meets both pieces.
            pairs = [(a, b) for a in range(-20, 21) for b in range(-60, 61) if a * c1 + b == v1 and a * c2 + b == v2]
            self.assertEqual(len(pairs), 1, problem)
            self.assertEqual(solution, f"({pairs[0][0]}, {pairs[0][1]})", problem)


# --- 1.14 infinite limits and vertical asymptotes ---

class InfiniteOneSided(_Base):
    name, variant = "calc_infinite_limit", "classic"

    def test(self):
        for problem, solution in self.samples():
            self.assertIn("Type inf or -inf.", problem)
            c, side = lim_point(problem)
            self.assertIn(side, "-+")
            f = fn(lim_body(problem))
            self.assertEqual(solution, classify_side(numeric_side(f, c, side)), problem)


class InfiniteTwoSided(_Base):
    name, variant = "calc_infinite_limit", "two_sided"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            self.assertIn("type DNE", problem)
            c, side = lim_point(problem)
            self.assertEqual(side, "")
            f = fn(lim_body(problem))
            lv, rv = classify_side(f(c - 1e-7)), classify_side(f(c + 1e-7))
            self.assertTrue(lv in INF and rv in INF, problem)
            self.assertEqual(solution, lv if lv == rv else "DNE", problem)
            seen.add(solution)
        self.assertEqual(seen, {"inf", "-inf", "DNE"})


class VerticalAsymptotes(_Base):
    name, variant = "calc_infinite_limit", "vertical_asymptotes"

    def test(self):
        for problem, solution in self.samples():
            N, D = rational(problem, r"f\(x\) = (\\frac.+?)\$\. Type")
            vas = [r for r in int_roots(D) if classify_side(N(r + 1e-7) / D(r + 1e-7)) in INF]
            self.assertTrue(vas)
            self.assertEqual(solution, ", ".join(str(r) for r in vas), problem)


# --- 1.15 limits at infinity ---

def at_infinity(f, direction, x=1e7):
    v = f(direction * x)
    return classify_side(v, 1e5)


class InfinityRational(_Base):
    name, variant = "calc_limit_at_infinity", "classic"

    def test(self):
        for problem, solution in self.samples():
            self.assertIn(FRACTION_HINT, problem)
            self.assertIn("Type inf or -inf", problem)
            direction = -1 if r"x \to -\infty" in problem else 1
            f = fn(self.search(r"\\infty\} (.+?)\$", problem)[1])
            v = at_infinity(f, direction)
            if v in INF:
                self.assertEqual(solution, v, problem)
            else:
                self.close(solution, v, problem, 1e-4)


class InfinitySquareRoot(_Base):
    name, variant = "calc_limit_at_infinity", "square_root"

    def test(self):
        for problem, solution in self.samples():
            self.assertIn(FRACTION_HINT, problem)
            direction = -1 if r"x \to -\infty" in problem else 1
            f = fn(self.search(r"\\infty\} (.+?)\$", problem)[1])
            self.close(solution, f(direction * 1e8), problem, 1e-5)


class InfinityExponential(_Base):
    name, variant = "calc_limit_at_infinity", "exponential"

    def test(self):
        for problem, solution in self.samples():
            self.assertIn(FRACTION_HINT, problem)
            direction = -1 if r"x \to -\infty" in problem else 1
            f = fn(self.search(r"\\infty\} (.+?)\$", problem)[1])
            self.close(solution, f(direction * 60), problem, 1e-9)


class HorizontalAsymptotes(_Base):
    name, variant = "calc_limit_at_infinity", "horizontal_asymptotes"

    def test(self):
        seen = set()
        for problem, solution in self.samples():
            self.assertIn("type none", problem)
            f = fn(self.search(r"f\(x\) = (.+?)\$\. Type", problem)[1])
            ends = {at_infinity(f, 1, 1e8), at_infinity(f, -1, 1e8)}
            finite = sorted(v for v in ends if v not in INF)
            if not finite:
                self.assertEqual(solution, "none", problem)
            else:
                values = [value(t) for t in solution.split(",")]
                self.assertEqual(len(values), len({round(v, 5) for v in finite}), problem)
                for got, want in zip(values, sorted({round(v, 5) for v in finite})):
                    self.assertAlmostEqual(float(got), want, delta=1e-4, msg=problem)
            seen.add(len(solution.split(",")) if solution != "none" else 0)
        self.assertEqual(seen, {0, 1, 2})


# --- 1.16 intermediate value theorem ---

class IvtCount(_Base):
    name, variant = "calc_ivt", "classic"

    def test(self):
        for problem, solution in self.samples():
            k = int(self.search(r"solutions of \$f\(x\) = " + INT, problem)[1])
            xs, ys = table(problem)
            ys = [int(y) for y in ys]
            self.assertNotIn(k, ys)
            changes = sum((a - k) * (b - k) < 0 for a, b in zip(ys, ys[1:]))
            self.assertGreaterEqual(changes, 1)
            self.exact(solution, changes, problem)


class IvtGuaranteedValues(_Base):
    name, variant = "calc_ivt", "guaranteed_values"

    def test(self):
        for problem, solution in self.samples():
            self.assertIn("inequality in $k$", problem)
            fa, fb = map(int, self.search(r"= " + INT + r"\$ and \$f\(-?\d+\) = " + INT, problem).groups())
            self.assertEqual(solution, f"{min(fa, fb)} <= k <= {max(fa, fb)}", problem)


class IvtLocateZero(_Base):
    name, variant = "calc_ivt", "locate_zero"

    def test(self):
        for problem, solution in self.samples():
            f = fn(self.search(r"f\(x\) = ([^$]+)\$", problem)[1])
            intervals = [tuple(map(int, m)) for m in re.findall(r"\$\[" + INT + ", " + INT + r"\]\$", problem)]
            self.assertEqual(len(intervals), 4)
            hits = [(a, b) for a, b in intervals if f(a) * f(b) < 0]
            self.assertEqual(len(hits), 1, problem)
            self.assertEqual(solution, f"({hits[0][0]}, {hits[0][1]})", problem)


# --- every correct typing is accepted (served through the real card path) ---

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
        self.fail(f"no matching {name}[{variant}] card")

    def accepts(self, card, typed):
        return any(answer_matches(typed, s) for s in [card["solution"], *card["alternatives"]])

    def test_dropdowns(self):
        """Word answers from a fixed set are served as dropdowns, with the same options on every card."""
        kinds = ["removable", "jump", "infinite"]
        for name, variant, options, expect_seen in [
            ("calc_classify_discontinuity", "classic", kinds, {"removable", "infinite"}),
            ("calc_classify_discontinuity", "piecewise", kinds, set(kinds)),
            ("calc_continuity", "classic", ["yes", "no"], {"yes", "no"}),
        ]:
            random.seed(0)
            seen = set()
            for _ in range(200):
                card = _make_problem_for_topic(_Topic(name), variant=variant)
                self.assertEqual(card["choices"], options, card["problem"])
                self.assertIn(card["solution"], options, card["problem"])
                seen.add(card["solution"])
            self.assertEqual(seen, expect_seen, f"{name}[{variant}]")

    def test_limit_words(self):
        dne = self.card("calc_limit_from_table", "dne")
        for typed in ("DNE", "does not exist", "dne"):
            self.assertTrue(self.accepts(dne, typed), typed)
        self.assertFalse(self.accepts(dne, "0"))
        inf = self.card("calc_infinite_limit", "classic", lambda c: c["solution"] == "inf")
        for typed in ("inf", "infinity", "+inf", "∞", "positive infinity"):
            self.assertTrue(self.accepts(inf, typed), typed)
        for typed in ("-inf", "DNE"):
            self.assertFalse(self.accepts(inf, typed), typed)
        neg = self.card("calc_limit_at_infinity", "classic", lambda c: c["solution"] == "-inf")
        for typed in ("-infinity", "negative infinity", "-oo"):
            self.assertTrue(self.accepts(neg, typed), typed)

    def test_discontinuity_kinds(self):
        hole = self.card("calc_classify_discontinuity", "classic", lambda c: c["solution"] == "removable")
        for typed in ("removable", "hole", "Removable discontinuity", "point discontinuity"):
            self.assertTrue(self.accepts(hole, typed), typed)
        self.assertFalse(self.accepts(hole, "infinite"))
        pole = self.card("calc_classify_discontinuity", "classic", lambda c: c["solution"] == "infinite")
        for typed in ("infinite", "vertical asymptote", "asymptotic", "infinite discontinuity"):
            self.assertTrue(self.accepts(pole, typed), typed)
        jump = self.card("calc_classify_discontinuity", "piecewise", lambda c: c["solution"] == "jump")
        self.assertTrue(self.accepts(jump, "jump discontinuity"))
        self.assertFalse(self.accepts(jump, "removable"))

    def test_continuity(self):
        no = self.card("calc_continuity", "classic", lambda c: c["solution"] == "no")
        for typed in ("no", "No", "not continuous", "discontinuous"):
            self.assertTrue(self.accepts(no, typed), typed)
        self.assertFalse(self.accepts(no, "yes"))
        listed = self.card("calc_continuity", "list_discontinuities", lambda c: c["solution"].count(",") == 1)
        a, b = listed["solution"].split(", ")
        for typed in (f"{b}, {a}", f"x = {a}, x = {b}", f"x = {b} or x = {a}"):
            self.assertTrue(self.accepts(listed, typed), typed)
        self.assertFalse(self.accepts(listed, a))
        none = self.card("calc_continuity", "list_discontinuities", lambda c: c["solution"] == "none")
        self.assertTrue(self.accepts(none, "continuous everywhere"))
        interval = self.card("calc_continuity", "interval", lambda c: c["solution"].startswith("(-inf"))
        hi = interval["solution"].split(", ")[1].rstrip(")")
        for typed in (f"x < {hi}", f"(-infinity, {hi})"):
            self.assertTrue(self.accepts(interval, typed), typed)
        self.assertFalse(self.accepts(interval, f"x <= {hi}"))

    def test_remove_discontinuity(self):
        pair = self.card("calc_remove_discontinuity", "two_constants")
        a, b = pair["solution"].strip("()").split(", ")
        for typed in (f"a = {a}, b = {b}", f"b = {b}, a = {a}", f"({a},{b})"):
            self.assertTrue(self.accepts(pair, typed), typed)
        self.assertFalse(self.accepts(pair, f"({b}, {a})") and a != b)
        k = self.card("calc_remove_discontinuity", "classic")
        self.assertTrue(self.accepts(k, f"k = {k['solution']}"))
        define = self.card("calc_remove_discontinuity", "define_value")
        c = re.search(r"undefined at \$x = (-?\d+)", define["problem"])[1]
        self.assertTrue(self.accepts(define, f"f({c}) = {define['solution']}"))

    def test_asymptotes(self):
        vas = self.card("calc_infinite_limit", "vertical_asymptotes", lambda c: "," in c["solution"])
        a, b = vas["solution"].split(", ")
        for typed in (f"x = {a}, x = {b}", f"{b}, {a}", f"x = {a} and x = {b}"):
            self.assertTrue(self.accepts(vas, typed), typed)
        ha = self.card("calc_limit_at_infinity", "horizontal_asymptotes",
                       lambda c: "," not in c["solution"] and c["solution"] != "none")
        self.assertTrue(self.accepts(ha, f"y = {ha['solution']}"))
        two = self.card("calc_limit_at_infinity", "horizontal_asymptotes", lambda c: "," in c["solution"])
        lo, hi = two["solution"].split(", ")
        self.assertTrue(self.accepts(two, f"y = {hi}, y = {lo}"))
        self.assertFalse(self.accepts(two, hi))
        none = self.card("calc_limit_at_infinity", "horizontal_asymptotes", lambda c: c["solution"] == "none")
        self.assertTrue(self.accepts(none, "no horizontal asymptote"))

    def test_ivt(self):
        rng = self.card("calc_ivt", "guaranteed_values")
        lo, hi = re.fullmatch(r"(-?\d+) <= k <= (-?\d+)", rng["solution"]).groups()
        for typed in (f"[{lo}, {hi}]", f"{hi} >= k >= {lo}"):
            self.assertTrue(self.accepts(rng, typed), typed)
        self.assertFalse(self.accepts(rng, f"{lo} < k < {hi}"))
        zero = self.card("calc_ivt", "locate_zero")
        lo, hi = zero["solution"].strip("()").split(", ")
        for typed in (f"[{lo}, {hi}]", f"{lo} < x < {hi}", f"between {lo} and {hi}"):
            self.assertTrue(self.accepts(zero, typed), typed)
        self.assertFalse(self.accepts(zero, f"({hi}, {int(hi) + 1})"))


class TableCardsFit(SimpleTestCase):
    """Every table on a calculus_limits card fits the 540 px card: at most 5 data
    columns, set in footnotesize (a 6-column table overflowed the card)."""

    MAX_COLUMNS = 5
    TABLE = re.compile(r"(?P<size>\\footnotesize\s*)?\\begin\{array\}\{c\|(?P<cols>[^}]*)\}(?P<body>.*?)\\end\{array\}")

    def test_every_variant(self):
        tables = 0
        for name, gen in LOCAL_GENERATORS.items():
            if getattr(gen, "__module__", "") != calculus_limits.__name__:
                continue
            for variant in getattr(gen, "variants", [None]):
                random.seed(0)
                for _ in range(200):
                    problem = (gen(variant=variant) if variant else gen())[0]
                    for m in self.TABLE.finditer(problem):
                        tables += 1
                        label = f"{name}[{variant}]: {problem}"
                        self.assertLessEqual(len(m["cols"].replace("|", "")), self.MAX_COLUMNS, label)
                        for row in m["body"].split(r"\\"):
                            cells = row.replace(r"\hline", "").split("&")
                            self.assertLessEqual(len(cells) - 1, self.MAX_COLUMNS, label)
                        self.assertTrue(m["size"], f"table not in footnotesize: {label}")
        self.assertGreater(tables, 0, "no tables found; the pattern is stale")
