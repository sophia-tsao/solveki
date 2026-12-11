"""AP-exam-style variants for Pre-Calculus topics 1-40 (trig, triangles, vectors, complex numbers, sequences, rational functions).

Each function attaches to its topic's dispatcher with ``@gen.ap_variant("ap_...")``
and asks the topic's concept the way the AP exam does: "selected values"
tables, graphs described in words, contexts with units and a stated domain,
calculator-active answers correct to three decimal places, abstract-function
items. AP-style variants are served most often (see ``_variants.AP_SHARE``).
They follow the hard constraints in docs/generator-variations.md.
"""
import itertools
import math
import random
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from math import comb, gcd

from . import _accept as accept
from ._angles import RADIANS, angle_tex, angle_unit, unit_word
from ._format import frac_from, num
from ._steps import Steps, paren, tex_frac
from . import geometry, lib_algebra_extra_gen, lib_angles_gen, lib_geometry_gen
from . import precalculus as pc
from .algebra2_variants import _poly
from .calculus_limits import _table

_ROUND = "Round your answer to the nearest thousandth."
_ROUNDED = "Rounded to the nearest thousandth, the answer is"
_FRACTION_HINT = "Express your answer as a fraction in the form a/b, or an integer."
_EXACT_OR_ROUND_PAIR = ("Give each coordinate exactly, or rounded to the nearest thousandth. "
                        "Format your answer as (x, y).")
_TRIPLES = [(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (20, 21, 29)]
# Sign of (cos, sin) in each quadrant.
_QSIGN = {1: (1, 1), 2: (-1, 1), 3: (-1, -1), 4: (1, -1)}
_QNAME = {1: "I", 2: "II", 3: "III", 4: "IV"}


# --- helpers ---------------------------------------------------------------------------------

def _nonzero(lo, hi):
    return random.choice([i for i in range(lo, hi + 1) if i != 0])


def _tex(value):
    r"""A Fraction as LaTeX: ``3``, ``-\frac{3}{4}``."""
    v = Fraction(value)
    return str(v.numerator) if v.denominator == 1 else tex_frac(v.numerator, v.denominator)


def _ptex(value):
    """`_tex`, in parentheses when negative or a fraction (for substituting)."""
    v = Fraction(value)
    t = _tex(v)
    return rf"\left({t}\right)" if v < 0 or v.denominator != 1 else t


def _dec(value):
    """An exact terminating decimal (a Fraction) as text, unrounded: ``0.0225``."""
    v = Fraction(value)
    text = f"{(Decimal(v.numerator) / Decimal(v.denominator)).normalize():f}"
    return "0" if text in ("-0", "") else text


def _show(value):
    """A value rounded half-up to 3 places for a table, without recording a truncation."""
    v = Fraction(value)
    d = (Decimal(v.numerator) / Decimal(v.denominator)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    text = f"{d:f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _coef(k, body):
    """``k`` times ``body`` with a unit coefficient dropped: ``x``, ``-x``, ``3x``."""
    if k == 1:
        return body
    if k == -1:
        return f"-{body}"
    return f"{k}{body}"


def _factor(r, var="x"):
    """``(x - r)`` in LaTeX: ``(x - 3)``, ``(x + 2)``, ``x``."""
    if r == 0:
        return var
    return f"({var} - {r})" if r > 0 else f"({var} + {-r})"


def _poly_in(coeffs, var):
    """`_poly` (coefficients highest degree first) in the variable `var`."""
    return _poly(coeffs).replace("x", var)


def _mul(p, q):
    """Product of two coefficient lists (highest degree first)."""
    out = [0] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            out[i + j] += a * b
    return out


def _add(p, q):
    """Sum of two coefficient lists (highest degree first)."""
    n = max(len(p), len(q))
    p, q = [0] * (n - len(p)) + list(p), [0] * (n - len(q)) + list(q)
    return [a + b for a, b in zip(p, q)]


def _quadrant_range(q, unit, var):
    r"""``\frac{\pi}{2} < \alpha < \pi`` (or in degrees) for an angle in quadrant `q`."""
    return rf"{angle_tex(90 * (q - 1), unit)} < {var} < {angle_tex(90 * q, unit)}"


def _turn(unit, var=r"\theta"):
    r"""``0 \leq \theta < 2\pi`` or ``0^\circ \leq \theta < 360^\circ``."""
    if unit == RADIANS:
        return rf"0 \leq {var} < 2\pi"
    return rf"0^\circ \leq {var} < 360^\circ"


def _deg_sign(unit):
    return "" if unit == RADIANS else r"^\circ"


def _angle_in(q):
    """``(sin, cos)`` Fractions of an angle in quadrant `q` with Pythagorean-triple values."""
    a, b, c = random.choice(_TRIPLES)
    if random.random() < 0.5:
        a, b = b, a
    cs, ss = _QSIGN[q]
    return Fraction(ss * a, c), Fraction(cs * b, c)


def _pythag_step(s, given_name, given, result, q, var):
    """Add the step finding the other of sin/cos from the identity and the quadrant's sign."""
    other = "cos" if given_name == "sin" else "sin"
    word = "positive" if result > 0 else "negative"
    sign = "-" if result < 0 else ""
    s.step(f"Use $\\sin^2{var} + \\cos^2{var} = 1$. In Quadrant {_QNAME[q]}, $\\{other}{var}$ is {word}.",
           rf"\{other}{var} = {sign}\sqrt{{1 - \left({_tex(given)}\right)^2}} = {_tex(result)}")


def _table3(xs, rows):
    """A LaTeX table with an x row and further value rows, laid out like `calculus_limits._table`."""
    cols = "c" * len(xs)
    body = r" \\ \hline ".join(f"{label} & " + " & ".join(str(v) for v in vals)
                               for label, vals in [("x", xs), *rows])
    return (rf"\begin{{array}}{{c}} \rule{{13em}}{{0pt}} \\ "
            rf"{{\footnotesize \begin{{array}}{{c|{cols}}} {body} \end{{array}}}} \end{{array}}")


def _vec(v):
    return r"\langle " + ", ".join(str(c) for c in v) + r" \rangle"


def _hours(t):
    return "hour" if t == 1 else "hours"


# --- 1. Angle sum ------------------------------------------------------------------------------

@geometry.angle_sum.ap_variant("ap_quadrant_signs")
def _ap_angle_sum_quadrants():
    """sin or cos of alpha + beta for angles outside Quadrant I: each quadrant sets a sign."""
    unit = angle_unit(RADIANS)
    ask = random.choice(["sin", "cos"])
    for _ in range(100):
        qa, qb = random.choice([2, 3, 4]), random.choice([1, 2, 3, 4])
        sin_a, cos_a = _angle_in(qa)
        sin_b, cos_b = _angle_in(qb)
        if ask == "sin":
            value = sin_a * cos_b + cos_a * sin_b
        else:
            value = cos_a * cos_b - sin_a * sin_b
        if abs(value) not in (0, 1):
            break
    problem = (
        f"Angles $\\alpha$ and $\\beta$ satisfy $\\sin\\alpha = {_tex(sin_a)}$ with ${_quadrant_range(qa, unit, r'\alpha')}$, "
        f"and $\\cos\\beta = {_tex(cos_b)}$ with ${_quadrant_range(qb, unit, r'\beta')}$. What is the exact value of "
        f"$\\{ask}(\\alpha + \\beta)$? {_FRACTION_HINT}"
    )
    solution = frac_from(value)
    s = Steps()
    _pythag_step(s, "sin", sin_a, cos_a, qa, r"\alpha")
    _pythag_step(s, "cos", cos_b, sin_b, qb, r"\beta")
    if ask == "sin":
        s.formula("The sine sum identity", r"\sin(\alpha + \beta) = \sin\alpha\cos\beta + \cos\alpha\sin\beta")
        s.substitute(rf"= {_ptex(sin_a)}{_ptex(cos_b)} + {_ptex(cos_a)}{_ptex(sin_b)} = {_tex(value)}")
    else:
        s.formula("The cosine sum identity", r"\cos(\alpha + \beta) = \cos\alpha\cos\beta - \sin\alpha\sin\beta")
        s.substitute(rf"= {_ptex(cos_a)}{_ptex(cos_b)} - {_ptex(sin_a)}{_ptex(sin_b)} = {_tex(value)}")
    s.answer(solution)
    return problem, solution, s.done()


# --- 2-6. Vectors and complex numbers ---------------------------------------------------------

@lib_angles_gen.angle_btw_vectors.ap_variant("ap_displacement_turn")
def _ap_angle_between_displacements():
    """A drone flies P -> Q -> R: the angle between the two displacement vectors."""
    unit = angle_unit(RADIANS)
    for _ in range(200):
        P, Q, R = [(random.randint(-8, 8), random.randint(-8, 8)) for _ in range(3)]
        u = (Q[0] - P[0], Q[1] - P[1])
        v = (R[0] - Q[0], R[1] - Q[1])
        if u != (0, 0) and v != (0, 0) and u[0] * v[1] - u[1] * v[0] != 0:
            break
    else:
        P, Q, R = (0, 0), (4, 1), (6, 5)
        u, v = (4, 1), (2, 4)
    dot = u[0] * v[0] + u[1] * v[1]
    nu, nv = u[0] ** 2 + u[1] ** 2, v[0] ** 2 + v[1] ** 2
    phi = math.acos(dot / math.sqrt(nu * nv))
    if unit != RADIANS:
        phi = math.degrees(phi)
    problem = (
        f"A drone flies in a straight line from $P({P[0]}, {P[1]})$ to $Q({Q[0]}, {Q[1]})$, then in a straight line from $Q$ to "
        f"$R({R[0]}, {R[1]})$, with coordinates in meters. What is the angle between the displacement vectors "
        f"$\\overrightarrow{{PQ}}$ and $\\overrightarrow{{QR}}$, in {unit_word(unit)}? {_ROUND}"
    )
    solution = num(phi)
    s = Steps()
    s.step("Each displacement vector is the end point minus the start point.",
           rf"\overrightarrow{{PQ}} = {_vec(u)}, \quad \overrightarrow{{QR}} = {_vec(v)}")
    s.formula("The angle between two vectors", r"\cos\phi = \frac{\vec u \cdot \vec v}{|\vec u|\,|\vec v|}")
    s.substitute(rf"\cos\phi = \frac{{({u[0]})({v[0]}) + ({u[1]})({v[1]})}}{{\sqrt{{{nu}}}\,\sqrt{{{nv}}}}} = "
                 rf"\frac{{{dot}}}{{\sqrt{{{nu}}}\,\sqrt{{{nv}}}}}")
    s.step(f"Take the inverse cosine (calculator in {pc._calculator_mode(unit)}).",
           rf"\phi = \cos^{{-1}}\left(\frac{{{dot}}}{{\sqrt{{{nu * nv}}}}}\right) \approx {solution}{_deg_sign(unit)}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


@lib_algebra_extra_gen.vector_dot.ap_variant("ap_work_done")
def _ap_dot_work():
    """Work done by a constant force along a straight displacement: W = F . d, in joules."""
    for _ in range(200):
        F = (_nonzero(-20, 20), _nonzero(-20, 20))
        A = (random.randint(-9, 9), random.randint(-9, 9))
        B = (random.randint(-9, 9), random.randint(-9, 9))
        d = (B[0] - A[0], B[1] - A[1])
        work = F[0] * d[0] + F[1] * d[1]
        if d[0] and d[1] and work > 0:
            break
    else:
        F, A, B, d = (12, 5), (1, 2), (7, 10), (6, 8)
        work = 112
    problem = (
        f"A constant force $\\vec F = {_vec(F)}$, in newtons, pushes a crate in a straight line from the point "
        f"$({A[0]}, {A[1]})$ to the point $({B[0]}, {B[1]})$, with distances in meters. How much work, in joules, does the "
        "force do on the crate?"
    )
    solution = f"{work}"
    s = Steps()
    s.step("The displacement vector is the end point minus the start point.",
           rf"\vec d = \langle {B[0]} - {paren(A[0])}, {B[1]} - {paren(A[1])} \rangle = {_vec(d)}")
    s.formula("Work done by a constant force", r"W = \vec F \cdot \vec d")
    s.substitute(rf"W = ({F[0]})({d[0]}) + ({F[1]})({d[1]}) = {work}")
    s.answer(solution)
    return problem, solution, s.done()


@pc.pc_orthogonal_projection.ap_variant("ap_wind_component")
def _ap_projection_wind():
    """The scalar component of a wind velocity along a plane's heading (tailwind or headwind)."""
    for _ in range(200):
        w = (random.randint(-40, 40), random.randint(-40, 40))
        h = (_nonzero(-9, 9), _nonzero(-9, 9))
        dot = w[0] * h[0] + w[1] * h[1]
        if dot != 0 and w != (0, 0):
            break
    else:
        w, h, dot = (30, -10), (3, 4), 50
    n2 = h[0] ** 2 + h[1] ** 2
    comp = dot / math.sqrt(n2)
    problem = (
        f"A plane flies in the direction of the vector ${_vec(h)}$. The wind velocity is $\\vec w = {_vec(w)}$, in "
        "kilometers per hour. What is the scalar component of the wind velocity in the direction the plane is flying? "
        f"(A negative value means a headwind.) {_ROUND}"
    )
    solution = num(comp)
    s = Steps()
    s.formula("The scalar component of $\\vec w$ in the direction of $\\vec h$", r"\text{comp}_{\vec h}\vec w = \frac{\vec w \cdot \vec h}{|\vec h|}")
    s.step("Find the dot product and the length of the heading vector.",
           rf"\vec w \cdot \vec h = ({w[0]})({h[0]}) + ({w[1]})({h[1]}) = {dot}, \quad |\vec h| = \sqrt{{{n2}}}")
    s.step("Divide, rounding only at the end.", rf"\frac{{{dot}}}{{\sqrt{{{n2}}}}} \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done(), accept.exact(comp)


@lib_geometry_gen.euclidian_norm.ap_variant("ap_particle_distance")
def _ap_norm_particle():
    """How far a particle travels between two position vectors: the norm of their difference."""
    dim = random.choice([2, 3])
    for _ in range(200):
        p = [random.randint(-9, 9) for _ in range(dim)]
        q = [random.randint(-9, 9) for _ in range(dim)]
        d = [b - a for a, b in zip(p, q)]
        sq = sum(c * c for c in d)
        if sq and math.isqrt(sq) ** 2 != sq:
            break
    else:
        p, q, d, sq = [1, 2], [4, 4], [3, 2], 13
    dist = math.sqrt(sq)
    problem = (
        f"A particle moves in a straight line from the point with position vector $\\vec p = {_vec(p)}$ to the point with "
        f"position vector $\\vec q = {_vec(q)}$, with distances in meters. How far does the particle travel, in meters? "
        f"{_ROUND}"
    )
    solution = num(dist)
    s = Steps()
    s.step("The displacement is $\\vec q - \\vec p$.", rf"\vec q - \vec p = {_vec(d)}")
    s.formula("The distance traveled, the length (Euclidean norm) of the displacement,",
              r"|\vec v| = \sqrt{" + " + ".join(f"v_{i + 1}^2" for i in range(dim)) + "}")
    s.substitute(r"\sqrt{" + " + ".join(f"({c})^2" for c in d) + rf"}} = \sqrt{{{sq}}} \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done(), accept.exact(dist)


@lib_angles_gen.complex_to_polar.ap_variant("ap_argument_full_turn")
def _ap_complex_argument():
    """The argument in [0, 2pi) of a + bi outside Quadrant I, with a calculator."""
    unit = angle_unit(RADIANS)
    q = random.choice([2, 3, 4])
    a, b = random.sample(range(1, 10), 2)
    cs, ss = _QSIGN[q]
    a, b = cs * a, ss * b
    theta = math.atan2(b, a) % (2 * math.pi)
    ref = math.atan(abs(b / a))
    if unit != RADIANS:
        theta, ref = math.degrees(theta), math.degrees(ref)
    bpart = "" if abs(b) == 1 else str(abs(b))
    z = f"{a} {'+' if b > 0 else '-'} {bpart}i"
    problem = (
        f"The complex number $z = {z}$ is written in polar form $z = r(\\cos\\theta + i\\sin\\theta)$ with $r > 0$ and "
        f"${_turn(unit)}$. What is $\\theta$, in {unit_word(unit)}? {_ROUND}"
    )
    solution = num(theta)
    deg = _deg_sign(unit)
    half, full = (r"\pi", r"2\pi") if unit == RADIANS else ("180^\\circ", "360^\\circ")
    place = {2: rf"\theta = {half} - \tan^{{-1}}\left|\frac{{{b}}}{{{a}}}\right|",
             3: rf"\theta = {half} + \tan^{{-1}}\left|\frac{{{b}}}{{{a}}}\right|",
             4: rf"\theta = {full} - \tan^{{-1}}\left|\frac{{{b}}}{{{a}}}\right|"}[q]
    s = Steps()
    s.step(f"Plot $z$ as the point $({a}, {b})$: it is in Quadrant {_QNAME[q]}. Its reference angle is",
           rf"\tan^{{-1}}\left|\frac{{{b}}}{{{a}}}\right| \approx {num(ref)}{deg}")
    s.step(f"Place the angle in Quadrant {_QNAME[q]}, rounding only at the end.", rf"{place} \approx {solution}{deg}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


# --- 7-9. Oblique triangles ----------------------------------------------------------------------

@pc.pc_law_of_sines.ap_variant("ap_obtuse_angle")
def _ap_sines_obtuse():
    """SSA with two triangles: the obtuse solution is the supplement of the inverse sine."""
    unit = angle_unit(RADIANS)
    for _ in range(200):
        rad_a, A = pc._triangle_angle(20, 65, unit)
        b = random.randint(6, 25)
        h = b * math.sin(rad_a)
        lo, hi = math.floor(h) + 1, b - 1
        if lo <= hi:
            a = random.randint(lo, hi)
            if a - h > 0.2:
                break
    else:
        rad_a, A = (0.5, "0.5") if unit == RADIANS else (math.radians(30), "30^\\circ")
        a, b = 9, 12
    acute = math.asin(b * math.sin(rad_a) / a)
    B = math.pi - acute
    if unit != RADIANS:
        acute, B = math.degrees(acute), math.degrees(B)
    suffix = pc._unit_suffix(unit)
    problem = (
        f"In triangle $ABC$, angle $A = {A}${suffix}, side $a = {a}$ (opposite $A$), and side $b = {b}$ (opposite $B$). Two "
        f"different triangles fit these measurements. In the one where angle $B$ is obtuse, what is angle $B$, in "
        f"{unit_word(unit)}? {_ROUND}"
    )
    solution = num(B)
    deg = _deg_sign(unit)
    half = r"\pi" if unit == RADIANS else "180^\\circ"
    s = Steps()
    s.formula("The Law of Sines", rf"\frac{{\sin B}}{{b}} = \frac{{\sin A}}{{a}} \Rightarrow \sin B = \frac{{{b}\sin {A}}}{{{a}}}")
    s.step(f"The inverse sine (calculator in {pc._calculator_mode(unit)}) gives the acute angle with this sine.",
           rf"\sin^{{-1}}\left(\frac{{{b}\sin {A}}}{{{a}}}\right) \approx {num(acute)}{deg}")
    s.step("Sine is also positive for obtuse angles: the obtuse angle with the same sine is the supplement.",
           rf"B = {half} - \sin^{{-1}}\left(\frac{{{b}\sin {A}}}{{{a}}}\right) \approx {solution}{deg}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


@pc.pc_law_of_cosines_side.ap_variant("ap_parallelogram_diagonal")
def _ap_cosines_parallelogram():
    """The longer diagonal of a parallelogram: the Law of Cosines with the obtuse angle."""
    unit = angle_unit(RADIANS)
    rad, T = pc._triangle_angle(25, 80, unit)
    p, q = random.sample(range(5, 31), 2)
    d = math.sqrt(p * p + q * q + 2 * p * q * math.cos(rad))
    suffix = pc._unit_suffix(unit)
    problem = (
        f"A garden is shaped like a parallelogram whose sides of ${p}$ m and ${q}$ m meet at an angle of ${T}${suffix}. A "
        f"straight path runs along the longer diagonal. How long is the path, in meters? {_ROUND}"
    )
    solution = num(d)
    obtuse = rf"(\pi - {T})" if unit == RADIANS else f"{180 - round(math.degrees(rad))}^\\circ"
    s = Steps()
    s.step("Consecutive angles of a parallelogram are supplementary, and the longer diagonal is opposite the obtuse angle.",
           rf"\text{{obtuse angle}} = {obtuse}")
    s.formula("The Law of Cosines", rf"d^2 = {p}^2 + {q}^2 - 2({p})({q})\cos {obtuse}")
    s.step("The cosine of a supplement is the opposite of the cosine.",
           rf"d^2 = {p * p + q * q} + {2 * p * q}\cos {T}")
    s.step("Take the square root, rounding only at the end.", rf"d = \sqrt{{{p * p + q * q} + {2 * p * q}\cos {T}}} \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


@pc.pc_oblique_triangle_area.ap_variant("ap_split_plot")
def _ap_area_split_plot():
    """A plot split by a fence into two triangles, each given by two sides and the included angle."""
    unit = angle_unit(RADIANS)
    r1, T1 = pc._triangle_angle(20, 80, unit)
    r2, T2 = pc._triangle_angle(20, 80, unit)
    AB, AC, AD = (random.randint(10, 60) for _ in range(3))
    area1 = 0.5 * AB * AC * math.sin(r1)
    area2 = 0.5 * AC * AD * math.sin(r2)
    suffix = pc._unit_suffix(unit)
    problem = (
        f"A plot of land $ABCD$ is divided by a straight fence $\\overline{{AC}}$ into triangles $ABC$ and $ACD$. A surveyor "
        f"measures $AB = {AB}$ m, $AC = {AC}$ m, $AD = {AD}$ m, $\\angle BAC = {T1}${suffix}, and $\\angle CAD = {T2}${suffix}. "
        f"What is the area of the plot, in square meters? {_ROUND}"
    )
    solution = num(area1 + area2)
    s = Steps()
    s.formula("The area of a triangle from two sides and the included angle", r"\text{Area} = \frac{1}{2}ab\sin C")
    s.step("Triangle $ABC$ has sides $AB$ and $AC$ with included angle $BAC$.",
           rf"\frac{{1}}{{2}}({AB})({AC})\sin {T1} \approx {num(area1)}")
    s.step("Triangle $ACD$ has sides $AC$ and $AD$ with included angle $CAD$.",
           rf"\frac{{1}}{{2}}({AC})({AD})\sin {T2} \approx {num(area2)}")
    s.step(f"Add the two areas (calculator in {pc._calculator_mode(unit)}), rounding only at the end.",
           rf"\frac{{1}}{{2}}({AB})({AC})\sin {T1} + \frac{{1}}{{2}}({AC})({AD})\sin {T2} \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


# --- 10-12. Inverse trig and trig equations -----------------------------------------------------

@pc.pc_inverse_trig.ap_variant("ap_symmetry_solution")
def _ap_inverse_symmetry():
    """Solve sin/cos/tan(theta) = v on an interval outside the inverse function's range (AP Q4 style)."""
    unit = angle_unit(RADIANS)
    case = random.choice(["sin_q2", "sin_q3", "cos", "tan"])
    if case == "tan":
        v = Fraction(random.choice([k for k in range(10, 401, 5) if k != 100]) * random.choice([1, -1]), 100)
    else:
        v = Fraction(random.choice([k for k in range(10, 96) if k != 50]), 100)
        if case == "sin_q3" or (case == "cos" and random.random() < 0.5):
            v = -v
    fv = float(v)
    a = lambda d: angle_tex(d, unit)  # noqa: E731
    half, full = a(180), a(360)
    if case in ("sin_q2", "sin_q3"):
        func, closed = "sin", True
        lo, hi = (90, 180) if case == "sin_q2" else (180, 270)
        principal, theta = math.asin(fv), math.pi - math.asin(fv)
        rng = rf"\left[{a(-90)}, {a(90)}\right]"
        rule = rf"Sine is symmetric about the $y$-axis: $\sin({half} - x) = \sin x$."
        expr = rf"{half} - \sin^{{-1}}({num(v)})"
    elif case == "cos":
        func, lo, hi, closed = "cos", 180, 360, True
        principal, theta = math.acos(fv), 2 * math.pi - math.acos(fv)
        rng = rf"\left[0, {half}\right]"
        rule = rf"Cosine is symmetric about the $x$-axis: $\cos({full} - x) = \cos x$."
        expr = rf"{full} - \cos^{{-1}}({num(v)})"
    else:
        func, lo, hi, closed = "tan", 90, 270, False
        principal, theta = math.atan(fv), math.pi + math.atan(fv)
        rng = rf"\left({a(-90)}, {a(90)}\right)"
        rule = rf"Tangent repeats every ${half}$: $\tan(x + {half}) = \tan x$."
        expr = rf"{half} + \tan^{{-1}}({num(v)})"
    if unit != RADIANS:
        principal, theta = math.degrees(principal), math.degrees(theta)
    le = r"\leq" if closed else "<"
    problem = (
        rf"Solve $\{func}\theta = {num(v)}$ for ${a(lo)} {le} \theta {le} {a(hi)}$. Give $\theta$ in {unit_word(unit)}. "
        f"{_ROUND}"
    )
    solution = num(theta)
    deg = _deg_sign(unit)
    s = Steps()
    s.step(f"The inverse {pc._FN_NAMES[func]} gives an angle in ${rng}$, outside the interval.",
           rf"\{func}^{{-1}}({num(v)}) \approx {num(principal)}{deg}")
    s.step(rule, rf"\theta = {expr} \approx {solution}{deg}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


@pc.pc_double_angle.ap_variant("ap_from_tangent")
def _ap_double_from_tangent():
    """tan x and the quadrant are given; find sin 2x or cos 2x exactly."""
    unit = angle_unit(RADIANS)
    q = random.choice([2, 3, 4])
    sin_x, cos_x = _angle_in(q)
    tan_x = sin_x / cos_x
    ask = random.choice(["sin", "cos"])
    value = 2 * sin_x * cos_x if ask == "sin" else cos_x * cos_x - sin_x * sin_x
    opp, adj, hyp = abs(sin_x.numerator), abs(cos_x.numerator), sin_x.denominator
    problem = (
        f"If $\\tan x = {_tex(tan_x)}$ and ${_quadrant_range(q, unit, 'x')}$, what is the exact value of $\\{ask} 2x$? "
        f"{_FRACTION_HINT}"
    )
    solution = frac_from(value)
    s = Steps()
    s.step(f"$|\\tan x| = \\frac{{{opp}}}{{{adj}}}$ is opposite over adjacent; the hypotenuse is", rf"\sqrt{{{opp}^2 + {adj}^2}} = {hyp}")
    s.step(f"In Quadrant {_QNAME[q]}, sine is {'positive' if sin_x > 0 else 'negative'} and cosine is "
           f"{'positive' if cos_x > 0 else 'negative'}.", rf"\sin x = {_tex(sin_x)}, \quad \cos x = {_tex(cos_x)}")
    if ask == "sin":
        s.formula("The double-angle identity", r"\sin 2x = 2\sin x\cos x")
        s.substitute(rf"\sin 2x = 2{_ptex(sin_x)}{_ptex(cos_x)} = {_tex(value)}")
    else:
        s.formula("The double-angle identity", r"\cos 2x = \cos^2 x - \sin^2 x")
        s.substitute(rf"\cos 2x = {_ptex(cos_x)}^2 - {_ptex(sin_x)}^2 = {_tex(value)}")
    s.answer(solution)
    return problem, solution, s.done()


@pc.pc_solve_trig_equation.ap_variant("ap_calculator_solutions")
def _ap_trig_equation_calculator():
    """a sin x + b = c with a non-special value: both solutions in one turn, calculator active."""
    unit = angle_unit(RADIANS)
    func = random.choice(["sin", "cos"])
    a = random.randint(2, 6)
    k = random.choice([i for i in range(-a + 1, a) if i != 0 and Fraction(i, a) not in (Fraction(1, 2), Fraction(-1, 2))]
                      or [1])
    if Fraction(k, a) in (Fraction(1, 2), Fraction(-1, 2)):
        a, k = 3, 1
    b = _nonzero(-6, 6)
    c = b + k
    v = Fraction(k, a)
    fv = float(v)
    if func == "sin":
        p = math.asin(fv)
        sols = sorted([p % (2 * math.pi), math.pi - p])
    else:
        p = math.acos(fv)
        sols = sorted([p, 2 * math.pi - p])
    if unit != RADIANS:
        sols = [math.degrees(x) for x in sols]
    texts = [num(x) for x in sols]
    forms = accept.values(texts, var="x")
    solution = forms[0]
    eq = f"{a}\\{func} x {'+' if b > 0 else '-'} {abs(b)} = {c}"
    problem = (
        f"Solve ${eq}$ for ${_turn(unit, 'x')}$. Give all solutions in {unit_word(unit)}, separated by commas, each rounded "
        "to the nearest thousandth."
    )
    half, full = (r"\pi", r"2\pi") if unit == RADIANS else ("180^\\circ", "360^\\circ")
    inv = rf"\{func}^{{-1}}\left({_tex(v)}\right)"
    deg = _deg_sign(unit)
    s = Steps()
    s.step(f"Isolate $\\{func} x$.", rf"\{func} x = \frac{{{c} - {paren(b)}}}{{{a}}} = {_tex(v)}")
    if func == "sin":
        first = rf"x = {full} + {inv}" if p < 0 else rf"x = {inv}"
        s.step(f"A calculator (in {pc._calculator_mode(unit)}) gives one angle; " +
               ("it is negative, so add a full turn." if p < 0 else "it is in the interval."),
               rf"{first} \approx {num(math.degrees(p % (2 * math.pi)) if unit != RADIANS else p % (2 * math.pi))}{deg}")
        s.step("Sine takes the same value at the supplement.",
               rf"x = {half} - {inv} \approx {num(math.degrees(math.pi - p) if unit != RADIANS else math.pi - p)}{deg}")
    else:
        s.step(f"A calculator (in {pc._calculator_mode(unit)}) gives one angle.", rf"x = {inv} \approx {num(sols[0])}{deg}")
        s.step("Cosine takes the same value at the reflection across the $x$-axis.",
               rf"x = {full} - {inv} \approx {num(sols[1])}{deg}")
    s.answer(solution, lead="Rounded to the nearest thousandth, the solutions are")
    return problem, solution, s.done(), forms[1:]


# --- 13-14. Polar coordinates -------------------------------------------------------------------

@pc.pc_polar_to_rectangular.ap_variant("ap_point_on_curve")
def _ap_polar_point_on_curve():
    """The rectangular coordinates of the point on r = a + b cos(theta) at a given theta."""
    unit = angle_unit(RADIANS)
    func = random.choice(["sin", "cos"])
    degs = [60, 90, 120, 180, 240, 270, 300] if func == "cos" else [30, 90, 150, 180, 210, 270, 330]
    for _ in range(100):
        deg = random.choice(degs)
        a, b = random.randint(1, 6), _nonzero(-5, 5)
        tv = pc._exact_trig(func, deg).get(1, Fraction(0))
        r = a + b * tv
        if r != 0:
            break
    cx, sy = pc._exact_trig("cos", deg), pc._exact_trig("sin", deg)
    x_s, y_s = pc._s_scale(cx, r), pc._s_scale(sy, r)
    x, y = pc._s_float(x_s), pc._s_float(y_s)
    th = angle_tex(deg, unit)
    curve = f"{a} {'+' if b > 0 else '-'} {_coef(abs(b), f'\\{func}\\theta')}"
    problem = (
        f"A curve is given in polar coordinates by $r = {curve}$. What are the rectangular coordinates $(x, y)$ of the point "
        f"on the curve where $\\theta = {th}$? {_EXACT_OR_ROUND_PAIR}"
    )
    solution = f"({num(x)}, {num(y)})"
    s = Steps()
    s.step("Find $r$ at this angle.",
           rf"r = {a} {'+' if b > 0 else '-'} {abs(b)}\{func}\left({th}\right) = {a} {'+' if b > 0 else '-'} {abs(b)}{_ptex(tv)} = {_tex(r)}")
    s.step("Convert to rectangular coordinates.", r"x = r\cos\theta, \quad y = r\sin\theta")
    s.substitute(rf"x = {_ptex(r)}\cos\left({th}\right) = {pc._s_tex(x_s)}, \quad y = {_ptex(r)}\sin\left({th}\right) = {pc._s_tex(y_s)}")
    if not (pc._s_rational(x_s) and pc._s_rational(y_s)):
        s.step("Round any irrational coordinate to the nearest thousandth.", rf"\approx {solution}")
    s.answer(solution)
    return problem, solution, s.done(), accept.exact(x, y)


@pc.pc_rectangular_to_polar.ap_variant("ap_negative_radius")
def _ap_rect_to_polar_negative_r():
    """theta for (x, y) written with r < 0: the angle points the opposite way."""
    unit = angle_unit(RADIANS)
    x, y = random.sample([v for v in range(-9, 10) if v != 0], 2)
    if abs(x) == abs(y):
        y = y + (1 if y > 0 else -1)
    ox, oy = -x, -y
    theta = math.atan2(oy, ox) % (2 * math.pi)
    ref = math.atan(abs(oy / ox))
    if unit != RADIANS:
        theta, ref = math.degrees(theta), math.degrees(ref)
    q = {(True, True): 1, (False, True): 2, (False, False): 3, (True, False): 4}[(ox > 0, oy > 0)]
    problem = (
        f"The point with rectangular coordinates $({x}, {y})$ can be written in polar form $(r, \\theta)$ with $r < 0$ and "
        f"${_turn(unit)}$. What is $\\theta$, in {unit_word(unit)}? {_ROUND}"
    )
    solution = num(theta)
    deg = _deg_sign(unit)
    half, full = (r"\pi", r"2\pi") if unit == RADIANS else ("180^\\circ", "360^\\circ")
    ref_tex = rf"\tan^{{-1}}\left|\frac{{{oy}}}{{{ox}}}\right|"
    place = {1: ref_tex, 2: rf"{half} - {ref_tex}", 3: rf"{half} + {ref_tex}", 4: rf"{full} - {ref_tex}"}[q]
    s = Steps()
    s.step("With $r < 0$, the point is $|r|$ units from the origin in the direction opposite $\\theta$, so $\\theta$ points "
           "toward the reflected point.", rf"(-x, -y) = ({ox}, {oy})")
    s.step(f"$({ox}, {oy})$ is in Quadrant {_QNAME[q]}, with reference angle", rf"{ref_tex} \approx {num(ref)}{deg}")
    s.step(f"Place the angle in Quadrant {_QNAME[q]}, rounding only at the end.", rf"\theta = {place} \approx {solution}{deg}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


# --- 15-17. Sequences and series ------------------------------------------------------------------

@pc.pc_finite_geometric_sum.ap_variant("ap_table_sum")
def _ap_geometric_table_sum():
    """A geometric sequence known from a table of its first terms: the sum of the first N terms."""
    r = random.choice([2, 3, -2, -3, Fraction(1, 2), Fraction(-1, 2)])
    r = Fraction(r)
    if abs(r) == 2:
        N = random.randint(6, 9)
        g1 = Fraction(_nonzero(-5, 5))
    elif abs(r) == 3:
        N = random.randint(5, 7)
        g1 = Fraction(_nonzero(-4, 4))
    else:
        N = random.randint(6, 8)
        g1 = Fraction(random.choice([1, 3, -1, -3]) * 2 ** (N - 1))
    terms = [g1 * r ** k for k in range(4)]
    total = g1 * (1 - r ** N) / (1 - r)
    problem = (
        f"The table gives the first four terms of a geometric sequence $g_n$. What is the sum of the first ${N}$ terms, "
        f"$g_1 + g_2 + \\cdots + g_{{{N}}}$? ${_table('n', [1, 2, 3, 4], 'g_n', [frac_from(t) for t in terms])}$"
    )
    solution = frac_from(total)
    s = Steps()
    s.step("The common ratio is the quotient of consecutive terms.", rf"r = \frac{{g_2}}{{g_1}} = \frac{{{_tex(terms[1])}}}{{{_tex(terms[0])}}} = {_tex(r)}")
    s.formula("The sum of the first $N$ terms of a geometric sequence", r"S_N = g_1\,\frac{1 - r^N}{1 - r}")
    s.substitute(rf"S_{{{N}}} = {_ptex(g1)}\cdot\frac{{1 - {_ptex(r)}^{{{N}}}}}{{1 - {_ptex(r)}}} = {_tex(total)}")
    s.answer(solution)
    return problem, solution, s.done()


@pc.pc_sigma_arithmetic_sum.ap_variant("ap_rows_of_seats")
def _ap_arithmetic_rows():
    """An arithmetic sequence known at two rows: the total of the first N rows."""
    a1, d = random.randint(8, 25), random.randint(1, 4)
    i = random.randint(2, 4)
    j = random.randint(i + 3, i + 7)
    N = random.randint(15, 30)
    ai, aj = a1 + (i - 1) * d, a1 + (j - 1) * d
    total = N * (2 * a1 + (N - 1) * d) // 2
    problem = (
        f"Each row of a theater has the same number of seats more than the row in front of it. Row ${i}$ has ${ai}$ seats "
        f"and row ${j}$ has ${aj}$ seats. If $a_n$ is the number of seats in row $n$, how many seats are in the first ${N}$ "
        f"rows, $\\sum_{{n=1}}^{{{N}}} a_n$?"
    )
    solution = f"{total}"
    s = Steps()
    s.step("The common difference is the change in seats per row.", rf"d = \frac{{{aj} - {ai}}}{{{j} - {i}}} = {d}")
    s.step("Step back to row $1$.", rf"a_1 = a_{{{i}}} - ({i - 1})d = {ai} - {(i - 1) * d} = {a1}")
    s.formula("The sum of the first $N$ terms of an arithmetic sequence", r"S_N = \frac{N}{2}\left(2a_1 + (N - 1)d\right)")
    s.substitute(rf"S_{{{N}}} = \frac{{{N}}}{{2}}\left(2({a1}) + ({N - 1})({d})\right) = {total}")
    s.answer(solution)
    return problem, solution, s.done()


@pc.pc_sequence_limit.ap_variant("ap_end_behavior_table")
def _ap_sequence_limit_table():
    """lim a_n of a rational sequence, with selected terms at n = 10, 100, 1000 as evidence."""
    deg = random.choice([1, 2])
    for _ in range(200):
        top = [_nonzero(-9, 9)] + [random.randint(-9, 9) for _ in range(deg)]
        bot = [_nonzero(-9, 9)] + [random.randint(-9, 9) for _ in range(deg)]
        value = Fraction(top[0], bot[0])
        ev = lambda c, n: sum(k * n ** (deg - i) for i, k in enumerate(c))  # noqa: E731
        if value.denominator != 1 and all(ev(bot, n) != 0 for n in (10, 100, 1000)):
            break
    shown = [_show(Fraction(ev(top, n), ev(bot, n))) for n in (10, 100, 1000)]

    def written(c):
        # Sometimes write the constant term first, as AP items often do.
        text = _poly_in(c, "n")
        if c[-1] != 0 and random.random() < 0.4:
            rest = _poly_in(c[:-1] + [0], "n")
            text = f"{c[-1]} {'-' if rest.startswith('-') else '+'} {rest.lstrip('-')}"
        return text

    problem = (
        f"A sequence is defined by $a_n = \\dfrac{{{written(top)}}}{{{written(bot)}}}$ for $n \\geq 1$. What is "
        f"$\\lim_{{n \\to \\infty}} a_n$? {_FRACTION_HINT} Selected terms, rounded to the nearest thousandth, are shown in the "
        f"table. ${_table('n', [10, 100, 1000], 'a_n', shown)}$"
    )
    solution = frac_from(value)
    lead = "n" if deg == 1 else "n^2"
    s = Steps()
    s.step("As $n$ grows, the highest-power terms dominate the numerator and the denominator.",
           rf"a_n \approx \frac{{{_coef(top[0], lead)}}}{{{_coef(bot[0], lead)}}}")
    s.step("The powers of $n$ cancel, leaving the ratio of the leading coefficients.",
           rf"\lim_{{n \to \infty}} a_n = \frac{{{top[0]}}}{{{bot[0]}}} = {_tex(value)}")
    s.step("The table agrees: the terms settle toward this value.", rf"a_{{1000}} \approx {shown[2]}")
    s.answer(solution)
    return problem, solution, s.done()


# --- 18-19. Vectors in context and parametric paths --------------------------------------------

@pc.pc_vector_add.ap_variant("ap_two_legs")
def _ap_vector_two_legs():
    """A boat's position after two legs at constant velocities: start + t1 u + t2 v."""
    x0, y0 = random.randint(-10, 10), random.randint(-10, 10)
    u = (_nonzero(-8, 8), random.randint(-8, 8))
    v = (random.randint(-8, 8), _nonzero(-8, 8))
    t1, t2 = random.randint(1, 4), random.randint(1, 4)
    ex, ey = x0 + t1 * u[0] + t2 * v[0], y0 + t1 * u[1] + t2 * v[1]
    problem = (
        f"A boat starts at the point $({x0}, {y0})$, with distances in kilometers. It travels with constant velocity "
        f"$\\vec u = {_vec(u)}$ km/h for ${t1}$ {_hours(t1)}, then with constant velocity $\\vec v = {_vec(v)}$ km/h for ${t2}$ "
        f"{_hours(t2)}. Where is the boat then? Give its position as (x, y)."
    )
    forms = accept.pair(ex, ey)
    solution = forms[0]
    s = Steps()
    s.step("Each leg's displacement is its velocity times its time.",
           rf"{t1}\vec u = {_vec((t1 * u[0], t1 * u[1]))}, \quad {t2}\vec v = {_vec((t2 * v[0], t2 * v[1]))}")
    s.step("Add both displacements to the starting point, component by component.",
           rf"({x0} + {paren(t1 * u[0])} + {paren(t2 * v[0])},\ {y0} + {paren(t1 * u[1])} + {paren(t2 * v[1])}) = ({ex}, {ey})")
    s.answer(solution)
    return problem, solution, s.done(), forms[1:]


def _quad_terms(a, b, c, u):
    """TeX for a*u^2 + b*u + c, dropping zero terms and unit coefficients."""
    out = ""
    for coef, body in ((a, f"{u}^2"), (b, u), (c, "")):
        if coef == 0:
            continue
        mag = abs(coef)
        text = (("" if mag == 1 else f"{mag}") + body) if body else f"{mag}"
        if out:
            out += (" - " if coef < 0 else " + ") + text
        else:
            out = ("-" if coef < 0 else "") + text
    return out or "0"


@pc.pc_parametric_to_rectangular.ap_variant("ap_path_function")
def _ap_parametric_path_function():
    """The path x(t), y(t) lies on y = f(x): eliminate t to evaluate f at a given x."""
    p = random.choice([1, 2, 3, -1, -2])
    h = random.randint(-6, 6)
    a, b, c = _nonzero(-3, 3), random.randint(-6, 6), random.randint(-9, 9)
    t0 = _nonzero(-4, 4)
    x0, y0 = p * t0 + h, a * t0 * t0 + b * t0 + c
    xt, yt = _poly_in([p, h], "t"), _poly_in([a, b, c], "t")
    problem = (
        f"A particle moves along a path with $x(t) = {xt}$ and $y(t) = {yt}$ for all real numbers $t$. The path lies on the "
        f"graph of a function $y = f(x)$. What is $f({x0})$?"
    )
    solution = f"{y0}"
    shift = _factor(h).strip("()") if h else "x"
    t_of_x = rf"\frac{{{shift}}}{{{p}}}" if p not in (1, -1) else (shift if p == 1 else rf"-({shift})")
    s = Steps()
    s.step("Solve $x(t)$ for $t$.", rf"t = {t_of_x}")
    s.step("Substitute into $y(t)$: this is $f(x)$.",
           rf"f(x) = {_quad_terms(a, b, c, rf'\left({t_of_x}\right)')}")
    s.step(f"At $x = {x0}$, $t = {t0}$.", rf"f({x0}) = {_quad_terms(a, b, c, f'({t0})')} = {y0}")
    s.answer(solution)
    return problem, solution, s.done()


# --- 20-23. The unit circle and circles of radius r ---------------------------------------------

@pc.pc_unit_circle_point.ap_variant("ap_circle_radius")
def _ap_circle_point():
    """The terminal ray of a standard angle meets a circle of radius r: the point (r cos, r sin)."""
    unit = angle_unit(RADIANS)
    R = random.randint(2, 10)
    deg = random.choice([30, 45, 60, 120, 135, 150, 210, 225, 240, 300, 315, 330])
    x_s, y_s = pc._s_scale(pc._exact_trig("cos", deg), R), pc._s_scale(pc._exact_trig("sin", deg), R)
    x, y = pc._s_float(x_s), pc._s_float(y_s)
    th = angle_tex(deg, unit)
    problem = (
        f"The angle $\\theta = {th}$ is in standard position. Its terminal ray intersects the circle $x^2 + y^2 = {R * R}$ at "
        f"the point $P$. What are the coordinates of $P$? {_EXACT_OR_ROUND_PAIR}"
    )
    solution = f"({num(x)}, {num(y)})"
    s = Steps()
    s.step(f"The circle has radius $\\sqrt{{{R * R}}} = {R}$, so the point is $(r\\cos\\theta, r\\sin\\theta)$.")
    s.substitute(rf"P = \left({R}\cos\left({th}\right), {R}\sin\left({th}\right)\right) = \left({pc._s_tex(x_s)}, {pc._s_tex(y_s)}\right)",
                 text="Use the unit-circle values of cosine and sine.")
    s.step("Round any irrational coordinate to the nearest thousandth.", rf"\approx {solution}")
    s.answer(solution)
    return problem, solution, s.done(), accept.exact(x, y)


def _ray_point(q):
    """A point (x, y) in quadrant q with hypotenuse k*c, from a scaled triple: (x, y, r)."""
    a, b, c = random.choice(_TRIPLES)
    if random.random() < 0.5:
        a, b = b, a
    k = random.randint(1, 3)
    cs, ss = _QSIGN[q]
    return cs * k * b, ss * k * a, k * c


@pc.pc_unit_circle_sin.ap_variant("ap_point_on_ray")
def _ap_sin_point_on_ray():
    """sin(theta) from any point on the terminal ray: y / r."""
    q = random.choice([1, 2, 3, 4])
    x, y, r = _ray_point(q)
    problem = (
        f"The terminal ray of an angle $\\theta$ in standard position passes through the point $({x}, {y})$. What is "
        f"$\\sin\\theta$? {_FRACTION_HINT}"
    )
    value = Fraction(y, r)
    solution = frac_from(value)
    s = Steps()
    s.step("The distance from the origin to the point is", rf"r = \sqrt{{({x})^2 + ({y})^2}} = \sqrt{{{x * x + y * y}}} = {r}")
    s.formula("For a point on the terminal ray, sine", r"\sin\theta = \frac{y}{r}")
    s.substitute(rf"\sin\theta = \frac{{{y}}}{{{r}}} = {_tex(value)}")
    s.answer(solution)
    return problem, solution, s.done()


@pc.pc_unit_circle_cos.ap_variant("ap_circle_quadrant")
def _ap_cos_circle_quadrant():
    """A point on x^2 + y^2 = R^2 in a stated quadrant with a known y: cos(theta) = x / R."""
    q = random.choice([1, 2, 3, 4])
    x, y, r = _ray_point(q)
    problem = (
        f"The point $P$ lies on the circle $x^2 + y^2 = {r * r}$ in Quadrant {_QNAME[q]} and has $y$-coordinate ${y}$. The "
        f"angle $\\theta$ is in standard position, and its terminal ray passes through $P$. What is $\\cos\\theta$? "
        f"{_FRACTION_HINT}"
    )
    value = Fraction(x, r)
    solution = frac_from(value)
    s = Steps()
    s.step("Find $x$ from the circle's equation.", rf"x^2 = {r * r} - ({y})^2 = {x * x} \Rightarrow x = \pm {abs(x)}")
    s.step(f"In Quadrant {_QNAME[q]}, $x$ is {'positive' if x > 0 else 'negative'}.", f"x = {x}")
    s.formula("On a circle of radius $r$, cosine", rf"\cos\theta = \frac{{x}}{{r}} = \frac{{{x}}}{{{r}}}"
              + ("" if gcd(abs(x), r) == 1 else f" = {_tex(value)}"))
    s.answer(solution)
    return problem, solution, s.done()


@pc.pc_unit_circle_tan.ap_variant("ap_ray_slope")
def _ap_tan_ray_slope():
    """tan(theta) is the slope of the terminal ray through a point on a circle (known x, quadrant)."""
    q = random.choice([1, 2, 3, 4])
    x, y, r = _ray_point(q)
    problem = (
        f"The point $P$ lies on the circle $x^2 + y^2 = {r * r}$ in Quadrant {_QNAME[q]} and has $x$-coordinate ${x}$. The "
        f"angle $\\theta$ is in standard position, and its terminal ray passes through $P$. What is $\\tan\\theta$? "
        f"{_FRACTION_HINT}"
    )
    value = Fraction(y, x)
    solution = frac_from(value)
    s = Steps()
    s.step("Find $y$ from the circle's equation.", rf"y^2 = {r * r} - ({x})^2 = {y * y} \Rightarrow y = \pm {abs(y)}")
    s.step(f"In Quadrant {_QNAME[q]}, $y$ is {'positive' if y > 0 else 'negative'}.", f"y = {y}")
    s.step("$\\tan\\theta$ is the slope of the terminal ray from the origin through $P$.",
              rf"\tan\theta = \frac{{y}}{{x}} = \frac{{{y}}}{{{x}}} = {_tex(value)}")
    s.answer(solution)
    return problem, solution, s.done()


# --- 24. Quadratic-form trig equation -----------------------------------------------------------

_ROOTS = [Fraction(v) for v in ("1", "-1", "1/2", "-1/2", "1/3", "-1/3", "2/3", "-2/3", "1/4", "-1/4", "3/4", "-3/4",
                                "2", "-2", "3", "3/2", "-3/2", "0")]


def _u_factor(r):
    """``(2u - 1)`` for the root 1/2, ``u`` for 0."""
    if r == 0:
        return "u"
    q, p = r.denominator, r.numerator
    lead = "u" if q == 1 else f"{q}u"
    return f"({lead} - {p})" if p > 0 else f"({lead} + {-p})"


def _one_turn_solutions(func, r):
    """Solutions in [0, 2pi) of sin x = r or cos x = r (radians), |r| <= 1."""
    v = float(r)
    if func == "sin":
        if r == 1:
            return [math.pi / 2]
        if r == -1:
            return [3 * math.pi / 2]
        p = math.asin(v)
        return sorted({round(p % (2 * math.pi), 12), round(math.pi - p, 12)})
    if r == 1:
        return [0.0]
    if r == -1:
        return [math.pi]
    p = math.acos(v)
    return sorted({p, 2 * math.pi - p})


@pc.pc_trig_quadratic.ap_variant("ap_greatest_solution")
def _ap_trig_quadratic_greatest():
    """Factor a quadratic in sin x or cos x, reject roots outside [-1, 1], give the greatest solution."""
    unit = angle_unit(RADIANS)
    func = random.choice(["sin", "cos"])
    for _ in range(200):
        r1, r2 = random.choice(_ROOTS), random.choice(_ROOTS)
        if (abs(r1) <= 1 or abs(r2) <= 1) and not (r1 == 0 and r2 == 0):
            break
    else:
        r1, r2 = Fraction(1, 2), Fraction(2)
    q1, p1, q2, p2 = r1.denominator, r1.numerator, r2.denominator, r2.numerator
    A, B, C = q1 * q2, -(q1 * p2 + q2 * p1), p1 * p2
    g = gcd(gcd(A, abs(B)), abs(C)) or 1
    A, B, C = A // g, B // g, C // g
    roots = sorted({r1, r2})
    kept = [r for r in roots if abs(r) <= 1]
    sols = sorted(x for r in kept for x in _one_turn_solutions(func, r))
    best = sols[-1]
    conv = (lambda x: x) if unit == RADIANS else math.degrees
    equation = pc._format_quadratic_trig(A, B, C, func)
    problem = (
        f"Consider the equation ${equation} = 0$ for ${_turn(unit, 'x')}$. What is the greatest solution, in "
        f"{unit_word(unit)}? {_ROUND}"
    )
    solution = num(conv(best))
    factored = f"{_u_factor(r1)}^2" if r1 == r2 else f"{_u_factor(r1)}{_u_factor(r2)}"
    s = Steps()
    s.substitute(rf"{_poly_in([A, B, C], 'u')} = 0", text=f"Let $u = \\{func} x$; the equation is quadratic in $u$.")
    s.step("Factor and solve for $u$.", rf"{factored} = 0 \Rightarrow " + r" \text{ or } ".join(f"u = {_tex(r)}" for r in roots))
    rejected = [r for r in roots if abs(r) > 1]
    if rejected:
        s.step(f"$\\{func} x$ is always between $-1$ and $1$, so reject " + ", ".join(f"$u = {_tex(r)}$" for r in rejected) + ".")
    deg = _deg_sign(unit)
    s.step(f"Solve $\\{func} x = u$ for each remaining value in one turn (calculator in {pc._calculator_mode(unit)}).",
           "x \\approx " + ", ".join(f"{num(conv(x))}{deg}" for x in sols))
    s.answer(solution, lead="The greatest, rounded to the nearest thousandth, is")
    return problem, solution, s.done()


# Exact square roots of the special values sin^2, cos^2 or tan^2 can take: value -> LaTeX of its root.
_SQRT_TEX = {Fraction(1, 4): r"\frac{1}{2}", Fraction(1, 2): r"\frac{\sqrt{2}}{2}", Fraction(3, 4): r"\frac{\sqrt{3}}{2}",
             Fraction(1): "1", Fraction(1, 3): r"\frac{\sqrt{3}}{3}", Fraction(3): r"\sqrt{3}", Fraction(0): "0"}
_SQUARE_VALUES = {"sin": [Fraction(1, 4), Fraction(1, 2), Fraction(3, 4), Fraction(1)],
                  "cos": [Fraction(1, 4), Fraction(1, 2), Fraction(3, 4), Fraction(1)],
                  "tan": [Fraction(1, 3), Fraction(1), Fraction(3)]}
# Rational roots u of a quadratic in sin x / cos x (or tan x) whose solutions are special angles, and roots to reject.
_SPECIAL_ROOTS = {"sin": [Fraction(v) for v in ("0", "1", "-1", "1/2", "-1/2")],
                  "cos": [Fraction(v) for v in ("0", "1", "-1", "1/2", "-1/2")],
                  "tan": [Fraction(v) for v in ("0", "1", "-1")]}
_REJECTED_ROOTS = [Fraction(v) for v in ("2", "-2", "3", "-3", "3/2", "-3/2")]
# Intervals in degrees: (lo, hi, lo closed, hi closed); the full turn is drawn most often.
_EXACT_INTERVALS = [(0, 360, True, False)] * 3 + [(0, 180, True, True), (-180, 180, False, True), (0, 90, True, True),
                                                  (-90, 90, True, True)]
_TAN_INTERVALS = [(0, 360, True, False)] * 3 + [(0, 180, True, True), (-90, 90, False, False), (-180, 180, False, True)]


def _pi_answer(fr):
    """A signed multiple of pi as typeable text: ``0``, ``pi/2``, ``-3pi/4``, ``2pi``."""
    fr = Fraction(fr)
    sign = "-" if fr < 0 else ""
    return sign + _pi_text(abs(fr))


def _trig_value(func, deg):
    x = math.radians(deg)
    return {"sin": math.sin, "cos": math.cos, "tan": math.tan}[func](x)


def _special_solutions(func, values, lo, hi, lo_closed, hi_closed):
    """Whole-degree x in the interval with func(x) equal to one of `values` (tan undefined at odd multiples of 90)."""
    out = []
    for d in range(lo, hi + 1):
        if (d == lo and not lo_closed) or (d == hi and not hi_closed):
            continue
        if func == "tan" and d % 180 == 90:
            continue
        if any(abs(_trig_value(func, d) - float(v)) < 1e-9 for v in values):
            out.append(d)
    return out


def _interval_tex(lo, hi, lo_closed, hi_closed, unit, var="x"):
    lo_rel, hi_rel = (r"\leq" if lo_closed else "<"), (r"\leq" if hi_closed else "<")
    return rf"{angle_tex(lo, unit)} {lo_rel} {var} {hi_rel} {angle_tex(hi, unit)}"


def _angle_list_forms(degs, unit):
    """Every accepted spelling of a list of angles (whole degrees) in any order: exact pi multiples, or degrees."""
    if unit != RADIANS:
        return accept.values(degs, var="x")
    fracs = [Fraction(d, 180) for d in sorted(degs)]
    forms = []
    for order in itertools.permutations(fracs):
        exact = ", ".join(_pi_answer(f) for f in order)
        forms += [exact, exact.replace("pi", "π"), f"x = {exact}", ", ".join(num(float(f) * math.pi) for f in order)]
    return accept.words(*forms)


@pc.pc_trig_quadratic.ap_variant("ap_exact_solve")
def _ap_trig_quadratic_exact():
    """AP Q4(A)(ii), no calculator: every solution of k f^2(x) = m, or of a factorable quadratic in f(x), on an interval."""
    unit = angle_unit(RADIANS)
    for _ in range(300):
        func = random.choice(["sin", "cos", "sin", "cos", "tan"])
        lo, hi, lo_closed, hi_closed = random.choice(_TAN_INTERVALS if func == "tan" else _EXACT_INTERVALS)
        squared = random.random() < 0.5
        if squared:
            v = random.choice(_SQUARE_VALUES[func])
            k = v.denominator * random.randint(1, 3)
            m = int(v * k)
            roots = [v]
            values = [math.sqrt(v), -math.sqrt(v)]
        else:
            good = _SPECIAL_ROOTS[func]
            r1 = random.choice(good)
            r2 = random.choice(good + _REJECTED_ROOTS) if func != "tan" else random.choice(good)
            if r1 == r2 == 0:
                continue
            roots = sorted({r1, r2})
            values = [float(r) for r in roots if abs(r) <= 1]
        sols = _special_solutions(func, values, lo, hi, lo_closed, hi_closed)
        if 1 <= len(sols) <= 4 and not (unit == RADIANS and sols == [180]):
            break
    else:
        func, squared, lo, hi, lo_closed, hi_closed = "sin", True, 0, 360, True, False
        v, k, m = Fraction(1, 4), 4, 1
        roots, values, sols = [v], [0.5, -0.5], [30, 150, 210, 330]
    f, fsq = rf"\{func}(x)", rf"\{func}^2(x)"
    if squared:
        if random.random() < 0.5:
            equation = f"{_coef(k, fsq)} = {m}"
        else:
            equation = f"{_coef(k, fsq)} - {m} = 0"
    else:
        r1, r2 = roots[0], roots[-1]
        q1, p1, q2, p2 = r1.denominator, r1.numerator, r2.denominator, r2.numerator
        A, B, C = q1 * q2, -(q1 * p2 + q2 * p1), p1 * p2
        if len(roots) == 1:
            A, B, C = q1 * q1, -2 * q1 * p1, p1 * p1
        g = gcd(gcd(A, abs(B)), abs(C)) or 1
        A, B, C = A // g, B // g, C // g
        equation = f"{pc._format_quadratic_trig(A, B, C, func)} = 0"
    interval = _interval_tex(lo, hi, lo_closed, hi_closed, unit)
    if unit == RADIANS:
        ask = ("Give all solutions as exact values in terms of pi (such as 3pi/4), separated by commas. You may list them "
               "in any order.")
    else:
        ask = "Give all solutions in degrees, separated by commas. You may list them in any order."
    problem = f"Without using a calculator, solve ${equation}$ for ${interval}$. {ask}"
    forms = _angle_list_forms(sols, unit)
    solution = forms[0]
    s = Steps()
    if squared:
        s.step(f"Isolate ${fsq}$.", rf"{fsq} = {_tex(Fraction(m, k))}")
        s.step("Take the square root of both sides; both signs are possible.", rf"{f} = \pm {_SQRT_TEX[v]}")
    else:
        factored = f"{_u_factor(roots[0])}^2" if len(roots) == 1 else f"{_u_factor(roots[0])}{_u_factor(roots[1])}"
        s.substitute(rf"{_poly_in([A, B, C], 'u')} = 0", text=f"Let $u = {f}$; the equation is quadratic in $u$.")
        s.step("Factor and solve for $u$.", rf"{factored} = 0 \Rightarrow " + r" \text{ or } ".join(f"u = {_tex(r)}" for r in roots))
        rejected = [r for r in roots if abs(r) > 1]
        if rejected:
            s.step(f"${f}$ is always between $-1$ and $1$, so reject " + ", ".join(f"$u = {_tex(r)}$" for r in rejected) + ".")
    shown = ", ".join(angle_tex(d, unit) for d in sols)
    s.step(f"Use the unit circle to find every $x$ with ${interval}$ that gives these values of ${f}$.", rf"x = {shown}")
    s.answer(solution)
    return problem, solution, s.done(), forms[1:]


# --- 25-31. Rational functions ------------------------------------------------------------------

_INF_OPTIONS = ["infinity", "negative infinity"]


@pc.pc_rational_vertical_asymptotes.ap_variant("ap_one_sided_limit")
def _ap_va_one_sided():
    """The one-sided limit at a vertical asymptote: the signs of the factors decide +inf or -inf."""
    a, z, b = random.sample(range(-6, 7), 3)
    m = random.choice([1, 1, 2])
    k = _nonzero(-4, 4)
    side = random.choice(["+", "-"])
    other = Fraction(k * (a - z), a - b)
    near = 1 if side == "+" or m % 2 == 0 else -1
    sign = (1 if other > 0 else -1) * near
    numer = f"{_coef(k, _factor(z))}" if z else (f"{k}x" if k not in (1, -1) else _coef(k, "x"))
    pole = _factor(a) + ("^2" if m == 2 else "")
    denom = pole + _factor(b)
    problem = (
        f"Let $r(x) = \\dfrac{{{numer}}}{{{denom}}}$. The graph of $r$ has a vertical asymptote at $x = {a}$. Which is "
        f"$\\lim_{{x \\to {paren(a)}^{{{side}}}}} r(x)$?"
    )
    forms = accept.choice(_INF_OPTIONS[0] if sign > 0 else _INF_OPTIONS[1], _INF_OPTIONS, *accept.infinite(sign))
    solution = forms[0]
    tiny = "0^{+}" if near > 0 else "0^{-}"
    s = Steps()
    s.step(f"As $x \\to {paren(a)}^{{{side}}}$, the factor ${pole}$ approaches $0$ through "
           f"{'positive' if near > 0 else 'negative'} values.", rf"{pole} \to {tiny}")
    s.step("The other factors approach a nonzero number.", rf"\frac{{{k}({a} - {paren(z)})}}{{{a} - {paren(b)}}} = {_tex(other)}")
    s.step("A nonzero number divided by values shrinking to $0$ grows without bound; the signs decide its direction.",
           rf"\frac{{{_tex(other)}}}{{{tiny}}} \to {'' if sign > 0 else '-'}\infty")
    s.answer(solution)
    return problem, solution, s.done(), forms[1:]


@pc.pc_rational_zeros.ap_variant("ap_table_zero")
def _ap_rational_zero_table():
    """p and q known from a table: r = p/q is zero where p = 0 and q != 0 (not where both vanish)."""
    xs = sorted(random.sample(range(-4, 6), 5))
    z, d = random.sample(xs, 2)
    f = random.choice([v for v in range(-7, 8) if v not in xs])
    k, m = _nonzero(-3, 3), _nonzero(-2, 2)
    ps = [k * (x - z) * (x - d) for x in xs]
    qs = [m * (x - d) * (x - f) for x in xs]
    problem = (
        "The functions $p$ and $q$ are polynomials, and $r(x) = \\dfrac{p(x)}{q(x)}$. Selected values of $p$ and $q$ are "
        f"given in the table. At which value of $x$ in the table is $r(x) = 0$? ${_table3(xs, [('p(x)', ps), ('q(x)', qs)])}$"
    )
    solution = f"{z}"
    s = Steps()
    s.step("A quotient is $0$ exactly where its numerator is $0$ and its denominator is not.")
    s.step(f"At $x = {z}$: $p({z}) = 0$ and $q({z}) = {qs[xs.index(z)]} \\neq 0$, so $r({z}) = 0$.")
    s.step(f"At $x = {d}$: $p({d}) = 0$ but $q({d}) = 0$ too, so $r({d})$ is undefined, not $0$.")
    s.answer(solution)
    return problem, solution, s.done(), accept.value(z, "x")


@pc.pc_rational_holes.ap_variant("ap_expanded_hole")
def _ap_hole_expanded():
    """A hole in r = N/D with both written expanded: factor, cancel, then take the limit."""
    h = _nonzero(-5, 5)
    m, n = random.sample([v for v in range(-6, 7) if v != h], 2)
    k, l = random.choice([1, 1, 2, -1, 3]), random.choice([1, 1, 2])
    N = [k, -k * (h + m), k * h * m]
    D = [l, -l * (h + n), l * h * n]
    y = Fraction(k * (h - m), l * (h - n))
    problem = (
        f"Let $r(x) = \\dfrac{{{_poly(N)}}}{{{_poly(D)}}}$. The graph of $r$ has a hole. What are the coordinates of the hole? "
        "Format your answer as (x, y), giving y as an integer or a fraction a/b."
    )
    forms = accept.pair(h, y)
    solution = forms[0]
    kt = "" if k == 1 else ("-" if k == -1 else str(k))
    lt = "" if l == 1 else str(l)
    s = Steps()
    s.step("Factor the numerator and the denominator.",
           rf"r(x) = \frac{{{kt}{_factor(h)}{_factor(m)}}}{{{lt}{_factor(h)}{_factor(n)}}}")
    s.step(f"The common factor ${_factor(h)}$ cancels, so the hole is at $x = {h}$.",
           rf"r(x) = \frac{{{kt}{_factor(m)}}}{{{lt}{_factor(n)}}}, \quad x \neq {h}")
    s.step("The hole's $y$-coordinate is the limit there: substitute into the simplified form.",
           rf"\lim_{{x \to {h}}} r(x) = \frac{{{k}({h} - {paren(m)})}}{{{l}({h} - {paren(n)})}} = {_tex(y)}")
    s.answer(solution)
    return problem, solution, s.done(), forms[1:]


@pc.pc_rational_horizontal_asymptote.ap_variant("ap_long_run_concentration")
def _ap_ha_concentration():
    """A concentration model C(t): its long-run value is the horizontal asymptote."""
    if random.random() < 0.25:
        a, c, d = random.randint(10, 90), random.randint(1, 6), random.randint(1, 20)
        model = rf"\dfrac{{{a}t}}{{{_poly_in([c, 0, d], 't')}}}"
        value = Fraction(0)
        context = ("The concentration of a medication in a patient's blood, in milligrams per liter, $t$ hours after an "
                   "injection is modeled by")
        lead_step = (r"The numerator has lower degree than the denominator, so the fraction approaches $0$.",
                     rf"\lim_{{t \to \infty}} {model.replace('dfrac', 'frac')} = 0")
    else:
        for _ in range(100):
            a, b, c, d = random.randint(2, 30), random.randint(0, 20), random.randint(2, 12), random.randint(1, 50)
            if Fraction(a, c).denominator != 1 and Fraction(b, d) != Fraction(a, c):
                break
        top = f"{a}t" + (f" + {b}" if b else "")
        model = rf"\dfrac{{{top}}}{{{c}t + {d}}}"
        value = Fraction(a, c)
        context = ("A valve opens and salt water flows into a tank. The concentration of salt in the tank, in grams per "
                   "liter, $t$ minutes later is modeled by")
        lead_step = ("The numerator and denominator have the same degree, so the limit is the ratio of the leading "
                     "coefficients.", rf"\lim_{{t \to \infty}} \frac{{{top}}}{{{c}t + {d}}} = \frac{{{a}}}{{{c}}} = {_tex(value)}")
    problem = (
        f"{context} $C(t) = {model}$ for $t \\geq 0$. According to the model, what value does the concentration approach "
        f"in the long run? {_FRACTION_HINT}"
    )
    solution = frac_from(value)
    s = Steps()
    s.step("The long-run value is the limit as $t \\to \\infty$: the horizontal asymptote of $C$.")
    s.step(*lead_step)
    s.answer(solution)
    return problem, solution, s.done()


@pc.pc_rational_slant_asymptote.ap_variant("ap_large_x_linear")
def _ap_slant_large_x():
    """Cubic over quadratic: for large |x|, r behaves like the quotient line."""
    p, q = random.randint(-6, 6), random.randint(-6, 6)
    m, b0 = _nonzero(-4, 4), random.randint(-6, 6)
    for _ in range(100):
        rs, rt = random.randint(-9, 9), random.randint(-9, 9)
        if rs or rt:
            break
    D = [1, p, q]
    N = _add(_mul(D, [m, b0]), [rs, rt])
    problem = (
        f"For large values of $|x|$, the graph of $r(x) = \\dfrac{{{_poly(N)}}}{{{_poly(D)}}}$ behaves like the graph of a "
        "linear function. What is the equation of that line? Write your answer in the form y = mx+b."
    )
    forms = accept.linear(m, b0)
    solution = forms[0]
    s = Steps()
    s.step("Divide the numerator by the denominator (polynomial long division).",
           rf"r(x) = {_poly([m, b0])} + \frac{{{_poly([rs, rt])}}}{{{_poly(D)}}}")
    s.step("The remainder fraction has a lower-degree numerator, so it approaches $0$ as $|x|$ grows.",
           rf"\frac{{{_poly([rs, rt])}}}{{{_poly(D)}}} \to 0")
    s.step("So $r(x)$ approaches the quotient line.", f"y = {_poly([m, b0])}")
    s.answer(solution)
    return problem, solution, s.done(), forms[1:]


_INITIAL_CONTEXTS = [
    ("P", "The number of deer in a park, in hundreds, $t$ years after a herd is introduced is modeled by", "years",
     "number of deer, in hundreds"),
    ("C", "The concentration of a dye in a stream, in milligrams per liter, $t$ hours after a spill is modeled by", "hours",
     "concentration, in milligrams per liter"),
    ("A", "The average cost per unit, in dollars, of a printer that has run for $t$ months is modeled by", "months",
     "average cost per unit, in dollars"),
]


@pc.pc_rational_y_intercept.ap_variant("ap_initial_value")
def _ap_y_intercept_initial():
    """A rational model's initial value is its vertical intercept, r(0)."""
    name, context, _units, quantity = random.choice(_INITIAL_CONTEXTS)
    if random.random() < 0.5:
        a, b, c, d = random.randint(1, 20), random.randint(1, 40), random.randint(1, 9), random.randint(1, 12)
        model = rf"\dfrac{{{a}t + {b}}}{{{c}t + {d}}}"
        value, raw = Fraction(b, d), (b, d)
        sub = rf"{name}(0) = \frac{{{a}(0) + {b}}}{{{c}(0) + {d}}} = \frac{{{b}}}{{{d}}}"
    else:
        k, u, v, w = random.randint(2, 30), random.randint(1, 9), random.randint(1, 9), random.randint(1, 9)
        model = rf"\dfrac{{{k}(t + {u})}}{{(t + {v})(t + {w})}}"
        value, raw = Fraction(k * u, v * w), (k * u, v * w)
        sub = rf"{name}(0) = \frac{{{k}(0 + {u})}}{{(0 + {v})(0 + {w})}} = \frac{{{k * u}}}{{{v * w}}}"
    problem = (
        f"{context} ${name}(t) = {model}$ for $t \\geq 0$. According to the model, what is the initial {quantity}? "
        f"{_FRACTION_HINT}"
    )
    solution = frac_from(value)
    s = Steps()
    s.step(f"The initial value is the value at $t = 0$: the vertical intercept of the graph of ${name}$.")
    s.substitute(sub if raw[1] == value.denominator else f"{sub} = {_tex(value)}")
    s.answer(solution)
    return problem, solution, s.done()


@pc.pc_rational_inequality.ap_variant("ap_even_multiplicity")
def _ap_rational_inequality_even():
    """Sign analysis of a rational function with a squared factor, which doesn't change sign."""
    a, b, c = random.sample(range(-6, 7), 3)
    shape = random.choice(["top_square", "bottom_square", "top_square_only"])
    if shape == "top_square":
        top, bot = [(a, 2), (b, 1)], [(c, 1)]
    elif shape == "bottom_square":
        top, bot = [(b, 1)], [(a, 2), (c, 1)]
    else:
        top, bot = [(a, 2)], [(b, 1), (c, 1)]
    k = random.choice([1, -1])
    rel = random.choice([">", "<"])

    def r(x):
        val = Fraction(k)
        for root, e in top:
            val *= (x - root) ** e
        for root, e in bot:
            val /= (x - root) ** e
        return val

    def tex(factors):
        return "".join(_factor(root) + ("^2" if e == 2 else "") for root, e in factors)

    expr = rf"{'-' if k < 0 else ''}\dfrac{{{tex(top)}}}{{{tex(bot)}}}"
    pts = sorted([a, b, c])
    bounds = [None, *pts, None]
    pieces, chart = [], []
    for lo, hi in zip(bounds, bounds[1:]):
        test = Fraction(hi - 1) if lo is None else (Fraction(lo + 1) if hi is None else Fraction(lo + hi, 2))
        sign = r(test) > 0
        lo_t = r"-\infty" if lo is None else str(lo)
        hi_t = r"\infty" if hi is None else str(hi)
        chart.append(rf"({lo_t}, {hi_t}): {'+' if sign else '-'}")
        if sign == (rel == ">"):
            pieces.append((lo, hi))
    forms = accept.union(pieces)
    solution = forms[0]
    problem = (
        f"Let $r(x) = {expr}$. Solve $r(x) {rel} 0$. Give your answer in interval notation, using U for union and inf for "
        "infinity."
    )
    s = Steps()
    s.step("The zeros of the numerator and denominator split the number line into intervals.", f"x = {pts[0]}, {pts[1]}, {pts[2]}")
    s.step(f"The squared factor ${_factor(a)}^2$ is positive on both sides of $x = {a}$, so $r$ does not change sign there.")
    s.step("Test a point in each interval.", r",\quad ".join(chart))
    s.step(f"Keep the intervals where $r(x) {rel} 0$; leave out $x = {pts[0]}, {pts[1]}, {pts[2]}$, where $r$ is $0$ or undefined.")
    s.answer(solution)
    return problem, solution, s.done(), forms[1:]


# --- 32. Sinusoid features ------------------------------------------------------------------------

def _pi_text(fr):
    """A multiple of pi as typeable text: ``0``, ``pi``, ``pi/2``, ``3pi/4``, ``2pi``."""
    fr = Fraction(fr)
    if fr == 0:
        return "0"
    top = "pi" if fr.numerator == 1 else f"{fr.numerator}pi"
    return top if fr.denominator == 1 else f"{top}/{fr.denominator}"


@pc.pc_sinusoid_features.ap_variant("ap_increasing_concave")
def _ap_sinusoid_increasing_concave():
    """Over one period: the quarter where f is increasing (or decreasing) and concave up (or down)."""
    unit = angle_unit(RADIANS)
    func = random.choice(["sin", "cos"])
    A, D, B = _nonzero(-5, 5), random.randint(-5, 5), random.choice([1, 2])
    want_inc, want_down = random.random() < 0.5, random.random() < 0.5
    quarter = 90 // B
    # Values at the five key points of one period starting at x = 0.
    pattern = [0, 1, 0, -1, 0] if func == "sin" else [1, 0, -1, 0, 1]
    vals = [D + A * p for p in pattern]
    marks = [k * quarter for k in range(5)]
    label = (lambda d: _pi_text(Fraction(d, 180))) if unit == RADIANS else str
    options = [f"({label(marks[k])}, {label(marks[k + 1])})" for k in range(4)]
    idx = next(k for k in range(4)
               if (vals[k + 1] > vals[k]) == want_inc and (max(vals[k], vals[k + 1]) > D) == want_down)
    forms = accept.choice(options[idx], options)
    solution = forms[0]
    arg = "x" if B == 1 else f"{B}x"
    f_tex = rf"{_coef(A, rf'\{func}({arg})')}{'' if D == 0 else (f' + {D}' if D > 0 else f' - {-D}')}"
    zero = "0" if unit == RADIANS else r"0^\circ"
    dom = rf"{zero} < x < {angle_tex(4 * quarter, unit)}"
    inc_word = "increasing" if want_inc else "decreasing"
    cc_word = "concave down" if want_down else "concave up"
    in_deg = "" if unit == RADIANS else ", with $x$ in degrees"
    problem = (
        f"Let $f(x) = {f_tex}${in_deg}. On which of the intervals below, which together make up one period ${dom}$, is the "
        f"graph of $f$ both {inc_word} and {cc_word}?"
    )
    points = r",\ ".join(f"({angle_tex(mk, unit)}, {v})" for mk, v in zip(marks, vals))
    s = Steps()
    s.step(f"Over one period the graph passes through its key points: midline $y = {D}$, maximum ${D + abs(A)}$, minimum "
           f"${D - abs(A)}$.", points)
    s.step("$f$ increases on a quarter-period that rises toward the maximum and decreases on one that falls toward the minimum.")
    s.step("A sinusoid is concave down above its midline and concave up below it.")
    s.step(f"Only one quarter-period is both {inc_word} and {'above' if want_down else 'below'} the midline.",
           solution.replace("pi", r"\pi"))
    s.answer(solution)
    return problem, solution, s.done(), forms[1:]


# Oscillation contexts for the interval-behavior items. A midline range of None: h is a displacement from rest
# (midline h = 0), so "positive/negative" are the exam's words; otherwise the midline is a stated level and the
# options say "above/below its midline". (letter, scene, what h measures, unit, sign rule, high word, low word,
# up, down, rest word, midline range, amplitude range, time unit, vibrates many times a second)
_INTERVAL_CONTEXTS = [
    ("y", "A small weight hanging from a spring is pulled down and released, and it bobs up and down.",
     "the weight's distance from its resting position", "centimeters",
     "A positive value of $y(t)$ means the weight is above its resting position; a negative value means it is below.",
     "highest", "lowest", "upward", "downward", "resting position", None, (3, 12), "seconds", False),
    ("x", "A pendulum on a clock swings left and right.", "the pendulum bob's horizontal distance from its resting position",
     "inches", "A positive value of $x(t)$ means the bob is to the right of its resting position; a negative value means "
     "it is to the left.", "farthest right", "farthest left", "to the right", "to the left", "resting position", None,
     (2, 9), "seconds", False),
    ("d", "A tuning fork is struck, and the tip of one prong vibrates back and forth.",
     "how far the tip is from its resting position", "millimeters",
     "A positive value of $d(t)$ means the tip is outward from its resting position; a negative value means it is inward.",
     "farthest outward", "farthest inward", "outward", "inward", "resting position", None, (2, 4), "seconds", True),
    ("b", "A buoy floating in a harbor rises and falls as waves pass.", "the buoy's height relative to the calm-water level",
     "inches", "A positive value of $b(t)$ means the buoy is above the calm-water level; a negative value means it is below.",
     "highest", "lowest", "upward", "downward", "calm-water level", None, (6, 20), "seconds", False),
    ("w", "The depth of the water at the end of a dock rises and falls with the tides.", "the depth of the water", "feet",
     None, "deepest", "shallowest", "rising", "falling", "average depth", (8, 20), (2, 6), "hours", False),
    ("h", "A point on the tip of a windmill blade moves in a circle as the blade turns.",
     "the height of the point above the ground", "feet", None, "highest", "lowest", "upward", "downward",
     "average height", (30, 60), (10, 25), "seconds", False),
]
_KEY_TYPE = {0: "max", 1: "mid", 2: "min", 3: "mid"}  # phase index -> the key point there
_KEY_NAME = {0: "a maximum", 1: "a midline crossing (moving down)", 2: "a minimum", 3: "a midline crossing (moving up)"}
_LABELS = ["Q", "R", "S", "U"]


@pc.pc_sinusoid_features.ap_variant("ap_interval_behavior")
def _ap_sinusoid_interval_behavior():
    """AP Q3(C): a sinusoidal context in words, key points labeled in words; the function's sign (or side of the
    midline) and direction, or its concavity and how its rate of change changes, between two consecutive labels."""
    (letter, scene, measures, units, sign_rule, high, low, up, down, rest, mid_range, amp_range, time,
     fast) = random.choice(_INTERVAL_CONTEXTS)
    amp = random.randint(*amp_range)
    D = 0 if mid_range is None else random.randint(*mid_range)
    start = random.randint(0, 3)            # phase at t = 0: 0 max, 1 midline moving down, 2 min, 3 midline moving up
    if fast:
        timing = f"The tip completes ${random.choice([128, 256, 320, 440, 512])}$ full cycles each second."
    else:
        timing = f"One full cycle takes ${random.randint(2, 12)}$ {time}."
    if D == 0:
        size = f"It moves at most ${amp}$ {units} from its {rest}."
        at_rest = f"at its {rest}"
    else:
        size = f"The value of ${letter}$ varies between ${D - amp}$ and ${D + amp}$ {units}."
        at_rest = f"at its {rest} of ${D}$ {units}"
    start_text = {0: f"is at its {high} position", 2: f"is at its {low} position",
                  1: f"is {at_rest} and moving {down}", 3: f"is {at_rest} and moving {up}"}[start]
    if letter == "w":
        start_text = {0: "is at its deepest", 2: "is at its shallowest",
                      1: f"is {at_rest} and falling", 3: f"is {at_rest} and rising"}[start]
    who = "the water" if letter == "w" else ("the point" if letter == "h" else "it")
    i = random.randint(0, 2)                # the interval between labels i and i + 1
    # The labeled points are the first four key points after t = 0 (maxima, minima, midline crossings).
    phases = [(start + k) % 4 for k in range(1, 5)]
    descs = {"max": f"${letter}$ reaches a maximum", "min": f"${letter}$ reaches a minimum",
             "mid": f"the graph of ${letter}$ crosses its midline"}
    parts = [f"{_LABELS[0]} is the first point after $t = 0$ where {descs[_KEY_TYPE[phases[0]]]}"]
    parts += [f"{_LABELS[k]} is the next point after {_LABELS[k - 1]} where {descs[_KEY_TYPE[phases[k]]]}"
              for k in range(1, 4)]
    p = phases[i]                           # the quarter-period from phase p to phase p + 1
    above = p in (3, 0)
    increasing = p in (2, 3)
    pos, neg = ("positive", "negative") if D == 0 else ("above its midline", "below its midline")
    side = pos if above else neg
    trend = "increasing" if increasing else "decreasing"
    ask_sign = random.random() < 0.5
    if ask_sign:
        options = [f"{letter} is {w} and {d}" for w in (pos, neg) for d in ("increasing", "decreasing")]
        correct = f"{letter} is {side} and {trend}"
        question = f"which of the following is true about ${letter}$?"
    else:
        options = [f"concave {c}, and the rate of change of {letter} is {r}" for c in ("up", "down")
                   for r in ("increasing", "decreasing")]
        correct = (f"concave {'down' if above else 'up'}, and the rate of change of {letter} is "
                   f"{'decreasing' if above else 'increasing'}")
        question = (f"which of the following describes the concavity of the graph of ${letter}$ and how the rate of "
                    f"change of ${letter}$ is changing?")
    forms = accept.choice(correct, options)
    sign_sentence = f" {sign_rule}" if sign_rule else ""
    problem = (
        f"{scene} The sinusoidal function ${letter}$ gives {measures}, in {units}, at time $t$ {time}.{sign_sentence} "
        f"At time $t = 0$, {who} {start_text}. {size} {timing} On the graph of ${letter}$, "
        + "; ".join(parts) + f". On the interval between the $t$-coordinates of {_LABELS[i]} and {_LABELS[i + 1]}, "
        + question
    )
    middle = f"${letter} = {D}$"
    s = Steps()
    s.step(f"At $t = 0$ the graph is at {_KEY_NAME[start]}. After that, a sinusoid meets its key points in the "
           "repeating order: maximum, midline (moving down), minimum, midline (moving up).")
    s.step(f"So {_LABELS[i]} is {_KEY_NAME[p]} and {_LABELS[i + 1]} is {_KEY_NAME[(p + 1) % 4]}.")
    if ask_sign:
        s.step(f"Between them the graph is {'above' if above else 'below'} its midline {middle} and moving "
               f"{'up' if increasing else 'down'}.", rf"{letter}\ \text{{is {side} and {trend}}}")
    else:
        s.step(f"A sinusoid is concave {'down' if above else 'up'} where it is {'above' if above else 'below'} its "
               f"midline {middle}, so there its rate of change is {'decreasing' if above else 'increasing'}.")
    s.answer(correct)
    return problem, correct, s.done(), forms[1:]


# --- 33-34. Sum, difference and half-angle values -------------------------------------------------

@pc.pc_sum_difference_values.ap_variant("ap_quadrant_difference")
def _ap_difference_quadrants():
    """cos or sin of alpha - beta, given cos alpha and sin beta with their quadrants."""
    unit = angle_unit(RADIANS)
    ask = random.choice(["cos", "sin"])
    for _ in range(100):
        qa, qb = random.choice([(2, 4), (2, 3), (3, 4), (4, 2), (3, 2), (2, 1), (1, 4)])
        sin_a, cos_a = _angle_in(qa)
        sin_b, cos_b = _angle_in(qb)
        value = cos_a * cos_b + sin_a * sin_b if ask == "cos" else sin_a * cos_b - cos_a * sin_b
        if abs(value) not in (0, 1):
            break
    problem = (
        f"If $\\cos\\alpha = {_tex(cos_a)}$ with ${_quadrant_range(qa, unit, r'\alpha')}$ and $\\sin\\beta = {_tex(sin_b)}$ "
        f"with ${_quadrant_range(qb, unit, r'\beta')}$, what is the exact value of $\\{ask}(\\alpha - \\beta)$? {_FRACTION_HINT}"
    )
    solution = frac_from(value)
    s = Steps()
    _pythag_step(s, "cos", cos_a, sin_a, qa, r"\alpha")
    _pythag_step(s, "sin", sin_b, cos_b, qb, r"\beta")
    if ask == "cos":
        s.formula("The cosine difference identity", r"\cos(\alpha - \beta) = \cos\alpha\cos\beta + \sin\alpha\sin\beta")
        s.substitute(rf"= {_ptex(cos_a)}{_ptex(cos_b)} + {_ptex(sin_a)}{_ptex(sin_b)} = {_tex(value)}")
    else:
        s.formula("The sine difference identity", r"\sin(\alpha - \beta) = \sin\alpha\cos\beta - \cos\alpha\sin\beta")
        s.substitute(rf"= {_ptex(sin_a)}{_ptex(cos_b)} - {_ptex(cos_a)}{_ptex(sin_b)} = {_tex(value)}")
    s.answer(solution)
    return problem, solution, s.done()


@pc.pc_half_angle_values.ap_variant("ap_half_angle_sign")
def _ap_half_angle_sign():
    """sin or cos of theta/2 when theta is past Quadrant I: the half-angle's quadrant sets the sign."""
    unit = angle_unit(RADIANS)
    q = random.choice([2, 3, 4])
    a, b, c = random.choice(_TRIPLES)
    small, big = min(a, b), max(a, b)
    # |sin(theta/2)| and |cos(theta/2)|; cos(theta) = cos^2(theta/2) - sin^2(theta/2).
    hs, hc = (big, small) if q in (2, 3) else (small, big)
    cos_t = Fraction(hc * hc - hs * hs, c * c)
    ask = random.choice(["sin", "cos"])
    sign = 1 if ask == "sin" or q == 2 else -1
    value = Fraction(sign * (hs if ask == "sin" else hc), c)
    problem = (
        f"The angle $\\theta$ satisfies ${_quadrant_range(q, unit, r'\theta')}$ and $\\cos\\theta = {_tex(cos_t)}$. What is the "
        f"exact value of $\\{ask}\\frac{{\\theta}}{{2}}$? {_FRACTION_HINT}"
    )
    solution = frac_from(value)
    half_lo, half_hi = angle_tex(45 * (q - 1), unit), angle_tex(45 * q, unit)
    half_q = 1 if q == 2 else 2
    s = Steps()
    s.step(f"Halve the bounds: $\\frac{{\\theta}}{{2}}$ is between ${half_lo}$ and ${half_hi}$, in Quadrant {_QNAME[half_q]}, "
           f"where $\\{ask}$ is {'positive' if sign > 0 else 'negative'}.")
    if ask == "sin":
        s.formula("The half-angle identity", r"\sin\frac{\theta}{2} = \pm\sqrt{\frac{1 - \cos\theta}{2}}")
        inner = (1 - cos_t) / 2
        s.substitute(rf"\sin\frac{{\theta}}{{2}} = {'' if sign > 0 else '-'}\sqrt{{\frac{{1 - {_ptex(cos_t)}}}{{2}}}} = "
                     rf"{'' if sign > 0 else '-'}\sqrt{{{_tex(inner)}}} = {_tex(value)}")
    else:
        s.formula("The half-angle identity", r"\cos\frac{\theta}{2} = \pm\sqrt{\frac{1 + \cos\theta}{2}}")
        inner = (1 + cos_t) / 2
        s.substitute(rf"\cos\frac{{\theta}}{{2}} = {'' if sign > 0 else '-'}\sqrt{{\frac{{1 + {_ptex(cos_t)}}}{{2}}}} = "
                     rf"{'' if sign > 0 else '-'}\sqrt{{{_tex(inner)}}} = {_tex(value)}")
    s.answer(solution)
    return problem, solution, s.done()


# --- 35. Binomial theorem -------------------------------------------------------------------------

@pc.pc_binomial_term.ap_variant("ap_three_term_estimate")
def _ap_binomial_estimate():
    """Approximate (1 + h)^n by the first three terms of its binomial expansion (growth or decay)."""
    for _ in range(200):
        n = random.randint(4, 10)
        h = Fraction(random.randint(1, 5) * random.choice([1, -1]), 100)
        approx = 1 + n * h + comb(n, 2) * h * h
        if _show(approx) != _show((1 + h) ** n):
            break
    else:
        n, h = 8, Fraction(5, 100)
        approx = 1 + n * h + comb(n, 2) * h * h
    pct = abs(h) * 100
    if h > 0:
        context = (f"A savings account earns ${pct}\\%$ interest per year, so after ${n}$ years each dollar has grown to "
                   f"$(1 + {_dec(h)})^{{{n}}}$ dollars.")
    else:
        context = (f"A machine loses ${pct}\\%$ of its value each year, so after ${n}$ years it is worth $(1 - {_dec(-h)})^{{{n}}}$ "
                   "times its original value.")
    base = f"1 + {_dec(h)}" if h > 0 else f"1 - {_dec(-h)}"
    problem = (
        f"{context} Use the first three terms of the binomial expansion of $({base})^{{{n}}}$ to approximate this number. "
        f"{_ROUND}"
    )
    solution = num(approx)
    s = Steps()
    s.formula("The start of the binomial expansion", rf"(1 + h)^n = 1 + nh + \binom{{n}}{{2}}h^2 + \cdots")
    s.substitute(rf"1 + {n}({_dec(h)}) + \binom{{{n}}}{{2}}({_dec(h)})^2")
    s.step("Evaluate each term exactly.", rf"1 + {paren(_dec(n * h))} + {comb(n, 2)}({_dec(h * h)}) = 1 + {paren(_dec(n * h))} + "
           rf"{_dec(comb(n, 2) * h * h)} = {_dec(approx)}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


# --- 36. De Moivre ---------------------------------------------------------------------------------

@pc.pc_de_moivre.ap_variant("ap_power_part")
def _ap_de_moivre_part():
    """The real or imaginary part of z^n for z = r(cos t + i sin t) with a non-special angle, calculator active."""
    unit = angle_unit(RADIANS)
    r = Fraction(random.randint(11, 19), 10)
    rad, T = pc._triangle_angle(10, 80, unit)
    n = random.randint(3, 6)
    part = random.choice(["real", "imaginary"])
    if unit == RADIANS:
        hundredths = round(rad * 100)
        angle_n = num(Fraction(hundredths * n, 100))
        phi = hundredths * n / 100
    else:
        d = round(math.degrees(rad))
        angle_n = f"{d * n}^\\circ"
        phi = math.radians(d * n)
    rn = r ** n
    value = float(rn) * (math.cos(phi) if part == "real" else math.sin(phi))
    fn = "cos" if part == "real" else "sin"
    problem = (
        f"Let $z = {_dec(r)}\\left(\\cos {T} + i\\sin {T}\\right)$, with the angle measured in {unit_word(unit)}. What is "
        f"the {part} part of $z^{{{n}}}$? {_ROUND}"
    )
    solution = num(value)
    s = Steps()
    s.formula("De Moivre's theorem", r"\left[r(\cos\theta + i\sin\theta)\right]^n = r^n(\cos n\theta + i\sin n\theta)")
    s.substitute(rf"z^{{{n}}} = {_dec(r)}^{{{n}}}\left(\cos {angle_n} + i\sin {angle_n}\right) = {_dec(rn)}\left(\cos {angle_n} + i\sin {angle_n}\right)")
    s.step(f"The {part} part is ${_dec(rn)}\\{fn} {angle_n}$ (calculator in {pc._calculator_mode(unit)}).",
           rf"{_dec(rn)}\{fn} {angle_n} \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


# --- 37. Trig identities ---------------------------------------------------------------------------

# (expression, the single function it simplifies to, the identity used, the simplification)
_IDENTITY_TEMPLATES = [
    (r"\frac{1 - \cos^2 x}{\sin x \cos x}", "tan", r"1 - \cos^2 x = \sin^2 x",
     r"\frac{\sin^2 x}{\sin x\cos x} = \frac{\sin x}{\cos x} = \tan x"),
    (r"\frac{1 - \sin^2 x}{\sin x \cos x}", "cot", r"1 - \sin^2 x = \cos^2 x",
     r"\frac{\cos^2 x}{\sin x\cos x} = \frac{\cos x}{\sin x} = \cot x"),
    (r"\frac{\sec^2 x - 1}{\tan x}", "tan", r"\sec^2 x - 1 = \tan^2 x", r"\frac{\tan^2 x}{\tan x} = \tan x"),
    (r"\frac{\csc^2 x - 1}{\cot x}", "cot", r"\csc^2 x - 1 = \cot^2 x", r"\frac{\cot^2 x}{\cot x} = \cot x"),
    (r"(1 + \tan^2 x)\cos x", "sec", r"1 + \tan^2 x = \sec^2 x", r"\frac{1}{\cos^2 x}\cdot\cos x = \frac{1}{\cos x} = \sec x"),
    (r"\frac{\sin x}{1 - \cos^2 x}", "csc", r"1 - \cos^2 x = \sin^2 x", r"\frac{\sin x}{\sin^2 x} = \frac{1}{\sin x} = \csc x"),
    (r"\frac{1 - \sin^2 x}{\cos x}", "cos", r"1 - \sin^2 x = \cos^2 x", r"\frac{\cos^2 x}{\cos x} = \cos x"),
]


@pc.pc_simplify_trig_identity.ap_variant("ap_simplify_then_evaluate")
def _ap_identity_evaluate():
    """Rewrite an expression as one trig function, then evaluate it from one known value and the quadrant."""
    unit = angle_unit(RADIANS)
    expr, result, identity, simplified = random.choice(_IDENTITY_TEMPLATES)
    q = random.choice([1, 2, 3, 4])
    sin_x, cos_x = _angle_in(q)
    given = "cos" if result in ("csc",) else ("sin" if result in ("cos", "sec") else random.choice(["sin", "cos"]))
    given_val = sin_x if given == "sin" else cos_x
    other_val = cos_x if given == "sin" else sin_x
    value = {"tan": sin_x / cos_x, "cot": cos_x / sin_x, "sec": 1 / cos_x, "csc": 1 / sin_x, "cos": cos_x}[result]
    problem = (
        f"Let $f(x) = {expr}$. Rewrite $f(x)$ as a single trigonometric function, then find the exact value of $f(x)$ when "
        f"$\\{given} x = {_tex(given_val)}$ and ${_quadrant_range(q, unit, 'x')}$. {_FRACTION_HINT}"
    )
    solution = frac_from(value)
    ratio = {"tan": r"\frac{\sin x}{\cos x}", "cot": r"\frac{\cos x}{\sin x}", "sec": r"\frac{1}{\cos x}",
             "csc": r"\frac{1}{\sin x}", "cos": r"\cos x"}[result]
    vals = {"sin": _tex(sin_x), "cos": _tex(cos_x)}
    plugged = ratio.replace(r"\sin x", vals["sin"]).replace(r"\cos x", vals["cos"])
    s = Steps()
    s.formula("A Pythagorean identity", identity)
    s.step("Substitute it and simplify.", rf"f(x) = {simplified}")
    _pythag_step(s, given, given_val, other_val, q, " x")
    evaluated = rf"\{result} x = {plugged}" if result == "cos" else rf"\{result} x = {ratio} = {plugged} = {_tex(value)}"
    s.substitute(evaluated, text="Evaluate.")
    s.answer(solution)
    return problem, solution, s.done()


_REASON_RECIP = r"Use $\frac{1}{\cot x} = \tan x$."
_REASON_CANCEL = r"Cancel one factor of $\tan x$."
_REASON_QUOTIENT = r"Use $\frac{\sin x}{\cos x} = \tan x$."
_REASON_COT = r"Use $\cot x = \frac{1}{\tan x}$ so that only $\tan x$ appears."
_REASON_TAN_SQ = r"Cancel $\tan x$ from $\tan^2 x$, leaving $\tan x$ in the denominator."

# (expression with the coefficient {c}, sign and power of tan x it reduces to, identity used, the simplification,
#  the reason for the last rewriting)
_TAN_TERM_TEMPLATES = [
    (r"\frac{{{c}}}{{\tan x\,(\csc^2 x - 1)}}", 1, 1, r"\csc^2 x - 1 = \cot^2 x",
     r"\frac{{{c}}}{{\tan x\cot^2 x}} = \frac{{{c}}}{{\cot x}}", _REASON_RECIP),
    (r"\frac{{{c}}}{{\tan x\,(1 - \csc^2 x)}}", -1, 1, r"1 - \csc^2 x = -\cot^2 x",
     r"\frac{{{c}}}{{-\tan x\cot^2 x}} = -\frac{{{c}}}{{\cot x}}", _REASON_RECIP),
    (r"{c}\tan x\,(\csc^2 x - 1)", 1, -1, r"\csc^2 x - 1 = \cot^2 x", r"{c}\tan x\cot^2 x = {c}\cot x", _REASON_COT),
    (r"{c}(\sec^2 x - 1)\cot x", 1, 1, r"\sec^2 x - 1 = \tan^2 x", r"{c}\tan^2 x\cot x = \frac{{{c}\tan^2 x}}{{\tan x}}",
     _REASON_CANCEL),
    (r"\frac{{{c}(1 - \sec^2 x)}}{{\tan x}}", -1, 1, r"1 - \sec^2 x = -\tan^2 x", r"\frac{{-{c}\tan^2 x}}{{\tan x}}",
     _REASON_CANCEL),
    (r"\frac{{{c}\sin x\cos x}}{{1 - \sin^2 x}}", 1, 1, r"1 - \sin^2 x = \cos^2 x",
     r"\frac{{{c}\sin x\cos x}}{{\cos^2 x}} = \frac{{{c}\sin x}}{{\cos x}}", _REASON_QUOTIENT),
    (r"\frac{{{c}(1 - \sin^2 x)}}{{\sin x\cos x}}", 1, -1, r"1 - \sin^2 x = \cos^2 x",
     r"\frac{{{c}\cos^2 x}}{{\sin x\cos x}} = \frac{{{c}\cos x}}{{\sin x}} = {c}\cot x", _REASON_COT),
    (r"\frac{{{c}\sin x\cos x}}{{\cos^2 x - 1}}", -1, -1, r"\cos^2 x - 1 = -\sin^2 x",
     r"\frac{{{c}\sin x\cos x}}{{-\sin^2 x}} = -\frac{{{c}\cos x}}{{\sin x}} = -{c}\cot x", _REASON_COT),
    (r"\frac{{{c}}}{{\cot x\,(\sec^2 x - 1)}}", 1, -1, r"\sec^2 x - 1 = \tan^2 x",
     r"\frac{{{c}}}{{\cot x\tan^2 x}} = \frac{{{c}}}{{\frac{{1}}{{\tan x}}\tan^2 x}}", _REASON_TAN_SQ),
    (r"\frac{{{c}\tan x}}{{1 - \sec^2 x}}", -1, -1, r"1 - \sec^2 x = -\tan^2 x",
     r"\frac{{{c}\tan x}}{{-\tan^2 x}}", _REASON_CANCEL),
]


def _tan_term(c, sign, power):
    """``6 tan x``, ``-6 tan x``, ``6/tan x`` or ``-6/tan x`` (dropdown text)."""
    return f"{'-' if sign < 0 else ''}{c}{' tan x' if power > 0 else '/tan x'}"


@pc.pc_simplify_trig_identity.ap_variant("ap_single_term_tan")
def _ap_identity_single_tan():
    """AP Q4(B)(ii): rewrite an expression with Pythagorean identities as a single term involving tan x (dropdown).

    The options are the answer with its sign and its reciprocal confused, the two errors the identities invite
    (``1 - csc^2 x`` is ``-cot^2 x``; ``cot x`` is ``1/tan x``)."""
    expr, sign, power, identity, simplified, finish = random.choice(_TAN_TERM_TEMPLATES)
    c = random.randint(2, 9)
    options = [_tan_term(c, sg, pw) for pw in (1, -1) for sg in (1, -1)]
    correct = _tan_term(c, sign, power)
    forms = accept.choice(correct, options)
    letter = random.choice(["f", "g", "h"])
    problem = (
        f"Let ${letter}(x) = {expr.format(c=c)}$ for all $x$ in the domain of ${letter}$. Which of the following is "
        f"${letter}(x)$ rewritten as a single term involving " + r"$\tan x$" + ", with no other trigonometric functions?"
    )
    neg = "-" if sign < 0 else ""
    result = rf"{neg}{c}\tan x" if power > 0 else rf"{neg}\frac{{{c}}}{{\tan x}}"
    s = Steps()
    s.formula("A Pythagorean identity", identity)
    s.step("Substitute it and simplify.", rf"{letter}(x) = {simplified.format(c=c)}")
    s.step(finish, rf"{letter}(x) = {result}")
    s.answer(correct)
    return problem, correct, s.done(), forms[1:]


# --- 38. Recursive sequences -----------------------------------------------------------------------

@pc.pc_recursive_sequence_term.ap_variant("ap_table_explicit")
def _ap_recursive_table():
    """A recursive rule with an unknown constant, terms from a table: find a far term with the explicit rule."""
    if random.random() < 0.6:
        k, a1, N = _nonzero(-9, 9), random.randint(-20, 20), random.randint(15, 40)
        terms = [a1 + (n - 1) * k for n in range(2, 6)]
        rule = r"a_{n+1} = a_n + k"
        answer = a1 + (N - 1) * k
        s = Steps()
        s.step("Subtract consecutive terms to find $k$.", rf"k = a_3 - a_2 = {terms[1]} - {paren(terms[0])} = {k}")
        s.step("Step back to $a_1$.", rf"a_1 = a_2 - k = {terms[0]} - {paren(k)} = {a1}")
        s.formula("The explicit rule of this arithmetic sequence", rf"a_n = a_1 + (n - 1)k = {a1} + (n - 1)({k})")
        s.substitute(rf"a_{{{N}}} = {a1} + ({N - 1})({k}) = {answer}")
    else:
        k = random.choice([2, 3, -2])
        a1 = _nonzero(-5, 5)
        N = random.randint(8, 11) if abs(k) == 2 else random.randint(7, 9)
        terms = [a1 * k ** (n - 1) for n in range(2, 6)]
        rule = r"a_{n+1} = k \cdot a_n"
        answer = a1 * k ** (N - 1)
        s = Steps()
        s.step("Divide consecutive terms to find $k$.", rf"k = \frac{{a_3}}{{a_2}} = \frac{{{terms[1]}}}{{{terms[0]}}} = {k}")
        s.step("Step back to $a_1$.", rf"a_1 = \frac{{a_2}}{{k}} = \frac{{{terms[0]}}}{{{k}}} = {a1}")
        s.formula("The explicit rule of this geometric sequence", rf"a_n = a_1 k^{{n-1}} = {a1}\cdot({k})^{{n-1}}")
        s.substitute(rf"a_{{{N}}} = {a1}\cdot({k})^{{{N - 1}}} = {answer}")
    problem = (
        f"A sequence is defined recursively by ${rule}$ for $n \\geq 1$, where $k$ is a constant. Selected terms are shown in "
        f"the table. What is $a_{{{N}}}$? ${_table('n', [2, 3, 4, 5], 'a_n', terms)}$"
    )
    solution = f"{answer}"
    s.answer(solution)
    return problem, solution, s.done()


# --- 39. Partial fractions -------------------------------------------------------------------------

@pc.pc_partial_fractions.ap_variant("ap_repeated_factor")
def _ap_partial_repeated():
    """A repeated linear factor (BC integration setup): find A, B or C."""
    a = _nonzero(-5, 5)
    if random.random() < 0.4:
        A, B = _nonzero(-6, 6), _nonzero(-9, 9)
        N = [A, B - A * a]
        den = f"{_factor(a)}^2"
        decomp = rf"\frac{{A}}{{{_factor(a)}}} + \frac{{B}}{{{_factor(a)}^2}}"
        ask = random.choice(["A", "B"])
        answer = A if ask == "A" else B
        s = Steps()
        s.step("Multiply both sides by the denominator.", rf"{_poly(N)} = A{_factor(a)} + B")
        s.step(f"Substitute $x = {a}$ to remove the $A$ term.", rf"B = {_poly(N).replace('x', f'({a})')} = {B}")
        s.step("Compare the coefficients of $x$.", f"A = {A}")
    else:
        b = random.choice([v for v in range(-5, 6) if v not in (a, 0)])
        A, B, C = _nonzero(-5, 5), _nonzero(-5, 5), _nonzero(-5, 5)
        N = _add(_add(_mul([A], _mul([1, -a], [1, -b])), _mul([B], [1, -b])), _mul([C], _mul([1, -a], [1, -a])))
        while len(N) > 1 and N[0] == 0:
            N = N[1:]
        den = f"{_factor(a)}^2{_factor(b)}"
        decomp = rf"\frac{{A}}{{{_factor(a)}}} + \frac{{B}}{{{_factor(a)}^2}} + \frac{{C}}{{{_factor(b)}}}"
        ask = random.choice(["A", "B", "C"])
        answer = {"A": A, "B": B, "C": C}[ask]
        s = Steps()
        s.step("Multiply both sides by the denominator.",
               rf"{_poly(N)} = A{_factor(a)}{_factor(b)} + B{_factor(b)} + C{_factor(a)}^2")
        s.step(f"Substitute $x = {a}$ and $x = {b}$: each removes all but one term.",
               rf"B({a} - {paren(b)}) = {B * (a - b)} \Rightarrow B = {B}, \quad C({b} - {paren(a)})^2 = {C * (b - a) ** 2} "
               rf"\Rightarrow C = {C}")
        s.step("Compare the coefficients of $x^2$.", rf"A + C = {A + C} \Rightarrow A = {A}")
    problem = (
        f"To integrate $\\dfrac{{{_poly(N)}}}{{{den}}}$, a student first writes it as ${decomp}$, where $A$, $B$, and $C$ "
        f"are constants. What is ${ask}$?" if "C" in decomp else
        f"To integrate $\\dfrac{{{_poly(N)}}}{{{den}}}$, a student first writes it as ${decomp}$, where $A$ and $B$ are "
        f"constants. What is ${ask}$?"
    )
    solution = f"{answer}"
    s.answer(solution)
    return problem, solution, s.done()


# --- 40. Polar and rectangular equations ----------------------------------------------------------

@pc.pc_polar_rectangular_equation.ap_variant("ap_line_from_polar")
def _ap_polar_line():
    """r = c / (a cos(theta) + b sin(theta)) is the line ax + by = c."""
    a, b, c = _nonzero(-6, 6), _nonzero(-6, 6), _nonzero(-12, 12)
    den = f"{_coef(a, r'\cos\theta')} {'+' if b > 0 else '-'} {_coef(abs(b), r'\sin\theta')}"
    problem = (
        f"The polar equation $r = \\dfrac{{{c}}}{{{den}}}$ is the graph of a line. Write the equation of the line in "
        "rectangular coordinates, in the form y = mx+b."
    )
    m, k = Fraction(-a, b), Fraction(c, b)
    forms = accept.linear(m, k)
    solution = forms[0]
    xy = f"{_coef(a, 'x')} {'+' if b > 0 else '-'} {_coef(abs(b), 'y')}"
    s = Steps()
    s.step("Multiply both sides by the denominator.",
           rf"{_coef(a, r'r\cos\theta')} {'+' if b > 0 else '-'} {_coef(abs(b), r'r\sin\theta')} = {c}")
    s.step("Replace $r\\cos\\theta$ with $x$ and $r\\sin\\theta$ with $y$.", f"{xy} = {c}")
    s.step("Solve for $y$.", rf"y = {_tex(m) if m not in (1, -1) else ('' if m == 1 else '-')}x {'+' if k >= 0 else '-'} {_tex(abs(k))}")
    s.answer(solution)
    return problem, solution, s.done(), forms[1:]
