"""Solveki-local generators for AP Calculus BC Units 9-10.

Parametric equations, vector-valued motion, polar calculus (Unit 9) and
infinite series (Unit 10): geometric series, convergence tests, power-series
radius and interval of convergence, and error bounds. Same conventions as
``calculus``: each generator returns ``(problem, solution, steps, accepted)``
with a typeable solution and exact intermediates, rounding only at the end.
"""
import math
import random
from fractions import Fraction

from . import _accept as accept
from ._format import frac_from, num
from ._registry import register
from ._steps import Steps, paren
from ._variants import with_variants
from .calculus import (
    _FRACTION_HINT, _ROUNDED, _at, _coef, _divide, _ftex, _join, _poly_deriv,
    _poly_eval, _poly_tex,
)

_ROUND = "Round your answer to the nearest thousandth."
_ROUND_IF = "If your answer is not an integer, round it to the nearest thousandth."
_PAIR_HINT = "Give your answer as an ordered pair (x, y), using integers or fractions in the form a/b."
_VECTOR_HINT = "Give your answer as a vector (a, b), using integers or fractions in the form a/b."
_INTERVAL_HINT = "Give your answer as an inequality, such as -1 <= x < 5, or in interval notation."

_CONVERGES = accept.words("converges", "convergent", "converge", "it converges", "the series converges")
_DIVERGES = accept.words("diverges", "divergent", "diverge", "it diverges", "the series diverges")
_ABSOLUTELY = accept.words("absolutely", "absolute", "absolutely convergent", "converges absolutely",
                           "absolutely converges", "absolute convergence")
_CONDITIONALLY = accept.words("conditionally", "conditional", "conditionally convergent",
                              "converges conditionally", "conditionally converges", "conditional convergence")
# Dropdown options: converges/diverges, and the three-way absolute/conditional/divergent verdict.
_CONVERGENCE_OPTIONS = ("converges", "diverges")
_ABS_COND_OPTIONS = ("absolutely convergent", "conditionally convergent", "divergent")


def _nz(lo, hi):
    return random.choice([i for i in range(lo, hi + 1) if i != 0])


def _rand_poly(degree, lo=-5, hi=5):
    """A random polynomial dict of exactly `degree`."""
    poly = {e: random.randint(lo, hi) for e in range(degree)}
    poly[degree] = _nz(lo, hi)
    return poly


def _tp(poly):
    """A polynomial in t, as LaTeX."""
    return _poly_tex(poly, "t")


def _anti(poly):
    return {e + 1: Fraction(c, e + 1) for e, c in poly.items() if c != 0}


def _vector_forms(a, b, names=None):
    """An ordered pair / vector ``(a, b)``, also typed with angle brackets ``<a, b>``."""
    forms = accept.pair(a, b, names=names)
    at, bt = frac_from(a), frac_from(b)
    return accept.words(*forms, f"<{at}, {bt}>", f"⟨{at}, {bt}⟩")


def _pi_forms(k):
    """``k`` times pi (k a positive Fraction) typed exactly: ``9pi/4``, ``(9/4)pi``, ``9π/4``."""
    p, q = k.numerator, k.denominator
    forms = []
    for pi in ("pi", "π"):
        if q == 1:
            forms += [pi] if p == 1 else [f"{p}{pi}", f"{p}*{pi}", f"{pi}*{p}"]
        elif p == 1:
            forms += [f"{pi}/{q}", f"(1/{q}){pi}"]
        else:
            forms += [f"{p}{pi}/{q}", f"{p}*{pi}/{q}", f"({p}/{q}){pi}", f"({p}{pi})/{q}"]
    return forms


def _pi_tex(k):
    """``k`` times pi in LaTeX: ``\\frac{9\\pi}{4}``."""
    k = Fraction(k)
    if k == 0:
        return "0"
    sign = "-" if k < 0 else ""
    p, q = abs(k.numerator), k.denominator
    top = r"\pi" if p == 1 else rf"{p}\pi"
    return sign + (top if q == 1 else rf"\frac{{{top}}}{{{q}}}")


def _shift(c, var="x"):
    """``(x - c)`` in LaTeX, just ``x`` when c is 0."""
    if c == 0:
        return var
    return f"({var} {'-' if c > 0 else '+'} {abs(c)})"


def _ratio_abs(c, k):
    """``|x - c| / k`` in LaTeX (no fraction when k is 1)."""
    return _abs_shift(c) if k == 1 else rf"\frac{{{_abs_shift(c)}}}{{{k}}}"


def _abs_shift(c, var="x"):
    if c == 0:
        return f"|{var}|"
    return f"|{var} {'-' if c > 0 else '+'} {abs(c)}|"


# ------------------------------------------------------------------------------------------
# 1. Derivatives of parametric equations (AP 9.1-9.3)
# ------------------------------------------------------------------------------------------

@register
@with_variants
def calc_parametric_derivative(min_t=-3, max_t=3):
    r"""Derivatives of Parametric Equations

    The slope $dy/dx = (dy/dt)/(dx/dt)$ of a polynomial parametric curve at a
    given $t$. Variants: the second derivative, arc length of a curve whose
    speed simplifies, and the point where the tangent is horizontal/vertical.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | A curve is defined by $x(t) = t^{2} + 1$ and $y(t) = t^{3} - 2t$. Find $\frac{dy}{dx}$ at $t = 2$. | $5/2$ |
    """
    while True:
        x, y = _rand_poly(random.randint(2, 3)), _rand_poly(random.randint(2, 3))
        t0 = random.randint(min_t, max_t)
        dx, dy = _poly_deriv(x), _poly_deriv(y)
        xv, yv = _poly_eval(dx, t0), _poly_eval(dy, t0)
        if xv != 0 and yv != 0 and Fraction(yv, xv).denominator <= 60:
            break
    value = Fraction(yv, xv)
    problem = (
        f"A curve is defined by the parametric equations $x(t) = {_tp(x)}$ and $y(t) = {_tp(y)}$. "
        f"Find $\\frac{{dy}}{{dx}}$ at $t = {t0}$. {_FRACTION_HINT}"
    )
    solution = frac_from(value)
    s = Steps()
    s.formula("For a parametric curve, the slope", r"\frac{dy}{dx} = \frac{dy/dt}{dx/dt}")
    s.step("Differentiate each coordinate with respect to $t$.",
           rf"\frac{{dx}}{{dt}} = {_tp(dx)}, \quad \frac{{dy}}{{dt}} = {_tp(dy)}")
    s.step(f"Evaluate both at $t = {t0}$.",
           rf"\frac{{dx}}{{dt}} = {_at(dx, t0)}, \quad \frac{{dy}}{{dt}} = {_at(dy, t0)}")
    s.step("Divide.", rf"\frac{{dy}}{{dx}} = {_divide(yv, xv)}")
    s.answer(solution)
    return problem, solution, s.done(), accept.value(value)[1:]


@calc_parametric_derivative.variant("second_derivative")
def _parametric_second(min_t=-3, max_t=3):
    """d^2y/dx^2 = (d/dt of dy/dx) / (dx/dt)."""
    while True:
        x, y = _rand_poly(random.randint(1, 2), -4, 4), _rand_poly(random.randint(2, 3), -4, 4)
        t0 = random.randint(min_t, max_t)
        dx, dy = _poly_deriv(x), _poly_deriv(y)
        ddx, ddy = _poly_deriv(dx), _poly_deriv(dy)
        x1, y1 = _poly_eval(dx, t0), _poly_eval(dy, t0)
        x2, y2 = _poly_eval(ddx, t0), _poly_eval(ddy, t0)
        if x1 != 0 and abs(x1) <= 6:
            break
    top = y2 * x1 - y1 * x2
    value = Fraction(top, x1 ** 3)
    problem = (
        f"A curve is defined by the parametric equations $x(t) = {_tp(x)}$ and $y(t) = {_tp(y)}$. "
        f"Find $\\frac{{d^2y}}{{dx^2}}$ at $t = {t0}$. {_FRACTION_HINT}"
    )
    solution = frac_from(value)
    s = Steps()
    s.formula(
        "The second derivative of a parametric curve divides the $t$-derivative of $\\frac{dy}{dx}$ by "
        "$\\frac{dx}{dt}$; with the quotient rule it",
        r"\frac{d^2y}{dx^2} = \frac{\frac{d}{dt}\left(\frac{dy}{dx}\right)}{dx/dt} "
        r"= \frac{y''(t)\,x'(t) - y'(t)\,x''(t)}{\left(x'(t)\right)^3}",
    )
    s.step("Differentiate each coordinate twice.",
           rf"x'(t) = {_tp(dx)}, \; x''(t) = {_tp(ddx) if ddx else '0'}, \; "
           rf"y'(t) = {_tp(dy)}, \; y''(t) = {_tp(ddy)}")
    s.step(f"Evaluate at $t = {t0}$.",
           rf"x' = {x1}, \; x'' = {x2}, \; y' = {y1}, \; y'' = {y2}")
    s.step("Substitute and simplify.",
           rf"\frac{{d^2y}}{{dx^2}} = \frac{{({y2})({x1}) - ({y1})({x2})}}{{({x1})^3}} = {_divide(top, x1 ** 3)}")
    s.answer(solution)
    return problem, solution, s.done(), accept.value(value)[1:]


_TRIPLES = [(3, 4, 5), (4, 3, 5), (5, 12, 13), (12, 5, 13), (6, 8, 10), (8, 6, 10)]


@calc_parametric_derivative.variant("arc_length")
def _parametric_arc_length():
    """Arc length where the speed is a perfect square: a line, or x' = a(t^2 - m^2), y' = 2amt."""
    s = Steps()
    s.formula("The arc length of a parametric curve from $t = t_1$ to $t = t_2$",
              r"L = \int_{t_1}^{t_2} \sqrt{\left(\frac{dx}{dt}\right)^2 + \left(\frac{dy}{dt}\right)^2}\,dt")
    if random.random() < 0.3:
        p, q, h = random.choice(_TRIPLES)
        p, q = p * random.choice([1, -1]), q * random.choice([1, -1])
        x, y = {1: p, 0: random.randint(-5, 5)}, {1: q, 0: random.randint(-5, 5)}
        t1 = random.randint(0, 2)
        t2 = t1 + random.randint(1, 3)
        length = Fraction(h * (t2 - t1))
        s.step("Differentiate each coordinate.", rf"\frac{{dx}}{{dt}} = {p}, \quad \frac{{dy}}{{dt}} = {q}")
        s.step("The speed is constant.", rf"\sqrt{{({p})^2 + ({q})^2}} = \sqrt{{{h * h}}} = {h}")
        s.step("Integrate the constant speed.",
               rf"L = \int_{{{t1}}}^{{{t2}}} {h}\,dt = {h}({t2} - {t1}) = {_ftex(length)}")
    else:
        a, m = random.choice([1, 3]), random.randint(1, 3)
        sx, sy = random.choice([1, -1]), random.choice([1, -1])
        # x' = sx*a(t^2 - m^2), y' = sy*2amt, so the speed is a(t^2 + m^2).
        x = {3: Fraction(sx * a, 3), 1: -sx * a * m * m}
        y = {2: sy * a * m}
        c = random.randint(-4, 4)
        if c:
            (x if random.random() < 0.5 else y)[0] = c
        if random.random() < 0.5:
            x, y = y, x
        t1 = random.randint(0, 1)
        t2 = t1 + random.randint(1, 2)
        dx, dy = _poly_deriv(x), _poly_deriv(y)
        speed = {2: a, 0: a * m * m}
        F = _anti(speed)
        length = _poly_eval(F, Fraction(t2)) - _poly_eval(F, Fraction(t1))
        s.step("Differentiate each coordinate.", rf"\frac{{dx}}{{dt}} = {_tp(dx)}, \quad \frac{{dy}}{{dt}} = {_tp(dy)}")
        sq = {4: a * a, 2: 2 * a * a * m * m, 0: a ** 4 * m ** 4 // (a * a)}
        s.step("Add the squares; the sum is a perfect square, so the root simplifies.",
               rf"\left({_tp(dx)}\right)^2 + \left({_tp(dy)}\right)^2 = {_tp(sq)} = \left({_tp(speed)}\right)^2")
        s.step("Integrate the speed.",
               rf"L = \int_{{{t1}}}^{{{t2}}} \left({_tp(speed)}\right) dt = \left[{_tp(F)}\right]_{{{t1}}}^{{{t2}}} "
               rf"= {_ftex(length)}")
    problem = (
        f"Find the length of the curve $x(t) = {_tp(x)}$, $y(t) = {_tp(y)}$ "
        f"for ${t1} \\le t \\le {t2}$. {_FRACTION_HINT}"
    )
    solution = frac_from(length)
    s.answer(solution)
    return problem, solution, s.done(), []


@calc_parametric_derivative.variant("horizontal_vertical_tangent")
def _parametric_tangent():
    """The point where the tangent is horizontal (dy/dt = 0) or vertical (dx/dt = 0)."""
    kind = random.choice(["horizontal", "vertical"])
    while True:
        t0 = random.randint(-3, 3)
        a = _nz(-3, 3)
        quad = {2: a, 1: -2 * a * t0, 0: random.randint(-5, 5)}
        other = _rand_poly(random.randint(1, 3), -4, 4)
        if _poly_eval(_poly_deriv(other), t0) != 0 and abs(quad[1]) <= 12:
            break
    x, y = (other, quad) if kind == "horizontal" else (quad, other)
    px, py = _poly_eval(x, t0), _poly_eval(y, t0)
    zero, nonzero = ("dy", "dx") if kind == "horizontal" else ("dx", "dy")
    problem = (
        f"A curve is defined by the parametric equations $x(t) = {_tp(x)}$ and $y(t) = {_tp(y)}$. "
        f"At what point $(x, y)$ does the curve have a {kind} tangent line? {_PAIR_HINT}"
    )
    forms = accept.pair(px, py, names=("x", "y"))
    s = Steps()
    s.step(f"A {kind} tangent needs $\\frac{{{zero}}}{{dt}} = 0$ while $\\frac{{{nonzero}}}{{dt}} \\ne 0$.")
    dq = _poly_deriv(quad)
    s.step(f"Set $\\frac{{{zero}}}{{dt}} = 0$ and solve.", rf"{_tp(dq)} = 0 \Rightarrow t = {t0}")
    do = _poly_deriv(other)
    s.step(f"Check $\\frac{{{nonzero}}}{{dt}}$ at $t = {t0}$: it isn't $0$.",
           rf"\frac{{{nonzero}}}{{dt}} = {_at(do, t0)}")
    s.step(f"Find the point at $t = {t0}$.", rf"x = {_at(x, t0)}, \quad y = {_at(y, t0)}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ------------------------------------------------------------------------------------------
# 2. Parametric and vector motion (AP 9.4-9.6)
# ------------------------------------------------------------------------------------------

def _vec(px, py):
    return rf"\langle {_tp(px)}, {_tp(py)} \rangle"


@register
@with_variants
def calc_vector_motion(min_t=1, max_t=3):
    r"""Parametric and Vector Motion

    Speed of a particle at time $t$, from its position or velocity vector.
    Variants: position from velocity and an initial position, displacement over
    an interval, and the acceleration vector.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | A particle has velocity $v(t) = \langle 2t, t^{2} \rangle$. Find its speed at $t = 2$. | $5.657$ |
    """
    from_position = random.random() < 0.5
    while True:
        t0 = random.randint(min_t, max_t)
        if from_position:
            px, py = _rand_poly(random.randint(2, 3), -3, 3), _rand_poly(random.randint(2, 3), -3, 3)
        else:
            px, py = _rand_poly(random.randint(1, 2), -4, 4), _rand_poly(random.randint(1, 2), -4, 4)
        if random.random() < 0.5:
            # Aim for a Pythagorean-triple speed: fix the coefficient that shifts
            # each velocity component by a constant (position's t term, velocity's constant).
            p, q, _ = random.choice(_TRIPLES)
            targets = (p * random.choice([1, -1]), q * random.choice([1, -1]))
            e = 1 if from_position else 0
            for poly, target in zip((px, py), targets):
                v = _poly_deriv(poly) if from_position else poly
                rest = _poly_eval({x: c for x, c in v.items() if x != 0}, t0)
                poly[e] = target - rest
        vxp = {e: c for e, c in (_poly_deriv(px) if from_position else px).items() if c != 0}
        vyp = {e: c for e, c in (_poly_deriv(py) if from_position else py).items() if c != 0}
        coeffs = list(px.values()) + list(py.values())
        if vxp and vyp and all(abs(c) <= 12 for c in coeffs):
            break
    vx, vy = _poly_eval(vxp, t0), _poly_eval(vyp, t0)
    sq = vx * vx + vy * vy
    root = math.isqrt(sq)
    exact = root * root == sq
    solution = str(root) if exact else num(math.sqrt(sq))
    s = Steps()
    if from_position:
        problem = (
            f"A particle moves in the xy-plane with position $x(t) = {_tp(px)}$ and $y(t) = {_tp(py)}$. "
            f"Find the speed of the particle at $t = {t0}$. {_ROUND_IF}"
        )
        s.step("Velocity is the derivative of position.",
               rf"x'(t) = {_tp(vxp)}, \quad y'(t) = {_tp(vyp)}")
    else:
        problem = (
            f"A particle moves in the xy-plane with velocity vector $v(t) = {_vec(vxp, vyp)}$. "
            f"Find the speed of the particle at $t = {t0}$. {_ROUND_IF}"
        )
    s.step(f"Evaluate the velocity components at $t = {t0}$.",
           rf"x'({t0}) = {_at(vxp, t0)}, \quad y'({t0}) = {_at(vyp, t0)}")
    s.formula("Speed is the magnitude of the velocity vector, which",
              r"\text{speed} = \sqrt{\left(x'(t)\right)^2 + \left(y'(t)\right)^2}")
    shown = rf"\sqrt{{({vx})^2 + ({vy})^2}} = \sqrt{{{sq}}}"
    if exact:
        s.substitute(f"{shown} = {root}", text="Substitute the velocity components.")
        s.answer(solution)
    else:
        s.substitute(rf"{shown} \approx {solution}", text="Substitute the velocity components.")
        s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done(), []


@calc_vector_motion.variant("position")
def _motion_position(min_t=1, max_t=3):
    """Position at t = T: initial position plus the integral of velocity."""
    vx, vy = _rand_poly(random.randint(0, 2), -4, 4), _rand_poly(random.randint(0, 2), -4, 4)
    x0, y0 = random.randint(-5, 5), random.randint(-5, 5)
    T = random.randint(min_t, max_t)
    Fx, Fy = _anti(vx), _anti(vy)
    X, Y = x0 + _poly_eval(Fx, Fraction(T)), y0 + _poly_eval(Fy, Fraction(T))
    problem = (
        f"A particle moves in the xy-plane with velocity vector $v(t) = {_vec(vx, vy)}$. "
        f"At $t = 0$ the particle is at $({x0}, {y0})$. Find its position at $t = {T}$. {_PAIR_HINT}"
    )
    forms = _vector_forms(X, Y, names=("x", "y"))
    s = Steps()
    s.formula("Position is the starting position plus the accumulated velocity, which",
              rf"x({T}) = x(0) + \int_0^{{{T}}} x'(t)\,dt, \quad y({T}) = y(0) + \int_0^{{{T}}} y'(t)\,dt")
    s.step("Find an antiderivative of each velocity component.",
           rf"\int x'(t)\,dt = {_tp(Fx)}, \quad \int y'(t)\,dt = {_tp(Fy)}")
    s.step("Evaluate from $0$ to the end time and add the starting coordinate.",
           rf"x({T}) = {x0} + {paren(_ftex(_poly_eval(Fx, Fraction(T))))} = {_ftex(X)}, \quad "
           rf"y({T}) = {y0} + {paren(_ftex(_poly_eval(Fy, Fraction(T))))} = {_ftex(Y)}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_vector_motion.variant("displacement")
def _motion_displacement():
    """Displacement vector over [a, b]: the integral of each velocity component."""
    vx, vy = _rand_poly(random.randint(1, 2), -4, 4), _rand_poly(random.randint(1, 2), -4, 4)
    a = random.randint(0, 2)
    b = a + random.randint(1, 2)
    Fx, Fy = _anti(vx), _anti(vy)
    dX = _poly_eval(Fx, Fraction(b)) - _poly_eval(Fx, Fraction(a))
    dY = _poly_eval(Fy, Fraction(b)) - _poly_eval(Fy, Fraction(a))
    problem = (
        f"A particle moves in the xy-plane with velocity vector $v(t) = {_vec(vx, vy)}$. "
        f"Find the displacement vector of the particle from $t = {a}$ to $t = {b}$. {_VECTOR_HINT}"
    )
    forms = _vector_forms(dX, dY)
    s = Steps()
    s.formula("Displacement is the integral of velocity over the time interval, which",
              rf"\left\langle \int_{{{a}}}^{{{b}}} x'(t)\,dt, \int_{{{a}}}^{{{b}}} y'(t)\,dt \right\rangle")
    s.step("Find an antiderivative of each component.",
           rf"\int x'(t)\,dt = {_tp(Fx)}, \quad \int y'(t)\,dt = {_tp(Fy)}")
    s.step(f"Evaluate each from $t = {a}$ to $t = {b}$.",
           rf"\Delta x = {_ftex(_poly_eval(Fx, Fraction(b)))} - {paren(_ftex(_poly_eval(Fx, Fraction(a))))} = {_ftex(dX)}, \quad "
           rf"\Delta y = {_ftex(_poly_eval(Fy, Fraction(b)))} - {paren(_ftex(_poly_eval(Fy, Fraction(a))))} = {_ftex(dY)}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_vector_motion.variant("acceleration")
def _motion_acceleration(min_t=0, max_t=3):
    """Acceleration vector at t = c from the position (or velocity) vector."""
    from_position = random.random() < 0.5
    t0 = random.randint(min_t, max_t)
    if from_position:
        px, py = _rand_poly(random.randint(2, 3), -4, 4), _rand_poly(random.randint(2, 3), -4, 4)
        vx, vy = _poly_deriv(px), _poly_deriv(py)
        lead = f"position $x(t) = {_tp(px)}$ and $y(t) = {_tp(py)}$"
    else:
        vx, vy = _rand_poly(random.randint(1, 3), -4, 4), _rand_poly(random.randint(1, 3), -4, 4)
        lead = f"velocity vector $v(t) = {_vec(vx, vy)}$"
    ax, ay = _poly_deriv(vx), _poly_deriv(vy)
    AX, AY = _poly_eval(ax, t0), _poly_eval(ay, t0)
    problem = (
        f"A particle moves in the xy-plane with {lead}. "
        f"Find the acceleration vector of the particle at $t = {t0}$. Give your answer as a vector (a, b)."
    )
    forms = _vector_forms(AX, AY)
    s = Steps()
    if from_position:
        s.step("Velocity is the derivative of position.", rf"v(t) = {_vec(vx, vy)}")
    s.step("Acceleration is the derivative of velocity.",
           rf"a(t) = \langle {_tp(ax) if ax else '0'}, {_tp(ay) if ay else '0'} \rangle")
    s.step(f"Evaluate at $t = {t0}$.",
           rf"x''({t0}) = {_at(ax, t0) if ax else '0'}, \quad y''({t0}) = {_at(ay, t0) if ay else '0'}")
    s.step("Combine the components into the acceleration vector.", rf"a({t0}) = \langle {AX}, {AY} \rangle")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ------------------------------------------------------------------------------------------
# 3. Polar area and slope (AP 9.7-9.9)
# ------------------------------------------------------------------------------------------

class _Surd:
    """An exact value ``u + v*sqrt(d)`` (u, v Fractions; d is 1, 2 or 3)."""

    def __init__(self, u=0, v=0, d=1):
        self.u, self.v, self.d = Fraction(u), Fraction(v), d
        if d == 1:
            self.u, self.v = self.u + self.v, Fraction(0)
        if self.v == 0:
            self.d = 1

    @staticmethod
    def _d(a, b):
        if a.d != 1 and b.d != 1 and a.d != b.d:
            raise ValueError("mixed radicals")
        return max(a.d, b.d)

    def __add__(self, other):
        other = _surd(other)
        return _Surd(self.u + other.u, self.v + other.v, self._d(self, other))

    __radd__ = __add__

    def __neg__(self):
        return _Surd(-self.u, -self.v, self.d)

    def __sub__(self, other):
        return self + (-_surd(other))

    def __mul__(self, other):
        other = _surd(other)
        d = self._d(self, other)
        return _Surd(self.u * other.u + self.v * other.v * d, self.u * other.v + self.v * other.u, d)

    __rmul__ = __mul__

    def __float__(self):
        return float(self.u) + float(self.v) * math.sqrt(self.d)

    def is_zero(self):
        return self.u == 0 and self.v == 0

    def tex(self):
        pieces = []
        if self.u != 0:
            pieces.append(_ftex(self.u))
        if self.v != 0:
            p, q = abs(self.v.numerator), self.v.denominator
            sign = "-" if self.v < 0 else ""
            root = rf"\sqrt{{{self.d}}}"
            body = root if p == 1 else f"{p}{root}"
            pieces.append(sign + (body if q == 1 else rf"\frac{{{body}}}{{{q}}}"))
        return _join(pieces)


def _surd(value):
    return value if isinstance(value, _Surd) else _Surd(value)


def _cos_deg(deg):
    deg %= 360
    if deg > 180:
        deg = 360 - deg
    sign = 1
    if deg > 90:
        deg, sign = 180 - deg, -1
    base = {0: _Surd(1), 30: _Surd(0, Fraction(1, 2), 3), 45: _Surd(0, Fraction(1, 2), 2),
            60: _Surd(Fraction(1, 2)), 90: _Surd(0)}[deg]
    return base * sign


def _sin_deg(deg):
    return _cos_deg(90 - deg)


_ANGLES = [Fraction(0), Fraction(1, 6), Fraction(1, 4), Fraction(1, 3), Fraction(1, 2), Fraction(2, 3),
           Fraction(3, 4), Fraction(5, 6), Fraction(1)]


def _trig_tex(fn, n):
    arg = r"\theta" if n == 1 else rf"{n}\theta"
    return rf"\{fn}{arg}" if n == 1 else rf"\{fn}({arg})"


@register
@with_variants
def calc_polar_calculus(min_a=1, max_a=6):
    r"""Polar Area and Slope

    Area of one petal of the rose $r = a\cos(n\theta)$ or $r = a\sin(n\theta)$,
    $\frac{1}{2}\int r^2\,d\theta = \frac{a^2\pi}{4n}$. Variants: area enclosed by
    a limacon or a circle, the slope $dy/dx$ of a polar curve, and $dr/d\theta$.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Find the area of one petal of the rose $r = 3\cos(2\theta)$. | $3.534$ |
    """
    a, n = random.randint(min_a, max_a), random.randint(2, 5)
    fn = random.choice(["cos", "sin"])
    k = Fraction(a * a, 4 * n)
    value = num(float(k) * math.pi)
    if fn == "cos":
        lo, hi = Fraction(-1, 2 * n), Fraction(1, 2 * n)
    else:
        lo, hi = Fraction(0), Fraction(1, n)
    r_tex = rf"{a if a != 1 else ''}\{fn}({n}\theta)"
    problem = f"Find the area of one petal of the rose curve $r = {r_tex}$. {_ROUND}"
    s = Steps()
    s.formula("The area swept out by a polar curve", r"A = \frac{1}{2}\int_{\alpha}^{\beta} r^2\,d\theta")
    s.step(f"One petal starts and ends where $r = 0$: $\\{fn}({n}\\theta) = 0$ at "
           f"$\\theta = {_pi_tex(lo)}$ and $\\theta = {_pi_tex(hi)}$.")
    petal_sq = rf"\{fn}^2({n}\theta)"
    s.step(rf"Set up the integral and use $\{fn}^2 u = \frac{{1 {'+' if fn == 'cos' else '-'} \cos 2u}}{{2}}$.",
           rf"A = \frac{{1}}{{2}}\int_{{{_pi_tex(lo)}}}^{{{_pi_tex(hi)}}} {_coef(a * a, petal_sq)}\,d\theta "
           rf"= \frac{{{a * a}}}{{4}}\int_{{{_pi_tex(lo)}}}^{{{_pi_tex(hi)}}} \left(1 {'+' if fn == 'cos' else '-'} "
           rf"\cos({2 * n}\theta)\right) d\theta")
    s.step(f"The cosine term integrates to $0$ over the petal, leaving the interval's length ${_pi_tex(hi - lo)}$.",
           rf"A = \frac{{{a * a}}}{{4}} \cdot {_pi_tex(hi - lo)} = {_pi_tex(k)} \approx {value}")
    s.answer(value, lead=_ROUNDED)
    return problem, value, s.done(), _pi_forms(k)


@calc_polar_calculus.variant("enclosed_area")
def _polar_enclosed_area(min_a=1, max_a=6):
    """Area inside a limacon r = a + b cos(theta) (a >= |b|) or a circle r = 2k cos(theta)."""
    fn = random.choice(["cos", "sin"])
    s = Steps()
    s.formula("The area enclosed by a polar curve", r"A = \frac{1}{2}\int_{\alpha}^{\beta} r^2\,d\theta")
    if random.random() < 0.6:
        a = random.randint(max(2, min_a), max_a)
        b = _nz(-a, a)
        k = Fraction(2 * a * a + b * b, 2)
        r_tex = _join([str(a), _coef(b, rf"\{fn}\theta")])
        sq_tex = rf"\{fn}^2\theta"
        problem = f"Find the area of the region enclosed by the polar curve $r = {r_tex}$. {_ROUND}"
        s.step(r"The curve is traced once for $0 \le \theta \le 2\pi$ (it has no inner loop since "
               f"${a} \\ge {abs(b)}$). Square $r$.",
               rf"r^2 = {a * a} {'+' if b > 0 else '-'} {abs(2 * a * b)}\{fn}\theta + {_coef(b * b, sq_tex)}")
        s.step(rf"Over $0 \le \theta \le 2\pi$, $\int \{fn}\theta\,d\theta = 0$ and $\int \{fn}^2\theta\,d\theta = \pi$.",
               rf"\int_0^{{2\pi}} r^2\,d\theta = {a * a}(2\pi) + {_pi_tex(b * b)} = {_pi_tex(2 * k)}")
        value = num(float(k) * math.pi)
        s.step("Multiply by $\\frac{1}{2}$.", rf"A = \frac{{1}}{{2}} \cdot {_pi_tex(2 * k)} = {_pi_tex(k)} \approx {value}")
    else:
        c = random.randint(min_a, max_a)
        k = Fraction(c * c)
        r_tex = rf"{2 * c}\{fn}\theta"
        problem = f"Find the area of the region enclosed by the polar circle $r = {r_tex}$. {_ROUND}"
        s.step(r"The circle is traced once for $0 \le \theta \le \pi$.",
               rf"A = \frac{{1}}{{2}}\int_0^{{\pi}} {4 * c * c}\{fn}^2\theta\,d\theta")
        value = num(float(k) * math.pi)
        s.step(rf"Use $\int_0^{{\pi}} \{fn}^2\theta\,d\theta = \frac{{\pi}}{{2}}$.",
               rf"A = \frac{{1}}{{2}} \cdot {4 * c * c} \cdot \frac{{\pi}}{{2}} = {_pi_tex(k)} \approx {value}")
    s.answer(value, lead=_ROUNDED)
    return problem, value, s.done(), _pi_forms(k)


def _polar_curve():
    """A random polar curve: (r LaTeX, r(deg) surd, r'(deg) surd, r' LaTeX)."""
    kind = random.choice(["cos", "sin", "cos2", "sin2"])
    if kind in ("cos", "sin"):
        a, b = random.randint(1, 5), _nz(-5, 5)
        r_tex = _join([str(a), _coef(b, rf"\{kind}\theta")])
        if kind == "cos":
            return r_tex, lambda d: a + b * _cos_deg(d), lambda d: -b * _sin_deg(d), _coef(-b, r"\sin\theta")
        return r_tex, lambda d: a + b * _sin_deg(d), lambda d: b * _cos_deg(d), _coef(b, r"\cos\theta")
    a = _nz(-5, 5)
    fn = kind[:3]
    r_tex = _coef(a, rf"\{fn}(2\theta)")
    if fn == "cos":
        return r_tex, lambda d: a * _cos_deg(2 * d), lambda d: -2 * a * _sin_deg(2 * d), _coef(-2 * a, r"\sin(2\theta)")
    return r_tex, lambda d: a * _sin_deg(2 * d), lambda d: 2 * a * _cos_deg(2 * d), _coef(2 * a, r"\cos(2\theta)")


@calc_polar_calculus.variant("slope")
def _polar_slope():
    """dy/dx of a polar curve at a special angle, with exact radicals until the end."""
    while True:
        r_tex, r, rp, rp_tex = _polar_curve()
        th = random.choice(_ANGLES)
        deg = int(th * 180)
        sin, cos = _sin_deg(deg), _cos_deg(deg)
        R, RP = r(deg), rp(deg)
        dy = RP * sin + R * cos
        dx = RP * cos - R * sin
        if not dx.is_zero() and not (R.is_zero() and RP.is_zero()):
            break
    value = float(dy) / float(dx)
    solution = num(value)
    problem = (
        f"Find the slope $\\frac{{dy}}{{dx}}$ of the polar curve $r = {r_tex}$ at $\\theta = {_pi_tex(th)}$. {_ROUND_IF}"
    )
    s = Steps()
    s.formula(r"With $x = r\cos\theta$ and $y = r\sin\theta$, the slope of a polar curve",
              r"\frac{dy}{dx} = \frac{dy/d\theta}{dx/d\theta} = "
              r"\frac{\frac{dr}{d\theta}\sin\theta + r\cos\theta}{\frac{dr}{d\theta}\cos\theta - r\sin\theta}")
    s.step("Differentiate $r$.", rf"\frac{{dr}}{{d\theta}} = {rp_tex}")
    s.step(f"Evaluate at $\\theta = {_pi_tex(th)}$.",
           rf"\sin\theta = {sin.tex()}, \; \cos\theta = {cos.tex()}, \; r = {R.tex()}, \; "
           rf"\frac{{dr}}{{d\theta}} = {RP.tex()}")
    s.step("Compute the numerator and denominator.",
           rf"\frac{{dy}}{{d\theta}} = {dy.tex()}, \quad \frac{{dx}}{{d\theta}} = {dx.tex()}")
    rel = "=" if abs(value - float(solution)) < 1e-12 else r"\approx"
    s.step("Divide.", rf"\frac{{dy}}{{dx}} = \frac{{{dy.tex()}}}{{{dx.tex()}}} {rel} {solution}")
    s.answer(solution, lead=_ROUNDED if rel != "=" else "The answer is")
    return problem, solution, s.done(), []


@calc_polar_calculus.variant("dr_dtheta")
def _polar_dr_dtheta():
    """dr/dtheta of r = a + b trig(n theta) at a special angle."""
    a, b, n = random.randint(1, 6), _nz(-5, 5), random.randint(1, 3)
    fn = random.choice(["cos", "sin"])
    th = random.choice(_ANGLES[1:])
    deg = int(th * 180) * n
    trig = _trig_tex(fn, n)
    r_tex = _join([str(a), _coef(b, trig)])
    if fn == "sin":
        val, dfn, coef = _cos_deg(deg), "cos", n * b
    else:
        val, dfn, coef = _sin_deg(deg), "sin", -n * b
    exact = coef * val
    solution = num(float(exact))
    problem = (
        f"For the polar curve $r = {r_tex}$, find $\\frac{{dr}}{{d\\theta}}$ at $\\theta = {_pi_tex(th)}$. {_ROUND_IF}"
    )
    s = Steps()
    s.step("Differentiate with the chain rule." if n > 1 else "Differentiate.",
           rf"\frac{{dr}}{{d\theta}} = {_coef(coef, _trig_tex(dfn, n))}")
    arg = _pi_tex(th * n)
    s.step(f"Substitute $\\theta = {_pi_tex(th)}$" + (f", so ${n}\\theta = {arg}$." if n > 1 else "."),
           rf"\{dfn}\left({arg}\right) = {val.tex()}")
    rel = "=" if abs(float(exact) - float(solution)) < 1e-12 else r"\approx"
    s.step("Multiply.", rf"\frac{{dr}}{{d\theta}} = {coef}\left({val.tex()}\right) = {exact.tex()} {rel} {solution}"
           if rel != "=" else rf"\frac{{dr}}{{d\theta}} = {coef}\left({val.tex()}\right) = {solution}")
    s.answer(solution, lead=_ROUNDED if rel != "=" else "The answer is")
    return problem, solution, s.done(), []


# ------------------------------------------------------------------------------------------
# 4. Geometric series (AP 10.2)
# ------------------------------------------------------------------------------------------

def _base_tex(r):
    r = Fraction(r)
    if r.denominator == 1:
        return f"({r.numerator})"
    return rf"\left({_ftex(r)}\right)"


@register
@with_variants
def calc_geometric_series(max_a=9):
    r"""Infinite Geometric Series

    The sum of $\sum a r^n$ (from $n = 0$ or $1$) when $|r| < 1$, or
    "diverges" when $|r| \ge 1$. Variant: the interval of $x$ for which a
    geometric power series converges.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Find the sum of $\sum_{n=0}^{\infty} 5\left(\frac{2}{3}\right)^{n}$. | $15$ |
    """
    a = _nz(-max_a, max_a)
    if random.random() < 0.25:
        r = random.choice([Fraction(1), Fraction(-1), Fraction(2), Fraction(-2), Fraction(3, 2), Fraction(-3, 2),
                           Fraction(4, 3), Fraction(5, 4), Fraction(5, 3), Fraction(3)])
    else:
        q = random.randint(2, 7)
        r = Fraction(random.choice([p for p in range(-q + 1, q) if p != 0 and math.gcd(p, q) == 1]), q)
    start, exp = random.choice([(0, "n"), (1, "n"), (1, "n-1")])
    coef = "" if a == 1 else "-" if a == -1 else str(a)
    term = f"{coef}{_base_tex(r)}^{{{exp}}}"
    problem = (
        f"Find the sum of the series $\\sum_{{n={start}}}^{{\\infty}} {term}$. "
        f"{_FRACTION_HINT} If the series diverges, type diverges."
    )
    first = a * (r if exp == "n" and start == 1 else 1)
    s = Steps()
    s.step(f"This is a geometric series. Its first term (at $n = {start}$) is ${_ftex(first)}$ "
           f"and each term is the previous one times the common ratio $r = {_ftex(r)}$.")
    if abs(r) >= 1:
        s.step(f"A geometric series converges only when $|r| < 1$. Here $|r| = {_ftex(abs(r))} \\ge 1$, "
               "so the terms don't approach $0$ and the series diverges.")
        s.answer("diverges", lead="The series")
        return problem, _DIVERGES[0], s.done(), _DIVERGES[1:]
    total = first / (1 - r)
    s.step(f"Since $|r| = {_ftex(abs(r))} < 1$, the series converges.")
    s.formula("The sum of a convergent geometric series", r"S = \frac{\text{first term}}{1 - r}")
    s.substitute(rf"S = \frac{{{_ftex(first)}}}{{1 - {paren(_ftex(r))}}} = \frac{{{_ftex(first)}}}{{{_ftex(1 - r)}}} "
                 rf"= {_ftex(total)}")
    solution = frac_from(total)
    s.answer(solution)
    return problem, solution, s.done(), []


@calc_geometric_series.variant("interval_of_convergence")
def _geometric_interval():
    """For which x does sum (x - c)^n / k^n converge? |x - c| < k."""
    c, k = random.randint(-5, 5), random.randint(2, 6)
    problem = (
        f"For which values of $x$ does the series $\\sum_{{n=0}}^{{\\infty}} \\frac{{{_shift(c)}^{{n}}}}{{{k}^{{n}}}}$ "
        f"converge? {_INTERVAL_HINT}"
    )
    forms = accept.interval(c - k, c + k)
    s = Steps()
    ratio = rf"\frac{{{_shift(c).strip('()')}}}{{{k}}}"
    s.step(f"This is a geometric series with common ratio $r = {ratio}$.")
    s.step("A geometric series converges exactly when $|r| < 1$.",
           rf"\left|{ratio}\right| < 1 \Rightarrow {_abs_shift(c)} < {k}")
    s.step("Solve the absolute-value inequality. At the endpoints $|r| = 1$, so the series diverges there.",
           rf"{c - k} < x < {c + k}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ------------------------------------------------------------------------------------------
# 5. Series convergence tests (AP 10.3-10.9)
# ------------------------------------------------------------------------------------------

_P_CHOICES = [Fraction(1, 2), Fraction(2, 3), Fraction(1), Fraction(4, 3), Fraction(3, 2), Fraction(2),
              Fraction(3), Fraction(5, 2)]


def _npow(p, var="n"):
    """``n^p`` in LaTeX: ``n``, ``\\sqrt{n}``, ``n^{2}``, ``n^{\\frac{3}{2}}``."""
    if p == 1:
        return var
    if p == Fraction(1, 2):
        return rf"\sqrt{{{var}}}"
    return f"{var}^{{{_ftex(p)}}}"


def _num_over(k, den):
    return rf"\frac{{{k}}}{{{den}}}"


def _series_nth_term():
    deg = random.randint(1, 2)
    a, c = random.randint(1, 9), random.randint(1, 9)
    b, d = random.randint(-9, 9), random.randint(0, 9)
    top, bot = {deg: a, 0: b}, {deg: c, 0: d}
    tex = rf"\frac{{{_poly_tex(top, 'n')}}}{{{_poly_tex(bot, 'n')}}}"
    steps = [
        (r"Use the nth-term test for divergence: if $\lim_{n\to\infty} a_n \ne 0$, the series diverges.", None),
        (f"Divide the top and bottom by ${_npow(deg)}$; the limit is the ratio of the leading coefficients.",
         rf"\lim_{{n\to\infty}} {tex} = {_divide(a, c)}"),
        ("The limit isn't $0$, so the series diverges.", None),
    ]
    return tex, 1, False, steps


def _series_p():
    p, k = random.choice(_P_CHOICES), random.randint(1, 9)
    tex = _num_over(k, _npow(p))
    ok = p > 1
    rel = ">" if ok else r"\le"
    steps = [
        (r"This is a constant multiple of a p-series $\sum \frac{1}{n^p}$, which converges when $p > 1$ and "
         r"diverges when $p \le 1$ (p-series test).", None),
        (f"Here $p = {_ftex(p)}$, and ${_ftex(p)} {rel} 1$, so the series "
         f"{'converges' if ok else 'diverges'}.", None),
    ]
    return tex, 1, ok, steps


def _series_comparison():
    k, m = random.randint(1, 9), random.randint(1, 9)
    kind = random.choice(["poly", "poly", "geometric"])
    if kind == "geometric":
        q = random.randint(2, 5)
        tex = _num_over(k, f"{q}^{{n}} + {m}")
        steps = [
            ("Use the direct comparison test with a geometric series.", None),
            (f"For $n \\ge 1$, the denominator is larger than ${q}^n$, so each term is smaller.",
             rf"0 < {tex} < \frac{{{k}}}{{{q}^{{n}}}} = {k}\left(\frac{{1}}{{{q}}}\right)^{{n}}"),
            (f"$\\sum {k}\\left(\\frac{{1}}{{{q}}}\\right)^{{n}}$ is a geometric series with $|r| = \\frac{{1}}{{{q}}} < 1$, "
             "so it converges, and the smaller series converges too.", None),
        ]
        return tex, 1, True, steps
    p = random.randint(1, 3)
    tex = _num_over(k, f"{_npow(p)} + {m}")
    if p == 1:
        steps = [
            (r"Use the limit comparison test with the harmonic series $\sum \frac{1}{n}$.", None),
            ("Take the limit of the ratio of the terms.",
             rf"\lim_{{n\to\infty}} \frac{{{k}/(n + {m})}}{{1/n}} = \lim_{{n\to\infty}} \frac{{{k}n}}{{n + {m}}} = {k}"),
            ("The limit is positive and finite and the harmonic series diverges, so this series diverges too.", None),
        ]
        return tex, 1, False, steps
    steps = [
        (f"Use the direct comparison test with the p-series $\\sum \\frac{{{k}}}{{n^{{{p}}}}}$.", None),
        ("For $n \\ge 1$, the denominator is larger, so each term is smaller.",
         rf"0 < {tex} < \frac{{{k}}}{{n^{{{p}}}}}"),
        (f"$\\sum \\frac{{{k}}}{{n^{{{p}}}}}$ converges (p-series with $p = {p} > 1$), so the smaller series "
         "converges too.", None),
    ]
    return tex, 1, True, steps


def _series_ratio():
    kind = random.choice(["exp_fact", "fact_exp", "poly_exp", "exp_poly"])
    k, m = random.randint(2, 9), random.randint(1, 3)
    mt = "" if m == 1 else f"^{{{m}}}"
    if kind == "exp_fact":
        tex = rf"\frac{{{k}^{{n}}}}{{n!}}"
        ratio = (rf"\frac{{{k}^{{n+1}}}}{{(n+1)!}} \cdot \frac{{n!}}{{{k}^{{n}}}} = \frac{{{k}}}{{n+1}}", "0", True)
    elif kind == "fact_exp":
        tex = rf"\frac{{n!}}{{{k}^{{n}}}}"
        ratio = (rf"\frac{{(n+1)!}}{{{k}^{{n+1}}}} \cdot \frac{{{k}^{{n}}}}{{n!}} = \frac{{n+1}}{{{k}}}", r"\infty", False)
    elif kind == "poly_exp":
        tex = rf"\frac{{n{mt}}}{{{k}^{{n}}}}"
        ratio = (rf"\frac{{(n+1){mt}}}{{{k}^{{n+1}}}} \cdot \frac{{{k}^{{n}}}}{{n{mt}}} = "
                 rf"\frac{{1}}{{{k}}}\left(\frac{{n+1}}{{n}}\right){mt}", rf"\frac{{1}}{{{k}}}", True)
    else:
        tex = rf"\frac{{{k}^{{n}}}}{{n{mt}}}"
        ratio = (rf"\frac{{{k}^{{n+1}}}}{{(n+1){mt}}} \cdot \frac{{n{mt}}}{{{k}^{{n}}}} = "
                 rf"{k}\left(\frac{{n}}{{n+1}}\right){mt}", str(k), False)
    shown, limit, ok = ratio
    steps = [
        (r"Use the ratio test: find $L = \lim_{n\to\infty} \left|\frac{a_{n+1}}{a_n}\right|$. The series converges "
         r"if $L < 1$ and diverges if $L > 1$.", None),
        ("Write the ratio of consecutive terms and simplify.", rf"\frac{{a_{{n+1}}}}{{a_n}} = {shown}"),
        (f"So $L = {limit}$, which is {'less' if ok else 'greater'} than $1$; the series "
         f"{'converges' if ok else 'diverges'}.", None),
    ]
    return tex, 1, ok, steps


def _series_alternating():
    if random.random() < 0.7:
        if random.random() < 0.5:
            den = _npow(random.choice([Fraction(1, 2), Fraction(1), Fraction(2)]))
        else:
            den = _poly_tex({1: random.randint(1, 5), 0: random.randint(1, 9)}, "n")
        b_tex = _num_over(1, den)
        tex = _num_over("(-1)^{n}", den)
        steps = [
            (f"This is an alternating series $\\sum (-1)^n b_n$ with $b_n = {b_tex}$. Use the alternating series test.",
             None),
            ("$b_n$ is positive and decreasing, and it approaches $0$.", rf"\lim_{{n\to\infty}} {b_tex} = 0"),
            ("Both conditions hold, so by the alternating series test the series converges.", None),
        ]
        return tex, 1, True, steps
    a, c, d = random.randint(1, 5), random.randint(1, 5), random.randint(1, 9)
    tex = rf"\frac{{(-1)^{{n}} \cdot {_coef(a, 'n')}}}{{{_poly_tex({1: c, 0: d}, 'n')}}}"
    steps = [
        ("Check the nth-term test first: the terms must approach $0$ for the series to converge.", None),
        ("The size of the terms approaches the ratio of the leading coefficients, not $0$.",
         rf"\lim_{{n\to\infty}} \frac{{{_coef(a, 'n')}}}{{{_poly_tex({1: c, 0: d}, 'n')}}} = {_divide(a, c)}"),
        (f"The terms alternate between values near ${_ftex(Fraction(a, c))}$ and ${_ftex(-Fraction(a, c))}$, so "
         "$\\lim a_n \\ne 0$ and the series diverges by the nth-term test.", None),
    ]
    return tex, 1, False, steps


def _series_integral():
    kind = random.choice(["log", "log", "rational", "gauss"])
    if kind == "log":
        p = random.choice([Fraction(1, 2), Fraction(1), Fraction(2), Fraction(3)])
        logp = r"\ln n" if p == 1 else r"\sqrt{\ln n}" if p == Fraction(1, 2) else rf"(\ln n)^{{{p}}}"
        tex = _num_over(1, f"n {logp}")
        logx = logp.replace(r"ln n", r"ln x")
        ok = p > 1
        steps = [
            (f"Use the integral test with $f(x) = \\frac{{1}}{{x {logx}}}$, which is positive, "
             r"continuous, and decreasing for $x \ge 2$.", None),
            (r"Substitute $u = \ln x$, $du = \frac{dx}{x}$.",
             rf"\int_2^{{\infty}} \frac{{dx}}{{x {logx}}} = \int_{{\ln 2}}^{{\infty}} \frac{{du}}{{{_npow(p, 'u')}}}"),
            (f"This improper integral {'converges' if ok else 'diverges'} because $p = {_ftex(p)}$ is "
             f"{'greater than' if ok else 'at most'} $1$, so the series {'converges' if ok else 'diverges'}.", None),
        ]
        return tex, 2, ok, steps
    if kind == "rational":
        k = random.randint(1, 9)
        tex = rf"\frac{{n}}{{n^{{2}} + {k}}}"
        steps = [
            (f"Use the integral test with $f(x) = \\frac{{x}}{{x^2 + {k}}}$, which is positive, continuous, and "
             "eventually decreasing.", None),
            (f"Substitute $u = x^2 + {k}$.",
             rf"\int_1^{{\infty}} \frac{{x}}{{x^2 + {k}}}\,dx = \lim_{{b\to\infty}} \frac{{1}}{{2}}\ln(x^2 + {k})\Big|_1^b = \infty"),
            ("The integral diverges, so the series diverges.", None),
        ]
        return tex, 1, False, steps
    tex = r"n e^{-n^{2}}"
    steps = [
        (r"Use the integral test with $f(x) = x e^{-x^2}$, which is positive, continuous, and decreasing for $x \ge 1$.",
         None),
        (r"Substitute $u = x^2$.",
         r"\int_1^{\infty} x e^{-x^2}\,dx = \lim_{b\to\infty} \left[-\frac{1}{2}e^{-x^2}\right]_1^b = \frac{1}{2e}"),
        ("The integral converges, so the series converges.", None),
    ]
    return tex, 1, True, steps


_SERIES_FAMILIES = [_series_nth_term, _series_p, _series_comparison, _series_ratio, _series_alternating,
                    _series_integral]


@register
@with_variants
def calc_series_convergence():
    r"""Series Convergence Tests

    Converges or diverges? Mixes the nth-term, p-series, comparison, ratio,
    alternating series and integral tests; the steps name the test. Variants:
    absolutely / conditionally convergent or divergent, and the ratio-test limit.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Does $\sum_{n=1}^{\infty} \frac{3^n}{n!}$ converge or diverge? | converges |
    """
    tex, start, ok, steps = random.choice(_SERIES_FAMILIES)()
    problem = f"Does the series $\\sum_{{n={start}}}^{{\\infty}} {tex}$ converge or diverge?"
    words = _CONVERGES if ok else _DIVERGES
    forms = accept.choice(words[0], _CONVERGENCE_OPTIONS, *words[1:])
    s = Steps()
    for text, math_ in steps:
        s.step(text, math_)
    s.answer(forms[0], lead="The series")
    return problem, forms[0], s.done(), forms[1:]


@calc_series_convergence.variant("absolute_or_conditional")
def _series_abs_cond():
    """Absolutely convergent, conditionally convergent, or divergent alternating series."""
    sign = random.choice(["(-1)^{n}", "(-1)^{n+1}"])
    kind = random.choice(["p", "p", "linear", "exp_fact", "comparison", "nth_term"])
    s = Steps()
    if kind == "p":
        p = random.choice([Fraction(1, 2), Fraction(1), Fraction(2), Fraction(3, 2), Fraction(3), Fraction(2, 3)])
        tex = rf"\frac{{{sign}}}{{{_npow(p)}}}"
        if p > 1:
            s.step(f"Test absolute convergence: $\\sum |a_n| = \\sum \\frac{{1}}{{{_npow(p)}}}$ is a p-series with "
                   f"$p = {_ftex(p)} > 1$, so it converges.")
            s.step("A series whose absolute values converge is absolutely convergent.")
            verdict = "abs"
        else:
            s.step(f"Test absolute convergence: $\\sum |a_n| = \\sum \\frac{{1}}{{{_npow(p)}}}$ is a p-series with "
                   f"$p = {_ftex(p)} \\le 1$, so it diverges.")
            s.step(f"Use the alternating series test: $b_n = \\frac{{1}}{{{_npow(p)}}}$ is positive, decreasing, and "
                   "approaches $0$, so the alternating series converges.")
            s.step("It converges, but not absolutely, so it is conditionally convergent.")
            verdict = "cond"
    elif kind == "linear":
        a, c = random.randint(2, 5), random.randint(1, 9)
        den = _poly_tex({1: a, 0: c}, "n")
        tex = rf"\frac{{{sign}}}{{{den}}}"
        s.step(f"Test absolute convergence with the limit comparison test: compare $\\sum \\frac{{1}}{{{den}}}$ with the "
               "harmonic series.", rf"\lim_{{n\to\infty}} \frac{{1/({den})}}{{1/n}} = \frac{{1}}{{{a}}}")
        s.step("The limit is positive and finite and the harmonic series diverges, so $\\sum |a_n|$ diverges.")
        s.step(f"Use the alternating series test: $b_n = \\frac{{1}}{{{den}}}$ is positive, decreasing, and approaches "
               "$0$, so the series converges. It is conditionally convergent.")
        verdict = "cond"
    elif kind == "exp_fact":
        k = random.randint(2, 9)
        tex = rf"\frac{{{sign} \cdot {k}^{{n}}}}{{n!}}"
        s.step(f"Test absolute convergence with the ratio test on $|a_n| = \\frac{{{k}^n}}{{n!}}$.",
               rf"\frac{{|a_{{n+1}}|}}{{|a_n|}} = \frac{{{k}}}{{n+1}} \to 0")
        s.step("$L = 0 < 1$, so $\\sum |a_n|$ converges and the series is absolutely convergent.")
        verdict = "abs"
    elif kind == "comparison":
        m = random.randint(1, 9)
        tex = rf"\frac{{{sign}}}{{n^{{2}} + {m}}}"
        s.step(f"Test absolute convergence with the direct comparison test: $\\frac{{1}}{{n^2 + {m}}} < \\frac{{1}}{{n^2}}$.")
        s.step("$\\sum \\frac{1}{n^2}$ is a convergent p-series ($p = 2 > 1$), so $\\sum |a_n|$ converges and the "
               "series is absolutely convergent.")
        verdict = "abs"
    else:
        a, c, d = random.randint(1, 5), random.randint(1, 5), random.randint(1, 9)
        den = _poly_tex({1: c, 0: d}, "n")
        tex = rf"\frac{{{sign} \cdot {_coef(a, 'n')}}}{{{den}}}"
        s.step("Check the nth-term test: the size of the terms approaches the ratio of leading coefficients.",
               rf"\lim_{{n\to\infty}} \frac{{{_coef(a, 'n')}}}{{{den}}} = {_divide(a, c)}")
        s.step("The terms don't approach $0$, so the series diverges by the nth-term test.")
        verdict = "div"
    problem = (
        f"Is the series $\\sum_{{n=1}}^{{\\infty}} {tex}$ absolutely convergent, conditionally convergent, or divergent?"
    )
    option = dict(zip(("abs", "cond", "div"), _ABS_COND_OPTIONS))[verdict]
    words = {"abs": _ABSOLUTELY, "cond": _CONDITIONALLY, "div": _DIVERGES}[verdict]
    forms = accept.choice(option, _ABS_COND_OPTIONS, *words)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_series_convergence.variant("ratio_limit")
def _series_ratio_limit():
    """The exact ratio-test limit L = lim |a_{n+1}/a_n|."""
    kind = random.choice(["n_geo", "exp_fact", "poly_exp", "exp_poly", "central"])
    k, m = random.randint(2, 9), random.randint(1, 3)
    mt = "" if m == 1 else f"^{{{m}}}"
    if kind == "n_geo":
        p, q = random.sample(range(1, 10), 2)
        tex = rf"\frac{{n \cdot {p}^{{n}}}}{{{q}^{{n}}}}"
        shown = rf"\frac{{(n+1)\,{p}^{{n+1}}}}{{{q}^{{n+1}}}} \cdot \frac{{{q}^{{n}}}}{{n \cdot {p}^{{n}}}} = \frac{{{p}}}{{{q}}} \cdot \frac{{n+1}}{{n}}"
        L = Fraction(p, q)
    elif kind == "exp_fact":
        tex = rf"\frac{{{k}^{{n}}}}{{n!}}"
        shown = rf"\frac{{{k}^{{n+1}}}}{{(n+1)!}} \cdot \frac{{n!}}{{{k}^{{n}}}} = \frac{{{k}}}{{n+1}}"
        L = Fraction(0)
    elif kind == "poly_exp":
        tex = rf"\frac{{n{mt}}}{{{k}^{{n}}}}"
        shown = rf"\frac{{(n+1){mt}}}{{{k}^{{n+1}}}} \cdot \frac{{{k}^{{n}}}}{{n{mt}}} = \frac{{1}}{{{k}}}\left(\frac{{n+1}}{{n}}\right){mt}"
        L = Fraction(1, k)
    elif kind == "exp_poly":
        tex = rf"\frac{{{k}^{{n}}}}{{n{mt}}}"
        shown = rf"\frac{{{k}^{{n+1}}}}{{(n+1){mt}}} \cdot \frac{{n{mt}}}{{{k}^{{n}}}} = {k}\left(\frac{{n}}{{n+1}}\right){mt}"
        L = Fraction(k)
    else:
        k = random.choice([1, 2, 3, 5, 6, 7, 8, 9])  # not 4: L = 1 is inconclusive
        kt ="" if k == 1 else f"{k}^{{n}} \\cdot "
        tex = rf"\frac{{{kt}(n!)^{{2}}}}{{(2n)!}}"
        shown = (rf"\frac{{a_{{n+1}}}}{{a_n}} = {'' if k == 1 else str(k) + r' \cdot '}\frac{{(n+1)^2}}{{(2n+2)(2n+1)}}")
        L = Fraction(k, 4)
    problem = (
        f"For the series $\\sum_{{n=1}}^{{\\infty}} {tex}$, find $L = \\lim_{{n\\to\\infty}} "
        f"\\left|\\frac{{a_{{n+1}}}}{{a_n}}\\right|$ from the ratio test. {_FRACTION_HINT}"
    )
    solution = frac_from(L)
    s = Steps()
    s.step(r"The ratio test compares consecutive terms: $L = \lim_{n\to\infty} \left|\frac{a_{n+1}}{a_n}\right|$.")
    s.step("Write the ratio and cancel common factors.",
           shown if shown.startswith(r"\frac{a_") else rf"\frac{{a_{{n+1}}}}{{a_n}} = {shown}")
    verdict = "converges" if L < 1 else "diverges"
    s.step(f"Take the limit as $n \\to \\infty$. Since $L {'<' if L < 1 else '>'} 1$, the ratio test says the series "
           f"{verdict}.", rf"L = {_ftex(L)}")
    s.answer(solution)
    return problem, solution, s.done(), accept.value(L, var="L")[1:]


# ------------------------------------------------------------------------------------------
# 6. Radius and interval of convergence (AP 10.13)
# ------------------------------------------------------------------------------------------

# Each family: how the coefficient looks, and what happens at x = c + k / x = c - k.
_ENDPOINTS = {
    "harmonic": (False, True,
                 (r"\sum \frac{1}{n}", "the harmonic series, which diverges"),
                 (r"\sum \frac{(-1)^n}{n}", "the alternating harmonic series, which converges by the alternating series test")),
    "n": (False, False,
          (r"\sum n", "divergent by the nth-term test"),
          (r"\sum (-1)^n n", "divergent by the nth-term test")),
    "square": (True, True,
               (r"\sum \frac{1}{n^2}", "a p-series with $p = 2 > 1$, which converges"),
               (r"\sum \frac{(-1)^n}{n^2}", "absolutely convergent, since $\\sum \\frac{1}{n^2}$ converges")),
    "alt_harmonic": (True, False,
                     (r"\sum \frac{(-1)^n}{n}", "the alternating harmonic series, which converges by the alternating series test"),
                     (r"\sum \frac{1}{n}", "the harmonic series, which diverges")),
    "sqrt": (False, True,
             (r"\sum \frac{1}{\sqrt{n}}", "a p-series with $p = \\frac{1}{2} \\le 1$, which diverges"),
             (r"\sum \frac{(-1)^n}{\sqrt{n}}", "convergent by the alternating series test")),
}


def _power_series(c, k, kind):
    """(LaTeX term, start index) of a power series centered at c."""
    xc = f"{_shift(c)}^{{n}}"
    kn = "" if k == 1 else f"{k}^{{n}}"
    def over(den_pieces, top=xc):
        den = r" \cdot ".join(p for p in den_pieces if p)
        return rf"\frac{{{top}}}{{{den}}}" if den else top
    if kind == "harmonic":
        return over(["n", kn]), 1
    if kind == "n":
        return over([kn], f"n{xc}"), 1
    if kind == "square":
        return over(["n^{2}", kn]), 1
    if kind == "alt_harmonic":
        return over(["n", kn], f"(-1)^{{n}}{xc}"), 1
    if kind == "sqrt":
        return over([r"\sqrt{n}", kn]), 1
    if kind == "factorial":
        return over(["n!"]), 0
    return f"n!\\,{xc}", 0  # "zero"


@register
@with_variants
def calc_radius_of_convergence(max_c=5, max_k=5):
    r"""Radius and Interval of Convergence

    The radius of convergence $R$ of a power series in $(x - c)$, by the ratio
    test: $R = k$, $\infty$ (for $(x-c)^n/n!$) or $0$ (for $n!(x-c)^n$).
    Variant: the interval of convergence, with both endpoints checked.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Find the radius of convergence of $\sum_{n=1}^{\infty} \frac{(x-2)^{n}}{n \cdot 3^{n}}$. | $3$ |
    """
    c, k = random.randint(-max_c, max_c), random.randint(1, max_k)
    kind = random.choice(list(_ENDPOINTS) + ["factorial", "zero"])
    tex, start = _power_series(c, k, kind)
    problem = (
        f"Find the radius of convergence $R$ of the power series $\\sum_{{n={start}}}^{{\\infty}} {tex}$. "
        "Type inf if the series converges for every x."
    )
    s = Steps()
    s.step(r"Use the ratio test: the series converges where $\lim_{n\to\infty} \left|\frac{a_{n+1}}{a_n}\right| < 1$.")
    if kind == "factorial":
        s.step("Simplify the ratio of consecutive terms.",
               rf"\left|\frac{{a_{{n+1}}}}{{a_n}}\right| = \frac{{{_abs_shift(c)}}}{{n+1}} \to 0")
        s.step("The limit is $0 < 1$ for every $x$, so the series converges everywhere: $R = \\infty$.")
        forms = accept.words(*accept.infinite(1), "R = inf", "R = infinity", "R = ∞", "R = oo")
    elif kind == "zero":
        s.step("Simplify the ratio of consecutive terms.",
               rf"\left|\frac{{a_{{n+1}}}}{{a_n}}\right| = (n+1){_abs_shift(c)}")
        s.step(f"This grows without bound unless $x = {c}$, so the series converges only at its center: $R = 0$.")
        forms = accept.value(0, var="R")
    else:
        s.step("Simplify the ratio of consecutive terms; the factors in $n$ approach $1$.",
               rf"\lim_{{n\to\infty}} \left|\frac{{a_{{n+1}}}}{{a_n}}\right| = {_ratio_abs(c, k)}")
        s.step("Set the limit less than $1$.", rf"{_ratio_abs(c, k)} < 1 \Rightarrow {_abs_shift(c)} < {k}")
        forms = accept.value(k, var="R")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_radius_of_convergence.variant("interval")
def _radius_interval(max_c=5, max_k=5):
    """The interval of convergence, testing each endpoint."""
    c, k = random.randint(-max_c, max_c), random.randint(1, max_k)
    kind = random.choice(list(_ENDPOINTS) + ["factorial"])
    tex, start = _power_series(c, k, kind)
    problem = (
        f"Find the interval of convergence of the power series $\\sum_{{n={start}}}^{{\\infty}} {tex}$. "
        f"{_INTERVAL_HINT} Type all real numbers if it converges for every x."
    )
    s = Steps()
    s.step(r"Use the ratio test: the series converges where $\lim_{n\to\infty} \left|\frac{a_{n+1}}{a_n}\right| < 1$.")
    if kind == "factorial":
        s.step("Simplify the ratio of consecutive terms.",
               rf"\left|\frac{{a_{{n+1}}}}{{a_n}}\right| = \frac{{{_abs_shift(c)}}}{{n+1}} \to 0")
        s.step("The limit is $0 < 1$ for every $x$, so the series converges for all real numbers.")
        forms = accept.words(*accept.interval(None, None), "all reals", "all real x", "(-∞, ∞)")
        s.answer(forms[0])
        return problem, forms[0], s.done(), forms[1:]
    right_closed, left_closed, (rt, rw), (lt, lw) = _ENDPOINTS[kind]
    lo, hi = c - k, c + k
    s.step("Simplify the limit and solve for where it is less than $1$.",
           rf"{_ratio_abs(c, k)} < 1 \Rightarrow {lo} < x < {hi}")
    s.step(f"Check the right endpoint $x = {hi}$: the series becomes ${rt}$, {rw}.")
    s.step(f"Check the left endpoint $x = {lo}$: the series becomes ${lt}$, {lw}.")
    forms = accept.interval(lo, hi, lo_closed=left_closed, hi_closed=right_closed)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ------------------------------------------------------------------------------------------
# 7. Series error bounds (AP 10.10, 10.12)
# ------------------------------------------------------------------------------------------

def _alt_family():
    """(b(i) LaTeX for an index i, b(n) exact, N range) for an alternating series sum (-1)^(n+1) b_n."""
    kind = random.choice(["square", "cube", "factorial", "geometric", "n_geometric", "odd"])
    if kind == "square":
        k = random.randint(1, 5)
        return (lambda i: _num_over(k, f"{i}^{{2}}")), (lambda n: Fraction(k, n * n)), (3, 9)
    if kind == "cube":
        return (lambda i: _num_over(1, f"{i}^{{3}}")), (lambda n: Fraction(1, n ** 3)), (2, 6)
    if kind == "factorial":
        return (lambda i: _num_over(1, f"{i}!")), (lambda n: Fraction(1, math.factorial(n))), (3, 6)
    if kind == "geometric":
        q = random.randint(2, 4)
        return (lambda i: _num_over(1, f"{q}^{{{i}}}")), (lambda n: Fraction(1, q ** n)), (3, 6)
    if kind == "n_geometric":
        return (lambda i: _num_over(1, rf"{i} \cdot 2^{{{i}}}")), (lambda n: Fraction(1, n * 2 ** n)), (3, 6)
    return (lambda i: _num_over(1, f"2{i} + 1" if i == "n" else rf"2 \cdot {i} + 1")), \
        (lambda n: Fraction(1, 2 * n + 1)), (3, 9)


@register
@with_variants
def calc_series_error_bound():
    r"""Series Error Bounds

    Alternating series error bound: approximating the sum by its first $N$
    terms is off by at most the first omitted term. Variants: the number of
    terms needed for a given accuracy, and the Lagrange error bound for a
    Maclaurin polynomial of $e^x$, $\sin x$ or $\cos x$.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | $S = \sum_{n=1}^{\infty} \frac{(-1)^{n+1}}{n^2}$ is approximated by its first $4$ terms. Bound the error. | $1/25$ |
    """
    while True:
        b_of, b, (lo, hi) = _alt_family()
        N = random.randint(lo, hi)
        bound = b(N + 1)
        if bound.denominator <= _MAX_DENOMINATOR:
            break
    b_tex = b_of("n")
    series = rf"\sum_{{n=1}}^{{\infty}} (-1)^{{n+1}} {b_tex}"
    problem = (
        f"The sum $S$ of the series ${series}$ is approximated by $S_{{{N}}}$, the sum of its first ${N}$ terms. "
        f"Use the alternating series error bound to find the maximum possible error $|S - S_{{{N}}}|$. {_FRACTION_HINT}"
    )
    solution = frac_from(bound)
    s = Steps()
    s.step(f"The series alternates and $b_n = {b_tex}$ is positive, decreasing, and approaches $0$, so the "
           "alternating series error bound applies.")
    s.formula("The error after the first $N$ terms is at most the first omitted term, which",
              r"|S - S_{N}| \le b_{N+1}")
    s.substitute(rf"|S - S_{{{N}}}| \le b_{{{N + 1}}} = {b_of(N + 1)} = {_ftex(bound)}",
                 text=f"Here the first omitted term is term ${N + 1}$.")
    s.answer(solution)
    return problem, solution, s.done(), []


@calc_series_error_bound.variant("terms_needed")
def _error_terms_needed():
    """Smallest N whose alternating-series bound b_{N+1} is below a tolerance."""
    while True:
        b_of, b, _ = _alt_family()
        b_tex = b_of("n")
        tol = random.choice([Fraction(1, 10), Fraction(1, 20), Fraction(1, 100), Fraction(1, 200), Fraction(1, 1000)])
        N = next(n for n in range(0, 2000) if b(n + 1) < tol)
        if 2 <= N <= 60 and all(b(m) != tol for m in range(1, N + 3)):
            break
    tol_text = num(tol)
    series = rf"\sum_{{n=1}}^{{\infty}} (-1)^{{n+1}} {b_tex}"
    problem = (
        f"The sum $S$ of the series ${series}$ is approximated by $S_N$, the sum of its first $N$ terms. "
        f"What is the smallest $N$ for which the alternating series error bound guarantees $|S - S_N| < {tol_text}$?"
    )
    s = Steps()
    s.formula("By the alternating series error bound, the error after $N$ terms",
              r"|S - S_N| \le b_{N+1}")
    s.step(f"So we need the first omitted term $b_{{N+1}} = {b_of('(N+1)')}$ to be less than ${tol_text}$.")
    s.step("Check the terms around the cutoff.",
           rf"b_{{{N}}} = {_ftex(b(N))} \ge {tol_text}, \quad b_{{{N + 1}}} = {_ftex(b(N + 1))} < {tol_text}")
    s.step(f"The first omitted term must be term ${N + 1}$, so we need $N = {N}$ terms.")
    s.answer(str(N))
    return problem, str(N), s.done(), accept.value(N, var="N")[1:]


# Keep answers short: no fraction with a denominator above this.
_MAX_DENOMINATOR = 2000

_ORDINAL = {2: "second", 3: "third", 4: "fourth", 5: "fifth"}


@calc_series_error_bound.variant("lagrange")
def _error_lagrange():
    """Lagrange bound M |x|^(n+1) / (n+1)! for a Maclaurin polynomial of e^x, sin x, cos x."""
    while True:
        fn = random.choice(["e", "sin", "cos"])
        n = random.randint(2, 5)
        x = random.choice([Fraction(1, 5), Fraction(1, 2), Fraction(1), Fraction(1)])
        # e^t <= 2 on [0, 1/2] and e^t <= 3 on [0, 1]; sin and cos derivatives are bounded by 1.
        M = (3 if x > Fraction(1, 2) else 2) if fn == "e" else 1
        bound = M * x ** (n + 1) / math.factorial(n + 1)
        if bound.denominator <= _MAX_DENOMINATOR:
            break
    f_tex = "e^{x}" if fn == "e" else rf"\{fn} x"
    xt = num(x)
    if fn == "e":
        given = f"$|f^{{({n + 1})}}(t)| = e^t \\le {M}$ for $0 \\le t \\le {xt}$"
    else:
        given = f"$|f^{{({n + 1})}}(t)| \\le 1$ for all $t$"
    problem = (
        f"Let $P_{n}(x)$ be the {_ORDINAL[n]}-degree Maclaurin polynomial for $f(x) = {f_tex}$. Given that {given}, "
        f"use the Lagrange error bound to find an upper bound for $|f({xt}) - P_{n}({xt})|$. {_FRACTION_HINT}"
    )
    solution = frac_from(bound)
    s = Steps()
    s.formula("The Lagrange error bound for a degree-$n$ Maclaurin polynomial",
              r"|f(x) - P_n(x)| \le \frac{M}{(n+1)!}|x|^{n+1}")
    s.step(f"Here $n = {n}$, $x = {xt}$, and $M = {M}$ bounds $|f^{{({n + 1})}}|$ between $0$ and ${xt}$.")
    s.substitute(rf"\frac{{{M}}}{{{n + 1}!}} \left({_ftex(x)}\right)^{{{n + 1}}} = \frac{{{M}}}{{{math.factorial(n + 1)}}} \cdot "
                 rf"{_ftex(x ** (n + 1))} = {_ftex(bound)}")
    s.answer(solution)
    return problem, solution, s.done(), []
