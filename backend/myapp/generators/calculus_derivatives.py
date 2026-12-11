r"""AP Calculus derivative generators (AP Units 2-3).

Rates of change, derivative estimates from tables, differentiability, normal
lines, making a piecewise function differentiable, the power rule with
rational exponents, derivatives of inverse functions and inverse trig
functions, plus extra question types for the existing "Chain Rule at a Point"
topic (``calculus.calc_chain_rule``).

Every generator returns ``(problem, solution, steps, accepted)``: ``accepted``
lists the other correct ways to type the answer (see ``_accept``).
"""
import functools
import math
import random
import re
from fractions import Fraction

from . import _accept as accept
from . import calculus as calc
from ._format import frac_from, num
from ._registry import register
from ._steps import Steps, paren
from ._variants import with_variants
from .calculus import _at, _coef, _divide, _ftex, _poly_deriv, _poly_eval, _poly_tex

_FRACTION_HINT = "Express your answer as a fraction in the form a/b, or an integer."
_ROUND = "Round your answer to the nearest thousandth."
_ROUNDED = "Rounded to the nearest thousandth, the answer is"


def _nonzero(lo, hi):
    return random.choice([i for i in range(lo, hi + 1) if i != 0])


def _rand_poly(degree, lo=-5, hi=5):
    poly = {e: random.randint(lo, hi) for e in range(degree)}
    poly[degree] = _nonzero(lo, hi)
    return poly


def _grid(rows):
    """A LaTeX table (for inside ``$...$``): one labelled row per ``(label, values)``."""
    cols = "c|" + "c" * len(rows[0][1])
    body = r" \\ \hline ".join(" & ".join([label] + [str(v) for v in vals]) for label, vals in rows)
    return rf"\begin{{array}}{{{cols}}} {body} \end{{array}}"


def _shift(c):
    """``x - c`` in LaTeX (``x`` when c is 0, ``x + 2`` when c is -2)."""
    return _poly_tex({1: 1, 0: -c})


def _wrapped(c):
    """``(x - c)`` with parentheses, or bare ``x`` when c is 0."""
    return "x" if c == 0 else f"({_shift(c)})"


def _line_forms(m, b):
    """Accepted spellings of ``y = mx + b``; canonical writes a fractional slope as ``(p/q)x``."""
    forms = accept.linear(m, b)
    if Fraction(m).denominator != 1:
        preferred = next(f for f in forms if "(" in f)
        forms = [preferred] + [f for f in forms if f != preferred]
    return forms


def _short(max_den=12, max_num=99):
    """Redraw the decorated generator until every number in its answer is short.

    Keeps answers to friendly fractions: denominators at most `max_den`,
    numerators (and integers) at most `max_num` in size.
    """
    def decorate(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            for _ in range(1000):
                out = fn(*args, **kwargs)
                tokens = re.findall(r"(\d+)(?:/(\d+))?", out[1])
                if all(int(n) <= max_num and int(d or 1) <= max_den for n, d in tokens):
                    return out
            return out
        return wrapper
    return decorate


def _exact(value):
    """The answer as a 4-tuple tail: canonical text and its accepted forms."""
    forms = accept.value(value)
    return forms[0], forms[1:]


# ------------------------- 1. average and instantaneous rate -------------------------

@register
@with_variants
@_short(max_num=60)
def calc_average_rate_of_change(min_a=-3, max_a=3, max_width=4):
    r"""Average and Instantaneous Rate of Change

    Average rate of change of a polynomial on $[a, b]$, as an exact value.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Find the average rate of change of $f(x) = x^{2} - 3x + 1$ on $[-1, 2]$. | $-2$ |
    """
    poly = _rand_poly(random.randint(2, 3), -4, 4)
    a = random.randint(min_a, max_a)
    b = a + random.randint(1, max_width)
    fa, fb = _poly_eval(poly, a), _poly_eval(poly, b)
    ans = Fraction(fb - fa, b - a)
    problem = (
        f"Find the average rate of change of $f(x) = {_poly_tex(poly)}$ on the interval "
        f"$[{a}, {b}]$. {_FRACTION_HINT}"
    )
    solution, accepted = _exact(ans)
    s = Steps()
    s.formula("The average rate of change of $f$ on $[a, b]$", r"\frac{f(b) - f(a)}{b - a}")
    s.step("Evaluate $f$ at both endpoints.", rf"f({b}) = {_at(poly, b)}, \quad f({a}) = {_at(poly, a)}")
    s.substitute(rf"\frac{{{fb} - {paren(fa)}}}{{{b} - {paren(a)}}} = {_divide(fb - fa, b - a)}",
                 text="Substitute and divide.")
    s.answer(solution)
    return problem, solution, s.done(), accepted


@calc_average_rate_of_change.variant("instantaneous")
@_short(max_num=60)
def _rate_instantaneous(min_c=-3, max_c=3):
    """Instantaneous rate of change of a polynomial at x = c (the derivative)."""
    poly = _rand_poly(random.randint(2, 3), -4, 4)
    c = random.randint(min_c, max_c)
    d = _poly_deriv(poly)
    ans = _poly_eval(d, c)
    problem = f"Find the instantaneous rate of change of $f(x) = {_poly_tex(poly)}$ at $x = {c}$."
    solution, accepted = _exact(ans)
    s = Steps()
    s.step(f"The instantaneous rate of change at $x = {c}$ is the derivative $f'({c})$.")
    s.step("Differentiate with the power rule.", f"f'(x) = {_poly_tex(d)}")
    s.step(f"Evaluate at $x = {c}$.", f"f'({c}) = {_at(d, c)}")
    s.answer(solution)
    return problem, solution, s.done(), accepted


# (description, function letter, unit, unit abbreviation, time unit, its abbreviation, start range)
_RATE_CONTEXTS = [
    ("The temperature of a cup of coffee", "T", "degrees Celsius", "°C", "minute", "min", (60, 90)),
    ("The amount of water in a tank", "W", "liters", "L", "hour", "hr", (20, 80)),
    ("The height of a plant", "H", "centimeters", "cm", "week", "wk", (5, 30)),
    ("The number of people in a line", "P", "people", "people", "minute", "min", (10, 40)),
]


def _unit_forms(value_text, unit, unit_abbr, per, per_abbr):
    """``value unit per time`` in full and abbreviated spellings."""
    forms = []
    for u in dict.fromkeys([unit, unit_abbr]):
        for t in dict.fromkeys([per, per_abbr]):
            forms += [f"{value_text} {u} per {t}", f"{value_text} {u}/{t}"]
    return forms


@calc_average_rate_of_change.variant("from_table")
@_short()
def _rate_from_table():
    """Average rate of change of a measured quantity over two table times."""
    desc, F, unit, unit_abbr, per, per_abbr, (lo, hi) = random.choice(_RATE_CONTEXTS)
    times = [0]
    for _ in range(4):
        times.append(times[-1] + random.randint(1, 4))
    values = [random.randint(lo, hi)]
    for _ in range(4):
        values.append(max(0, values[-1] + random.randint(-9, 9)))
    i, j = sorted(random.sample(range(5), 2))
    t1, t2, v1, v2 = times[i], times[j], values[i], values[j]
    ans = Fraction(v2 - v1, t2 - t1)
    table = _grid([(f"t \\text{{ ({per}s)}}", times), (f"{F}(t)", values)])
    problem = (
        f"{desc}, ${F}(t)$ {unit}, is measured at selected times $t$ {per}s, as shown in the table. "
        f"${table}$ Find the average rate of change of ${F}(t)$ over the interval ${t1} \\le t \\le {t2}$, "
        f"in {unit} per {per}. {_FRACTION_HINT}"
    )
    solution = frac_from(ans)
    accepted = accept.words(solution, *_unit_forms(solution, unit, unit_abbr, per, per_abbr))[1:]
    s = Steps()
    s.formula(f"The average rate of change of ${F}$ from $t = a$ to $t = b$",
              rf"\frac{{{F}(b) - {F}(a)}}{{b - a}}")
    s.step("Read the two values from the table.", rf"{F}({t1}) = {v1}, \quad {F}({t2}) = {v2}")
    s.substitute(rf"\frac{{{v2} - {v1}}}{{{t2} - {t1}}} = {_divide(v2 - v1, t2 - t1)}",
                 text="Substitute and divide.")
    s.answer(solution, lead=f"The answer, in {unit} per {per}, is")
    return problem, solution, s.done(), accepted


# ------------------------- 2. estimate a derivative from a table -------------------------

def _derivative_table():
    """Unequally spaced x-values (at least one gap of 2 or more) and integer f-values."""
    while True:
        gaps = [random.randint(1, 4) for _ in range(4)]
        if max(gaps) >= 2 and len(set(gaps)) > 1:
            break
    xs = [random.randint(0, 3)]
    for g in gaps:
        xs.append(xs[-1] + g)
    fs = [random.randint(-5, 10)]
    for _ in range(4):
        fs.append(fs[-1] + random.randint(-8, 8))
    return xs, fs


@register
@with_variants
def calc_estimate_derivative_table():
    r"""Estimate a Derivative from a Table

    Unequally spaced table of $f$; estimate $f'(c)$ for a $c$ between two table
    values with the difference quotient over the smallest interval containing $c$.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Table x: 1, 2, 5, 7, 8; f: 3, 4, 10, 6, 5. Estimate $f'(3)$. | $2$ |
    """
    xs, fs = _derivative_table()
    i = random.choice([k for k in range(4) if xs[k + 1] - xs[k] >= 2])
    c = random.randint(xs[i] + 1, xs[i + 1] - 1)
    x1, x2, f1, f2 = xs[i], xs[i + 1], fs[i], fs[i + 1]
    ans = Fraction(f2 - f1, x2 - x1)
    problem = (
        f"The function $f$ is differentiable, and selected values of $f$ are shown in the table. "
        f"${_grid([('x', xs), ('f(x)', fs)])}$ Using the difference quotient over the smallest interval "
        f"in the table that contains $x = {c}$, estimate $f'({c})$. {_FRACTION_HINT}"
    )
    solution, accepted = _exact(ans)
    s = Steps()
    s.step(
        f"$x = {c}$ is not in the table. The closest table values on either side are "
        f"$x = {x1}$ and $x = {x2}$, so $f'({c})$ is about the slope of the secant line between them."
    )
    s.formula("The difference quotient", rf"f'({c}) \approx \frac{{f({x2}) - f({x1})}}{{{x2} - {x1}}}")
    s.substitute(rf"\frac{{{f2} - {paren(f1)}}}{{{x2} - {x1}}} = {_divide(f2 - f1, x2 - x1)}",
                 text="Substitute the table values and divide.")
    s.answer(solution)
    return problem, solution, s.done(), accepted


@calc_estimate_derivative_table.variant("at_table_point")
def _estimate_at_table_point():
    """Estimate f'(x_i) at a table point from its two neighbours (a symmetric-style quotient)."""
    xs, fs = _derivative_table()
    i = random.randint(1, 3)
    c = xs[i]
    x1, x2, f1, f2 = xs[i - 1], xs[i + 1], fs[i - 1], fs[i + 1]
    ans = Fraction(f2 - f1, x2 - x1)
    problem = (
        f"The function $f$ is differentiable, and selected values of $f$ are shown in the table. "
        f"${_grid([('x', xs), ('f(x)', fs)])}$ Estimate $f'({c})$ using the difference quotient between "
        f"the table values just before and just after $x = {c}$. {_FRACTION_HINT}"
    )
    solution, accepted = _exact(ans)
    s = Steps()
    s.step(f"The table values just before and after $x = {c}$ are at $x = {x1}$ and $x = {x2}$.")
    s.formula("The difference quotient", rf"f'({c}) \approx \frac{{f({x2}) - f({x1})}}{{{x2} - {x1}}}")
    s.substitute(rf"\frac{{{f2} - {paren(f1)}}}{{{x2} - {x1}}} = {_divide(f2 - f1, x2 - x1)}",
                 text="Substitute the table values and divide.")
    s.answer(solution)
    return problem, solution, s.done(), accepted


# ------------------------- 3. differentiability and continuity -------------------------

def _frac_over(coef, base):
    r"""``coef / base`` in LaTeX with the sign out front: ``-\frac{2}{3(x - 1)^{1/3}}``."""
    sign = "-" if coef < 0 else ""
    c = abs(coef)
    den = "" if c.denominator == 1 else str(c.denominator)
    return rf"{sign}\frac{{{c.numerator}}}{{{den}{base}}}"


def _plus(poly):
    """``+ poly`` (or ``- ...``) to append to a term; empty for the zero polynomial."""
    tex = _poly_tex({e: c for e, c in poly.items() if c != 0})
    if tex == "0":
        return ""
    return f" - {tex[1:]}" if tex.startswith("-") else f" + {tex}"


@register
@with_variants
def calc_differentiability(min_c=-4, max_c=4):
    r"""Differentiability and Continuity

    Where is $a|x - c| + g(x)$ (a corner) or $a(x - c)^{1/3} + g(x)$ (a vertical
    tangent) not differentiable?

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | At what value of $x$ is $f(x) = 3|x - 2| + x^{2}$ not differentiable? | $2$ |
    """
    c = random.randint(min_c, max_c)
    a = _nonzero(-5, 5)
    rest = _rand_poly(random.randint(1, 2), -4, 4)
    rest_d = _poly_deriv(rest)
    kind = random.choice(["abs", "root"])
    s = Steps()
    if kind == "abs":
        term = _coef(a, f"|{_shift(c)}|")
        left, right = _poly_eval(rest_d, c) - a, _poly_eval(rest_d, c) + a
        s.step(
            f"Polynomials are differentiable everywhere, so only the absolute value can cause trouble. "
            f"$|{_shift(c)}|$ has a corner where ${_shift(c)} = 0$, at $x = {c}$."
        )
        s.step(
            f"Compare the one-sided slopes at $x = {c}$: to the left $|{_shift(c)}|$ has slope $-1$, "
            f"to the right slope $1$.",
            rf"f'_-({c}) = {_ftex(-a)} + {paren(_poly_eval(rest_d, c))} = {left}, \quad "
            rf"f'_+({c}) = {a} + {paren(_poly_eval(rest_d, c))} = {right}",
        )
        s.step(f"The one-sided slopes differ, so $f$ has a corner and is not differentiable at $x = {c}$.")
    else:
        term = _coef(a, f"{_wrapped(c)}^{{1/3}}")
        s.step(
            "Polynomials are differentiable everywhere, so only the cube root term can cause trouble. "
            "Differentiate with the power rule.",
            rf"f'(x) = {_frac_over(Fraction(a, 3), f'{_wrapped(c)}^{{2/3}}')}{_plus(rest_d)}",
        )
        s.step(
            f"The denominator is $0$ at $x = {c}$, so $f'({c})$ is undefined: as $x \\to {c}$, $|f'(x)|$ grows "
            f"without bound and the graph has a vertical tangent there."
        )
    problem = (
        f"The function $f(x) = {term}{_plus(rest)}$ is continuous for all real numbers. "
        f"At what value of $x$ is $f$ not differentiable?"
    )
    forms = accept.value(c, var="x")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


_CLASSIFY_FORMS = {
    "differentiable": ("differentiable", "differentiable and continuous", "continuous and differentiable",
                       "both", "both continuous and differentiable"),
    "continuous but not differentiable": (
        "continuous but not differentiable", "continuous, not differentiable", "continuous not differentiable",
        "continuous only", "continuous and not differentiable"),
    "not continuous": ("not continuous", "discontinuous", "neither", "neither continuous nor differentiable",
                       "not continuous and not differentiable", "not continuous or differentiable"),
}


@calc_differentiability.variant("piecewise_classify")
def _differentiability_piecewise():
    """Classify a quadratic/linear piecewise function at its break point."""
    c = random.randint(-2, 3)
    p = {2: _nonzero(-3, 3), 1: random.randint(-4, 4), 0: random.randint(-5, 5)}
    pc, pd = _poly_eval(p, c), _poly_eval(_poly_deriv(p), c)
    outcome = random.choice(list(_CLASSIFY_FORMS))
    if outcome == "differentiable":
        m = pd
    else:
        m = random.choice([v for v in range(pd - 4, pd + 5) if v != pd and v != 0])
    k = pc - m * c
    if outcome == "not continuous":
        k += _nonzero(-4, 4)
    q = {1: m, 0: k}
    qc = _poly_eval(q, c)
    problem = (
        rf"Let $f(x) = \begin{{cases}} {_poly_tex(p)}, & x \le {c} \\ {_poly_tex(q)}, & x > {c} \end{{cases}}$. "
        f"Which describes $f$ at $x = {c}$?"
    )
    s = Steps()
    s.step(
        f"Continuity first: evaluate each piece at $x = {c}$ (the left piece gives $f({c})$, the right piece "
        f"gives the limit from the right).",
        rf"{_at(p, c)}, \quad {_at(q, c)}",
    )
    if outcome == "not continuous":
        s.step(
            f"The pieces don't meet ($\\,{pc} \\ne {qc}$), so $f$ is not continuous at $x = {c}$. "
            f"A function that isn't continuous at a point can't be differentiable there."
        )
    else:
        s.step(f"Both pieces equal ${pc}$, so $f$ is continuous at $x = {c}$. Now compare the slopes.")
        s.step(
            "Differentiate each piece.",
            rf"\text{{left: }} {_poly_tex(_poly_deriv(p))} \to {pd}, \quad \text{{right: }} {m}",
        )
        if outcome == "differentiable":
            s.step(f"The slopes match ($\\,{pd} = {m}$), so $f$ is differentiable at $x = {c}$.")
        else:
            s.step(f"The slopes differ ($\\,{pd} \\ne {m}$): the graph has a corner, so $f$ is not "
                   f"differentiable at $x = {c}$.")
    words = _CLASSIFY_FORMS[outcome]
    forms = accept.choice(words[0], list(_CLASSIFY_FORMS), *words[1:])
    s.answer(forms[0], lead="The answer is")
    return problem, forms[0], s.done(), forms[1:]


_FEATURE_FORMS = {
    "corner": ("corner", "a corner", "sharp corner", "a sharp corner", "corner point"),
    "cusp": ("cusp", "a cusp"),
    "vertical tangent": ("vertical tangent", "a vertical tangent", "vertical tangent line",
                         "a vertical tangent line", "vertical"),
}


@calc_differentiability.variant("cusp_or_vertical_tangent")
def _differentiability_feature(min_c=-4, max_c=4):
    """Corner, cusp, or vertical tangent at the point where f isn't differentiable."""
    c = random.randint(min_c, max_c)
    a = _nonzero(-5, 5)
    k = random.randint(-5, 5)
    feature = random.choice(list(_FEATURE_FORMS))
    plus_k = _plus({0: k})
    s = Steps()
    if feature == "corner":
        term = _coef(a, f"|{_shift(c)}|")
        s.step(
            f"To the left of $x = {c}$, $f(x) = {_coef(-a, _wrapped(c))}{plus_k}$; to the right, "
            f"$f(x) = {_coef(a, _wrapped(c))}{plus_k}$.",
            rf"f'_-({c}) = {-a}, \quad f'_+({c}) = {a}",
        )
        s.step("The one-sided derivatives are finite but different, so the graph has a corner.")
    elif feature == "cusp":
        term = _coef(a, f"{_wrapped(c)}^{{2/3}}")
        coef = Fraction(2 * a, 3)
        s.step("Differentiate with the power rule.", rf"f'(x) = {_frac_over(Fraction(2 * a, 3), f'{_wrapped(c)}^{{1/3}}')}")
        lo, hi = ("-", "") if coef > 0 else ("", "-")
        s.step(
            f"${_wrapped(c)}^{{1/3}}$ is negative just left of ${c}$ and positive just right of it, "
            f"so $f'(x) \\to {lo}\\infty$ from the left and $f'(x) \\to {hi}\\infty$ from the right.",
        )
        s.step("The slopes blow up with opposite signs on the two sides, so the graph has a cusp.")
    else:
        term = _coef(a, f"{_wrapped(c)}^{{1/3}}")
        sign = "" if a > 0 else "-"
        s.step("Differentiate with the power rule.", rf"f'(x) = {_frac_over(Fraction(a, 3), f'{_wrapped(c)}^{{2/3}}')}")
        s.step(
            f"${_wrapped(c)}^{{2/3}}$ is positive on both sides of ${c}$ and approaches $0$, so "
            f"$f'(x) \\to {sign}\\infty$ from both sides."
        )
        s.step("The slopes blow up with the same sign on both sides, so the graph has a vertical tangent.")
    problem = (
        f"The function $f(x) = {term}{plus_k}$ is continuous but not differentiable at $x = {c}$. "
        f"What does the graph of $f$ have at $x = {c}$?"
    )
    words = _FEATURE_FORMS[feature]
    forms = accept.choice(words[0], list(_FEATURE_FORMS), *words[1:])
    s.answer(forms[0], lead="The graph has a")
    return problem, forms[0], s.done(), forms[1:]


# ------------------------- 4. normal line -------------------------

def _normal_poly(min_c, max_c):
    """A polynomial and point whose normal line has short numbers.

    The tangent slope is 1..6 in size (so the normal slope -1/m has a one-digit
    denominator), and the normal's intercept is at most 40 in size.
    """
    while True:
        c = random.randint(min_c, max_c)
        poly = _rand_poly(random.randint(2, 3), -4, 4)
        m = _poly_eval(_poly_deriv(poly), c)
        y0 = _poly_eval(poly, c)
        if not 1 <= abs(m) <= 6 or abs(y0) > 30:
            continue
        b = y0 + Fraction(c, m)
        if abs(b.numerator) <= 40:
            return poly, c


@register
@with_variants
def calc_normal_line(min_c=-3, max_c=3):
    r"""Normal Line to a Curve

    The line perpendicular to the tangent of a polynomial at $x = c$, in
    slope-intercept form (or $x = c$ when the tangent is horizontal).

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Find the normal line to $f(x) = x^{2} + x$ at $x = 1$. | $y = -(1/3)x + 7/3$ |
    """
    if random.random() < 0.15:
        c = random.randint(min_c, max_c)
        a = _nonzero(-3, 3)
        poly = {2: a, 1: -2 * a * c, 0: random.randint(-5, 5)}
    else:
        poly, c = _normal_poly(min_c, max_c)
    d = _poly_deriv(poly)
    y0, m = _poly_eval(poly, c), _poly_eval(d, c)
    problem = (
        f"Find the equation of the normal line to the graph of $f(x) = {_poly_tex(poly)}$ at $x = {c}$. "
        f"Write your answer in the form y = mx + b, using fractions a/b where needed "
        f"(or x = k if the normal line is vertical)."
    )
    s = Steps()
    s.step(f"Find the point on the curve by evaluating $f$ at $x = {c}$.", f"f({c}) = {_at(poly, c)}")
    s.step("Differentiate with the power rule.", f"f'(x) = {_poly_tex(d)}")
    s.step(f"The tangent's slope is $f'({c})$.", f"f'({c}) = {_at(d, c)}")
    if m == 0:
        s.step(
            f"The tangent line is horizontal, so the normal line (perpendicular to it) is vertical, "
            f"through the point $({c}, {y0})$."
        )
        solution = f"x = {c}"
        accepted = []
        s.answer(solution, lead="The normal line is")
        return problem, solution, s.done(), accepted
    mn = Fraction(-1, m)
    b = y0 - mn * c
    s.step(
        "The normal line is perpendicular to the tangent, so its slope is the negative reciprocal.",
        f"m = {_ftex(mn)}" if m > 0 else rf"m = -\frac{{1}}{{{paren(m)}}} = {_ftex(mn)}",
    )
    s.step(
        f"Use point-slope form $y - y_1 = m(x - x_1)$ with the point $({c}, {y0})$.",
        f"y - {paren(y0)} = {_ftex(mn)}(x - {paren(c)})",
    )
    forms = _line_forms(mn, b)
    s.answer(forms[0], lead="Solve for $y$. The normal line is")
    return problem, forms[0], s.done(), forms[1:]


@calc_normal_line.variant("slope_only")
def _normal_slope(min_c=-3, max_c=3):
    """Only the slope of the normal line at x = c."""
    poly, c = _normal_poly(min_c, max_c)
    d = _poly_deriv(poly)
    m = _poly_eval(d, c)
    mn = Fraction(-1, m)
    problem = (
        f"What is the slope of the normal line to the graph of $f(x) = {_poly_tex(poly)}$ at $x = {c}$? "
        f"{_FRACTION_HINT}"
    )
    solution, accepted = _exact(mn)
    s = Steps()
    s.step("Differentiate with the power rule.", f"f'(x) = {_poly_tex(d)}")
    s.step(f"The tangent's slope is $f'({c})$.", f"f'({c}) = {_at(d, c)}")
    s.step(
        "The normal line is perpendicular to the tangent line, so its slope is the negative reciprocal.",
        rf"m_{{\text{{normal}}}} = -\frac{{1}}{{{paren(m)}}} = {_ftex(mn)}",
    )
    s.answer(solution)
    return problem, solution, s.done(), accepted


# ------------------------- 5. make a piecewise function differentiable -------------------------

def _cases(left, right, c):
    return rf"f(x) = \begin{{cases}} {left}, & x \le {c} \\ {right}, & x > {c} \end{{cases}}"


@register
@with_variants
def calc_piecewise_differentiable(min_c=-3, max_c=3):
    r"""Make a Piecewise Function Differentiable

    $f$ is a known quadratic for $x \le c$ and $ax + b$ for $x > c$: match the
    values (continuity) and the slopes to find $a$ and $b$.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | $f(x) = x^{2}$ for $x \le 1$, $ax + b$ for $x > 1$ | $(2, -1)$ |
    """
    c = _nonzero(min_c, max_c)
    p = {2: _nonzero(-3, 3), 1: random.randint(-5, 5), 0: random.randint(-5, 5)}
    pc, pd = _poly_eval(p, c), _poly_eval(_poly_deriv(p), c)
    a, b = pd, pc - pd * c
    problem = (
        f"Let ${_cases(_poly_tex(p), 'ax + b', c)}$. Find the values of $a$ and $b$ that make $f$ "
        f"differentiable at $x = {c}$. Write your answer as an ordered pair (a, b)."
    )
    s = Steps()
    s.step(
        f"A differentiable function is continuous, so the pieces must meet at $x = {c}$.",
        f"{_at(p, c)} = {_coef(c, 'a')} + b",
    )
    s.step(
        "The slopes must match too. Differentiate each piece.",
        rf"\frac{{d}}{{dx}}\left[{_poly_tex(p)}\right] = {_poly_tex(_poly_deriv(p))}, \quad "
        rf"\frac{{d}}{{dx}}\left[ax + b\right] = a",
    )
    s.step(f"Set the slopes equal at $x = {c}$.", f"a = {_at(_poly_deriv(p), c)}")
    s.step(
        f"Substitute $a = {a}$ into the continuity equation and solve for $b$.",
        rf"{pc} = ({c})({a}) + b \implies b = {pc} - {paren(c * a)} = {b}",
    )
    forms = accept.pair(a, b, names=("a", "b"))
    s.answer(forms[0], lead="So $(a, b)$ is")
    return problem, forms[0], s.done(), forms[1:]


@calc_piecewise_differentiable.variant("quadratic_piece")
def _piecewise_quadratic_piece(min_c=-3, max_c=3):
    """f = ax^2 + b for x <= c and a given line for x > c."""
    c = _nonzero(min_c, max_c)
    a = _nonzero(-3, 3)
    m = 2 * a * c
    k = random.randint(-6, 6)
    b = m * c + k - a * c * c
    line = {1: m, 0: k}
    lc = _poly_eval(line, c)
    problem = (
        f"Let ${_cases('ax^{2} + b', _poly_tex(line), c)}$. Find the values of $a$ and $b$ that make $f$ "
        f"differentiable at $x = {c}$. Write your answer as an ordered pair (a, b)."
    )
    s = Steps()
    s.step(
        f"A differentiable function is continuous, so the pieces must meet at $x = {c}$.",
        f"a({c})^{{2}} + b = {_at(line, c)} \\implies {_coef(c * c, 'a')} + b = {lc}",
    )
    s.step(
        "The slopes must match too. Differentiate each piece.",
        rf"\frac{{d}}{{dx}}\left[ax^{{2}} + b\right] = 2ax, \quad "
        rf"\frac{{d}}{{dx}}\left[{_poly_tex(line)}\right] = {m}",
    )
    s.step(f"Set the slopes equal at $x = {c}$ and solve for $a$.",
           rf"2a({c}) = {m} \implies {_coef(2 * c, 'a')} = {m} \implies a = {a}")
    s.step(
        f"Substitute $a = {a}$ into the continuity equation and solve for $b$.",
        rf"{c * c}({a}) + b = {lc} \implies b = {lc} - {paren(c * c * a)} = {b}",
    )
    forms = accept.pair(a, b, names=("a", "b"))
    s.answer(forms[0], lead="So $(a, b)$ is")
    return problem, forms[0], s.done(), forms[1:]


# ------------------------- 6. power rule with rational exponents -------------------------

def _exp_tex(e):
    """An exponent as LaTeX: ``-3``, ``1/2``, ``-2/3``."""
    return str(e.numerator) if e.denominator == 1 else f"{e.numerator}/{e.denominator}"


def _power_display(a, e):
    """``a x^e`` the way a textbook writes it: radicals and fractions, not exponents."""
    p, q = e.numerator, e.denominator
    if q == 1:
        body = "x" if -p == 1 else f"x^{{{-p}}}"
    else:
        inner = "x" if abs(p) == 1 else f"x^{{{abs(p)}}}"
        body = rf"\sqrt{{{inner}}}" if q == 2 else rf"\sqrt[3]{{{inner}}}"
        if p > 0:
            if random.random() < 0.35 and p > 1:
                return _coef(a, f"x^{{{p}/{q}}}")
            return _coef(a, body)
    sign = "-" if a < 0 else ""
    return rf"{sign}\frac{{{abs(a)}}}{{{body}}}"


@register
@with_variants
@_short()
def calc_power_rule_rational_exponent():
    r"""Power Rule with Negative and Fractional Exponents

    $f(x) = \frac{a}{x^n}$, $a\sqrt{x}$, $a\sqrt[3]{x^2}$, ... : rewrite as a power,
    apply the power rule, and evaluate at a perfect power for an exact answer.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | $f(x) = 6\sqrt{x}$. Find $f'(9)$. | $1$ |
    """
    a = _nonzero(-9, 9)
    kind = random.choice(["negative_integer", "square_root", "cube_root"])
    if kind == "negative_integer":
        e = Fraction(-random.randint(1, 3))
        r = random.choice([1, 2, -1, -2, 3])
        c = r
    else:
        q = 2 if kind == "square_root" else 3
        p = random.choice([1, 3, -1, -3] if q == 2 else [1, 2, 4, -1, -2])
        e = Fraction(p, q)
        # x = 1 kept rare (it hides the radical step); no 3^-4 or 3^-5 denominators.
        r = random.choice([1, 2, 2, 3, 3] if p - q >= -3 else [1, 2, 2])
        c = r ** q
    q = e.denominator
    pw = Fraction(r) ** (e.numerator - q)  # c^(e - 1) = r^(p - q)
    coef = a * e
    ans = coef * pw
    problem = f"Let $f(x) = {_power_display(a, e)}$. Find $f'({c})$. {_FRACTION_HINT}"
    s = Steps()
    s.step("Rewrite $f$ as a power of $x$.", f"f(x) = {_coef(a, f'x^{{{_exp_tex(e)}}}')}")
    s.formula("The power rule", r"\frac{d}{dx}\left[x^n\right] = nx^{n-1}")
    s.step(
        "Bring the exponent down and subtract $1$ from it.",
        rf"f'(x) = {paren(_ftex(e))} \cdot {paren(a)} x^{{{_exp_tex(e)} - 1}} = "
        rf"{_coef(coef, f'x^{{{_exp_tex(e - 1)}}}')}",
    )
    if q == 1:
        power = rf"{paren(c)}^{{{_exp_tex(e - 1)}}} = {_ftex(pw)}"
    else:
        root = r"\sqrt" if q == 2 else r"\sqrt[3]"
        power = (rf"{c}^{{{_exp_tex(e - 1)}}} = \left({root}{{{c}}}\right)^{{{e.numerator - q}}} = "
                 rf"{r}^{{{e.numerator - q}}} = {_ftex(pw)}")
    s.step(f"Evaluate the power at $x = {c}$.", power)
    s.step("Multiply.", rf"f'({c}) = {paren(_ftex(coef))} \cdot {paren(_ftex(pw))} = {_ftex(ans)}")
    solution, accepted = _exact(ans)
    s.answer(solution)
    return problem, solution, s.done(), accepted


# ------------------------- 7. derivative of an inverse function -------------------------

def _increasing_poly():
    """An increasing polynomial (odd lead power, positive coefficients) and an integer input."""
    while True:
        lead_power = random.choice([3, 3, 5])
        a = random.randint(-2, 2)
        if lead_power == 5 and abs(a) > 1:
            continue
        poly = {lead_power: random.choice([1, 2]) if lead_power == 3 else 1,
                1: random.randint(1, 6), 0: random.randint(-5, 5)}
        return poly, a


@register
@with_variants
@_short()
def calc_inverse_function_derivative():
    r"""Derivative of an Inverse Function

    $f$ an increasing polynomial, $g = f^{-1}$: find $g'(b)$ by solving
    $f(a) = b$ first, then $g'(b) = 1/f'(a)$.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | $f(x) = x^{3} + 2x + 1$, $g = f^{-1}$. Find $g'(4)$. | $1/5$ |
    """
    poly, a = _increasing_poly()
    b = _poly_eval(poly, a)
    d = _poly_deriv(poly)
    fpa = _poly_eval(d, a)
    ans = Fraction(1, fpa)
    problem = (
        f"Let $f(x) = {_poly_tex(poly)}$, and let $g$ be the inverse function of $f$. "
        f"Find $g'({b})$. (The solution of $f(x) = {b}$ is an integer.) {_FRACTION_HINT}"
    )
    s = Steps()
    s.formula("The derivative of an inverse function", r"g'(b) = \frac{1}{f'(g(b))}")
    s.step(
        f"First find $g({b})$: the $x$-value where $f(x) = {b}$. Try small integers: $x = {a}$ works.",
        f"f({a}) = {_at(poly, a)} \\implies g({b}) = {a}",
    )
    s.step("Differentiate $f$ with the power rule.", f"f'(x) = {_poly_tex(d)}")
    s.step(f"Evaluate at $x = {a}$.", f"f'({a}) = {_at(d, a)}")
    s.step("Take the reciprocal.", rf"g'({b}) = \frac{{1}}{{f'({a})}} = {_ftex(ans)}")
    solution, accepted = _exact(ans)
    s.answer(solution)
    return problem, solution, s.done(), accepted


@calc_inverse_function_derivative.variant("from_table")
def _inverse_from_table():
    """g'(b) for g = f^-1 from a table of x, f(x), f'(x)."""
    start = random.randint(-1, 2)
    xs = [start + i for i in range(4)]
    fs = [random.randint(-4, 3)]
    for _ in range(3):
        fs.append(fs[-1] + random.randint(1, 4))
    fps = [random.randint(1, 9) for _ in xs]
    i = random.randrange(4)
    b, a, fpa = fs[i], xs[i], fps[i]
    ans = Fraction(1, fpa)
    problem = (
        f"The function $f$ is differentiable and increasing, and $g$ is the inverse function of $f$. "
        f"Selected values of $f$ and $f'$ are shown in the table. "
        f"${_grid([('x', xs), ('f(x)', fs), ("f'(x)", fps)])}$ "
        f"Find $g'({b})$. {_FRACTION_HINT}"
    )
    s = Steps()
    s.formula("The derivative of an inverse function", r"g'(b) = \frac{1}{f'(g(b))}")
    s.step(f"Find $g({b})$: look for ${b}$ in the $f(x)$ row. It is in the column for $x = {a}$.",
           f"f({a}) = {b} \\implies g({b}) = {a}")
    s.step(f"Read $f'({a})$ from the table and take the reciprocal.",
           rf"g'({b}) = \frac{{1}}{{f'({a})}} = \frac{{1}}{{{fpa}}}" + ("" if fpa != 1 else " = 1"))
    solution, accepted = _exact(ans)
    s.answer(solution)
    return problem, solution, s.done(), accepted


# ------------------------- 8. derivatives of inverse trig functions -------------------------

# (leg at the point, other leg, hypotenuse): sqrt(k^2 - x0^2) is a whole number.
_TRIPLES = [(3, 4, 5), (4, 3, 5), (6, 8, 10), (8, 6, 10), (5, 12, 13), (12, 5, 13), (8, 15, 17), (0, 2, 2),
            (0, 3, 3)]


def _over(k):
    return "x" if k == 1 else rf"\frac{{x}}{{{k}}}"


@register
@with_variants
@_short()
def calc_inverse_trig_derivative():
    r"""Derivatives of Inverse Trigonometric Functions

    $a\arcsin(x/k)$, $a\arccos(x/k)$, $a\arctan(x/k)$ or $a\arctan(bx)$ at a point
    chosen for an exact answer (Pythagorean triples for arcsin/arccos).

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | $f(x) = \arcsin(x/5)$. Find $f'(3)$. | $1/4$ |
    """
    a = random.choice([1, 1, 2, 3, -1, -2, 4, 6])
    kind = random.choice(["arcsin", "arccos", "arctan_over", "arctan_times"])
    s = Steps()
    if kind in ("arcsin", "arccos"):
        x0, leg, k = random.choice(_TRIPLES)
        x0 *= random.choice([1, -1])
        sign = 1 if kind == "arcsin" else -1
        ans = Fraction(sign * a, leg)
        fn = rf"\{kind}\left({_over(k)}\right)"
        rule = (r"\frac{d}{dx}\arcsin(u) = \frac{u'}{\sqrt{1 - u^2}}" if sign > 0
                else r"\frac{d}{dx}\arccos(u) = -\frac{u'}{\sqrt{1 - u^2}}")
        s.formula(f"The derivative of $\\{kind}$ (with the chain rule)", rule)
        s.step(f"Here $u = \\frac{{x}}{{{k}}}$, so $u' = \\frac{{1}}{{{k}}}$. At $x = {x0}$, "
               f"$u = {_ftex(Fraction(x0, k))}$.",
               rf"1 - u^2 = 1 - \frac{{{x0 * x0}}}{{{k * k}}} = \frac{{{leg * leg}}}{{{k * k}}}, \quad "
               rf"\sqrt{{1 - u^2}} = \frac{{{leg}}}{{{k}}}")
        lead = "" if sign > 0 else "-"
        s.step(
            "Substitute and simplify.",
            rf"f'({x0}) = {lead}{paren(a)} \cdot \frac{{\frac{{1}}{{{k}}}}}{{\frac{{{leg}}}{{{k}}}}} = {_ftex(ans)}",
        )
        x_at = x0
    else:
        if kind == "arctan_over":
            k = random.randint(2, 5)
            x0 = random.randint(-4, 4)
            ans = Fraction(a * k, k * k + x0 * x0)
            fn = rf"\arctan\left({_over(k)}\right)"
            u_tex, du_tex, u0 = rf"\frac{{x}}{{{k}}}", rf"\frac{{1}}{{{k}}}", Fraction(x0, k)
            du = Fraction(1, k)
        else:
            k = random.randint(1, 4)
            x0 = random.randint(-3, 3)
            ans = Fraction(a * k, 1 + k * k * x0 * x0)
            fn = r"\arctan(x)" if k == 1 else rf"\arctan({k}x)"
            u_tex, du_tex, u0 = _coef(k, "x"), str(k), Fraction(k * x0)
            du = Fraction(k)
        s.formula("The derivative of $\\arctan$ (with the chain rule)",
                  r"\frac{d}{dx}\arctan(u) = \frac{u'}{1 + u^2}")
        s.step(f"Here $u = {u_tex}$, so $u' = {du_tex}$. At $x = {x0}$, $u = {_ftex(u0)}$.",
               rf"1 + u^2 = 1 + {paren(_ftex(u0))}^2 = {_ftex(1 + u0 * u0)}")
        s.step(
            "Substitute and simplify.",
            rf"f'({x0}) = {paren(a)} \cdot \frac{{{_ftex(du)}}}{{{_ftex(1 + u0 * u0)}}} = {_ftex(ans)}",
        )
        x_at = x0
    problem = f"Let $f(x) = {_coef(a, fn)}$. Find $f'({x_at})$. {_FRACTION_HINT}"
    solution, accepted = _exact(ans)
    s.answer(solution)
    return problem, solution, s.done(), accepted


@calc_inverse_trig_derivative.variant("with_chain_rule")
@_short()
def _inverse_trig_chain():
    """arctan(x^2), arctan(ax + b) or arcsin(ax + b) with a nontrivial inner function."""
    kind = random.choice(["arctan_square", "arctan_linear", "arcsin_linear"])
    s = Steps()
    if kind == "arctan_square":
        x0 = random.choice([-2, -1, 1, 2])
        fn, inner = r"\arctan(x^{2})", "x^{2}"
        u0, du0 = Fraction(x0 * x0), Fraction(2 * x0)
        du_tex = "2x"
    elif kind == "arctan_linear":
        m, b = _nonzero(-3, 3), _nonzero(-4, 4)
        x0 = random.randint(-2, 2)
        inner = _poly_tex({1: m, 0: b})
        fn = rf"\arctan({inner})"
        u0, du0 = Fraction(m * x0 + b), Fraction(m)
        du_tex = str(m)
    else:
        # arcsin((mx + b)/k) where |m x0 + b| and k are a leg and hypotenuse of a triple.
        u_num, leg, k = random.choice([t for t in _TRIPLES if t[0]])
        u_num *= random.choice([1, -1])
        m = random.randint(1, 3)
        while True:
            x0 = random.randint(-2, 2)
            b = u_num - m * x0
            if b != 0:
                break
        lin = {1: m, 0: b}
        inner = _poly_tex(lin)
        fn = rf"\arcsin\left(\frac{{{inner}}}{{{k}}}\right)"
        ans = Fraction(m, leg)
        s.formula("The derivative of $\\arcsin$ (with the chain rule)",
                  r"\frac{d}{dx}\arcsin(u) = \frac{u'}{\sqrt{1 - u^2}}")
        s.step(rf"The inner function is $u = \frac{{{inner}}}{{{k}}}$, so $u' = \frac{{{m}}}{{{k}}}$. "
               f"At $x = {x0}$:",
               rf"u = \frac{{{_at(lin, x0)}}}{{{k}}}, \quad \sqrt{{1 - u^2}} = "
               rf"\sqrt{{1 - \frac{{{u_num * u_num}}}{{{k * k}}}}} = \frac{{{leg}}}{{{k}}}")
        s.step("Substitute and simplify.",
               rf"f'({x0}) = \frac{{\frac{{{m}}}{{{k}}}}}{{\frac{{{leg}}}{{{k}}}}} = {_ftex(ans)}")
        problem = f"Let $f(x) = {fn}$. Find $f'({x0})$. {_FRACTION_HINT}"
        solution, accepted = _exact(ans)
        s.answer(solution)
        return problem, solution, s.done(), accepted
    ans = du0 / (1 + u0 * u0)
    s.formula("The derivative of $\\arctan$ (with the chain rule)",
              r"\frac{d}{dx}\arctan(u) = \frac{u'}{1 + u^2}")
    s.step(f"The inner function is $u = {inner}$, so $u' = {du_tex}$. At $x = {x0}$:",
           rf"u = {_ftex(u0)}, \quad u' = {_ftex(du0)}")
    s.step("Substitute and simplify.",
           rf"f'({x0}) = \frac{{{_ftex(du0)}}}{{1 + {paren(_ftex(u0))}^2}} = "
           rf"\frac{{{_ftex(du0)}}}{{{_ftex(1 + u0 * u0)}}} = {_ftex(ans)}")
    problem = f"Let $f(x) = {fn}$. Find $f'({x0})$. {_FRACTION_HINT}"
    solution, accepted = _exact(ans)
    s.answer(solution)
    return problem, solution, s.done(), accepted


# ------------------------- 9. chain rule variants (calculus.calc_chain_rule) -------------------------

def _value_answer(value, exact):
    """Solution and alternatives for a value that is exact (Fraction) or rounded (float)."""
    if exact is not None:
        return frac_from(exact), []
    return num(value), []


@calc.calc_chain_rule.variant("nested_trig_exp")
def _chain_nested_trig_exp():
    """e^(ax^2 + bx), sin/cos(ax^2 + bx), e^(sin x)/e^(cos x) at a point."""
    kind = random.choice(["exp_poly", "trig_poly", "exp_trig"])
    s = Steps()
    if kind in ("exp_poly", "trig_poly"):
        outer = "exp" if kind == "exp_poly" else random.choice(["sin", "cos"])
        while True:
            u = {2: _nonzero(-2, 2), 1: _nonzero(-3, 3)}
            c = random.choice([0, 0, 1, -1]) if outer == "exp" else random.choice([0, 1, -1])
            if outer == "cos" and c == 0:
                continue
            u0, du0 = _poly_eval(u, c), _poly_eval(_poly_deriv(u), c)
            if abs(u0) <= 3 and du0 != 0:
                break
        inner = _poly_tex(u)
        du = _poly_tex(_poly_deriv(u))
        if outer == "exp":
            fn, rule = f"e^{{{inner}}}", r"\frac{d}{dx}e^{u} = e^{u} \cdot u'"
            deriv = rf"f'(x) = e^{{{inner}}} \cdot ({du})"
            value = du0 * math.exp(u0)
            exact = Fraction(du0) if u0 == 0 else (Fraction(0) if du0 == 0 else None)
            at = rf"f'({c}) = e^{{{u0}}} \cdot {paren(du0)}"
        else:
            fn = rf"\{outer}({inner})"
            rule = (r"\frac{d}{dx}\sin(u) = \cos(u) \cdot u'" if outer == "sin"
                    else r"\frac{d}{dx}\cos(u) = -\sin(u) \cdot u'")
            other = "cos" if outer == "sin" else "sin"
            minus = "" if outer == "sin" else "-"
            deriv = rf"f'(x) = {minus}\{other}({inner}) \cdot ({du})"
            if outer == "sin":
                value = du0 * math.cos(u0)
                exact = Fraction(du0) if u0 == 0 else (Fraction(0) if du0 == 0 else None)
            else:
                value = -du0 * math.sin(u0)
                exact = Fraction(0) if (u0 == 0 or du0 == 0) else None
            at = rf"f'({c}) = {minus}\{other}({u0}) \cdot {paren(du0)}"
        s.formula("The chain rule", rule)
        s.step(f"The inner function is $u = {inner}$, so $u' = {du}$.", deriv)
        s.step(f"Evaluate the inner function and its derivative at $x = {c}$.",
               rf"u({c}) = {_at(u, c)}, \quad u'({c}) = {_at(_poly_deriv(u), c)}")
        point = str(c)
    else:
        outer_fn = random.choice(["sin", "cos"])
        angles = [(0, "0"), (Fraction(1, 2), r"\frac{\pi}{2}"), (Fraction(1), r"\pi"),
                  (Fraction(1, 3), r"\frac{\pi}{3}"), (Fraction(1, 6), r"\frac{\pi}{6}"),
                  (Fraction(1, 4), r"\frac{\pi}{4}")]
        mult, point = random.choice(angles)
        x = float(mult) * math.pi
        fn = rf"e^{{\{outer_fn} x}}"
        if outer_fn == "sin":
            rule_deriv = r"f'(x) = e^{\sin x} \cdot \cos x"
            value = math.exp(math.sin(x)) * math.cos(x)
            at = rf"f'\left({point}\right) = e^{{\sin {point}}} \cdot \cos {point}"
            exact = {0: Fraction(1), Fraction(1, 2): Fraction(0), Fraction(1): Fraction(-1)}.get(mult)
        else:
            rule_deriv = r"f'(x) = e^{\cos x} \cdot (-\sin x)"
            value = -math.exp(math.cos(x)) * math.sin(x)
            at = rf"f'\left({point}\right) = -e^{{\cos {point}}} \cdot \sin {point}"
            exact = {0: Fraction(0), Fraction(1, 2): Fraction(-1), Fraction(1): Fraction(0)}.get(mult)
        s.formula("The chain rule", r"\frac{d}{dx}e^{u} = e^{u} \cdot u'")
        du_text = r"\cos x" if outer_fn == "sin" else r"-\sin x"
        s.step(f"The inner function is $u = \\{outer_fn} x$, so $u' = {du_text}$.", rule_deriv)
    solution, accepted = _value_answer(value, exact)
    shown = rf"\left({point}\right)" if "pi" in point else f"({point})"
    tail = f" = {_ftex(exact)}" if exact is not None else rf" \approx {solution}"
    s.substitute(f"{at}{tail}", text="Substitute.")
    s.answer(solution, lead="The answer is" if exact is not None else _ROUNDED)
    hint = "" if exact is not None else f" {_ROUND}"
    problem = f"Let $f(x) = {fn}$. Find $f'{shown}$.{hint}"
    return problem, solution, s.done(), accepted


@calc.calc_chain_rule.variant("log_or_root")
@_short()
def _chain_log_root():
    """ln(x^2 + bx + k) or sqrt(x^2 + bx + k) at a point, exact."""
    kind = random.choice(["ln", "sqrt"])
    while True:
        c = random.randint(-3, 3)
        b = random.randint(-4, 4)
        if kind == "ln":
            k = random.randint(1, 9)
            q0 = c * c + b * c + k
            if q0 > 0:
                break
        else:
            r = random.randint(1, 5)
            k = r * r - c * c - b * c
            if abs(k) <= 12 and k != 0 and 2 * c + b != 0:
                break
    q = {2: 1, 1: b, 0: k}
    dq = _poly_deriv(q)
    q0, dq0 = _poly_eval(q, c), _poly_eval(dq, c)
    inner = _poly_tex(q)
    s = Steps()
    if kind == "ln":
        ans = Fraction(dq0, q0)
        fn = rf"\ln({inner})"
        s.formula("The chain rule for $\\ln$", r"\frac{d}{dx}\ln(u) = \frac{u'}{u}")
        s.step(f"The inner function is $u = {inner}$, so $u' = {_poly_tex(dq)}$.",
               rf"f'(x) = \frac{{{_poly_tex(dq)}}}{{{inner}}}")
        s.step(f"Evaluate the inner function and its derivative at $x = {c}$.",
               rf"u({c}) = {_at(q, c)}, \quad u'({c}) = {_at(dq, c)}")
        s.substitute(rf"f'({c}) = {_divide(dq0, q0)}", text="Substitute and simplify.")
    else:
        root = math.isqrt(q0)
        ans = Fraction(dq0, 2 * root)
        fn = rf"\sqrt{{{inner}}}"
        s.step(r"Write $\sqrt{u} = u^{1/2}$. By the power rule and the chain rule:",
               r"\frac{d}{dx}\sqrt{u} = \frac{1}{2}u^{-1/2} \cdot u' = \frac{u'}{2\sqrt{u}}")
        s.step(f"The inner function is $u = {inner}$, so $u' = {_poly_tex(dq)}$.",
               rf"f'(x) = \frac{{{_poly_tex(dq)}}}{{2\sqrt{{{inner}}}}}")
        s.step(f"Evaluate the inner function and its derivative at $x = {c}$.",
               rf"u({c}) = {_at(q, c)}, \quad u'({c}) = {_at(dq, c)}")
        s.substitute(rf"f'({c}) = \frac{{{dq0}}}{{2\sqrt{{{q0}}}}} = {_divide(dq0, 2 * root)}",
                     text="Substitute and simplify.")
    problem = f"Let $f(x) = {fn}$. Find $f'({c})$. {_FRACTION_HINT}"
    solution, accepted = _exact(ans)
    s.answer(solution)
    return problem, solution, s.done(), accepted


# Exact sin and cos at the special angles: (rational part, sqrt part) meaning q*sqrt(d).
_SPECIAL = {
    6: ((Fraction(1, 2), 1), (Fraction(1, 2), 3), r"\frac{1}{2}", r"\frac{\sqrt{3}}{2}"),
    4: ((Fraction(1, 2), 2), (Fraction(1, 2), 2), r"\frac{\sqrt{2}}{2}", r"\frac{\sqrt{2}}{2}"),
    3: ((Fraction(1, 2), 3), (Fraction(1, 2), 1), r"\frac{\sqrt{3}}{2}", r"\frac{1}{2}"),
}


def _sqrt_product(factors):
    """Exact value of a product of q*sqrt(d) factors, or None when irrational."""
    rational, radicand = Fraction(1), 1
    for qv, d in factors:
        rational *= qv
        radicand *= d
    root = math.isqrt(radicand)
    if root * root != radicand:
        return None
    return rational * root


@calc.calc_chain_rule.variant("power_of_trig")
def _chain_power_of_trig():
    """a sin^n(x) or a cos^n(x) at pi/6, pi/4 or pi/3 (exact when the radicals cancel)."""
    a = random.choice([1, 2, 3, 4, -1, -2])
    n = random.randint(2, 4)
    fn_name = random.choice(["sin", "cos"])
    den = random.choice([6, 4, 3])
    (sin_v, cos_v, sin_t, cos_t) = _SPECIAL[den]
    x = math.pi / den
    point = rf"\frac{{\pi}}{{{den}}}"
    if fn_name == "sin":
        value = a * n * math.sin(x) ** (n - 1) * math.cos(x)
        factors = [sin_v] * (n - 1) + [cos_v]
        sign = 1
        deriv = rf"f'(x) = {_coef(a * n, rf'\sin^{{{n - 1}}}(x)' if n > 2 else r'\sin(x)')} \cdot \cos(x)"
        sub = rf"{paren(a * n)}\left({sin_t}\right)^{{{n - 1}}}\left({cos_t}\right)"
        inner_step = (r"\frac{d}{dx}\left[(\sin x)^n\right] = n(\sin x)^{n-1} \cdot \cos x")
        values = rf"\sin {point} = {sin_t}, \quad \cos {point} = {cos_t}"
    else:
        value = -a * n * math.cos(x) ** (n - 1) * math.sin(x)
        factors = [cos_v] * (n - 1) + [sin_v]
        sign = -1
        deriv = rf"f'(x) = {_coef(-a * n, rf'\cos^{{{n - 1}}}(x)' if n > 2 else r'\cos(x)')} \cdot \sin(x)"
        sub = rf"{paren(-a * n)}\left({cos_t}\right)^{{{n - 1}}}\left({sin_t}\right)"
        inner_step = (r"\frac{d}{dx}\left[(\cos x)^n\right] = n(\cos x)^{n-1} \cdot (-\sin x)")
        values = rf"\sin {point} = {sin_t}, \quad \cos {point} = {cos_t}"
    root = _sqrt_product(factors)
    exact = None if root is None else sign * a * n * root
    fn = _coef(a, rf"\{fn_name}^{{{n}}}(x)")
    s = Steps()
    s.step(f"Write $\\{fn_name}^{{{n}}}(x) = (\\{fn_name} x)^{{{n}}}$. By the chain rule:", inner_step)
    s.step("Apply it, keeping the constant.", deriv)
    s.step(f"Use the exact values at $x = {point}$.", values)
    if exact is not None:
        s.substitute(rf"f'\left({point}\right) = {sub} = {_ftex(exact)}", text="Substitute and simplify.")
        solution = frac_from(exact)
        hint = _FRACTION_HINT
        s.answer(solution)
    else:
        solution = num(value)
        hint = _ROUND
        s.substitute(rf"f'\left({point}\right) = {sub} \approx {solution}", text="Substitute.")
        s.answer(solution, lead=_ROUNDED)
    problem = f"Let $f(x) = {fn}$. Find $f'\\left({point}\\right)$. {hint}"
    return problem, solution, s.done(), []
