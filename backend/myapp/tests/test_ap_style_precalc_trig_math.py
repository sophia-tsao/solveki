"""Math-correctness tests for the AP-style Pre-Calculus variants, topics 1-40 (ap_style_precalc_trig.py).

Each test forces one variant, parses the problem text, recomputes the answer
independently (numerically, by brute force or with exact Fractions) and checks
the served solution, over 2000 seeded samples. Variants whose angles follow
the card's unit run 2000 samples in each of the default unit, degrees and
radians.
"""
import cmath
import math
import random
import re
from fractions import Fraction
from types import SimpleNamespace

from django.test import SimpleTestCase

from myapp.generators import LOCAL_GENERATORS
from myapp.generators._angles import angle_units
from myapp.generators import ap_style_precalc_trig  # noqa: F401 - attaches the variants
from myapp.tests.test_prealgebra_variants_math import frac

SAMPLES = 2000
TOL = 0.0005 + 1e-9
UNITS = (None, "degrees", "radians")
INT = r"(-?\d+)"
QUADRANTS = {"I": 1, "II": 2, "III": 3, "IV": 4}


# --- parsing helpers ---------------------------------------------------------------------------

def ang(text):
    r"""An angle as LaTeX (``57^\circ``, ``\frac{3\pi}{2}``, ``\pi``, ``0.86``) in radians."""
    t = text.strip().replace(" ", "")
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\^\\circ", t)
    if m:
        return math.radians(float(m[1]))
    m = re.fullmatch(r"(-?)\\frac\{(\d*)\\pi\}\{(\d+)\}", t)
    if m:
        return (-1 if m[1] else 1) * int(m[2] or 1) * math.pi / int(m[3])
    m = re.fullmatch(r"(-?)(\d*)\\pi", t)
    if m:
        return (-1 if m[1] else 1) * int(m[2] or 1) * math.pi
    return float(t)


def to_unit(radians_value, unit):
    return math.degrees(radians_value) if unit == "degrees" else radians_value


def angle_from(func, value, lo, hi):
    """The one angle strictly between lo and hi (radians) with func(angle) = value."""
    v = float(value)
    cands = []
    for k in range(-3, 4):
        if func == "sin":
            a = math.asin(v)
            cands += [a + 2 * math.pi * k, math.pi - a + 2 * math.pi * k]
        elif func == "cos":
            a = math.acos(v)
            cands += [a + 2 * math.pi * k, -a + 2 * math.pi * k]
        else:
            cands.append(math.atan(v) + math.pi * k)
    inside = sorted({round(c, 9) for c in cands if lo - 1e-9 < c < hi + 1e-9})
    assert len(inside) == 1, (func, value, lo, hi, inside)
    return inside[0]


def py(tex, var="x"):
    """A LaTeX polynomial/product (``-2(x - 1)``, ``(x + 2)^2(x + 5)``, ``3n^2 - n``) as Python."""
    s = tex.replace(" ", "").replace(r"\left", "").replace(r"\right", "")
    s = re.sub(r"\^\{?(\d+)\}?", r"**\1", s)
    while True:
        new = re.sub(rf"(\d|\)|{var})(\(|{var})", r"\1*\2", s)
        if new == s:
            return s
        s = new


def ev(tex, value, var="x"):
    return eval(py(tex, var), {"__builtins__": {}}, {var: value})  # noqa: S307 - our own generated text


def array_rows(problem):
    """Rows of the innermost LaTeX table: a list of cell lists (labels dropped)."""
    body = re.search(r"\\begin\{array\}\{c\|c+\}(.*?)\\end\{array\}", problem).group(1)
    return [[c.strip() for c in row.split("&")][1:] for row in body.split(r"\\ \hline")]


def vec(text):
    return [int(v) for v in text.split(",")]


def parse_line(solution):
    """(m, b) of ``y = mx + b`` as served by `_accept.linear`."""
    m = re.fullmatch(r"y = (-?)(\d+(?:/\d+)?)?x(?: ([+-]) (\d+(?:/\d+)?))?", solution)
    assert m, solution
    slope = Fraction(m[2] or 1) * (-1 if m[1] else 1)
    icpt = Fraction(m[4] or 0) * (-1 if m[3] == "-" else 1)
    return slope, icpt


class _Base(SimpleTestCase):
    name = variant = None
    units = (None,)

    def samples(self, units=None):
        gen = LOCAL_GENERATORS[self.name]
        for unit in units or self.units:
            random.seed(0)
            for _ in range(SAMPLES):
                with angle_units(unit):
                    made = gen(variant=self.variant)
                yield made[0], made[1].replace("$", "").strip()

    def search(self, pattern, problem):
        m = re.search(pattern, problem)
        self.assertIsNotNone(m, problem)
        return m

    def close(self, solution, value, problem):
        self.assertAlmostEqual(float(solution), float(value), delta=TOL, msg=problem)

    def exact(self, solution, value, problem):
        self.assertAlmostEqual(float(frac(solution)), float(value), delta=1e-9, msg=problem)

    def unit_of(self, problem):
        return self.search(r"in (degrees|radians)", problem)[1]


# --- 1. angle sum ------------------------------------------------------------------------------

class AngleSumQuadrants(_Base):
    name, variant, units = "angle_sum", "ap_quadrant_signs", UNITS

    def test(self):
        for problem, solution in self.samples():
            m = self.search(r"\$\\sin\\alpha = ([^$]+)\$ with \$([^$]+) < \\alpha < ([^$]+)\$, and \$\\cos\\beta = ([^$]+)\$ "
                            r"with \$([^$]+) < \\beta < ([^$]+)\$\. What is the exact value of \$\\(sin|cos)\(", problem)
            a = angle_from("sin", frac(m[1]), ang(m[2]), ang(m[3]))
            b = angle_from("cos", frac(m[4]), ang(m[5]), ang(m[6]))
            want = math.sin(a + b) if m[7] == "sin" else math.cos(a + b)
            self.exact(solution, want, problem)


# --- 2-6. vectors and complex numbers ------------------------------------------------------------

class AngleBetweenDisplacements(_Base):
    name, variant, units = "angle_btw_vectors", "ap_displacement_turn", UNITS

    def test(self):
        for problem, solution in self.samples():
            c = [int(v) for v in self.search(r"from \$P\(" + INT + ", " + INT + r"\)\$ to \$Q\(" + INT + ", " + INT +
                                             r"\)\$, then in a straight line from \$Q\$ to \$R\(" + INT + ", " + INT + r"\)\$",
                                             problem).groups()]
            u = (c[2] - c[0], c[3] - c[1])
            v = (c[4] - c[2], c[5] - c[3])
            phi = abs(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]))
            self.close(solution, to_unit(phi, self.unit_of(problem)), problem)


class DotWork(_Base):
    name, variant = "vector_dot", "ap_work_done"

    def test(self):
        for problem, solution in self.samples():
            F = vec(self.search(r"\\vec F = \\langle ([^\\]+) \\rangle", problem)[1])
            p = [int(v) for v in self.search(r"from the point \$\(" + INT + ", " + INT + r"\)\$ to the point \$\(" + INT + ", " +
                                             INT + r"\)\$", problem).groups()]
            work = F[0] * (p[2] - p[0]) + F[1] * (p[3] - p[1])
            self.assertGreater(work, 0, problem)
            self.assertEqual(int(solution), work, problem)


class ProjectionWind(_Base):
    name, variant = "pc_orthogonal_projection", "ap_wind_component"

    def test(self):
        for problem, solution in self.samples():
            h = vec(self.search(r"direction of the vector \$\\langle ([^\\]+) \\rangle", problem)[1])
            w = vec(self.search(r"\\vec w = \\langle ([^\\]+) \\rangle", problem)[1])
            length = math.hypot(*h)
            unit_h = (h[0] / length, h[1] / length)
            self.close(solution, w[0] * unit_h[0] + w[1] * unit_h[1], problem)


class NormParticle(_Base):
    name, variant = "euclidian_norm", "ap_particle_distance"

    def test(self):
        for problem, solution in self.samples():
            p = vec(self.search(r"\\vec p = \\langle ([^\\]+) \\rangle", problem)[1])
            q = vec(self.search(r"\\vec q = \\langle ([^\\]+) \\rangle", problem)[1])
            self.close(solution, math.dist(p, q), problem)


class ComplexArgument(_Base):
    name, variant, units = "complex_to_polar", "ap_argument_full_turn", UNITS

    def test(self):
        for problem, solution in self.samples():
            a, sign, b = self.search(r"\$z = " + INT + r" ([+-]) (\d*)i\$", problem).groups()
            z = complex(int(a), int(b or 1) * (1 if sign == "+" else -1))
            theta = cmath.phase(z) % (2 * math.pi)
            self.assertFalse(z.real > 0 and z.imag > 0, problem)
            value = float(solution)
            self.assertGreaterEqual(value, 0, problem)
            self.close(solution, to_unit(theta, self.unit_of(problem)), problem)


# --- 7-9. oblique triangles ----------------------------------------------------------------------

class SinesObtuse(_Base):
    name, variant, units = "pc_law_of_sines", "ap_obtuse_angle", UNITS

    def test(self):
        for problem, solution in self.samples():
            A, a, b = self.search(r"angle \$A = ([^$]+)\$(?: radians)?, side \$a = (\d+)\$ \(opposite \$A\$\), and side "
                                  r"\$b = (\d+)\$", problem).groups()
            A, a, b = ang(A), int(a), int(b)
            # Both triangles from the Law of Cosines: a^2 = b^2 + c^2 - 2bc cos A, a quadratic in c.
            disc = a * a - (b * math.sin(A)) ** 2
            self.assertGreater(disc, 0, problem)
            cs = [b * math.cos(A) + s * math.sqrt(disc) for s in (1, -1)]
            self.assertTrue(all(c > 0 for c in cs), problem)   # two triangles
            Bs = [math.acos((a * a + c * c - b * b) / (2 * a * c)) for c in cs]
            obtuse = [B for B in Bs if B > math.pi / 2]
            self.assertEqual(len(obtuse), 1, problem)
            self.close(solution, to_unit(obtuse[0], self.unit_of(problem.split("what is angle")[1])), problem)


class CosinesParallelogram(_Base):
    name, variant, units = "pc_law_of_cosines_side", "ap_parallelogram_diagonal", UNITS

    def test(self):
        for problem, solution in self.samples():
            p, q, t = self.search(r"sides of \$(\d+)\$ m and \$(\d+)\$ m meet at an angle of \$([^$]+)\$", problem).groups()
            p, q, t = int(p), int(q), ang(t)
            u, v = (p, 0.0), (q * math.cos(t), q * math.sin(t))
            diagonals = [math.hypot(u[0] + v[0], u[1] + v[1]), math.hypot(u[0] - v[0], u[1] - v[1])]
            self.close(solution, max(diagonals), problem)


class AreaSplitPlot(_Base):
    name, variant, units = "pc_oblique_triangle_area", "ap_split_plot", UNITS

    def test(self):
        for problem, solution in self.samples():
            m = self.search(r"\$AB = (\d+)\$ m, \$AC = (\d+)\$ m, \$AD = (\d+)\$ m, \$\\angle BAC = ([^$]+)\$(?: radians)?, and "
                            r"\$\\angle CAD = ([^$]+)\$", problem)
            AB, AC, AD, t1, t2 = int(m[1]), int(m[2]), int(m[3]), ang(m[4]), ang(m[5])
            # Coordinates: A at the origin, C on the x-axis, B below it and D above it; shoelace area.
            pts = [(0, 0), (AB * math.cos(t1), -AB * math.sin(t1)), (AC, 0), (AD * math.cos(t2), AD * math.sin(t2))]
            area = abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))) / 2
            self.close(solution, area, problem)


# --- 10-12. inverse trig and equations -----------------------------------------------------------

class InverseSymmetry(_Base):
    name, variant, units = "pc_inverse_trig", "ap_symmetry_solution", UNITS

    def test(self):
        for problem, solution in self.samples():
            func, v, lo, _rel, hi, unit = self.search(
                r"Solve \$\\(sin|cos|tan)\\theta = (-?[\d.]+)\$ for \$([^$]+?) (\\leq|<) \\theta (?:\\leq|<) ([^$]+)\$\. Give "
                r"\$\\theta\$ in (degrees|radians)", problem).groups()
            theta = angle_from(func, Fraction(v), ang(lo), ang(hi))
            # The interval lies outside the inverse function's principal range.
            self.assertGreaterEqual(ang(lo), math.pi / 2 - 1e-9, problem)
            self.close(solution, to_unit(theta, unit), problem)


class DoubleFromTangent(_Base):
    name, variant, units = "pc_double_angle", "ap_from_tangent", UNITS

    def test(self):
        for problem, solution in self.samples():
            t, lo, hi, ask = self.search(r"\$\\tan x = ([^$]+)\$ and \$([^$]+) < x < ([^$]+)\$, what is the exact value of "
                                         r"\$\\(sin|cos) 2x\$", problem).groups()
            x = angle_from("tan", frac(t), ang(lo), ang(hi))
            self.exact(solution, math.sin(2 * x) if ask == "sin" else math.cos(2 * x), problem)


class TrigEquationCalculator(_Base):
    name, variant, units = "pc_solve_trig_equation", "ap_calculator_solutions", UNITS

    def test(self):
        for problem, solution in self.samples():
            a, func, sign, b, c, unit = self.search(r"Solve \$(\d+)\\(sin|cos) x ([+-]) (\d+) = " + INT +
                                                    r"\$ for \$[^$]+\$\. Give all solutions in (degrees|radians)", problem).groups()
            f = math.sin if func == "sin" else math.cos
            b = int(b) * (1 if sign == "+" else -1)
            g = lambda x: int(a) * f(x) + b - int(c)  # noqa: E731
            # Every sign change of g on a fine grid over one turn, refined by bisection.
            n = 720
            grid = [2 * math.pi * i / n for i in range(n + 1)]
            roots = []
            for x0, x1 in zip(grid, grid[1:]):
                if g(x0) == 0:
                    roots.append(x0)
                elif g(x0) * g(x1) < 0:
                    lo, hi = x0, x1
                    for _ in range(60):
                        mid = (lo + hi) / 2
                        lo, hi = (lo, mid) if g(lo) * g(mid) <= 0 else (mid, hi)
                    roots.append((lo + hi) / 2)
            served = [float(v) for v in solution.split(",")]
            self.assertEqual(served, sorted(served), problem)
            self.assertEqual(len(served), len(roots), problem)
            for got, want in zip(served, roots):
                self.assertAlmostEqual(got, to_unit(want, unit), delta=TOL, msg=problem)


# --- 13-14. polar coordinates --------------------------------------------------------------------

def pair_values(solution):
    m = re.fullmatch(r"\((-?[\d.]+(?:/\d+)?), (-?[\d.]+(?:/\d+)?)\)", solution)
    assert m, solution
    return Fraction(m[1]), Fraction(m[2])


class PolarPointOnCurve(_Base):
    name, variant, units = "pc_polar_to_rectangular", "ap_point_on_curve", UNITS

    def test(self):
        for problem, solution in self.samples():
            a, sign, b, func = self.search(r"\$r = (\d+) ([+-]) (\d*)\\(sin|cos)\\theta\$", problem).groups()
            theta = ang(self.search(r"where \$\\theta = ([^$]+)\$\?", problem)[1])
            r = int(a) + (1 if sign == "+" else -1) * int(b or 1) * (math.sin(theta) if func == "sin" else math.cos(theta))
            x, y = pair_values(solution)
            self.close(x, r * math.cos(theta), problem)
            self.close(y, r * math.sin(theta), problem)


class RectToPolarNegativeR(_Base):
    name, variant, units = "pc_rectangular_to_polar", "ap_negative_radius", UNITS

    def test(self):
        for problem, solution in self.samples():
            x, y = map(int, self.search(r"coordinates \$\(" + INT + ", " + INT + r"\)\$ can be written", problem).groups())
            unit = self.unit_of(problem.split("What is")[1])
            got = math.radians(float(solution)) if unit == "degrees" else float(solution)
            self.assertTrue(0 <= got < 2 * math.pi, problem)
            # (r, theta) with r = -sqrt(x^2 + y^2) must land on (x, y).
            r = -math.hypot(x, y)
            self.assertAlmostEqual(r * math.cos(got), x, delta=0.01, msg=problem)
            self.assertAlmostEqual(r * math.sin(got), y, delta=0.01, msg=problem)
            self.close(solution, to_unit(cmath.phase(complex(-x, -y)) % (2 * math.pi), unit), problem)


# --- 15-17. sequences and series -----------------------------------------------------------------

class GeometricTableSum(_Base):
    name, variant = "pc_finite_geometric_sum", "ap_table_sum"

    def test(self):
        for problem, solution in self.samples():
            n_row, g_row = array_rows(problem)
            self.assertEqual(n_row, ["1", "2", "3", "4"])
            g = [Fraction(v) for v in g_row]
            r = g[1] / g[0]
            self.assertTrue(all(g[i + 1] == g[i] * r for i in range(3)), problem)
            N = int(self.search(r"first \$(\d+)\$ terms", problem)[1])
            total, term = Fraction(0), g[0]
            for _ in range(N):
                total += term
                term *= r
            self.assertEqual(frac(solution), total, problem)


class ArithmeticRows(_Base):
    name, variant = "pc_sigma_arithmetic_sum", "ap_rows_of_seats"

    def test(self):
        for problem, solution in self.samples():
            i, ai, j, aj, N = map(int, self.search(r"Row \$(\d+)\$ has \$(\d+)\$ seats and row \$(\d+)\$ has \$(\d+)\$ seats.*"
                                                   r"first \$(\d+)\$ rows", problem).groups())
            d = Fraction(aj - ai, j - i)
            rows = [ai + (n - i) * d for n in range(1, N + 1)]
            self.assertTrue(all(r > 0 for r in rows), problem)
            self.assertEqual(int(solution), sum(rows), problem)


class SequenceLimitTable(_Base):
    name, variant = "pc_sequence_limit", "ap_end_behavior_table"

    def test(self):
        for problem, solution in self.samples():
            top, bot = self.search(r"a_n = \\dfrac\{(.+?)\}\{(.+?)\}\$ for", problem).groups()
            a = lambda n: Fraction(ev(top, n, "n"), ev(bot, n, "n"))  # noqa: E731
            self.assertAlmostEqual(float(frac(solution)), float(a(10 ** 9)), delta=1e-6, msg=problem)
            n_row, a_row = array_rows(problem)
            for n, shown in zip(n_row, a_row):
                self.assertAlmostEqual(float(shown), float(a(int(n))), delta=0.0005 + 1e-12, msg=problem)


# --- 18-19. vectors in context, parametric paths -------------------------------------------------

class VectorTwoLegs(_Base):
    name, variant = "pc_vector_add", "ap_two_legs"

    def test(self):
        for problem, solution in self.samples():
            pos = list(map(int, self.search(r"starts at the point \$\(" + INT + ", " + INT + r"\)\$", problem).groups()))
            for name in ("u", "v"):
                comp, hours = self.search(rf"\\vec {name} = \\langle ([^\\]+) \\rangle\$ km/h for \$(\d+)\$", problem).groups()
                for _ in range(int(hours)):   # one hour at a time
                    pos = [p + c for p, c in zip(pos, vec(comp))]
            self.assertEqual(pair_values(solution), tuple(pos), problem)


class ParametricPathFunction(_Base):
    name, variant = "pc_parametric_to_rectangular", "ap_path_function"

    def test(self):
        for problem, solution in self.samples():
            xt, yt = self.search(r"\$x\(t\) = ([^$]+)\$ and \$y\(t\) = ([^$]+)\$", problem).groups()
            x0 = int(self.search(r"What is \$f\(" + INT + r"\)\$", problem)[1])
            ts = [t for t in range(-60, 61) if ev(xt, t, "t") == x0]
            self.assertEqual(len(ts), 1, problem)
            self.assertEqual(int(solution), ev(yt, ts[0], "t"), problem)


# --- 20-23. circles and the unit circle ----------------------------------------------------------

class CirclePoint(_Base):
    name, variant, units = "pc_unit_circle_point", "ap_circle_radius", UNITS

    def test(self):
        for problem, solution in self.samples():
            theta, r2 = self.search(r"\$\\theta = ([^$]+)\$ is in standard position\. Its terminal ray intersects the circle "
                                    r"\$x\^2 \+ y\^2 = (\d+)\$", problem).groups()
            R, t = math.sqrt(int(r2)), ang(theta)
            x, y = pair_values(solution)
            self.close(x, R * math.cos(t), problem)
            self.close(y, R * math.sin(t), problem)


class SinPointOnRay(_Base):
    name, variant = "pc_unit_circle_sin", "ap_point_on_ray"

    def test(self):
        for problem, solution in self.samples():
            x, y = map(int, self.search(r"the point \$\(" + INT + ", " + INT + r"\)\$\. What is", problem).groups())
            r = math.isqrt(x * x + y * y)
            self.assertEqual(r * r, x * x + y * y, problem)
            self.assertEqual(frac(solution), Fraction(y, r), problem)


def circle_point(r2, quadrant, known, value):
    """The lattice point on x^2 + y^2 = r2 in `quadrant` whose `known` coordinate is `value`."""
    found = []
    for other in range(-200, 201):
        x, y = (value, other) if known == "x" else (other, value)
        if x * x + y * y == r2 and x and y and (x > 0, y > 0) == {1: (True, True), 2: (False, True), 3: (False, False),
                                                                 4: (True, False)}[quadrant]:
            found.append((x, y))
    assert len(found) == 1, (r2, quadrant, known, value, found)
    return found[0]


class CosCircleQuadrant(_Base):
    name, variant = "pc_unit_circle_cos", "ap_circle_quadrant"

    def test(self):
        for problem, solution in self.samples():
            r2, q, y = self.search(r"circle \$x\^2 \+ y\^2 = (\d+)\$ in Quadrant (I|II|III|IV) and has \$y\$-coordinate \$" + INT,
                                   problem).groups()
            x, _ = circle_point(int(r2), QUADRANTS[q], "y", int(y))
            self.assertEqual(frac(solution), Fraction(x, math.isqrt(int(r2))), problem)


class TanRaySlope(_Base):
    name, variant = "pc_unit_circle_tan", "ap_ray_slope"

    def test(self):
        for problem, solution in self.samples():
            r2, q, x = self.search(r"circle \$x\^2 \+ y\^2 = (\d+)\$ in Quadrant (I|II|III|IV) and has \$x\$-coordinate \$" + INT,
                                   problem).groups()
            _, y = circle_point(int(r2), QUADRANTS[q], "x", int(x))
            self.assertEqual(frac(solution), Fraction(y, int(x)), problem)


# --- 24. quadratic-form trig equation ------------------------------------------------------------

def _coef(text, default=1):
    return default if text in ("", "+") else (-default if text == "-" else int(text))


class TrigQuadraticGreatest(_Base):
    name, variant, units = "pc_trig_quadratic", "ap_greatest_solution", UNITS

    def test(self):
        for problem, solution in self.samples():
            eq, unit = self.search(r"equation \$(.+?) = 0\$ for \$[^$]+\$\. What is the greatest solution, in (degrees|radians)",
                                   problem).groups()
            m = re.fullmatch(r"(-?\d*)\\(sin|cos)\^2\(x\)(?:([+-]\d*)\\(?:sin|cos)\(x\))?(?:([+-]\d+))?", eq)
            self.assertIsNotNone(m, eq)
            A, B, C = _coef(m[1]), _coef(m[3], 1) if m[3] else 0, int(m[4]) if m[4] else 0
            f = math.sin if m[2] == "sin" else math.cos
            # The quadratic formula for u, then every x in one turn with f(x) = u: near-zero local minima of
            # |f(x) - u| on a grid, refined by ternary search.
            disc = B * B - 4 * A * C
            self.assertGreaterEqual(disc, 0, problem)
            us = {(-B + s * math.sqrt(disc)) / (2 * A) for s in (1, -1)}
            n = 720
            xs = [2 * math.pi * i / n for i in range(n)]
            zeros = []
            for u in us:
                if abs(u) > 1 + 1e-9:
                    continue
                h = lambda x, u=u: abs(f(x) - u)  # noqa: E731
                hs = [h(x) for x in xs]
                for i in range(n):
                    if hs[i] <= hs[i - 1] and hs[i] <= hs[(i + 1) % n] and hs[i] < 0.05:
                        lo, hi = xs[i] - 2 * math.pi / n, xs[i] + 2 * math.pi / n
                        for _ in range(60):
                            m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
                            lo, hi = (lo, m2) if h(m1) < h(m2) else (m1, hi)
                        x = ((lo + hi) / 2) % (2 * math.pi)
                        if h(x) < 1e-9:
                            zeros.append(x)
            self.assertTrue(zeros, problem)
            best = max(zeros)
            if best > 2 * math.pi - 1e-6:   # a zero at 2pi is the one at 0
                best = sorted(z for z in zeros if z < 2 * math.pi - 1e-6)[-1]
            self.close(solution, to_unit(best, unit), problem)


# --- 25-31. rational functions -------------------------------------------------------------------

class VerticalAsymptoteOneSided(_Base):
    name, variant = "pc_rational_vertical_asymptotes", "ap_one_sided_limit"

    def test(self):
        for problem, solution in self.samples():
            top, bot = self.search(r"r\(x\) = \\dfrac\{(.+?)\}\{(.+?)\}\$\. The graph", problem).groups()
            a, side = self.search(r"x \\to \(?" + INT + r"\)?\^\{([+-])\}", problem).groups()
            x = int(a) + (1e-7 if side == "+" else -1e-7)
            self.assertEqual(ev(bot, int(a)), 0, problem)
            value = ev(top, x) / ev(bot, x)
            self.assertGreater(abs(value), 1e5, problem)
            self.assertEqual(solution, "infinity" if value > 0 else "negative infinity", problem)


class RationalZeroTable(_Base):
    name, variant = "pc_rational_zeros", "ap_table_zero"

    def test(self):
        for problem, solution in self.samples():
            xs, ps, qs = array_rows(problem)
            zeros = [int(x) for x, p, q in zip(xs, ps, qs) if int(p) == 0 and int(q) != 0]
            self.assertEqual(len(zeros), 1, problem)
            self.assertTrue(any(int(p) == 0 and int(q) == 0 for p, q in zip(ps, qs)), problem)   # the decoy
            self.assertEqual(int(solution), zeros[0], problem)


class HoleExpanded(_Base):
    name, variant = "pc_rational_holes", "ap_expanded_hole"

    def test(self):
        for problem, solution in self.samples():
            top, bot = self.search(r"r\(x\) = \\dfrac\{(.+?)\}\{(.+?)\}\$\. The graph of \$r\$ has a hole", problem).groups()
            common = [x for x in range(-30, 31) if ev(top, x) == 0 and ev(bot, x) == 0]
            self.assertEqual(len(common), 1, problem)
            h = common[0]
            # L'Hopital: the limit is N'(h)/D'(h) (a simple common root), by exact central differences of quadratics.
            d = lambda tex: Fraction(ev(tex, Fraction(h) + 1) - ev(tex, Fraction(h) - 1), 2)  # noqa: E731
            self.assertEqual(pair_values(solution), (h, d(top) / d(bot)), problem)


class LongRunConcentration(_Base):
    name, variant = "pc_rational_horizontal_asymptote", "ap_long_run_concentration"

    def test(self):
        for problem, solution in self.samples():
            top, bot = self.search(r"C\(t\) = \\dfrac\{(.+?)\}\{(.+?)\}\$ for", problem).groups()
            T = 10 ** 9
            self.assertAlmostEqual(float(frac(solution)), float(Fraction(ev(top, T, "t"), ev(bot, T, "t"))), delta=1e-6,
                                   msg=problem)


class SlantLargeX(_Base):
    name, variant = "pc_rational_slant_asymptote", "ap_large_x_linear"

    def test(self):
        for problem, solution in self.samples():
            top, bot = self.search(r"r\(x\) = \\dfrac\{(.+?)\}\{(.+?)\}\$ behaves", problem).groups()
            m, b = parse_line(solution)
            # r(x) - (mx + b) must vanish at large |x|, like a constant over x.
            for X in (10 ** 6, -10 ** 6):
                gap = Fraction(ev(top, X), ev(bot, X)) - (m * X + b)
                self.assertLess(abs(gap), Fraction(100, 10 ** 6), problem)


class InitialValue(_Base):
    name, variant = "pc_rational_y_intercept", "ap_initial_value"

    def test(self):
        for problem, solution in self.samples():
            top, bot = self.search(r"\w\(t\) = \\dfrac\{(.+?)\}\{(.+?)\}\$ for", problem).groups()
            self.assertEqual(frac(solution), Fraction(ev(top, 0, "t"), ev(bot, 0, "t")), problem)


class RationalInequalityEven(_Base):
    name, variant = "pc_rational_inequality", "ap_even_multiplicity"

    def test(self):
        for problem, solution in self.samples():
            neg, top, bot, rel = self.search(r"r\(x\) = (-?)\\dfrac\{(.+?)\}\{(.+?)\}\$\. Solve \$r\(x\) (>|<) 0\$", problem).groups()
            self.assertIn("^2", top + bot, problem)
            pieces = []
            for piece in solution.split(" U "):
                lo, hi = re.fullmatch(r"\((-inf|-?\d+), (inf|-?\d+)\)", piece).groups()
                pieces.append((-math.inf if lo == "-inf" else int(lo), math.inf if hi == "inf" else int(hi)))
            points = [Fraction(i) + d for i in range(-9, 10) for d in (Fraction(-1, 2), Fraction(-1, 100), 0, Fraction(1, 100))]
            for x in points:
                den = ev(bot, x)
                holds = den != 0 and ((-1 if neg else 1) * Fraction(ev(top, x)) / den > 0) == (rel == ">") \
                    and ev(top, x) != 0
                inside = any(lo < x < hi for lo, hi in pieces)
                self.assertEqual(inside, holds, f"{problem} at x = {x}")


# --- 32. sinusoid features -----------------------------------------------------------------------

class SinusoidIncreasingConcave(_Base):
    name, variant, units = "pc_sinusoid_features", "ap_increasing_concave", UNITS

    def test(self):
        for problem, solution in self.samples():
            A, func, B, sign, D = self.search(r"f\(x\) = (-?\d*)\\(sin|cos)\((\d*)x\)(?: ([+-]) (\d+))?\$", problem).groups()
            A, B = _coef(A), int(B or 1)
            D = int(D or 0) * (-1 if sign == "-" else 1)
            degrees = "in degrees" in problem
            scale = math.pi / 180 if degrees else 1
            g = math.sin if func == "sin" else math.cos
            f = lambda x: A * g(B * x * scale) + D  # noqa: E731
            want_inc = "both increasing" in problem
            want_down = "concave down" in problem
            lo, hi = re.fullmatch(r"\(([^,]+), ([^)]+)\)", solution).groups()
            to_x = float if degrees else _pi
            a, b = to_x(lo), to_x(hi)
            self.assertAlmostEqual(b - a, (90 if degrees else math.pi / 2) / B, delta=1e-9, msg=problem)
            step = (b - a) / 1000
            for i in range(50, 1000, 50):
                x = a + i * step
                d1 = f(x + step / 10) - f(x - step / 10)
                d2 = f(x + step / 10) - 2 * f(x) + f(x - step / 10)
                self.assertEqual(d1 > 0, want_inc, problem)
                self.assertEqual(d2 < 0, want_down, problem)


def _pi(text):
    """Typeable pi text (``3pi/2``, ``pi``, ``0``) in radians."""
    m = re.fullmatch(r"(\d*)(pi)?(?:/(\d+))?", text)
    if not m[2]:
        return float(text)
    return int(m[1] or 1) * math.pi / int(m[3] or 1)


# --- 33-34. difference and half-angle values -----------------------------------------------------

class DifferenceQuadrants(_Base):
    name, variant, units = "pc_sum_difference_values", "ap_quadrant_difference", UNITS

    def test(self):
        for problem, solution in self.samples():
            m = self.search(r"\$\\cos\\alpha = ([^$]+)\$ with \$([^$]+) < \\alpha < ([^$]+)\$ and \$\\sin\\beta = ([^$]+)\$ with "
                            r"\$([^$]+) < \\beta < ([^$]+)\$, what is the exact value of \$\\(cos|sin)\(\\alpha - \\beta\)\$", problem)
            a = angle_from("cos", frac(m[1]), ang(m[2]), ang(m[3]))
            b = angle_from("sin", frac(m[4]), ang(m[5]), ang(m[6]))
            self.exact(solution, math.cos(a - b) if m[7] == "cos" else math.sin(a - b), problem)


class HalfAngleSign(_Base):
    name, variant, units = "pc_half_angle_values", "ap_half_angle_sign", UNITS

    def test(self):
        for problem, solution in self.samples():
            lo, hi, c, ask = self.search(r"satisfies \$([^$]+) < \\theta < ([^$]+)\$ and \$\\cos\\theta = ([^$]+)\$\. What is "
                                         r"the exact value of \$\\(sin|cos)\\frac\{\\theta\}\{2\}\$", problem).groups()
            theta = angle_from("cos", frac(c), ang(lo), ang(hi))
            self.exact(solution, math.sin(theta / 2) if ask == "sin" else math.cos(theta / 2), problem)


# --- 35-36. binomial estimate, De Moivre ---------------------------------------------------------

class BinomialEstimate(_Base):
    name, variant = "pc_binomial_term", "ap_three_term_estimate"

    def test(self):
        for problem, solution in self.samples():
            sign, h, n = self.search(r"binomial expansion of \$\(1 ([+-]) ([\d.]+)\)\^\{(\d+)\}\$", problem).groups()
            h, n = Fraction(h) * (1 if sign == "+" else -1), int(n)
            self.assertEqual(Fraction(self.search(r"\$(\d+)\\%\$", problem)[1]), abs(h) * 100, problem)
            # Multiply out (1 + hX)^n, keeping the coefficients of X^0, X^1, X^2.
            poly = [Fraction(1), Fraction(0), Fraction(0)]
            for _ in range(n):
                poly = [poly[0], poly[1] + h * poly[0], poly[2] + h * poly[1]]
            self.close(solution, sum(poly), problem)
            # The three-term estimate is what's asked: it differs from the exact power at this precision.
            self.assertNotAlmostEqual(float(solution), float((1 + h) ** n), delta=0.0005, msg=problem)


class DeMoivrePart(_Base):
    name, variant, units = "pc_de_moivre", "ap_power_part", UNITS

    def test(self):
        for problem, solution in self.samples():
            r, t = self.search(r"\$z = ([\d.]+)\\left\(\\cos (\S+) \+ i\\sin", problem).groups()
            n = int(self.search(r"part of \$z\^\{(\d+)\}\$", problem)[1])
            part = self.search(r"What is the (real|imaginary) part", problem)[1]
            z = (float(r) * cmath.exp(1j * ang(t))) ** n
            self.close(solution, z.real if part == "real" else z.imag, problem)


# --- 37. identities ------------------------------------------------------------------------------

_EXPRESSIONS = {
    r"\frac{1 - \cos^2 x}{\sin x \cos x}": lambda x: (1 - math.cos(x) ** 2) / (math.sin(x) * math.cos(x)),
    r"\frac{1 - \sin^2 x}{\sin x \cos x}": lambda x: (1 - math.sin(x) ** 2) / (math.sin(x) * math.cos(x)),
    r"\frac{\sec^2 x - 1}{\tan x}": lambda x: (1 / math.cos(x) ** 2 - 1) / math.tan(x),
    r"\frac{\csc^2 x - 1}{\cot x}": lambda x: (1 / math.sin(x) ** 2 - 1) * math.tan(x),
    r"(1 + \tan^2 x)\cos x": lambda x: (1 + math.tan(x) ** 2) * math.cos(x),
    r"\frac{\sin x}{1 - \cos^2 x}": lambda x: math.sin(x) / (1 - math.cos(x) ** 2),
    r"\frac{1 - \sin^2 x}{\cos x}": lambda x: (1 - math.sin(x) ** 2) / math.cos(x),
}


class IdentityEvaluate(_Base):
    name, variant, units = "pc_simplify_trig_identity", "ap_simplify_then_evaluate", UNITS

    def test(self):
        for problem, solution in self.samples():
            expr = self.search(r"f\(x\) = (.+?)\$\. Rewrite", problem)[1]
            func, val, lo, hi = self.search(r"when \$\\(sin|cos) x = ([^$]+)\$ and \$([^$]+) < x < ([^$]+)\$", problem).groups()
            x = angle_from(func, frac(val), ang(lo), ang(hi))
            self.assertAlmostEqual(float(frac(solution)), _EXPRESSIONS[expr](x), delta=1e-7, msg=problem)


# --- 38-40. recursion, partial fractions, polar lines --------------------------------------------

class RecursiveTable(_Base):
    name, variant = "pc_recursive_sequence_term", "ap_table_explicit"

    def test(self):
        for problem, solution in self.samples():
            rule = self.search(r"a_\{n\+1\} = (a_n \+ k|k \\cdot a_n)", problem)[1]
            n_row, a_row = array_rows(problem)
            self.assertEqual(n_row, ["2", "3", "4", "5"])
            terms = [int(v) for v in a_row]
            N = int(self.search(r"What is \$a_\{(\d+)\}\$", problem)[1])
            self.assertGreater(N, 5, problem)
            step = (lambda a, k: a + k) if "+" in rule else (lambda a, k: a * k)
            k = terms[1] - terms[0] if "+" in rule else Fraction(terms[1], terms[0])
            self.assertTrue(all(step(terms[i], k) == terms[i + 1] for i in range(3)), problem)
            a = Fraction(terms[-1])
            for _ in range(N - 5):
                a = step(a, k)
            self.assertEqual(int(solution), a, problem)


class PartialRepeated(_Base):
    name, variant = "pc_partial_fractions", "ap_repeated_factor"

    def test(self):
        for problem, solution in self.samples():
            top, bot = self.search(r"integrate \$\\dfrac\{(.+?)\}\{(.+?)\}\$", problem).groups()
            ask = self.search(r"What is \$([ABC])\$\?", problem)[1]
            roots = [(int(r) if s == "-" else -int(r)) if r else 0 for s, r in re.findall(r"\(x(?: ([+-]) (\d+))?\)", bot)]
            a = roots[0]
            letters = ["A", "B"] + (["C"] if len(roots) > 1 else [])
            terms = [lambda x: 1 / (x - a), lambda x: 1 / (x - a) ** 2] + ([lambda x: 1 / (x - roots[1])] if len(roots) > 1 else [])
            # Solve for the constants from the identity at sample points (exact Gaussian elimination).
            xs = [Fraction(17 + 3 * i, 7) for i in range(len(letters))]
            rows = [[t(x) for t in terms] + [Fraction(ev(top, x)) / ev(bot, x)] for x in xs]
            size = len(letters)
            for i in range(size):
                piv = next(r for r in range(i, size) if rows[r][i] != 0)
                rows[i], rows[piv] = rows[piv], rows[i]
                for r in range(size):
                    if r != i and rows[r][i] != 0:
                        fct = rows[r][i] / rows[i][i]
                        rows[r] = [p - fct * q for p, q in zip(rows[r], rows[i])]
            values = {L: rows[i][-1] / rows[i][i] for i, L in enumerate(letters)}
            self.assertEqual(int(solution), values[ask], problem)


class PolarLine(_Base):
    name, variant = "pc_polar_rectangular_equation", "ap_line_from_polar"

    def test(self):
        for problem, solution in self.samples():
            c, a, sign, b = self.search(r"r = \\dfrac\{" + INT + r"\}\{(-?\d*)\\cos\\theta ([+-]) (\d*)\\sin\\theta\}\$",
                                        problem).groups()
            c, a, b = int(c), _coef(a), _coef(b) * (1 if sign == "+" else -1)
            m, k = parse_line(solution)
            hits = 0
            for deg in range(0, 360, 7):
                t = math.radians(deg)
                den = a * math.cos(t) + b * math.sin(t)
                if abs(den) < 1e-3:
                    continue
                r = c / den
                x, y = r * math.cos(t), r * math.sin(t)
                self.assertAlmostEqual(y, float(m) * x + float(k), delta=1e-6 * max(1, abs(x), abs(y)), msg=problem)
                hits += 1
            self.assertGreater(hits, 10)


# --- round 2: exam formats ------------------------------------------------------------------------

def trig_py(tex):
    r"""LaTeX trig expression (``\frac{6}{\tan x\,(\csc^2 x - 1)}``, ``2\sin^2(x)-\sin(x)-1``) as Python."""
    s = tex.replace(r"\,", "").replace(" ", "")
    while True:
        new = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"((\1)/(\2))", s)
        if new == s:
            break
        s = new
    s = re.sub(r"\\(sin|cos|tan|csc|sec|cot)\^2(?:\(x\)|x)", r"(\1(x))**2", s)
    s = re.sub(r"\\(sin|cos|tan|csc|sec|cot)(?:\(x\)|x)", r"\1(x)", s)
    s = re.sub(r"(\d|\))(\(|[a-z])", r"\1*\2", s)
    s = re.sub(r"(\d|\))(\(|[a-z])", r"\1*\2", s)
    assert "\\" not in s, (tex, s)
    return s


_TRIG_ENV = {"sin": math.sin, "cos": math.cos, "tan": math.tan,
             "csc": lambda x: 1 / math.sin(x), "sec": lambda x: 1 / math.cos(x), "cot": lambda x: 1 / math.tan(x)}


def trig_fn(tex):
    code = compile(trig_py(tex), "<trig>", "eval")
    return lambda x: eval(code, {"__builtins__": {}, **_TRIG_ENV}, {"x": x})  # noqa: S307 - our own generated text


def signed_pi(text):
    """``-3pi/4`` / ``pi`` / ``0`` in radians."""
    text = text.strip()
    return -_pi(text[1:]) if text.startswith("-") else _pi(text)


class TrigQuadraticExact(_Base):
    name, variant, units = "pc_trig_quadratic", "ap_exact_solve", UNITS

    def zeros(self, g, lo, hi, lo_closed, hi_closed):
        """Every zero of g on the interval: grid local minima of |g| refined by ternary search, plus closed ends."""
        n = 1440
        h = (hi - lo) / n
        xs = [lo + h * i for i in range(n + 1)]

        def mag(x):
            try:
                return abs(g(x))
            except ZeroDivisionError:
                return math.inf
        ms = [mag(x) for x in xs]
        found = []
        for i in range(1, n):
            if ms[i] <= ms[i - 1] and ms[i] <= ms[i + 1] and ms[i] < 0.1:
                a, b = xs[i - 1], xs[i + 1]
                for _ in range(80):
                    m1, m2 = a + (b - a) / 3, b - (b - a) / 3
                    a, b = (a, m2) if mag(m1) < mag(m2) else (m1, b)
                x = (a + b) / 2
                if mag(x) < 1e-9 and lo + 1e-7 < x < hi - 1e-7:
                    found.append(x)
        for end, closed in ((lo, lo_closed), (hi, hi_closed)):
            if closed and mag(end) < 1e-9:
                found.append(end)
        out = []
        for x in sorted(found):
            if not out or x - out[-1] > 1e-6:
                out.append(x)
        return out

    def test(self):
        gen = LOCAL_GENERATORS[self.name]
        for unit in self.units:
            random.seed(0)
            for _ in range(SAMPLES):
                with angle_units(unit):
                    problem, solution, _steps, alts = gen(variant=self.variant)
                eq, interval = self.search(r"solve \$(.+?)\$ for \$(.+?)\$\. Give all", problem).groups()
                lhs, rhs = eq.split(" = ")
                r = int(rhs)
                lo, lo_rel, hi_rel, hi = self.search(r"^(.+?) (\\leq|<) x (\\leq|<) (.+)$", interval).groups()
                lo, hi = ang(lo), ang(hi)
                func = self.search(r"\\(sin|cos|tan)", lhs)[1]
                # The equation is a polynomial (degree <= 2) in u = func(x): read its coefficients off p(0), p(1), p(-1),
                # solve for u by the quadratic formula, then solve func(x) = u on the interval (simple zeros in x
                # except where u = +-1, whose double zeros |sin x - u| still locates to ~1e-8).
                code = compile(trig_py(lhs), "<poly>", "eval")
                p = lambda u: eval(code, {"__builtins__": {}, func: lambda x: u}, {"x": 0}) - r  # noqa: E731,S307
                C, s1, s2 = p(0), p(1), p(-1)
                A, B = (s1 + s2) / 2 - C, (s1 - s2) / 2
                if A == 0:
                    us = [-C / B]
                else:
                    disc = B * B - 4 * A * C
                    us = [] if disc < -1e-12 else [(-B + sg * math.sqrt(max(disc, 0))) / (2 * A) for sg in (1, -1)]
                g = _TRIG_ENV[func]
                want = []
                for u in us:
                    want += self.zeros(lambda x, u=u: g(x) - u, lo, hi, lo_rel == r"\leq", hi_rel == r"\leq")
                want = sorted({round(w, 9) for w in want})
                self.assertTrue(want, problem)
                items = [t.strip() for t in solution.split(",")]
                degrees = "in degrees" in problem
                got = sorted(math.radians(float(t)) if degrees else signed_pi(t) for t in items)
                self.assertEqual(len(got), len(want), problem + " -> " + solution)
                for a, b in zip(got, want):
                    self.assertAlmostEqual(a, b, delta=1e-7, msg=problem)
                # Any order is accepted, and in radians the 3dp decimals too.
                accepted = {solution, *alts}
                self.assertIn(", ".join(reversed(items)), accepted, problem)
                if not degrees:
                    self.assertIn(", ".join(f"{v:.3f}".rstrip("0").rstrip(".") for v in got), accepted, problem)


class IdentitySingleTan(_Base):
    name, variant = "pc_simplify_trig_identity", "ap_single_term_tan"

    def test(self):
        gen = LOCAL_GENERATORS[self.name]
        random.seed(0)
        for _ in range(SAMPLES):
            problem, solution, _steps, forms = gen(variant=self.variant)
            expr = self.search(r"Let \$[fgh]\(x\) = (.+?)\$ for all", problem)[1]
            f = trig_fn(expr)
            options = forms.options
            self.assertEqual(len(set(options)), 4, problem)
            self.assertIn(solution, options, problem)

            def option_fn(text):
                m = re.fullmatch(r"(-?\d+)( tan x|/tan x)", text)
                self.assertIsNotNone(m, text)
                c = int(m[1])
                return (lambda x: c * math.tan(x)) if m[2] == " tan x" else (lambda x: c / math.tan(x))
            xs = [0.3, 0.7, 1.2, 2.0, -0.4, 2.6]
            matching = [o for o in options if all(abs(option_fn(o)(x) - f(x)) < 1e-9 * max(1, abs(f(x))) for x in xs)]
            self.assertEqual(matching, [solution], problem)


_HIGH = r"(?:highest|farthest right|farthest outward) position|deepest"
_LOW = r"(?:lowest|farthest left|farthest inward) position|shallowest"
_UP = r"moving (?:upward|to the right|outward)|rising"
_DOWN = r"moving (?:downward|to the left|inward)|falling"


class SinusoidIntervalBehavior(_Base):
    name, variant = "pc_sinusoid_features", "ap_interval_behavior"

    def test(self):
        gen = LOCAL_GENERATORS[self.name]
        random.seed(0)
        for _ in range(SAMPLES):
            problem, solution, _steps, forms = gen(variant=self.variant)
            self.assertEqual(len(set(forms.options)), 4, problem)
            self.assertIn(solution, forms.options, problem)
            letter = self.search(r"The sinusoidal function \$([a-z])\$", problem)[1]
            state = self.search(r"At time \$t = 0\$, [a-z ]+? is (?:at its )?(.+?)\. ", problem)[1]
            if re.search(_HIGH, state):
                phi = 0.0
            elif re.search(_LOW, state):
                phi = math.pi
            elif re.search(_UP, state):
                phi = -math.pi / 2
            else:
                self.assertRegex(state, _DOWN)
                phi = math.pi / 2
            m = re.search(r"between \$(-?\d+)\$ and \$(-?\d+)\$", problem)
            if m:
                lo, hi = int(m[1]), int(m[2])
                D, A = (lo + hi) / 2, (hi - lo) / 2
            else:
                D, A = 0, int(self.search(r"at most \$(\d+)\$", problem)[1])
            m = re.search(r"\$(\d+)\$ full cycles each second", problem)
            P = 1 / int(m[1]) if m else int(self.search(r"One full cycle takes \$(\d+)\$", problem)[1])
            h = lambda t: D + A * math.cos(2 * math.pi * t / P + phi)  # noqa: E731
            # The key points after t = 0, in order, found by scanning for slope and midline sign changes.
            n = 4000
            ts = [1.3 * P * k / n for k in range(1, n + 1)]
            keys = []
            for t0, t1 in zip(ts, ts[1:]):
                d0, d1 = h(t0 + 1e-9 * P) - h(t0), h(t1 + 1e-9 * P) - h(t1)
                if d0 > 0 >= d1:
                    keys.append((t0, "max"))
                elif d0 < 0 <= d1:
                    keys.append((t0, "min"))
                if (h(t0) - D) * (h(t1) - D) < 0:
                    keys.append((t0, "mid"))
            keys.sort()
            described = re.findall(r"([QRSU]) is the (?:first|next) point after (?:\$t = 0\$|[QRSU]) where "
                                   r"(?:\$[a-z]\$ reaches a (maximum|minimum)|the graph of \$[a-z]\$ crosses its (midline))",
                                   problem)
            self.assertEqual([lab for lab, *_ in described], ["Q", "R", "S", "U"], problem)
            kinds = [{"maximum": "max", "minimum": "min"}.get(a or b, "mid") for _, a, b in described]
            self.assertEqual([k for _, k in keys[:4]], kinds, problem)
            first, second = self.search(r"between the \$t\$-coordinates of ([QRSU]) and ([QRSU])", problem).groups()
            i = "QRSU".index(first)
            self.assertEqual("QRSU".index(second), i + 1)
            tm = (keys[i][0] + keys[i + 1][0]) / 2
            e = P * 1e-4
            above = h(tm) > D
            inc = h(tm + e) > h(tm - e)
            cup = h(tm + e) - 2 * h(tm) + h(tm - e) > 0
            if "is true about" in problem:
                side = ("positive" if above else "negative") if D == 0 else (
                    "above its midline" if above else "below its midline")
                want = f"{letter} is {side} and {'increasing' if inc else 'decreasing'}"
            else:
                want = (f"concave {'up' if cup else 'down'}, and the rate of change of {letter} is "
                        f"{'increasing' if cup else 'decreasing'}")
            self.assertEqual(solution, want, problem)


# --- dropdowns -----------------------------------------------------------------------------------

class DropdownTests(SimpleTestCase):
    """The word/interval answers are served as dropdowns, and the solution is one of the options."""

    CASES = [
        ("pc_rational_vertical_asymptotes", "ap_one_sided_limit", None),
        ("pc_sinusoid_features", "ap_increasing_concave", None),
        ("pc_sinusoid_features", "ap_increasing_concave", "degrees"),
        ("pc_sinusoid_features", "ap_increasing_concave", "radians"),
        ("pc_sinusoid_features", "ap_interval_behavior", None),
        ("pc_simplify_trig_identity", "ap_single_term_tan", None),
    ]

    def test_cards_are_dropdowns(self):
        from myapp.views.problems import _make_problem_for_topic

        for name, variant, unit in self.CASES:
            random.seed(0)
            seen = set()
            for _ in range(300):
                card = _make_problem_for_topic(SimpleNamespace(id=1, generator_name=name), variant=variant, angle_unit=unit)
                self.assertIn("choices", card, card["problem"])
                self.assertIn(card["solution"], card["choices"], card["problem"])
                seen.add(card["solution"])
            self.assertGreater(len(seen), 1, f"{name}[{variant}]")
