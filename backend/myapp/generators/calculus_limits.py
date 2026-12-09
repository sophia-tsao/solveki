"""Solveki-local generators for AP Calculus Unit 1: limits and continuity.

One generator per AP topic from 1.4 (limits from tables) through 1.16 (the
Intermediate Value Theorem). Each returns ``(problem, solution, steps,
accepted)``: ``accepted`` lists the other correct ways to type the answer (see
``_accept``). Names are prefixed ``calc_`` like the rest of the calculus topics.
"""
import random
from fractions import Fraction

from . import _accept as accept
from ._format import num
from ._registry import register
from ._steps import Steps, paren
from ._variants import with_variants
from .calculus import _FRACTION_HINT, _at, _coef, _ftex, _join, _poly_eval, _poly_mul, _poly_tex

_DNE_HINT = "If the limit does not exist, type DNE."
_INF_HINT = "Type inf or -inf if the limit is infinite."


# --------------------------------- helpers ---------------------------------

def _table(top_label, top, bottom_label, bottom):
    r"""A two-row LaTeX table (inside ``$...$``) that sits on its own line.

    The problem text is inline, so a table narrower than the card would share
    its line with the words around it: problems put it last, and an invisible 13em rule (about 330px of
    the 540px card) pads it to nearly full width so it always gets a line of
    its own; ``\footnotesize`` keeps the widest tables inside the card.
    """
    top, bottom = [str(v) for v in top], [str(v) for v in bottom]
    cols = "c" * len(top)
    return (rf"\begin{{array}}{{c}} \rule{{13em}}{{0pt}} \\ "
            rf"{{\footnotesize \begin{{array}}{{c|{cols}}} {top_label} & {' & '.join(top)} \\ \hline "
            rf"{bottom_label} & {' & '.join(bottom)} \end{{array}}}} \end{{array}}")


def _nonzero(lo, hi):
    return random.choice([i for i in range(lo, hi + 1) if i != 0])


def _piece(deg=None):
    """A small polynomial piece: linear most often, sometimes quadratic."""
    deg = deg if deg is not None else random.choice([1, 1, 2])
    if deg == 1:
        return {1: _nonzero(-4, 4), 0: random.randint(-6, 6)}
    return {2: _nonzero(-3, 3), 1: random.randint(-4, 4), 0: random.randint(-6, 6)}


def _shift_to(poly, x, target):
    """`poly` with its constant changed so that it equals `target` at `x`."""
    out = dict(poly)
    out[0] = out.get(0, 0) + target - _poly_eval(poly, x)
    return out


def _lin(root):
    """The polynomial ``x - root``."""
    return {1: 1, 0: -root}


def _factor_tex(root):
    """``(x - root)`` in LaTeX (``x`` when the root is 0)."""
    return "x" if root == 0 else f"({_poly_tex(_lin(root))})"


def _lim(c, side="", var="x"):
    """``\\lim_{x \\to c}``, or the one-sided ``c^-`` / ``c^+`` version."""
    to = f"{c}^{{{side}}}" if side else f"{c}"
    return rf"\lim_{{{var} \to {to}}}"


def _cases(rows):
    """A piecewise definition from ``(expression, condition)`` LaTeX rows."""
    return r"\begin{cases} " + r" \\ ".join(f"{e} & {cond}" for e, cond in rows) + r" \end{cases}"


def _piecewise(c, left, right, mode, point=None):
    """``f(x) = {left, x < c; right, x > c}`` with f(c) given by `mode`.

    `mode` is ``"left"`` (``x \\le c`` on the left piece), ``"right"``,
    ``"point"`` (a separate row ``point, x = c``) or ``"none"`` (f(c) undefined).
    Returns ``(latex, f(c) or None)``.
    """
    lt, gt = f"x < {c}", f"x > {c}"
    if mode == "left":
        rows, fc = [(_poly_tex(left), rf"x \le {c}"), (_poly_tex(right), gt)], _poly_eval(left, c)
    elif mode == "right":
        rows, fc = [(_poly_tex(left), lt), (_poly_tex(right), rf"x \ge {c}")], _poly_eval(right, c)
    elif mode == "point":
        rows, fc = [(_poly_tex(left), lt), (str(point), f"x = {c}"), (_poly_tex(right), gt)], point
    else:
        rows, fc = [(_poly_tex(left), lt), (_poly_tex(right), gt)], None
    return "f(x) = " + _cases(rows), fc


def _frac_tex(n, d):
    """``\\frac{n}{d}`` of two LaTeX strings."""
    return rf"\frac{{{n}}}{{{d}}}"


def _sign_word(value):
    return "positive" if value > 0 else "negative"


def _inf_text(sign):
    return "inf" if sign > 0 else "-inf"


def _inf_tex(sign):
    return r"\infty" if sign > 0 else r"-\infty"


def _ascending_tex(poly):
    """A polynomial written lowest power first: ``5 + 3x - 2x^{2}``."""
    pieces = []
    for e, c in sorted(poly.items()):
        if c == 0:
            continue
        body = "" if e == 0 else "x" if e == 1 else f"x^{{{e}}}"
        coef = _ftex(c) if not body else body if c == 1 else f"-{body}" if c == -1 else f"{_ftex(c)}{body}"
        pieces.append(coef)
    return _join(pieces)


# Dropdown answers. Both classify-a-discontinuity question types list all three kinds,
# even though the rational-function one never has a jump.
_KINDS = ("removable", "jump", "infinite")
_REMOVABLE = accept.choice("removable", _KINDS, "removable discontinuity", "hole", "a hole", "point",
                           "point discontinuity", "removable (hole)")
_JUMP = accept.choice("jump", _KINDS, "jump discontinuity", "a jump")
_INFINITE = accept.choice("infinite", _KINDS, "infinite discontinuity", "asymptotic", "asymptotic discontinuity",
                          "vertical asymptote", "a vertical asymptote", "asymptote")
_KIND_FORMS = {"removable": _REMOVABLE, "jump": _JUMP, "infinite": _INFINITE}
_YES = accept.choice("yes", accept.YES_NO, "continuous", "it is continuous", "yes, it is continuous",
                     "yes it is continuous")
_NO = accept.choice("no", accept.YES_NO, "not continuous", "discontinuous", "it is not continuous",
                    "no, it is not continuous", "no it is not continuous")
_NONE_DISCONTINUITY = accept.words("none", "no discontinuities", "continuous everywhere", "nowhere")
_NONE_ASYMPTOTE = accept.words("none", "no horizontal asymptote", "no horizontal asymptotes", "no asymptote",
                               "no asymptotes")


# ------------------------ 1.4 limits from a table ------------------------

_HS = (Fraction(1, 100), Fraction(1, 1000))  # two per side keeps the table inside the card


def _table_sides(a, left_limit, right_limit):
    """Points approaching ``a`` from each side, in approach order (far to near)."""
    k1, k2 = _nonzero(-5, 5), _nonzero(-5, 5)
    left = [(a - h, left_limit - k1 * h) for h in _HS]
    right = [(a + h, right_limit + k2 * h) for h in _HS]
    return left, right


def _table_problem(a, left, right, at_a, asked):
    """The table (left points, the value at a if shown, right points nearest-first) and the question."""
    xs = [num(x) for x, _ in left]
    ys = [num(y) for _, y in left]
    if at_a is not None:
        xs.append(str(a))
        ys.append(at_a)
    xs += [num(x) for x, _ in reversed(right)]
    ys += [num(y) for _, y in reversed(right)]
    table = _table("x", xs, "f(x)", ys)
    return (
        f"The table below shows values of a function $f$ for $x$ near ${a}$. "
        f"Use it to estimate ${asked} f(x)$. {_DNE_HINT} ${table}$"
    )


def _read_side(s, a, side, points, limit):
    word = "left" if side == "-" else "right"
    xs = ", ".join(num(x) for x, _ in points)
    ys = ", ".join(num(y) for _, y in points)
    s.step(
        f"Read the {word} side of the table: as $x \\to {a}^{{{side}}}$ ($x = {xs}$), "
        f"the values of $f(x)$ are ${ys}$, which get closer and closer to ${limit}$.",
        rf"{_lim(a, side)} f(x) = {limit}",
    )


def _at_a_cell(limit):
    """What the table shows at x = a itself: nothing, "undefined", or a different value."""
    choice = random.choice(["omit", "omit", "undefined", "value"])
    if choice == "omit":
        return None, None
    if choice == "undefined":
        return r"\text{undefined}", "undefined"
    value = random.choice([v for v in range(limit - 4, limit + 5) if v != limit])
    return str(value), value


@register
@with_variants
def calc_limit_from_table(min_a=-4, max_a=5, max_limit=9):
    r"""Limit from a Table

    Values of f on both sides of x = a approach the same number L, so the
    two-sided limit is L (whatever f(a) is).

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | x = 1.9, 1.99, 1.999, 2.001, 2.01, 2.1 give f = 4.7, 4.97, 4.997, 5.003, 5.03, 5.3; estimate the limit at 2 | $5$ |
    """
    a = random.randint(min_a, max_a)
    limit = random.randint(-max_limit, max_limit)
    left, right = _table_sides(a, limit, limit)
    cell, shown = _at_a_cell(limit)
    problem = _table_problem(a, left, right, cell, _lim(a))
    forms = accept.limit(limit)
    s = Steps()
    _read_side(s, a, "-", left, limit)
    _read_side(s, a, "+", right, limit)
    note = ""
    if shown == "undefined":
        note = f" It doesn't matter that $f({a})$ is undefined: a limit only depends on values near $x = {a}$."
    elif shown is not None:
        note = f" The value $f({a}) = {shown}$ doesn't matter: a limit only depends on values near $x = {a}$."
    s.step(f"Both one-sided limits equal ${limit}$, so the two-sided limit exists and equals ${limit}$.{note}",
           rf"{_lim(a)} f(x) = {limit}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


def _different_limits(max_limit):
    left_limit = random.randint(-max_limit, max_limit)
    right_limit = random.choice([v for v in range(-max_limit, max_limit + 1) if v != left_limit])
    return left_limit, right_limit


@calc_limit_from_table.variant("dne")
def _table_dne(min_a=-4, max_a=5, max_limit=9):
    """The two sides head to different values, so the two-sided limit does not exist."""
    a = random.randint(min_a, max_a)
    left_limit, right_limit = _different_limits(max_limit)
    left, right = _table_sides(a, left_limit, right_limit)
    cell, _ = _at_a_cell(left_limit)
    problem = _table_problem(a, left, right, cell, _lim(a))
    forms = accept.dne()
    s = Steps()
    _read_side(s, a, "-", left, left_limit)
    _read_side(s, a, "+", right, right_limit)
    s.step(
        f"A two-sided limit exists only when both one-sided limits are equal. Here "
        f"${left_limit} \\ne {right_limit}$, so the limit does not exist.",
    )
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_limit_from_table.variant("one_sided")
def _table_one_sided(min_a=-4, max_a=5, max_limit=9):
    """The sides disagree; ask for one of the one-sided limits."""
    a = random.randint(min_a, max_a)
    left_limit, right_limit = _different_limits(max_limit)
    left, right = _table_sides(a, left_limit, right_limit)
    cell, _ = _at_a_cell(left_limit)
    side = random.choice("-+")
    limit = left_limit if side == "-" else right_limit
    problem = _table_problem(a, left, right, cell, _lim(a, side))
    forms = accept.limit(limit)
    word = "left" if side == "-" else "right"
    s = Steps()
    s.step(f"The limit as $x \\to {a}^{{{side}}}$ uses only the values to the {word} of ${a}$ "
           f"(the $x$-values {'less' if side == '-' else 'greater'} than ${a}$).")
    _read_side(s, a, side, left if side == "-" else right, limit)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ------------------ 1.5 one-sided limits of a piecewise function ------------------

def _piece_limit_step(s, c, side, poly):
    word, rel = ("left", "<") if side == "-" else ("right", ">")
    s.step(
        f"Approaching from the {word}, $x {rel} {c}$, so $f(x) = {_poly_tex(poly)}$. A polynomial "
        f"is continuous, so its limit is found by direct substitution.",
        rf"{_lim(c, side)} f(x) = {_at(poly, c)}",
    )
    return _poly_eval(poly, c)


@register
@with_variants
def calc_piecewise_limit(min_c=-3, max_c=3):
    r"""One-Sided Limits of a Piecewise Function

    A one-sided limit uses only the piece on that side of the break point.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | $f(x) = x^2 + 1$ for $x < 2$, $3x - 4$ for $x \ge 2$; find $\lim_{x \to 2^-} f(x)$ | $5$ |
    """
    c = random.randint(min_c, max_c)
    left, right = _piece(), _piece()
    tex, _ = _piecewise(c, left, right, random.choice(["left", "right", "point"]), random.randint(-9, 9))
    side = random.choice("-+")
    problem = f"Let ${tex}$ Find ${_lim(c, side)} f(x)$."
    s = Steps()
    value = _piece_limit_step(s, c, side, left if side == "-" else right)
    forms = accept.limit(value)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_piecewise_limit.variant("two_sided")
def _piecewise_two_sided(min_c=-3, max_c=3):
    """The two-sided limit: the common value of the sides, or DNE when they differ."""
    c = random.randint(min_c, max_c)
    left, right = _piece(), _piece()
    if random.random() < 0.5:
        right = _shift_to(right, c, _poly_eval(left, c))
    elif _poly_eval(right, c) == _poly_eval(left, c):
        right = _shift_to(right, c, _poly_eval(left, c) + _nonzero(-4, 4))
    tex, fc = _piecewise(c, left, right, random.choice(["left", "right", "point", "none"]), random.randint(-9, 9))
    problem = f"Let ${tex}$ Find ${_lim(c)} f(x)$. {_DNE_HINT}"
    s = Steps()
    lv = _piece_limit_step(s, c, "-", left)
    rv = _piece_limit_step(s, c, "+", right)
    if lv == rv:
        forms = accept.limit(lv)
        note = "" if fc is None or fc == lv else f" (The value $f({c}) = {fc}$ doesn't affect the limit.)"
        s.step(f"Both one-sided limits equal ${lv}$, so the two-sided limit is ${lv}$.{note}")
    else:
        forms = accept.dne()
        s.step(f"The one-sided limits differ (${lv} \\ne {rv}$), so the two-sided limit does not exist.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


def _signed(coef, body):
    """``coef`` times ``body`` as a leading LaTeX term: ``3f(x)``, ``-g(x)``."""
    return body if coef == 1 else f"-{body}" if coef == -1 else f"{coef}{body}"


def _plus(coef, body):
    """A following term: ``+ 2g(x)`` or ``- g(x)``."""
    sign = "+" if coef > 0 else "-"
    mag = abs(coef)
    return f" {sign} {body if mag == 1 else f'{mag}{body}'}"


@calc_piecewise_limit.variant("limit_properties")
def _limit_properties(min_c=-3, max_c=3):
    """Combine two known limits with the sum, constant-multiple, product and quotient rules."""
    c = random.randint(min_c, max_c)
    A, B = random.randint(-6, 6), _nonzero(-6, 6)
    kind = random.choice(["linear", "product", "quotient", "square"])
    given = f"Suppose ${_lim(c)} f(x) = {A}$ and ${_lim(c)} g(x) = {B}$."
    s = Steps()
    if kind == "linear":
        k, m = _nonzero(-5, 5), _nonzero(-5, 5)
        expr = f"\\left[{_signed(k, 'f(x)')}{_plus(m, 'g(x)')}\\right]"
        value = Fraction(k * A + m * B)
        s.step("By the sum and constant-multiple rules, the limit of the combination is the same "
               "combination of the limits.",
               rf"{_lim(c)} {expr} = {k} {_lim(c)} f(x) + {paren(m)} {_lim(c)} g(x)")
        s.step("Substitute the given limits.", rf"{k}({A}) + {paren(m)}({B}) = {_ftex(value)}")
    elif kind == "product":
        m = random.randint(-5, 5)
        tail = "" if m == 0 else f" {'+' if m > 0 else '-'} {abs(m)}"
        expr = f"\\left[f(x)g(x){tail}\\right]"
        value = Fraction(A * B + m)
        s.step("By the product rule for limits, the limit of a product is the product of the limits"
               + (", and a constant's limit is itself." if m else "."),
               rf"{_lim(c)} {expr} = \left({_lim(c)} f(x)\right)\left({_lim(c)} g(x)\right){tail}")
        s.step("Substitute the given limits.", rf"({A})({B}){tail} = {_ftex(value)}")
    elif kind == "quotient":
        k = _nonzero(-5, 5)
        m = random.choice([v for v in range(-5, 6) if v + B != 0])
        tail = "" if m == 0 else f" {'+' if m > 0 else '-'} {abs(m)}"
        expr = _frac_tex(_signed(k, "f(x)"), f"g(x){tail}")
        value = Fraction(k * A, B + m)
        s.step("By the quotient rule for limits, the limit of a quotient is the quotient of the limits, "
               "as long as the denominator's limit isn't $0$.",
               rf"{_lim(c)} {expr} = " + _frac_tex(f"{k} {_lim(c)} f(x)", f"{_lim(c)} g(x){tail}"))
        s.step(f"Substitute the given limits. The denominator's limit is ${B + m} \\ne 0$.",
               _frac_tex(f"{k}({A})", f"{B}{tail}") + f" = {_ftex(value)}")
    else:
        k = _nonzero(-5, 5)
        expr = f"\\left[(f(x))^2{_plus(-k, 'g(x)')}\\right]"
        value = Fraction(A * A - k * B)
        s.step("By the power, sum and constant-multiple rules, take the limit of each part.",
               rf"{_lim(c)} {expr} = \left({_lim(c)} f(x)\right)^2{_plus(-k, f'{_lim(c)} g(x)')}")
        s.step("Substitute the given limits.", rf"({A})^2{_plus(-k, f'({B})')} = {_ftex(value)}")
    problem = f"{given} Find ${_lim(c)} {expr}$. {_FRACTION_HINT}"
    forms = accept.value(value)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ------------------------ 1.7 limit of a complex fraction ------------------------

def _minus_frac(k, b):
    """``- \\frac{k}{b}`` with the sign folded in: ``+ \\frac{k}{3}`` for b = -3, ``- 4`` for k = 4, b = 1."""
    value = f"{k}" if abs(b) == 1 else f"\\frac{{{k}}}{{{abs(b)}}}"
    return f"{'-' if b > 0 else '+'} {value}"


def _pick_k(a, max_k):
    """A numerator for k/x - k/a that doesn't make k/a a whole number in disguise (like 4/4)."""
    return random.choice([1, 1, *(k for k in range(2, max_k + 1) if k % abs(a))])


@register
@with_variants
def calc_limit_complex_fraction(max_a=6, max_k=5):
    r"""Limit of a Complex Fraction

    $\lim_{x \to a} \frac{k/x - k/a}{x - a}$: combine the small fractions, cancel
    $x - a$, then substitute, giving $-k/a^2$.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Evaluate $\lim_{x \to 3} \frac{\frac{1}{x} - \frac{1}{3}}{x - 3}$ | $-1/9$ |
    """
    a = _nonzero(-max_a, max_a)
    k = _pick_k(a, max_k)
    value = Fraction(-k, a * a)
    xa = _poly_tex(_lin(a))
    top = rf"\frac{{{k}}}{{x}} {_minus_frac(k, a)}"
    expr = _frac_tex(top, xa)
    problem = f"Evaluate ${_lim(a)} {expr}$. {_FRACTION_HINT}"
    ax = _coef(a, "x")
    factored = _coef(-k, f"({xa})")
    s = Steps()
    s.step(f"Substituting $x = {a}$ gives $\\frac{{0}}{{0}}$, so simplify first. Combine the fractions "
           f"in the numerator over the common denominator ${ax}$.",
           rf"{top} = \frac{{{k * a} - {_coef(k, 'x')}}}{{{ax}}} = \frac{{{factored}}}{{{ax}}}")
    s.step(f"Dividing by ${xa}$ cancels the common factor ${xa}$ (allowed because $x \\ne {a}$ in the limit).",
           rf"\frac{{{factored}}}{{{ax}({xa})}} = \frac{{-{k}}}{{{ax}}}")
    s.step(f"Now substitute $x = {a}$.", rf"\frac{{-{k}}}{{{a} \cdot {paren(a)}}} = {_ftex(value)}")
    forms = accept.value(value)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_limit_complex_fraction.variant("shifted")
def _complex_fraction_shifted(max_a=6, max_k=5):
    r"""$\lim_{x \to 0} \frac{k/(x+b) - k/b}{x} = -k/b^2$."""
    b = _nonzero(-max_a, max_a)
    k = _pick_k(b, max_k)
    value = Fraction(-k, b * b)
    xb = _poly_tex({1: 1, 0: b})
    top = rf"\frac{{{k}}}{{{xb}}} {_minus_frac(k, b)}"
    problem = f"Evaluate ${_lim(0)} {_frac_tex(top, 'x')}$. {_FRACTION_HINT}"
    bden = _coef(b, f"({xb})")
    kx = _coef(k, "x")
    s = Steps()
    s.step(f"Substituting $x = 0$ gives $\\frac{{0}}{{0}}$, so simplify first. Combine the fractions in "
           f"the numerator over the common denominator ${bden}$.",
           rf"{top} = \frac{{{k}({b}) - {k}({xb})}}{{{bden}}} = \frac{{-{kx}}}{{{bden}}}")
    s.step("Dividing by $x$ cancels the common factor $x$ (allowed because $x \\ne 0$ in the limit).",
           rf"\frac{{-{kx}}}{{{_coef(b, f'x({xb})')}}} = \frac{{-{k}}}{{{bden}}}")
    s.step("Now substitute $x = 0$.", rf"\frac{{-{k}}}{{{b}({b})}} = {_ftex(value)}")
    forms = accept.value(value)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_limit_complex_fraction.variant("difference_of_squares")
def _complex_fraction_squares(max_a=4):
    r"""$\lim_{x \to a} \frac{1/x - 1/a}{x^2 - a^2} = -1/(2a^3)$."""
    a = _nonzero(-max_a, max_a)
    value = Fraction(-1, 2 * a ** 3)
    xa, xpa = _poly_tex(_lin(a)), _poly_tex(_lin(-a))
    top = rf"\frac{{1}}{{x}} {_minus_frac(1, a)}"
    expr = _frac_tex(top, f"x^{{2}} - {a * a}")
    problem = f"Evaluate ${_lim(a)} {expr}$. {_FRACTION_HINT}"
    ax = _coef(a, "x")
    s = Steps()
    s.step(f"Substituting $x = {a}$ gives $\\frac{{0}}{{0}}$. Combine the numerator over the common "
           f"denominator ${ax}$.",
           rf"{top} = \frac{{{a} - x}}{{{ax}}} = \frac{{-({xa})}}{{{ax}}}")
    s.step("Factor the denominator as a difference of squares.", rf"x^{{2}} - {a * a} = ({xa})({xpa})")
    s.step(f"Divide, and cancel the common factor ${xa}$.",
           rf"\frac{{-({xa})}}{{{ax}({xa})({xpa})}} = \frac{{-1}}{{{ax}({xpa})}}")
    s.step(f"Now substitute $x = {a}$.",
           rf"\frac{{-1}}{{{a} \cdot {paren(a)} \cdot ({a} + {paren(a)})}} = {_ftex(value)}")
    forms = accept.value(value)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# --------------------- 1.8 squeeze theorem and special trig limits ---------------------

_SIN_LIMIT = r"\lim_{\theta \to 0} \frac{\sin \theta}{\theta} = 1"


def _q(n, d):
    """The multiplier n/d in LaTeX, unreduced to show where it came from (just n when d is 1)."""
    return str(n) if d == 1 else rf"\frac{{{n}}}{{{d}}}"


def _ax(a):
    return "x" if a == 1 else f"{a}x"


@register
@with_variants
def calc_squeeze_theorem(max_a=9):
    r"""Squeeze Theorem and Special Trig Limits

    The special limit $\sin\theta/\theta \to 1$ (proved with the squeeze
    theorem): $\lim_{x \to 0} \frac{\sin(ax)}{bx} = a/b$, and its flips.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Evaluate $\lim_{x \to 0} \frac{\sin(6x)}{4x}$ | $3/2$ |
    """
    form = random.choice(["sin_over_x", "x_over_sin", "sin_over_sin"])
    a, b = random.sample(range(2, max_a + 1), 2) if form == "sin_over_sin" else (
        random.randint(2, max_a), random.randint(1, max_a))
    s = Steps()
    s.formula("The special trig limit (proved with the squeeze theorem)", _SIN_LIMIT)
    if form == "sin_over_x":
        expr = _frac_tex(rf"\sin({a}x)", _ax(b))
        value = Fraction(a, b)
        s.step(f"Multiply and divide by ${a}$ so the denominator matches the angle ${a}x$.",
               rf"{expr} = {_q(a, b)} \cdot \frac{{\sin({a}x)}}{{{a}x}}")
        s.step(f"As $x \\to 0$, $\\theta = {a}x \\to 0$, so the second factor tends to $1$.",
               rf"\lim_{{x \to 0}} {expr} = {_q(a, b)} \cdot 1 = {_ftex(value)}")
    elif form == "x_over_sin":
        expr = _frac_tex(_ax(b), rf"\sin({a}x)")
        value = Fraction(b, a)
        s.step(f"Flip it into the special form: multiply and divide by ${a}$.",
               rf"{expr} = {_q(b, a)} \cdot \frac{{1}}{{\frac{{\sin({a}x)}}{{{a}x}}}}")
        s.step(f"As $x \\to 0$, $\\frac{{\\sin({a}x)}}{{{a}x}} \\to 1$, so its reciprocal also tends to $1$.",
               rf"\lim_{{x \to 0}} {expr} = {_q(b, a)} \cdot 1 = {_ftex(value)}")
    else:
        expr = _frac_tex(rf"\sin({a}x)", rf"\sin({b}x)")
        value = Fraction(a, b)
        s.step(f"Divide the top by ${a}x$ and the bottom by ${b}x$, making up for it with the factor "
               f"$\\frac{{{a}x}}{{{b}x}}$.",
               rf"{expr} = \frac{{{a}x}}{{{b}x}} \cdot \frac{{\sin({a}x) / ({a}x)}}{{\sin({b}x) / ({b}x)}}")
        s.step("As $x \\to 0$, both special-limit quotients tend to $1$.",
               rf"\lim_{{x \to 0}} {expr} = {_q(a, b)} \cdot \frac{{1}}{{1}} = {_ftex(value)}")
    problem = f"Evaluate $\\lim_{{x \\to 0}} {expr}$. {_FRACTION_HINT}"
    forms = accept.value(value)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_squeeze_theorem.variant("tangent")
def _squeeze_tangent(max_a=9):
    r"""$\lim_{x \to 0} \frac{\tan(ax)}{bx} = a/b$, writing tan as sin/cos."""
    a, b = random.randint(2, max_a), random.randint(1, max_a)
    value = Fraction(a, b)
    expr = _frac_tex(rf"\tan({a}x)", _ax(b))
    s = Steps()
    s.step(r"Write tangent as sine over cosine: $\tan\theta = \frac{\sin\theta}{\cos\theta}$.",
           rf"{expr} = \frac{{\sin({a}x)}}{{{_ax(b)}}} \cdot \frac{{1}}{{\cos({a}x)}}")
    s.formula("The special trig limit", _SIN_LIMIT)
    s.step(f"Multiply and divide by ${a}$ so the first fraction is in that form.",
           rf"{_q(a, b)} \cdot \frac{{\sin({a}x)}}{{{a}x}} \cdot \frac{{1}}{{\cos({a}x)}}")
    s.step(f"As $x \\to 0$: $\\frac{{\\sin({a}x)}}{{{a}x}} \\to 1$ and $\\cos({a}x) \\to \\cos 0 = 1$.",
           rf"\lim_{{x \to 0}} {expr} = {_q(a, b)} \cdot 1 \cdot 1 = {_ftex(value)}")
    problem = f"Evaluate $\\lim_{{x \\to 0}} {expr}$. {_FRACTION_HINT}"
    forms = accept.value(value)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_squeeze_theorem.variant("one_minus_cosine")
def _squeeze_one_minus_cos(max_a=6, max_b=6):
    r"""$\frac{1 - \cos(ax)}{bx} \to 0$, or $\frac{1 - \cos(ax)}{bx^2} \to a^2/(2b)$."""
    a, b = random.randint(2, max_a), random.randint(1, max_b)
    top = rf"1 - \cos({a}x)"
    s = Steps()
    if random.random() < 0.5:
        expr = _frac_tex(top, _ax(b))
        value = Fraction(0)
        s.formula("The special trig limit", r"\lim_{\theta \to 0} \frac{1 - \cos\theta}{\theta} = 0")
        s.step(f"Multiply and divide by ${a}$ so the denominator matches the angle ${a}x$.",
               rf"{expr} = {_q(a, b)} \cdot \frac{{1 - \cos({a}x)}}{{{a}x}}")
        s.step(f"As $x \\to 0$, $\\theta = {a}x \\to 0$, so the second factor tends to $0$.",
               rf"\lim_{{x \to 0}} {expr} = {_q(a, b)} \cdot 0 = 0")
    else:
        bx2 = "x^{2}" if b == 1 else f"{b}x^{{2}}"
        expr = _frac_tex(top, bx2)
        value = Fraction(a * a, 2 * b)
        s.step(f"Multiply the top and bottom by $1 + \\cos({a}x)$ and use $1 - \\cos^2\\theta = \\sin^2\\theta$.",
               rf"{expr} = \frac{{\sin^2({a}x)}}{{{bx2}\left(1 + \cos({a}x)\right)}}")
        s.step(f"Group it around the special limit $\\frac{{\\sin\\theta}}{{\\theta}} \\to 1$ with $\\theta = {a}x$.",
               rf"{_q(a * a, b)} \cdot \left(\frac{{\sin({a}x)}}{{{a}x}}\right)^2 \cdot "
               rf"\frac{{1}}{{1 + \cos({a}x)}}")
        s.step(f"As $x \\to 0$, the squared quotient tends to $1$ and $\\cos({a}x) \\to 1$.",
               rf"\lim_{{x \to 0}} {expr} = {_q(a * a, b)} \cdot 1 \cdot \frac{{1}}{{2}} = {_ftex(value)}")
    problem = f"Evaluate $\\lim_{{x \\to 0}} {expr}$. {_FRACTION_HINT}"
    forms = accept.value(value)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_squeeze_theorem.variant("bounding_functions")
def _squeeze_bounds(min_c=-3, max_c=3, max_limit=9):
    """g <= f <= h near c with g(c) = h(c) = L, so lim f = L."""
    c = random.randint(min_c, max_c)
    limit = random.randint(-max_limit, max_limit)
    m, n = random.randint(1, 2), random.randint(1, 2)
    sq = _poly_mul(_lin(c), _lin(c))
    g = {e: -m * v for e, v in sq.items()}
    g[0] += limit
    h = {e: n * v for e, v in sq.items()}
    h[0] += limit
    problem = (
        f"Suppose $g(x) \\le f(x) \\le h(x)$ for all $x$ near ${c}$, where $g(x) = {_poly_tex(g)}$ and "
        f"$h(x) = {_poly_tex(h)}$. Find ${_lim(c)} f(x)$."
    )
    s = Steps()
    s.step("The squeeze theorem: if $g(x) \\le f(x) \\le h(x)$ near $c$ and $g$ and $h$ have the same "
           "limit $L$ at $c$, then $f$ has that limit too.",
           rf"{_lim(c)} g(x) = {_lim(c)} h(x) = L \implies {_lim(c)} f(x) = L")
    s.step("$g$ and $h$ are polynomials, so find their limits by direct substitution.",
           rf"{_lim(c)} g(x) = {_at(g, c)}, \quad {_lim(c)} h(x) = {_at(h, c)}")
    s.step(f"Both bounds tend to ${limit}$, so $f$ is squeezed to ${limit}$ as well.",
           rf"{_lim(c)} f(x) = {limit}")
    forms = accept.value(limit)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_squeeze_theorem.variant("oscillating")
def _squeeze_oscillating(max_limit=9, max_k=5):
    r"""$\lim_{x \to 0} \left(L + x^n \sin(k/x)\right) = L$ by squeezing with $\pm x^n$."""
    limit = random.randint(-max_limit, max_limit)
    k = random.randint(1, max_k)
    trig = random.choice([r"\sin", r"\cos"])
    power = random.choice([2, 2, 4])
    xn = f"x^{{{power}}}"
    osc = rf"{trig}\left(\frac{{{k}}}{{x}}\right)"
    body = f"{xn} {osc}"
    expr = body if limit == 0 else rf"\left({limit} + {body}\right)" if limit > 0 else rf"\left({body} - {-limit}\right)"
    shift = "" if limit == 0 else f" + {limit}" if limit > 0 else f" - {-limit}"
    problem = f"Evaluate $\\lim_{{x \\to 0}} {expr}$."
    s = Steps()
    s.step(f"${osc}$ has no limit at $0$ (it oscillates), but it is always between $-1$ and $1$.",
           rf"-1 \le {osc} \le 1")
    s.step(f"Multiply by ${xn} \\ge 0$ (the inequalities keep their direction)"
           + ("." if not limit else f" and add ${limit}$." if limit > 0 else f" and subtract ${-limit}$."),
           rf"-{xn}{shift} \le {body}{shift} \le {xn}{shift}")
    s.step(f"Both bounds tend to ${limit}$ as $x \\to 0$, so by the squeeze theorem the middle does too.",
           rf"\lim_{{x \to 0}} {expr} = {limit}")
    forms = accept.value(limit)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ---------------------------- 1.10 classify a discontinuity ----------------------------

@register
@with_variants
def calc_classify_discontinuity(max_root=5):
    r"""Classify a Discontinuity

    A rational function: a factor that cancels leaves a hole (removable); a
    zero of the denominator that doesn't cancel is a vertical asymptote (infinite).

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | What type of discontinuity does $\frac{x^2 - x - 6}{x^2 - 5x + 6}$ have at $x = 3$? | removable |
    """
    r, sroot, t = random.sample(range(-max_root, max_root + 1), 3)
    shared = _lin(r)
    top_other = _lin(sroot) if random.random() < 0.7 else {0: _nonzero(-5, 5)}
    num_p, den_p = _poly_mul(shared, top_other), _poly_mul(shared, _lin(t))
    linear_top = 1 in top_other
    num_fac = _factor_tex(r) + _factor_tex(sroot) if linear_top else _coef(top_other[0], _factor_tex(r))
    den_fac = _factor_tex(r) + _factor_tex(t)
    if random.random() < 0.3:
        tex = _frac_tex(num_fac, den_fac)
    else:
        tex = _frac_tex(_poly_tex(num_p), _poly_tex(den_p))
    at = random.choice([r, t])
    problem = f"What type of discontinuity does $f(x) = {tex}$ have at $x = {at}$?"
    reduced = _frac_tex(_poly_tex(top_other), _poly_tex(_lin(t)))
    s = Steps()
    s.step("Factor the numerator and denominator.", rf"f(x) = {_frac_tex(num_fac, den_fac)}")
    if at == r:
        kind = "removable"
        lim_val = Fraction(_poly_eval(top_other, r), r - t)
        s.step(f"The factor ${_poly_tex(_lin(r))}$ is in both, so it cancels for $x \\ne {r}$.",
               rf"f(x) = {reduced}, \quad x \ne {r}")
        s.step(f"The simplified function has a finite limit at $x = {r}$, but $f({r})$ is undefined, so the "
               f"graph has a hole there: a removable discontinuity.",
               rf"{_lim(r)} {reduced} = {_frac_tex(_poly_eval(top_other, r), r - t)} = {_ftex(lim_val)}")
    else:
        kind = "infinite"
        s.step(f"The factor ${_poly_tex(_lin(t))}$ doesn't cancel. At $x = {t}$ it makes the denominator $0$ "
               f"while the numerator is not $0$.",
               rf"\text{{numerator at }} x = {t}: \ {_ftex(_poly_eval(num_p, t))} \ne 0")
        s.step(f"A nonzero number over something approaching $0$ grows without bound, so $x = {t}$ is a "
               f"vertical asymptote: an infinite discontinuity.")
    forms = _KIND_FORMS[kind]
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_classify_discontinuity.variant("piecewise")
def _classify_piecewise(min_c=-3, max_c=3):
    """A piecewise function with a jump, a hole, or an asymptote at its break point."""
    c = random.randint(min_c, max_c)
    kind = random.choice(["jump", "removable", "infinite"])
    left, right = _piece(), _piece()
    s = Steps()
    if kind == "infinite":
        k = _nonzero(-6, 6)
        pole = _frac_tex(k, _poly_tex(_lin(c)))
        on_left = random.random() < 0.5
        rows = [(pole, f"x < {c}"), (_poly_tex(right), rf"x \ge {c}")] if on_left else \
            [(_poly_tex(left), rf"x \le {c}"), (pole, f"x > {c}")]
        side = "-" if on_left else "+"
        sign = (1 if k > 0 else -1) * (-1 if on_left else 1)
        word = "left" if on_left else "right"
        s.step(f"From the {word}, $f(x) = {pole}$. As $x \\to {c}^{{{side}}}$, the denominator "
               f"${_poly_tex(_lin(c))}$ approaches $0$ while the numerator stays ${k}$.",
               rf"{_lim(c, side)} f(x) = {_inf_tex(sign)}")
        s.step("A one-sided limit that is infinite means a vertical asymptote: an infinite discontinuity.")
    else:
        lv = _poly_eval(left, c)
        if kind == "jump":
            if _poly_eval(right, c) == lv:
                right = _shift_to(right, c, lv + _nonzero(-4, 4))
            mode = random.choice(["left", "right"])
            tex, _ = _piecewise(c, left, right, mode)
        else:
            right = _shift_to(right, c, lv)
            mode = random.choice(["point", "none"])
            point = random.choice([v for v in range(lv - 5, lv + 6) if v != lv])
            tex, _ = _piecewise(c, left, right, mode, point)
        rows = None
        rv = _poly_eval(right, c)
        s.step("Find the one-sided limits by substituting into each piece.",
               rf"{_lim(c, '-')} f(x) = {_at(left, c)}, \quad {_lim(c, '+')} f(x) = {_at(right, c)}")
        if kind == "jump":
            s.step(f"The one-sided limits are finite but different (${lv} \\ne {rv}$), so the graph jumps: "
                   f"a jump discontinuity.")
        else:
            why = f"$f({c})$ is undefined" if mode == "none" else f"$f({c}) = {point} \\ne {lv}$"
            s.step(f"The two-sided limit exists and equals ${lv}$, but {why}. Redefining one point would fix it: "
                   f"a removable discontinuity.")
    if rows is not None:
        tex = "f(x) = " + _cases(rows)
    problem = f"Let ${tex}$ What type of discontinuity does $f$ have at $x = {c}$?"
    forms = _KIND_FORMS[kind]
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ------------------------ 1.11-1.12 continuity at a point / on an interval ------------------------

@register
@with_variants
def calc_continuity(min_c=-3, max_c=3):
    r"""Continuity at a Point and on an Interval

    Check the three conditions: $f(c)$ is defined, $\lim_{x \to c} f(x)$
    exists, and the two are equal.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Is $f(x) = x + 1$ for $x < 2$, $5 - x$ for $x \ge 2$ continuous at $x = 2$? | yes |
    """
    c = random.randint(min_c, max_c)
    left, right = _piece(), _piece()
    lv = _poly_eval(left, c)
    case = random.choice(["yes", "yes", "jump", "removable"])
    if case == "jump":
        if _poly_eval(right, c) == lv:
            right = _shift_to(right, c, lv + _nonzero(-4, 4))
        tex, fc = _piecewise(c, left, right, random.choice(["left", "right", "point"]), random.randint(-9, 9))
    else:
        right = _shift_to(right, c, lv)
        if case == "yes":
            mode = random.choice(["left", "right", "point"])
            tex, fc = _piecewise(c, left, right, mode, lv)
        else:
            tex, fc = _piecewise(c, left, right, "point", random.choice([v for v in range(lv - 5, lv + 6) if v != lv]))
    rv = _poly_eval(right, c)
    problem = f"Let ${tex}$ Is $f$ continuous at $x = {c}$?"
    s = Steps()
    s.step(f"$f$ is continuous at $x = {c}$ when all three hold: $f({c})$ is defined, the limit exists, and they are equal.",
           rf"{_lim(c)} f(x) = f({c})")
    s.step(f"Condition 1: from the definition, $f({c}) = {fc}$.")
    s.step("Condition 2: find the one-sided limits by substituting into each piece.",
           rf"{_lim(c, '-')} f(x) = {_at(left, c)}, \quad {_lim(c, '+')} f(x) = {_at(right, c)}")
    if case == "jump":
        forms = _NO
        s.step(f"The one-sided limits differ (${lv} \\ne {rv}$), so the limit does not exist and $f$ is not continuous.")
    elif case == "removable":
        forms = _NO
        s.step(f"Condition 3: the limit is ${lv}$ but $f({c}) = {fc}$. They aren't equal, so $f$ is not continuous.")
    else:
        forms = _YES
        s.step(f"Condition 3: the limit is ${lv}$, which equals $f({c})$. All three conditions hold, so $f$ is continuous.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


def _rational_with_roots(roots, max_root=5):
    """A rational function whose denominator's real zeros are exactly `roots` (possibly none).

    Returns ``(numerator, denominator)`` polys. The numerator sometimes shares a factor.
    """
    if roots:
        den = {0: 1}
        for r in roots:
            den = _poly_mul(den, _lin(r))
        lead = random.choice([1, 1, 1, 2])
        den = {e: lead * v for e, v in den.items()}
    else:
        den = {2: 1, 0: random.randint(1, 9)}
    if roots and random.random() < 0.35:
        num_p = _poly_mul(_lin(random.choice(roots)), {0: _nonzero(-5, 5)})
    else:
        num_p = random.choice([{0: _nonzero(-9, 9)}, {1: _nonzero(-4, 4), 0: random.randint(-6, 6)}])
        # Keep it nonzero at the roots, so every root is an asymptote unless chosen otherwise.
        while 1 in num_p and any(_poly_eval(num_p, r) == 0 for r in roots):
            num_p[0] += 1
    return num_p, den


@calc_continuity.variant("list_discontinuities")
def _continuity_list(max_root=5):
    """Every x where a rational function is discontinuous: every zero of its denominator."""
    count = random.choice([0, 1, 2, 2, 2, 3])
    roots = sorted(random.sample(range(-max_root, max_root + 1), count))
    if count == 3:
        roots = sorted(random.sample(range(-3, 4), 3))
    num_p, den = _rational_with_roots(roots)
    problem = (
        f"List every value of $x$ at which $f(x) = {_frac_tex(_poly_tex(num_p), _poly_tex(den))}$ is "
        f"discontinuous, separated by commas. Type none if $f$ is continuous everywhere."
    )
    s = Steps()
    s.step("A rational function is continuous at every $x$ in its domain, so it is discontinuous exactly "
           "where its denominator is $0$.")
    if not roots:
        forms = _NONE_DISCONTINUITY
        s.step(f"Here $x^{{2}} + {den[0]} \\ge {den[0]} > 0$ for every $x$, so the denominator is never $0$ and "
               f"$f$ is continuous everywhere.")
    else:
        forms = accept.values(roots, var="x")
        lead = den[len(roots)]
        factored = ("" if lead == 1 else str(lead)) + "".join(_factor_tex(r) for r in roots)
        s.step("Factor the denominator and set it equal to $0$.",
               rf"{factored} = 0 \implies x = " + ", ".join(str(r) for r in roots))
        shared = [r for r in roots if _poly_eval(num_p, r) == 0]
        if shared:
            s.step(f"At $x = {shared[0]}$ the factor cancels, leaving a hole, but $f$ is still undefined there, "
                   f"so it is still a discontinuity.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_continuity.variant("interval")
def _continuity_interval(max_root=5):
    """The largest open interval containing x = k on which a rational function is continuous."""
    while True:
        r, t = sorted(random.sample(range(-max_root, max_root + 1), 2))
        if t - r >= 2:
            break
    num_p, den = _rational_with_roots([r, t])
    region = random.choice(["left", "middle", "right"])
    if region == "left":
        k, lo, hi = r - random.randint(1, 3), None, r
    elif region == "middle":
        k, lo, hi = random.randint(r + 1, t - 1), r, t
    else:
        k, lo, hi = t + random.randint(1, 3), t, None
    problem = (
        f"What is the largest open interval containing $x = {k}$ on which "
        f"$f(x) = {_frac_tex(_poly_tex(num_p), _poly_tex(den))}$ is continuous? "
        f"Type it in interval notation, using inf for infinity, such as (1, inf)."
    )
    forms = accept.interval(lo, hi)
    lead = den[2]
    factored = ("" if lead == 1 else str(lead)) + _factor_tex(r) + _factor_tex(t)
    s = Steps()
    s.step("A rational function is continuous everywhere except where its denominator is $0$. Factor the "
           "denominator to find those points.",
           rf"{factored} = 0 \implies x = {r}, \ x = {t}")
    s.step(f"These split the number line into $(-\\infty, {r})$, $({r}, {t})$ and $({t}, \\infty)$, and $f$ is "
           f"continuous on each piece.")
    s.step(f"$x = {k}$ lies in the piece from ${'-\\infty' if lo is None else lo}$ to "
           f"${'\\infty' if hi is None else hi}$.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ------------------------ 1.13 removing discontinuities ------------------------

@register
@with_variants
def calc_remove_discontinuity(min_c=-3, max_c=3):
    r"""Make a Function Continuous

    Find the constant $k$ that makes the two pieces meet at the break point.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | $f(x) = kx + 1$ for $x < 2$, $x^2 - 1$ for $x \ge 2$; find $k$ so $f$ is continuous | $1$ |
    """
    c = random.choice([v for v in range(min_c, max_c + 1) if v != 0])
    known = _piece()
    shape = random.choice(["kx", "kx2", "plus_k"])
    m = random.randint(-6, 6) if shape != "plus_k" else _nonzero(-4, 4)
    tail = "" if m == 0 else f" {'+' if m > 0 else '-'} {abs(m)}"
    if shape == "kx":
        k_tex, k_at, coef, const = f"kx{tail}", f"k({c}){tail}", c, m
    elif shape == "kx2":
        k_tex, k_at, coef, const = f"kx^{{2}}{tail}", f"k({c})^{{2}}{tail}", c * c, m
    else:
        k_tex, k_at, coef, const = f"{_poly_tex({1: m})} + k", f"{m}({c}) + k", 1, m * c
    target = _poly_eval(known, c)
    k = Fraction(target - const, coef)
    if random.random() < 0.5:
        rows = [(k_tex, f"x < {c}"), (_poly_tex(known), rf"x \ge {c}")]
    else:
        rows = [(_poly_tex(known), f"x < {c}"), (k_tex, rf"x \ge {c}")]
    problem = (
        f"Let $f(x) = {_cases(rows)}$ For what value of the constant $k$ is $f$ continuous at $x = {c}$? "
        f"{_FRACTION_HINT}"
    )
    s = Steps()
    s.step(f"Both pieces are polynomials, so $f$ is continuous at $x = {c}$ exactly when the pieces meet there: "
           f"their values at $x = {c}$ must be equal.")
    s.step(f"Evaluate the piece without $k$ at $x = {c}$.", _at(known, c))
    s.step(f"Set the piece with $k$, evaluated at $x = {c}$, equal to ${target}$.", rf"{k_at} = {target}")
    if coef == 1:
        solve = rf"k = {target} - {paren(const)} = {_ftex(k)}"
    else:
        solve = rf"{_coef(coef, 'k')} = {target - const} \implies k = {_ftex(k)}"
    s.step("Solve for $k$.", solve)
    forms = accept.value(k, var="k")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_remove_discontinuity.variant("define_value")
def _remove_define_value(max_root=5):
    """The value f(c) must take to remove the hole of (x - c)(px + q)/((x - c)(mx + n))."""
    c = _nonzero(-max_root, max_root)
    top = {1: _nonzero(-3, 3), 0: random.randint(-6, 6)}
    if random.random() < 0.4:
        top = {1: 1, 0: c}  # (x^2 - c^2)/(x - c)
    if random.random() < 0.5:
        bot = {0: 1}
    else:
        while True:
            bot = {1: _nonzero(-3, 3), 0: random.randint(-6, 6)}
            if _poly_eval(bot, c) != 0:
                break
    num_p, den = _poly_mul(_lin(c), top), _poly_mul(_lin(c), bot)
    value = Fraction(_poly_eval(top, c), _poly_eval(bot, c))
    problem = (
        f"The function $f(x) = {_frac_tex(_poly_tex(num_p), _poly_tex(den))}$ is undefined at $x = {c}$. "
        f"What value should $f({c})$ be defined to be so that $f$ is continuous at $x = {c}$? {_FRACTION_HINT}"
    )
    xc = _factor_tex(c)
    bot_tex = "" if bot == {0: 1} else f"({_poly_tex(bot)})"
    reduced = _poly_tex(top) if not bot_tex else _frac_tex(_poly_tex(top), _poly_tex(bot))
    s = Steps()
    s.step(f"For $f$ to be continuous at $x = {c}$, $f({c})$ must equal ${_lim(c)} f(x)$.")
    s.step(f"Factor, then cancel the common factor ${xc}$ (allowed for $x \\ne {c}$).",
           rf"\frac{{{xc}({_poly_tex(top)})}}{{{xc}{bot_tex}}} = {reduced}")
    sub = _at(top, c) if not bot_tex else _frac_tex(_at(top, c), _at(bot, c))
    s.step(f"Substitute $x = {c}$ into the simplified expression.",
           rf"{_lim(c)} f(x) = {sub}" + ("" if not bot_tex else f" = {_ftex(value)}"))
    forms = accept.value(value, var=f"f({c})")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_remove_discontinuity.variant("two_constants")
def _remove_two_constants():
    """A three-piece function with ax + b in the middle; continuity at both breaks fixes a and b."""
    c1 = random.randint(-3, 1)
    c2 = c1 + random.randint(1, 3)
    a, b = _nonzero(-5, 5), random.randint(-6, 6)
    mid = lambda x: a * x + b  # noqa: E731
    p1 = _shift_to(_piece(), c1, mid(c1))
    p3 = _shift_to(_piece(), c2, mid(c2))
    rows = [(_poly_tex(p1), f"x < {c1}"), ("ax + b", rf"{c1} \le x \le {c2}"), (_poly_tex(p3), f"x > {c2}")]
    problem = (
        f"Let $f(x) = {_cases(rows)}$ Find the constants $a$ and $b$ that make $f$ continuous everywhere. "
        f"Type your answer as an ordered pair (a, b)."
    )
    v1, v2 = mid(c1), mid(c2)

    def condition(c, v):
        return rf"b = {v}" if c == 0 else rf"{_coef(c, 'a')} + b = {v}"
    s = Steps()
    s.step(f"Each piece is a polynomial, so $f$ is continuous everywhere if the pieces meet at $x = {c1}$ and $x = {c2}$.")
    s.step(f"At $x = {c1}$ the left piece equals ${_at(p1, c1)}$, so the middle piece $a({c1}) + b$ must too.",
           condition(c1, v1))
    s.step(f"At $x = {c2}$ the right piece equals ${_at(p3, c2)}$.", condition(c2, v2))
    s.step("Subtract the first equation from the second to eliminate $b$.",
           rf"{_coef(c2 - c1, 'a')} = {v2} - {paren(v1)} \implies a = {a}")
    if c1 != 0:
        s.step("Substitute back into the first equation to find $b$.", rf"b = {v1} - ({c1})({a}) = {b}")
    forms = accept.pair(a, b, names=("a", "b"))
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ------------------------ 1.14 infinite limits and vertical asymptotes ------------------------

def _pole_function(c):
    """``(numerator, other, squared)``: f = numerator / ((x - c)^(1 or 2) * other), numerator(c) != 0."""
    while True:
        top = random.choice([{0: _nonzero(-9, 9)}, {1: _nonzero(-4, 4), 0: random.randint(-6, 6)}])
        if _poly_eval(top, c) != 0:
            return top


def _pole_tex(top, c, power, other_root, expanded):
    den = _lin(c) if power == 1 else _poly_mul(_lin(c), _lin(c))
    if other_root is not None:
        den = _poly_mul(den, _lin(other_root))
    if expanded:
        return _frac_tex(_poly_tex(top), _poly_tex(den))
    return _frac_tex(_poly_tex(top), _pole_factored(c, power, other_root))


def _pole_factored(c, power, other_root):
    """The denominator ``(x - c)^power (x - other_root)`` in factored LaTeX."""
    if power == 2:
        return f"{_factor_tex(c)}^{{2}}"
    if other_root is None:
        return _poly_tex(_lin(c))
    return _factor_tex(c) + _factor_tex(other_root)


def _side_sign(top, c, power, other_root, side):
    """The sign of f just to one side of c, and the reasoning pieces."""
    n = _poly_eval(top, c)
    o = 1 if other_root is None else c - other_root
    near = 1 if power == 2 else (-1 if side == "-" else 1)
    return (1 if n > 0 else -1) * (1 if o > 0 else -1) * near, n, o, near


def _sign_step(s, top, c, power, other_root, side):
    sign, n, o, near = _side_sign(top, c, power, other_root, side)
    word = "left" if side == "-" else "right"
    xc = _poly_tex(_lin(c))
    if power == 2:
        near_text = f"$({xc})^2$ is a small positive number (a square)"
    else:
        near_text = f"${xc}$ is a small {'negative' if near < 0 else 'positive'} number"
    other_text = "" if other_root is None else (
        f", ${_poly_tex(_lin(other_root))} \\to {o}$ ({_sign_word(o)})")
    s.step(f"From the {word}: the numerator $\\to {n}$ ({_sign_word(n)}){other_text}, and {near_text}. "
           f"A {_sign_word(n * o)} number over a small {_sign_word(near)} one gives a large "
           f"{_sign_word(sign)} value.",
           rf"{_lim(c, side)} f(x) = {_inf_tex(sign)}")
    return sign


@register
@with_variants
def calc_infinite_limit(min_c=-4, max_c=4):
    r"""Infinite Limits and Vertical Asymptotes

    A one-sided limit at a zero of the denominator where the numerator isn't
    zero is infinite; its sign comes from the signs of the factors.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Evaluate $\lim_{x \to 2^-} \frac{x + 1}{x - 2}$ | -inf |
    """
    c = random.randint(min_c, max_c)
    top = _pole_function(c)
    other = random.choice([None, None, random.choice([v for v in range(-5, 6) if v != c])])
    power = random.choice([1, 1, 1, 2]) if other is None else 1
    expanded = other is not None and random.random() < 0.5
    tex = _pole_tex(top, c, power, other, expanded)
    side = random.choice("-+")
    problem = f"Evaluate ${_lim(c, side)} {tex}$. Type inf or -inf."
    s = Steps()
    if expanded:
        s.step("Factor the denominator.", rf"{tex} = {_frac_tex(_poly_tex(top), _pole_factored(c, power, other))}")
    s.step(f"Substituting $x = {c}$ makes the denominator $0$ but the numerator ${_poly_eval(top, c)} \\ne 0$, "
           f"so the limit is infinite. The signs decide whether it is $\\infty$ or $-\\infty$.")
    sign = _sign_step(s, top, c, power, other, side)
    forms = accept.limit(_inf_text(sign))
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_infinite_limit.variant("two_sided")
def _infinite_two_sided(min_c=-4, max_c=4):
    """A two-sided limit at a pole: inf/-inf when the sides agree (squared factor), else DNE."""
    c = random.randint(min_c, max_c)
    top = _pole_function(c)
    power = random.choice([1, 2])
    expanded = power == 2 and random.random() < 0.5
    tex = _pole_tex(top, c, power, None, expanded)
    problem = (
        f"Evaluate ${_lim(c)} {tex}$. If both one-sided limits are inf (or both are -inf), type inf "
        f"(or -inf). If the one-sided limits differ, type DNE."
    )
    s = Steps()
    s.step(f"Substituting $x = {c}$ makes the denominator $0$ but the numerator ${_poly_eval(top, c)} \\ne 0$, "
           f"so each one-sided limit is infinite. Check both sides.")
    if expanded:
        s.step("Factor the denominator: it is a perfect square.",
               rf"{tex} = {_frac_tex(_poly_tex(top), _pole_factored(c, power, None))}")
    left = _sign_step(s, top, c, power, None, "-")
    right = _sign_step(s, top, c, power, None, "+")
    if left == right:
        forms = accept.limit(_inf_text(left))
        s.step(f"Both sides go to ${_inf_tex(left)}$, so the limit is ${_inf_tex(left)}$.")
    else:
        forms = accept.dne()
        s.step("One side goes to $\\infty$ and the other to $-\\infty$, so the limit does not exist.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_infinite_limit.variant("vertical_asymptotes")
def _infinite_vertical_asymptotes(max_root=5):
    """The vertical asymptotes of a rational function: zeros of the denominator that don't cancel."""
    r, t = random.sample(range(-max_root, max_root + 1), 2)
    hole = random.random() < 0.4
    if hole:
        num_p = _poly_mul(_lin(r), random.choice([{0: _nonzero(-5, 5)}, _lin(random.choice(
            [v for v in range(-6, 7) if v not in (r, t)]))]))
    else:
        while True:
            num_p = random.choice([{0: _nonzero(-9, 9)}, {1: _nonzero(-4, 4), 0: random.randint(-6, 6)}])
            if _poly_eval(num_p, r) and _poly_eval(num_p, t):
                break
    den = _poly_mul(_lin(r), _lin(t))
    asymptotes = sorted([t] if hole else [r, t])
    problem = (
        f"Find every vertical asymptote of the graph of $f(x) = {_frac_tex(_poly_tex(num_p), _poly_tex(den))}$. "
        f"Type the $x$-values separated by commas."
    )
    s = Steps()
    s.step("Factor the denominator. Vertical asymptotes can only occur where it is $0$.",
           rf"{_poly_tex(den)} = {_factor_tex(min(r, t))}{_factor_tex(max(r, t))} = 0 \implies x = {min(r, t)}, \ x = {max(r, t)}")
    if hole:
        s.step(f"The numerator is also $0$ at $x = {r}$: the factor ${_poly_tex(_lin(r))}$ cancels, leaving a hole, "
               f"not an asymptote.")
        s.step(f"At $x = {t}$ the numerator is ${_poly_eval(num_p, t)} \\ne 0$, so $f$ grows without bound: "
               f"a vertical asymptote.")
    else:
        s.step(f"The numerator is not $0$ at either value (it is ${_poly_eval(num_p, min(r, t))}$ at $x = {min(r, t)}$ "
               f"and ${_poly_eval(num_p, max(r, t))}$ at $x = {max(r, t)}$), so nothing cancels and both are vertical asymptotes.")
    forms = accept.values(asymptotes, var="x")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ------------------------ 1.15 limits at infinity ------------------------

def _rational_at_infinity(n, m):
    def poly(deg):
        p = {e: random.randint(-6, 6) for e in range(deg)}
        p[deg] = _nonzero(-6, 6)
        return p
    return poly(n), poly(m)


def _poly_display(p):
    return _ascending_tex(p) if random.random() < 0.4 else _poly_tex(p)


def _lead_tex(coef, deg):
    return _poly_tex({deg: coef})


@register
@with_variants
def calc_limit_at_infinity(max_degree=3):
    r"""Limits at Infinity and Horizontal Asymptotes

    Compare degrees: only the leading terms matter as $x \to \pm\infty$.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Evaluate $\lim_{x \to \infty} \frac{4x^2 - 1}{2x^2 + 3x}$ | $2$ |
    """
    n, m = random.randint(1, max_degree), random.randint(1, max_degree)
    top, bot = _rational_at_infinity(n, m)
    direction = random.choice([1, 1, -1])
    to = r"\infty" if direction > 0 else r"-\infty"
    tex = _frac_tex(_poly_display(top), _poly_display(bot))
    problem = f"Evaluate $\\lim_{{x \\to {to}}} {tex}$. {_FRACTION_HINT} {_INF_HINT}"
    an, bm = top[n], bot[m]
    lead = _frac_tex(_lead_tex(an, n), _lead_tex(bm, m))
    s = Steps()
    s.step(f"As $x \\to {to}$, each polynomial is dominated by its highest-power term. The numerator has degree "
           f"${n}$ and the denominator degree ${m}$.",
           rf"\lim_{{x \to {to}}} {tex} = \lim_{{x \to {to}}} {lead}")
    if n == m:
        value = Fraction(an, bm)
        forms = accept.limit(value)
        s.step("The degrees are equal, so the powers cancel and the limit is the ratio of the leading coefficients.",
               rf"{_frac_tex(an, bm)} = {_ftex(value)}")
    elif n < m:
        forms = accept.limit(0)
        simplified = _frac_tex(an, _lead_tex(bm, m - n))
        s.step("The denominator has the higher degree, so the fraction shrinks to $0$.",
               rf"\lim_{{x \to {to}}} {simplified} = 0")
    else:
        sign = (1 if an * bm > 0 else -1) * (direction ** (n - m))
        simplified = _poly_tex({n - m: Fraction(an, bm)})
        forms = accept.limit(_inf_text(sign))
        s.step(f"The numerator has the higher degree, so the quotient grows without bound. Simplify and check the "
               f"sign as $x \\to {to}$.",
               rf"\lim_{{x \to {to}}} {simplified} = {_inf_tex(sign)}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


def _sqrt_quotient():
    a = random.randint(1, 4)
    b, c = random.randint(-6, 6), random.randint(1, 9)
    d, e = _nonzero(-5, 5), random.randint(-6, 6)
    inside = _poly_tex({2: a * a, 1: b, 0: c})
    bottom = _poly_tex({1: d, 0: e})
    return a, b, c, d, e, rf"\frac{{\sqrt{{{inside}}}}}{{{bottom}}}"


@calc_limit_at_infinity.variant("square_root")
def _infinity_square_root():
    r"""$\sqrt{a^2x^2 + bx + c}/(dx + e) \to \pm a/d$: $\sqrt{x^2} = |x|$ flips the sign at $-\infty$."""
    a, b, c, d, e, tex = _sqrt_quotient()
    direction = random.choice([1, -1])
    to = r"\infty" if direction > 0 else r"-\infty"
    value = Fraction(direction * a, d)
    problem = f"Evaluate $\\lim_{{x \\to {to}}} {tex}$. {_FRACTION_HINT}"
    inside = _join([str(a * a), *_over(b, "x"), *_over(c, "x^{2}")])
    bottom = _join([str(d), *_over(e, "x")])
    s = Steps()
    if direction > 0:
        s.step("Divide the top and bottom by $x$. For $x > 0$, $x = \\sqrt{x^2}$, so move it inside the root.",
               _frac_tex(rf"\sqrt{{{inside}}}", bottom))
    else:
        s.step("Divide the top and bottom by $x$. For $x < 0$, $x = -\\sqrt{x^2}$, so moving $x$ inside the root "
               "brings out a minus sign.",
               _frac_tex(rf"-\sqrt{{{inside}}}", bottom))
    s.step("Every term with $x$ in a denominator tends to $0$.",
           rf"\frac{{{'-' if direction < 0 else ''}\sqrt{{{a * a}}}}}{{{d}}} = {_ftex(value)}")
    forms = accept.value(value)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


def _exp_term(coef, power):
    """``coef e^{power}`` as LaTeX with a unit coefficient dropped."""
    return _poly_tex({1: coef}).replace("x", f"e^{{{power}}}")


def _over(coef, body):
    """``[\frac{coef}{body}]`` as a signed term for `_join`, or ``[]`` when coef is 0."""
    if coef == 0:
        return []
    return [("-" if coef < 0 else "") + _frac_tex(abs(coef), body)]


@calc_limit_at_infinity.variant("exponential")
def _infinity_exponential():
    """Quotients of exponentials: e^(-x) -> 0 as x -> inf, e^x -> 0 as x -> -inf."""
    p, q, r, w = _nonzero(-6, 6), _nonzero(-6, 6), _nonzero(-6, 6), _nonzero(-6, 6)
    form = random.choice(["neg_exp", "exp_minus_inf", "exp_plus_inf"])
    s = Steps()
    if form == "neg_exp":
        tex = _frac_tex(_join([str(p), _exp_term(q, "-x")]), _join([str(r), _exp_term(w, "-x")]))
        to, value = r"\infty", Fraction(p, r)
        s.step("As $x \\to \\infty$, $e^{-x} = \\frac{1}{e^x} \\to 0$.")
        s.step("So each exponential term vanishes, leaving the constants.", rf"\frac{{{p} + 0}}{{{r} + 0}} = {_ftex(value)}")
    elif form == "exp_minus_inf":
        tex = _frac_tex(_join([_exp_term(p, "x"), str(q)]), _join([_exp_term(r, "x"), str(w)]))
        to, value = r"-\infty", Fraction(q, w)
        s.step("As $x \\to -\\infty$, $e^{x} \\to 0$.")
        s.step("So each exponential term vanishes, leaving the constants.", rf"\frac{{0 + {paren(q)}}}{{0 + {paren(w)}}} = {_ftex(value)}")
    else:
        tex = _frac_tex(_join([_exp_term(p, "x"), str(q)]), _join([_exp_term(r, "x"), str(w)]))
        to, value = r"\infty", Fraction(p, r)
        s.step("As $x \\to \\infty$, $e^{x}$ grows without bound. Divide the top and bottom by $e^{x}$.",
               _frac_tex(_join([str(p), _exp_term(q, "-x")]), _join([str(r), _exp_term(w, "-x")])))
        s.step("Now $e^{-x} \\to 0$, leaving the leading coefficients.", rf"\frac{{{p}}}{{{r}}} = {_ftex(value)}")
    problem = f"Evaluate $\\lim_{{x \\to {to}}} {tex}$. {_FRACTION_HINT}"
    forms = accept.value(value)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_limit_at_infinity.variant("horizontal_asymptotes")
def _infinity_horizontal_asymptotes(max_degree=3):
    """Every horizontal asymptote: one for a rational function, two (y = +-a/d) for a root quotient, or none."""
    kind = random.choice(["rational", "rational", "root", "none"])
    s = Steps()
    s.step("Horizontal asymptotes come from the limits as $x \\to \\infty$ and as $x \\to -\\infty$.")
    if kind == "root":
        a, b, c, d, e, tex = _sqrt_quotient()
        L = Fraction(a, d)
        s.step("Divide the top and bottom by $x$. For $x > 0$, $x = \\sqrt{x^2}$, but for $x < 0$, $x = -\\sqrt{x^2}$, "
               "so the two directions differ in sign.",
               rf"\lim_{{x \to \infty}} f(x) = \frac{{\sqrt{{{a * a}}}}}{{{d}}} = {_ftex(L)}, \quad "
               rf"\lim_{{x \to -\infty}} f(x) = \frac{{-\sqrt{{{a * a}}}}}{{{d}}} = {_ftex(-L)}")
        forms = accept.values([L, -L], var="y")
        s.step(f"So the graph has two horizontal asymptotes, $y = {_ftex(L)}$ and $y = {_ftex(-L)}$.")
    else:
        if kind == "none":
            m = random.randint(1, max_degree - 1)
            n = random.randint(m + 1, max_degree)
        else:
            m = random.randint(1, max_degree)
            n = random.randint(1, m)
        top, bot = _rational_at_infinity(n, m)
        tex = _frac_tex(_poly_display(top), _poly_display(bot))
        if kind == "none":
            forms = _NONE_ASYMPTOTE
            s.step(f"The numerator's degree (${n}$) is greater than the denominator's (${m}$), so $f$ grows without "
                   f"bound in both directions: there is no horizontal asymptote.")
        elif n == m:
            L = Fraction(top[n], bot[m])
            forms = accept.values([L], var="y")
            s.step("The degrees are equal, so in both directions the limit is the ratio of the leading coefficients.",
                   rf"\lim_{{x \to \pm\infty}} f(x) = {_frac_tex(top[n], bot[m])} = {_ftex(L)}")
        else:
            forms = accept.values([0], var="y")
            s.step("The denominator has the higher degree, so $f$ tends to $0$ in both directions.",
                   rf"\lim_{{x \to \pm\infty}} f(x) = 0")
    problem = (
        f"Find every horizontal asymptote of the graph of $f(x) = {tex}$. Type the $y$-values separated by commas "
        f"(for $y = 2$, type 2), or type none if there is no horizontal asymptote. Write each value as a "
        f"fraction in the form a/b, or an integer."
    )
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ------------------------ 1.16 intermediate value theorem ------------------------

_IVT = (r"If $f$ is continuous on $[a, b]$ and $k$ is between $f(a)$ and $f(b)$, the Intermediate Value Theorem "
        r"guarantees $f(c) = k$ for at least one $c$ in $[a, b]$.")


@register
@with_variants
def calc_ivt():
    r"""Intermediate Value Theorem

    A table of a continuous function: each sign change of $f - k$ between
    consecutive table values guarantees one solution of $f(x) = k$.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | x = 0..4, f = 3, -1, 2, 5, 0; minimum number of solutions of f(x) = 1 | $3$ |
    """
    start = random.randint(-3, 2)
    step = random.choice([1, 1, 2])
    size = 5  # a sixth column overflows the 540 px card
    xs = [start + step * i for i in range(size)]
    k = random.randint(-3, 3)
    while True:
        ys = [random.choice([v for v in range(-8, 9) if v != k]) for _ in xs]
        crossings = [i for i in range(size - 1) if (ys[i] - k) * (ys[i + 1] - k) < 0]
        if crossings:
            break
    count = len(crossings)
    problem = (
        f"The function $f$ is continuous on $[{xs[0]}, {xs[-1]}]$, with selected values shown in the "
        f"table below. What is the minimum number of solutions of $f(x) = {k}$ on "
        f"$[{xs[0]}, {xs[-1]}]$? ${_table('x', xs, 'f(x)', ys)}$"
    )
    listed = ", ".join(f"$[{xs[i]}, {xs[i + 1]}]$" for i in crossings)
    s = Steps()
    s.step(_IVT)
    s.step(f"Look for consecutive table values on opposite sides of ${k}$: one above and one below. That happens on "
           f"{listed}.",
           r", \quad ".join(f"f({xs[i]}) = {ys[i]}, \\ f({xs[i + 1]}) = {ys[i + 1]}" for i in crossings))
    s.step(f"Each of these {count} interval{'s' if count > 1 else ''} contains at least one solution, and they "
           f"don't overlap (except at table points, where $f \\ne {k}$), so there are at least {count}.")
    forms = accept.value(count)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_ivt.variant("guaranteed_values")
def _ivt_guaranteed_values():
    """Every k with f(c) = k guaranteed on [a, b]: k between f(a) and f(b), inclusive."""
    a = random.randint(-4, 3)
    b = a + random.randint(1, 5)
    fa, fb = random.sample(range(-9, 10), 2)
    lo, hi = min(fa, fb), max(fa, fb)
    problem = (
        f"The function $f$ is continuous on $[{a}, {b}]$, with $f({a}) = {fa}$ and $f({b}) = {fb}$. For which values "
        f"of $k$ does the Intermediate Value Theorem guarantee that $f(c) = k$ for at least one $c$ in $[{a}, {b}]$? "
        f"Type your answer as an inequality in $k$, such as -1 <= k <= 6."
    )
    forms = accept.interval(lo, hi, lo_closed=True, hi_closed=True, var="k")
    s = Steps()
    s.step(_IVT)
    s.step(f"Here $f({a}) = {fa}$ and $f({b}) = {fb}$, so every $k$ from ${lo}$ to ${hi}$ is guaranteed. "
           f"The endpoints count: $c = {a}$ or $c = {b}$ gives them.",
           rf"{lo} \le k \le {hi}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


def _cubic():
    return {3: random.choice([-2, -1, 1, 1, 2]), 2: random.randint(-4, 4), 1: random.randint(-5, 5),
            0: random.randint(-5, 5)}


@calc_ivt.variant("locate_zero")
def _ivt_locate_zero():
    """Which of four unit intervals the IVT guarantees contains a zero of a cubic."""
    while True:
        f = _cubic()
        start = random.randint(-3, 0)
        points = list(range(start, start + 5))
        vals = [_poly_eval(f, x) for x in points]
        if 0 in vals:
            continue
        changes = [i for i in range(4) if vals[i] * vals[i + 1] < 0]
        if len(changes) == 1 and max(abs(v) for v in vals) <= 60:
            break
    i = changes[0]
    lo, hi = points[i], points[i + 1]
    intervals = ", ".join(f"$[{points[j]}, {points[j + 1]}]$" for j in range(4))
    problem = (
        f"Let $f(x) = {_poly_tex(f)}$. On which one of the intervals {intervals} does the Intermediate Value "
        f"Theorem guarantee a zero of $f$? Type the interval, such as (0, 1)."
    )
    forms = accept.interval(lo, hi, either_ends=True)
    forms = accept.words(*forms, f"{lo}, {hi}", f"{lo} and {hi}", f"between {lo} and {hi}")
    s = Steps()
    s.step("$f$ is a polynomial, so it is continuous everywhere. By the IVT, an interval whose endpoint values have "
           "opposite signs must contain a zero.")
    s.step("Evaluate $f$ at each endpoint.", r", \quad ".join(f"f({x}) = {v}" for x, v in zip(points, vals)))
    s.step(f"Only on $[{lo}, {hi}]$ do the signs change (${vals[i]}$ and ${vals[i + 1]}$), so $0$ lies between "
           f"$f({lo})$ and $f({hi})$ and a zero is guaranteed there.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]
