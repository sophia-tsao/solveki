"""AP-exam-style variants for the core AP Calculus derivative and limit topics (calculus.py and the library-backed topics).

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
from . import calculus as calc, lib_algebra_extra_gen, lib_angles_gen, lib_seqstats_gen
from ._angles import pi_tex
from ._format import frac_from, num
from ._steps import Steps, paren, tex_frac
from .ap_style_calc_limits_apps import _MONOMIALS, _partials, _xy_eval, _xy_tex
from .calculus import _coef, _divide, _ftex, _join, _lin_factor, _poly_deriv, _poly_eval, _poly_tex, _xpow

_FRACTION_HINT = "Express your answer as a fraction in the form a/b, or an integer."
_ROUND = "Round your answer to the nearest thousandth."
_ROUND_IF = "Round your answer to the nearest thousandth if necessary."
_ROUNDED = "Rounded to the nearest thousandth, the answer is"
_LIST_HINT = "List the $x$-values separated by commas."


def _nonzero(lo, hi):
    return random.choice([i for i in range(lo, hi + 1) if i != 0])


def _grid(xs, rows, var="x"):
    """An AP "selected values" table: a row of inputs, then one row per function.

    Same layout as ``calculus_variants._rule_table_tex`` (rows split by ``\\hline``),
    at most 4 inputs so it fits the card.
    """
    body = [(var, xs)] + list(rows)
    cells = r" \\ \hline ".join(" & ".join([label] + [str(v) for v in vals]) for label, vals in body)
    return rf"\begin{{array}}{{c|{'c' * len(xs)}}} " + cells + r" \end{array}"


def _table_xs(must, lo, hi, size=4):
    """`size` sorted distinct inputs from lo..hi that include every value in `must`."""
    must = sorted(set(must))
    rest = [v for v in range(lo, hi + 1) if v not in must]
    return sorted(must + random.sample(rest, size - len(must)))


def _over_power(c, m, var="x"):
    r"""``c / var^m`` in LaTeX with the sign out front: ``-\frac{2}{x^{3}}``."""
    den = var if m == 1 else f"{var}^{{{m}}}"
    return ("-" if c < 0 else "") + rf"\frac{{{abs(c)}}}{{{den}}}"


def _plain(poly, var="x"):
    """`_poly_tex` without zero terms."""
    return _poly_tex({e: c for e, c in poly.items() if c}, var)


def _times(poly, var="x"):
    """A polynomial as a factor in front of ``f(x)``: ``x^{2}`` or ``(2x + 1)``."""
    tex = _plain(poly, var)
    return tex if len(poly) == 1 and list(poly.values())[0] == 1 else f"({tex})"


# Exact cos(k*pi/6) for k = 0..11 as (rational part, coefficient of sqrt 3).
_COS_SIXTHS = [(1, 0), (0, Fraction(1, 2)), (Fraction(1, 2), 0), (0, 0), (Fraction(-1, 2), 0),
               (0, Fraction(-1, 2)), (-1, 0), (0, Fraction(-1, 2)), (Fraction(-1, 2), 0), (0, 0),
               (Fraction(1, 2), 0), (0, Fraction(1, 2))]


def _cos_sixth(k):
    p, q = _COS_SIXTHS[k % 12]
    return Fraction(p), Fraction(q)


def _sin_sixth(k):
    return _cos_sixth(3 - k)


def _surd_tex(p, q):
    r"""``p + q\sqrt{3}`` in LaTeX (p, q Fractions)."""
    pieces = []
    if p:
        pieces.append(_ftex(p))
    if q:
        root = r"\sqrt{3}"
        if q.denominator == 1:
            pieces.append(_coef(q, root))
        else:
            sign = "-" if q < 0 else ""
            top = root if abs(q.numerator) == 1 else f"{abs(q.numerator)}{root}"
            pieces.append(rf"{sign}\frac{{{top}}}{{{q.denominator}}}")
    return _join(pieces)


def _surd_value(p, q):
    return float(p) + float(q) * math.sqrt(3)


def _rounded(solution, exact):
    """True when the served `solution` text differs from the `exact` Fraction value."""
    return Fraction(solution) != Fraction(exact)


# --- Library-backed topics -----------------------------------------------------------------

@lib_algebra_extra_gen.power_rule_differentiation.ap_variant("ap_negative_exponent_at_point")
def _ap_power_negative_exponent():
    """MCQ: f(x) = a x^n + b/x^m; f'(x0). The power rule with a negative exponent."""
    for _ in range(100):
        a, n = _nonzero(-5, 5), random.randint(2, 5)
        b, m = _nonzero(-6, 6), random.randint(1, 3)
        x0 = random.choice([1, -1, 2, 2])
        t1 = a * n * Fraction(x0) ** (n - 1)
        t2 = Fraction(-b * m) / Fraction(x0) ** (m + 1)
        value = t1 + t2
        if value.denominator == 1 and abs(value) <= 300:
            break
    f_tex = _join([_coef(a, _xpow(n)), _over_power(b, m)])
    problem = f"Let $f(x) = {f_tex}$. What is the value of $f'({x0})$?"
    solution = f"{value}"
    s = Steps()
    s.step(f"Rewrite ${_over_power(b, m)}$ as ${_coef(b, f'x^{{{-m}}}')}$ so the power rule applies to every term.",
           f"f(x) = {_join([_coef(a, _xpow(n)), _coef(b, f'x^{{{-m}}}')])}")
    s.formula("The power rule, which holds for negative exponents too,", r"\frac{d}{dx}\left[x^n\right] = nx^{n-1}")
    s.step("Differentiate term by term.",
           f"f'(x) = {_join([_coef(a * n, _xpow(n - 1)), _coef(-b * m, f'x^{{{-m - 1}}}')])} "
           f"= {_join([_coef(a * n, _xpow(n - 1)), _over_power(-b * m, m + 1)])}")
    s.step(f"Evaluate at $x = {x0}$.", f"f'({x0}) = {_join([_ftex(t1), _ftex(t2)])} = {value}")
    s.answer(solution)
    return problem, solution, s.done()


_TANK_CONTEXTS = [
    ("Water is pumped into a tank", "gallons", "hour", "the tank contains", "of water are in the tank"),
    ("Sand is added to a pile", "cubic feet", "minute", "the pile contains", "of sand are in the pile"),
    ("Oil flows into a storage drum", "liters", "minute", "the drum holds", "of oil are in the drum"),
]


@lib_seqstats_gen.power_rule_integration.ap_variant("ap_rate_in_context")
def _ap_power_integration_rate():
    """A rate R(t) with units; the amount at a known time t1 (not 0) fixes C; the amount at t2."""
    start, unit, per, holds, what = random.choice(_TANK_CONTEXTS)
    a, b, c = random.choice([3, 6, 9]), random.choice([0, 2, 4, 6]), random.randint(0, 5)
    rate = {2: a, 1: b, 0: c}
    anti = {3: Fraction(a, 3), 2: Fraction(b, 2), 1: Fraction(c)}
    t1 = random.randint(1, 3)
    t2 = random.randint(t1 + 1, 6)
    at1, at2 = _poly_eval(anti, Fraction(t1)), _poly_eval(anti, Fraction(t2))
    # Keep C >= 0 so the amount at t = 0 isn't negative.
    w1 = int(at1) + random.randint(5, 60)
    const = w1 - at1
    w2 = at2 + const
    problem = (
        f"{start} at a rate of $R(t) = {_plain(rate, 't')}$ {unit} per {per}, where $t$ is measured in {per}s and "
        f"$0 \\le t \\le 8$. At time $t = {t1}$, {holds} ${w1}$ {unit}. How many {unit} {what} at time $t = {t2}$?"
    )
    solution = f"{w2}"
    s = Steps()
    s.step("The amount $A(t)$ satisfies $A'(t) = R(t)$, so $A$ is an antiderivative of $R$. Use the power rule "
           r"$\int t^n\,dt = \frac{t^{n+1}}{n+1} + C$.", f"A(t) = {_plain(anti, 't')} + C")
    s.step(f"Use $A({t1}) = {w1}$ to find $C$.", f"{_ftex(at1)} + C = {w1} \\Rightarrow C = {_ftex(const)}")
    s.step(f"Evaluate at $t = {t2}$.", f"A({t2}) = {_ftex(at2)} + {paren(_ftex(const))} = {w2}")
    s.answer(solution)
    return problem, solution, s.done()


@lib_seqstats_gen.definite_integral.ap_variant("ap_displacement_or_distance")
def _ap_definite_displacement_distance():
    """Particle velocity v(t) (quadratic) that changes sign once: displacement or total distance."""
    for _ in range(100):
        k = _nonzero(-3, 3)
        a = random.choice([0, 0, 1])
        b = random.randint(a + 2, a + 6)
        r1 = random.randint(a + 1, b - 1)
        r2 = random.choice([r for r in range(a - 4, b + 5) if r < a or r > b])
        v = {2: k, 1: -k * (r1 + r2), 0: k * r1 * r2}
        F = {3: Fraction(k, 3), 2: Fraction(-k * (r1 + r2), 2), 1: Fraction(k * r1 * r2)}
        Fa, Fr, Fb = (_poly_eval(F, Fraction(t)) for t in (a, r1, b))
        i1, i2 = Fr - Fa, Fb - Fr
        if max(abs(i1), abs(i2)) <= 200:
            break
    ask = random.choice(["displacement", "total distance traveled"])
    value = Fb - Fa if ask == "displacement" else abs(i1) + abs(i2)
    F_tex = _plain(F, "t")
    problem = (
        f"A particle moves along the $x$-axis with velocity $v(t) = {_plain(v, 't')}$ meters per second, where $t$ is "
        f"measured in seconds and $0 \\le t \\le {b + 2}$. What is the {ask} of the particle, in meters, over the time "
        f"interval ${a} \\le t \\le {b}$? {_FRACTION_HINT}"
    )
    solution = frac_from(value)
    s = Steps()
    if ask == "displacement":
        s.step("Displacement is the definite integral of velocity.", rf"\int_{{{a}}}^{{{b}}} v(t)\,dt")
        s.step("Find an antiderivative with the power rule.", f"V(t) = {F_tex}")
        s.step("By the Fundamental Theorem of Calculus, subtract.",
               f"V({b}) - V({a}) = {_ftex(Fb)} - {paren(_ftex(Fa))} = {_ftex(value)}")
    else:
        s.step(rf"Total distance is $\int_{{{a}}}^{{{b}}} |v(t)|\,dt$. The velocity changes sign at $t = {r1}$, "
               "so split the integral there.")
        s.step("Find an antiderivative with the power rule.", f"V(t) = {F_tex}")
        s.step("Integrate $v$ on each piece.",
               rf"\int_{{{a}}}^{{{r1}}} v(t)\,dt = {_ftex(i1)}, \quad \int_{{{r1}}}^{{{b}}} v(t)\,dt = {_ftex(i2)}")
        s.step("Add the absolute values.", rf"\left|{_ftex(i1)}\right| + \left|{_ftex(i2)}\right| = {_ftex(value)}")
    s.answer(solution)
    return problem, solution, s.done()


@lib_angles_gen.trig_differentiation.ap_variant("ap_spring_velocity")
def _ap_trig_spring_velocity():
    """Position s(t) = A sin t + B cos t, t in seconds (so radians, whatever the card's angle unit); v(k*pi/6)."""
    A, B = _nonzero(-6, 6), _nonzero(-6, 6)
    k = random.randint(1, 11)
    t_tex = pi_tex(Fraction(k, 6))
    cp, cq = _cos_sixth(k)
    sp, sq = _sin_sixth(k)
    p, q = A * cp - B * sp, A * cq - B * sq
    value = _surd_value(p, q)
    solution = num(p) if q == 0 else num(value)
    pos = _join([_coef(A, r"\sin t"), _coef(B, r"\cos t")])
    vel = _join([_coef(A, r"\cos t"), _coef(-B, r"\sin t")])
    problem = (
        f"A weight attached to a spring moves up and down. Its position at time $t$ seconds is $s(t) = {pos}$ "
        f"centimeters, for $0 \\le t \\le 2\\pi$. What is the velocity of the weight, in centimeters per second, at time "
        f"$t = {t_tex}$? {_ROUND_IF}"
    )
    s = Steps()
    s.step(r"Velocity is the derivative of position. Use $\frac{d}{dt}\sin t = \cos t$ and "
           r"$\frac{d}{dt}\cos t = -\sin t$.", f"v(t) = s'(t) = {vel}")
    s.step(f"Use the exact values at $t = {t_tex}$.",
           rf"\sin {t_tex} = {_surd_tex(sp, sq)}, \quad \cos {t_tex} = {_surd_tex(cp, cq)}")
    tail = f" = {_surd_tex(p, q)}" + (rf" \approx {solution}" if q else "")
    s.step("Substitute.",
           rf"v\left({t_tex}\right) = {paren(A)}\left({_surd_tex(cp, cq)}\right) - {paren(B)}"
           rf"\left({_surd_tex(sp, sq)}\right)" + tail)
    s.answer(solution, lead=_ROUNDED if q else "The answer is")
    return problem, solution, s.done(), accept.exact(value)


# --- Limits ------------------------------------------------------------------------------

@calc.calc_limit_rational.ap_variant("ap_piecewise_value_trap")
def _ap_limit_piecewise_trap():
    """f is a 0/0 rational expression for x != a and a separate value at a; the limit ignores f(a)."""
    for _ in range(100):
        a = random.randint(-4, 4)
        p, q = _nonzero(-3, 3), random.randint(-6, 6)
        r = random.choice([0, 1, 1, 2, -1])
        s_ = _nonzero(-6, 6) if r == 0 else random.randint(-6, 6)
        if r * a + s_ != 0 and (p, q) != (r, s_):
            break
    top = {2: p, 1: q - p * a, 0: -q * a}
    bottom = {2: r, 1: s_ - r * a, 0: -s_ * a}
    limit = Fraction(p * a + q, r * a + s_)
    k = random.choice([v for v in range(-9, 10) if v != limit])
    N, D = _plain(top), _plain(bottom)
    problem = (
        rf"Let $f$ be the function defined by $f(x) = \begin{{cases}} \frac{{{N}}}{{{D}}} & \text{{for }} x \ne {a} \\ "
        rf"{k} & \text{{for }} x = {a} \end{{cases}}$. What is $\lim_{{x \to {a}}} f(x)$? {_FRACTION_HINT}"
    )
    solution = frac_from(limit)
    inner_top = _plain({1: p, 0: q})
    factor = _lin_factor(a)
    bottom_factored = f"{s_}{factor}" if r == 0 else f"{factor}({_plain({1: r, 0: s_})})"
    rest = f"{s_}" if r == 0 else _plain({1: r, 0: s_})
    s = Steps()
    s.step(rf"The limit as $x \to {a}$ depends only on the values of $f$ near ${a}$, not on $f({a}) = {k}$, "
           rf"so use the formula for $x \ne {a}$.")
    s.step(rf"Substituting $x = {a}$ gives $\frac{{0}}{{0}}$. Factor the numerator and the denominator.",
           rf"\frac{{{N}}}{{{D}}} = \frac{{{factor}({inner_top})}}{{{bottom_factored}}}")
    s.step(rf"Cancel ${factor}$ (allowed since $x \ne {a}$) and substitute $x = {a}$.",
           rf"\lim_{{x \to {a}}} \frac{{{inner_top}}}{{{rest}}} = {_divide(p * a + q, r * a + s_)}")
    s.answer(solution)
    return problem, solution, s.done()


@calc.calc_limit_conjugate.ap_variant("ap_radical_in_denominator")
def _ap_conjugate_radical_denominator():
    """MCQ: lim_{x->0} bx / (sqrt(cx + a^2) - a) = 2ab/c."""
    a, b, c = random.randint(1, 6), _nonzero(-6, 6), _nonzero(-5, 5)
    inner = _plain({1: c, 0: a * a})
    value = Fraction(2 * a * b, c)
    problem = (
        rf"What is $\lim_{{x \to 0}} \frac{{{_coef(b, 'x')}}}{{\sqrt{{{inner}}} - {a}}}$? {_FRACTION_HINT}"
    )
    solution = frac_from(value)
    s = Steps()
    s.step(rf"Substituting $x = 0$ gives $\frac{{0}}{{0}}$ (since $\sqrt{{{a * a}}} = {a}$). Multiply the numerator and "
           rf"the denominator by the conjugate $\sqrt{{{inner}}} + {a}$.")
    s.step("The denominator becomes a difference of squares.",
           rf"\left(\sqrt{{{inner}}} - {a}\right)\left(\sqrt{{{inner}}} + {a}\right) = ({inner}) - {a * a} = {_coef(c, 'x')}")
    after = (rf"{b}\left(\sqrt{{{inner}}} + {a}\right)", f"{b}({2 * a})")
    if c != 1:
        after = tuple(rf"\frac{{{part}}}{{{c}}}" for part in after)
    s.step("Cancel $x$ and substitute $x = 0$.",
           rf"\lim_{{x \to 0}} {after[0]} = {after[1]} = {_ftex(value)}")
    s.answer(solution)
    return problem, solution, s.done()


# --- Derivative rules ----------------------------------------------------------------------

@calc.calc_derivative_polynomial.ap_variant("ap_parallel_tangents")
def _ap_polynomial_parallel_tangents():
    """A cubic's tangent lines parallel to a given line: f'(x) = m has two integer solutions."""
    for _ in range(200):
        a = random.choice([1, -1, 2, -2])
        r1, r2 = sorted(random.sample(range(-4, 5), 2))
        m = _nonzero(-6, 6)
        if (3 * a * (r1 + r2)) % 2:
            continue
        B = -3 * a * (r1 + r2) // 2
        C = 3 * a * r1 * r2 + m
        if abs(C) <= 40:
            break
    else:
        a, r1, r2, m = 1, -1, 1, 3
        B, C = 0, 3 * a * r1 * r2 + m
    d = random.randint(-6, 6)
    f = {3: a, 2: B, 1: C, 0: d}
    c0 = random.randint(-9, 9)
    forms = accept.values([r1, r2], var="x")
    problem = (
        f"Let $f(x) = {_plain(f)}$. At what values of $x$ is the line tangent to the graph of $f$ parallel to the line "
        f"$y = {_plain({1: m, 0: c0})}$? {_LIST_HINT}"
    )
    fp = _poly_deriv(f)
    s = Steps()
    s.step(f"Parallel lines have equal slopes, so the tangent's slope must be ${m}$, the slope of the given line.")
    s.step("Differentiate with the power rule.", f"f'(x) = {_plain(fp)}")
    s.step(f"Set $f'(x) = {m}$ and solve.",
           rf"{_plain({2: 3 * a, 1: 2 * B, 0: C - m})} = 0 \Rightarrow {3 * a}{_lin_factor(r1)}{_lin_factor(r2)} = 0")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


def _f_table(xs, lo=-6, hi=6, nonzero_at=()):
    """Values of f and f' at `xs` (f' never 0 at the inputs in `nonzero_at`)."""
    f = [random.randint(lo, hi) for _ in xs]
    fp = [_nonzero(lo, hi) if x in nonzero_at else random.randint(lo, hi) for x in xs]
    return f, fp


@calc.calc_product_rule.ap_variant("ap_explicit_times_table")
def _ap_product_explicit_times_table():
    """h(x) = p(x) f(x) with p explicit and f, f' known only from a table; h'(a)."""
    p = random.choice([{2: 1}, {3: 1}, {1: _nonzero(2, 5)}, {1: _nonzero(-3, 3), 0: _nonzero(-5, 5)}])
    a = random.randint(-2, 4)
    xs = _table_xs([a], -2, 5)
    f, fp = _f_table(xs)
    i = xs.index(a)
    dp = _poly_deriv(p)
    pa, dpa = _poly_eval(p, a), _poly_eval(dp, a)
    value = dpa * f[i] + pa * fp[i]
    table = _grid(xs, [("f(x)", f), ("f'(x)", fp)])
    problem = (
        f"The table gives selected values of a differentiable function $f$ and its derivative $f'$. ${table}$ "
        f"Let $h(x) = {_times(p)}f(x)$. What is the value of $h'({a})$?"
    )
    solution = f"{value}"
    s = Steps()
    s.formula("The product rule", r"\frac{d}{dx}\left[u\,v\right] = u'v + uv'")
    s.step(f"Here $u = {_plain(p)}$, so $u' = {_plain(dp)}$, and $v = f(x)$.",
           rf"h'(x) = {_times(dp) if 0 not in dp else _plain(dp)}f(x) + {_times(p)}f'(x)")
    s.step(f"Read $f({a}) = {f[i]}$ and $f'({a}) = {fp[i]}$ from the table and substitute $x = {a}$.",
           f"h'({a}) = {paren(dpa)}({f[i]}) + {paren(pa)}({fp[i]}) = {value}")
    s.answer(solution)
    return problem, solution, s.done()


@calc.calc_quotient_rule.ap_variant("ap_explicit_and_table")
def _ap_quotient_explicit_and_table():
    """k(x) = f(x)/(ux + w) or p(x)/f(x), with f, f' from a table; k'(a)."""
    for _ in range(100):
        a = random.randint(-2, 4)
        xs = _table_xs([a], -2, 5)
        f, fp = _f_table(xs)
        i = xs.index(a)
        if random.random() < 0.5:
            d = {1: 1, 0: _nonzero(-4, 4)} if random.random() < 0.7 else {1: _nonzero(2, 3), 0: random.randint(-4, 4)}
            da = _poly_eval(d, a)
            if da == 0:
                continue
            top_tex, bottom_tex = "f(x)", _plain(d)
            u, du, v, dv = f[i], fp[i], da, d[1]
            names = ("f(x)", "f'(x)", _plain(d), str(d[1]))
        else:
            p = random.choice([{2: 1}, {1: 1, 0: _nonzero(-4, 4)}, {1: _nonzero(2, 4)}])
            if f[i] == 0:
                continue
            top_tex, bottom_tex = _plain(p), "f(x)"
            u, du, v, dv = _poly_eval(p, a), _poly_eval(_poly_deriv(p), a), f[i], fp[i]
            names = (_plain(p), _plain(_poly_deriv(p)), "f(x)", "f'(x)")
        break
    value = Fraction(du * v - u * dv, v * v)
    table = _grid(xs, [("f(x)", f), ("f'(x)", fp)])
    problem = (
        f"The table gives selected values of a differentiable function $f$ and its derivative $f'$. ${table}$ "
        rf"Let $k(x) = \frac{{{top_tex}}}{{{bottom_tex}}}$. What is the value of $k'({a})$? {_FRACTION_HINT}"
    )
    solution = frac_from(value)
    s = Steps()
    s.formula("The quotient rule", r"\frac{d}{dx}\left[\frac{u}{v}\right] = \frac{u'v - uv'}{v^2}")
    s.step(f"Here $u = {names[0]}$ and $v = {names[2]}$, with $u' = {names[1]}$ and $v' = {names[3]}$. "
           f"At $x = {a}$ the table and the formulas give $u = {u}$, $u' = {du}$, $v = {v}$, $v' = {dv}$.")
    s.substitute(rf"k'({a}) = \frac{{({du})({v}) - ({u})({dv})}}{{({v})^2}} = {_divide(du * v - u * dv, v * v)}",
                 text="Substitute.")
    s.answer(solution)
    return problem, solution, s.done()


@calc.calc_chain_rule.ap_variant("ap_table_composite")
def _ap_chain_table_composite():
    """h = (f(x))^n or f(u(x)) with u explicit, f and f' from a table; h'(a)."""
    form = random.choice(["power", "inner", "inner"])
    if form == "power":
        n = random.choice([2, 3])
        a = random.randint(-2, 4)
        xs = _table_xs([a], -2, 5)
        f, fp = _f_table(xs, -3, 3) if n == 3 else _f_table(xs, -5, 5)
        i = xs.index(a)
        value = n * f[i] ** (n - 1) * fp[i]
        h_tex = rf"\left(f(x)\right)^{{{n}}}"
    else:
        for _ in range(100):
            u = random.choice([{2: 1, 0: random.randint(-2, 3)}, {1: random.choice([2, 3, -1]), 0: random.randint(-3, 3)}])
            a = _nonzero(-2, 2)
            ua = _poly_eval(u, a)
            if -2 <= ua <= 7 and ua != a:
                break
        else:
            u, a, ua = {2: 1, 0: 1}, 1, 2
        xs = _table_xs([ua, a] if -2 <= a <= 7 else [ua], -2, 7)
        f, fp = _f_table(xs)
        du = _poly_eval(_poly_deriv(u), a)
        j = xs.index(ua)
        value = fp[j] * du
        h_tex = rf"f\left({_plain(u)}\right)"
    table = _grid(xs, [("f(x)", f), ("f'(x)", fp)])
    problem = (
        f"The table gives selected values of a differentiable function $f$ and its derivative $f'$. ${table}$ "
        f"Let $h(x) = {h_tex}$. What is the value of $h'({a})$?"
    )
    solution = f"{value}"
    s = Steps()
    if form == "power":
        s.formula("The chain rule for a power", r"\frac{d}{dx}\left[\left(f(x)\right)^n\right] = n\left(f(x)\right)^{n-1}f'(x)")
        s.step(f"Read $f({a}) = {f[i]}$ and $f'({a}) = {fp[i]}$ from the table and substitute.",
               f"h'({a}) = {n}({f[i]})" + ("" if n == 2 else f"^{{{n - 1}}}") + f"({fp[i]}) = {value}")
    else:
        s.formula("The chain rule", r"\frac{d}{dx}\left[f(u(x))\right] = f'(u(x))\,u'(x)")
        s.step(f"The inside function is $u(x) = {_plain(u)}$, so $u({a}) = {ua}$ and $u'(x) = {_plain(_poly_deriv(u))}$, "
               f"giving $u'({a}) = {du}$.")
        s.step(f"Read $f'({ua}) = {fp[j]}$ from the table (the derivative at the inside value ${ua}$, not at ${a}$).",
               f"h'({a}) = f'({ua}) \\cdot u'({a}) = ({fp[j]})({du}) = {value}")
    s.answer(solution)
    return problem, solution, s.done()


@calc.calc_derivative_exp_log_trig.ap_variant("ap_exp_or_log_of_table")
def _ap_exp_log_of_table():
    """h = e^{g(x)} or ln(g(x)) with g, g' from a table; h'(a), calculator-style rounding."""
    form = random.choice(["exp", "log"])
    a = random.randint(-1, 4)
    xs = _table_xs([a], -1, 5)
    i = xs.index(a)
    if form == "exp":
        g = [random.randint(-2, 2) for _ in xs]
    else:
        g = [random.randint(-4, 6) for _ in xs]
        g[i] = random.randint(1, 6)
    gp = [_nonzero(-5, 5) if x == a else random.randint(-5, 5) for x in xs]
    table = _grid(xs, [("g(x)", g), ("g'(x)", gp)])
    if form == "exp":
        value = gp[i] * math.exp(g[i])
        exact = Fraction(gp[i]) if g[i] == 0 else None
        h_tex = "e^{g(x)}"
    else:
        exact = Fraction(gp[i], g[i])
        value = float(exact)
        h_tex = r"\ln\left(g(x)\right)"
    solution = num(exact if exact is not None else value)
    rounded = exact is None or _rounded(solution, exact)
    problem = (
        f"The table gives selected values of a differentiable function $g$ and its derivative $g'$. ${table}$ "
        f"Let $h(x) = {h_tex}$. What is the value of $h'({a})$? {_ROUND_IF}"
    )
    s = Steps()
    if form == "exp":
        s.formula("By the chain rule, the derivative of $e^{g(x)}$", r"\frac{d}{dx}\left[e^{g(x)}\right] = e^{g(x)}\,g'(x)")
        s.step(f"Read $g({a}) = {g[i]}$ and $g'({a}) = {gp[i]}$ from the table and substitute.",
               f"h'({a}) = e^{{{g[i]}}}({gp[i]})" + (rf" \approx {solution}" if rounded else f" = {solution}"))
    else:
        s.formula("By the chain rule, the derivative of $\\ln(g(x))$",
                  r"\frac{d}{dx}\left[\ln g(x)\right] = \frac{g'(x)}{g(x)}")
        s.step(f"Read $g({a}) = {g[i]}$ and $g'({a}) = {gp[i]}$ from the table and substitute.",
               rf"h'({a}) = {_divide(gp[i], g[i])}" + (rf" \approx {solution}" if rounded else ""))
    s.answer(solution, lead=_ROUNDED if rounded else "The answer is")
    return problem, solution, s.done()


@calc.calc_higher_order_derivative.ap_variant("ap_second_derivative_log_power")
def _ap_second_derivative_log_power():
    """MCQ: y = a ln x + b x^n + c/x; d^2y/dx^2 at x0, exact."""
    a, b, n = _nonzero(-6, 6), _nonzero(-4, 4), random.randint(2, 4)
    c = random.choice([0, _nonzero(-6, 6)])
    x0 = random.choice([1, 2, 2])
    y_tex = _join([_coef(a, r"\ln x"), _coef(b, _xpow(n))] + ([_over_power(c, 1)] if c else []))
    d1 = _join([_over_power(a, 1), _coef(b * n, _xpow(n - 1))] + ([_over_power(-c, 2)] if c else []))
    d2 = _join([_over_power(-a, 2), _coef(b * n * (n - 1), _xpow(n - 2))] + ([_over_power(2 * c, 3)] if c else []))
    x = Fraction(x0)
    terms = [Fraction(-a) / x ** 2, b * n * (n - 1) * x ** (n - 2), Fraction(2 * c) / x ** 3]
    value = sum(terms)
    problem = rf"If $y = {y_tex}$, what is the value of $\frac{{d^2y}}{{dx^2}}$ at $x = {x0}$? {_FRACTION_HINT}"
    solution = frac_from(value)
    s = Steps()
    s.step(r"Differentiate once, using $\frac{d}{dx}\ln x = \frac{1}{x}$ and the power rule"
           + (r" (write $\frac{c}{x}$ as $cx^{-1}$)." if c else "."), rf"\frac{{dy}}{{dx}} = {d1}")
    s.step("Differentiate again.", rf"\frac{{d^2y}}{{dx^2}} = {d2}")
    s.step(f"Evaluate at $x = {x0}$.",
           rf"{_join([_ftex(t) for t in terms if t] or ['0'])} = {_ftex(value)}")
    s.answer(solution)
    return problem, solution, s.done()


@calc.calc_tangent_line.ap_variant("ap_tangent_x_intercept")
def _ap_tangent_x_intercept():
    """Where the tangent line at x = a (from a table of f, f') crosses the x-axis."""
    for _ in range(100):
        a = random.randint(-2, 5)
        xs = _table_xs([a], -2, 6)
        f, fp = _f_table(xs, -8, 8, nonzero_at=[a])
        i = xs.index(a)
        if f[i] != 0:
            break
    else:
        f[i] = 4
    ans = a - Fraction(f[i], fp[i])
    table = _grid(xs, [("f(x)", f), ("f'(x)", fp)])
    problem = (
        f"The table gives selected values of a differentiable function $f$ and its derivative $f'$. ${table}$ "
        f"At what value of $x$ does the line tangent to the graph of $f$ at $x = {a}$ cross the $x$-axis? {_FRACTION_HINT}"
    )
    forms = accept.value(ans, "x")
    s = Steps()
    s.step(f"The tangent line at $x = {a}$ passes through $({a}, {f[i]})$ with slope $f'({a}) = {fp[i]}$.",
           f"y - {paren(f[i])} = {fp[i]}(x - {paren(a)})")
    s.step("It crosses the $x$-axis where $y = 0$. Solve for $x$.",
           rf"0 - {paren(f[i])} = {fp[i]}(x - {paren(a)}) \Rightarrow x = {a} - {paren(tex_frac(f[i], fp[i]))}")
    s.step("Simplify.", f"x = {_ftex(ans)}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# --- Applications of derivatives -----------------------------------------------------------

def _fprime_at(xs, ys, x):
    """The piecewise-linear f' through the vertices, evaluated at x."""
    for (x1, y1), (x2, y2) in zip(zip(xs, ys), zip(xs[1:], ys[1:])):
        if x1 <= x <= x2:
            return y1 + Fraction(y2 - y1, x2 - x1) * (x - x1)
    raise ValueError(x)


def _sign_events(xs, ys):
    """Interior zeros of the piecewise-linear f' as (x, kind): "max", "min" or "touch"."""
    events = []
    for i in range(1, len(xs) - 1):
        if ys[i] == 0:
            left, right = ys[i - 1], ys[i + 1]
            kind = "max" if left > 0 > right else "min" if left < 0 < right else "touch"
            events.append((Fraction(xs[i]), kind))
    for i in range(len(xs) - 1):
        y1, y2 = ys[i], ys[i + 1]
        if y1 * y2 < 0:
            z = xs[i] + Fraction(y1 * (xs[i + 1] - xs[i]), y1 - y2)
            events.append((z, "max" if y1 > 0 else "min"))
    return sorted(events)


@calc.calc_extrema.ap_variant("ap_fprime_graph_in_words")
def _ap_extrema_fprime_graph():
    """The graph of f' is piecewise linear through stated points; where does f have a relative max (or min)?"""
    ask = random.choice(["max", "min"])
    for _ in range(500):
        xs = [random.randint(-6, -2)]
        for _ in range(5):
            xs.append(xs[-1] + random.choice([1, 2, 2, 3]))
        ys = [random.choice([-4, -3, -2, -1, 0, 0, 1, 2, 3, 4]) for _ in xs]
        if any(ys[i] == 0 == ys[i + 1] for i in range(len(xs) - 1)):
            continue
        events = _sign_events(xs, ys)
        hits = [z for z, kind in events if kind == ask]
        if len(hits) == 1 and len(events) >= 2 and all(z.denominator == 1 for z, _ in events):
            break
    else:
        xs = [-3, -1, 1, 2, 4, 6]
        ys = [2, 0, -3, -1, 0, 1] if ask == "min" else [-2, 0, 3, 1, 0, -2]
        events = _sign_events(xs, ys)
        hits = [z for z, kind in events if kind == ask]
    c = hits[0]
    word = "maximum" if ask == "max" else "minimum"
    pts = ", ".join(f"$({x}, {y})$" for x, y in zip(xs, ys))
    lo, hi = xs[0], xs[-1]
    problem = (
        f"The function $f$ is differentiable for ${lo} \\le x \\le {hi}$. The graph of $f'$, the derivative of $f$, "
        f"consists of line segments joining the points {pts}, in that order. On the open interval ${lo} < x < {hi}$, "
        f"at what value of $x$ does $f$ have a relative {word}?"
    )
    forms = accept.value(c, "x")
    bounds = [Fraction(lo)] + [z for z, _ in events] + [Fraction(hi)]
    pieces = []
    for left, right in zip(bounds, bounds[1:]):
        sign = ">" if _fprime_at(xs, ys, (left + right) / 2) > 0 else "<"
        pieces.append(f"$f'(x) {sign} 0$ for ${_ftex(left)} < x < {_ftex(right)}$")
    change = "positive to negative" if ask == "max" else "negative to positive"
    others = []
    for z, kind in events:
        if z == c:
            continue
        if kind == "touch":
            others.append(f"at $x = {_ftex(z)}$, $f'$ touches $0$ without changing sign, so $f$ has no extremum there")
        else:
            others.append(f"at $x = {_ftex(z)}$, $f'$ changes from "
                          f"{'positive to negative' if kind == 'max' else 'negative to positive'}, "
                          f"a relative {'maximum' if kind == 'max' else 'minimum'}")
    s = Steps()
    s.step(f"$f$ has a relative {word} where $f'$ changes sign from {change}.")
    s.step("Read the sign of $f'$ between its zeros from the points: " + "; ".join(pieces) + ".")
    s.step(f"So $f'$ changes from {change} only at $x = {_ftex(c)}$"
           + ("; " + "; ".join(others) if others else "") + ".")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc.calc_inflection_point.ap_variant("ap_factored_second_derivative")
def _ap_inflection_factored_second_derivative():
    """f'' given in factored form, with an even-power factor as the trap; the inflection x-values."""
    for _ in range(100):
        roots = random.sample(range(-5, 6), random.choice([2, 3]))
        exps = [random.choice([1, 1, 2, 3]) for _ in roots]
        if any(e % 2 for e in exps) and any(e % 2 == 0 for e in exps):
            break
    else:
        roots, exps = [-1, 2], [1, 2]
    lead = random.choice([1, 2, 3, -1, -2, 4])
    positive = random.choice([None, None, random.randint(1, 4)])
    factors = []
    for r, e in sorted(zip(roots, exps)):
        factors.append(_lin_factor(r) + ("" if e == 1 else f"^{{{e}}}"))
    if positive:
        factors.append(f"({_plain({2: 1, 0: positive})})")
    lead_tex = "" if lead == 1 else "-" if lead == -1 else str(lead)
    expr = lead_tex + "".join(factors)
    odd = sorted(r for r, e in zip(roots, exps) if e % 2)
    even = sorted(r for r, e in zip(roots, exps) if e % 2 == 0)
    forms = accept.values(odd, var="x")
    problem = (
        f"The second derivative of a function $f$ is given by $f''(x) = {expr}$. At what values of $x$ does the graph of "
        f"$f$ have a point of inflection? {_LIST_HINT}"
    )
    s = Steps()
    s.step("A point of inflection is where $f''$ changes sign.")
    zeros = ", ".join(str(r) for r in sorted(roots))
    s.step(f"$f''(x) = 0$ at $x = {zeros}$."
           + (f" The factor $({_plain({2: 1, 0: positive})})$ is always positive, so it never changes the sign." if positive else ""))
    s.step("A factor raised to an odd power changes sign at its zero; one raised to an even power does not. "
           f"So $f''$ changes sign at $x = {', '.join(map(str, odd))}$ but not at $x = {', '.join(map(str, even))}$.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc.calc_implicit_differentiation.ap_variant("ap_tangent_line_to_curve")
def _ap_implicit_tangent_line():
    """AP FRQ: the line tangent to an implicit curve at a given point, as y = mx + b."""
    for _ in range(300):
        A, B, C = random.randint(-3, 3), _nonzero(-4, 4), random.randint(-3, 3)
        D, E = random.choice([0, 0, _nonzero(-4, 4)]), random.choice([0, 0, _nonzero(-4, 4)])
        x0, y0 = _nonzero(-3, 3), _nonzero(-3, 3)
        den = B * x0 + 2 * C * y0 + E
        if den == 0 or (A == 0 and C == 0):
            continue
        m = Fraction(-(2 * A * x0 + B * y0 + D), den)
        b = y0 - m * x0
        if m.denominator <= 6 and b.denominator <= 6 and abs(m) <= 10:
            break
    K = A * x0 * x0 + B * x0 * y0 + C * y0 * y0 + D * x0 + E * y0
    lhs = _join([p for p in (_coef(A, "x^{2}") if A else "", _coef(B, "xy"), _coef(C, "y^{2}") if C else "",
                             _coef(D, "x") if D else "", _coef(E, "y") if E else "") if p])
    forms = accept.linear(m, b)
    problem = (
        f"Consider the curve given by ${lhs} = {K}$. The point $({x0}, {y0})$ is on the curve. Find the equation of the "
        "line tangent to the curve at this point. Write your answer in the form y = mx + b, using integers or "
        "fractions a/b for m and b."
    )
    deriv = _join([p for p in (_coef(2 * A, "x") if A else "", _coef(B, "y"), _coef(B, "xy'"),
                               _coef(2 * C, "yy'") if C else "", _ftex(D) if D else "", _coef(E, "y'") if E else "") if p])
    known = 2 * A * x0 + B * y0 + D
    y_prime = "y'"
    s = Steps()
    s.step(r"Differentiate both sides with respect to $x$. Use the product rule on $xy$ and write $y'$ for "
           r"$\frac{dy}{dx}$.", f"{deriv} = 0")
    s.step(f"Substitute $x = {x0}$ and $y = {y0}$, then solve for $y'$.",
           rf"{_join([p for p in (_ftex(known) if known else '', _coef(den, y_prime)) if p])} = 0 "
           rf"\Rightarrow y' = {_ftex(m)}")
    s.step("Use point-slope form and solve for $y$.",
           f"y - {paren(y0)} = {_ftex(m)}(x - {paren(x0)}) \\Rightarrow y = {_plain({1: m, 0: b}) if m else _ftex(b)}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc.calc_lhopital.ap_variant("ap_table_zero_over_zero")
def _ap_lhopital_table():
    """f(a) = g(a) = 0 in a table of f, f', g, g'; lim_{x->a} f/g = f'(a)/g'(a)."""
    a = random.randint(-1, 4)
    xs = _table_xs([a], -1, 5)
    i = xs.index(a)
    f = [_nonzero(-6, 6) for _ in xs]
    g = [_nonzero(-6, 6) for _ in xs]
    f[i] = g[i] = 0
    fp = [_nonzero(-6, 6) if x == a else random.randint(-6, 6) for x in xs]
    gp = [_nonzero(-6, 6) if x == a else random.randint(-6, 6) for x in xs]
    value = Fraction(fp[i], gp[i])
    table = _grid(xs, [("f(x)", f), ("f'(x)", fp), ("g(x)", g), ("g'(x)", gp)])
    problem = (
        f"The functions $f$ and $g$ have continuous derivatives for all real numbers. The table gives selected values "
        rf"of $f$, $g$ and their derivatives. ${table}$ What is $\lim_{{x \to {a}}} \frac{{f(x)}}{{g(x)}}$? "
        f"{_FRACTION_HINT}"
    )
    solution = frac_from(value)
    s = Steps()
    s.step(rf"Direct substitution gives $\frac{{f({a})}}{{g({a})}} = \frac{{0}}{{0}}$, an indeterminate form, so "
           "L'Hopital's Rule applies.")
    s.formula("L'Hopital's Rule",
              rf"\lim_{{x \to {a}}} \frac{{f(x)}}{{g(x)}} = \lim_{{x \to {a}}} \frac{{f'(x)}}{{g'(x)}} = \frac{{f'({a})}}{{g'({a})}}")
    s.step("Read the derivatives from the table.",
           rf"\frac{{f'({a})}}{{g'({a})}} = \frac{{{fp[i]}}}{{{gp[i]}}}" + ("" if gp[i] == 1 else f" = {_ftex(value)}"))
    s.answer(solution)
    return problem, solution, s.done()


_TRIG_POINTS = [Fraction(1, 6), Fraction(1, 3), Fraction(1, 2), Fraction(2, 3), Fraction(5, 6), Fraction(1)]


@calc.calc_limit_definition_derivative.ap_variant("ap_recognize_transcendental")
def _ap_definition_recognize_transcendental():
    """Recognize lim (f(a+h) - f(a))/h as f'(a) for ln, sqrt, e^x, sin or cos (radians)."""
    kind = random.choice(["ln", "sqrt", "exp", "sin", "cos"])
    alternatives = []
    if kind == "ln":
        a = random.randint(2, 9)
        expr = rf"\frac{{\ln({a} + h) - \ln {a}}}{{h}}"
        f_tex, fp_tex, a_tex = r"\ln x", r"\frac{1}{x}", str(a)
        value = Fraction(1, a)
        solution, hint, shown = frac_from(value), _FRACTION_HINT, rf"\frac{{1}}{{{a}}}"
    elif kind == "sqrt":
        r = random.randint(2, 9)
        a = r * r
        expr = rf"\frac{{\sqrt{{{a} + h}} - {r}}}{{h}}"
        f_tex, fp_tex, a_tex = r"\sqrt{x}", r"\frac{1}{2\sqrt{x}}", str(a)
        value = Fraction(1, 2 * r)
        solution, hint, shown = frac_from(value), _FRACTION_HINT, rf"\frac{{1}}{{2\sqrt{{{a}}}}} = \frac{{1}}{{{2 * r}}}"
    elif kind == "exp":
        a = random.choice([1, 2, 3, -1])
        expr = rf"\frac{{e^{{{a} + h}} - e^{{{a}}}}}{{h}}"
        f_tex, fp_tex, a_tex = "e^{x}", "e^{x}", str(a)
        solution, hint = num(math.exp(a)), _ROUND
        shown = rf"e^{{{a}}} \approx {solution}"
    else:
        t = random.choice(_TRIG_POINTS)
        k = int(t * 6)
        a_tex = pi_tex(t)
        expr = rf"\frac{{\{kind}\left({a_tex} + h\right) - \{kind}\left({a_tex}\right)}}{{h}}"
        f_tex = rf"\{kind} x"
        if kind == "sin":
            fp_tex, (p, q) = r"\cos x", _cos_sixth(k)
        else:
            fp_tex, (p, q) = r"-\sin x", tuple(-v for v in _sin_sixth(k))
        v = _surd_value(p, q)
        solution, hint = (num(p) if q == 0 else num(v)), _ROUND_IF
        shown = _surd_tex(p, q) if p or q else "0"
        if q:
            shown += rf" \approx {solution}"
        alternatives = accept.exact(v)
    rounded = kind == "exp" or (kind in ("sin", "cos") and "approx" in shown)
    problem = rf"What is $\lim_{{h \to 0}} {expr}$? {hint}"
    s = Steps()
    s.step(rf"This limit is the definition of the derivative, $f'(a) = \lim_{{h \to 0}} \frac{{f(a + h) - f(a)}}{{h}}$, "
           rf"with $f(x) = {f_tex}$ and $a = {a_tex}$.")
    s.step("Differentiate $f$.", f"f'(x) = {fp_tex}")
    s.step(f"Evaluate at $x = {a_tex}$.", rf"f'\left({a_tex}\right) = {shown}")
    s.answer(solution, lead=_ROUNDED if rounded else "The answer is")
    return problem, solution, s.done(), alternatives


@calc.calc_related_rates.ap_variant("ap_particle_on_curve")
def _ap_related_rates_particle_on_curve():
    """A particle on y = f(x): dy/dt from dx/dt, or dx/dt from dy/dt, at an instant."""
    for _ in range(100):
        n = random.choice([2, 3])
        f = {n: _nonzero(-3, 3), 1: random.randint(-5, 5), 0: random.randint(-5, 5)}
        x0 = random.randint(-3, 3)
        slope = _poly_eval(_poly_deriv(f), x0)
        if slope != 0:
            break
    r = _nonzero(-5, 5)
    forward = random.random() < 0.6
    curve = _plain(f)
    if forward:
        value = Fraction(slope * r)
        problem = (
            rf"A particle moves along the curve $y = {curve}$ so that $\frac{{dx}}{{dt}} = {r}$ units per second at all "
            rf"times. At the instant when $x = {x0}$, what is $\frac{{dy}}{{dt}}$, in units per second?"
        )
    else:
        value = Fraction(r, slope)
        problem = (
            rf"A particle moves along the curve $y = {curve}$ so that its $y$-coordinate changes at the constant rate "
            rf"$\frac{{dy}}{{dt}} = {r}$ units per second. At the instant when $x = {x0}$, what is $\frac{{dx}}{{dt}}$, "
            f"in units per second? {_FRACTION_HINT}"
        )
    solution = frac_from(value)
    s = Steps()
    s.step("Differentiate both sides of the curve's equation with respect to $t$ (chain rule).",
           rf"\frac{{dy}}{{dt}} = \left({_plain(_poly_deriv(f))}\right)\frac{{dx}}{{dt}}")
    s.step(f"At $x = {x0}$, the factor ${_plain(_poly_deriv(f))}$ equals ${slope}$.",
           rf"\frac{{dy}}{{dt}} = {slope}\,\frac{{dx}}{{dt}}")
    if forward:
        s.step(f"Substitute $\\frac{{dx}}{{dt}} = {r}$.", rf"\frac{{dy}}{{dt}} = {paren(slope)}({r}) = {_ftex(value)}")
    else:
        s.step(f"Substitute $\\frac{{dy}}{{dt}} = {r}$ and solve.",
               rf"{r} = {slope}\,\frac{{dx}}{{dt}} \Rightarrow \frac{{dx}}{{dt}} = {_divide(r, slope)}")
    s.answer(solution)
    return problem, solution, s.done()


_MVT_MODELS = [
    # (opening, name, what the value measures, time unit, (A choices), (B choices), (k choices), (b choices))
    ("The temperature of a cup of coffee", "T", "is measured in degrees Celsius", "minutes",
     (20, 21, 22, 25), (50, 60, 65, 70, 75), (Fraction(-1, 10), Fraction(-1, 20), Fraction(-2, 25), Fraction(-3, 20)),
     (10, 12, 15, 20)),
    ("The number of bacteria in a culture", "P", "is the number of bacteria", "hours",
     (0,), (100, 150, 200, 250, 400), (Fraction(1, 20), Fraction(1, 10), Fraction(1, 5), Fraction(3, 10)), (4, 5, 6, 8)),
    ("The amount of a medication in a patient's bloodstream", "M", "is measured in milligrams", "hours",
     (0,), (200, 250, 300, 400, 500), (Fraction(-1, 5), Fraction(-3, 10), Fraction(-3, 20), Fraction(-1, 4)), (3, 4, 5, 6)),
]


@calc.calc_mvt_find_c.ap_variant("ap_exponential_model")
def _ap_mvt_exponential_model():
    """Calculator-active: the time c the MVT guarantees for an exponential model, rounded to 3 dp."""
    opening, F, unit, per, As, Bs, ks, bs = random.choice(_MVT_MODELS)
    A, B, k, b = random.choice(As), random.choice(Bs), random.choice(ks), random.choice(bs)
    a = random.choice([0, 0, 1, 2])
    kf = float(k)
    avg = B * (math.exp(kf * b) - math.exp(kf * a)) / (b - a)
    c = math.log((math.exp(kf * b) - math.exp(kf * a)) / (kf * (b - a))) / kf
    solution = num(c)
    model = (f"{A} + " if A else "") + f"{B}e^{{{num(k)}t}}"
    problem = (
        f"{opening} is modeled by ${F}(t) = {model}$, where ${F}(t)$ {unit} and $t$ is measured in "
        f"{per}, for $0 \\le t \\le {b + 2}$. By the Mean Value Theorem, there is a time $t = c$, with ${a} < c < {b}$, at "
        f"which the instantaneous rate of change of ${F}$ equals the average rate of change of ${F}$ over "
        f"${a} \\le t \\le {b}$. Find $c$. {_ROUND}"
    )

    def e_at(t):
        return "1" if t == 0 else f"e^{{{num(k * t)}}}"
    s = Steps()
    s.step(f"The average rate of change of ${F}$ on ${a} \\le t \\le {b}$ is",
           rf"\frac{{{F}({b}) - {F}({a})}}{{{b} - {a}}} = \frac{{{B}\left({e_at(b)} - {e_at(a)}\right)}}{{{b - a}}} "
           rf"\approx {num(avg)}")
    s.step("Differentiate the model.", rf"{F}'(t) = {num(B * k)}e^{{{num(k)}t}}")
    s.step(f"Set ${F}'(c)$ equal to the average rate and solve for $c$ with the natural logarithm.",
           rf"{num(B * k)}e^{{{num(k)}c}} = \frac{{{B}\left({e_at(b)} - {e_at(a)}\right)}}{{{b - a}}} \Rightarrow "
           rf"c = \frac{{1}}{{{num(k)}}}\ln\left(\frac{{{e_at(b)} - {e_at(a)}}}{{{num(k)}({b - a})}}\right) \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


def _implicit_rates_curve():
    """A polynomial curve F(x, y) = K with a mixed term, a point on it, and F_x, F_y nonzero there."""
    for _ in range(300):
        picks = random.sample(_MONOMIALS[:7], random.choice([2, 3]))
        if not any(i and j for i, j in picks) or not any(i for i, _ in picks) or not any(j for _, j in picks):
            continue
        poly = {ij: _nonzero(-3, 3) if len(picks) == 3 else random.randint(1, 3) for ij in picks}
        x0, y0 = random.randint(1, 4), random.choice([1, 1, 2, 2, 3, -1, -2])
        fx, fy = _partials(poly)
        a, b = _xy_eval(fx, x0, y0), _xy_eval(fy, x0, y0)
        K = _xy_eval(poly, x0, y0)
        if a and b and abs(K) <= 99 and Fraction(a, b).denominator <= 9 and Fraction(b, a).denominator <= 9:
            return poly, K, x0, y0, a, b
    return {(0, 3): 1, (1, 1): 1}, 24, 4, 2, 2, 16


_DX, _DY = r"\frac{dx}{dt}", r"\frac{dy}{dt}"


@calc.calc_related_rates.ap_variant("ap_implicit_curve_rates")
def _ap_related_rates_implicit_curve():
    """FRQ style: a particle on an implicit curve; one coordinate's rate at a point gives the other's."""
    poly, K, x0, y0, a, b = _implicit_rates_curve()
    fx, fy = _partials(poly)
    given = random.choice("xy")
    other = "y" if given == "x" else "x"
    r = _nonzero(-5, 5)
    # F_x x' + F_y y' = 0 at the point: a x' + b y' = 0.
    value = Fraction(-a * r, b) if given == "x" else Fraction(-b * r, a)
    if random.random() < 0.5:
        word = "increasing" if r > 0 else "decreasing"
        moment = (f"At the instant the particle is at the point $({x0}, {y0})$, the ${given}$-coordinate of the "
                  f"particle's position is {word} at a rate of ${abs(r)}$ units per second. At that instant, what is "
                  f"the rate of change of the ${other}$-coordinate of the particle's position with respect to time, "
                  "in units per second?")
    else:
        moment = (rf"At the instant when the particle is at the point $({x0}, {y0})$, $\frac{{d{given}}}{{dt}} = {r}$ "
                  rf"units per second. Find $\frac{{d{other}}}{{dt}}$ at that instant, in units per second.")
    problem = (f"For time $t \\ge 0$, a particle moves along the curve defined by the equation "
               f"${_xy_tex(poly)} = {K}$. {moment} {_FRACTION_HINT}")
    solution = frac_from(value)
    s = Steps()
    s.step(r"Differentiate both sides with respect to $t$. Each term needs the chain rule, and a product of $x$ "
           r"and $y$ the product rule; collect the $\frac{dx}{dt}$ and $\frac{dy}{dt}$ terms.",
           rf"\left({_xy_tex(fx)}\right)\frac{{dx}}{{dt}} + \left({_xy_tex(fy)}\right)\frac{{dy}}{{dt}} = 0")
    s.step(f"Substitute $x = {x0}$ and $y = {y0}$.",
           _join([_coef(a, _DX), _coef(b, _DY)]) + " = 0")
    if given == "x":
        s.step(rf"Substitute $\frac{{dx}}{{dt}} = {r}$ and solve for $\frac{{dy}}{{dt}}$.",
               _join([str(a * r), _coef(b, _DY)]) + rf" = 0 \Rightarrow {_DY} = {_divide(-a * r, b)}")
    else:
        s.step(rf"Substitute $\frac{{dy}}{{dt}} = {r}$ and solve for $\frac{{dx}}{{dt}}$.",
               _join([_coef(a, _DX), str(b * r)]) + rf" = 0 \Rightarrow {_DX} = {_divide(-b * r, a)}")
    s.answer(solution)
    return problem, solution, s.done()
