"""Whether a typed answer is the same as a card's solution.

Students type answers by hand, so an answer counts if it's *equivalent* to the
solution, not only character-for-character equal:

- Whitespace and letter case don't matter: "(1,2)" is "(1, 2)", "YES" is "yes".
- Numbers compare by value: "0.5" is "1/2", "42.0" is "42", and "(1/2, -3)" is
  "(0.5, -3)".
- A fraction also matches the rounded decimal it rounds to: "1/3" is "0.333"
  (rounded the platform's way, see `generators._format.num`).
- A typed fraction must be in lowest terms: "6/8" is never "3/4", and "4/1"
  isn't "4".
- A unit after a lone number is optional: "216" is "216 m^2" (but "pi" is
  not a unit, so "81" isn't "81pi").

Everything that isn't a number must match as text, so "2^8" isn't "256" and
list order matters.

One exception, for answers whose exact value is irrational: a card can list an
``exact:`` alternative (see `generators._accept.exact`) holding the value(s)
to full precision, ``"exact:0.7071067811865476"`` or ``"exact:(0.866..., 0.5)"``.
Then any simplified expression with that value counts, written however the
student likes: "sqrt(2)/2", "(sqrt2)/2", "1/sqrt(2)", "√2/2", and with the
question in front, "sin(pi/4)=sqrt(2)/2". Simplified as a fraction must be in
lowest terms: "2sqrt3/6", "3/sqrt3" and "sqrt(8)/4" don't count. So does each value rounded or
truncated to the thousandth, as the solution itself is. Only cards that list
one get this: elsewhere "sqrt(50)" mustn't pass for "find sqrt(50) to the
nearest thousandth". Pure functions; `frontend/src/answerMatch.js` mirrors this
for the in-browser diagnostic, and both are tested against the same cases in
`frontend/src/answerCases.json`.
"""
import math
import re
from fractions import Fraction
from math import gcd

from .generators._format import num

# A solution that is one number followed by a unit ("216 m^2", "4.5 cm"). "pi"
# is a factor, not a unit: "81pi" must not accept a bare "81".
_WITH_UNIT_RE = re.compile(r"^(-?(?:\d+(?:\.\d*)?|\.\d+)(?:/\d+)?)\s*(?!pi(?:\^\d)?$)[a-zA-Z]+(?:\^\d)?$")

# A number as typed: an integer or decimal (".5" and "2." included), optionally
# over an integer denominator. Signs stay in the surrounding text, so "-1/2" and
# "-0.5" both read as "-" followed by one number.
_NUMBER_RE = re.compile(r"(?:\d+(?:\.\d*)?|\.\d+)(?:/\d+)?")


def _normalize(text):
    """`text` without whitespace or `$`, lowercased, with a Unicode minus as '-'."""
    return re.sub(r"\s+", "", str(text)).replace("$", "").replace("−", "-").lower()


def _value(token):
    """The exact value of a number token, or None for a zero denominator."""
    numerator, _, denominator = token.partition("/")
    if denominator and int(denominator) == 0:
        return None
    value = Fraction(numerator)
    return value / int(denominator) if denominator else value


def _is_reduced(token):
    """False for a typed fraction that isn't in lowest terms ("6/8", "4/1", "1.5/3")."""
    numerator, slash, denominator = token.partition("/")
    if not slash:
        return True
    if "." in numerator:
        return False
    p, q = int(numerator), int(denominator)
    return q > 1 and gcd(p, q) == 1


def _numbers_match(typed, expected):
    """True if the typed number token is the same number as the expected one."""
    if not _is_reduced(typed):
        return False
    value = _value(typed)
    if value is None:
        return False
    if value == _value(expected):
        return True
    # A fraction for an answer that was rounded: right if it rounds to it.
    return "/" in typed and "/" not in expected and num(value) == expected


EXACT = "exact:"

# How close an evaluated expression must be to the exact value: far tighter
# than any rounding, far looser than float error.
_EXACT_TOLERANCE = 1e-9

# Typed text with a radical or pi in it, which `_evaluate` grades by value.
_IRRATIONAL_RE = re.compile(r"sqrt|√|pi|π")

# Tokens of an arithmetic expression as `_normalize` leaves it.
_EXPR_TOKEN_RE = re.compile(r"\d+(?:\.\d*)?|\.\d+|sqrt|√|pi|π|[-+*/^()]")


class _Parser:
    """Recursive-descent parser for ``+ - * / ^``, ``sqrt``/``√``, ``pi``/``π``
    and parentheses, with implicit multiplication ("2sqrt3", "3pi"). Nothing
    else (no names, no functions but sqrt), so it can't run anything.

    Builds a tree of tuples: ``("num", "2")``, ``("pi",)``, ``("sqrt", x)``,
    ``("neg", x)``, and ``(op, a, b)`` for op in add/sub/mul/div/pow.
    Parentheses only group, so "(sqrt3)/2" is the same tree as "sqrt3/2".
    """

    def __init__(self, text):
        self.tokens = _EXPR_TOKEN_RE.findall(text)
        if "".join(self.tokens) != text:
            raise ValueError(text)
        self.i = 0

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self, expected=None):
        token = self.peek()
        if token is None or (expected is not None and token != expected):
            raise ValueError(expected)
        self.i += 1
        return token

    def tree(self):
        result = self.sum()
        if self.peek() is not None:
            raise ValueError(self.peek())
        return result

    def sum(self):
        node = self.product()
        while self.peek() in ("+", "-"):
            op = "add" if self.take() == "+" else "sub"
            node = (op, node, self.product())
        return node

    def product(self):
        node = self.unary()
        while True:
            token = self.peek()
            if token in ("*", "/"):
                self.take()
                node = ("mul" if token == "*" else "div", node, self.unary())
            elif token is not None and token not in ("+", "-", ")", "^"):
                node = ("mul", node, self.power())  # implicit: "2sqrt3", "3pi"
            else:
                return node

    def unary(self):
        if self.peek() in ("+", "-"):
            return self.unary() if self.take() == "+" else ("neg", self.unary())
        return self.power()

    def power(self):
        base = self.atom()
        if self.peek() == "^":
            self.take()
            return ("pow", base, self.unary())
        return base

    def atom(self):
        token = self.take()
        if token == "(":
            inner = self.sum()
            self.take(")")
            return inner
        if token in ("pi", "π"):
            return ("pi",)
        if token in ("sqrt", "√"):
            return ("sqrt", self.power())
        if token[0].isdigit() or token[0] == ".":
            return ("num", token)
        raise ValueError(token)


def _tree_value(node):
    """The float value of a parsed expression (raises on sqrt of a negative, /0)."""
    kind = node[0]
    if kind == "num":
        return float(node[1])
    if kind == "pi":
        return math.pi
    if kind == "sqrt":
        radicand = _tree_value(node[1])
        if radicand < 0:
            raise ValueError("sqrt of a negative")
        return math.sqrt(radicand)
    if kind == "neg":
        return -_tree_value(node[1])
    a, b = _tree_value(node[1]), _tree_value(node[2])
    if kind == "add":
        return a + b
    if kind == "sub":
        return a - b
    if kind == "mul":
        return a * b
    if kind == "div":
        return a / b
    return a ** b


def _parse(text):
    """``(tree, value)`` of arithmetic expression `text`, or None if it isn't one."""
    try:
        tree = _Parser(text).tree()
        result = _tree_value(tree)
    except (ValueError, ZeroDivisionError, OverflowError, TypeError):
        return None
    if not (isinstance(result, float) and math.isfinite(result)):
        return None
    return tree, result


def _evaluate(text):
    """The value of arithmetic expression `text`, or None if it isn't one."""
    parsed = _parse(text)
    return parsed[1] if parsed else None


def _unsigned(node):
    while node[0] == "neg":
        node = node[1]
    return node


def _square_free(n):
    return n > 1 and all(n % (k * k) for k in range(2, math.isqrt(n) + 1))


def _monomial(node):
    """``(coefficient, radicand, pi)`` for an integer times at most one simplified
    radical (and pi): "2sqrt3" -> (2, 3, 0), "sqrt2" -> (1, 2, 0), "5" -> (5, 1, 0).
    None for anything else: a decimal, sqrt(8), two radicals, "2*3"."""
    factors, stack = [], [_unsigned(node)]
    while stack:
        part = stack.pop()
        if part[0] == "mul":
            stack += [_unsigned(part[1]), _unsigned(part[2])]
        else:
            factors.append(part)
    coefficient = radicand = None
    pis = 0
    for part in factors:
        if part[0] == "num":
            if coefficient is not None or not part[1].isdigit():
                return None
            coefficient = int(part[1])
        elif part[0] == "sqrt":
            inside = part[1]
            if radicand is not None or inside[0] != "num" or not inside[1].isdigit():
                return None
            radicand = int(inside[1])
            if not _square_free(radicand):
                return None
        elif part[0] == "pi" and not pis:
            pis = 1
        else:
            return None
    if coefficient == 0:
        return None
    return (1 if coefficient is None else coefficient, radicand or 1, pis)


def _terms(node):
    """The monomials of a sum ("sqrt6 + sqrt2"), or None if one isn't, or two are
    like terms that should have been combined ("sqrt2 + sqrt2", "1 + 2")."""
    parts, stack = [], [_unsigned(node)]
    while stack:
        part = stack.pop()
        if part[0] in ("add", "sub"):
            stack += [_unsigned(part[1]), _unsigned(part[2])]
        else:
            parts.append(_monomial(part))
    if None in parts or len({(r, p) for _, r, p in parts}) != len(parts):
        return None
    return parts


def _simplified(tree):
    """True if an exact answer is in simplest form, as a typed fraction must be in
    lowest terms: square-free radicals, nothing left to cancel ("2sqrt3/6",
    "3/sqrt3"), like terms combined. A radical may stay in the denominator
    ("1/sqrt2") as long as it doesn't cancel. No decimals or powers."""
    tree = _unsigned(tree)
    if tree[0] != "div":
        return _terms(tree) is not None
    top, bottom = _terms(tree[1]), _monomial(tree[2])
    if top is None or bottom is None:
        return False
    coefficient, radicand, pis = bottom
    if (coefficient, radicand, pis) == (1, 1, 0):
        return False  # "sqrt3/1"
    if math.gcd(coefficient, *(c for c, _, _ in top)) != 1:
        return False
    if radicand != 1:
        # A radical below: the top must be a whole number it doesn't cancel with.
        if len(top) != 1 or top[0][1:] != (1, 0) or math.gcd(top[0][0], radicand) != 1:
            return False
    return not (pis and any(p for _, _, p in top))


def _split_top(text):
    """`text` split at commas outside parentheses."""
    parts, depth, start = [], 0, 0
    for i, c in enumerate(text):
        depth += (c == "(") - (c == ")")
        if c == "," and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    return parts + [text[start:]]


def _exact_part_matches(typed, value):
    """True if one typed value is `value`: as an expression, or rounded the usual way."""
    from .generators._format import frac_from, track_rounding, truncations
    # An expression only where it has a radical or pi; plain numbers keep the
    # usual rules (lowest terms, rounded or truncated), so "2/4" still isn't 1/2.
    if _IRRATIONAL_RE.search(typed):
        parsed = _parse(typed)
        if parsed is None or not _simplified(parsed[0]):
            return False
        return abs(parsed[1] - value) <= _EXACT_TOLERANCE * max(1.0, abs(value))
    with track_rounding() as record:
        rounded = num(value)
    cut = truncations(record)
    accepted = [rounded] + [rounded.replace(r, t) for r, t in cut.items()]
    exact = Fraction(value).limit_denominator(1000)
    if abs(float(exact) - value) <= _EXACT_TOLERANCE:
        accepted.append(frac_from(exact))  # a rational part, as a fraction
    return any(_matches(typed, form) for form in accepted)


def _exact_matches(answer, expected):
    """True if `answer` gives the value(s) in an ``exact:`` alternative's `expected`."""
    values = [float(v) for v in expected.strip().strip("()").split(",")]
    typed = _normalize(answer).replace("·", "*").replace("×", "*")
    # "sin(pi/4)=sqrt(2)/2": the question in front is fine; grade what it equals.
    if "=" in typed:
        question, typed = typed.rsplit("=", 1)
        if not re.search(r"[a-z]", question):
            return False
    if len(values) > 1:
        if not (typed.startswith("(") and typed.endswith(")")):
            return False
        typed = typed[1:-1]
    parts = _split_top(typed)
    return len(parts) == len(values) and all(
        part and _exact_part_matches(part, v) for part, v in zip(parts, values)
    )


def answer_matches(answer, solution):
    """True if `answer` is equivalent to `solution` (see the module docstring)."""
    if str(solution).startswith(EXACT):
        return _exact_matches(answer, str(solution)[len(EXACT):])
    with_unit = _WITH_UNIT_RE.match(_normalize(solution))
    if with_unit and _matches(answer, with_unit.group(1)):
        return True
    return _matches(answer, solution)


def _matches(answer, solution):
    if answer == solution:
        return True
    try:
        a, s = float(answer), float(solution)
    except ValueError:
        pass
    else:
        if math.isfinite(a) and a == s:
            return True
    typed, expected = _normalize(answer), _normalize(solution)
    if not typed:
        return False
    typed_numbers = _NUMBER_RE.findall(typed)
    expected_numbers = _NUMBER_RE.findall(expected)
    if len(typed_numbers) != len(expected_numbers):
        return False
    if _NUMBER_RE.split(typed) != _NUMBER_RE.split(expected):
        return False
    return all(_numbers_match(t, e) for t, e in zip(typed_numbers, expected_numbers))
