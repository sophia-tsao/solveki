"""AP-exam-style variants for the AP Calculus gap topics on limits, continuity, derivatives and their applications (calculus_limits, calculus_derivatives, calculus_applications).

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
from . import calculus_applications as app
from . import calculus_derivatives as der
from . import calculus_limits as lim
from ._format import num
from ._steps import Steps, paren
from .calculus import (
    _FRACTION_HINT, _ROUNDED, _at, _coef, _divide, _ftex, _join, _lin_factor, _poly_deriv, _poly_eval, _poly_tex,
)

_ROUND = "Round your answer to the nearest thousandth."
_LINE_HINT = "Write your answer in the form y = mx + b, using fractions a/b where needed."
_LIST_HINT = "If there is more than one, separate the values with commas."


def _nonzero(lo, hi):
    return random.choice([i for i in range(lo, hi + 1) if i != 0])


def _short_frac(value, max_den=12, max_num=99):
    """True if `value` is a friendly fraction: small denominator and numerator."""
    fr = Fraction(value)
    return fr.denominator <= max_den and abs(fr.numerator) <= max_num


def _kx(k, var="x"):
    """``k`` times `var` in LaTeX: ``x``, ``-x``, ``3x``."""
    return _coef(k, var)


def _shift(a):
    """``x - a`` in LaTeX (``x`` when a is 0)."""
    return _poly_tex({1: 1, 0: -a})


def _signed(c):
    """`` + c`` / `` - c`` for appending a constant (empty for 0)."""
    c = Fraction(c)
    if c == 0:
        return ""
    return f" + {_ftex(c)}" if c > 0 else f" - {_ftex(-c)}"


def _over_x(c, power=1):
    r"""The term ``c/x`` (or ``c/x^2``) in LaTeX, sign in front: ``-\frac{3}{x}``."""
    den = "x" if power == 1 else rf"x^{{{power}}}"
    return rf"\frac{{{c}}}{{{den}}}" if c > 0 else rf"-\frac{{{-c}}}{{{den}}}"


# =============================== limits and continuity ===============================

@lim.calc_limit_from_table.ap_variant("ap_limit_of_combination")
def _ap_limit_of_combination():
    """lim (k f(x) + c) from a two-sided table of f, with a misleading f(a) in the middle."""
    a = random.randint(-4, 5)
    L = random.randint(-9, 9)
    k = random.choice([2, 3, 4, 5, -2, -3])
    c = _nonzero(-9, 9)
    fa = random.choice([v for v in range(-9, 10) if v != L])
    mL, mR = _nonzero(-6, 6), _nonzero(-6, 6)
    hs = [Fraction(-1, 100), Fraction(-1, 1000), 0, Fraction(1, 1000), Fraction(1, 100)]
    xs, ys = [], []
    for h in hs:
        xs.append(num(a + h))
        ys.append(fa if h == 0 else num(L + 5 * (mL if h < 0 else mR) * h))
    expr = _join([_coef(k, "f(x)"), str(c)])
    ans = k * L + c
    problem = (
        f"The function $f$ is defined for all real numbers. Selected values of $f$ near $x = {a}$ are given in the "
        rf"table below. Based on the table, what is the best estimate of $\lim_{{x \to {a}}} \left({expr}\right)$? "
        f"${lim._table('x', xs, 'f(x)', ys)}$"
    )
    s = Steps()
    s.step(f"Read the table from both sides. As $x$ approaches ${a}$ from the left and from the right, $f(x)$ gets "
           f"closer and closer to ${L}$. The value $f({a}) = {fa}$ does not affect the limit.",
           rf"\lim_{{x \to {a}}} f(x) = {L}")
    s.step("Use the limit laws for a constant multiple and a sum.",
           rf"\lim_{{x \to {a}}} \left({expr}\right) = {k}\lim_{{x \to {a}}} f(x){_signed(c)} = "
           rf"{k}({L}){_signed(c)} = {ans}")
    forms = accept.value(ans)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@lim.calc_piecewise_limit.ap_variant("ap_absolute_value_quotient")
def _ap_absolute_value_quotient():
    """One-sided limit of m(x - a)(x - r)/|x - a|: rewrite |x - a| on that side, then cancel."""
    a = random.randint(-4, 4)
    r = random.choice([v for v in range(-6, 7) if v != a])
    m = random.choice([1, 1, 2, -1, 3])
    num_poly = {2: m, 1: -m * (a + r), 0: m * a * r}
    side = random.choice(["-", "+"])
    sign = -1 if side == "-" else 1
    piece = {1: sign * m, 0: -sign * m * r}
    ans = _poly_eval(piece, a)
    absval = rf"\left|{_shift(a)}\right|"
    problem = (
        rf"Let $f(x) = \frac{{{_poly_tex(num_poly)}}}{{{absval}}}$ for $x \ne {a}$. What is "
        rf"$\lim_{{x \to {a}^{{{side}}}}} f(x)$?"
    )
    s = Steps()
    if side == "-":
        s.step(f"An absolute value is piecewise. For $x < {a}$, ${_shift(a)}$ is negative, so",
               rf"{absval} = -{_lin_factor(a)}")
    else:
        s.step(f"An absolute value is piecewise. For $x > {a}$, ${_shift(a)}$ is positive, so",
               rf"{absval} = {_shift(a)}")
    factored = _coef(m, f"{_lin_factor(a)}{_lin_factor(r)}")
    den = f"-{_lin_factor(a)}" if side == "-" else _lin_factor(a)
    s.step(f"Factor the numerator and cancel ${_lin_factor(a)}$, which is allowed because $x \\ne {a}$.",
           rf"f(x) = \frac{{{factored}}}{{{den}}} = {_poly_tex(piece)}")
    s.step(f"The simplified piece is a polynomial, so substitute $x = {a}$.",
           rf"\lim_{{x \to {a}^{{{side}}}}} f(x) = {_at(piece, a)}")
    forms = accept.value(ans)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@lim.calc_limit_complex_fraction.ap_variant("ap_value_for_continuity")
def _ap_complex_fraction_continuity():
    """f(x) = (px/(x + b) - pa/(a + b))/(x - a) for x != a; continuity needs f(a) = pb/(a + b)^2."""
    for _ in range(200):
        a, b, p = _nonzero(-4, 5), _nonzero(-5, 5), random.choice([1, 1, 2, 3])
        if a + b != 0 and abs(a + b) <= 6 and _short_frac(Fraction(p * b, (a + b) ** 2), 36):
            break
    else:
        a, b, p = 2, 1, 1
    const = Fraction(p * a, a + b)
    K = Fraction(p * b, a + b)
    ans = Fraction(p * b, (a + b) ** 2)
    inner = rf"\frac{{{_kx(p)}}}{{{_shift(-b)}}}{_signed(-const)}"
    problem = (
        rf"Let $f$ be the function given by $f(x) = \frac{{{inner}}}{{{_shift(a)}}}$ for $x \ne {a}$. If $f$ is "
        f"continuous at $x = {a}$, what is the value of $f({a})$? {_FRACTION_HINT}"
    )
    s = Steps()
    s.step(f"Continuity at $x = {a}$ means $f({a})$ must equal the limit of $f(x)$ as $x \\to {a}$.",
           rf"f({a}) = \lim_{{x \to {a}}} f(x)")
    s.step(f"Combine the numerator over the common denominator ${_shift(-b)}$.",
           rf"{inner} = \frac{{{_kx(p)}{_signed(-const)}{_lin_factor(-b)}}}{{{_shift(-b)}}} = "
           rf"\frac{{{_coef(K, _lin_factor(a))}}}{{{_shift(-b)}}}")
    s.step(f"Divide by ${_shift(a)}$: the factor cancels for $x \\ne {a}$.",
           rf"f(x) = \frac{{{_ftex(K)}}}{{{_shift(-b)}}}, \quad x \ne {a}")
    s.step(f"Substitute $x = {a}$.",
           rf"f({a}) = \lim_{{x \to {a}}} f(x) = \frac{{{_ftex(K)}}}{{{a}{_signed(b)}}} = {_ftex(ans)}")
    forms = accept.value(ans)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@lim.calc_squeeze_theorem.ap_variant("ap_sine_over_tangent")
def _ap_sine_over_tangent():
    """lim_{x->0} sin(ax)/tan(bx) or tan(ax)/sin(bx) = a/b, from sin(t)/t -> 1 and tan(t)/t -> 1."""
    a, b = random.sample(range(1, 10), 2)
    top, bottom = random.choice([(r"\sin", r"\tan"), (r"\tan", r"\sin")])
    ax, bx = _kx(a), _kx(b)
    expr = rf"\frac{{{top}({ax})}}{{{bottom}({bx})}}"
    ans = Fraction(a, b)
    problem = rf"What is $\lim_{{x \to 0}} {expr}$? {_FRACTION_HINT}"
    s = Steps()
    s.step(r"Use the special limits ($\theta$ in radians). The tangent one follows from "
           r"$\frac{\tan\theta}{\theta} = \frac{\sin\theta}{\theta} \cdot \frac{1}{\cos\theta}$.",
           r"\lim_{\theta \to 0} \frac{\sin\theta}{\theta} = 1, \quad \lim_{\theta \to 0} \frac{\tan\theta}{\theta} = 1")
    s.step(f"Multiply and divide by ${ax}$ and ${bx}$ to build those quotients.",
           rf"{expr} = \frac{{{a}}}{{{b}}} \cdot \frac{{{top}({ax})}}{{{ax}}} \cdot \frac{{{bx}}}{{{bottom}({bx})}}")
    s.step(r"Each quotient tends to $1$ as $x \to 0$.",
           rf"\lim_{{x \to 0}} {expr} = \frac{{{a}}}{{{b}}} \cdot 1 \cdot 1 = {_ftex(ans)}")
    forms = accept.value(ans)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


def _lim_tex(value):
    return {"inf": r"\infty", "-inf": r"-\infty"}.get(value, str(value))


@lim.calc_classify_discontinuity.ap_variant("ap_from_limit_facts")
def _ap_classify_from_facts():
    """The kind of discontinuity from stated one-sided limits and the value f(a)."""
    a = random.randint(-5, 5)
    kind = random.choice(["removable", "jump", "infinite"])
    if kind == "removable":
        left = right = random.randint(-9, 9)
        value = random.choice([None, random.choice([v for v in range(-9, 10) if v != left])])
    elif kind == "jump":
        left, right = random.sample(range(-9, 10), 2)
        value = random.choice([left, right, random.randint(-9, 9)])
    else:
        inf = random.choice(["inf", "-inf"])
        other = random.choice([inf, "inf" if inf == "-inf" else "-inf", random.randint(-9, 9)])
        left, right = random.sample([inf, other], 2)
        value = random.choice([None, random.randint(-9, 9)])
    fa = f"$f({a})$ is undefined" if value is None else f"$f({a}) = {value}$"
    problem = (
        rf"A function $f$ satisfies $\lim_{{x \to {a}^{{-}}}} f(x) = {_lim_tex(left)}$ and "
        rf"$\lim_{{x \to {a}^{{+}}}} f(x) = {_lim_tex(right)}$, and {fa}. What type of discontinuity does $f$ have "
        f"at $x = {a}$?"
    )
    s = Steps()
    s.step("Classify by the one-sided limits. A removable discontinuity has equal finite one-sided limits, a jump "
           "has finite one-sided limits that differ, and an infinite discontinuity has a one-sided limit of "
           r"$\infty$ or $-\infty$.")
    if kind == "removable":
        why = "is undefined" if value is None else f"is ${value}$"
        s.step(f"Both one-sided limits equal ${left}$, so the limit exists, but $f({a})$ {why}. Redefining that "
               "one point would make $f$ continuous.")
    elif kind == "jump":
        s.step(f"The one-sided limits ${left}$ and ${right}$ are finite but different, so the graph jumps at "
               f"$x = {a}$. The value of $f({a})$ doesn't change that.")
    else:
        s.step(f"A one-sided limit is infinite, so the graph has a vertical asymptote at $x = {a}$.")
    forms = lim._KIND_FORMS[kind]
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


def _fit(table):
    r"""Lay out a multi-row table like ``calculus_limits._table``: on its own line, in \footnotesize."""
    return rf"\begin{{array}}{{c}} \rule{{13em}}{{0pt}} \\ {{\footnotesize {table}}} \end{{array}}"


@lim.calc_continuity.ap_variant("ap_count_from_table")
def _ap_continuity_count():
    """A table of one-sided limits and values at four x-values; count the discontinuities."""
    xs = sorted(random.sample(range(-6, 8), 4))
    modes = ["ok", "jump", "value", "undefined"]
    for _ in range(100):
        modes = [random.choice(["ok", "ok", "jump", "value", "undefined"]) for _ in xs]
        if any(m != "ok" for m in modes) and any(m == "ok" for m in modes):
            break
    lefts, rights, values = [], [], []
    for mode in modes:
        L = random.randint(-9, 9)
        R = random.choice([v for v in range(-9, 10) if v != L]) if mode == "jump" else L
        if mode == "ok":
            v = L
        elif mode == "value":
            v = random.choice([w for w in range(-9, 10) if w != L])
        elif mode == "undefined":
            v = None
        else:
            v = random.choice([L, R])
        lefts.append(L)
        rights.append(R)
        values.append(v)
    shown = [r"\text{undefined}" if v is None else v for v in values]
    table = der._grid([("x", xs), (r"\lim_{x \to c^{-}} f(x)", lefts), (r"\lim_{x \to c^{+}} f(x)", rights),
                       ("f(c)", shown)])
    bad = [x for x, m in zip(xs, modes) if m != "ok"]
    count = len(bad)
    problem = (
        "The table gives the one-sided limits of a function $f$ at four values $x = c$, and the value $f(c)$ "
        f"there. At how many of these four values is $f$ discontinuous? ${_fit(table)}$"
    )
    s = Steps()
    s.step("$f$ is continuous at $x = c$ only when both one-sided limits are equal and equal to $f(c)$.",
           r"\lim_{x \to c^{-}} f(x) = \lim_{x \to c^{+}} f(x) = f(c)")
    reasons = []
    for x, m, L, R, v in zip(xs, modes, lefts, rights, values):
        if m == "ok":
            reasons.append(f"at $x = {x}$ both limits and $f({x})$ equal ${L}$ (continuous)")
        elif m == "jump":
            reasons.append(f"at $x = {x}$ the one-sided limits ${L}$ and ${R}$ differ")
        elif m == "value":
            reasons.append(f"at $x = {x}$ the limit is ${L}$ but $f({x}) = {v}$")
        else:
            reasons.append(f"at $x = {x}$ the value $f({x})$ is undefined")
    s.step("Check each column: " + "; ".join(reasons) + ".")
    s.step(f"$f$ is discontinuous at {', '.join(f'$x = {x}$' for x in bad)}, which is ${count}$ value"
           f"{'s' if count != 1 else ''}.")
    forms = accept.value(count)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@lim.calc_remove_discontinuity.ap_variant("ap_exponential_log_pieces")
def _ap_exponential_log_pieces():
    """k e^{x - a} + d for x < a and m ln(x - a + 1) + px + q for x >= a: continuity gives k = pa + q - d."""
    a = random.choice([0, 1])
    d, m, p, q, k = 0, 1, 1, 3, 3
    for _ in range(100):
        d, m, p, q = random.choice([0, 0, _nonzero(-6, 6)]), _nonzero(-5, 5), _nonzero(-4, 4), random.randint(-8, 8)
        k = p * a + q - d
        if k not in (0, 1):
            break
    exp = "e^{x}" if a == 0 else rf"e^{{x - {a}}}"
    log = r"\ln(x + 1)" if a == 0 else r"\ln x"
    left = f"k{exp}{_signed(d)}"
    right = _join([_coef(m, log), _kx(p)] + ([str(q)] if q else []))
    problem = (
        rf"Let $f(x) = \begin{{cases}} {left} & x < {a} \\ {right} & x \ge {a} \end{{cases}}$ where $k$ is a "
        f"constant. For what value of $k$ is $f$ continuous at $x = {a}$?"
    )
    at_a = p * a + q
    s = Steps()
    s.step(f"Both pieces are continuous, so $f$ is continuous at $x = {a}$ exactly when the left piece's limit "
           f"equals $f({a})$, the right piece's value there.")
    s.step(f"Evaluate each piece at $x = {a}$, using $e^{{0}} = 1$ and $\\ln 1 = 0$.",
           rf"\text{{left: }} k(1){_signed(d)}, \quad \text{{right: }} {m}(0) + {paren(p)}({a}){_signed(q)} = {at_a}")
    s.step("Set them equal and solve for $k$.", rf"k{_signed(d)} = {at_a} \implies k = {k}")
    forms = accept.value(k, "k")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@lim.calc_infinite_limit.ap_variant("ap_abstract_quotient")
def _ap_infinite_abstract():
    """lim_{x -> a^±} (f(x) + c)/D(x) for a continuous f with known f(a), where D -> 0: the signs give ±inf."""
    a = random.randint(-5, 5)
    fa = _nonzero(-9, 9)
    c = random.choice([0, 0, _nonzero(-6, 6)])
    if fa + c == 0:
        c = 0
    top = f"f(x){_signed(c)}"
    kind = random.choice(["x-a", "a-x", "square"])
    side = random.choice(["-", "+"])
    sgn_side = -1 if side == "-" else 1
    if kind == "x-a":
        den, den_sign = _shift(a), sgn_side
    elif kind == "a-x":
        den, den_sign = _poly_tex({1: -1, 0: a}), -sgn_side
    else:
        den, den_sign = rf"{_lin_factor(a)}^{{2}}", 1
    N = fa + c
    sign = (1 if N > 0 else -1) * den_sign
    problem = (
        f"The function $f$ is continuous for all real numbers, and $f({a}) = {fa}$. What is "
        rf"$\lim_{{x \to {a}^{{{side}}}}} \frac{{{top}}}{{{den}}}$? Type inf or -inf."
    )
    where = "less" if side == "-" else "greater"
    pos = {1: "positive", -1: "negative"}
    s = Steps()
    s.step(f"$f$ is continuous, so the numerator approaches its value at $x = {a}$.",
           rf"\lim_{{x \to {a}}} \left({top}\right) = " + (f"{fa}{_signed(c)} = {N}" if c else f"{N}"))
    s.step(f"The denominator approaches $0$, and for $x$ slightly {where} than ${a}$ it is "
           f"{pos[den_sign]}.")
    s.step(f"A {pos[1 if N > 0 else -1]} number divided by a tiny {pos[den_sign]} number grows without bound, "
           f"so the quotient is {pos[sign]} and unbounded.",
           rf"\lim_{{x \to {a}^{{{side}}}}} \frac{{{top}}}{{{den}}} = {'' if sign > 0 else '-'}\infty")
    forms = accept.infinite(sign)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@lim.calc_limit_at_infinity.ap_variant("ap_conjugate_difference")
def _ap_conjugate_at_infinity():
    """lim_{x->inf} (sqrt(A^2x^2 + Bx + C) - Ax) = B/(2A), by the conjugate."""
    A = random.choice([1, 1, 2, 3])
    B = _nonzero(-9, 9)
    C = random.randint(-9, 9)
    flip = random.random() < 0.3
    rad = _poly_tex({2: A * A, 1: B, 0: C})
    root = rf"\sqrt{{{rad}}}"
    expr = rf"{_kx(A)} - {root}" if flip else rf"{root} - {_kx(A)}"
    ans = Fraction(-B if flip else B, 2 * A)
    problem = rf"What is $\lim_{{x \to \infty}} \left({expr}\right)$? {_FRACTION_HINT}"
    lin = _poly_tex({1: B, 0: C})
    over_x = _join([str(B)] + ([_over_x(C)] if C else []))
    inner = _join([str(A * A), _over_x(B)] + ([_over_x(C, 2)] if C else []))
    lead = "-" if flip else ""
    s = Steps()
    s.step(r"Both terms grow without bound, so multiply by the conjugate over itself.",
           rf"{expr} = {lead}\frac{{\left({rad}\right) - {_coef(A * A, "x^{2}")}}}{{{root} + {_kx(A)}}} = "
           rf"{lead}\frac{{{lin}}}{{{root} + {_kx(A)}}}")
    s.step(r"Divide the numerator and denominator by $x$. For $x > 0$, $x = \sqrt{x^{2}}$.",
           rf"{lead}\frac{{{over_x}}}{{\sqrt{{{inner}}} + {A}}}")
    s.step(r"As $x \to \infty$, every term with $x$ in a denominator goes to $0$.",
           rf"\lim_{{x \to \infty}} \left({expr}\right) = {lead}\frac{{{B}}}{{\sqrt{{{A * A}}} + {A}}} = {_ftex(ans)}")
    forms = accept.value(ans)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@lim.calc_ivt.ap_variant("ap_two_functions_equal")
def _ap_ivt_two_functions():
    """Tables of continuous f and g: the one interval where f - g changes sign must contain f(c) = g(c)."""
    xs, fs, gs = [0, 1, 2, 3, 4], [5, 4, 2, 1, 0], [1, 2, 3, 4, 5]
    for _ in range(500):
        start = random.randint(-3, 1)
        cand = [start]
        for _ in range(4):
            cand.append(cand[-1] + random.choice([1, 1, 2]))
        f_vals = [random.randint(-6, 9) for _ in cand]
        g_vals = [random.randint(-6, 9) for _ in cand]
        diffs = [f - g for f, g in zip(f_vals, g_vals)]
        if 0 not in diffs and sum(diffs[i] * diffs[i + 1] < 0 for i in range(4)) == 1:
            xs, fs, gs = cand, f_vals, g_vals
            break
    hs = [f - g for f, g in zip(fs, gs)]
    i = next(i for i in range(4) if hs[i] * hs[i + 1] < 0)
    lo, hi = xs[i], xs[i + 1]
    problem = (
        "The functions $f$ and $g$ are continuous for all real numbers. Selected values are given in the table. "
        "Between which two consecutive $x$-values in the table must there be a value $c$ with $f(c) = g(c)$? "
        f"Type the interval, such as (0, 1). ${_fit(der._grid([('x', xs), ('f(x)', fs), ('g(x)', gs)]))}$"
    )
    forms = accept.interval(lo, hi, either_ends=True)
    forms = accept.words(*forms, f"{lo}, {hi}", f"{lo} and {hi}", f"between {lo} and {hi}")
    s = Steps()
    s.step("Let $h(x) = f(x) - g(x)$. It is continuous, and $f(c) = g(c)$ exactly when $h(c) = 0$. By the "
           "Intermediate Value Theorem, $h$ has a zero between two points where its values have opposite signs.")
    s.step("Compute $h$ at each table value.", r", \quad ".join(f"h({x}) = {h}" for x, h in zip(xs, hs)))
    s.step(f"$h$ changes sign only between $x = {lo}$ and $x = {hi}$ (${hs[i]}$ and ${hs[i + 1]}$), so a $c$ with "
           f"$f(c) = g(c)$ is guaranteed there.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ==================================== derivatives ====================================

_TANK_CONTEXTS = [
    # (letter, what it measures, unit, time unit (plural, singular))
    ("W", "the amount of water in a storage tank", "gallons", "hours", "hour"),
    ("T", "the temperature inside a greenhouse", "degrees Fahrenheit", "hours", "hour"),
    ("P", "the number of people waiting in line at a museum", "people", "minutes", "minute"),
]


@der.calc_average_rate_of_change.ap_variant("ap_instantaneous_vs_average")
def _ap_instantaneous_vs_average():
    """A cubic model on 0 <= t <= T: W'(t0) minus the average rate of change of W over [0, T]."""
    letter, what, unit, times, per = random.choice(_TANK_CONTEXTS)
    poly, T, t0, ans = {3: -1, 2: 6, 1: 2, 0: 60}, 6, 3, Fraction(9)
    for _ in range(300):
        cand = {3: random.choice([-1, 1]), 2: random.randint(-6, 6), 1: random.randint(-10, 10),
                0: random.randint(40, 150)}
        span = random.randint(4, 8)
        point = random.randint(1, span - 1)
        if any(_poly_eval(cand, t) <= 0 for t in range(span + 1)):
            continue
        avg = Fraction(_poly_eval(cand, span) - _poly_eval(cand, 0), span)
        diff = _poly_eval(_poly_deriv(cand), point) - avg
        if diff != 0 and _short_frac(diff, 8, 150):
            poly, T, t0, ans = cand, span, point, diff
            break
    d = _poly_deriv(poly)
    WT, W0 = _poly_eval(poly, T), _poly_eval(poly, 0)
    avg = Fraction(WT - W0, T)
    inst = _poly_eval(d, t0)
    problem = (
        f"Let ${letter}(t)$ be {what}, in {unit}, where $t$ is measured in {times}. For $0 \\le t \\le {T}$, "
        f"${letter}(t) = {_poly_tex(poly, 't')}$. By how much does the instantaneous rate of change of ${letter}$ at "
        f"$t = {t0}$ exceed the average rate of change of ${letter}$ over $0 \\le t \\le {T}$, in {unit} per {per}? "
        f"(A negative answer means it is smaller.) {_FRACTION_HINT}"
    )
    s = Steps()
    s.formula(f"The average rate of change over $0 \\le t \\le {T}$",
              rf"\frac{{{letter}({T}) - {letter}(0)}}{{{T} - 0}} = \frac{{{WT} - {W0}}}{{{T}}} = {_ftex(avg)}")
    s.step(f"The instantaneous rate of change is the derivative. Differentiate with the power rule and substitute "
           f"$t = {t0}$.",
           rf"{letter}'(t) = {_poly_tex(d, 't')}, \quad {letter}'({t0}) = {inst}")
    s.step("Subtract the average rate from the instantaneous rate.",
           rf"{inst} - {paren(_ftex(avg))} = {_ftex(ans)}")
    forms = accept.value(ans)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


_RATE_TABLE_CONTEXTS = [
    # (letter, what it measures, unit, rate unit, time unit (plural, singular))
    ("H", "the height of a weather balloon above the ground", "feet", "feet per minute", "minutes", "minute"),
    ("T", "the temperature of a cup of tea", "degrees Celsius", "degrees Celsius per minute", "minutes", "minute"),
    ("A", "the amount of water in a reservoir", "million gallons", "million gallons per day", "days", "day"),
]


@der.calc_estimate_derivative_table.ap_variant("ap_second_derivative_from_rates")
def _ap_second_derivative_from_rates():
    """Estimate H''(t*) from a table of H'(t) with unequal spacing, using the two times around t*."""
    letter, what, unit, rate, times, per = random.choice(_RATE_TABLE_CONTEXTS)
    ts = [0]
    while len(ts) < 5:
        ts.append(ts[-1] + random.choice([1, 2, 2, 3, 4, 5]))
    if all(ts[k + 1] - ts[k] < 2 for k in range(4)):
        ts[-1] += 2
    rates = [random.randint(-20, 40) for _ in ts]
    i = random.choice([k for k in range(4) if ts[k + 1] - ts[k] >= 2])
    t_star = random.randint(ts[i] + 1, ts[i + 1] - 1)
    t1, t2, r1, r2 = ts[i], ts[i + 1], rates[i], rates[i + 1]
    ans = Fraction(r2 - r1, t2 - t1)
    table = der._grid([(rf"t \text{{ ({times})}}", ts), (rf"{letter}'(t) \text{{ ({rate})}}", rates)])
    problem = (
        f"Let ${letter}(t)$ be {what}, in {unit}, at time $t$ {times}. The function ${letter}$ is twice "
        f"differentiable, and selected values of ${letter}'(t)$ are given in the table. Using the values of "
        f"${letter}'$ at the table times just before and just after $t = {t_star}$, estimate ${letter}''({t_star})$, "
        f"in {rate} per {per}. {_FRACTION_HINT} ${table}$"
    )
    s = Steps()
    s.step(f"${letter}''$ is the rate of change of ${letter}'$, so estimate it with the difference quotient of "
           f"${letter}'$ over the table interval around $t = {t_star}$, from $t = {t1}$ to $t = {t2}$.")
    s.formula("The difference quotient",
              rf"{letter}''({t_star}) \approx \frac{{{letter}'({t2}) - {letter}'({t1})}}{{{t2} - {t1}}}")
    s.substitute(rf"\frac{{{r2} - {paren(r1)}}}{{{t2 - t1}}} = {_ftex(ans)}",
                 text="Substitute the table values and divide.")
    forms = accept.value(ans)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@der.calc_differentiability.ap_variant("ap_from_one_sided_facts")
def _ap_differentiability_from_facts():
    """Continuity and one-sided limits of f' at x = a stated; classify f there (dropdown)."""
    a = random.randint(-4, 5)
    outcome = random.choice(list(der._CLASSIFY_FORMS))
    L = random.randint(-9, 9)
    if outcome == "not continuous":
        if random.random() < 0.5:
            left, right = L, random.choice([v for v in range(-9, 10) if v != L])
            value = random.choice([left, right])
        else:
            left = right = L
            value = random.choice([v for v in range(-9, 10) if v != L])
        d1 = _nonzero(-6, 6)
        d2 = random.choice([d1, _nonzero(-6, 6)])
    else:
        left = right = value = L
        d1 = random.randint(-6, 6)
        d2 = d1 if outcome == "differentiable" else random.choice([v for v in range(-6, 7) if v != d1])
    problem = (
        f"The function $f$ is defined for all real numbers and differentiable for all $x \\ne {a}$. It is known "
        rf"that $\lim_{{x \to {a}^{{-}}}} f(x) = {left}$, $\lim_{{x \to {a}^{{+}}}} f(x) = {right}$, $f({a}) = {value}$, "
        rf"$\lim_{{x \to {a}^{{-}}}} f'(x) = {d1}$ and $\lim_{{x \to {a}^{{+}}}} f'(x) = {d2}$. Which best describes "
        f"$f$ at $x = {a}$?"
    )
    s = Steps()
    s.step(f"Check continuity first: $f$ is continuous at $x = {a}$ only if both one-sided limits of $f$ equal "
           f"$f({a})$.")
    if outcome == "not continuous":
        if left != right:
            s.step(f"The one-sided limits ${left}$ and ${right}$ differ, so $f$ is not continuous at $x = {a}$. "
                   "A function that isn't continuous at a point can't be differentiable there, whatever $f'$ does.")
        else:
            s.step(f"The limit is ${L}$ but $f({a}) = {value}$, so $f$ is not continuous at $x = {a}$. A function "
                   "that isn't continuous at a point can't be differentiable there, whatever $f'$ does.")
    else:
        s.step(f"Both one-sided limits equal $f({a}) = {L}$, so $f$ is continuous at $x = {a}$. For a continuous "
               f"$f$, the one-sided limits of $f'$ give the slopes from each side.")
        if outcome == "differentiable":
            s.step(f"The slopes match ($\\,{d1} = {d2}$), so $f$ is differentiable at $x = {a}$, with "
                   f"$f'({a}) = {d1}$.")
        else:
            s.step(f"The slopes differ ($\\,{d1} \\ne {d2}$): the graph has a corner, so $f$ is not differentiable "
                   f"at $x = {a}$.")
    words = der._CLASSIFY_FORMS[outcome]
    forms = accept.choice(words[0], list(der._CLASSIFY_FORMS), *words[1:])
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# Rational exponents and how each power of x is written in the problem: (body, in numerator?).
_RADICALS = {
    Fraction(1, 2): (r"\sqrt{x}", True),
    Fraction(-1, 2): (r"\sqrt{x}", False),
    Fraction(1, 3): (r"\sqrt[3]{x}", True),
    Fraction(-1, 3): (r"\sqrt[3]{x}", False),
    Fraction(2, 3): (r"\sqrt[3]{x^{2}}", True),
    Fraction(-2, 3): (r"\sqrt[3]{x^{2}}", False),
    Fraction(3, 2): (r"x\sqrt{x}", True),
    Fraction(-1): ("x", False),
    Fraction(-2): ("x^{2}", False),
}
_POINTS = {2: [4, 9, 16, 64], 3: [8, 27, 64]}


def _power(x0, e):
    """``x0 ** e`` exactly, for an x0 that is a perfect power of e's denominator."""
    q = e.denominator
    root = round(x0 ** (1 / q))
    return Fraction(root) ** e.numerator


def _radical_term(c, e, first):
    r"""The term ``c x^e`` as the problem writes it (``6\sqrt[3]{x}``, `` - \frac{4}{\sqrt{x}}``)."""
    body, on_top = _RADICALS[e]
    mag = abs(c)
    tex = _coef(mag, body) if on_top else rf"\frac{{{mag}}}{{{body}}}"
    if first:
        return tex if c > 0 else f"-{tex}"
    return f" + {tex}" if c > 0 else f" - {tex}"


def _xpow_tex(c, e):
    return _coef(c, "x") if e == 1 else _coef(c, rf"x^{{{e}}}")


def _radical_value(terms, x0):
    return sum(c * e * _power(x0, e - 1) for c, e in terms)


@der.calc_power_rule_rational_exponent.ap_variant("ap_two_radical_terms")
def _ap_two_radical_terms():
    """f = c1 x^{e1} + c2 x^{e2} written with radicals and quotients; f'(x0) at a perfect power."""
    terms, x0 = [(6, Fraction(1, 3)), (-4, Fraction(-1))], 8
    for _ in range(300):
        e1, e2 = random.sample(list(_RADICALS), 2)
        if e1.denominator == 1 and e2.denominator == 1:
            continue
        qs = {e.denominator for e in (e1, e2)} - {1}
        pts = [x for x in dict.fromkeys(_POINTS[2] + _POINTS[3]) if all(x in _POINTS[q] for q in qs)]
        cand = [(_nonzero(-9, 9), e1), (_nonzero(-9, 9), e2)]
        point = random.choice(pts)
        value = _radical_value(cand, point)
        if value != 0 and _short_frac(value, 12, 99):
            terms, x0 = cand, point
            break
    ans = _radical_value(terms, x0)
    (c1, e1), (c2, e2) = terms
    shown = _radical_term(c1, e1, True) + _radical_term(c2, e2, False)
    problem = rf"If $f(x) = {shown}$, what is $f'({x0})$? {_FRACTION_HINT}"
    powers = _join([_xpow_tex(c, e) for c, e in terms])
    deriv = _join([_xpow_tex(c * e, e - 1) for c, e in terms])
    values = [c * e * _power(x0, e - 1) for c, e in terms]
    s = Steps()
    s.step("Rewrite each radical and quotient as a power of $x$.", f"f(x) = {powers}")
    s.formula("The power rule", r"\frac{d}{dx}\left[x^n\right] = nx^{n-1}")
    s.step("Apply it to each term.", f"f'(x) = {deriv}")
    s.step(f"Substitute $x = {x0}$ and add.",
           rf"f'({x0}) = {_join([_ftex(v) for v in values])} = {_ftex(ans)}")
    forms = accept.value(ans)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@der.calc_normal_line.ap_variant("ap_normal_intercept_from_table")
def _ap_normal_intercept_from_table():
    """x-intercept of the normal line at x = a, with f(a) and f'(a) read from a table: a + f(a) f'(a)."""
    xs = sorted(random.sample(range(-3, 7), 4))
    for _ in range(100):
        fs = [_nonzero(-9, 9) for _ in xs]
        ds = [_nonzero(-6, 6) for _ in xs]
        j = random.randrange(4)
        if abs(xs[j] + fs[j] * ds[j]) <= 60:
            break
    a, fa, m = xs[j], fs[j], ds[j]
    ans = a + fa * m
    table = der._grid([("x", xs), ("f(x)", fs), ("f'(x)", ds)])
    problem = (
        "The function $f$ is differentiable, and selected values of $f$ and its derivative $f'$ are given in the "
        f"table. What is the $x$-intercept of the line normal to the graph of $f$ at $x = {a}$? ${table}$"
    )
    normal = rf"-\frac{{1}}{{{m}}}" if m > 0 else rf"\frac{{1}}{{{-m}}}"
    s = Steps()
    s.step(f"The normal line is perpendicular to the tangent line, so its slope is the negative reciprocal of "
           f"$f'({a}) = {m}$.", rf"m_{{\text{{normal}}}} = {normal}")
    s.step(f"It passes through $({a}, {fa})$.", rf"y - {paren(fa)} = {normal}\left({_shift(a)}\right)")
    s.step(f"Set $y = 0$ and solve for $x$: multiply both sides by ${paren(m)}$.",
           rf"x = {a} + ({fa})({m}) = {ans}")
    forms = accept.words(*accept.value(ans, "x"), f"({ans}, 0)")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


def _piece_values(kind, c, k):
    """The right piece's value and slope at x = c: k sqrt(c), k/(2 sqrt(c)) or k/c, -k/c^2."""
    if kind == "sqrt":
        r = math.isqrt(c)
        return Fraction(k * r), Fraction(k, 2 * r)
    return Fraction(k, c), Fraction(-k, c * c)


def _ab_for(kind, c, k):
    g, gp = _piece_values(kind, c, k)
    a = gp / (2 * c)
    return g, gp, a, g - a * c * c


@der.calc_piecewise_differentiable.ap_variant("ap_radical_or_reciprocal_piece")
def _ap_radical_or_reciprocal_piece():
    """ax^2 + b for x <= c and k sqrt(x) (or k/x) for x > c, differentiable at c: find a or b."""
    kind, c, k = "sqrt", 1, 4
    for _ in range(300):
        cand_kind = random.choice(["sqrt", "reciprocal"])
        cand_c = random.choice([1, 4, 9]) if cand_kind == "sqrt" else random.choice([1, 2, 3])
        cand_k = _nonzero(-12, 12)
        _, _, a, b = _ab_for(cand_kind, cand_c, cand_k)
        if _short_frac(a) and _short_frac(b) and a != 0 and b != 0:
            kind, c, k = cand_kind, cand_c, cand_k
            break
    g, gp, a, b = _ab_for(kind, c, k)
    ask = random.choice(["a", "b"])
    ans = a if ask == "a" else b
    if kind == "sqrt":
        right = _coef(k, r"\sqrt{x}")
        slope = (rf"\frac{{{k}}}{{2\sqrt{{x}}}}" if k > 0 else rf"-\frac{{{-k}}}{{2\sqrt{{x}}}}")
    else:
        right = rf"\frac{{{k}}}{{x}}" if k > 0 else rf"-\frac{{{-k}}}{{x}}"
        slope = rf"{'-' if k > 0 else ''}\frac{{{abs(k)}}}{{x^{{2}}}}"
    problem = (
        rf"Let $f(x) = \begin{{cases}} ax^{{2}} + b & x \le {c} \\ {right} & x > {c} \end{{cases}}$ where $a$ and $b$ "
        f"are constants. If $f$ is differentiable at $x = {c}$, what is the value of ${ask}$? {_FRACTION_HINT}"
    )
    s = Steps()
    s.step(f"Differentiable at $x = {c}$ means the pieces meet (continuity) and their slopes match there.")
    s.step("Continuity: the pieces agree at the break.", rf"a({c})^{{2}} + b = {_ftex(g)}")
    s.step(f"Slopes: the left piece has derivative $2ax$, and the right piece has derivative ${slope}$.",
           rf"2a({c}) = {_ftex(gp)} \implies a = {_ftex(a)}")
    s.step("Substitute $a$ into the continuity equation.",
           rf"b = {_ftex(g)} - {paren(_ftex(a))}({c * c}) = {_ftex(b)}")
    forms = accept.value(ans, ask)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@der.calc_inverse_function_derivative.ap_variant("ap_transcendental_by_inspection")
def _ap_inverse_transcendental():
    """f = a e^x + bx + c (or a ln x + bx + c), g = f^{-1}; g'(f(x0)) = 1/f'(x0) with x0 = 0 (or 1)."""
    kind = random.choice(["exp", "log"])
    a, b, c = random.randint(1, 4), random.randint(1, 5), random.randint(-5, 5)
    const = [str(c)] if c else []
    if kind == "exp":
        x0, func = 0, _join([_coef(a, "e^{x}"), _kx(b)] + const)
        y0, slope = a + c, a + b
        deriv = _join([_coef(a, "e^{x}"), str(b)])
        domain, why = "", "e^{0} = 1"
    else:
        x0, func = 1, _join([_coef(a, r"\ln x"), _kx(b)] + const)
        y0, slope = b + c, a + b
        deriv = _join([rf"\frac{{{a}}}{{x}}", str(b)])
        domain, why = " for $x > 0$", r"\ln 1 = 0"
    ans = Fraction(1, slope)
    problem = (
        f"Let $f(x) = {func}${domain}. The function $f$ is increasing, and $g$ is the inverse function of $f$. "
        f"What is the value of $g'({y0})$? {_FRACTION_HINT}"
    )
    s = Steps()
    s.formula("The derivative of an inverse function", r"g'(y) = \frac{1}{f'\left(g(y)\right)}")
    s.step(f"Find $g({y0})$, the $x$ with $f(x) = {y0}$. Try $x = {x0}$, where ${why}$.",
           rf"f({x0}) = {y0} \implies g({y0}) = {x0}")
    s.step(f"Differentiate $f$ and evaluate at $x = {x0}$.", rf"f'(x) = {deriv}, \quad f'({x0}) = {slope}")
    s.step("Take the reciprocal.", rf"g'({y0}) = \frac{{1}}{{{slope}}}")
    forms = accept.value(ans)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@der.calc_inverse_trig_derivative.ap_variant("ap_arctan_of_table_function")
def _ap_arctan_of_table_function():
    """h(x) = arctan(g(x)) with g and g' from a table: h'(a) = g'(a)/(1 + g(a)^2)."""
    xs = sorted(random.sample(range(-2, 6), 4))
    gs, ds, j = [1, 2, 3, 2], [4, 5, 6, 2], 0
    for _ in range(200):
        cand_g = [_nonzero(-4, 4) for _ in xs]
        cand_d = [_nonzero(-9, 9) for _ in xs]
        cand_j = random.randrange(4)
        if _short_frac(Fraction(cand_d[cand_j], 1 + cand_g[cand_j] ** 2), 17, 99):
            gs, ds, j = cand_g, cand_d, cand_j
            break
    a, ga, da = xs[j], gs[j], ds[j]
    ans = Fraction(da, 1 + ga * ga)
    table = der._grid([("x", xs), ("g(x)", gs), ("g'(x)", ds)])
    problem = (
        "The function $g$ is differentiable, and selected values of $g$ and $g'$ are given in the table. Let "
        rf"$h(x) = \arctan\left(g(x)\right)$. What is the value of $h'({a})$? {_FRACTION_HINT} ${table}$"
    )
    s = Steps()
    s.formula("By the chain rule, the derivative of an arctangent",
              r"\frac{d}{dx}\left[\arctan u\right] = \frac{u'}{1 + u^{2}}")
    s.step("Apply it with $u = g(x)$.", r"h'(x) = \frac{g'(x)}{1 + \left(g(x)\right)^{2}}")
    s.substitute(rf"h'({a}) = \frac{{{da}}}{{1 + ({ga})^{{2}}}} = \frac{{{da}}}{{{1 + ga * ga}}} = {_ftex(ans)}",
                 text=f"Read $g({a}) = {ga}$ and $g'({a}) = {da}$ from the table and substitute.")
    forms = accept.value(ans)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ============================ applications of the derivative ============================

_FLOW_CONTEXTS = [
    # (sentence opening, rate unit, time unit (plural, singular), domain end)
    ("Water flows into a storage tank at a rate", "gallons per hour", "hours", "hour", 12),
    ("Oil leaks from a damaged tanker at a rate", "barrels per hour", "hours", "hour", 10),
    ("Cars arrive at a toll plaza at a rate", "cars per minute", "minutes", "minute", 30),
]
_DECAY_RATES = [Fraction(1, 10), Fraction(1, 5), Fraction(1, 4), Fraction(3, 10), Fraction(1, 2)]


def _rate_model():
    """A rate model R(t) as ``(tex, R, R', R' tex)``: exponential approach, logarithmic or square-root growth."""
    kind = random.choice(["exp", "log", "sqrt"])
    if kind == "exp":
        A, B, k = random.randint(20, 60), random.randint(10, 40), random.choice(_DECAY_RATES)
        sign = random.choice([1, -1])
        tex = f"{A} {'+' if sign > 0 else '-'} {B}e^{{-{num(k)}t}}"
        return (tex, lambda t: A + sign * B * math.exp(-float(k) * t),
                lambda t: -sign * B * float(k) * math.exp(-float(k) * t),
                rf"{_ftex(-sign * B * k)}e^{{-{num(k)}t}}")
    if kind == "log":
        A, b = random.randint(5, 30), random.randint(1, 5)
        return (rf"{A}\ln(t + {b})", lambda t: A * math.log(t + b), lambda t: A / (t + b),
                rf"\frac{{{A}}}{{t + {b}}}")
    A, b = random.randint(4, 20), random.randint(1, 5)
    return (rf"{A}\sqrt{{t + {b}}}", lambda t: A * math.sqrt(t + b), lambda t: A / (2 * math.sqrt(t + b)),
            rf"\frac{{{A}}}{{2\sqrt{{t + {b}}}}}")


@app.calc_derivative_in_context.ap_variant("ap_rate_of_a_rate")
def _ap_rate_of_a_rate():
    """A rate model R(t) with units; R'(t0), the rate at which the rate changes, to three decimals."""
    opening, rate, times, per, end = random.choice(_FLOW_CONTEXTS)
    tex, R, Rp, rp_tex = _rate_model()
    t0 = random.randint(1, end - 1)
    value = Rp(t0)
    problem = (
        f"{opening} modeled by $R(t) = {tex}$ {rate}, for $0 \\le t \\le {end}$, where $t$ is measured in {times}. "
        f"Find $R'({t0})$, the rate at which $R$ is changing at time $t = {t0}$, in {rate} per {per}. {_ROUND}"
    )
    solution = num(value)
    s = Steps()
    s.step(f"$R'(t)$ is the rate of change of the rate $R(t)$, so it is measured in {rate} per {per}. "
           "Differentiate the model.", f"R'(t) = {rp_tex}")
    s.step(f"Substitute $t = {t0}$.", rf"R'({t0}) \approx {num(value, 6)}")
    trend = "increasing" if value > 0 else "decreasing"
    s.step(f"The sign tells the story: at $t = {t0}$ the rate is {trend} by about ${num(abs(value))}$ {rate} "
           f"per {per}.")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


# dy/dx = F(x, y) for the tangent-line estimate: (LaTeX with {p}/{q} slots, F).
def _slope_field():
    kind = random.choice(["product", "linear", "square", "product_square"])
    p, q = _nonzero(-3, 3), _nonzero(-3, 3)
    if kind == "product":
        return _coef(p, "xy"), lambda x, y: p * x * y
    if kind == "linear":
        return _join([_kx(p), _kx(q, "y")]), lambda x, y: p * x + q * y
    if kind == "square":
        return _join(["x^{2}", _kx(q, "y")]), lambda x, y: x * x + q * y
    return _join([_coef(p, "xy^{2}"), str(q)]), lambda x, y: p * x * y * y + q


@app.calc_linear_approximation.ap_variant("ap_from_differential_equation")
def _ap_linear_approx_from_de():
    """y = f(x) solves dy/dx = F(x, y) with f(x0) = y0; the tangent-line estimate of f(x0 + h)."""
    for _ in range(200):
        tex, F = _slope_field()
        x0, y0 = random.randint(-2, 3), _nonzero(-3, 4)
        m = F(x0, y0)
        if m != 0 and abs(m) <= 30:
            break
    h = random.choice([Fraction(1, 10), Fraction(-1, 10), Fraction(1, 5), Fraction(-1, 5), Fraction(1, 2)])
    x1 = x0 + h
    est = y0 + m * h
    forms = app._exact_forms(est)
    problem = (
        rf"Let $y = f(x)$ be the particular solution to the differential equation $\frac{{dy}}{{dx}} = {tex}$ with "
        f"initial condition $f({x0}) = {y0}$. Use the line tangent to the graph of $f$ at $x = {x0}$ to approximate "
        f"$f({num(x1)})$. Give the exact value of the approximation."
    )
    s = Steps()
    s.step(f"The slope of the tangent line at $({x0}, {y0})$ is $\\frac{{dy}}{{dx}}$ there. Substitute "
           f"$x = {x0}$ and $y = {y0}$ into the differential equation.",
           rf"\left.\frac{{dy}}{{dx}}\right|_{{({x0}, {y0})}} = {m}")
    s.formula("The tangent line", rf"y = {y0} + {paren(m)}\left({_shift(x0)}\right)")
    s.step(f"Evaluate it at $x = {num(x1)}$.",
           rf"f({num(x1)}) \approx {y0} + {paren(m)}({num(h)}) = {num(est)}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


def _cut_points(lo, hi, count, gap=2):
    """`count` sorted integers strictly inside (lo, hi), each at least `gap` from its neighbours and the ends."""
    for _ in range(200):
        pts = sorted(random.sample(range(lo + gap, hi - gap + 1), count))
        if all(b - a >= gap for a, b in zip(pts, pts[1:])):
            return pts
    return [lo + gap * (i + 1) for i in range(count)]


@app.calc_increasing_decreasing.ap_variant("ap_from_derivative_table")
def _ap_increasing_from_table():
    """f' is continuous on [L, R] with known zeros; a table of f' at a point in each piece gives the signs."""
    count = random.choice([2, 3])
    L = random.randint(-6, -3)
    R = random.randint(max(4, L + 2 * count + 2), 8)
    zeros = _cut_points(L, R, count)
    bounds = [L] + zeros + [R]
    first = random.choice([1, -1])
    signs = [first * (-1) ** i for i in range(len(bounds) - 1)]
    tests = [random.randint(lo + 1, hi - 1) for lo, hi in zip(bounds, bounds[1:])]
    vals = [sg * random.randint(1, 9) for sg in signs]
    want = random.choice([1, -1])
    word = "increasing" if want > 0 else "decreasing"
    pieces = [(lo, hi) for lo, hi, sg in zip(bounds, bounds[1:], signs) if sg == want]
    forms = accept.union(pieces, either_ends=True)
    zero_text = ", ".join(f"$x = {z}$" for z in zeros[:-1]) + f" and $x = {zeros[-1]}$"
    problem = (
        f"The function $f$ is differentiable on the closed interval $[{L}, {R}]$, and its derivative $f'$ is "
        f"continuous. The only zeros of $f'$ on the interval are {zero_text}. Selected values of $f'$ are given in the "
        f"table. On what interval(s) is $f$ {word}? Write your answer in interval notation, using U to join two "
        f"intervals. ${der._grid([('x', tests), ("f'(x)", vals)])}$"
    )
    s = Steps()
    s.step(f"$f$ is {word} where $f'(x) {'>' if want > 0 else '<'} 0$. A continuous $f'$ can change sign only at "
           "its zeros, so it keeps one sign on each piece between them.")
    s.step("Each table value gives the sign of $f'$ on its piece.",
           r", \quad ".join(f"({lo}, {hi}): f'({t}) = {v} {'>' if v > 0 else '<'} 0"
                            for lo, hi, t, v in zip(bounds, bounds[1:], tests, vals)))
    s.step(f"Keep the pieces where $f'$ is {'positive' if want > 0 else 'negative'}.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@app.calc_first_derivative_test.ap_variant("ap_graph_of_derivative")
def _ap_first_test_graph_words():
    """The graph of f' described: crossings, one touch, and its sign far left; where f has relative max/min."""
    for _ in range(200):
        zeros = sorted(random.sample(range(-6, 7), 3))
        touch = random.choice(zeros)
        first = random.choice([1, -1])
        signs = [first]
        for z in zeros:
            signs.append(signs[-1] if z == touch else -signs[-1])
        maxima = [z for z, (l, r) in zip(zeros, zip(signs, signs[1:])) if l > 0 > r]
        minima = [z for z, (l, r) in zip(zeros, zip(signs, signs[1:])) if l < 0 < r]
        kind = random.choice(["maximum", "minimum"])
        answer = maxima if kind == "maximum" else minima
        if answer:
            break
    crossings = [z for z in zeros if z != touch]
    problem = (
        f"The function $f$ is differentiable for all real numbers. The graph of its derivative $f'$ crosses the "
        f"$x$-axis at $x = {crossings[0]}$ and $x = {crossings[1]}$, touches the $x$-axis without crossing it at "
        f"$x = {touch}$, and has no other $x$-intercepts. Also, $f'(x) {'>' if first > 0 else '<'} 0$ for "
        f"$x < {zeros[0]}$. At what $x$-value(s) does $f$ have a relative {kind}? {_LIST_HINT}"
    )
    s = Steps()
    s.step("First Derivative Test: $f$ has a relative maximum where $f'$ changes from positive to negative, a "
           "relative minimum where it changes from negative to positive, and neither where it doesn't change sign.")
    bounds = [r"-\infty"] + [str(z) for z in zeros] + [r"\infty"]
    s.step("Build the sign chart. The sign flips at each crossing and stays the same at the touching point.",
           r", \quad ".join(f"({lo}, {hi}): {'+' if sg > 0 else '-'}"
                            for lo, hi, sg in zip(bounds, bounds[1:], signs)))
    found = ", ".join(f"$x = {z}$" for z in answer)
    s.step(f"$f'$ changes from {'positive to negative' if kind == 'maximum' else 'negative to positive'} at "
           f"{found}. At $x = {touch}$ there is no sign change, so no extremum.")
    forms = accept.values(answer, var="x")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@app.calc_second_derivative_test.ap_variant("ap_from_table")
def _ap_second_test_table():
    """A table of f, f' and f''; at the column where f' = 0, the sign of f'' classifies the point (dropdown)."""
    xs = sorted(random.sample(range(-3, 7), 4))
    j = random.randrange(4)
    verdict = random.choices(["relative minimum", "relative maximum", "inconclusive"], [2, 2, 1])[0]
    fs = [random.randint(-9, 9) for _ in xs]
    d1 = [_nonzero(-8, 8) for _ in xs]
    d2 = [random.randint(-8, 8) for _ in xs]
    d1[j] = 0
    d2[j] = {"relative minimum": random.randint(1, 8), "relative maximum": -random.randint(1, 8),
             "inconclusive": 0}[verdict]
    c = xs[j]
    table = der._grid([("x", xs), ("f(x)", fs), ("f'(x)", d1), ("f''(x)", d2)])
    problem = (
        "The function $f$ is twice differentiable for all real numbers. Selected values of $f$, $f'$ and $f''$ are "
        f"given in the table. Based on the Second Derivative Test, what can be concluded about $f$ at $x = {c}$? "
        f"${table}$"
    )
    s = Steps()
    s.step(f"The table gives $f'({c}) = 0$, so $x = {c}$ is a critical point.")
    s.step("Second Derivative Test: at a critical point, $f'' > 0$ (concave up) gives a relative minimum, "
           "$f'' < 0$ (concave down) gives a relative maximum, and $f'' = 0$ makes the test inconclusive.")
    if verdict == "inconclusive":
        s.step(f"Here $f''({c}) = 0$, so this test can't classify the point.")
    else:
        s.step(f"Here $f''({c}) = {d2[j]}$, which is {'positive' if d2[j] > 0 else 'negative'}, so the graph is "
               f"concave {'up' if d2[j] > 0 else 'down'} at $x = {c}$. The value $f({c})$ doesn't matter.")
    forms = app._verdict_forms(verdict, app._SECOND_TEST_OPTIONS)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@app.calc_absolute_extrema.ap_variant("ap_logarithmic_on_interval")
def _ap_abs_extrema_log():
    """f(x) = bx - a ln x on [L, R] (critical point c = a/b inside); absolute min (at c) or max (an endpoint)."""
    for _ in range(200):
        b, c = random.choice([1, 1, 2, 3]), random.randint(2, 5)
        a = b * c
        L, R = random.randint(1, c - 1), random.randint(c + 1, c + 4)
        f = lambda x: b * x - a * math.log(x)  # noqa: E731 - b, a fixed for this draw
        kind = random.choice(["minimum", "maximum"])
        if kind == "minimum" or abs(f(L) - f(R)) > 0.01:
            break
    f = lambda x: b * x - a * math.log(x)  # noqa: E731
    cands = {L: f(L), c: f(c), R: f(R)}
    where = c if kind == "minimum" else max((L, R), key=lambda x: cands[x])
    value = cands[where]
    solution = num(value)
    func = rf"{_kx(b)} - {a}\ln x"
    problem = (
        f"What is the absolute {kind} value of $f(x) = {func}$ on the closed interval $[{L}, {R}]$? {_ROUND}"
    )
    s = Steps()
    s.step("On a closed interval, the absolute extrema occur at critical points or endpoints (the Extreme Value "
           "Theorem / Candidates Test).")
    s.step("Find the critical point.", rf"f'(x) = {b} - \frac{{{a}}}{{x}} = 0 \implies x = {c}")
    evals = [f"f(1) = {b}" if x == 1 else rf"f({x}) = {b * x} - {a}\ln {x} \approx {num(v)}"
             for x, v in cands.items()]
    s.step("Evaluate $f$ at the endpoints and the critical point.", r", \quad ".join(evals))
    s.step(f"The {'smallest' if kind == 'minimum' else 'largest'} of these is $f({where})$.")
    s.answer(solution, lead=_ROUNDED if Fraction(solution) != value else "The answer is")
    return problem, solution, s.done()


@app.calc_optimization.ap_variant("ap_rectangle_under_parabola")
def _ap_rectangle_under_parabola():
    """Largest rectangle under y = c - bx^2 (base on the x-axis, or in the first quadrant at the origin)."""
    b, x_star = random.choice([1, 1, 2, 3]), random.choice([1, 2, 3])
    if b == 3 and x_star == 3:
        x_star = 2
    c = 3 * b * x_star ** 2
    kind = random.choice(["symmetric", "quadrant"])
    curve = f"y = {c} - {_coef(b, 'x^{2}')}"
    width = 2 if kind == "symmetric" else 1
    area = width * x_star * (c - b * x_star ** 2)
    if kind == "symmetric":
        problem = (
            f"A rectangle has its base on the $x$-axis and its two upper vertices on the parabola ${curve}$. What is "
            "the largest possible area of the rectangle?"
        )
        setup = f"With upper vertices $(\\pm x, {c} - {_coef(b, 'x^{2}')})$, the width is $2x$."
    else:
        problem = (
            "A rectangle in the first quadrant has one vertex at the origin, two sides along the coordinate axes, "
            f"and the vertex opposite the origin on the graph of ${curve}$. What is the largest possible area of the "
            "rectangle?"
        )
        setup = f"With the far vertex at $(x, {c} - {_coef(b, 'x^{2}')})$, the width is $x$."
    A = {1: width * c, 3: -width * b}
    s = Steps()
    s.step(f"{setup} Write the area as a function of $x$.",
           rf"A(x) = {'2x' if width == 2 else 'x'}\left({c} - {_coef(b, 'x^{2}')}\right) = {_poly_tex(A)}")
    s.step("Set the derivative equal to zero.",
           rf"A'(x) = {_poly_tex(_poly_deriv(A))} = 0 \implies x = {x_star}")
    s.step(f"$A''(x) = {_poly_tex(_poly_deriv(_poly_deriv(A)))} < 0$ for $x > 0$, so this is a maximum. "
           "Evaluate the area there.",
           rf"A({x_star}) = {_at(A, x_star)}")
    forms = accept.value(area)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# Monomials x^i y^j available to build an implicit curve.
_MONOMIALS = [(2, 1), (1, 2), (3, 0), (0, 3), (1, 1), (2, 0), (0, 2), (1, 0), (0, 1)]


def _xy_tex(poly):
    """A polynomial in x and y, ``{(i, j): c}``, as LaTeX (higher total degree first)."""
    def body(i, j):
        bx = "" if i == 0 else "x" if i == 1 else f"x^{{{i}}}"
        by = "" if j == 0 else "y" if j == 1 else f"y^{{{j}}}"
        return bx + by
    terms = sorted((k for k, v in poly.items() if v), key=lambda ij: (-(ij[0] + ij[1]), -ij[0]))
    return _join([_coef(poly[k], body(*k)) for k in terms])


def _xy_eval(poly, x, y):
    return sum(c * x ** i * y ** j for (i, j), c in poly.items())


def _partials(poly):
    fx, fy = {}, {}
    for (i, j), c in poly.items():
        if i:
            fx[(i - 1, j)] = fx.get((i - 1, j), 0) + c * i
        if j:
            fy[(i, j - 1)] = fy.get((i, j - 1), 0) + c * j
    return {k: v for k, v in fx.items() if v}, {k: v for k, v in fy.items() if v}




def _xy_sub(poly, x, y):
    """`poly` with x and y replaced by numbers, as LaTeX: ``(2)^{2} + 3(2)(-1)``, highest degree first."""
    def factor(v, e):
        return "" if e == 0 else f"({_ftex(v)})" if e == 1 else f"({_ftex(v)})^{{{e}}}"
    terms = sorted((k for k, v in poly.items() if v), key=lambda ij: (-(ij[0] + ij[1]), -ij[0]))
    out = []
    for i, j in terms:
        c = poly[(i, j)]
        body = factor(x, i) + factor(y, j)
        out.append(_ftex(c) + body if abs(c) != 1 else ("-" if c < 0 else "") + body)
    return _join(out)


def _dydx(poly):
    r"""dy/dx = -F_x / F_y for the curve F(x, y) = K: (LaTeX ``\frac{N}{D}``, N dict, D dict).

    The denominator's leading coefficient is made positive, the way the exam prints it.
    """
    fx, fy = _partials(poly)
    top = {k: -v for k, v in fx.items()}
    bottom = dict(fy)
    lead = sorted(bottom, key=lambda ij: (-(ij[0] + ij[1]), -ij[0]))[0]
    if bottom[lead] < 0:
        top = {k: -v for k, v in top.items()}
        bottom = {k: -v for k, v in bottom.items()}
    return rf"\frac{{{_xy_tex(top) if top else '0'}}}{{{_xy_tex(bottom)}}}", top, bottom


def _tangent_check_curve(horizontal, want):
    """A curve A x^2 + B xy + C y^j + D y + E x = K and the asked line, with the answer `want`.

    Horizontal: the line y = k; the numerator of dy/dx is linear in x, so it vanishes at one x only.
    Vertical: the point (a, 0) on the positive x-axis, where the denominator is (or isn't) 0.
    """
    for _ in range(500):
        A, B, C = _nonzero(-3, 3), _nonzero(-3, 3), _nonzero(-3, 3)
        j = random.choice([2, 3])
        if horizontal:
            Dc, k = random.randint(-5, 5), _nonzero(-4, 4)
            if want:
                x0 = _nonzero(-4, 4)
                E = -(2 * A * x0 + B * k)
            else:
                E = random.randint(-6, 6)
            poly = {(2, 0): A, (1, 1): B, (0, j): C, (0, 1): Dc, (1, 0): E}
            if want:
                K = _xy_eval(poly, x0, k)
            else:
                px, py = _nonzero(-3, 3), _nonzero(-3, 3)
                K = _xy_eval(poly, px, py)
                # The line y = k must meet the curve, so the student has to check the candidate point.
                b1, c1 = B * k + E, C * k ** j + Dc * k - K
                if py == k or b1 * b1 - 4 * A * c1 < 0:
                    continue
            if abs(E) > 9 or abs(K) > 99:
                continue
            xs = Fraction(-(B * k + E), 2 * A)
            on_curve = _xy_eval(poly, xs, k) == K
            fy_val = _xy_eval(_partials(poly)[1], xs, k)
            if on_curve != want or (on_curve and fy_val == 0) or xs.denominator > 6:
                continue
            return poly, K, k
        a = random.randint(1, 4)
        E = random.randint(-5, 5)
        Dc = -B * a if want else random.randint(-6, 6)
        poly = {(2, 0): A, (1, 1): B, (0, j): C, (0, 1): Dc, (1, 0): E}
        K = A * a * a + E * a
        if 2 * A * a + E == 0 or (B * a + Dc == 0) != want or abs(Dc) > 9 or abs(K) > 99 or K == 0:
            continue
        return poly, K, a
    poly = {(2, 0): 1, (0, 2): 2, (0, 1): 3}
    return (poly, 5, -1) if horizontal else (poly, 16, 4)


@app.calc_implicit_curve_behavior.ap_variant("ap_tangent_line_check")
def _ap_tangent_line_check():
    """FRQ style: given the curve and dy/dx = N/D, is the line y = k tangent, or is the tangent at (a, 0) vertical?"""
    horizontal = random.random() < 0.5
    want = random.random() < 0.5
    poly, K, c = _tangent_check_curve(horizontal, want)
    dydx, top, bottom = _dydx(poly)
    lead = (f"Consider the curve defined by the equation ${_xy_tex(poly)} = {K}$. It can be shown that "
            rf"$\frac{{dy}}{{dx}} = {dydx}$. ")
    s = Steps()
    if horizontal:
        k = c
        problem = lead + f"Is the horizontal line $y = {k}$ tangent to the curve?"
        a1 = top.get((1, 0), 0)
        a0 = top.get((0, 1), 0) * k + top.get((0, 0), 0)
        xs = Fraction(-a0, a1)
        value = _xy_eval(poly, xs, k)
        d = _xy_eval(bottom, xs, k)
        s.step(r"A horizontal tangent line needs $\frac{dy}{dx} = 0$: the numerator is $0$ and the denominator "
               "is not.")
        s.step(f"Set the numerator equal to $0$ with $y = {k}$.",
               rf"{_poly_tex({1: a1, 0: a0})} = 0 \Rightarrow x = {_ftex(xs)}")
        relation = "=" if value == K else r"\ne"
        s.step(f"Check whether the point $({_ftex(xs)}, {k})$ is on the curve.",
               rf"{_xy_sub(poly, xs, k)} = {_ftex(value)} {relation} {K}")
        if want:
            s.step(f"The point is on the curve, and there the denominator is ${_ftex(d)} \\ne 0$, so "
                   f"$\\frac{{dy}}{{dx}} = 0$: the line $y = {k}$ is tangent to the curve at "
                   f"$({_ftex(xs)}, {k})$.")
        else:
            s.step(f"The point is not on the curve, so the curve has no point with $y = {k}$ where "
                   f"$\\frac{{dy}}{{dx}} = 0$. The line $y = {k}$ is not tangent to the curve.")
    else:
        a = c
        problem = lead + (f"The curve intersects the positive $x$-axis at the point $({a}, 0)$. Is the line tangent "
                          "to the curve at this point vertical?")
        n, d = _xy_eval(top, a, 0), _xy_eval(bottom, a, 0)
        s.step(r"A vertical tangent line needs the denominator of $\frac{dy}{dx}$ to be $0$ while the numerator "
               "is not.")
        s.step(f"Substitute $x = {a}$ and $y = 0$ into the numerator and the denominator.",
               rf"\text{{numerator}} = {n}, \quad \text{{denominator}} = {d}")
        if want:
            s.step(r"The denominator is $0$ and the numerator is not, so $\frac{dy}{dx}$ is undefined there and the "
                   "tangent line is vertical.")
        else:
            s.step(rf"The denominator is not $0$, so $\frac{{dy}}{{dx}} = {_divide(n, d)}$ is defined there and the "
                   "tangent line is not vertical.")
    forms = accept.yes_no(want)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


_STEP_SIZES = [Fraction(1, 10), Fraction(-1, 10), Fraction(1, 5), Fraction(-1, 5), Fraction(-2, 5), Fraction(2, 5),
               Fraction(1, 2), Fraction(-1, 2)]


def _curve_root_near(poly, K, x1, guess, span=0.5, n=40):
    """True if F(x1, y) = K has a root y within `span` of `guess` (a sign change on a grid)."""
    ys = [guess - span + 2 * span * i / n for i in range(n + 1)]
    vals = [_xy_eval(poly, float(x1), y) - K for y in ys]
    return any(v == 0 or v * w < 0 for v, w in zip(vals, vals[1:]))


@app.calc_linear_approximation.ap_variant("ap_implicit_tangent_estimate")
def _ap_implicit_tangent_estimate():
    """FRQ style: a point on an implicit curve near (a, b) has x = a + h; estimate its y with the tangent line."""
    poly, x0, y0, h = {(2, 1): 1, (0, 2): 1, (1, 0): -3}, 1, 1, Fraction(1, 10)
    for _ in range(300):
        picks = random.sample(_MONOMIALS, 3)
        if not any(i and j for i, j in picks) or not any(i for i, _ in picks) or not any(j for _, j in picks):
            continue
        cand = {ij: _nonzero(-3, 3) for ij in picks}
        px, py = _nonzero(-3, 3), _nonzero(-3, 3)
        fx, fy = _partials(cand)
        nx, ny = _xy_eval(fx, px, py), _xy_eval(fy, px, py)
        step = random.choice(_STEP_SIZES)
        if ny == 0 or nx == 0 or not _short_frac(Fraction(-nx, ny), 9, 30):
            continue
        K = _xy_eval(cand, px, py)
        est = py + Fraction(-nx, ny) * step
        if abs(K) <= 99 and _short_frac(est, 90, 999) and _curve_root_near(cand, K, px + step, float(est)):
            poly, x0, y0, h = cand, px, py, step
            break
    K = _xy_eval(poly, x0, y0)
    dydx, top, bottom = _dydx(poly)
    nv, dv = _xy_eval(top, x0, y0), _xy_eval(bottom, x0, y0)
    m = Fraction(nv, dv)
    x1 = x0 + h
    est = y0 + m * h
    forms = app._exact_forms(est)
    problem = (
        f"Consider the curve defined by the equation ${_xy_tex(poly)} = {K}$. It can be shown that "
        rf"$\frac{{dy}}{{dx}} = {dydx}$. There is a point on the curve near $({x0}, {y0})$ with $x$-coordinate "
        f"${num(x1)}$. Use the line tangent to the curve at $({x0}, {y0})$ to approximate the $y$-coordinate of "
        "this point. Give the exact value of the approximation as a decimal, or as a fraction a/b."
    )
    s = Steps()
    s.step(f"The slope of the tangent line is $\\frac{{dy}}{{dx}}$ at $({x0}, {y0})$. Substitute $x = {x0}$ and "
           f"$y = {y0}$.", rf"\left.\frac{{dy}}{{dx}}\right|_{{({x0}, {y0})}} = {_divide(nv, dv)}")
    s.formula("The tangent line at the point", rf"y = {y0} + {paren(_ftex(m))}\left({_shift(x0)}\right)")
    s.step(f"Evaluate it at $x = {num(x1)}$, a change of ${num(h)}$ in $x$.",
           rf"y \approx {y0} + {paren(_ftex(m))}({num(h)}) = {app._dtex(est)}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]
