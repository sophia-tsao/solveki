"""Solveki-local generators for Georgia "Geometry: Concepts & Connections".

Every generator here takes no required arguments, is decorated with
``@register``, and returns ``(problem, solution, steps)``: LaTeX strings plus
a worked explanation built with ``_steps.Steps``.
Answers are kept clean: integers, values rounded to at most three decimal
places, or reduced ``"a/b"`` fractions. Never seed ``random`` inside a
generator.
"""
import random
from fractions import Fraction
from math import atan2, ceil, cos, floor, gcd, isqrt, pi, sin, sqrt, tan

from ._angles import DEGREES, RADIANS, angle_unit
from ._registry import register
from ._variants import with_variants
from ._format import num as _num, frac as _frac
from ._steps import Steps, paren, tex_frac

_ROUNDED = "Rounded to the nearest thousandth, the answer is"


def _rel(exact):
    r"""``=`` before an exact value, ``\approx`` before a rounded one."""
    return "=" if exact else r"\approx"


def _pi_times(coefficient):
    r"""LaTeX for ``coefficient * pi``, e.g. ``12\pi`` or ``\frac{16}{3}\pi``."""
    c = Fraction(coefficient)
    if c.denominator == 1:
        return rf"{c.numerator}\pi"
    return rf"{tex_frac(c.numerator, c.denominator)}\pi"


# Integer-sided right triangles, used where an exact answer is required.
_PYTHAG_TRIPLES = [
    (3, 4, 5),
    (5, 12, 13),
    (8, 15, 17),
    (7, 24, 25),
    (20, 21, 29),
    (9, 40, 41),
    (12, 35, 37),
]


def _signed_factor(var, val):
    """Render ``(var - val)`` with the sign folded in; ``val`` must be nonzero."""
    if val >= 0:
        return f"({var} - {val})"
    return f"({var} + {-val})"


def _maps_to(point, applied, image):
    r"""``(x, y) \to applied = image``, dropping ``applied`` when it adds nothing."""
    work = "" if applied == image else f"{applied} = "
    return rf"({point[0]}, {point[1]}) \to {work}{image}"


def _reduce(num, den):
    """Return ``(num, den)`` reduced to lowest terms with a positive denominator."""
    if den < 0:
        num, den = -num, -den
    g = gcd(abs(num), den) or 1
    return num // g, den // g


@register
@with_variants
def geo_right_triangle_side(min_angle=15, max_angle=75, min_len=5, max_len=30):
    r"""Right Triangle: Solve for a Side with Trig

    Given one acute angle and one side of a right triangle, find another side
    using sine, cosine, or tangent (answer rounded to 3 decimal places).
    """
    ratios = {
        "opposite side": sin,
        "adjacent side": cos,
        "hypotenuse": lambda t: 1.0,
    }
    unit = angle_unit(DEGREES)
    given, target = random.sample(list(ratios), 2)
    if unit == RADIANS:
        # Two-decimal radians over the same span of acute angles.
        hundredths = random.randint(ceil(min_angle * pi / 180 * 100), floor(max_angle * pi / 180 * 100))
        rad = hundredths / 100
        angle, measure = _num(rad), f"${_num(rad)}$ radians"
    else:
        theta = random.randint(min_angle, max_angle)
        rad = theta * 3.141592653589793 / 180
        angle = rf"{theta}^\circ"
        measure = f"${angle}$"
    length = random.randint(min_len, max_len)

    r_given = ratios[given](rad)
    r_target = ratios[target](rad)
    answer = length * r_target / r_given

    problem = (
        f"In a right triangle, one acute angle measures {measure}. "
        f"The {given} measures ${length}$. "
        f"Find the {target}, rounded to the nearest thousandth."
    )
    solution = f"${_num(answer)}$"

    # The ratio linking the two sides, written top / bottom.
    pair = {given, target}
    if pair == {"opposite side", "hypotenuse"}:
        func, top, bottom = "sin", "opposite side", "hypotenuse"
    elif pair == {"adjacent side", "hypotenuse"}:
        func, top, bottom = "cos", "adjacent side", "hypotenuse"
    else:
        func, top, bottom = "tan", "opposite side", "adjacent side"
    word = {"opposite side": "opposite", "adjacent side": "adjacent",
            "hypotenuse": "hypotenuse"}
    side_value = {given: str(length), target: "x"}

    s = Steps()
    ratio_name = {"sin": "Sine", "cos": "Cosine", "tan": "Tangent"}[func]
    s.step(
        f"{ratio_name} is the ratio that connects the {top} and the {bottom}:",
        rf"\{func} \theta = \frac{{\text{{{word[top]}}}}}{{\text{{{word[bottom]}}}}}",
    )
    s.substitute(
        rf"\{func} {angle} = \frac{{{side_value[top]}}}{{{side_value[bottom]}}}",
        text=f"Let $x$ be the {target}, and substitute the angle and the {given}.",
    )
    if target == top:
        s.step(f"Multiply both sides by ${length}$.",
               rf"x = {length} \{func} {angle} \approx {_num(answer)}")
    else:
        s.step(rf"Multiply both sides by $x$, then divide by $\{func} {angle}$.",
               rf"x = \frac{{{length}}}{{\{func} {angle}}} \approx {_num(answer)}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


@register
@with_variants
def geo_solve_right_triangle_pythag(max_scale=5):
    r"""Right Triangle: Pythagorean Theorem

    Using a Pythagorean triple (scaled), either find the hypotenuse from two
    legs or find the missing leg from a leg and the hypotenuse.
    """
    a, b, c = random.choice(_PYTHAG_TRIPLES)
    scale = random.randint(1, max_scale)
    a, b, c = a * scale, b * scale, c * scale

    s = Steps()
    s.formula("The Pythagorean theorem, with legs $a$ and $b$ and hypotenuse $c$,",
              r"a^2 + b^2 = c^2")

    if random.random() < 0.5:
        problem = (
            f"A right triangle has legs of length ${a}$ and ${b}$. "
            f"Find the length of the hypotenuse."
        )
        solution = f"${c}$"
        s.substitute(rf"{a}^2 + {b}^2 = c^2", text="Substitute the two legs.")
        s.step("Square the legs and add.", rf"c^2 = {a * a} + {b * b} = {c * c}")
        s.step("Take the square root of both sides.", rf"c = \sqrt{{{c * c}}} = {c}")
        s.answer(solution)
        return problem, solution, s.done()

    problem = (
        f"A right triangle has a leg of length ${a}$ and a hypotenuse of "
        f"length ${c}$. Find the length of the other leg."
    )
    solution = f"${b}$"
    s.substitute(rf"{a}^2 + b^2 = {c}^2", text="Substitute the known leg and the hypotenuse.")
    s.step(f"Square, then subtract ${a * a}$ from both sides.",
           rf"b^2 = {c * c} - {a * a} = {b * b}")
    s.step("Take the square root of both sides.", rf"b = \sqrt{{{b * b}}} = {b}")
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_circle_equation_from_center_radius(max_center=9, max_radius=12):
    r"""Circle: Equation from Center and Radius

    Given center ``(h, k)`` and radius ``r``, write the standard-form equation
    ``(x-h)^2 + (y-k)^2 = r^2``.
    """
    h = random.choice([n for n in range(-max_center, max_center + 1) if n != 0])
    k = random.choice([n for n in range(-max_center, max_center + 1) if n != 0])
    r = random.randint(1, max_radius)

    problem = (
        f"Write the equation of the circle with center $({h}, {k})$ and "
        f"radius ${r}$. Write your answer in the form (x-h)^2 + (y-k)^2 = c."
    )
    solution = (
        f"${_signed_factor('x', h)}^2 + {_signed_factor('y', k)}^2 = {r * r}$"
    )

    s = Steps()
    s.formula("The standard form of a circle with center $(h, k)$ and radius $r$",
              r"(x - h)^2 + (y - k)^2 = r^2")
    s.substitute(rf"(x - {paren(h)})^2 + (y - {paren(k)})^2 = {r}^2",
                 text=f"Substitute $h = {h}$, $k = {k}$, and $r = {r}$.")
    s.step(
        "Simplify: subtracting a negative number is the same as adding, and "
        f"${r}^2 = {r * r}$.",
        f"{_signed_factor('x', h)}^2 + {_signed_factor('y', k)}^2 = {r * r}",
    )
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_circle_center_radius_from_equation(max_center=9, max_radius=12):
    r"""Circle: Center and Radius from Equation

    Given a circle in standard form ``(x-h)^2 + (y-k)^2 = r^2``, state the
    center ``(h, k)`` and the radius ``r``.
    """
    h = random.choice([n for n in range(-max_center, max_center + 1) if n != 0])
    k = random.choice([n for n in range(-max_center, max_center + 1) if n != 0])
    r = random.randint(1, max_radius)

    problem = (
        f"Find the center and radius of the circle "
        f"${_signed_factor('x', h)}^2 + {_signed_factor('y', k)}^2 = {r * r}$. "
        f"Format your answer as such: center (1, 2), r=3."
    )
    solution = f"center ({h}, {k}), r={r}"

    s = Steps()
    s.formula("The standard form of a circle with center $(h, k)$ and radius $r$",
              r"(x - h)^2 + (y - k)^2 = r^2")
    for var, val, letter in (("x", h, "h"), ("y", k, "k")):
        factor = _signed_factor(var, val)
        if val > 0:
            s.step(f"${factor}$ matches $({var} - {letter})$, so ${letter} = {val}$.")
        else:
            s.step(f"Rewrite ${factor}$ as $({var} - ({val}))$ to match $({var} - {letter})$, "
                   f"so ${letter} = {val}$. The sign is the opposite of the one you see.")
    s.step(f"The right side is $r^2 = {r * r}$, so take the square root.",
           rf"r = \sqrt{{{r * r}}} = {r}")
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_translate_point(max_coord=10):
    r"""Transformation: Translate a Point

    Translate a point by a vector and give the image point.
    """
    x, y = random.randint(-max_coord, max_coord), random.randint(-max_coord, max_coord)
    a, b = random.randint(-max_coord, max_coord), random.randint(-max_coord, max_coord)
    problem = (
        f"Translate the point $({x}, {y})$ by the vector "
        f"$\\langle {a}, {b} \\rangle$. Give the image point as (x, y)."
    )
    solution = f"({x + a}, {y + b})"

    s = Steps()
    s.step(rf"To translate by $\langle {a}, {b} \rangle$, add ${a}$ to the "
           f"$x$-coordinate and ${b}$ to the $y$-coordinate.",
           r"(x, y) \to (x + a, y + b)")
    s.substitute(rf"({x} + {paren(a)}, {y} + {paren(b)}) = {solution}",
                 text="Apply it to the point.")
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_reflect_point(max_coord=10):
    r"""Transformation: Reflect a Point

    Reflect a point over the x-axis, y-axis, or the line ``y = x``.
    """
    x, y = random.randint(-max_coord, max_coord), random.randint(-max_coord, max_coord)
    line = random.choice(["x-axis", "y-axis", "line $y=x$"])
    if line == "x-axis":
        image = (x, -y)
        rule = ("Reflecting over the $x$-axis keeps $x$ and changes the sign of $y$.",
                r"(x, y) \to (x, -y)", f"({x}, -{paren(y)})")
    elif line == "y-axis":
        image = (-x, y)
        rule = ("Reflecting over the $y$-axis changes the sign of $x$ and keeps $y$.",
                r"(x, y) \to (-x, y)", f"(-{paren(x)}, {y})")
    else:
        image = (y, x)
        rule = ("Reflecting over the line $y=x$ swaps the two coordinates.",
                r"(x, y) \to (y, x)", f"({y}, {x})")
    problem = (
        f"Reflect the point $({x}, {y})$ over the {line}. "
        f"Give the image point as (x, y)."
    )
    solution = f"({image[0]}, {image[1]})"

    text, rule_math, applied = rule
    s = Steps()
    s.step(text, rule_math)
    s.step("Apply the rule to the point.", _maps_to((x, y), applied, solution))
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_rotate_point(max_coord=10):
    r"""Transformation: Rotate a Point

    Rotate a point 90, 180, or 270 degrees counterclockwise about the origin.
    """
    x, y = random.randint(-max_coord, max_coord), random.randint(-max_coord, max_coord)
    angle = random.choice([90, 180, 270])
    if angle == 90:
        image = (-y, x)
        rule, applied = r"(x, y) \to (-y, x)", f"(-{paren(y)}, {x})"
    elif angle == 180:
        image = (-x, -y)
        rule, applied = r"(x, y) \to (-x, -y)", f"(-{paren(x)}, -{paren(y)})"
    else:  # 270 CCW
        image = (y, -x)
        rule, applied = r"(x, y) \to (y, -x)", f"({y}, -{paren(x)})"
    problem = (
        f"Rotate the point $({x}, {y})$ by ${angle}^\\circ$ counterclockwise "
        f"about the origin. Give the image point as (x, y)."
    )
    solution = f"({image[0]}, {image[1]})"

    s = Steps()
    s.step(rf"The rule for a ${angle}^\circ$ counterclockwise rotation about the "
           "origin is:", rule)
    s.step(f"Substitute $x = {x}$ and $y = {y}$.", _maps_to((x, y), applied, solution))
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_dilate_point(max_coord=6):
    r"""Transformation: Dilate a Point

    Dilate a point from the origin by an integer or simple fractional scale
    factor.
    """
    factor = random.choice(["2", "3", "4", "5", "1/2", "1/3"])
    if "/" in factor:
        num, den = (int(t) for t in factor.split("/"))
    else:
        num, den = int(factor), 1
    # Choose coordinates divisible by the denominator so the image is integer.
    x = den * random.randint(-max_coord, max_coord)
    y = den * random.randint(-max_coord, max_coord)
    nx, ny = x * num // den, y * num // den
    problem = (
        f"Dilate the point $({x}, {y})$ from the origin by a scale factor of "
        f"${factor}$. Give the image point as (x, y)."
    )
    solution = f"({nx}, {ny})"

    k = tex_frac(num, den) if den != 1 else str(num)
    s = Steps()
    s.step(f"Dilating from the origin by a scale factor of ${k}$ multiplies "
           "both coordinates by it.", rf"(x, y) \to ({k}x, {k}y)")
    s.step("Multiply each coordinate.",
           rf"\left({k} \cdot {paren(x)}, {k} \cdot {paren(y)}\right) = {solution}")
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_inscribed_angle(min_half=10, max_half=89):
    r"""Circle: Inscribed Angle Theorem

    An inscribed angle is half of the central angle subtending the same arc;
    given one, find the other. The answer is the number of degrees only.
    """
    if random.random() < 0.5:
        central = 2 * random.randint(min_half, max_half)
        problem = (
            f"An inscribed angle and a central angle of a circle intercept the "
            f"same arc. The central angle measures ${central}^\\circ$. Find the "
            f"measure of the inscribed angle in degrees."
        )
        solution = f"${central // 2}$"
        s = Steps()
        s.step("By the inscribed angle theorem, an inscribed angle is half of the "
               "central angle that intercepts the same arc.",
               r"\text{inscribed} = \frac{1}{2} \times \text{central}")
        s.substitute(rf"\text{{inscribed}} = \frac{{1}}{{2}} \times {central}^\circ = {central // 2}^\circ")
        s.answer(solution)
        return problem, solution, s.done()

    inscribed = random.randint(min_half, min(80, max_half))
    problem = (
        f"An inscribed angle and a central angle of a circle intercept the "
        f"same arc. The inscribed angle measures ${inscribed}^\\circ$. Find the "
        f"measure of the central angle in degrees."
    )
    solution = f"${2 * inscribed}$"
    s = Steps()
    s.step("By the inscribed angle theorem, a central angle is twice the "
           "inscribed angle that intercepts the same arc.",
           r"\text{central} = 2 \times \text{inscribed}")
    s.substitute(rf"\text{{central}} = 2 \times {inscribed}^\circ = {2 * inscribed}^\circ")
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_conditional_probability_table(max_count=40):
    r"""Probability: Conditional Probability from a Two-Way Table

    Given a 2x2 two-way frequency table, compute a conditional probability
    ``P(target | condition)`` as a reduced fraction.
    """
    # Rows A/B, columns X/Y.
    n_ax = random.randint(1, max_count)
    n_ay = random.randint(1, max_count)
    n_bx = random.randint(1, max_count)
    n_by = random.randint(1, max_count)

    condition = random.choice(["A", "B", "X", "Y"])
    if condition in ("A", "B"):
        target = random.choice(["X", "Y"])
    else:
        target = random.choice(["A", "B"])

    counts = {
        ("A", "X"): n_ax, ("A", "Y"): n_ay,
        ("B", "X"): n_bx, ("B", "Y"): n_by,
    }
    if condition in ("A", "B"):
        denom = counts[(condition, "X")] + counts[(condition, "Y")]
        numer = counts[(condition, target)]
    else:
        denom = counts[("A", condition)] + counts[("B", condition)]
        numer = counts[(target, condition)]
    num, den = _reduce(numer, denom)

    problem = (
        f"A two-way frequency table has these counts: A&X: {n_ax}, "
        f"A&Y: {n_ay}, B&X: {n_bx}, B&Y: {n_by}. "
        f"Find $P({target} \\mid {condition})$ as a reduced fraction."
    )
    solution = f"${num}/{den}$"

    if condition in ("A", "B"):
        cells = [(condition, "X"), (condition, "Y")]
        hit = (condition, target)
    else:
        cells = [("A", condition), ("B", condition)]
        hit = (target, condition)
    s = Steps()
    s.step(
        rf"$P({target} \mid {condition})$ means: out of the outcomes that are "
        f"{condition}, what fraction are also {target}?",
        rf"P({target} \mid {condition}) = \frac{{\text{{count of {hit[0]}\&{hit[1]}}}}}"
        rf"{{\text{{total count of {condition}}}}}",
    )
    s.step(
        f"Add the counts that are {condition}: "
        + " and ".join(f"{r}&{c}" for r, c in cells) + ".",
        f"{counts[cells[0]]} + {counts[cells[1]]} = {denom}",
    )
    s.step(f"Of those, {hit[0]}&{hit[1]} has a count of ${numer}$.",
           rf"P({target} \mid {condition}) = {tex_frac(numer, denom)}")
    if (num, den) != (numer, denom):
        s.step(f"Simplify by dividing the top and bottom by ${numer // num}$.",
               tex_frac(num, den))
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_compound_probability():
    r"""Probability: Compound Probability of Independent Events

    For independent events A and B with given simple fractions, compute
    ``P(A and B)`` or ``P(A or B)`` as a reduced fraction.
    """
    simple = [(1, 2), (1, 3), (2, 3), (1, 4), (3, 4), (1, 5), (2, 5),
              (3, 5), (4, 5), (1, 6), (5, 6)]
    (a, b) = random.choice(simple)
    (c, d) = random.choice(simple)

    if random.random() < 0.5:
        # P(A and B) = P(A) * P(B)
        num, den = _reduce(a * c, b * d)
        connector = "and"
    else:
        # P(A or B) = P(A) + P(B) - P(A)P(B), common denominator b*d.
        num, den = _reduce(a * d + c * b - a * c, b * d)
        connector = "or"

    problem = (
        f"Events A and B are independent with $P(A) = {a}/{b}$ and "
        f"$P(B) = {c}/{d}$. Find $P(A \\text{{ {connector} }} B)$ as a reduced "
        f"fraction."
    )
    solution = f"${num}/{den}$"

    pa, pb = tex_frac(a, b), tex_frac(c, d)
    s = Steps()
    if connector == "and":
        raw = (a * c, b * d)
        s.formula("For independent events, the probability that both happen",
                  r"P(A \text{ and } B) = P(A) \times P(B)")
        s.substitute(rf"P(A \text{{ and }} B) = {pa} \times {pb} = {tex_frac(*raw)}",
                     text="Multiply the numerators and multiply the denominators.")
    else:
        raw = (a * d + c * b - a * c, b * d)
        s.formula("For independent events, the probability that at least one happens",
                  r"P(A \text{ or } B) = P(A) + P(B) - P(A)P(B)")
        s.substitute(rf"P(A \text{{ or }} B) = {pa} + {pb} - {pa} \times {pb}")
        s.step(
            f"Multiply $P(A)P(B) = {tex_frac(a * c, b * d)}$, and rewrite every "
            f"fraction over the common denominator ${b * d}$.",
            rf"{tex_frac(a * d, b * d)} + {tex_frac(c * b, b * d)} - {tex_frac(a * c, b * d)}"
            rf" = {tex_frac(*raw)}",
        )
    if (num, den) != raw:
        s.step(f"Simplify by dividing the top and bottom by ${raw[1] // den}$.",
               tex_frac(num, den))
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_expected_value():
    r"""Probability: Expected Value of a Discrete Distribution

    Compute the expected value of a small discrete distribution whose
    probabilities are stated as fractions (answer rounded to 3 decimal places).
    """
    k = random.choice([3, 4])
    den = random.choice([4, 5, 6, 8, 10, 12])
    # Random positive integer numerators summing to `den`.
    nums = [1] * k
    for _ in range(den - k):
        nums[random.randrange(k)] += 1
    values = random.sample(range(-5, 11), k)

    ev = sum(v * n for v, n in zip(values, nums)) / den

    parts = ", ".join(f"P(X={v})={n}/{den}" for v, n in zip(values, nums))
    problem = (
        f"A discrete random variable X has the distribution: {parts}. "
        f"Find the expected value E(X), rounded to the nearest thousandth."
    )
    solution = f"${_num(ev)}$"

    total = sum(v * n for v, n in zip(values, nums))
    exact = total * 1000 % den == 0
    s = Steps()
    s.step("The expected value is the sum of each value times its probability:",
           r"E(X) = \sum x \cdot P(X = x)")
    s.substitute(
        "E(X) = " + " + ".join(rf"({v})\left({tex_frac(n, den)}\right)"
                               for v, n in zip(values, nums)),
    )
    s.step(
        f"Every probability has denominator ${den}$, so multiply each value by its "
        "numerator and add.",
        rf"E(X) = \frac{{{' + '.join(f'({v})({n})' for v, n in zip(values, nums))}}}{{{den}}}"
        rf" = {tex_frac(total, den)}",
    )
    s.step("Divide.", rf"E(X) {_rel(exact)} {_num(ev)}")
    s.answer(solution, lead="The answer is" if exact else _ROUNDED)
    return problem, solution, s.done()


@register
@with_variants
def geo_special_right_triangle(min_len=2, max_len=20):
    r"""Special Right Triangles

    In a 30-60-90 or 45-45-90 right triangle, one side is given and another is
    requested. Since a side may be irrational, the answer is rounded to the
    nearest thousandth.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | In a 45-45-90 right triangle, the leg measures $5$. Find the length of the hypotenuse, rounded to the nearest thousandth if the value is irrational. | $7.071$ |
    """
    if random.random() < 0.5:
        kind = "45-45-90"
        ratios = {"leg": 1.0, "hypotenuse": 2 ** 0.5}
    else:
        kind = "30-60-90"
        ratios = {"shorter leg": 1.0, "longer leg": 3 ** 0.5, "hypotenuse": 2.0}
    given, target = random.sample(list(ratios), 2)
    length = random.randint(min_len, max_len)
    answer = length * ratios[target] / ratios[given]

    problem = (
        f"In a {kind} right triangle, the {given} measures ${length}$. Find "
        f"the length of the {target}, rounded to the nearest thousandth if the "
        f"value is irrational."
    )
    solution = f"${_num(answer)}$"

    # Each side as a multiple of the shortest side.
    if kind == "45-45-90":
        tex = {"leg": "1", "hypotenuse": r"\sqrt{2}"}
        ratio = r"\text{leg} : \text{leg} : \text{hypotenuse} = 1 : 1 : \sqrt{2}"
    else:
        tex = {"shorter leg": "1", "longer leg": r"\sqrt{3}", "hypotenuse": "2"}
        ratio = (r"\text{shorter leg} : \text{longer leg} : \text{hypotenuse}"
                 r" = 1 : \sqrt{3} : 2")
    t_given, t_target = tex[given], tex[target]
    exact = ("sqrt" in t_given) == ("sqrt" in t_target)
    if t_target == "1":
        top = str(length)
    elif t_target == "2":
        top = rf"2 \cdot {length}"
    else:
        top = f"{length}{t_target}"
    expr = top if t_given == "1" else rf"\frac{{{top}}}{{{t_given}}}"

    s = Steps()
    s.step(f"In a {kind} triangle, the sides are always in this ratio:", ratio)
    s.step(
        f"Set up a proportion comparing the {target} to the {given}.",
        rf"\frac{{x}}{{{length}}} = \frac{{{t_target}}}{{{t_given}}}",
    )
    s.step(f"Multiply both sides by ${length}$.", rf"x = {expr} {_rel(exact)} {_num(answer)}")
    s.answer(solution, lead="The answer is" if exact else _ROUNDED)
    return problem, solution, s.done()


@register
@with_variants
def geo_similar_triangle_side(min_scale=2, max_scale=5, min_base=2, max_base=8):
    r"""Similar Triangles Missing Side

    Two similar triangles are given with three known corresponding sides; set up
    a proportion and solve for the missing side.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Triangle ABC is similar to triangle DEF, with vertices listed in corresponding order. In triangle ABC, AB = $6$ and BC = $9$. In triangle DEF, the corresponding side DE = $10$. Find the length of side EF. Round to the nearest thousandth if necessary. | $15$ |
    """
    # Pick a coprime ratio m:n so every stated length is a clean integer.
    while True:
        m = random.randint(min_scale, max_scale)
        n = random.randint(min_scale, max_scale + 1)
        if m != n and gcd(m, n) == 1:
            break
    p = random.randint(min_base, max_base)
    q = random.randint(min_base, max_base)
    s1, s2 = m * p, m * q            # sides AB, BC of triangle ABC
    t1 = n * p                       # side DE of triangle DEF (corresponds to AB)
    answer = s2 * t1 / s1            # side EF (corresponds to BC) = n * q

    problem = (
        f"Triangle ABC is similar to triangle DEF, with vertices listed in "
        f"corresponding order. In triangle ABC, AB = ${s1}$ and BC = ${s2}$. In "
        f"triangle DEF, the corresponding side DE = ${t1}$. Find the length of "
        f"side EF. Round to the nearest thousandth if necessary."
    )
    solution = f"${_num(answer)}$"

    s = Steps()
    s.step("In similar triangles, corresponding sides are proportional. EF "
           "corresponds to BC, and DE corresponds to AB.",
           r"\frac{EF}{BC} = \frac{DE}{AB}")
    s.substitute(rf"\frac{{EF}}{{{s2}}} = \frac{{{t1}}}{{{s1}}}")
    s.step(f"Multiply both sides by ${s2}$.",
           rf"EF = \frac{{{s2} \cdot {t1}}}{{{s1}}} = \frac{{{s2 * t1}}}{{{s1}}} = {_num(answer)}")
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_scale_factor_ratio(min_part=1, max_part=6):
    r"""Scale Factor to Area or Volume Ratio

    Given the linear scale factor between two similar figures, find the ratio of
    their areas (scale factor squared) or volumes (scale factor cubed).

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Two similar figures have a linear scale factor of $2/3$ (ratio of corresponding lengths). Find the ratio of their areas. Express your answer as a reduced fraction a/b or an integer. | $4/9$ |
    """
    while True:
        p = random.randint(min_part, max_part)
        q = random.randint(min_part, max_part)
        if (p, q) != (1, 1) and gcd(p, q) == 1:
            break
    scale = str(p) if q == 1 else f"{p}/{q}"

    if random.random() < 0.5:
        kind = "areas"
        answer = _frac(p * p, q * q)
    else:
        kind = "volumes"
        answer = _frac(p ** 3, q ** 3)

    problem = (
        f"Two similar figures have a linear scale factor of ${scale}$ (ratio of "
        f"corresponding lengths). Find the ratio of their {kind}. Express your "
        f"answer as a reduced fraction a/b or an integer."
    )
    solution = f"${answer}$"

    power, word = (2, "squared") if kind == "areas" else (3, "cubed")
    s = Steps()
    s.step(f"When lengths are scaled by a factor $k$, {kind} are scaled by $k$ {word}.",
           rf"\text{{ratio of {kind}}} = k^{power}")
    if q == 1:
        s.substitute(f"{p}^{power} = {p ** power}", text=f"Substitute $k = {p}$.")
    else:
        s.substitute(
            rf"\left({tex_frac(p, q)}\right)^{power} = \frac{{{p}^{power}}}{{{q}^{power}}}"
            rf" = {tex_frac(p ** power, q ** power)}",
            text=f"Substitute $k = {tex_frac(p, q)}$ and raise the top and bottom to "
                 f"the power ${power}$.",
        )
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_circle_segments():
    r"""Segment Lengths in Circles

    Apply the power of a point: either two chords intersecting inside a circle
    (chord-chord product) or a tangent and secant from an external point.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Two chords of a circle intersect. The first chord is divided into segments of length $6$ and $4$. The second chord is divided into segments of length $8$ and x. Find x. Round to the nearest thousandth if necessary. | $3$ |
    """
    if random.random() < 0.5:
        a = random.randint(2, 12)
        b = random.randint(2, 12)
        product = a * b
        divisors = [x for x in range(1, product + 1) if product % x == 0]
        c = random.choice(divisors)
        d = product // c
        problem = (
            f"Two chords of a circle intersect. The first chord is divided into "
            f"segments of length ${a}$ and ${b}$. The second chord is divided "
            f"into segments of length ${c}$ and x. Find x. Round to the nearest "
            f"thousandth if necessary."
        )
        solution = f"${_num(d)}$"
        s = Steps()
        s.step("When two chords intersect, the product of one chord's segments equals "
               "the product of the other chord's segments.",
               r"\text{segment} \cdot \text{segment} = \text{segment} \cdot \text{segment}")
        s.substitute(rf"{a} \cdot {b} = {c} \cdot x")
        s.step(f"Multiply, then divide both sides by ${c}$.",
               rf"{product} = {c}x \quad\Rightarrow\quad x = \frac{{{product}}}{{{c}}} = {d}")
        s.answer(solution)
        return problem, solution, s.done()

    external = random.randint(2, 10)
    total = external + random.randint(2, 12)
    tangent = sqrt(external * total)
    exact = isqrt(external * total) ** 2 == external * total
    problem = (
        f"From an external point, a tangent segment and a secant are drawn to a "
        f"circle. The secant has external segment ${external}$ and total length "
        f"${total}$ (from the external point to the far intersection). Find the "
        f"length of the tangent segment. Round to the nearest thousandth if "
        f"necessary."
    )
    solution = f"${_num(tangent)}$"
    s = Steps()
    s.step("For a tangent and a secant from the same point, the tangent squared "
           "equals the secant's external segment times its total length.",
           r"t^2 = (\text{external segment})(\text{total length})")
    s.substitute(rf"t^2 = {external} \cdot {total} = {external * total}")
    s.step("Take the square root of both sides.",
           rf"t = \sqrt{{{external * total}}} {_rel(exact)} {_num(tangent)}")
    s.answer(solution, lead="The answer is" if exact else _ROUNDED)
    return problem, solution, s.done()


@register
@with_variants
def geo_regular_polygon_area(min_side=2, max_side=15):
    r"""Area of a Regular Polygon

    Given the number of sides and the side length of a regular polygon, find its
    area, rounded to the nearest thousandth.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | A regular polygon has $6$ sides, each of length $4$. Find its area. Round to the nearest thousandth. | $41.569$ |
    """
    n = random.choice([3, 4, 5, 6, 8, 10, 12])
    s = random.randint(min_side, max_side)
    area = n * s * s / (4 * tan(pi / n))

    problem = (
        f"A regular polygon has ${n}$ sides, each of length ${s}$. Find its "
        f"area. Round to the nearest thousandth."
    )
    solution = f"${_num(area)}$"

    exact = n == 4  # tan 45 degrees = 1
    st = Steps()
    st.formula("The area of a regular polygon with $n$ sides of length $s$",
               r"A = \frac{n s^2}{4 \tan\left(\frac{180^\circ}{n}\right)}")
    st.substitute(
        rf"A = \frac{{{n} \cdot {s}^2}}{{4 \tan\left(\frac{{180^\circ}}{{{n}}}\right)}}"
        rf" = \frac{{{n * s * s}}}{{4 \tan {_num(180 / n)}^\circ}}"
    )
    st.step("Evaluate the tangent with your calculator, then divide.",
            rf"A {_rel(exact)} {_num(area)}")
    st.answer(solution, lead="The answer is" if exact else _ROUNDED)
    return problem, solution, st.done()


@register
@with_variants
def geo_composite_solid():
    r"""Composite Solid Volume

    Find the total volume of a composite solid: a cylinder topped by a cone, or
    two stacked rectangular prisms.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | A composite solid is made of two rectangular prisms. The first measures $2$ by $3$ by $4$, and the second measures $1$ by $1$ by $5$. Find the total volume. Round to the nearest thousandth if necessary. | $29$ |
    """
    if random.random() < 0.5:
        r = random.randint(2, 8)
        h_cyl = random.randint(3, 12)
        h_cone = random.randint(3, 9)
        volume = pi * r * r * h_cyl + pi * r * r * h_cone / 3
        problem = (
            f"A solid consists of a cylinder of radius ${r}$ and height "
            f"${h_cyl}$ topped by a cone of the same radius ${r}$ and height "
            f"${h_cone}$. Find the total volume, using your calculator's full "
            f"value of pi. Round to the nearest thousandth if necessary."
        )
        solution = f"${_num(volume)}$"
        base = r * r
        cone = Fraction(base * h_cone, 3)
        s = Steps()
        s.step("The total volume is the volume of the cylinder plus the volume of the cone.",
               r"V = \pi r^2 h_{\text{cylinder}} + \frac{1}{3}\pi r^2 h_{\text{cone}}")
        s.step("Find the volume of the cylinder.",
               rf"\pi ({r})^2 ({h_cyl}) = {_pi_times(base * h_cyl)}")
        s.step("Find the volume of the cone.",
               rf"\frac{{1}}{{3}}\pi ({r})^2 ({h_cone}) = {_pi_times(cone)}")
        s.step("Add them, then multiply using your calculator's value of $\\pi$.",
               rf"V = {_pi_times(base * h_cyl)} + {_pi_times(cone)} = "
               rf"{_pi_times(base * h_cyl + cone)} \approx {_num(volume)}")
        s.answer(solution, lead=_ROUNDED)
        return problem, solution, s.done()

    a, b, c = (random.randint(1, 8) for _ in range(3))
    d, e, f = (random.randint(1, 8) for _ in range(3))
    volume = a * b * c + d * e * f
    problem = (
        f"A composite solid is made of two rectangular prisms. The first "
        f"measures ${a}$ by ${b}$ by ${c}$, and the second measures ${d}$ by "
        f"${e}$ by ${f}$. Find the total volume. Round to the nearest "
        f"thousandth if necessary."
    )
    solution = f"${_num(volume)}$"
    s = Steps()
    s.step("The total volume is the sum of the two prisms' volumes, and each "
           "prism's volume is length times width times height.",
           r"V = l_1 w_1 h_1 + l_2 w_2 h_2")
    s.step("Find the volume of each prism.",
           rf"{a} \cdot {b} \cdot {c} = {a * b * c}, \quad {d} \cdot {e} \cdot {f} = {d * e * f}")
    s.step("Add them.", rf"V = {a * b * c} + {d * e * f} = {volume}")
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_polygon_area_vertices(coord=6):
    r"""Polygon Area from Vertices

    Given the integer coordinates of a triangle's or quadrilateral's vertices
    (listed in order around the figure), find its area with the shoelace
    formula. The area is an integer or ends in .5.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Find the area of the triangle with vertices $(0, 0)$, $(4, 0)$, $(0, 3)$ (given in order around the figure). Give your answer as a number (it may end in .5). | $6$ |
    """
    n = random.choice([3, 4])
    while True:
        pts = set()
        while len(pts) < n:
            pts.add((random.randint(-coord, coord), random.randint(-coord, coord)))
        pts = list(pts)
        cx = sum(x for x, _ in pts) / n
        cy = sum(y for _, y in pts) / n
        pts.sort(key=lambda p: atan2(p[1] - cy, p[0] - cx))
        cross = 0
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            cross += x1 * y2 - x2 * y1
        area = abs(cross) / 2
        if area > 0:
            break

    coords = ", ".join(f"$({x}, {y})$" for x, y in pts)
    shape = "triangle" if n == 3 else "quadrilateral"
    problem = (
        f"Find the area of the {shape} with vertices {coords} (given in order "
        f"around the figure). Give your answer as a number (it may end in .5)."
    )
    solution = f"${_num(area)}$"

    terms = []
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        terms.append((rf"({x1})({y2}) - ({x2})({y1})", x1 * y2 - x2 * y1))
    s = Steps()
    s.formula(
        "The shoelace formula, going around the vertices in order and back to the first,",
        r"A = \frac{1}{2}\left|\sum (x_i y_{i+1} - x_{i+1} y_i)\right|",
    )
    s.step(
        "For each pair of consecutive vertices, multiply diagonally and subtract.",
        r", \quad ".join(f"{work} = {value}" for work, value in terms),
    )
    s.step("Add the results.",
           " + ".join(paren(value) for _, value in terms) + f" = {cross}")
    s.step("Take half of the absolute value.",
           rf"A = \frac{{1}}{{2}}\left|{cross}\right| = {_num(area)}")
    s.answer(solution)
    return problem, solution, s.done()


@register
@with_variants
def geo_frustum_volume(min_r=1, max_r=8, min_h=3, max_h=15):
    r"""Volume of the Frustum of a Cone

    Volume $= \frac{1}{3}\pi h (R^2 + Rr + r^2)$, where $R$ and $r$ are the
    lower and upper base radii ($R > r$). Answer rounded to three decimals.
    """
    r = random.randint(min_r, max_r)
    big_r = r + random.randint(1, max_r)
    h = random.randint(min_h, max_h)
    volume = pi * h * (big_r ** 2 + big_r * r + r ** 2) / 3
    problem = (
        f"A frustum of a cone has height ${h}$, lower base radius ${big_r}$, "
        f"and upper base radius ${r}$. Find its volume. "
        f"Round your answer to the nearest thousandth."
    )
    solution = f"${_num(volume)}$"

    inner = big_r ** 2 + big_r * r + r ** 2
    s = Steps()
    s.formula("The volume of a frustum with height $h$ and base radii $R$ and $r$",
              r"V = \frac{1}{3}\pi h \left(R^2 + Rr + r^2\right)")
    s.substitute(rf"V = \frac{{1}}{{3}}\pi ({h})\left({big_r}^2 + ({big_r})({r}) + {r}^2\right)",
                 text=f"Substitute $h = {h}$, $R = {big_r}$, and $r = {r}$.")
    s.step("Simplify inside the parentheses.",
           rf"{big_r ** 2} + {big_r * r} + {r ** 2} = {inner}")
    s.step(f"Multiply by $h = {h}$ and divide by $3$.",
           rf"V = \frac{{{h} \cdot {inner}}}{{3}}\pi = {_pi_times(Fraction(h * inner, 3))}")
    s.step("Multiply, using your calculator's value of $\\pi$.", rf"V \approx {_num(volume)}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()
