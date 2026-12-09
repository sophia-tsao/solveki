"""Every correct way to type an answer, for generators whose answers have several.

The grader (`myapp.answers.answer_matches`) already ignores whitespace and case
and compares numbers by value, so "x=0.5" matches "x = 1/2". What it can't know
is that "(2, inf)", "x > 2" and "(2, infinity)" are the same answer, or that a
list may come in any order. A generator states those equivalent forms itself,
as an optional fourth return value::

    forms = accept.interval(Fraction(2), None)
    return problem, forms[0], s.done(), forms[1:]

`_make_problem_for_topic` adds them to the card's ``alternatives``, which both
the deck (`views.deck.check_answer`) and the diagnostic's in-browser grader
accept. Each helper returns a list whose first item is the canonical solution
(typeable, bracket-free, as the problem's format sentence asks for) followed by
the other accepted spellings, without duplicates.

Numbers passed in may be ints, Fractions or already-formatted strings; they're
rendered with `frac_from` (exact) unless already a string, so a generator that
rounds formats its numbers with `_format.num` first.
"""
import itertools
from fractions import Fraction

from ._format import frac_from

# Ways to type infinity. The grader lowercases, so "INF" and "Infinity" match too.
INFINITY = ("inf", "infinity", "oo", "∞")
DNE = ("DNE", "does not exist", "doesn't exist", "doesnt exist", "no limit", "undefined")

# Caps keep a card's stored alternatives small.
_MAX_FORMS = 150


def _text(value):
    if isinstance(value, str):
        return value
    return frac_from(Fraction(value))


def _unique(forms):
    seen, out = set(), []
    for form in forms:
        key = "".join(form.split()).lower()
        if key not in seen:
            seen.add(key)
            out.append(form)
        if len(out) >= _MAX_FORMS:
            break
    return out


class Choices(list):
    """The accepted forms of a dropdown answer; `options` is what the dropdown lists.

    Slicing keeps `options`, so the usual ``forms[1:]`` fourth return value
    still tells `_make_problem_for_topic` to serve the card as a dropdown.
    """

    options = ()

    def __getitem__(self, index):
        item = super().__getitem__(index)
        if isinstance(index, slice):
            item = Choices(item)
            item.options = self.options
        return item


def choice(correct, options, *synonyms):
    """A worded answer picked from a dropdown rather than typed.

    Every answer that is always one of a few words (yes/no, removable/jump/
    infinite, converges/diverges, ...) is a dropdown: `options` lists them in
    a sensible fixed order, and `correct` must be one of them. `synonyms` are
    still accepted when typed (the diagnostic grades the same way), so::

        forms = accept.choice("removable", ["removable", "jump", "infinite"], "hole")
        return problem, forms[0], s.done(), forms[1:]
    """
    options = list(options)
    if correct not in options:
        raise ValueError(f"{correct!r} is not one of the options {options!r}")
    forms = Choices(_unique([correct, *synonyms]))
    forms.options = options
    return forms


YES_NO = ("yes", "no")


def yes_no(answer):
    """A yes/no dropdown; `answer` is a bool."""
    return choice("yes" if answer else "no", YES_NO)


def words(canonical, *synonyms):
    """A worded answer and its synonyms: ``words("removable", "hole", "point")``."""
    return _unique([canonical, *synonyms])


def value(v, var=None):
    """One number, optionally also typed as ``x = 3``."""
    text = _text(v)
    forms = [text]
    if var:
        forms.append(f"{var} = {text}")
    return _unique(forms)


def values(vs, var=None):
    """Several numbers, in any order, optionally prefixed ``x = ``.

    Canonical is ascending, comma-separated: ``-2, 3``. Also accepted:
    any order, ``x = -2, 3``, ``x = -2, x = 3`` and ``x = -2 or x = 3``.
    """
    items = [_text(v) for v in sorted(vs, key=lambda v: Fraction(_text(v)))]
    if len(items) == 1:
        return value(items[0], var)
    forms = []
    for order in itertools.permutations(items):
        forms.append(", ".join(order))
        if var:
            forms.append(f"{var} = " + ", ".join(order))
            forms.append(", ".join(f"{var} = {v}" for v in order))
            forms.append(" or ".join(f"{var} = {v}" for v in order))
            forms.append(" and ".join(f"{var} = {v}" for v in order))
        forms.append(" and ".join(order))
    return _unique(forms)


def infinite(sign=1):
    """An infinite limit: ``inf`` (or ``-inf``) and its other spellings."""
    if sign > 0:
        return _unique([*INFINITY, *(f"+{w}" for w in INFINITY), "positive infinity"])
    return _unique([*(f"-{w}" for w in INFINITY), "negative infinity"])


def dne():
    """A limit that does not exist (sides disagree)."""
    return _unique(list(DNE))


def limit(v):
    """A limit's value: a number, ``"inf"``/``"-inf"``, or ``"DNE"``."""
    if v == "inf":
        return infinite(1)
    if v == "-inf":
        return infinite(-1)
    if v == "DNE":
        return dne()
    return value(v)


def _bound(text, lower):
    """Each way to type one end of an interval in interval notation."""
    if text is None:
        return [f"-{w}" for w in INFINITY] if lower else [*INFINITY, *(f"+{w}" for w in INFINITY)]
    return [text]


def _interval_notation(lo, hi, lo_closed, hi_closed):
    """Interval-notation spellings of one interval: ``(2, inf)``, ``[1, 3)``."""
    left = "[" if lo_closed and lo is not None else "("
    right = "]" if hi_closed and hi is not None else ")"
    return [f"{left}{a}, {b}{right}" for a in _bound(lo, True) for b in _bound(hi, False)]


def _inequalities(lo, hi, lo_closed, hi_closed, var):
    """Inequality spellings of one interval: ``x > 2``, ``1 <= x < 3``."""
    lt_lo = "<=" if lo_closed else "<"
    lt_hi = "<=" if hi_closed else "<"
    gt_lo = ">=" if lo_closed else ">"
    gt_hi = ">=" if hi_closed else ">"
    if lo is None and hi is None:
        return ["all real numbers", f"-inf < {var} < inf"]
    if lo is None:
        return [f"{var} {lt_hi} {hi}", f"{hi} {gt_hi} {var}"]
    if hi is None:
        return [f"{var} {gt_lo} {lo}", f"{lo} {lt_lo} {var}"]
    return [f"{lo} {lt_lo} {var} {lt_hi} {hi}", f"{hi} {gt_hi} {var} {gt_lo} {lo}"]


def interval(lo, hi, lo_closed=False, hi_closed=False, var="x", either_ends=False):
    """One interval, in interval notation or as an inequality.

    `lo`/`hi` are numbers, or None for -inf/inf. The canonical form is
    interval notation when both ends are open (``(2, inf)``), otherwise an
    inequality (``1 <= x < 3``), since the answer box's solution can't hold
    ``[``. `either_ends` also accepts each finite end open or closed, for
    increasing/decreasing intervals, where both are correct.
    """
    lo_t = None if lo is None else _text(lo)
    hi_t = None if hi is None else _text(hi)
    ends = [(lo_closed, hi_closed)]
    if either_ends:
        ends = list(itertools.product([False, True], repeat=2))
    notation, inequality = [], []
    for lc, hc in ends:
        notation += _interval_notation(lo_t, hi_t, lc, hc)
        inequality += _inequalities(lo_t, hi_t, lc, hc, var)
    bracket_free = not ((lo_closed and lo_t is not None) or (hi_closed and hi_t is not None))
    first = notation[0] if bracket_free else inequality[0]
    return _unique([first, *notation, *inequality])


def union(pieces, var="x", either_ends=False):
    """A union of disjoint intervals, each piece ``(lo, hi)`` (open ends).

    Canonical ``(-inf, -1) U (2, inf)``; also with ``u``/``∪``/``or``, in either
    order, and as inequalities joined by ``or`` (``x < -1 or x > 2``).
    """
    if len(pieces) == 1:
        return interval(*pieces[0], var=var, either_ends=either_ends)
    texts = [(None if lo is None else _text(lo), None if hi is None else _text(hi)) for lo, hi in pieces]

    def notation(lo, hi, lc, hc, word):
        left = "[" if lc and lo is not None else "("
        right = "]" if hc and hi is not None else ")"
        a = f"-{word}" if lo is None else lo
        b = word if hi is None else hi
        return f"{left}{a}, {b}{right}"

    # Only a finite end can be closed; vary each piece's finite ends.
    def end_choices(lo, hi):
        if not either_ends:
            return [(False, False)]
        return [(lc, hc) for lc in ([False, True] if lo is not None else [False])
                for hc in ([False, True] if hi is not None else [False])]

    forms = [" U ".join(notation(lo, hi, False, False, "inf") for lo, hi in texts)]
    # Most likely spellings first, so the cap only ever drops exotic ones.
    for order_index, order in enumerate((texts, texts[::-1])):
        for ends in itertools.product(*(end_choices(lo, hi) for lo, hi in order)):
            pieces_ends = list(zip(order, ends))
            forms.append(" or ".join(_inequalities(lo, hi, lc, hc, var)[0] for (lo, hi), (lc, hc) in pieces_ends))
            words = INFINITY if order_index == 0 else INFINITY[:1]
            for word in words:
                for join in (" U ", " ∪ ", " or "):
                    forms.append(join.join(notation(lo, hi, lc, hc, word) for (lo, hi), (lc, hc) in pieces_ends))
    return _unique(forms)


def _coef_forms(m, var="x"):
    """Each way to type the term ``m·x`` (m a nonzero Fraction), sign included."""
    m = Fraction(m)
    sign = "-" if m < 0 else ""
    a = abs(m)
    if a == 1:
        return [f"{sign}{var}", f"{sign}1{var}"]
    if a.denominator == 1:
        return [f"{sign}{a.numerator}{var}", f"{sign}{a.numerator}*{var}"]
    p, q = a.numerator, a.denominator
    forms = [f"{sign}{p}/{q}{var}", f"{sign}({p}/{q}){var}", f"{sign}{p}{var}/{q}",
             f"{sign}{p}/{q}*{var}", f"{sign}({p}/{q})*{var}", f"{sign}{p}*{var}/{q}"]
    if p == 1:
        forms.append(f"{sign}{var}/{q}")
    return forms


def linear(m, b, lhs="y", var="x"):
    """The line ``y = mx + b`` (m, b exact), in slope-intercept form.

    Accepts the terms in either order and the slope as ``1/2x``, ``(1/2)x``,
    ``x/2`` or ``1/2*x``. A horizontal line is just ``y = b``.
    """
    m, b = Fraction(m), Fraction(b)
    if m == 0:
        return _unique([f"{lhs} = {frac_from(b)}"])
    forms = []
    for term in _coef_forms(m, var):
        if b == 0:
            forms += [f"{lhs} = {term}", f"{lhs} = {term} + 0"]
            continue
        bt = frac_from(abs(b))
        forms.append(f"{lhs} = {term} {'+' if b > 0 else '-'} {bt}")
        lead = frac_from(b)
        trail = term if term.startswith("-") else f"+ {term}"
        forms.append(f"{lhs} = {lead} {trail}")
    return _unique(forms)


def exact(*values):
    """An irrational answer typed exactly: any expression equal to `values`.

    For a card whose answer is rounded but whose exact value has a radical or
    pi (``sqrt(2)/2``, ``(sqrt(3)/2, 1/2)``): the grader then accepts any
    arithmetic expression for it, "1/sqrt(2)", "sqrt(2)/2", "√2/2", optionally
    after the question ("sin(pi/4)=sqrt(2)/2"); see `myapp.answers`. Pass the
    value(s) as floats, one per coordinate. Returns ``[]`` when every value
    is rational, since those are already typed exactly as fractions.
    """
    values = [float(v) for v in values]
    if all(abs(float(Fraction(v).limit_denominator(1000)) - v) < 1e-12 for v in values):
        return []
    body = ", ".join(repr(v + 0.0) for v in values)
    return [f"exact:({body})" if len(values) > 1 else f"exact:{body}"]


def pair(a, b, names=None):
    """An ordered pair ``(a, b)``; with `names` also ``a = 1, b = 2`` (either order)."""
    at, bt = _text(a), _text(b)
    forms = [f"({at}, {bt})"]
    if names:
        n1, n2 = names
        forms += [f"{n1} = {at}, {n2} = {bt}", f"{n2} = {bt}, {n1} = {at}",
                  f"{n1} = {at} and {n2} = {bt}", f"{at}, {bt}"]
    return _unique(forms)
