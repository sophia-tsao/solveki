"""AP-exam-style variants for the AP Precalculus CED topics (pc_* generators in ap_precalc_functions, ap_precalc_trig, ap_precalc_matrices).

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
from ._angles import RADIANS, angle_tex, angle_unit, pi_tex
from ._format import frac_from, num
from ._steps import Steps, paren
from . import ap_precalc_functions as fn, ap_precalc_matrices as mx, ap_precalc_trig as tr

_ROUND = "Round your answer to the nearest thousandth."
_ROUNDED = "Rounded to the nearest thousandth, the answer is"
_FRACTION_HINT = "Express your answer as a fraction in the form a/b, or an integer."
_DECIMAL_HINT = "If your answer is not an integer, write it as a decimal."
_PAIR_HINT = "Format your answer as (x, y), writing any non-integer as a fraction a/b."

# The four increasing/decreasing and concavity combinations, as one dropdown.
_BEHAVIOR = ["increasing and concave up", "increasing and concave down",
             "decreasing and concave up", "decreasing and concave down"]


def _nonzero(lo, hi):
    return random.choice([v for v in range(lo, hi + 1) if v != 0])


def _tex(value):
    """A number as LaTeX: an integer or a signed ``\\frac``."""
    return fn._tex(value)


def _grid(rows):
    r"""A LaTeX table with one labelled row per ``(label, values)``, rows split by ``\hline``."""
    cols = "c|" + "c" * len(rows[0][1])
    body = r" \\ \hline ".join(f"{label} & " + " & ".join(str(v) for v in values) for label, values in rows)
    return rf"\begin{{array}}{{{cols}}} {body} \end{{array}}"


def _plus(value):
    """`` + 3`` / `` - 3`` / ``""`` for a trailing constant (int or Fraction)."""
    if value == 0:
        return ""
    return f" + {_tex(value)}" if value > 0 else f" - {_tex(-value)}"


def _plus_dec(value):
    """`` + 2.5`` / `` - 2.5`` / ``""``, with the number as a decimal."""
    if value == 0:
        return ""
    return f" + {num(value)}" if value > 0 else f" - {num(-value)}"


def _behavior(increasing, concave_up):
    return f"{'increasing' if increasing else 'decreasing'} and {'concave up' if concave_up else 'concave down'}"


def _times_trig(coeff, body):
    r"""``3\cos t``, ``-\cos t``, ``\cos t``: a coefficient times a trig term."""
    if coeff == 1:
        return body
    if coeff == -1:
        return f"-{body}"
    return f"{coeff}{body}"


def _center_plus(center, coeff, body):
    r"""``4 - 3\cos t``: a center plus a coefficient times `body`, signs folded."""
    if center == 0:
        return _times_trig(coeff, body)
    mag = "" if abs(coeff) == 1 else str(abs(coeff))
    return f"{center} {'+' if coeff > 0 else '-'} {mag}{body}"


# ------------------------------ AP 1.1-1.6: rates of change and polynomials ------------------------------

_CONTEXTS = [
    ("W", "The amount of water in a tank", "gallons", "minutes", "minute"),
    ("P", "The population of a town", "hundreds of people", "years", "year"),
    ("T", "The temperature of a cup of soup", "degrees Fahrenheit", "minutes", "minute"),
    ("S", "The number of subscribers to a channel", "thousands", "weeks", "week"),
]

_TANDEM_OPTIONS = ["increasing, and its rate of change is increasing", "increasing, and its rate of change is decreasing",
                   "decreasing, and its rate of change is increasing", "decreasing, and its rate of change is decreasing"]


@fn.pc_change_in_tandem.ap_variant("ap_unequal_intervals")
def _ap_tandem_unequal_intervals():
    """AP 1.2-1.3: a table at unequally spaced times, judged by average rates of change, not differences."""
    letter, what, units, time, _ = random.choice(_CONTEXTS)
    increasing, rates_up = random.random() < 0.5, random.random() < 0.5
    widths = [1, 2, 1, 3]
    for _ in range(50):
        widths = [random.choice([1, 2, 3, 4]) for _ in range(4)]
        if len(set(widths)) > 1:
            break
    mags = sorted(random.sample(range(1, 13), 4))
    if increasing:
        rates = mags if rates_up else mags[::-1]
    else:
        rates = [-m for m in (mags[::-1] if rates_up else mags)]
    ts, values = [0], [random.randint(10, 60) if increasing else random.randint(200, 400)]
    for w, r in zip(widths, rates):
        ts.append(ts[-1] + w)
        values.append(values[-1] + r * w)
    correct = (f"{'increasing' if increasing else 'decreasing'}, and its rate of change is "
               f"{'increasing' if rates_up else 'decreasing'}")
    forms = accept.choice(correct, _TANDEM_OPTIONS)
    problem = (
        f"{what}, in {units}, is modeled by the function ${letter}$ for $0 \\le t \\le {ts[-1]}$, where $t$ is measured in "
        f"{time}. Selected values of ${letter}(t)$ are given in the table. Based on the average rates of change of ${letter}$ "
        f"over the consecutive intervals in the table, which statement is true about ${letter}$ on $0 \\le t \\le {ts[-1]}$? "
        f"${fn._table(ts, values, 't', f'{letter}(t)')}$"
    )
    s = Steps()
    s.formula(f"The average rate of change of ${letter}$ on $[a, b]$", rf"\frac{{{letter}(b) - {letter}(a)}}{{b - a}}")
    s.step("The inputs are not equally spaced, so divide each change by the length of its interval.",
           r",\quad ".join(rf"\frac{{{values[i + 1]} - {paren(values[i])}}}{{{ts[i + 1]} - {ts[i]}}} = {rates[i]}"
                           for i in range(4)))
    s.step(f"Every rate is {'positive' if increasing else 'negative'}, so ${letter}$ is "
           f"{'increasing' if increasing else 'decreasing'}. From interval to interval the rates "
           f"{'increase' if rates_up else 'decrease'}, so the rate of change of ${letter}$ is "
           f"{'increasing' if rates_up else 'decreasing'}.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


_QUADRATIC_RATE_CONTEXTS = [
    ("h", "the height of a model rocket, in feet,", "seconds after launch", "feet per second"),
    ("R", "a store's daily revenue, in dollars,", "days after a sale begins", "dollars per day"),
    ("V", "the number of visitors in a park", "hours after it opens", "visitors per hour"),
]


@fn.pc_second_differences.ap_variant("ap_equal_interval_rates")
def _ap_second_differences_rates():
    """AP 1.6: a quadratic's average rates over consecutive equal-length intervals change by a constant amount."""
    letter, what, after, rate_units = random.choice(_QUADRATIC_RATE_CONTEXTS)
    h = random.choice([1, 2, 3])
    x0 = random.choice([0, 0, 1, 2])
    r1 = random.randint(-30, 60)
    d = _nonzero(-12, 12)
    k = random.choice([2, 3])
    r2, answer = r1 + d, r1 + k * d
    iv = lambda i: f"[{x0 + i * h}, {x0 + (i + 1) * h}]"  # noqa: E731
    problem = (
        f"The quadratic function ${letter}$ models {what} $t$ {after}. The average rate of change of ${letter}$ over the "
        f"interval ${iv(0)}$ is ${r1}$ {rate_units}, and over the interval ${iv(1)}$ it is ${r2}$ {rate_units}. What is the "
        f"average rate of change of ${letter}$, in {rate_units}, over the interval ${iv(k)}$?"
    )
    solution = f"{answer}"
    s = Steps()
    s.step("For a quadratic function, the average rates of change over consecutive input intervals of equal length "
           "change by the same amount each time.")
    s.step("Find that constant change from the two given intervals.", f"{r2} - {paren(r1)} = {d}")
    s.step(f"The interval ${iv(k)}$ comes ${k}$ intervals after ${iv(0)}$, so add the change ${k}$ times.",
           f"{r1} + {k}({paren(d)}) = {answer}")
    s.answer(solution)
    return problem, solution, s.done()


@fn.pc_degree_from_differences.ap_variant("ap_least_degree_next_value")
def _ap_degree_next_value():
    """AP 1.6: find where the differences become constant, then extend the table to the next input."""
    step = random.choice([1, 2])
    x0 = random.randint(-2, 1)
    xs = [x0 + i * step for i in range(5)]
    for _ in range(200):
        degree = random.choice([2, 3])
        coeffs = [_nonzero(-3, 3)] + [random.randint(-5, 5) for _ in range(degree)]
        p = lambda x: sum(c * x ** (degree - i) for i, c in enumerate(coeffs))  # noqa: E731
        ys, nxt = [p(x) for x in xs], p(x0 + 5 * step)
        if max(abs(v) for v in ys + [nxt]) <= 400:
            break
    levels = [ys]
    for _ in range(degree):
        levels.append(fn._diffs(levels[-1]))
    problem = (
        f"The table gives values of a polynomial function $p$ at equally spaced values of $x$, and $p$ has the least degree "
        f"consistent with these values. What is the value of $p({x0 + 5 * step})$? ${fn._table(xs, ys, 'x', 'p(x)')}$"
    )
    solution = f"{nxt}"
    s = Steps()
    s.step("Take differences of consecutive outputs until they are constant. For equally spaced inputs, a polynomial of "
           "degree $n$ has constant $n$th differences.",
           r" \qquad ".join(rf"\Delta^{{{i}}}:\ {fn._row(level)}" for i, level in enumerate(levels[1:], start=1)))
    s.step(f"The {'second' if degree == 2 else 'third'} differences are constant, so $p$ has degree ${degree}$. "
           "Extend each row by one entry, starting from the constant row.")
    extended = [levels[-1][-1]]
    for level in reversed(levels[:-1]):
        extended.append(level[-1] + extended[-1])
    s.step("Add each new difference to the last entry of the row above it, up to the row of outputs.",
           r" \to ".join(str(v) for v in extended))
    s.answer(solution)
    return problem, solution, s.done()


@fn.pc_complex_conjugate_zeros.ap_variant("ap_value_from_zeros")
def _ap_conjugate_value():
    """AP 1.5: degree 4, real coefficients, a zero where the graph touches the axis, a nonreal zero; evaluate p(c)."""
    r = _nonzero(-5, 5)
    re_, im = random.randint(-4, 4), random.randint(1, 4) * random.choice([1, -1])
    a = random.choice([1, -1, 2, -2, 3, -3])
    c = random.choice([v for v in (0, 0, 1, -1, 2) if v != r])
    quad_b, quad_c = -2 * re_, re_ * re_ + im * im
    value = a * (c - r) ** 2 * (c * c + quad_b * c + quad_c)
    problem = (
        f"The polynomial function $p$ has degree $4$, real coefficients, and leading coefficient ${a}$. The graph of $p$ "
        f"touches the $x$-axis at $x = {r}$ but does not cross it there, and ${fn._complex(re_, im)}$ is a zero of $p$. "
        f"What is the value of $p({c})$?"
    )
    solution = f"{value}"
    quad = fn._poly([(1, 2), (quad_b, 1), (quad_c, 0)])
    s = Steps()
    s.step("A polynomial with real coefficients has its nonreal zeros in conjugate pairs, so "
           f"${fn._complex(re_, -im)}$ is also a zero. Together they give a real quadratic factor.",
           rf"(x - ({fn._complex(re_, im)}))(x - ({fn._complex(re_, -im)})) = {quad}")
    s.step(f"Touching the axis without crossing means an even multiplicity. With degree $4$ and two nonreal zeros, "
           f"$x = {r}$ has multiplicity $2$.", rf"p(x) = {fn._coef_tex(a)}({fn._minus('x', r)})^2({quad})")
    s.step(f"Evaluate at $x = {c}$.",
           rf"p({c}) = {a}({c} - {paren(r)})^2({(c - re_) ** 2 + im * im}) = {value}")
    s.answer(solution)
    return problem, solution, s.done()


@fn.pc_even_odd_function.ap_variant("ap_table_symmetry")
def _ap_even_odd_table():
    """AP 1.12-1.13: f even and g odd, known only for x >= 0 from a table; a combination at a negative input."""
    xs = [0, 1, 2, 3]
    f = [random.randint(-9, 9) for _ in xs]
    g = [0] + [_nonzero(-9, 9) for _ in xs[1:]]
    a = random.choice([1, 2, 3])
    fa, ga = f[a], -g[a]
    if random.random() < 0.7:
        m, n = random.choice([1, 2, 3]), random.choice([1, -1, 2, -2, 3])
        expr = f"{'' if m == 1 else m}f(x) {'+' if n > 0 else '-'} {'' if abs(n) == 1 else abs(n)}g(x)"
        value = m * fa + n * ga
        work = rf"h({-a}) = {m}({fa}) + {paren(n)}({ga}) = {value}"
    else:
        expr = r"f(x)\,g(x)"
        value = fa * ga
        work = rf"h({-a}) = ({fa})({ga}) = {value}"
    problem = (
        f"The function $f$ is even and the function $g$ is odd. Selected values of $f$ and $g$ are given in the table. "
        f"Let $h(x) = {expr}$. What is the value of $h({-a})$? "
        f"${_grid([('x', xs), ('f(x)', f), ('g(x)', g)])}$"
    )
    solution = f"{value}"
    s = Steps()
    s.step("An even function satisfies $f(-x) = f(x)$, and an odd function satisfies $g(-x) = -g(x)$.")
    s.step(f"Use the table values at $x = {a}$.", rf"f({-a}) = f({a}) = {fa}, \quad g({-a}) = -g({a}) = {ga}")
    s.step("Substitute into $h$.", work)
    s.answer(solution)
    return problem, solution, s.done()


@fn.pc_function_transformation.ap_variant("ap_table_value")
def _ap_transformation_table_value():
    """AP 1.12: g(x) = a f(b(x - h)) + k with f known only from a table; evaluate g at an input."""
    xs = random.choice([[-2, -1, 0, 1, 2], [0, 1, 2, 3, 4], [-4, -2, 0, 2, 4]])
    ys = [random.randint(-8, 8) for _ in xs]
    a = random.choice([2, 3, -1, -2, -3])
    k = random.randint(-6, 6)
    b, h, u, c = Fraction(1, 2), 0, xs[0], Fraction(2 * xs[0])
    for _ in range(100):
        b = random.choice([2, -1, -2, Fraction(1, 2), 3])
        h = random.randint(-3, 3)
        u = random.choice(xs)
        c = Fraction(u) / b + h
        if c.denominator == 1:
            break
    else:
        b, h = Fraction(1, 2), random.randint(-3, 3)
        c = Fraction(u) / b + h
    c = int(c)
    fu = ys[xs.index(u)]
    value = a * fu + k
    inner = f"{fn._coef_tex(b)}({fn._minus('x', h)})" if h else f"{fn._coef_tex(b)}x"
    g_tex = rf"{fn._coef_tex(a)}f\left({inner}\right){_plus(k)}"
    problem = (
        f"Selected values of the function $f$ are given in the table. The function $g$ is defined by $g(x) = {g_tex}$. "
        f"What is the value of $g({c})$? ${fn._table(xs, ys)}$"
    )
    solution = f"{value}"
    s = Steps()
    s.step(f"Evaluate the input of $f$ first: substitute $x = {c}$.",
           rf"{_tex(b)}({c} - {paren(h)}) = {u}" if h else rf"{_tex(b)}({c}) = {u}")
    s.step(f"Read $f({u})$ from the table.", f"f({u}) = {fu}")
    s.step("Apply the vertical dilation, then the vertical translation.", rf"g({c}) = {a}({fu}){_plus(k)} = {value}")
    s.answer(solution)
    return problem, solution, s.done()


# ------------------------------ AP 2.1-2.6: sequences, exponential and modeling ------------------------------

@fn.pc_identify_model.ap_variant("ap_rates_pattern")
def _ap_identify_from_rates():
    """AP 2.5-2.6: the pattern in average rates over consecutive equal intervals picks the model type."""
    letter, what, units, time, unit = random.choice(_CONTEXTS)
    kind = random.choice(["linear", "quadratic", "exponential"])
    k = random.choice([1, 2, 5])
    if kind == "linear":
        rates = [_nonzero(-20, 20)] * 4
    elif kind == "quadratic":
        r1, e = random.randint(-20, 30), _nonzero(-6, 6)
        rates = [r1 + i * e for i in range(4)]
    else:
        q = random.choice([Fraction(2), Fraction(3), Fraction(1, 2), Fraction(3, 2), Fraction(2, 3)])
        r1 = _nonzero(-4, 4) * q.denominator ** 3
        rates = [int(r1 * q ** i) for i in range(4)]
    intervals = ", ".join(f"$[{i * k}, {(i + 1) * k}]$" for i in range(4))
    problem = (
        f"{what}, in {units}, is modeled by a function ${letter}$ of time $t$, in {time}. The average rates of change of "
        f"${letter}$ over the consecutive intervals {intervals} are ${rates[0]}$, ${rates[1]}$, ${rates[2]}$, and "
        f"${rates[3]}$ {units} per {unit}, respectively. Which type of function best models ${letter}$?"
    )
    forms = accept.choice(kind, ["linear", "quadratic", "exponential"])
    s = Steps()
    s.step("Over consecutive equal-length intervals: a linear function has a constant rate of change, a quadratic "
           "function's rates change by a constant amount, and an exponential function's rates change by a constant factor.")
    diffs = fn._diffs(rates)
    s.step("Compare consecutive rates by subtracting.", rf"\Delta:\ {fn._row(diffs)}")
    if kind == "exponential":
        ratio = Fraction(rates[1], rates[0])
        s.step("The differences are not constant, so check the ratios. Each rate is the previous one times the same factor.",
               r",\quad ".join(rf"\frac{{{rates[i + 1]}}}{{{rates[i]}}} = {_tex(ratio)}" for i in range(3)))
    elif kind == "quadratic":
        s.step("The rates change by the same nonzero amount each time.")
    else:
        s.step("The rate of change is the same on every interval.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@fn.pc_quadratic_model_predict.ap_variant("ap_model_average_rate")
def _ap_quadratic_average_rate():
    """AP Q2(b): fit the quadratic model to three data values, then its average rate of change on an interval."""
    context, f, v, sign = random.choice(fn._QUAD_CONTEXTS)
    inputs = sorted(random.sample(range(0, 9), 3))
    pairs = [(t1, t2) for t1 in range(0, 10) for t2 in range(t1 + 1, 10) if not (t1 in inputs and t2 in inputs)]
    t1, t2 = random.choice(pairs)
    for _ in range(200):
        a = random.randint(1, 3) * (sign or random.choice([1, -1]))
        b = random.randint(-12, 12)
        c = random.randint(0, 40)
        values = [a * t * t + b * t + c for t in inputs + [t1, t2]]
        if min(values) >= 1:
            break
    else:
        a, b, c = 1, 0, 1
        values = [a * t * t + b * t + c for t in inputs + [t1, t2]]
    ys, y1, y2 = values[:3], values[3], values[4]
    rate = Fraction(y2 - y1, t2 - t1)
    problem = (
        f"{context} is modeled by a quadratic function ${f}({v})$. The table shows three data values. "
        f"Use the model to find the average rate of change of ${f}$ over the interval ${t1} \\le {v} \\le {t2}$. "
        f"${fn._table(inputs, ys, v, f'{f}({v})')}$"
    )
    solution = frac_from(rate)
    s = Steps()
    s.substitute(r",\quad ".join(f"{y} = a({t})^2 + b({t}) + c" for t, y in zip(inputs, ys)),
                 text=f"Write ${f}({v}) = a{v}^2 + b{v} + c$ and substitute each data value.")
    s.step("Solve the system (subtract pairs of equations to eliminate $c$).", rf"a = {a},\quad b = {b},\quad c = {c}")
    s.step("Evaluate the model at both ends of the interval.", rf"{f}({t1}) = {y1}, \quad {f}({t2}) = {y2}")
    s.step("Divide the change in output by the change in input.", rf"\frac{{{y2} - {paren(y1)}}}{{{t2} - {t1}}} = {solution}")
    s.answer(solution)
    return problem, solution, s.done()


@fn.pc_quadratic_model_predict.ap_variant("ap_secant_estimate")
def _ap_quadratic_secant_estimate():
    """AP Q2(B)(i)(ii): from three data values, the average rate of change over the whole data interval (the secant
    line through the first and last points) estimates the quantity at an intermediate time."""
    context, f, v, sign = random.choice(fn._QUAD_CONTEXTS)
    for _ in range(200):
        t0 = random.randint(0, 3)
        t2 = t0 + random.randint(4, 10)
        t1 = random.randint(t0 + 1, t2 - 1)
        target = random.choice([t for t in range(t0 + 1, t2) if t != t1])
        a = random.randint(1, 3) * (sign or random.choice([1, -1]))
        b = random.randint(-12, 12)
        c = random.randint(0, 40)
        # Data only roughly follow a model, so nudge the values off the exact quadratic.
        ys = [a * t * t + b * t + c + random.randint(-3, 3) for t in (t0, t1, t2)]
        if min(ys) >= 1 and ys[2] != ys[0]:
            break
    else:
        t0, t1, t2, target, ys = 0, 2, 4, 3, [5, 9, 21]
    y0, y1, y2 = ys
    rate = Fraction(y2 - y0, t2 - t0)
    estimate = y0 + rate * (target - t0)
    problem = (
        f"{context} is modeled by a quadratic function ${f}({v})$. The table gives three data values. "
        f"${fn._table([t0, t1, t2], ys, v, f'{f}({v})')}$ Use the average rate of change of ${f}$ over the interval "
        f"${t0} \\le {v} \\le {t2}$, found from the data, to estimate ${f}({target})$. That is, use the line through the "
        f"first and last data points, not the quadratic model. If your answer is not an integer, round it to the nearest "
        f"thousandth."
    )
    solution = num(estimate)
    s = Steps()
    s.step(f"The average rate of change over ${t0} \\le {v} \\le {t2}$ uses the first and last data values.",
           rf"\frac{{{f}({t2}) - {f}({t0})}}{{{t2} - {t0}}} = \frac{{{y2} - {y0}}}{{{t2 - t0}}} = {_tex(rate)}")
    shift = v if t0 == 0 else f"({v} - {t0})"
    s.step(f"The secant line through $({t0}, {y0})$ with this slope is the estimate.",
           rf"{f}({v}) \approx {y0} + {paren(_tex(rate))}{shift}")
    s.substitute(rf"{f}({target}) \approx {y0} + {paren(_tex(rate))}({target - t0}) = {_tex(estimate)}",
                 text=f"Substitute ${v} = {target}$.")
    s.answer(solution, lead="The answer is" if Fraction(solution) == estimate else _ROUNDED)
    return problem, solution, s.done()


_EXP_CONTEXTS = [
    ("P", "The number of bacteria in a culture, in thousands,", "hours", True),
    ("N", "The number of users of an app, in thousands,", "months", True),
    ("V", "The value of a car, in thousands of dollars,", "years", False),
    ("A", "The amount of a medication in a patient's bloodstream, in milligrams,", "hours", False),
]


@fn.pc_exponential_from_two_points.ap_variant("ap_predict_from_two_values")
def _ap_exponential_predict():
    """AP 2.5 Q2: two model values give b^(gap); predict a later value (calculator active)."""
    letter, what, time, growth = random.choice(_EXP_CONTEXTS)
    for _ in range(100):
        t1 = random.randint(0, 3)
        gap = random.choice([2, 3, 4])
        t2, t3 = t1 + gap, t1 + gap + random.randint(1, 5)
        base = random.uniform(1.08, 1.6) if growth else random.uniform(0.6, 0.93)
        start = random.uniform(5, 60)
        v1 = Fraction(round(start * base ** t1 * 10), 10)
        v2 = Fraction(round(start * base ** t2 * 10), 10)
        if v1 >= 1 and v2 >= 1 and v1 != v2 and (v2 > v1) == growth:
            break
    value = float(v2) * (float(v2) / float(v1)) ** ((t3 - t2) / gap)
    solution = num(value)
    problem = (
        f"{what} is modeled by the function ${letter}(t) = ab^t$, where $t$ is measured in {time} and $0 \\le t \\le {t3 + 2}$. "
        f"It is known that ${letter}({t1}) = {num(v1)}$ and ${letter}({t2}) = {num(v2)}$. Use the model to predict "
        f"${letter}({t3})$. {_ROUND}"
    )
    s = Steps()
    s.step(f"Divide the two values: the factor $a$ cancels, leaving $b^{{{gap}}}$.",
           rf"\frac{{{letter}({t2})}}{{{letter}({t1})}} = b^{{{gap}}} = \frac{{{num(v2)}}}{{{num(v1)}}}")
    s.step(f"From $t = {t2}$ to $t = {t3}$ the model is multiplied by $b^{{{t3 - t2}}}$.",
           rf"{letter}({t3}) = {letter}({t2})\, b^{{{t3 - t2}}} = {num(v2)}\left(\frac{{{num(v2)}}}{{{num(v1)}}}\right)^{{{t3 - t2}/{gap}}}")
    s.step("Evaluate with a calculator.", rf"{letter}({t3}) \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


@fn.pc_rewrite_exponential.ap_variant("ap_combined_rewrite")
def _ap_rewrite_combined():
    """AP 2.3 Q4: rewrite c·B^((x + h)/n) as a·b^x, using a power of a power and translation-as-dilation."""
    r, n = random.choice([(2, 2), (2, 3), (3, 2), (3, 3), (5, 2)])
    big = r ** n
    h = _nonzero(-3, 3)
    c = random.randint(1, 9)
    a = c * Fraction(r) ** h
    lead = "" if c == 1 else rf"{c} \cdot "
    problem = (
        f"The function $g$ is given by $g(x) = {lead}{big}^{{\\frac{{{fn._minus('x', -h)}}}{{{n}}}}}$. The function $g$ "
        f"can also be written as $g(x) = a \\cdot b^x$, where $a$ and $b$ are constants. What is the value of $a$? "
        f"{_FRACTION_HINT}"
    )
    solution = frac_from(a)
    s = Steps()
    s.step(f"Write ${big}$ as a power of ${r}$ and multiply the exponents.",
           rf"{big}^{{\frac{{{fn._minus('x', -h)}}}{{{n}}}}} = \left({r}^{{{n}}}\right)^{{\frac{{{fn._minus('x', -h)}}}{{{n}}}}} = "
           rf"{r}^{{{fn._minus('x', -h)}}}")
    s.step("A horizontal translation of an exponential is a vertical dilation: split the exponent with the product rule.",
           rf"{r}^{{{fn._minus('x', -h)}}} = {r}^{{{h}}} \cdot {r}^x = {_tex(Fraction(r) ** h)} \cdot {r}^x")
    s.step(f"Multiply by ${c}$.", rf"g(x) = {_tex(a)} \cdot {r}^x, \quad a = {_tex(a)}")
    s.answer(solution)
    return problem, solution, s.done()


@fn.pc_residual.ap_variant("ap_over_under")
def _ap_residual_over_under():
    """AP 2.6 Q2(c): the sign of a residual tells whether the model over- or underestimates."""
    letter, what, units, time, _ = random.choice(_CONTEXTS[1:2] + _CONTEXTS[3:])
    ts = [0, 1, 2, 3, 4]
    t_ask = random.choice(ts[1:])
    for _ in range(100):
        if random.random() < 0.5:
            m, b = Fraction(random.randint(15, 60), 10), Fraction(random.randint(100, 400), 10)
            model = rf"{num(b)} + {num(m)}t"
            pred = lambda t: float(b + m * t)  # noqa: E731
            pred_tex = rf"{num(b)} + {num(m)}({t_ask})"
        else:
            a0, g = random.randint(20, 90), Fraction(random.randint(105, 135), 100)
            model = rf"{a0}({num(g)})^t"
            pred = lambda t: a0 * float(g) ** t  # noqa: E731
            pred_tex = rf"{a0}({num(g)})^{{{t_ask}}}"
        actual = [Fraction(round(pred(t) * (1 + random.choice([1, -1]) * random.uniform(0.03, 0.1)) * 10), 10) for t in ts]
        residual = float(actual[t_ask]) - pred(t_ask)
        if abs(residual) >= 0.3:
            break
    under = residual > 0
    forms = accept.choice("underestimate" if under else "overestimate", ["overestimate", "underestimate"],
                          "underestimates" if under else "overestimates")
    problem = (
        f"{what}, in {units}, at selected times $t$, in {time}, is given in the table. The data are modeled by "
        f"$\\hat{{y}} = {model}$. Does the model overestimate or underestimate the actual value at $t = {t_ask}$? "
        f"${fn._table(ts, actual, 't', letter)}$"
    )
    s = Steps()
    s.step(f"Evaluate the model at $t = {t_ask}$.", rf"\hat{{y}} = {pred_tex} \approx {num(pred(t_ask))}")
    s.formula("The residual", rf"\text{{actual}} - \text{{predicted}} = {num(actual[t_ask])} - {num(pred(t_ask))} "
                              rf"\approx {num(residual)}")
    s.step(f"The residual is {'positive' if under else 'negative'}: the actual value is "
           f"{'above' if under else 'below'} the model's prediction, so the model {forms[0]}s it.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


_INVERSE_CONTEXTS = [
    ("M", "The mass of a radioactive sample, in grams,", "days", "mass", "grams", False),
    ("N", "The number of users of an app, in thousands,", "months", "number of users", "thousand", True),
    ("C", "The concentration of a medication in the blood, in milligrams per liter,", "hours", "concentration",
     "milligrams per liter", False),
]


@fn.pc_inverse_exponential.ap_variant("ap_inverse_in_context")
def _ap_inverse_exponential_context():
    """AP 2.7-2.9: the inverse of an exponential model gives the time for an output (calculator active)."""
    letter, what, time, quantity, units, growth = random.choice(_INVERSE_CONTEXTS)
    for _ in range(200):
        a = random.choice(range(100, 901, 50)) if not growth else random.randint(5, 40)
        b = Fraction(random.choice([105, 108, 112, 115, 120, 125]) if growth else random.choice([80, 85, 88, 90, 92, 95]), 100)
        v = random.randint(int(a * 0.15) + 1, int(a * 0.85)) if not growth else random.randint(int(a * 1.3) + 1, a * 6)
        t = math.log(v / a) / math.log(float(b))
        if 0.5 < t < 30 and abs(t - round(t)) > 0.01:
            break
    solution = num(t)
    problem = (
        f"{what} $t$ {time} after it is first measured is modeled by ${letter}(t) = {a}({num(b)})^t$. The inverse function "
        f"${letter}^{{-1}}$ gives the time $t$, in {time}, at which the {quantity} is a given amount. What is the value "
        f"of ${letter}^{{-1}}({v})$? {_ROUND}"
    )
    s = Steps()
    s.step(f"${letter}^{{-1}}({v})$ is the input $t$ with ${letter}(t) = {v}$.", rf"{a}({num(b)})^t = {v}")
    s.step(f"Divide by ${a}$, then take the natural log of both sides.",
           rf"t\ln({num(b)}) = \ln\left(\frac{{{v}}}{{{a}}}\right)")
    s.step("Divide.", rf"t = \frac{{\ln({v}/{a})}}{{\ln {num(b)}}} \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


# ------------------------------ AP 2.7-2.15: logarithmic functions and models ------------------------------

@fn.pc_log_function_features.ap_variant("ap_behavior")
def _ap_log_behavior():
    """AP 2.12: increasing/decreasing and concavity of a transformed logarithm on its domain."""
    base = random.choice([2, 3, 5, 10, "e"])
    a = random.choice([1, 2, 3, -1, -2, -3])
    s_ = random.choice([1, -1])
    h, k = random.randint(-5, 5), random.randint(-5, 5)
    if s_ == 1:
        arg = fn._minus("x", h)
    else:
        arg = f"{h} - x" if h else "-x"
    log = r"\ln" if base == "e" else rf"\log_{{{base}}}"
    problem = (
        f"Let $f(x) = {fn._coef_tex(a)}{log}({arg}){_plus(k)}$. On its domain, is $f$ increasing or decreasing, and is "
        "the graph of $f$ concave up or concave down?"
    )
    increasing, concave_up = a * s_ > 0, a < 0
    forms = accept.choice(_behavior(increasing, concave_up), _BEHAVIOR)
    s = Steps()
    s.step(f"With base {'$e$' if base == 'e' else f'${base}$'} greater than $1$, $y = {log} u$ is increasing and "
           "concave down.")
    if s_ == -1:
        s.step(f"The input ${arg}$ reflects the graph over a vertical line: that reverses increasing and decreasing but "
               f"keeps the concavity. The domain is $x < {h}$.")
    else:
        s.step((f"The input ${arg}$ only translates the graph horizontally." if h else "The input is just $x$.")
               + f" The domain is $x > {h}$.")
    if a < 0:
        s.step(f"The factor ${a}$ reflects the graph over a horizontal line, reversing both the direction and the concavity.")
    else:
        s.step(f"The positive factor ${a}$ and the vertical translation change neither the direction nor the concavity.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# (r, s): x^2 = k(x + c) has roots r > 0 and s < 0, with k = r + s >= 2 and c = -rs / k a whole number.
_POWER_QUOTIENT = [(r, s_, r + s_, -r * s_ // (r + s_)) for r in range(2, 13) for s_ in range(-12, 0)
                   if r + s_ >= 2 and (-r * s_) % (r + s_) == 0]


@fn.pc_solve_log_equation.ap_variant("ap_power_quotient")
def _ap_log_power_quotient():
    """AP 2.13 Q4: 2 log x - log(x + c) = log k by the power and quotient rules, rejecting the extraneous root."""
    r, neg, k, c = random.choice(_POWER_QUOTIENT)
    base = random.choice(["e", "e", 2, 3, 10])
    log = r"\ln" if base == "e" else rf"\log_{{{base}}}"
    problem = (
        f"The function $f$ is given by $f(x) = 2{log} x - {log}(x + {c})$. What value of $x$ satisfies "
        f"$f(x) = {log} {k}$?"
    )
    solution = f"{r}"
    s = Steps()
    s.step("Use the power rule, then the quotient rule, to write the left side as one logarithm.",
           rf"2{log} x - {log}(x + {c}) = {log}\left(\frac{{x^2}}{{x + {c}}}\right) = {log} {k}")
    s.step("Logarithms are one-to-one, so the arguments are equal. Clear the fraction.",
           rf"x^2 = {k}(x + {c}) \Rightarrow x^2 - {k}x - {k * c} = 0")
    s.step("Factor.", rf"(x - {r})(x + {-neg}) = 0 \Rightarrow x = {r} \text{{ or }} x = {neg}")
    s.step(f"$x = {neg}$ is not in the domain of ${log} x$, so it is extraneous.", f"x = {r}")
    s.answer(solution)
    return problem, solution, s.done()


_THRESHOLD_CONTEXTS = [
    ("P", "The population of a city, in thousands,", "years", True),
    ("B", "The balance of a savings account, in dollars,", "years", True),
    ("C", "The concentration of a drug in a patient's blood, in milligrams per liter,", "hours", False),
    ("T", "The temperature difference between a cooling drink and the room, in degrees Celsius,", "minutes", False),
]


@fn.pc_exp_log_inequality.ap_variant("ap_model_threshold")
def _ap_exp_inequality_model():
    """AP 2.13: when an exponential model is above or below a threshold, solved with logarithms (calculator active)."""
    letter, what, time, growth = random.choice(_THRESHOLD_CONTEXTS)
    for _ in range(200):
        a = random.randint(20, 90) if letter != "B" else random.choice(range(500, 5001, 250))
        if random.random() < 0.5:
            rate = Fraction(random.randint(2, 25), 100) * (1 if growth else -1)
            model = rf"{a}e^{{{num(rate)}t}}"
            log_k, log_k_tex = float(rate), num(rate)
        else:
            b = Fraction(random.randint(103, 125), 100) if growth else Fraction(random.randint(75, 97), 100)
            model = rf"{a}({num(b)})^t"
            log_k, log_k_tex = math.log(float(b)), rf"\ln {num(b)}"
        target = random.randint(int(a * 1.2) + 1, a * 4) if growth else random.randint(max(1, a // 5), int(a * 0.8))
        t_star = math.log(target / a) / log_k
        if 0.5 < t_star < 40 and abs(t_star - round(t_star)) > 0.002:
            break
    above = random.random() < 0.5
    rel = ">" if above else "<"
    t_text = num(t_star)
    if above == growth:
        forms = accept.interval(t_text, None, var="t")
        solution = f"t > {t_text}"
    else:
        forms = accept.interval(0, t_text, lo_closed=True, var="t")
        solution = forms[0]
    problem = (
        f"{what} $t$ {time} after it is first measured is modeled by ${letter}(t) = {model}$ for $t \\ge 0$. For what values "
        f"of $t$ is ${letter}(t) {rel} {target}$? Give your answer as an inequality in $t$, such as t > 2.5 or 0 <= t < 2.5, "
        "rounding to the nearest thousandth."
    )
    s = Steps()
    s.step(f"Divide by ${a}$.", rf"{model.replace(str(a), '', 1)} {rel} \frac{{{target}}}{{{a}}}")
    flips = log_k < 0
    s.step("Take the natural log of both sides (it is increasing, so the inequality keeps its direction), then divide "
           + ("by the negative number " if flips else "by ") + f"${log_k_tex}$" + (", which flips the inequality." if flips else "."),
           rf"t {'<' if (above == flips) else '>'} \frac{{\ln({target}/{a})}}{{{log_k_tex}}} \approx {t_text}")
    if above != growth:
        s.step("The model is only defined for $t \\ge 0$, so include that bound.")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done(), forms


_LOG_MODEL_CONTEXTS = [
    ("H", "The height of a plant, in centimeters,", "weeks after it is planted", "weeks", "centimeters per week"),
    ("W", "The number of words, in hundreds, that a student of a new language knows", "weeks after the course starts",
     "weeks", "hundred words per week"),
    ("S", "The speed of a download, in megabytes per second,", "seconds after it starts", "seconds",
     "megabytes per second per second"),
]


@fn.pc_log_model_context.ap_variant("ap_log_model")
def _ap_log_model_context():
    """AP 2.14: a logarithmic model a + b ln(t + 1): when it reaches a value, or its average rate of change."""
    letter, what, after, time, rate_units = random.choice(_LOG_MODEL_CONTEXTS)
    a, b = Fraction(random.randint(20, 100), 10), Fraction(random.randint(15, 60), 10)
    model = rf"{num(a)} + {num(b)}\ln(t + 1)"
    H = lambda t: float(a) + float(b) * math.log(t + 1)  # noqa: E731
    problem_head = f"{what} $t$ {after} is modeled by ${letter}(t) = {model}$ for $0 \\le t \\le 20$."
    s = Steps()
    if random.random() < 0.5:
        for _ in range(100):
            v = Fraction(random.randint(math.ceil(H(1) * 10), math.floor(H(19) * 10)), 10)
            t = math.exp(float((v - a) / b)) - 1
            if abs(t - round(t)) > 0.002:
                break
        solution = num(t)
        problem = f"{problem_head} At what time $t$ does ${letter}(t) = {num(v)}$? {_ROUND}"
        s.step("Set the model equal to the value and isolate the logarithm.",
               rf"\ln(t + 1) = \frac{{{num(v)} - {num(a)}}}{{{num(b)}}} = {_tex((v - a) / b)}")
        s.step("Rewrite in exponential form and solve for $t$.",
               rf"t = e^{{{_tex((v - a) / b)}}} - 1 \approx {solution}")
    else:
        t1 = random.randint(0, 10)
        t2 = random.randint(t1 + 2, 20)
        rate = float(b) * (math.log(t2 + 1) - math.log(t1 + 1)) / (t2 - t1)
        solution = num(rate)
        problem = (f"{problem_head} What is the average rate of change of ${letter}$ over the interval "
                   f"${t1} \\le t \\le {t2}$, in {rate_units}? {_ROUND}")
        s.formula("The average rate of change", rf"\frac{{{letter}({t2}) - {letter}({t1})}}{{{t2} - {t1}}}")
        s.step("The constant term cancels in the difference.",
               rf"{letter}({t2}) - {letter}({t1}) = {num(b)}\left(\ln {t2 + 1} - \ln {t1 + 1}\right)")
        s.step("Divide by the length of the interval.",
               rf"\frac{{{num(b)}(\ln {t2 + 1} - \ln {t1 + 1})}}{{{t2 - t1}}} \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


@fn.pc_semilog_model.ap_variant("ap_two_points")
def _ap_semilog_two_points():
    """AP 2.15: two points on a semi-log plot's line give the exponential model's a or b."""
    use_ln = random.random() < 0.5
    log_tex = r"\ln y" if use_ln else r"\log_{10} y"
    m = Fraction(_nonzero(-40, 40), 100)
    c = Fraction(random.randint(50, 400) if use_ln else random.randint(30, 300), 100)
    x1 = random.randint(0, 3)
    x2 = x1 + random.randint(2, 6)
    y1, y2 = c + m * x1, c + m * x2
    ask_a = random.random() < 0.5
    base = math.e if use_ln else 10
    value = base ** float(c if ask_a else m)
    solution = num(value)
    power = "e" if use_ln else "10"
    problem = (
        f"A data set is modeled by $y = a \\cdot b^x$. When the data are graphed with ${log_tex}$ on the vertical axis and "
        f"$x$ on the horizontal axis, they lie on the line through $({x1}, {num(y1)})$ and $({x2}, {num(y2)})$. What is the "
        f"value of ${'a' if ask_a else 'b'}$? {_ROUND}"
    )
    s = Steps()
    s.step("Find the slope of the line.", rf"m = \frac{{{num(y2)} - {paren(num(y1))}}}{{{x2} - {x1}}} = {num(m)}")
    s.step("Find the vertical intercept from one point.", rf"{num(y1)} - {paren(num(m))}({x1}) = {num(c)}")
    s.step(f"Taking ${log_tex[:-2]}$ of $y = a \\cdot b^x$ gives ${log_tex} = {log_tex[:-2]} a + ({log_tex[:-2]} b)x$, so "
           f"${log_tex[:-2]} a$ is the intercept and ${log_tex[:-2]} b$ is the slope.",
           rf"{'a' if ask_a else 'b'} = {power}^{{{num(c if ask_a else m)}}} \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


# ------------------------------ AP 3.1-3.10: periodic and trigonometric functions ------------------------------

@tr.pc_periodic_values.ap_variant("ap_piecewise_linear_period")
def _ap_periodic_piecewise_linear():
    """AP 3.1: a periodic function whose graph over one period is line segments through table points."""
    # Steps of 1, 2 or 4 keep every value on a segment a terminating decimal.
    period = random.choice([4, 8, 16])
    step = period // 4
    xs = [i * step for i in range(5)]
    ys = [random.randint(-8, 8) for _ in range(4)]
    ys.append(ys[0])
    j = random.randint(0, 3)
    q = Fraction(random.randint(1, 2 * step - 1), 2)
    n = random.choice([random.randint(2, 9), random.randint(2, 9), -random.randint(1, 6)])
    x = n * period + j * step + q
    value = ys[j] + (ys[j + 1] - ys[j]) * q / step
    problem = (
        f"The function $f$ is periodic with period ${period}$. On the interval $0 \\le x \\le {period}$, the graph of $f$ "
        f"consists of the line segments connecting consecutive points in the table. What is the value of $f({num(x)})$? "
        f"{_DECIMAL_HINT} ${fn._table(xs, ys)}$"
    )
    solution = num(value)
    shift = x - n * period
    s = Steps()
    s.step(f"A function with period ${period}$ repeats every ${period}$ units: add or subtract whole periods to land in "
           f"$[0, {period}]$.", rf"f({num(x)}) = f({num(x)} - ({n})({period})) = f({num(shift)})")
    s.step(f"${num(shift)}$ is between ${xs[j]}$ and ${xs[j + 1]}$, so use the segment from $({xs[j]}, {ys[j]})$ to "
           f"$({xs[j + 1]}, {ys[j + 1]})$.",
           rf"\text{{slope}} = \frac{{{ys[j + 1]} - {paren(ys[j])}}}{{{step}}} = {_tex(Fraction(ys[j + 1] - ys[j], step))}")
    s.step("Move along the segment from its left end.",
           rf"f({num(shift)}) = {ys[j]} + {paren(_tex(Fraction(ys[j + 1] - ys[j], step)))}({num(q)}) = {solution}")
    s.answer(solution)
    return problem, solution, s.done()


_WHEEL_CONTEXTS = [
    ("h", "The height above the ground of a seat on a Ferris wheel", "height", "feet", "seconds", 5, 40),
    ("d", "The depth of the water at a pier", "depth", "feet", "hours", 3, 8),
    ("h", "The height above a river of a point on a water wheel", "height", "feet", "seconds", 2, 12),
]


@tr.pc_sinusoidal_model.ap_variant("ap_max_min_times")
def _ap_sinusoidal_max_min():
    """AP 3.7 Q3(a): a sinusoid built from a maximum and the next minimum; its value at a later time."""
    letter, thing, quantity, units, time, half_lo, half_hi = random.choice(_WHEEL_CONTEXTS)
    low = random.randint(1, 10)
    high = low + 2 * random.randint(3, 30)
    half = random.randint(half_lo, half_hi)
    t_max = random.randint(0, half - 1)
    period = 2 * half
    t_min = t_max + half
    for _ in range(100):
        t = random.randint(t_min + 1, t_max + 2 * period)
        if (t - t_max) * 2 % half:
            break
    mid, amp = Fraction(high + low, 2), Fraction(high - low, 2)
    value = float(mid) + float(amp) * math.cos(2 * math.pi * (t - t_max) / period)
    solution = num(value)
    problem = (
        f"{thing}, ${letter}(t)$, in {units}, is a sinusoidal function of the time $t$, in {time}. At $t = {t_max}$ the {quantity} reaches its maximum of ${high}$ {units}, and it first reaches its minimum "
        f"of ${low}$ {units} after that at $t = {t_min}$. What is the value of ${letter}({t})$? {_ROUND}"
    )
    s = Steps()
    s.step("The midline is halfway between the maximum and minimum, and the amplitude is half their difference.",
           rf"D = \frac{{{high} + {low}}}{{2}} = {num(mid)}, \quad A = \frac{{{high} - {low}}}{{2}} = {num(amp)}")
    s.step("A maximum to the next minimum is half a period.", rf"\text{{period}} = 2({t_min} - {t_max}) = {period}")
    s.step(f"Starting at a maximum, use cosine shifted to $t = {t_max}$.",
           rf"{letter}(t) = {num(mid)} + {num(amp)}\cos\left(\frac{{2\pi}}{{{period}}}(t - {t_max})\right)")
    s.step(f"Evaluate at $t = {t}$, with the calculator in radian mode.",
           rf"{letter}({t}) = {num(mid)} + {num(amp)}\cos\left(\frac{{2\pi({t - t_max})}}{{{period}}}\right) \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


# Contexts for "find the constants" items. Rotations state a period ("one full rotation every T seconds"),
# vibrations a frequency ("N times per second"). (letter, scene, the object, what h measures, units, kind,
# phrase for its center/rest level, sign rule or None, up word, down word)
_CONSTANT_CONTEXTS = [
    ("h", "A windmill's blades turn at a constant rate.", "a point on the tip of one blade",
     "the height of the point above the ground", "feet", "rotation", "level with the hub", None, "upward", "downward"),
    ("p", "A riverboat is pushed by a paddle wheel that turns at a constant rate; the bottom of the wheel is under water.",
     "the tip of one paddle", "the height of the paddle tip above the water's surface", "feet", "rotation",
     "level with the wheel's axle", "Negative values of $p(t)$ mean the tip is below the surface.", "upward", "downward"),
    ("s", "The cone of a loudspeaker vibrates back and forth while it plays a steady tone.", "the center of the cone",
     "how far the center of the cone is from its resting position", "millimeters", "vibration", "at its resting position",
     "Positive values of $s(t)$ mean the cone is forward of its resting position; negative values mean it is behind it.",
     "forward", "backward"),
    ("w", "A hummingbird hovers in place, beating its wings up and down.", "the tip of one wing",
     "the height of the wingtip relative to its level position", "centimeters", "vibration", "at its level position",
     "Positive values of $w(t)$ mean the wingtip is above its level position; negative values mean it is below.",
     "upward", "downward"),
]


@tr.pc_sinusoidal_model.ap_variant("ap_find_constants")
def _ap_sinusoidal_find_constants():
    """AP Q3(B): a periodic motion described in words; one constant of h(t) = a sin(b(t + c)) + d, given exactly."""
    letter, scene, thing, measures, units, kind, center, sign_rule, up, down = random.choice(_CONSTANT_CONTEXTS)
    if kind == "rotation":
        radius = random.randint(6, 10) if letter == "p" else random.randint(10, 25)
        mid = random.randint(2, 5) if letter == "p" else random.randint(30, 60)
        period = random.choice([3, 4, 5, 6, 8, 9, 10, 12, 15, 20])
        b = Fraction(2, period)                 # b / pi
        timing = f"The wheel makes one full rotation every ${period}$ seconds." if letter == "p" else \
            f"Each blade makes one full rotation every ${period}$ seconds."
        size = (f"{measures[0].upper()}{measures[1:]} is greatest at ${mid + radius}$ {units} and least at "
                f"${mid - radius}$ {units}.")
        ask = random.choice(["b", "b", "d", "a"])
    else:
        radius = random.randint(2, 9)
        mid = 0
        freq = random.choice([40, 50, 60, 75, 80]) if letter == "w" else random.choice([50, 60, 100, 120, 150, 200, 250])
        b = Fraction(2 * freq)
        timing = f"This motion repeats ${freq}$ times per second."
        size = f"At its farthest, {thing} is ${radius}$ {units} from its {'resting' if letter == 's' else 'level'} position."
        ask = random.choice(["b", "b", "a"])
    if ask == "a":
        start = random.choice([1, 3])
    else:
        start = random.randint(0, 3)
    start_text = {0: "at its highest point" if up == "upward" else "at its farthest forward position",
                  2: "at its lowest point" if up == "upward" else "at its farthest backward position",
                  1: f"{center} and moving {down}", 3: f"{center} and moving {up}"}[start]
    sign_sentence = f" {sign_rule}" if sign_rule else ""
    form = rf"{letter}(t) = a\sin(b(t + c)) + d"
    if ask == "b":
        where = "where $a$, $b$, $c$ and $d$ are constants and $b > 0$"
        question = "What is the value of $b$? Give an exact answer in terms of pi."
    elif ask == "d":
        where = "where $a$, $b$, $c$ and $d$ are constants and $b > 0$"
        question = "What is the value of $d$?"
    else:
        where = "where $a$, $b$ and $d$ are constants, $b > 0$, and $c = 0$"
        question = "What is the value of $a$?"
    problem = (
        f"{scene} At time $t = 0$ seconds, {thing} is {start_text}. {size} {timing} The sinusoidal function ${letter}$ "
        f"models {measures}, in {units}, as a function of time $t$ in seconds.{sign_sentence} The function can be written "
        f"as ${form}$, {where}. {question}"
    )
    high, low = mid + radius, mid - radius
    s = Steps()
    if ask == "b":
        b_tex = pi_tex(b)
        if kind == "rotation":
            s.step("One full rotation is one period.", rf"\text{{period}} = {period}")
            s.step(r"For $\sin(b(t + c))$ the period is $\frac{2\pi}{b}$, so $b = \frac{2\pi}{\text{period}}$.",
                   rf"b = \frac{{2\pi}}{{{period}}}" + ("" if period % 2 else f" = {b_tex}"))
        else:
            s.step(f"The motion repeats ${freq}$ times per second, so one period lasts $\\frac{{1}}{{{freq}}}$ second.",
                   rf"\text{{period}} = \frac{{1}}{{{freq}}}")
            s.step(r"For $\sin(b(t + c))$ the period is $\frac{2\pi}{b}$, so $b = \frac{2\pi}{\text{period}}$.",
                   rf"b = 2\pi \cdot {freq} = {b_tex}")
        solution = _pi_answer(b)
        alternatives = [solution.replace("pi", "π"), *accept.exact(float(b) * math.pi)]
    elif ask == "d":
        s.step("The midline is halfway between the greatest and least values.",
               rf"d = \frac{{{high} + {paren(low)}}}{{2}} = {mid}")
        solution = str(mid)
        alternatives = []
    else:
        a = radius if start == 3 else -radius
        s.step("The amplitude is half the distance between the greatest and least values.",
               rf"|a| = \frac{{{high} - {paren(low)}}}{{2}} = {radius}")
        s.step(f"With $c = 0$, ${letter}(0) = d$, the midline value, and $a\\sin(bt)$ starts out "
               f"{'increasing' if a > 0 else 'decreasing'} exactly when $a$ is {'positive' if a > 0 else 'negative'}. "
               f"At $t = 0$, {thing} is moving {up if start == 3 else down}, so ${letter}$ is "
               f"{'increasing' if a > 0 else 'decreasing'}.", rf"a = {a}")
        solution = str(a)
        alternatives = []
    s.answer(solution)
    return problem, solution, s.done(), alternatives


def _pi_answer(fr):
    """A positive multiple of pi as typeable text: ``pi/2``, ``2pi/3``, ``300pi``."""
    fr = Fraction(fr)
    top = "pi" if fr.numerator == 1 else f"{fr.numerator}pi"
    return top if fr.denominator == 1 else f"{top}/{fr.denominator}"


@tr.pc_sinusoid_transformations.ap_variant("ap_table_transformed")
def _ap_sinusoid_from_table():
    """AP 3.6: f's period and range read from a table, then g(x) = A f(Bx) + K's period, maximum or minimum."""
    step = random.choice([1, 2, 3])
    period = 4 * step
    x0 = random.randint(0, 2)
    xs = [x0 + i * step for i in range(5)]
    mid, amp = random.randint(-4, 6), random.randint(1, 6)
    ys = [mid + amp, mid, mid - amp, mid, mid + amp]
    A = random.choice([1, 2, 3, -1, -2])
    B = random.choice([Fraction(2), Fraction(3), Fraction(1, 2), Fraction(1, 3)])
    K = random.randint(-5, 5)
    ask = random.choice(["period", "max", "min"])
    g_tex = rf"{fn._coef_tex(A)}f\left({fn._coef_tex(B)}x\right){_plus(K)}"
    top, bottom = sorted([A * (mid + amp) + K, A * (mid - amp) + K], reverse=True)
    if ask == "period":
        value, word = period / B, "period"
    else:
        value, word = (top if ask == "max" else bottom), ("maximum value" if ask == "max" else "minimum value")
    problem = (
        f"Selected values of the sinusoidal function $f$ are given in the table. The function $f$ has a relative maximum "
        f"at $x = {xs[0]}$, and its next relative minimum is at $x = {xs[2]}$. The function $g$ is given by $g(x) = {g_tex}$. "
        f"What is the {word} of $g$? {_FRACTION_HINT + ' ' if ask == 'period' else ''}${fn._table(xs, ys)}$"
    )
    solution = frac_from(value)
    s = Steps()
    if ask == "period":
        s.step("A maximum to the next minimum is half a period of $f$.", rf"\text{{period of }} f = 2({xs[2]} - {xs[0]}) = {period}")
        s.step(f"The horizontal dilation by a factor of ${_tex(1 / B)}$ multiplies the period by ${_tex(1 / B)}$; the "
               "vertical changes do not affect it.", rf"{period} \cdot {_tex(1 / B)} = {_tex(value)}")
    else:
        s.step("The table gives the maximum and minimum of $f$.", rf"\max f = {mid + amp}, \quad \min f = {mid - amp}")
        s.step(f"Apply the vertical dilation by ${A}$ and translation by ${K}$ to both"
               + (" (the negative factor swaps the maximum and minimum)." if A < 0 else "."),
               rf"{A}({mid + amp}){_plus(K)} = {A * (mid + amp) + K}, \quad {A}({mid - amp}){_plus(K)} = {A * (mid - amp) + K}")
    s.answer(solution)
    return problem, solution, s.done()


@tr.pc_tangent_features.ap_variant("ap_tangent_behavior")
def _ap_tangent_behavior():
    """AP 3.8: direction and concavity of A tan(B(theta - h)) + K between a center and an asymptote."""
    unit = angle_unit(RADIANS)
    at = lambda deg: angle_tex(deg, unit)  # noqa: E731
    A = _nonzero(-4, 4)
    B = random.choice([1, 2, 3])
    h = random.choice([-45, -30, -15, 0, 15, 30, 45])
    K = random.randint(-5, 5)
    center = h + random.randint(0, B) * 180 // B
    right = random.random() < 0.5
    quarter = 90 // B
    lo, hi = (center, center + quarter) if right else (center - quarter, center)
    if h:
        inner = rf"\theta {'-' if h > 0 else '+'} {at(abs(h))}"
        arg = rf"{B}\left({inner}\right)" if B != 1 else inner
    else:
        arg = rf"{B if B != 1 else ''}\theta"
    f_tex = rf"{_times_trig(A, r'\tan')}\left({arg}\right){_plus(K)}"
    problem = (
        f"Let $f(\\theta) = {f_tex}$, where $\\theta$ is in {unit}. On the interval ${at(lo)} < \\theta < {at(hi)}$, is $f$ "
        "increasing or decreasing, and is the graph of $f$ concave up or concave down?"
    )
    increasing, concave_up = A > 0, (A > 0) == right
    forms = accept.choice(_behavior(increasing, concave_up), _BEHAVIOR)
    s = Steps()
    u_lo, u_hi = B * (lo - h), B * (hi - h)
    s.step(f"Find the input $u = {arg}$ at the ends of the interval.", rf"u:\ {at(u_lo)} \to {at(u_hi)}")
    if right:
        like = (rf"$0 < u < {at(90)}$: from a zero of $\tan u$ up to an asymptote, where $\tan u$ is increasing and "
                "concave up")
    else:
        like = (rf"$-{at(90)} < u < 0$: from an asymptote up to a zero of $\tan u$, where $\tan u$ is increasing and "
                "concave down")
    s.step(f"$\\tan u$ has period ${at(180)}$, so this behaves like {like}.")
    s.step("The coefficient of $\\tan$ is positive, which keeps that behavior; the vertical translation doesn't change it."
           if A > 0 else f"The negative coefficient ${A}$ reflects the graph over a horizontal line, reversing both the "
                         "direction and the concavity.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


_RAY_TRIPLES = [(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (20, 21, 29)]


@tr.pc_reciprocal_trig_values.ap_variant("ap_terminal_ray")
def _ap_reciprocal_terminal_ray():
    """AP 3.12: csc, sec or cot from a point on the terminal ray (not on the unit circle)."""
    p, q, r = random.choice(_RAY_TRIPLES)
    if random.random() < 0.5:
        p, q = q, p
    k = random.choice([1, 1, 2])
    x, y, r = p * k * random.choice([1, -1]), q * k * random.choice([1, -1]), r * k
    name = random.choice(["csc", "sec", "cot"])
    value = {"csc": Fraction(r, y), "sec": Fraction(r, x), "cot": Fraction(x, y)}[name]
    problem = (
        f"In the $xy$-plane, the terminal ray of an angle $\\theta$ in standard position passes through the point "
        f"$({x}, {y})$. What is the value of $\\{name}\\theta$? {_FRACTION_HINT}"
    )
    solution = frac_from(value)
    s = Steps()
    s.step("The distance from the origin to the point is $r$.", rf"r = \sqrt{{({x})^2 + ({y})^2}} = {r}")
    ratio = {"csc": (r"\frac{r}{y}", r, y), "sec": (r"\frac{r}{x}", r, x), "cot": (r"\frac{x}{y}", x, y)}[name]
    partner = {"csc": "sin", "sec": "cos", "cot": "tan"}[name]
    s.step(f"$\\{name}\\theta$ is the reciprocal of $\\{partner}\\theta$.",
           rf"\{name}\theta = {ratio[0]} = \frac{{{ratio[1]}}}{{{ratio[2]}}} = {_tex(value)}")
    s.answer(solution)
    return problem, solution, s.done()


# (model, relation, threshold in amplitudes from the midline, solution arc in degrees of the argument)
_INEQUALITY_CASES = [
    ("sin", ">", Fraction(1, 2), (30, 150)), ("sin", "<", Fraction(-1, 2), (210, 330)),
    ("sin", ">", Fraction(0), (0, 180)), ("sin", "<", Fraction(0), (180, 360)),
    ("-cos", ">", Fraction(1, 2), (120, 240)), ("-cos", ">", Fraction(0), (90, 270)),
    ("cos", "<", Fraction(-1, 2), (120, 240)), ("cos", "<", Fraction(0), (90, 270)),
]
_PERIODIC_CONTEXTS = [
    ("T", "The temperature, in degrees Fahrenheit, in a city $t$ hours after midnight", 24),
    ("D", "The depth of the water, in feet, at a dock $t$ hours after midnight", 12),
    ("L", "The number of people, in hundreds, waiting in line at a theme park $t$ hours after it opens", 12),
]


@tr.pc_trig_inequality.ap_variant("ap_model_interval")
def _ap_trig_inequality_model():
    """AP 3.10 Q3: when a sinusoidal model exceeds (or stays below) a value, over one period."""
    letter, what, period = random.choice(_PERIODIC_CONTEXTS)
    func, rel, off, (d1, d2) = random.choice(_INEQUALITY_CASES)
    mid, amp = random.randint(8, 70), 2 * random.randint(2, 10)
    value = mid + off * amp
    arg = rf"\frac{{\pi t}}{{{period // 2}}}"
    trig = r"\sin" if func == "sin" else r"\cos"
    model = rf"{mid} {'-' if func == '-cos' else '+'} {amp}{trig}\left({arg}\right)"
    t1, t2 = Fraction(period * d1, 360), Fraction(period * d2, 360)
    forms = accept.interval(t1, t2, var="t")
    solution = f"{frac_from(t1)} < t < {frac_from(t2)}"
    problem = (
        f"{what} is modeled by ${letter}(t) = {model}$ for $0 \\le t \\le {period}$. On what interval of time is "
        f"${letter}(t) {rel} {frac_from(value)}$? Give your answer as an inequality such as 3 < t < 7."
    )
    sign = -1 if func == "-cos" else 1
    eff_rel = rel if sign > 0 else {">": "<", "<": ">"}[rel]
    bound = off * sign
    s = Steps()
    s.step(f"Subtract ${mid}$ and divide by ${sign * amp}$" + (" (flipping the inequality)." if sign < 0 else "."),
           rf"{trig}\left({arg}\right) {eff_rel} {_tex(bound)}")
    s.step(f"Let $u = {arg}$, which runs over one full cycle, $0 \\le u \\le 2\\pi$. The inequality holds for "
           f"${pi_tex(Fraction(d1, 180))} < u < {pi_tex(Fraction(d2, 180))}$.")
    s.step(f"Convert back to $t$ by multiplying by $\\frac{{{period // 2}}}{{\\pi}}$.",
           rf"{frac_from(t1)} < t < {frac_from(t2)}")
    s.answer(solution)
    return problem, solution, s.done(), forms


# ------------------------------ AP 3.11-3.15: polar functions ------------------------------

@tr.pc_polar_graph_features.ap_variant("ap_origin_angle")
def _ap_polar_origin_angle():
    """AP 3.14: the angle at which a limaçon with an inner loop passes through the origin (calculator active)."""
    unit = angle_unit(RADIANS)
    func = random.choice(["cos", "sin"])
    a = _nonzero(-5, 5)
    b = random.choice([v for v in range(-6, 7) if abs(v) > abs(a)])
    ratio = -a / b
    theta = math.acos(ratio) if func == "cos" else math.asin(ratio)
    lo, hi = (0, 180) if func == "cos" else (-90, 90)
    at = lambda deg: angle_tex(deg, unit)  # noqa: E731
    value = theta if unit == RADIANS else math.degrees(theta)
    solution = num(value)
    inverse = r"\cos^{-1}" if func == "cos" else r"\sin^{-1}"
    r_tex = _center_plus(a, b, rf"\{func}\theta")
    problem = (
        f"The graph of the polar function $r = {r_tex}$ passes through the origin for "
        f"exactly one value of $\\theta$ in the interval ${at(lo)} \\le \\theta \\le {at(hi)}$. What is that value of "
        f"$\\theta$, in {unit}? {_ROUND}"
    )
    s = Steps()
    s.step("The graph passes through the origin where $r = 0$.", rf"{r_tex} = 0 \Rightarrow \{func}\theta = {_tex(Fraction(-a, b))}")
    s.step(f"On ${at(lo)} \\le \\theta \\le {at(hi)}$, ${inverse}$ gives the only solution.",
           rf"\theta = {inverse}\left({_tex(Fraction(-a, b))}\right) \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


@tr.pc_polar_rate_of_change.ap_variant("ap_table_average_rate")
def _ap_polar_table_rate():
    """AP 3.15: average rate of change of r with respect to theta from a table of selected values."""
    step = random.choice([Fraction(1, 6), Fraction(1, 4)])
    thetas = [i * step for i in range(5)]
    rs = [Fraction(random.randint(5, 90), 10) for _ in thetas]
    i, j = sorted(random.sample(range(5), 2))
    rate = float(rs[j] - rs[i]) / (float(thetas[j] - thetas[i]) * math.pi)
    solution = num(rate)
    table = _grid([(r"\theta", [pi_tex(t) for t in thetas]), (r"f(\theta)", [num(v) for v in rs])])
    problem = (
        f"The polar function $r = f(\\theta)$ is defined for $0 \\le \\theta \\le {pi_tex(thetas[-1])}$. Selected values of "
        f"$f(\\theta)$ are given in the table. What is the average rate of change of $r$ with respect to $\\theta$ over the "
        f"interval ${pi_tex(thetas[i])} \\le \\theta \\le {pi_tex(thetas[j])}$? {_ROUND} "
        f"${table}$"
    )
    dt = thetas[j] - thetas[i]
    s = Steps()
    s.formula("The average rate of change of $r$ on $[\\theta_1, \\theta_2]$",
              r"\frac{f(\theta_2) - f(\theta_1)}{\theta_2 - \theta_1}")
    s.step("Read both values from the table and subtract.",
           rf"f\left({pi_tex(thetas[j])}\right) - f\left({pi_tex(thetas[i])}\right) = {num(rs[j])} - {num(rs[i])} = "
           rf"{num(rs[j] - rs[i])}, \quad {pi_tex(thetas[j])} - {pi_tex(thetas[i])} = {pi_tex(dt)}")
    s.step("Divide.", rf"\frac{{{num(rs[j] - rs[i])}}}{{{pi_tex(dt)}}} \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


# ------------------------------ AP 4.1-4.3: parametric functions ------------------------------

def _walk(n, lo, hi, step_lo, step_hi):
    """`n` integer positions: a start in [lo, hi], then steps in [step_lo, step_hi], never below 0 if starting at it."""
    values = [random.randint(lo, hi)]
    for _ in range(n - 1):
        values.append(values[-1] + random.randint(step_lo, step_hi))
        if lo >= 0 and values[-1] < 0:
            values[-1] = -values[-1]
    return values


_DIRECTION_OPTIONS =["right and up", "right and down", "left and up", "left and down"]


def _monotone_poly(t1, t2):
    """Coefficients (highest first) of a linear or quadratic in t that is monotonic on [t1, t2]."""
    for _ in range(100):
        if random.random() < 0.6:
            a, b, c = _nonzero(-3, 3), random.randint(-12, 12), random.randint(-6, 6)
            vertex = Fraction(-b, 2 * a)
            if vertex <= t1 or vertex >= t2:
                return [a, b, c]
        else:
            return [_nonzero(-5, 5), random.randint(-6, 6)]
    return [_nonzero(-5, 5), random.randint(-6, 6)]


def _monotone_reason(coeffs, t1, t2, var):
    if len(coeffs) == 2:
        return f"${var}(t)$ is linear with slope ${coeffs[0]}$"
    a, b = coeffs[0], coeffs[1]
    return (f"${var}(t)$ is a parabola opening {'up' if a > 0 else 'down'} with vertex at $t = {_tex(Fraction(-b, 2 * a))}$, "
            f"outside the interval")


@mx.pc_parametric_position.ap_variant("ap_direction_on_interval")
def _ap_parametric_direction():
    """AP 4.1: left/right from x(t) and up/down from y(t) on a time interval."""
    t1 = random.randint(0, 4)
    t2 = t1 + random.randint(1, 2)
    xc, yc = _monotone_poly(t1, t2), _monotone_poly(t1, t2)
    dx = mx._eval(xc, t2) - mx._eval(xc, t1)
    dy = mx._eval(yc, t2) - mx._eval(yc, t1)
    answer = f"{'right' if dx > 0 else 'left'} and {'up' if dy > 0 else 'down'}"
    forms = accept.choice(answer, _DIRECTION_OPTIONS)
    problem = (
        f"A particle moves in the $xy$-plane so that its position at time $t$ is $(x(t), y(t))$, where "
        f"$x(t) = {mx._poly(xc)}$ and $y(t) = {mx._poly(yc)}$. For ${t1} < t < {t2}$, is the particle moving to the left or "
        "to the right, and is it moving up or down?"
    )
    s = Steps()
    s.step("The particle moves right while $x(t)$ increases and up while $y(t)$ increases.")
    s.step(f"{_monotone_reason(xc, t1, t2, 'x')}, so it is monotonic on the interval.",
           rf"x({t1}) = {mx._eval(xc, t1)}, \quad x({t2}) = {mx._eval(xc, t2)}")
    s.step(f"{_monotone_reason(yc, t1, t2, 'y')}, so it is monotonic on the interval.",
           rf"y({t1}) = {mx._eval(yc, t1)}, \quad y({t2}) = {mx._eval(yc, t2)}")
    s.step(f"$x$ is {'increasing' if dx > 0 else 'decreasing'} and $y$ is {'increasing' if dy > 0 else 'decreasing'}.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@mx.pc_parametric_rate_of_change.ap_variant("ap_table_slope")
def _ap_parametric_table_slope():
    """AP 4.3: average rate of change of y with respect to x from a table of selected x(t), y(t)."""
    ts = [0, 1, 2, 3, 4]
    xs, ys = _walk(len(ts), -10, 10, 1, 9), _walk(len(ts), 5, 30, -6, 8)
    i, j = sorted(random.sample(range(5), 2))
    slope = Fraction(ys[j] - ys[i], xs[j] - xs[i])
    problem = (
        "A drone moves so that its position at time $t$ seconds is $(x(t), y(t))$, where $x(t)$ is its horizontal position "
        "and $y(t)$ is its height, both in meters. Selected values are given in the table. What is the average rate of "
        f"change of $y$ with respect to $x$ over the time interval ${ts[i]} \\le t \\le {ts[j]}$? {_FRACTION_HINT} "
        f"${_grid([('t', ts), ('x(t)', xs), ('y(t)', ys)])}$"
    )
    solution = frac_from(slope)
    s = Steps()
    s.formula("The average rate of change of $y$ with respect to $x$",
              rf"\frac{{\Delta y}}{{\Delta x}} = \frac{{y({ts[j]}) - y({ts[i]})}}{{x({ts[j]}) - x({ts[i]})}}")
    s.substitute(rf"\frac{{{ys[j]} - {paren(ys[i])}}}{{{xs[j]} - {paren(xs[i])}}} = \frac{{{ys[j] - ys[i]}}}{{{xs[j] - xs[i]}}}",
                 text="Read the values at both times from the table.")
    s.step("Simplify.", rf"\frac{{\Delta y}}{{\Delta x}} = {_tex(slope)}")
    s.answer(solution)
    return problem, solution, s.done()


@mx.pc_parametric_circle_line.ap_variant("ap_build_segment")
def _ap_build_segment():
    """AP 4.2: build the constant-speed parametrization of a segment over 0 <= t <= T, then a position."""
    T = random.choice([2, 3, 4, 5])
    x0, y0 = random.randint(-6, 6), random.randint(-6, 6)
    if random.random() < 0.7:
        dx, dy = T * _nonzero(-3, 3), T * random.randint(-3, 3)
    else:
        dx, dy = _nonzero(-9, 9), _nonzero(-9, 9)
    x1, y1 = x0 + dx, y0 + dy
    t = random.randint(1, T - 1)
    px, py = x0 + Fraction(dx * t, T), y0 + Fraction(dy * t, T)
    forms = accept.pair(px, py)
    problem = (
        f"A robot moves along a straight line at constant speed. It is at the point $({x0}, {y0})$ at time $t = 0$ "
        f"and at $({x1}, {y1})$ at time $t = {T}$ minutes. Where is the robot at time $t = {t}$? {_PAIR_HINT}"
    )
    s = Steps()
    s.step(f"At constant speed the robot covers the fraction $\\frac{{t}}{{{T}}}$ of the segment by time $t$.",
           rf"x(t) = {x0} + \frac{{{dx}}}{{{T}}}t, \quad y(t) = {y0} + \frac{{{dy}}}{{{T}}}t")
    s.step(f"Substitute $t = {t}$.", rf"x({t}) = {_tex(px)}, \quad y({t}) = {_tex(py)}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ------------------------------ AP 4.4-4.7: implicit curves and conics ------------------------------

@mx.pc_implicit_curve_points.ap_variant("ap_extreme_y")
def _ap_implicit_extreme_y():
    """AP 4.4: of the curve's points with a given x, the y-coordinate of the highest or lowest (calculator active)."""
    for _ in range(200):
        A, B, C = random.randint(1, 3), _nonzero(-3, 3), random.randint(1, 3)
        c = _nonzero(-3, 3)
        D = random.randint(4, 30)
        disc = (B * c) ** 2 - 4 * C * (A * c * c - D)
        if disc > 0 and math.isqrt(disc) ** 2 != disc:
            break
    greatest = random.random() < 0.5
    y = (-B * c + (1 if greatest else -1) * math.sqrt(disc)) / (2 * C)
    solution = num(y)
    curve = mx._combo([(A, "x^2"), (B, "xy"), (C, "y^2")])
    problem = (
        f"A curve in the $xy$-plane is defined by ${curve} = {D}$. The curve contains two points with $x = {c}$. What is the "
        f"$y$-coordinate of the one with the {'greater' if greatest else 'lesser'} $y$-coordinate? {_ROUND}"
    )
    s = Steps()
    s.step(f"Substitute $x = {c}$ to get a quadratic in $y$.",
           rf"{C if C != 1 else ''}y^2 {'+' if B * c > 0 else '-'} {abs(B * c)}y {'+' if A * c * c - D >= 0 else '-'} "
           rf"{abs(A * c * c - D)} = 0")
    s.step("Use the quadratic formula.",
           rf"y = \frac{{{-B * c} \pm \sqrt{{{disc}}}}}{{{2 * C}}}")
    s.step(f"Take the {'plus' if greatest else 'minus'} sign for the {'greater' if greatest else 'lesser'} value.",
           rf"y = \frac{{{-B * c} {'+' if greatest else '-'} \sqrt{{{disc}}}}}{{{2 * C}}} \approx {solution}")
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done()


@mx.pc_parametrize_ellipse.ap_variant("ap_direction")
def _ap_ellipse_direction():
    """AP 4.6: clockwise or counterclockwise, from where the parametrization starts and where it goes next."""
    h, k = random.randint(-5, 5), random.randint(-5, 5)
    p, q = _nonzero(-6, 6), _nonzero(-6, 6)
    swapped = random.random() < 0.5
    fx, fy = ("sin", "cos") if swapped else ("cos", "sin")
    ccw = (p * q < 0) if swapped else (p * q > 0)
    forms = accept.choice("counterclockwise" if ccw else "clockwise", ["clockwise", "counterclockwise"])
    xt = _center_plus(h, p, rf"\{fx} t")
    yt = _center_plus(k, q, rf"\{fy} t")
    problem = (
        f"An ellipse is traced by $x(t) = {xt}$, $y(t) = {yt}$ for $0 \\le t \\le 2\\pi$. As $t$ increases, is the ellipse "
        "traced clockwise or counterclockwise?"
    )
    x_at = lambda t: h + p * (math.sin(t) if swapped else math.cos(t))  # noqa: E731
    y_at = lambda t: k + q * (math.cos(t) if swapped else math.sin(t))  # noqa: E731
    s = Steps()
    s.step(f"The center is $({h}, {k})$. Find the point at $t = 0$ and at $t = \\frac{{\\pi}}{{2}}$.",
           rf"t = 0: ({round(x_at(0))}, {round(y_at(0))}), \quad t = \tfrac{{\pi}}{{2}}: ({round(x_at(math.pi / 2))}, "
           rf"{round(y_at(math.pi / 2))})")
    s.step("Going a quarter turn around the center from the first point to the second is "
           f"{'counterclockwise' if ccw else 'clockwise'}.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@mx.pc_classify_conic.ap_variant("ap_center")
def _ap_conic_center():
    """AP 4.7: complete the square in the general form to find a conic's center."""
    kind = random.choice(["ellipse", "hyperbola", "circle"])
    h, k = random.randint(-5, 5), random.randint(-5, 5)
    if kind == "circle":
        A = C = random.choice([1, 1, 2, 3])
        R = A * random.randint(1, 30)
    elif kind == "ellipse":
        A, C = random.sample([1, 2, 3, 4], 2)
        R = random.randint(5, 40)
    else:
        A, C = random.randint(1, 4), -random.randint(1, 4)
        if random.random() < 0.5:
            A, C = -C, -A
        R = _nonzero(-30, 30)
    D, E, F = -2 * A * h, -2 * C * k, A * h * h + C * k * k - R
    eq = mx._combo([(A, "x^2"), (C, "y^2"), (D, "x"), (E, "y"), (F, "")])
    forms = accept.pair(h, k)
    problem = f"The graph of ${eq} = 0$ is {'an' if kind == 'ellipse' else 'a'} {kind}. What is its center? Format your answer as (x, y)."
    s = Steps()
    y_sign, y_coef = ("+" if C > 0 else "-"), fn._coef_tex(abs(C))
    x_lin = f" {'+' if h < 0 else '-'} {abs(2 * h)}x" if h else ""
    y_lin = f" {'+' if k < 0 else '-'} {abs(2 * k)}y" if k else ""
    s.step("Group the $x$-terms and the $y$-terms and factor out each squared term's coefficient.",
           rf"{fn._coef_tex(A)}\left(x^2{x_lin}\right) {y_sign} {y_coef}\left(y^2{y_lin}\right) = {-F}")
    s.step("Complete each square: half of each linear coefficient gives the shift.",
           rf"{fn._coef_tex(A)}{mx._square_shift('x', h)} {y_sign} {y_coef}{mx._square_shift('y', k)} = {R}")
    s.step("The center is where both squared expressions are zero.", rf"(h, k) = ({h}, {k})")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@mx.pc_vector_valued_function.ap_variant("ap_average_velocity")
def _ap_vector_average_velocity():
    """AP 4.8-4.9: the average rate of change of a position vector from a table of selected values."""
    ts = sorted(random.sample(range(0, 11), 5))
    xs, ys = _walk(len(ts), -20, 20, -12, 15), _walk(len(ts), 0, 30, -10, 12)
    i, j = sorted(random.sample(range(5), 2))
    dt = ts[j] - ts[i]
    vx, vy = Fraction(xs[j] - xs[i], dt), Fraction(ys[j] - ys[i], dt)
    forms = accept.pair(vx, vy)
    problem = (
        "A boat's position at time $t$ minutes is given by the vector-valued function $p(t) = \\langle x(t), y(t) \\rangle$, "
        "with both components in meters. Selected values are given in the table. What is the average rate of change of "
        f"$p$ over the interval ${ts[i]} \\le t \\le {ts[j]}$? Write the vector $\\langle a, b \\rangle$ as (a, b), writing "
        f"any non-integer as a fraction a/b. ${_grid([('t', ts), ('x(t)', xs), ('y(t)', ys)])}$"
    )
    s = Steps()
    s.formula("The average rate of change of $p$ on $[t_1, t_2]$", r"\frac{p(t_2) - p(t_1)}{t_2 - t_1}")
    s.step("Subtract the position vectors.",
           rf"p({ts[j]}) - p({ts[i]}) = \langle {xs[j]} - {paren(xs[i])}, {ys[j]} - {paren(ys[i])} \rangle = "
           rf"\langle {xs[j] - xs[i]}, {ys[j] - ys[i]} \rangle")
    s.step(f"Divide each component by ${ts[j]} - {ts[i]} = {dt}$.", rf"\langle {_tex(vx)}, {_tex(vy)} \rangle")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]
