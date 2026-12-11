"""AP-exam-style variants for AP Calculus integrals, differential equations and the BC units.

Each function attaches to its topic's dispatcher with ``@gen.ap_variant("ap_...")``
and asks the topic's concept the way the AP exam does: "selected values"
tables, graphs described in words, contexts with units and a stated domain,
calculator-active answers correct to three decimal places, abstract-function
items. AP-style variants are served most often (see ``_variants.AP_SHARE``).
They follow the hard constraints in docs/generator-variations.md.
"""
import math
import random
from fractions import Fraction

from . import _accept as accept
from . import calculus as calc
from . import calculus_bc as bc
from . import calculus_integrals as ci
from ._format import frac_from, num
from ._steps import Steps, paren, tex_frac
from .calculus import _at, _coef, _ftex, _join, _poly_add, _poly_eval, _poly_mul, _poly_tex
from .calculus_limits import _table

_FRACTION = "Express your answer as a fraction in the form a/b, or an integer."
_ROUND = "Round your answer to the nearest thousandth."
_ROUNDED = "Rounded to the nearest thousandth, the answer is"
_EXACT_DECIMAL = "Give the exact value of the approximation as a decimal or an integer."
_UNION = "Answer in interval notation, such as (a, b), using U for a union of intervals."


def _nonzero(lo, hi):
    return random.choice([i for i in range(lo, hi + 1) if i != 0])


def _expr(terms):
    """Signed LaTeX sum of ``(coefficient, body)`` terms, skipping zero coefficients."""
    return _join([_coef(c, body) for c, body in terms if c != 0])


def _integrate(poly):
    """The antiderivative (constant 0) of a poly dict, with exact coefficients."""
    return {e + 1: Fraction(c) / (e + 1) for e, c in poly.items() if c}


def _definite(poly, a, b):
    anti = _integrate(poly)
    return _poly_eval(anti, Fraction(b)) - _poly_eval(anti, Fraction(a))


def _simpson(f, a, b, n=2000):
    """Composite Simpson's rule: the "calculator" behind calculator-active answers."""
    h = (b - a) / n
    total = f(a) + f(b)
    for i in range(1, n):
        total += f(a + i * h) * (4 if i % 2 else 2)
    return total * h / 3


def _points(pts):
    return ", ".join(f"$({x}, {y})$" for x, y in pts)


def _shift(var, c):
    """``x - c`` as LaTeX or text: ``x + 2`` for c = -2, ``x`` for c = 0."""
    if c == 0:
        return var
    return f"{var} - {_ftex(c)}" if c > 0 else f"{var} + {_ftex(-c)}"


def _segments(lo_x=(-3, 0), gaps=(1, 3), count=(3, 5), ys=(-4, 5)):
    """Vertices of a piecewise-linear graph: integer coordinates, no horizontal segment."""
    x = random.randint(*lo_x)
    pts = [(x, random.randint(*ys))]
    for _ in range(random.randint(*count) - 1):
        x += random.randint(*gaps)
        y = random.choice([v for v in range(ys[0], ys[1] + 1) if v != pts[-1][1]])
        pts.append((x, y))
    return pts


def _neg(poly):
    return {e: -c for e, c in poly.items()}


# ===================== Definite integrals: accumulation of a rate =====================

_TANKS = [("tank", "water", "liters", "minute"), ("storage tank", "oil", "gallons", "hour"),
          ("reservoir", "water", "thousand gallons", "hour")]


@calc.calc_definite_integral_poly.ap_variant("ap_rate_in_tank")
def _ap_rate_in_tank():
    """Amount at time T = starting amount plus (or minus) the integral of the rate."""
    T = random.randint(2, 5)
    a, b, c = random.randint(0, 2), random.randint(0, 4), random.randint(1, 9)
    if a == b == 0:
        b = random.randint(1, 4)
    rate = {2: 3 * a, 1: 2 * b, 0: c}
    anti = {3: a, 2: b, 1: c}
    change = a * T ** 3 + b * T ** 2 + c * T
    container, stuff, unit, per = random.choice(_TANKS)
    draining = random.random() < 0.4
    if draining:
        start = 10 * random.randint(change // 10 + 2, change // 10 + 15)
        amount = start - change
    else:
        start = 10 * random.randint(1, 30)
        amount = start + change
    verb = "drains out of" if draining else "is pumped into"
    problem = (
        f"{stuff.capitalize()} {verb} a {container} at a rate modeled by $r(t) = {_poly_tex(rate, 't')}$ {unit} "
        f"per {per}, for $0 \\le t \\le {T}$, where $t$ is measured in {per}s. At time $t = 0$, the {container} "
        f"contains ${start}$ {unit} of {stuff}. How many {unit} of {stuff} are in the {container} at time $t = {T}$?"
    )
    sign = "-" if draining else "+"
    s = Steps()
    s.step("The net change in an amount over an interval is the definite integral of its rate of change.",
           rf"A({T}) = {start} {sign} \int_0^{{{T}}} r(t)\,dt")
    s.step("Integrate with the power rule and evaluate by the Fundamental Theorem of Calculus.",
           rf"\int_0^{{{T}}} \left({_poly_tex(rate, 't')}\right)dt = \left[{_poly_tex(anti, 't')}\right]_0^{{{T}}} = {change}")
    s.step("Subtract the amount that drained out." if draining else "Add the amount pumped in.",
           rf"A({T}) = {start} {sign} {change} = {amount}")
    s.answer(str(amount))
    return problem, str(amount), s.done()


# ===================== Antiderivatives: from f'' back to f =====================

@calc.calc_indefinite_integral_poly.ap_variant("ap_from_second_derivative")
def _ap_from_second_derivative():
    """Antidifferentiate twice, fixing a constant with each initial condition."""
    a, b = _nonzero(-3, 3), random.randint(-4, 4)
    c, d = random.randint(-6, 6), random.randint(-9, 9)
    x0 = random.choice([1, -1, 2])
    x1 = random.choice([v for v in (1, 2, 3, -1, -2) if v != x0])
    second = {1: 6 * a, 0: 2 * b}
    first = {2: 3 * a, 1: 2 * b}
    slope = _poly_eval(first, x0) + c
    f = {3: a, 2: b, 1: c, 0: d}
    value = _poly_eval(f, x1)
    problem = (
        f"The function $f$ is twice differentiable, with $f''(x) = {_poly_tex(second)}$, $f'({x0}) = {slope}$ and "
        f"$f(0) = {d}$. What is the value of $f({x1})$?"
    )
    s = Steps()
    s.step("Antidifferentiate $f''$ with the power rule to get $f'$, up to a constant.",
           rf"f'(x) = {_poly_tex(first)} + C_1")
    s.step(f"Use $f'({x0}) = {slope}$ to find $C_1$.",
           rf"{_poly_eval(first, x0)} + C_1 = {slope} \Rightarrow C_1 = {c}")
    s.step(f"Antidifferentiate again; $f(0) = {d}$ makes the new constant ${d}$.",
           rf"f(x) = {_poly_tex(f)}")
    s.step(f"Evaluate at $x = {x1}$.", rf"f({x1}) = {_at(f, x1)}")
    s.answer(str(value))
    return problem, str(value), s.done()


# ===================== u-substitution with an abstract function =====================

@calc.calc_usub_integral.ap_variant("ap_abstract_substitution")
def _ap_abstract_substitution():
    """Given an integral of f, a substitution turns the asked integral into a multiple of it."""
    A = _nonzero(-20, 20)
    s = Steps()
    if random.random() < 0.5:
        p = random.randint(0, 2)
        q = random.randint(p + 1, 4)
        k = random.choice([1, 2, 3, 4, 6])
        lo, hi = p * p, q * q
        problem = (
            f"If $\\int_{{{lo}}}^{{{hi}}} f(u)\\,du = {A}$, what is the value of "
            f"$\\int_{{{p}}}^{{{q}}} {_coef(k, 'x')}\\,f(x^{{2}})\\,dx$? {_FRACTION}"
        )
        factor = Fraction(k, 2)
        s.step(r"Substitute $u = x^2$, so $du = 2x\,dx$ and $x\,dx = \frac{1}{2}\,du$.")
        s.step(f"Change the limits: $x = {p}$ gives $u = {lo}$, and $x = {q}$ gives $u = {hi}$.",
               rf"\int_{{{p}}}^{{{q}}} {_coef(k, 'x')}\,f(x^{{2}})\,dx = {_ftex(factor)}\int_{{{lo}}}^{{{hi}}} f(u)\,du")
    else:
        m = random.randint(2, 4)
        n = random.randint(-3, 3)
        p = random.randint(-1, 2)
        q = random.randint(p + 1, p + 3)
        lo, hi = m * p + n, m * q + n
        inner = _expr([(m, "x"), (n, "")])
        problem = (
            f"If $\\int_{{{lo}}}^{{{hi}}} f(u)\\,du = {A}$, what is the value of "
            f"$\\int_{{{p}}}^{{{q}}} f({inner})\\,dx$? {_FRACTION}"
        )
        factor = Fraction(1, m)
        s.step(f"Substitute $u = {inner}$, so $du = {m}\\,dx$ and $dx = \\frac{{1}}{{{m}}}\\,du$.")
        s.step(f"Change the limits: $x = {p}$ gives $u = {lo}$, and $x = {q}$ gives $u = {hi}$.",
               rf"\int_{{{p}}}^{{{q}}} f({inner})\,dx = \frac{{1}}{{{m}}}\int_{{{lo}}}^{{{hi}}} f(u)\,du")
    value = factor * A
    solution = frac_from(value)
    s.step("Use the given value of the integral.", rf"{_ftex(factor)}({A}) = {_ftex(value)}")
    s.answer(solution)
    return problem, solution, s.done()


# ===================== Area of a region bounded by two curves and the y-axis =====================

@calc.calc_area_between_curves.ap_variant("ap_region_and_y_axis")
def _ap_region_and_y_axis():
    """Region R in the first quadrant bounded by f, g and the y-axis: find where they meet, then integrate."""
    k = random.randint(1, 3)
    m, c = random.randint(0, 4), random.randint(0, 4)
    if m == c == 0:
        m = random.randint(1, 4)
    A = k * k + m * k + c
    f_tex = _expr([(A, ""), (-1, "x^{2}")])
    g_tex = _expr([(m, "x"), (c, "")])
    diff = {2: -1, 1: -m, 0: A - c}
    area = _definite(diff, 0, k)
    problem = (
        f"Let $R$ be the region in the first quadrant bounded by the graphs of $f(x) = {f_tex}$ and "
        f"$g(x) = {g_tex}$ and the $y$-axis. What is the area of $R$? {_FRACTION}"
    )
    solution = frac_from(area)
    s = Steps()
    s.step("Find where the graphs meet in the first quadrant by setting $f(x) = g(x)$.",
           rf"{_expr([(1, 'x^{2}'), (m, 'x'), (c - A, '')])} = 0 \Rightarrow (x - {k})(x + {k + m}) = 0 "
           rf"\Rightarrow x = {k}")
    s.step(f"On $[0, {k}]$ the graph of $f$ is above the graph of $g$, so the area is the integral of $f(x) - g(x)$.",
           rf"\int_0^{{{k}}} \left({_poly_tex(diff)}\right)dx")
    s.step("Integrate with the power rule and evaluate.",
           rf"\left[{_poly_tex(_integrate(diff))}\right]_0^{{{k}}} = {_ftex(area)}")
    s.answer(solution)
    return problem, solution, s.done()


# ===================== Average value from a piecewise-linear graph =====================

@calc.calc_average_value.ap_variant("ap_piecewise_linear_graph")
def _ap_average_piecewise():
    """Average value = (1/(b - a)) times the integral, read off as signed trapezoid areas."""
    pts = _segments(lo_x=(-2, 1), gaps=(1, 3), count=(3, 5), ys=(-4, 6))
    a, b = pts[0][0], pts[-1][0]
    pieces = [Fraction((x1 - x0) * (y0 + y1), 2) for (x0, y0), (x1, y1) in zip(pts, pts[1:])]
    total = sum(pieces)
    avg = total / (b - a)
    problem = (
        f"The graph of the continuous function $f$ on the closed interval $[{a}, {b}]$ is piecewise linear, "
        f"consisting of line segments joining the points {_points(pts)}. What is the average value of $f$ on "
        f"$[{a}, {b}]$? {_FRACTION}"
    )
    solution = frac_from(avg)
    s = Steps()
    s.formula("The average value of $f$ on $[a, b]$", r"f_{\text{avg}} = \frac{1}{b - a}\int_a^b f(x)\,dx")
    s.step("On each segment the integral is a trapezoid's signed area: the width times the average of the "
           "two endpoint heights.",
           rf"\int_{{{a}}}^{{{b}}} f(x)\,dx = " + " + ".join(paren(_ftex(p)) for p in pieces) + f" = {_ftex(total)}")
    s.step(f"Divide by the length of the interval, ${b} - {paren(a)} = {b - a}$.",
           rf"f_{{\text{{avg}}}} = \frac{{1}}{{{b - a}}}\left({_ftex(total)}\right) = {_ftex(avg)}")
    s.answer(solution)
    return problem, solution, s.done()


# ===================== Midpoint Riemann sum from a table, with units =====================

@calc.calc_riemann_sum.ap_variant("ap_midpoint_from_table")
def _ap_midpoint_table():
    """Three equal subintervals; the midpoints' values are in the table among extra values."""
    w = random.choice([2, 4, 6])
    end = 3 * w
    ts = [0, w // 2, w, 3 * w // 2, 5 * w // 2, end]
    values = [random.randint(4, 40) for _ in ts]
    rate = dict(zip(ts, values))
    mids = [w // 2, 3 * w // 2, 5 * w // 2]
    total = w * sum(rate[m] for m in mids)
    problem = (
        f"Rainwater flows into a drainpipe at a rate of $R(t)$ cubic feet per hour, where $R$ is continuous and "
        f"$t$ is measured in hours for $0 \\le t \\le {end}$. Selected values of $R(t)$ are given in the table. "
        f"Using a midpoint Riemann sum with three subintervals of equal length, approximate "
        f"$\\int_0^{{{end}}} R(t)\\,dt$. ${_table('t', ts, 'R(t)', values)}$"
    )
    s = Steps()
    s.step(f"Three equal subintervals of $[0, {end}]$ have width ${w}$: $[0, {w}]$, $[{w}, {2 * w}]$ and "
           f"$[{2 * w}, {end}]$. Their midpoints are $t = {mids[0]}, {mids[1]}, {mids[2]}$.")
    s.step("A midpoint sum adds each width times the rate at that subinterval's midpoint.",
           rf"{w}\,R({mids[0]}) + {w}\,R({mids[1]}) + {w}\,R({mids[2]}) = "
           rf"{w}({rate[mids[0]]} + {rate[mids[1]]} + {rate[mids[2]]}) = {total}")
    s.answer(str(total))
    return problem, str(total), s.done()


# ===================== Particle motion: total distance traveled =====================

@calc.calc_particle_motion.ap_variant("ap_total_distance_traveled")
def _ap_total_distance():
    """Total distance is the integral of |v|: split where v changes sign."""
    r1 = random.choice([0, 1])
    r2 = r1 + random.randint(1, 3)
    T = r2 + random.randint(1, 2)
    c = _nonzero(-3, 3)
    v = {2: c, 1: -c * (r1 + r2), 0: c * r1 * r2}
    breaks = [0] + ([r1] if r1 > 0 else []) + [r2, T]
    spans = list(zip(breaks, breaks[1:]))
    parts = [_definite(v, lo, hi) for lo, hi in spans]
    distance = sum(abs(p) for p in parts)
    problem = (
        f"A particle moves along the $x$-axis so that its velocity at time $t$, for $0 \\le t \\le {T}$, is given "
        f"by $v(t) = {_poly_tex(v, 't')}$, where $t$ is measured in seconds and $v(t)$ in meters per second. "
        f"What is the total distance traveled by the particle over the time interval $0 \\le t \\le {T}$? {_FRACTION}"
    )
    solution = frac_from(distance)
    factored = (_coef(c, "t") if r1 == 0 else _coef(c, f"(t - {r1})")) + f"(t - {r2})"
    zeros = f"t = {r2}" if r1 == 0 else f"t = {r1}, \\ t = {r2}"
    s = Steps()
    s.step("Total distance traveled is the integral of the speed $|v(t)|$, so find where $v$ changes sign.",
           rf"v(t) = {factored} = 0 \Rightarrow {zeros}")
    s.step(f"Integrate $v$ on each interval where its sign doesn't change, using the antiderivative "
           f"${_poly_tex(_integrate(v), 't')}$.",
           r",\quad ".join(rf"\int_{{{lo}}}^{{{hi}}} v(t)\,dt = {_ftex(p)}" for (lo, hi), p in zip(spans, parts)))
    s.step("Add the absolute values of these displacements.",
           " + ".join(_ftex(abs(p)) for p in parts) + f" = {_ftex(distance)}")
    s.answer(solution)
    return problem, solution, s.done()


# ===================== Volume with known cross sections =====================

@calc.calc_volume_revolution.ap_variant("ap_known_cross_sections")
def _ap_cross_sections():
    """Semicircle or equilateral-triangle cross sections over R: V = integral of the cross-section area."""
    a, b = random.choice([1, 2]), random.randint(2, 5)
    f = {2: -a, 1: a * b}
    integral = Fraction(a * a * b ** 5, 30)
    if random.random() < 0.5:
        shape = "semicircles with diameters"
        area_rule = (r"A semicircle with diameter $d$ has area $\frac{1}{2}\pi\left(\frac{d}{2}\right)^2 = "
                     r"\frac{\pi}{8}d^2$.")
        factor_tex, exact_tex = r"\frac{\pi}{8}", rf"{_ftex(integral / 8)}\pi"
        volume = math.pi * integral / 8
    else:
        shape = "equilateral triangles with sides"
        area_rule = r"An equilateral triangle with side $d$ has area $\frac{\sqrt{3}}{4}d^2$."
        factor_tex, exact_tex = r"\frac{\sqrt{3}}{4}", rf"{_ftex(integral / 4)}\sqrt{{3}}"
        volume = math.sqrt(3) * integral / 4
    problem = (
        f"Let $R$ be the region in the first quadrant bounded by the graph of $f(x) = {_poly_tex(f)}$ and the "
        f"$x$-axis. Region $R$ is the base of a solid whose cross sections perpendicular to the $x$-axis are "
        f"{shape} in $R$. Find the volume of the solid. {_ROUND}"
    )
    solution = num(volume)
    s = Steps()
    s.step("Find where the graph of $f$ meets the $x$-axis.",
           rf"{_coef(a, 'x')}({b} - x) = 0 \Rightarrow x = 0, \ x = {b}")
    s.step(area_rule + " Here $d = f(x)$.")
    s.step("The volume is the integral of the cross-sectional area.",
           rf"V = {factor_tex}\int_0^{{{b}}} \left({_poly_tex(f)}\right)^2 dx = {factor_tex}\left({_ftex(integral)}\right) "
           rf"= {exact_tex} \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done(), accept.exact(volume)


# ===================== Integration by parts with a table =====================

@calc.calc_integration_by_parts.ap_variant("ap_parts_from_table")
def _ap_parts_table():
    """The integral of x f'(x) is [x f(x)] minus the integral of f, with f read from a table."""
    a = random.choice([0, 1])
    b = random.randint(a + 2, a + 5)
    extra = random.sample(range(a + 1, b), min(2, b - a - 1))
    xs = sorted([a, b] + extra)
    fx = {x: random.randint(-9, 9) for x in xs}
    K = _nonzero(-15, 20)
    value = b * fx[b] - a * fx[a] - K
    problem = (
        f"The function $f$ is differentiable and $f'$ is continuous. Selected values of $f$ are given in the table "
        f"below. If $\\int_{{{a}}}^{{{b}}} f(x)\\,dx = {K}$, what is the value of "
        f"$\\int_{{{a}}}^{{{b}}} x f'(x)\\,dx$? ${_table('x', xs, 'f(x)', [fx[x] for x in xs])}$"
    )
    s = Steps()
    s.formula("Integration by parts", r"\int u\,dv = uv - \int v\,du")
    s.step(r"Take $u = x$ and $dv = f'(x)\,dx$, so $du = dx$ and $v = f(x)$.",
           rf"\int_{{{a}}}^{{{b}}} x f'(x)\,dx = \Big[x f(x)\Big]_{{{a}}}^{{{b}}} - \int_{{{a}}}^{{{b}}} f(x)\,dx")
    s.substitute(rf"{b}\,f({b}) - {a}\,f({a}) - {paren(K)} = {b}({paren(fx[b])}) - {a}({paren(fx[a])}) - {paren(K)} "
                 rf"= {value}", text="Read $f$ at the limits from the table and substitute.")
    s.answer(str(value))
    return problem, str(value), s.done()


# ===================== Trapezoidal sum: rate data with units =====================

@calc.calc_trapezoidal_rule.ap_variant("ap_tank_rate_table")
def _ap_trapezoid_tank():
    """Amount at the end = starting amount + a trapezoidal estimate of the integral of the rate."""
    gaps = [random.randint(1, 4) for _ in range(4)]
    if len(set(gaps)) == 1:
        gaps[random.randrange(4)] = gaps[0] % 4 + 1
    ts = [0]
    for g in gaps:
        ts.append(ts[-1] + g)
    rates = [random.randint(2, 20) for _ in ts]
    start = 10 * random.randint(2, 30)
    integral = sum(Fraction(g * (r0 + r1), 2) for g, r0, r1 in zip(gaps, rates, rates[1:]))
    total = start + integral
    T = ts[-1]
    problem = (
        f"Water flows into a tank at a rate of $R(t)$ gallons per hour, where $R$ is a differentiable function and "
        f"$t$ is measured in hours. Selected values of $R(t)$ for $0 \\le t \\le {T}$ are given in the table. At time "
        f"$t = 0$ the tank contains ${start}$ gallons of water. Using a trapezoidal sum with the four subintervals "
        f"indicated by the data in the table, approximate the amount of water in the tank at time $t = {T}$. "
        f"{_EXACT_DECIMAL} ${_table('t', ts, 'R(t)', rates)}$"
    )
    solution = num(total)
    s = Steps()
    s.step("The amount at the end is the starting amount plus the integral of the rate.",
           rf"A({T}) = {start} + \int_0^{{{T}}} R(t)\,dt")
    s.step("A trapezoidal sum adds, for each subinterval, its width times the average of the rates at its ends. "
           "Here the widths are unequal.",
           " + ".join(rf"{g}\cdot\frac{{{r0} + {r1}}}{{2}}" for g, r0, r1 in zip(gaps, rates, rates[1:]))
           + f" = {num(integral)}")
    s.step("Add the starting amount.", rf"{start} + {num(integral)} = {solution}")
    s.answer(solution)
    return problem, solution, s.done()


# ===================== Separable differential equation: a particular solution =====================

@calc.calc_separable_ode.ap_variant("ap_particular_solution")
def _ap_particular_solution():
    """dy/dx = (ax + b)/y^n with f(0) = y0: separate, integrate, use the condition, then evaluate."""
    for _ in range(100):
        n = random.choice([1, 2])
        a, b = _nonzero(-3, 4), random.randint(-3, 4)
        y0 = random.randint(1, 3)
        x1 = random.choice([1, 2, -1])
        Q = {2: Fraction((n + 1) * a, 2), 1: (n + 1) * b, 0: y0 ** (n + 1)}
        lo, hi = min(0, x1), max(0, x1)
        # The solution must stay away from y = 0 (where dy/dx is undefined) all the way to x1.
        if all(_poly_eval(Q, lo + Fraction(i, 40) * (hi - lo)) > Fraction(1, 2) for i in range(41)):
            break
    else:
        n, a, b, y0, x1 = 2, 1, 1, 2, 1
        Q = {2: Fraction(3, 2), 1: 3, 0: 8}
    at_x1 = _poly_eval(Q, Fraction(x1))
    value = float(at_x1) ** (1 / (n + 1))
    g_tex = _expr([(a, "x"), (b, "")])
    ypow = "y" if n == 1 else "y^{2}"
    problem = (
        f"Consider the differential equation $\\frac{{dy}}{{dx}} = \\frac{{{g_tex}}}{{{ypow}}}$. Let $y = f(x)$ be "
        f"the particular solution to the differential equation with the initial condition $f(0) = {y0}$. "
        f"Find $f({x1})$. {_ROUND}"
    )
    solution = num(value)
    root = r"\sqrt" if n == 1 else r"\sqrt[3]"
    s = Steps()
    s.step("Separate the variables.", rf"{ypow}\,dy = \left({g_tex}\right)dx")
    s.step("Integrate both sides.",
           rf"\frac{{y^{{{n + 1}}}}}{{{n + 1}}} = {_poly_tex(_integrate({1: a, 0: b}))} + C")
    s.step(f"Use $f(0) = {y0}$ to find $C$.",
           rf"C = \frac{{{y0}^{{{n + 1}}}}}{{{n + 1}}} = {_ftex(Fraction(y0 ** (n + 1), n + 1))}")
    s.step("Solve for $y$ (taking the positive root, since $f(0) > 0$) and substitute.",
           rf"f(x) = {root}{{{_poly_tex(Q)}}} \Rightarrow f({x1}) = {root}{{{_ftex(at_x1)}}} \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


# ===================== Concavity of f from the graph of f' =====================

def _runs(pts, want):
    """Maximal x-intervals where the piecewise-linear graph through `pts` has slope sign `want`."""
    runs = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if (y1 - y0 > 0) == (want > 0):
            if runs and runs[-1][1] == x0:
                runs[-1] = (runs[-1][0], x1)
            else:
                runs.append((x0, x1))
    return runs


@calc.calc_concavity_interval.ap_variant("ap_from_derivative_graph")
def _ap_concavity_from_fprime():
    """f is concave down where f' decreases, which a piecewise-linear graph of f' shows segment by segment."""
    for _ in range(100):
        pts = _segments()
        word = random.choice(["down", "up"])
        runs = _runs(pts, -1 if word == "down" else 1)
        if runs:
            break
    a, b = pts[0][0], pts[-1][0]
    forms = accept.union(runs, either_ends=True)
    problem = (
        f"The function $f$ is defined on the closed interval $[{a}, {b}]$. The graph of its derivative $f'$ is "
        f"piecewise linear, consisting of line segments joining the points {_points(pts)}. On what open interval "
        f"or intervals is the graph of $f$ concave {word}? {_UNION}"
    )
    slopes = [Fraction(y1 - y0, x1 - x0) for (x0, y0), (x1, y1) in zip(pts, pts[1:])]
    sign, trend = ("negative", "decreasing") if word == "down" else ("positive", "increasing")
    s = Steps()
    s.step(f"The graph of $f$ is concave {word} where $f''$ is {sign}, that is, where $f'$ is {trend}.")
    s.step("Find the slope of the graph of $f'$ on each segment.",
           r",\quad ".join(rf"[{x0}, {x1}]: {_ftex(m)}" for ((x0, _), (x1, _)), m in zip(zip(pts, pts[1:]), slopes)))
    s.step(f"The slope is {sign} on " + " and ".join(f"$({lo}, {hi})$" for lo, hi in runs) + ".")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ===================== Taylor coefficient from a table of derivatives =====================

@calc.calc_taylor_coefficient.ap_variant("ap_derivative_table")
def _ap_taylor_table():
    """The coefficient of (x - c)^n is f^(n)(c)/n!, with the derivatives read from a table."""
    c = random.choice([1, 2, 3, -1, -2])
    n = random.choice([2, 3])
    values = [random.randint(-9, 9) for _ in range(4)]
    if values[n] == 0:
        values[n] = _nonzero(-9, 9)
    coef = Fraction(values[n], math.factorial(n))
    problem = (
        f"The function $f$ has derivatives of all orders for all real numbers. The table gives the values of $f$ "
        f"and its first three derivatives at $x = {c}$, where $f^{{(0)}} = f$. What is the coefficient of "
        f"$({_shift('x', c)})^{{{n}}}$ in the Taylor series for $f$ about $x = {c}$? {_FRACTION} "
        f"${_table('n', [0, 1, 2, 3], f'f^{{(n)}}({c})', values)}$"
    )
    solution = frac_from(coef)
    s = Steps()
    s.formula(f"In the Taylor series about $x = {c}$, the coefficient of $({_shift('x', c)})^n$",
              rf"\frac{{f^{{(n)}}({c})}}{{n!}}")
    s.step(f"Read $f^{{({n})}}({c}) = {values[n]}$ from the table and divide by ${n}! = {math.factorial(n)}$.",
           rf"\frac{{f^{{({n})}}({c})}}{{{n}!}} = {tex_frac(values[n], math.factorial(n))}"
           + ("" if tex_frac(values[n], math.factorial(n)) == _ftex(coef) else f" = {_ftex(coef)}"))
    s.answer(solution)
    return problem, solution, s.done()


# ===================== FTC: g(x) = integral of f, with f's graph in words =====================

@ci.calc_ftc_derivative.ap_variant("ap_graph_of_integrand")
def _ap_ftc_graph():
    """g' = f and g'' = f', read from a piecewise-linear graph of f at a point inside a segment."""
    pts = _segments(lo_x=(-3, 0), gaps=(2, 4), count=(3, 4), ys=(-4, 5))
    start = random.choice([p[0] for p in pts[:-1]])
    i = random.randrange(len(pts) - 1)
    (x0, y0), (x1, y1) = pts[i], pts[i + 1]
    c = random.randint(x0 + 1, x1 - 1)
    slope = Fraction(y1 - y0, x1 - x0)
    second = random.random() < 0.5
    value = slope if second else y0 + slope * (c - x0)
    asked = "g''" if second else "g'"
    problem = (
        f"Let $f$ be a continuous function defined on the closed interval $[{pts[0][0]}, {pts[-1][0]}]$. The graph "
        f"of $f$ is piecewise linear, consisting of line segments joining the points {_points(pts)}. Let $g$ be the "
        f"function given by $g(x) = \\int_{{{start}}}^{{x}} f(t)\\,dt$. Find ${asked}({c})$. {_FRACTION}"
    )
    solution = frac_from(value)
    s = Steps()
    s.step("By the Fundamental Theorem of Calculus, $g'(x) = f(x)$" + (", so $g''(x) = f'(x)$." if second else "."))
    s.step(f"$x = {c}$ lies on the segment from $({x0}, {y0})$ to $({x1}, {y1})$, whose slope is:",
           rf"\frac{{{y1} - {paren(y0)}}}{{{x1} - {paren(x0)}}} = {_ftex(slope)}")
    if second:
        s.step(f"So $g''({c}) = f'({c})$ is that slope.", rf"g''({c}) = {_ftex(slope)}")
    else:
        s.step("Follow the segment from its left end to find $f$ there.",
               rf"g'({c}) = f({c}) = {y0} + {paren(_ftex(slope))}({c} - {paren(x0)}) = {_ftex(value)}")
    s.answer(solution)
    return problem, solution, s.done()


# ===================== Partial fractions: pick the antiderivative =====================

def _ln_terms(terms):
    """Plain-text ``2ln|x - 3| - ln|x + 1| + C`` from ``(coefficient, root)`` pairs."""
    out = ""
    for coef, r in terms:
        mag = abs(coef)
        body = ("" if mag == 1 else str(mag)) + f"ln|{_shift('x', r)}|"
        if not out:
            out = ("-" if coef < 0 else "") + body
        else:
            out += f" - {body}" if coef < 0 else f" + {body}"
    return out + " + C"


def _plain_quadratic(b, c):
    """``x^2 + bx + c`` as plain text: ``x^2 - 2x - 3``."""
    out = "x^2"
    if b:
        mag = "" if abs(b) == 1 else str(abs(b))
        out += f" - {mag}x" if b < 0 else f" + {mag}x"
    if c:
        out += f" - {abs(c)}" if c < 0 else f" + {c}"
    return out


@ci.calc_partial_fractions.ap_variant("ap_choose_antiderivative")
def _ap_partial_fractions_choice():
    """AP multiple choice: which expression is the antiderivative of (mx + n)/((x - p)(x - q))?"""
    for _ in range(200):
        A, B = _nonzero(-4, 4), _nonzero(-4, 4)
        p, q = _nonzero(-4, 4), _nonzero(-4, 4)
        # The distractors (swapped coefficients, flipped roots, a log of the whole denominator)
        # are all wrong exactly when these hold.
        if A != B and A + B != 0 and p != q and p != -q:
            break
    else:
        A, B, p, q = 2, -1, 3, -1
    m, n = A + B, -(A * q + B * p)
    correct = _ln_terms([(A, p), (B, q)])
    half = Fraction(m, 2)
    half_text = str(half) if half.denominator == 1 else f"({frac_from(half)})"
    half_text = {"1": "", "-1": "-"}.get(half_text, half_text)
    options = [correct, _ln_terms([(B, p), (A, q)]), _ln_terms([(A, -p), (B, -q)]),
               f"{half_text}ln|{_plain_quadratic(-(p + q), p * q)}| + C"]
    random.shuffle(options)
    forms = accept.choice(correct, options)
    num_tex = _expr([(m, "x"), (n, "")])
    den_tex = _expr([(1, "x^{2}"), (-(p + q), "x"), (p * q, "")])
    problem = f"Which of the following is $\\int \\frac{{{num_tex}}}{{{den_tex}}}\\,dx$?"
    s = Steps()
    s.step("Factor the denominator and split the integrand into partial fractions.",
           rf"\frac{{{num_tex}}}{{({_shift('x', p)})({_shift('x', q)})}} = \frac{{A}}{{{_shift('x', p)}}} + "
           rf"\frac{{B}}{{{_shift('x', q)}}}")
    sub_p = f"{m}({p}) {'+' if n >= 0 else '-'} {abs(n)}"
    sub_q = f"{m}({q}) {'+' if n >= 0 else '-'} {abs(n)}"
    s.step(f"Cover-up method: multiply by each factor and substitute its zero ($x = {p}$, then $x = {q}$).",
           rf"A = \frac{{{sub_p}}}{{{p} - {paren(q)}}} = {A}, \quad B = \frac{{{sub_q}}}{{{q} - {paren(p)}}} = {B}")
    s.step(r"Integrate each term with $\int \frac{dx}{x - r} = \ln|x - r| + C$.",
           rf"{_coef(A, rf'\ln|{_shift('x', p)}|')} {'-' if B < 0 else '+'} "
           rf"{_coef(abs(B), rf'\ln|{_shift('x', q)}|')} + C")
    s.answer(correct)
    return problem, correct, s.done(), forms[1:]


# ===================== Improper integrals that need a substitution =====================

@ci.calc_improper_integral.ap_variant("ap_substitution_to_infinity")
def _ap_improper_substitution():
    """An integral to infinity that needs u = x^2 (+ c): converges to a fraction, or diverges (a log)."""
    kind = random.choice(["rational", "rational", "gaussian", "diverges"])
    k = random.choice([1, 2, 3, 4, 6])
    c = random.randint(1, 4)
    L = random.choice([0, 1])
    kx = _coef(k, "x")
    s = Steps()
    value = None
    if kind == "gaussian":
        L, b = 0, random.randint(1, 3)
        integrand = rf"{kx}e^{{-{_coef(b, 'x^{2}')}}}"
        coef = Fraction(-k, 2 * b)
        value = -coef
        sub = rf"u = {_coef(b, 'x^{2}')}, \ du = {2 * b}x\,dx"
        anti = rf"{_coef(coef, 'e^{-' + _coef(b, 'M^{2}') + '}')} - \left({_ftex(coef)}\right)"
        limit_text = "As $M \\to \\infty$, the exponential goes to $0$."
    elif kind == "rational":
        n = random.choice([2, 3])
        integrand = rf"\frac{{{kx}}}{{(x^{{2}} + {c})^{{{n}}}}}"
        coef = Fraction(-k, 2 * (n - 1))
        base = L * L + c
        value = -coef / Fraction(base) ** (n - 1)
        power = "" if n == 2 else f"^{{{n - 1}}}"
        sub = rf"u = x^{{2}} + {c}, \ du = 2x\,dx"
        anti = (rf"{_ftex(coef)}\cdot\frac{{1}}{{(M^{{2}} + {c}){power}}} - "
                rf"\left({_ftex(coef)}\cdot\frac{{1}}{{{base}{power}}}\right)")
        limit_text = "As $M \\to \\infty$, the first term goes to $0$."
    else:
        integrand = rf"\frac{{{kx}}}{{x^{{2}} + {c}}}"
        sub = rf"u = x^{{2}} + {c}, \ du = 2x\,dx"
        anti = rf"{_ftex(Fraction(k, 2))}\left(\ln(M^{{2}} + {c}) - \ln {L * L + c}\right)"
        limit_text = "As $M \\to \\infty$, $\\ln(M^2 + " + str(c) + ") \\to \\infty$."
    problem = rf"Evaluate $\int_{{{L}}}^{{\infty}} {integrand}\,dx$. {ci._IMPROPER_HINT}"
    s.step("An integral to infinity is a limit of definite integrals.",
           rf"\int_{{{L}}}^{{\infty}} {integrand}\,dx = \lim_{{M \to \infty}} \int_{{{L}}}^{{M}} {integrand}\,dx")
    s.step("Integrate with a substitution.", rf"{sub}: \quad \int_{{{L}}}^{{M}} {integrand}\,dx = {anti}")
    if value is None:
        s.step(limit_text + " The limit is infinite, so the integral diverges.")
    else:
        s.step(limit_text, rf"\lim_{{M \to \infty}} \int_{{{L}}}^{{M}} {integrand}\,dx = {_ftex(value)}")
    solution, accepted = ci._improper_answer(value)
    s.answer(solution)
    return problem, solution, s.done(), accepted


# ===================== Slope field: a line that is a solution curve =====================

@ci.calc_slope_field.ap_variant("ap_linear_solution_curve")
def _ap_slope_field_line():
    """y = mx + b solves dy/dx = px + qy + r exactly when m = px + q(mx + b) + r for every x."""
    q, m, k = _nonzero(-3, 3), _nonzero(-3, 3), random.randint(-5, 5)
    p, r = -q * m, m - q * k
    de = _expr([(p, "x"), (q, "y"), (r, "")])
    problem = (
        f"For the differential equation $\\frac{{dy}}{{dx}} = {de}$, one solution curve in the slope field is a line, "
        f"$y = {_coef(m, 'x')} + b$. What is the value of $b$?"
    )
    s = Steps()
    s.step(f"On the line $y = {_coef(m, 'x')} + b$, the slope is $\\frac{{dy}}{{dx}} = {m}$. For the line to be a "
           "solution, the differential equation must give that slope at every point of it.")
    line = f"{_coef(m, 'x')} + b"
    s.step(f"Substitute $y = {line}$ into the differential equation; the $x$-terms cancel.",
           rf"{m} = {_expr([(p, 'x'), (q, f'({line})'), (r, '')])} = {_expr([(q, 'b'), (r, '')])}")
    s.step("Solve for $b$.", rf"b = \frac{{{m} - {paren(r)}}}{{{q}}} = {k}")
    s.answer(str(k))
    return problem, str(k), s.done()


# ===================== Euler's method in context (forward or backward) =====================

_EULER = [("the amount of solid waste in a landfill", "tons", "years"),
          ("the mass of a pollutant in a pond", "kilograms", "days"),
          ("the volume of water in a reservoir", "millions of gallons", "days")]


@ci.calc_euler_method.ap_variant("ap_two_steps_in_context")
def _ap_euler_context():
    """Two Euler steps of equal size for dW/dt = (W - A)/k, sometimes stepping backward in time."""
    for _ in range(100):
        k = random.choice([4, 5, 10, 20, 25])
        h = random.choice([1, 2])
        A = random.choice([100, 150, 200, 250, 300, 400, 500])
        j = random.choice([-2, -1, 1, 2, 3])
        backward = random.random() < 0.4
        step = -h if backward else h
        W0 = A + j * k * k
        W1 = W0 + step * Fraction(W0 - A, k)
        W2 = W1 + step * Fraction(W1 - A, k)
        if min(W0, W1, W2) > 0:
            break
    else:
        k, h, A, j, backward, step = 25, 1, 300, 2, False, 1
        W0 = A + j * k * k
        W1 = W0 + step * Fraction(W0 - A, k)
        W2 = W1 + step * Fraction(W1 - A, k)
    t0 = random.randint(2 * h, 2 * h + 4) if backward else 0
    t1, t2 = t0 + step, t0 + 2 * step
    what, unit, tunit = random.choice(_EULER)
    problem = (
        f"Let $W(t)$ be {what}, measured in {unit}, where $t$ is measured in {tunit}. $W$ satisfies the "
        f"differential equation $\\frac{{dW}}{{dt}} = \\frac{{1}}{{{k}}}(W - {A})$, and $W({t0}) = {W0}$. Use Euler's "
        f"method, starting at $t = {t0}$, with two steps of equal size, to approximate $W({t2})$."
    )
    s0, s1 = Fraction(W0 - A, k), Fraction(W1 - A, k)
    s = Steps()
    s.step(f"Euler's method follows the tangent line one step at a time. Two equal steps from $t = {t0}$ to "
           f"$t = {t2}$ have size $\\Delta t = {step}$.", r"W(t + \Delta t) \approx W(t) + \Delta t \cdot \frac{dW}{dt}")
    s.step(f"First step: at $W = {W0}$ the slope is $\\frac{{1}}{{{k}}}({W0} - {A}) = {_ftex(s0)}$.",
           rf"W({t1}) \approx {W0} + ({step})({_ftex(s0)}) = {_ftex(W1)}")
    s.step(f"Second step: at $W = {_ftex(W1)}$ the slope is $\\frac{{1}}{{{k}}}({_ftex(W1)} - {A}) = {_ftex(s1)}$.",
           rf"W({t2}) \approx {_ftex(W1)} + ({step})({_ftex(s1)}) = {_ftex(W2)}")
    solution = frac_from(W2)
    s.answer(solution)
    return problem, solution, s.done()


# ===================== Logistic growth written out as rP - cP^2 =====================

_LOGISTIC_PAIRS = [
    (r, c) for r in [Fraction(i, 10) for i in (1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20)]
    for c in [Fraction(1, 1000), Fraction(2, 1000), Fraction(4, 1000), Fraction(5, 1000), Fraction(1, 100),
              Fraction(2, 100)]
    if (r / c).denominator == 1 and 50 <= r / c <= 2000 and (r / c) % 2 == 0
]
_LOGISTIC = [("rabbits on an island", "years"), ("bacteria in a dish", "hours"),
             ("people who have heard a rumor", "days"), ("deer in a park", "years")]


@ci.calc_logistic_growth.ap_variant("ap_expanded_form")
def _ap_logistic_expanded():
    """dP/dt = rP - cP^2 is logistic with carrying capacity r/c; fastest growth at half of it."""
    r, c = random.choice(_LOGISTIC_PAIRS)
    K = int(r / c)
    what, tunit = random.choice(_LOGISTIC)
    r_tex = "" if r == 1 else num(r)
    fastest = random.random() < 0.4
    P0 = random.choice([v for v in range(max(1, K // 10), 2 * K, max(1, K // 10)) if v != K])
    de = rf"\frac{{dP}}{{dt}} = {r_tex}P - {num(c)}P^{{2}}"
    if fastest:
        ask = "For what value of $P$ is the population growing the fastest?"
        answer = K // 2
    else:
        ask = "What is $\\lim_{t \\to \\infty} P(t)$?"
        answer = K
    problem = (
        f"The number of {what} at time $t$, where $t$ is measured in {tunit}, is modeled by a function $P$ that "
        f"satisfies the differential equation ${de}$, with $P(0) = {P0}$. {ask}"
    )
    s = Steps()
    s.step("Factor out $rP$ to see the logistic form $\\frac{dP}{dt} = rP\\left(1 - \\frac{P}{M}\\right)$, "
           "where $M$ is the carrying capacity.",
           rf"\frac{{dP}}{{dt}} = {r_tex}P\left(1 - \frac{{{num(c)}}}{{{num(r)}}}P\right) = "
           rf"{r_tex}P\left(1 - \frac{{P}}{{{K}}}\right)")
    if fastest:
        s.step("A logistic population grows fastest when it is half the carrying capacity, where "
               "$\\frac{d^2P}{dt^2} = 0$.", rf"P = \frac{{{K}}}{{2}} = {answer}")
    else:
        s.step("Any solution with $P(0) > 0$ approaches the carrying capacity, whether it starts below or above it.",
               rf"\lim_{{t \to \infty}} P(t) = {K}")
    s.answer(str(answer))
    return problem, str(answer), s.done()


# ===================== Washer method about a line below the region =====================

@ci.calc_washer_volume.ap_variant("ap_line_below_region")
def _ap_washer_below():
    """Revolve R about y = -d: both radii grow by d, so V = pi * integral of ((f + d)^2 - (g + d)^2)."""
    p = random.randint(3, 6)
    m = random.randint(1, p - 2)
    d = random.randint(1, 4)
    k = p - m
    f, g = {2: -1, 1: p}, {1: m}
    outer, inner = _poly_add(f, {0: d}), _poly_add(g, {0: d})
    integrand = _poly_add(_poly_mul(outer, outer), _neg(_poly_mul(inner, inner)))
    integrand = {e: cf for e, cf in integrand.items() if cf}
    Q = _definite(integrand, 0, k)
    volume = math.pi * Q
    f_tex, g_tex = _expr([(p, "x"), (-1, "x^{2}")]), _coef(m, "x")
    problem = (
        f"Let $R$ be the region bounded by the graphs of $y = {f_tex}$ and $y = {g_tex}$. Find the volume of the "
        f"solid generated when $R$ is revolved about the horizontal line $y = -{d}$. {_ROUND}"
    )
    solution = num(volume)
    s = Steps()
    s.step("Find where the graphs meet.", rf"{f_tex} = {g_tex} \Rightarrow x({k} - x) = 0 \Rightarrow x = 0, \ x = {k}")
    s.step(f"Use washers. The line $y = -{d}$ is below $R$, so each radius is the curve's height plus ${d}$: the outer "
           f"radius is $({f_tex}) + {d}$ and the inner radius is ${g_tex} + {d}$.",
           rf"V = \pi\int_0^{{{k}}} \left[\left({_poly_tex(outer)}\right)^2 - \left({_poly_tex(inner)}\right)^2\right]dx")
    s.step("Expand and integrate.",
           rf"V = \pi\int_0^{{{k}}} \left({_poly_tex(integrand)}\right)dx = {_ftex(Q)}\pi \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done(), accept.exact(volume)


# ===================== Arc length when only f' is given =====================

@ci.calc_arc_length.ap_variant("ap_from_derivative")
def _ap_arc_from_derivative():
    """f'(x) = sqrt((ax + c)^2 - 1), so 1 + (f')^2 is a perfect square and L = integral of (ax + c)."""
    for _ in range(100):
        a, c = random.randint(1, 3), random.randint(-2, 2)
        lo = random.randint(0, 3)
        if a * lo + c >= 1:
            break
    else:
        a, c, lo = 1, 0, 1
    hi = lo + random.randint(1, 3)
    g = {2: a * a, 1: 2 * a * c, 0: c * c - 1}
    g = {e: cf for e, cf in g.items() if cf}
    lin = {1: a, 0: c}
    length = _definite(lin, lo, hi)
    lin_tex = _expr([(a, "x"), (c, "")])
    problem = (
        f"The function $f$ is differentiable for $x \\ge {lo}$, with $f'(x) = \\sqrt{{{_poly_tex(g)}}}$. What is the "
        f"length of the graph of $f$ from $x = {lo}$ to $x = {hi}$? {_FRACTION}"
    )
    solution = frac_from(length)
    s = Steps()
    s.formula("The arc length of $y = f(x)$ from $x = a$ to $x = b$", r"L = \int_a^b \sqrt{1 + \left(f'(x)\right)^2}\,dx")
    s.step("Simplify the integrand: $1 + (f')^2$ is a perfect square.",
           rf"1 + {_poly_tex(g)} = {_poly_tex({2: a * a, 1: 2 * a * c, 0: c * c})} = ({lin_tex})^2")
    s.step(f"On $[{lo}, {hi}]$, ${lin_tex} > 0$, so the square root is ${lin_tex}$. Integrate.",
           rf"L = \int_{{{lo}}}^{{{hi}}} ({lin_tex})\,dx = \left[{_poly_tex(_integrate(lin))}\right]_{{{lo}}}^{{{hi}}} "
           rf"= {_ftex(length)}")
    s.answer(solution)
    return problem, solution, s.done()


# ===================== Parametric slope from tables of dx/dt and dy/dt =====================

@bc.calc_parametric_derivative.ap_variant("ap_rates_from_table")
def _ap_parametric_table():
    """dy/dx = (dy/dt)/(dx/dt), each read from a table of selected values."""
    step = random.choice([1, 2])
    ts = [step * i for i in range(4)]
    xs = [_nonzero(-6, 6) for _ in ts]
    ys = [random.randint(-9, 9) for _ in ts]
    i = random.randrange(4)
    t0 = ts[i]
    slope = Fraction(ys[i], xs[i])
    problem = (
        f"A particle moves along a curve in the $xy$-plane so that its position at time $t$ is $(x(t), y(t))$, "
        f"where $x$ and $y$ are differentiable functions. Selected values of $x'(t)$ and $y'(t)$ are given in the "
        f"tables below. What is the slope of the line tangent to the path of the particle at time $t = {t0}$? "
        f"{_FRACTION} ${_table('t', ts, "x'(t)", xs)}$ ${_table('t', ts, "y'(t)", ys)}$"
    )
    solution = frac_from(slope)
    s = Steps()
    s.formula("For a parametric curve, the slope of the tangent line",
              r"\frac{dy}{dx} = \frac{dy/dt}{dx/dt} = \frac{y'(t)}{x'(t)}")
    s.step(f"Read the table at $t = {t0}$: $x'({t0}) = {xs[i]}$ and $y'({t0}) = {ys[i]}$.",
           rf"\frac{{dy}}{{dx}} = \frac{{{ys[i]}}}{{{xs[i]}}} = {_ftex(slope)}")
    s.answer(solution)
    return problem, solution, s.done()


# ===================== Vector motion: total distance traveled (calculator) =====================

@bc.calc_vector_motion.ap_variant("ap_distance_from_velocity")
def _ap_vector_distance():
    """Total distance = integral of the speed, the square root of x'(t)^2 + y'(t)^2 (calculator active)."""
    a, b = random.randint(-3, 3), random.randint(-3, 3)
    if a == b == 0:
        b = _nonzero(-3, 3)
    c, d, e = _nonzero(-2, 2), random.randint(-3, 3), random.randint(-3, 3)
    T = random.randint(1, 3)
    vx, vy = {1: a, 0: b}, {2: c, 1: d, 0: e}
    vx, vy = ({k: v for k, v in p.items() if v} for p in (vx, vy))
    distance = _simpson(lambda t: math.hypot(_poly_eval(vx, t), _poly_eval(vy, t)), 0.0, float(T), 1000)
    xt, yt = _poly_tex(vx, "t"), _poly_tex(vy, "t")
    problem = (
        f"A particle moves in the $xy$-plane so that at time $t \\ge 0$ its velocity vector is "
        f"$\\langle {xt}, {yt} \\rangle$. Find the total distance traveled by the particle over the time interval "
        f"$0 \\le t \\le {T}$. {_ROUND}"
    )
    solution = num(distance)
    s = Steps()
    s.formula("The total distance traveled, the integral of the speed,",
              r"\int_a^b \sqrt{\left(x'(t)\right)^2 + \left(y'(t)\right)^2}\,dt")
    s.substitute(rf"\int_0^{{{T}}} \sqrt{{\left({xt}\right)^2 + \left({yt}\right)^2}}\,dt")
    s.step("This integral has no simple antiderivative; evaluate it with a calculator.",
           rf"\int_0^{{{T}}} \sqrt{{\left({xt}\right)^2 + \left({yt}\right)^2}}\,dt \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


# ===================== Polar area: the region in the first quadrant =====================

_POLAR_SQUARE = {r"\cos\theta": r"\cos^2\theta", r"\sin\theta": r"\sin^2\theta",
                 r"\sin(2\theta)": r"\sin^2(2\theta)"}


@bc.calc_polar_calculus.ap_variant("ap_first_quadrant_region")
def _ap_polar_first_quadrant():
    """A = (1/2) times the integral of r^2 over 0 <= theta <= pi/2, for r = a + b trig(theta)."""
    a = random.randint(2, 5)
    b = _nonzero(-(a - 1), a - 1)
    func = random.choice(list(_POLAR_SQUARE))
    r_tex = f"{a} {'+' if b > 0 else '-'} {'' if abs(b) == 1 else abs(b)}{func}"
    # Over [0, pi/2] each of these trig functions integrates to 1 and its square to pi/4.
    pi_part = Fraction(2 * a * a + b * b, 8)
    area = a * b + float(pi_part) * math.pi
    problem = (
        f"Let $R$ be the region in the first quadrant enclosed by the $x$-axis, the $y$-axis and the polar curve "
        f"$r = {r_tex}$ for $0 \\le \\theta \\le \\frac{{\\pi}}{{2}}$. Find the area of $R$. {_ROUND}"
    )
    solution = num(area)
    square = _POLAR_SQUARE[func]
    sign = "+" if b > 0 else "-"
    s = Steps()
    s.formula(r"The area enclosed by a polar curve from $\theta = \alpha$ to $\theta = \beta$",
              r"A = \frac{1}{2}\int_\alpha^\beta r^2\,d\theta")
    s.substitute(rf"A = \frac{{1}}{{2}}\int_0^{{\pi/2}} \left({r_tex}\right)^2 d\theta = \frac{{1}}{{2}}\int_0^{{\pi/2}} "
                 rf"\left({a * a} {sign} {abs(2 * a * b)}{func} + {_coef(b * b, square)}\right)d\theta")
    s.step(rf"On $[0, \frac{{\pi}}{{2}}]$, $\int {func}\,d\theta = 1$ and $\int {square}\,d\theta = \frac{{\pi}}{{4}}$.",
           rf"A = \frac{{1}}{{2}}\left({a * a}\cdot\frac{{\pi}}{{2}} {sign} {abs(2 * a * b)} + "
           rf"{b * b}\cdot\frac{{\pi}}{{4}}\right) = {_ftex(pi_part)}\pi {sign} {abs(a * b)} \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done(), accept.exact(area)


# ===================== Geometric series with a shifted index =====================

@bc.calc_geometric_series.ap_variant("ap_shifted_index")
def _ap_geometric_shifted():
    """Sum of c p^n / q^(n+s) from n = k: rewrite as a geometric series, first term over (1 - ratio)."""
    q = random.randint(2, 6)
    if random.random() < 0.85:
        p = random.choice([v for v in range(-q + 1, q) if v != 0])
    else:
        p = random.choice([v for v in (-q - 1, -q, q, q + 1) if v != 0])
    c = random.randint(1, 6)
    k = random.choice([1, 2])
    shift = random.choice([0, 1])
    base = "" if p == 1 else (f"({p})^{{n}}" if p < 0 else f"{p}^{{n}}")
    top = str(c) if not base else (base if c == 1 else f"{c}\\cdot {base}" if p > 0 else f"{c}{base}")
    exp = "n" if shift == 0 else "n + 1"
    term = rf"\frac{{{top}}}{{{q}^{{{exp}}}}}"
    problem = (
        f"What is the sum of the series $\\sum_{{n={k}}}^{{\\infty}} {term}$? {_FRACTION} "
        "If the series diverges, type diverges."
    )
    ratio = Fraction(p, q)
    first = Fraction(c * p ** k, q ** (k + shift))
    s = Steps()
    s.step(f"Each term is the previous one times the same ratio, so this is a geometric series with common ratio "
           f"$r = {_ftex(ratio)}$. Its first term, at $n = {k}$, is:",
           rf"\frac{{{c}\cdot {paren(p)}^{{{k}}}}}{{{q}^{{{k + shift}}}}} = {_ftex(first)}")
    if abs(ratio) >= 1:
        s.step(f"A geometric series converges only when $|r| < 1$. Here $|r| = {_ftex(abs(ratio))} \\ge 1$, so the "
               "series diverges.")
        s.answer("diverges", lead="The series")
        return problem, bc._DIVERGES[0], s.done(), list(bc._DIVERGES[1:])
    total = first / (1 - ratio)
    s.formula("Since $|r| < 1$, the series converges. Its sum", r"S = \frac{\text{first term}}{1 - r}")
    s.substitute(rf"S = \frac{{{_ftex(first)}}}{{1 - {paren(_ftex(ratio))}}} = {_ftex(total)}")
    solution = frac_from(total)
    s.answer(solution)
    return problem, solution, s.done()


# ===================== p-series with a parameter =====================

@bc.calc_series_convergence.ap_variant("ap_p_series_parameter")
def _ap_p_series_parameter():
    """For which p does the series converge? It's a p-series whose exponent must exceed 1."""
    kind = random.choice(["shift", "numerator", "scale", "linear"])
    a = random.randint(1, 4)
    k = random.randint(2, 4)
    if kind == "shift":
        term, exponent, bound = rf"\frac{{1}}{{n^{{p - {a}}}}}", f"p - {a}", Fraction(a + 1)
    elif kind == "numerator":
        term, exponent, bound = rf"\frac{{n^{{{a}}}}}{{n^{{p}}}}", f"p - {a}", Fraction(a + 1)
    elif kind == "scale":
        term, exponent, bound = rf"\frac{{1}}{{n^{{{k}p}}}}", f"{k}p", Fraction(1, k)
    else:
        term, exponent, bound = rf"\frac{{1}}{{n^{{{k}p - {a}}}}}", f"{k}p - {a}", Fraction(1 + a, k)
    forms = accept.interval(bound, None, var="p")
    solution = f"p > {frac_from(bound)}"
    problem = (
        f"For what values of $p$ does the series $\\sum_{{n=1}}^{{\\infty}} {term}$ converge? Give your answer as an "
        "inequality, such as p > 3, or in interval notation."
    )
    s = Steps()
    s.step(r"A $p$-series $\sum \frac{1}{n^q}$ converges exactly when $q > 1$.")
    if kind == "numerator":
        s.step("Combine the powers of $n$.", rf"\frac{{n^{{{a}}}}}{{n^{{p}}}} = \frac{{1}}{{n^{{p - {a}}}}}")
    s.step(f"Here the exponent is ${exponent}$; solve ${exponent} > 1$.", rf"{exponent} > 1 \Rightarrow p > {_ftex(bound)}")
    s.answer(solution)
    return problem, solution, s.done(), [f for f in forms if f != solution]


# ===================== Radius of convergence: x^(2n) or (kx - c)^n =====================

@bc.calc_radius_of_convergence.ap_variant("ap_ratio_test_twist")
def _ap_radius_twist():
    """Ratio test on a series in (x - c)^(2n) (R = sqrt(b)) or in (kx - c)^n (R = b/k)."""
    if random.random() < 0.5:
        root = random.randint(2, 5)
        b, c = root * root, random.randint(-3, 3)
        inner = f"({_shift('x', c)})" if c else "x"
        term = rf"\frac{{(-1)^{{n}}{inner}^{{2n}}}}{{(n + 1){b}^{{n}}}}"
        start = 0
        radius = Fraction(root)
        ratio = rf"\frac{{{inner}^{{2}}}}{{{b}}}\cdot\frac{{n + 1}}{{n + 2}} \to \frac{{{inner}^{{2}}}}{{{b}}}"
        solve = rf"{inner}^{{2}} < {b} \Rightarrow |{_shift('x', c)}| < {root}"
    else:
        k, b, c = random.randint(2, 4), random.randint(1, 6), random.randint(-5, 5)
        inner = f"({_shift(f'{k}x', c)})"
        denom = "n" if b == 1 else rf"n\cdot {b}^{{n}}"
        term = rf"\frac{{(-1)^{{n}}{inner}^{{n}}}}{{{denom}}}"
        start = 1
        radius = Fraction(b, k)
        ratio = rf"\frac{{|{_shift(f'{k}x', c)}|}}{{{b}}}\cdot\frac{{n}}{{n + 1}} \to \frac{{|{_shift(f'{k}x', c)}|}}{{{b}}}"
        center = Fraction(c, k)
        solve = (rf"|{_shift(f'{k}x', c)}| < {b} \Rightarrow {k}\left|{_shift('x', center)}\right| < {b} "
                 rf"\Rightarrow \left|{_shift('x', center)}\right| < {_ftex(radius)}")
    problem = (
        f"What is the radius of convergence of the power series $\\sum_{{n={start}}}^{{\\infty}} {term}$? {_FRACTION}"
    )
    forms = accept.value(radius, var="R")
    s = Steps()
    s.step(r"Use the ratio test: the series converges where $\lim_{n\to\infty}\left|\frac{a_{n+1}}{a_n}\right| < 1$.",
           ratio)
    s.step("Set the limit less than $1$ and solve.", solve)
    s.step("The series converges within that distance of its center.", rf"R = {_ftex(radius)}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ===================== Alternating series error bound for a Taylor polynomial =====================

_ERROR_POINTS = {1: [Fraction(1, 2)], 2: [Fraction(1, 2), Fraction(1)], 3: [Fraction(1), Fraction(2)],
                 4: [Fraction(1), Fraction(2), Fraction(3)]}


@bc.calc_series_error_bound.ap_variant("ap_taylor_polynomial_error")
def _ap_taylor_error():
    """|P_k(x0) - f(x0)| is at most the first omitted term of the alternating Maclaurin series."""
    b = random.randint(1, 4)
    x0 = random.choice(_ERROR_POINTS[b])
    d = random.randint(1, 3)
    power = random.choice([1, 2]) if b == 1 else 1
    k = random.randint(2, 3)
    sq = "" if power == 1 else "^{2}"
    shifted = f"(n + {d}){sq}"
    denom = shifted if b == 1 else rf"{shifted}\cdot {b}^{{n}}"
    term = rf"\frac{{(-1)^{{n}}x^{{n}}}}{{{denom}}}"
    bound = x0 ** (k + 1) / (Fraction(k + 1 + d) ** power * b ** (k + 1))
    x_tex = _ftex(x0)
    problem = (
        f"The Maclaurin series for a function $f$ is $\\sum_{{n=0}}^{{\\infty}} {term}$, and it converges to $f(x)$ "
        f"for $|x| < {b}$. Let $P_{{{k}}}(x)$ be the degree-{k} Taylor polynomial for $f$ about $x = 0$. Use the "
        f"alternating series error bound to find an upper bound for $|P_{{{k}}}({x_tex}) - f({x_tex})|$. {_FRACTION}"
    )
    solution = frac_from(bound)
    shown_x = x_tex if x0.denominator == 1 else rf"\left({x_tex}\right)"
    shown_b = "" if b == 1 else rf"\cdot {b}^{{{k + 1}}}"
    s = Steps()
    s.step(f"At $x = {x_tex}$ the series alternates in sign, and since ${x_tex} < {b}$ its terms decrease in absolute "
           "value to $0$. So the alternating series error bound applies: the error is at most the first omitted term.")
    s.step(f"$P_{{{k}}}$ uses the terms through $n = {k}$, so the first omitted term is $n = {k + 1}$.",
           rf"\left|a_{{{k + 1}}}\right| = \frac{{{shown_x}^{{{k + 1}}}}}{{({k + 1 + d}){sq}{shown_b}}} = {_ftex(bound)}")
    s.answer(solution)
    return problem, solution, s.done()


# ===================== Volume: rectangle cross sections (AB FRQ style) =====================

_HEIGHTS = [(Fraction(1, 2), "half its base"), (Fraction(2), "twice its base"), (Fraction(3), "three times its base"),
            (Fraction(1, 3), "one third of its base")]


def _rectangle_region():
    """The region's description, the bounds and the base length f(x) - g(x) as a poly dict (positive inside)."""
    kind = random.choice(["axis", "axis_line", "two"])
    if kind == "axis_line":
        # An upward parabola through (r1, 0) and (r2, 0), right of r2 up to the line x = b.
        c, r1 = random.randint(1, 2), random.randint(-2, 1)
        r2 = r1 + random.randint(1, 3)
        r2 = max(r2, 1)
        b = r2 + random.randint(1, 3)
        base = _poly_mul({1: c, 0: -c * r1}, {1: 1, 0: -r2})
        text = (f"the graph of $f(x) = {_poly_tex(base)}$ and the $x$-axis, from $x = {r2}$ to $x = {b}$")
        return text, r2, b, base, f"On $[{r2}, {b}]$ the graph of $f$ is above the $x$-axis"
    r1 = random.randint(0, 2)
    r2 = r1 + random.randint(2, 4)
    c = random.randint(1, 2)
    gap = _poly_mul({1: c, 0: -c * r1}, {1: -1, 0: r2})  # c(x - r1)(r2 - x), positive between the roots
    factored = f"{'' if c == 1 else c}{_factor_x(r1)}({r2} - x)"
    if kind == "axis":
        text = f"the graph of $f(x) = {_poly_tex(gap)}$ and the $x$-axis"
        return text, r1, r2, gap, (f"$f(x) = {factored}$ is $0$ at $x = {r1}$ and $x = {r2}$ and positive "
                                   "between them")
    g = {1: random.randint(-3, 3), 0: random.randint(-4, 4)}
    if random.random() < 0.5:
        g[2] = _nonzero(-1, 1)
    if not any(g.get(e) for e in (1, 2)):
        g[1] = _nonzero(-3, 3)
    f = _poly_add(gap, g)
    text = f"the graphs of $f(x) = {_poly_tex(f)}$ and $g(x) = {_poly_tex(g)}$"
    return text, r1, r2, gap, (f"$f(x) - g(x) = {_poly_tex(gap)} = {factored}$ is $0$ "
                               f"at $x = {r1}$ and $x = {r2}$ and positive between them")


def _factor_x(r):
    """``x`` or ``(x - r)``, for a factored product."""
    return "x" if r == 0 else f"({_shift('x', r)})"


@calc.calc_volume_revolution.ap_variant("ap_rectangle_cross_sections")
def _ap_rectangle_cross_sections():
    """Rectangle cross sections over R: height k times the base, or height x; V = integral of base times height."""
    for _ in range(100):
        text, a, b, base, why = _rectangle_region()
        by_x = a >= 0 and random.random() < 0.35
        if by_x:
            k, height_text = None, "height $x$ and base in region $R$"
            area = _poly_mul(base, {1: 1})
        else:
            k, words = random.choice(_HEIGHTS)
            height_text = f"height equal to {words} in region $R$"
            area = {e: k * v for e, v in _poly_mul(base, base).items()}
        volume = _definite(area, a, b)
        if 0 < volume and volume.denominator <= 60 and volume.numerator <= 9999:
            break
    problem = (
        f"Let $R$ be the region bounded by {text}. Region $R$ is the base of a solid. For this solid, at each $x$ "
        f"the cross section perpendicular to the $x$-axis is a rectangle with {height_text}. Find the volume of "
        f"the solid. {_FRACTION}"
    )
    solution = frac_from(volume)
    s = Steps()
    s.step(f"Find the base of the cross section at $x$: {why}, so the base is the vertical segment of length:",
           rf"b(x) = {_poly_tex(base)}, \quad {a} \le x \le {b}")
    if by_x:
        s.step("The rectangle's area is its base times its height $x$.",
               rf"A(x) = x\,b(x) = {_poly_tex(area)}")
    else:
        s.step(f"The height is ${_ftex(k)}$ times the base, so the rectangle's area is ${_ftex(k)}$ times the base "
               "squared.", rf"A(x) = {_ftex(k)}\,b(x)^2 = {_poly_tex(area)}")
    s.step("The volume is the integral of the cross-sectional area; integrate with the power rule.",
           rf"V = \int_{{{a}}}^{{{b}}} A(x)\,dx = \left[{_poly_tex(_integrate(area))}\right]_{{{a}}}^{{{b}}} "
           rf"= {_ftex(volume)}")
    s.answer(solution)
    return problem, solution, s.done()


# ===================== Particle motion: moving in opposite directions =====================

def _sign_word(v):
    return "positive" if v > 0 else "negative"


def _vj_model(T, avoid):
    """v_J(t) in factored LaTeX, its real zeros in (0, T), and a callable."""
    c = random.choice([1, 1, -1, 2, -2])
    choices = [r for r in range(1, T) if r not in avoid]
    if random.random() < 0.6 and len(choices) >= 2:
        r, q = sorted(random.sample(choices, 2))
        body = f"(t - {r})(t - {q})"
        zeros, extra = [r, q], None

        def fv(t):
            return c * (t - r) * (t - q)
    else:
        r, m = random.choice(choices), random.randint(1, 4)
        body = f"(t - {r})(t^{{2}} + {m})"
        zeros, extra = [r], f"t^{{2}} + {m}"

        def fv(t):
            return c * (t - r) * (t * t + m)
    return _coef(c, body), zeros, extra, fv


@calc.calc_particle_motion.ap_variant("ap_opposite_directions")
def _ap_opposite_directions():
    """Particle H has position x_H(t), particle J velocity v_J(t); when do they move in opposite directions?"""
    for _ in range(200):
        T = random.randint(5, 8)
        a = random.choice([1, -1, 2, -2])
        if random.random() < 0.7:
            p, q = sorted(random.sample(range(1, T), 2))
            if (a * (p + q)) % 2:
                continue
            x_h = {3: a, 2: Fraction(-3 * a * (p + q), 2), 1: 3 * a * p * q, 0: random.randint(-5, 5)}
            h_zeros = [p, q]
            v_h_factored = _coef(3 * a, f"(t - {p})(t - {q})")
        else:
            p = random.randint(1, T - 1)
            x_h = {2: a, 1: -2 * a * p, 0: random.randint(-5, 5)}
            h_zeros = [p]
            v_h_factored = _coef(2 * a, f"(t - {p})")
        v_h = {e - 1: c * e for e, c in x_h.items() if e}
        vj_tex, j_zeros, extra, fv = _vj_model(T, h_zeros)
        cuts = sorted(set([0, T] + h_zeros + j_zeros))
        spans = list(zip(cuts, cuts[1:]))
        signs = []
        for lo, hi in spans:
            mid = Fraction(lo + hi, 2)
            signs.append((_poly_eval(v_h, mid) > 0, fv(mid) > 0))
        pieces = [span for span, (sh, sj) in zip(spans, signs) if sh != sj]
        if pieces and len(pieces) < len(spans):
            break
    merged = []
    for lo, hi in pieces:
        if merged and merged[-1][1] == lo:
            merged[-1] = (merged[-1][0], hi)
        else:
            merged.append((lo, hi))
    forms = accept.union(merged, var="t")
    problem = (
        f"Two particles, $H$ and $J$, are moving along the $x$-axis. For $0 \\le t \\le {T}$, the position of "
        f"particle $H$ at time $t$ is given by $x_H(t) = {_poly_tex(x_h, 't')}$ and the velocity of particle $J$ at "
        f"time $t$ is given by $v_J(t) = {vj_tex}$. During what open intervals of time $t$, for $0 < t < {T}$, are "
        f"particles $H$ and $J$ moving in opposite directions? {_UNION}"
    )
    zeros_h = ", ".join(map(str, h_zeros))
    zeros_j = ", ".join(map(str, j_zeros))
    s = Steps()
    s.step("The velocity of $H$ is the derivative of its position. Factor it to find where it is $0$.",
           rf"v_H(t) = x_H'(t) = {_poly_tex(v_h, 't')} = {v_h_factored} = 0 \Rightarrow t = {zeros_h}")
    s.step(f"The velocity of $J$ is $0$ at $t = {zeros_j}$"
           + (f" (the factor ${extra}$ is always positive)." if extra else "."))
    s.step("Two particles move in opposite directions when their velocities have opposite signs. Check the sign of "
           "each velocity between consecutive zeros.",
           r",\quad ".join(rf"({lo}, {hi}): v_H\ {'>' if sh else '<'}\ 0,\ v_J\ {'>' if sj else '<'}\ 0"
                           for (lo, hi), (sh, sj) in zip(spans, signs)))
    s.step("The signs differ on " + " and ".join(f"$({lo}, {hi})$" for lo, hi in merged) + ".")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ===================== FTC: points of inflection of g from the graph of f =====================

@ci.calc_ftc_derivative.ap_variant("ap_inflection_from_graph")
def _ap_inflection_from_graph():
    """g = integral of f; g'' = f' changes sign where the graph of f turns from rising to falling or back."""
    for _ in range(200):
        pts = _segments(lo_x=(-4, 0), gaps=(1, 3), count=(4, 6), ys=(-4, 5))
        slopes = [Fraction(y1 - y0, x1 - x0) for (x0, y0), (x1, y1) in zip(pts, pts[1:])]
        turns = [pts[i + 1][0] for i in range(len(slopes) - 1) if (slopes[i] > 0) != (slopes[i + 1] > 0)]
        same = [pts[i + 1][0] for i in range(len(slopes) - 1) if (slopes[i] > 0) == (slopes[i + 1] > 0)]
        # Keep a vertex where the slope changes but not its sign, so "every corner" is a wrong answer.
        if turns and (same or random.random() < 0.3):
            break
    L, R = pts[0][0], pts[-1][0]
    start = random.choice([p[0] for p in pts])
    forms = accept.values(turns, var="x")
    problem = (
        f"The continuous function $f$ is defined on the closed interval $[{L}, {R}]$. The graph of $f$ is piecewise "
        f"linear, consisting of line segments joining the points {_points(pts)}. Let $g$ be the function defined by "
        f"$g(x) = \\int_{{{start}}}^{{x}} f(t)\\,dt$. Find all values of $x$ in the open interval ${L} < x < {R}$ at "
        "which the graph of $g$ has a point of inflection. If there is more than one, separate the values with "
        "commas."
    )
    s = Steps()
    s.step("By the Fundamental Theorem of Calculus, $g'(x) = f(x)$, so $g''(x) = f'(x)$. The graph of $g$ has a "
           "point of inflection where $g''$ changes sign, that is, where $f$ changes from increasing to decreasing "
           "or from decreasing to increasing.")
    s.step("Find the slope of each segment of the graph of $f$.",
           r",\quad ".join(rf"[{x0}, {x1}]: {_ftex(m)}" for ((x0, _), (x1, _)), m in zip(zip(pts, pts[1:]), slopes)))
    s.step("The slope changes sign at " + ", ".join(f"$x = {x}$" for x in turns)
           + (". At " + ", ".join(f"$x = {x}$" for x in same) + " the slope changes but keeps its sign, so $g''$ "
              "does not change sign there." if same else "."))
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ===================== Average value of a model (calculator active) =====================

_MODEL_CONTEXTS = [
    ("the rate at which water flows into a storage tank", "gallons per hour", "hours"),
    ("the area of a forest covered by a fungus", "acres", "weeks"),
    ("the rate at which visitors arrive at a museum", "people per hour", "hours"),
    ("the temperature of a greenhouse", "degrees Fahrenheit", "hours"),
    ("the rate at which a factory produces fabric", "square meters per hour", "hours"),
]


def _model():
    """(LaTeX of W(t), callable, uses trig/arctan) for a model with no elementary antiderivative to hunt for."""
    kind = random.choice(["sin_square", "arctan", "rational_trig", "gauss"])
    if kind == "sin_square":
        A, B, c = random.randint(20, 60), random.randint(5, 15), random.choice([10, 12, 15, 20, 25])
        return (rf"{A} + {B}\sin\left(\frac{{t^{{2}}}}{{{c}}}\right)", lambda t: A + B * math.sin(t * t / c), True)
    if kind == "arctan":
        A, k = Fraction(random.randint(30, 90), 10), Fraction(random.randint(1, 5), 10)
        return (rf"{num(A)}\arctan({num(k)}t)", lambda t: float(A) * math.atan(float(k) * t), True)
    if kind == "rational_trig":
        A, c, B, E = random.randint(10, 40), random.randint(1, 9), random.randint(2, 6), random.randint(10, 30)
        return (rf"\frac{{{A}t}}{{t^{{2}} + {c}}} + {B}\cos\left(\frac{{t}}{{2}}\right) + {E}",
                lambda t: A * t / (t * t + c) + B * math.cos(t / 2) + E, True)
    A, B, k = random.randint(10, 40), random.randint(5, 30), Fraction(random.randint(1, 4), 10)
    return (rf"{A} + {B}e^{{-{num(k)}t^{{2}}}}", lambda t: A + B * math.exp(-float(k) * t * t), False)


@calc.calc_average_value.ap_variant("ap_model_average")
def _ap_model_average():
    """Calculator-active: the average value of a model over [0, T] is (1/T) times its integral."""
    tex, W, radians = _model()
    what, unit, per = random.choice(_MODEL_CONTEXTS)
    T = random.randint(3, 10)
    integral = _simpson(W, 0, T, 4000)
    avg = integral / T
    note = " (Your calculator should be in radian mode.)" if radians else ""
    problem = (
        f"The function $W$ defined by $W(t) = {tex}$ models {what}, in {unit}, where $t$ is measured in {per} for "
        f"$0 \\le t \\le {T}$.{note} Find the average value of $W(t)$ over the time interval $0 \\le t \\le {T}$. "
        f"{_ROUND}"
    )
    solution = num(avg)
    s = Steps()
    s.formula("The average value of $W$ on $[a, b]$", r"W_{\text{avg}} = \frac{1}{b - a}\int_a^b W(t)\,dt")
    s.step("Evaluate the definite integral on a calculator" + (", in radian mode." if radians else "."),
           rf"\int_0^{{{T}}} W(t)\,dt \approx {integral:.4f}")
    s.step(f"Divide by the length of the interval, ${T}$.",
           rf"W_{{\text{{avg}}}} = \frac{{1}}{{{T}}}\int_0^{{{T}}} W(t)\,dt \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done(), [f"{solution} {unit}"]
