"""Applications of the derivative: AP Calculus Units 4-5.

Derivatives in context, local linear approximation, increasing/decreasing
intervals, the first and second derivative tests, absolute extrema on a closed
interval, optimization, and the behavior of implicit curves. Each generator
returns ``(problem, solution, steps, accepted)``; ``accepted`` lists the other
correct ways to type the answer (see ``_accept``).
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
    _FRACTION_HINT, _ROUNDED, _at, _coef, _ftex, _join, _lin_factor, _poly_deriv, _poly_eval,
    _poly_tex,
)

_ROUND = "Round your answer to the nearest thousandth."
_INTERVAL_HINT = ("Write your answer in interval notation, using inf for infinity and U to join "
                  "two intervals.")
_LIST_HINT = "If there is more than one, separate the values with commas."


def _nonzero(lo, hi):
    return random.choice([i for i in range(lo, hi + 1) if i != 0])


def _dec(value):
    """An exact value as typed: a short decimal when it terminates within 3 places, else a/b."""
    fr = Fraction(value)
    text = num(fr)
    return text if Fraction(text) == fr else frac_from(fr)


def _dtex(value):
    """An exact value in LaTeX: a short decimal when it terminates, else a fraction."""
    fr = Fraction(value)
    text = _dec(fr)
    return _ftex(fr) if "/" in text else text


def _exact_forms(value):
    """Canonical + alternatives for an exact value: reduced fraction, and decimal if it helps."""
    fr = Fraction(value)
    forms = [_dec(fr), frac_from(fr)]
    if Fraction(num(fr)) != fr:
        forms.append(num(fr))
    return accept.words(*forms)


def _with_units(forms, units):
    """`forms` plus each form followed by each unit spelling."""
    out = list(forms)
    for f in forms:
        out += [f"{f} {u}" for u in units]
    return accept.words(*out)


def _factored(lead, roots):
    """``lead * prod (x - r)^m`` in LaTeX from ``[(r, m), ...]`` (``x`` factor first)."""
    parts = []
    for r, m in sorted(roots, key=lambda rm: (rm[0] != 0, rm[0])):
        f = _lin_factor(r)
        parts.append(f if m == 1 else f"{f}^{{{m}}}")
    body = "".join(parts)
    return body if lead == 1 else f"-{body}" if lead == -1 else f"{lead}{body}"


def _expand(lead, roots):
    """The expanded polynomial dict of ``lead * prod (x - r)^m``."""
    poly = {0: lead}
    for r, m in roots:
        for _ in range(m):
            out = {}
            for e, c in poly.items():
                out[e + 1] = out.get(e + 1, 0) + c
                out[e] = out.get(e, 0) - r * c
            poly = out
    return {e: c for e, c in poly.items() if c != 0}


def _cubic_with_critical(a, r1, r2, d):
    """``f`` with ``f'(x) = 6a(x - r1)(x - r2)``: integer coefficients for any roots."""
    return {3: 2 * a, 2: -3 * a * (r1 + r2), 1: 6 * a * r1 * r2, 0: d}


def _test_points(roots):
    """A test x-value in each interval cut by the sorted `roots`."""
    pts = [roots[0] - 1]
    for lo, hi in zip(roots, roots[1:]):
        pts.append(lo + 1 if lo + 1 < hi else Fraction(lo + hi, 2))
    pts.append(roots[-1] + 1)
    return pts


def _sign_word(v):
    return ">" if v > 0 else "<"


# Answer words: the conclusion of a derivative test, with the synonyms a student may type.

def _extremum_words(kind):
    """``relative maximum`` and its spellings; `kind` is "maximum" or "minimum"."""
    short = kind[:3]
    forms = [f"relative {kind}"]
    for pre in ("relative ", "local ", "rel ", "rel. ", "a relative ", "a local ", ""):
        for word in (kind, short):
            forms.append(pre + word)
    forms += [f"relative {kind} point", f"local {kind} point", f"relative {short}imum"]
    return accept.words(*forms)


_NEITHER = ("neither", "none", "no extremum", "no extrema", "not an extremum", "no relative extremum",
            "no local extremum", "neither max nor min", "neither a max nor a min",
            "neither maximum nor minimum", "neither a maximum nor a minimum",
            "neither a relative maximum nor a relative minimum")
_INCONCLUSIVE = ("inconclusive", "the test is inconclusive", "test is inconclusive", "test inconclusive",
                 "test fails", "the test fails", "fails", "no conclusion", "cannot be determined",
                 "can't be determined", "cannot determine", "undetermined", "not enough information")


# Dropdown options for the two derivative tests' conclusions.
_FIRST_TEST_OPTIONS = ("relative minimum", "relative maximum", "neither")
_SECOND_TEST_OPTIONS = ("relative minimum", "relative maximum", "inconclusive")


def _verdict_forms(verdict, options):
    if verdict == "neither":
        forms = accept.words(*_NEITHER)
    elif verdict == "inconclusive":
        forms = accept.words(*_INCONCLUSIVE)
    else:
        forms = _extremum_words(verdict.split()[-1])
    return accept.choice(forms[0], options, *forms[1:])


# =============================== 4.1, 4.3 ===============================

# Contexts for derivatives in context. Unit spellings: canonical first.
_CONTEXTS = [
    dict(f="V", v="t", what="the volume of water in a tank, in liters, $t$ minutes after a pump starts filling it",
         fu=["liters", "liter", "L", "litres", "litre"], tu=["minute", "min", "minutes", "mins"],
         sign=1, base=(20, 90)),
    dict(f="G", v="t", what="the amount of gasoline in a generator's tank, in gallons, $t$ hours after it is switched on",
         fu=["gallons", "gallon", "gal"], tu=["hour", "hr", "h", "hours", "hrs"], sign=-1, base=(10, 20)),
    dict(f="H", v="t", what="the height of a sunflower, in centimeters, $t$ days after it is planted",
         fu=["centimeters", "centimeter", "cm", "centimetres"], tu=["day", "days"], sign=1, base=(20, 90)),
    dict(f="T", v="t", what="the temperature of a cup of coffee, in degrees Celsius, $t$ minutes after it is poured",
         fu=["degrees Celsius", "degree Celsius", "degrees C", "°C", "C", "degrees"],
         tu=["minute", "min", "minutes", "mins"], sign=-1, base=(60, 90)),
    dict(f="P", v="t", what="the population of a town, in people, $t$ years after 2020",
         fu=["people", "persons", "person"], tu=["year", "yr", "years", "yrs"], sign=1, base=(20, 90),
         scale=100),
    dict(f="D", v="t", what="the distance a train has traveled, in miles, $t$ hours after it leaves the station",
         fu=["miles", "mile", "mi"], tu=["hour", "hr", "h", "hours", "hrs"], sign=1, base=(20, 90),
         extra=["mph"]),
    dict(f="S", v="t", what="the depth of snow on the ground, in inches, $t$ hours after midnight",
         fu=["inches", "inch", "in"], tu=["hour", "hr", "h", "hours", "hrs"], sign=1, base=(10, 30)),
    dict(f="C", v="x", what="the cost, in dollars, of producing $x$ chairs",
         fu=["dollars", "dollar", "USD"], tu=["chair", "chairs"], sign=1, base=(20, 90), scale=100,
         at=(100, 500)),
    dict(f="W", v="t", what="the weight of a puppy, in kilograms, $t$ weeks after it is born",
         fu=["kilograms", "kilogram", "kg", "kilos", "kgs"], tu=["week", "wk", "weeks", "wks"], sign=1,
         base=(4, 12)),
    dict(f="A", v="t", what="the area of an oil slick, in square meters, $t$ hours after a leak begins",
         fu=["square meters", "square meter", "m^2", "sq m", "sq meters", "meters squared", "square metres"],
         tu=["hour", "hr", "h", "hours", "hrs"], sign=1, base=(20, 90)),
]


# Singular of each context's canonical function unit, for the inverted-rate distractor.
_SINGULAR = {"liters": "liter", "gallons": "gallon", "centimeters": "centimeter", "degrees Celsius": "degree Celsius",
             "people": "person", "miles": "mile", "inches": "inch", "dollars": "dollar", "kilograms": "kilogram",
             "square meters": "square meter"}


def _unit_options(ctx):
    """The dropdown for "the units of f'": the rate, its inverse, f's own unit, and the rate of the rate.

    Sorted alphabetically, so the correct one's position gives nothing away.
    """
    fu, tu = ctx["fu"][0], ctx["tu"][0]
    rate = f"{fu} per {tu}"
    return sorted([rate, f"{tu}s per {_SINGULAR[fu]}", fu, f"{rate} per {tu}"], key=str.lower)


def _unit_forms(ctx):
    forms = [f"{ctx['fu'][0]} per {ctx['tu'][0]}"]
    for a in ctx["fu"]:
        for b in ctx["tu"]:
            forms += [f"{a} per {b}", f"{a}/{b}", f"{a} / {b}"]
    forms = accept.words(*forms, *ctx.get("extra", []))
    return accept.choice(forms[0], _unit_options(ctx), *forms[1:])


@register
@with_variants
def calc_derivative_in_context():
    r"""Derivatives in Context

    The units of a derivative from the units of the function and its input.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Let $V(t)$ be the volume of water in a tank, in liters, $t$ minutes after a pump starts filling it. What are the units of $V'(t)$? | liters per minute |
    """
    ctx = random.choice(_CONTEXTS)
    f, v = ctx["f"], ctx["v"]
    problem = (
        f"Let ${f}({v})$ be {ctx['what']}. What are the units of ${f}'({v})$?"
    )
    forms = _unit_forms(ctx)
    s = Steps()
    s.step(
        f"The derivative ${f}'({v})$ is the rate of change of ${f}$ with respect to ${v}$, so its units are the "
        f"units of ${f}$ divided by the units of ${v}$.",
        rf"\frac{{\text{{{ctx['fu'][0]}}}}}{{\text{{{ctx['tu'][0]}}}}}",
    )
    s.step(f"Here ${f}$ is measured in {ctx['fu'][0]} and ${v}$ in {ctx['tu'][0]}s.")
    s.answer(forms[0], lead="Read the fraction as a rate. The units are")
    return problem, forms[0], s.done(), forms[1:]


@calc_derivative_in_context.variant("estimate_from_rate")
def _context_estimate():
    """Estimate a later value from the current value and rate: f(a + h) ~ f(a) + f'(a) h."""
    ctx = random.choice(_CONTEXTS)
    f, v = ctx["f"], ctx["v"]
    scale = ctx.get("scale", 1)
    base = random.randint(*ctx["base"]) * scale
    rate = ctx["sign"] * Fraction(random.randint(2, 12), 2) * (scale if scale > 1 and v == "t" else 1)
    if "at" in ctx:
        a = random.randrange(ctx["at"][0], ctx["at"][1] + 1, 50)
        h = Fraction(random.choice([1, 2, 5, 10]))
    else:
        a = random.randint(2, 10)
        h = Fraction(random.choice([1, 1, 2, 3]), random.choice([1, 2, 4]))
    est = base + rate * h
    ans = num(est)
    unit_rate = f"{ctx['fu'][0]} per {ctx['tu'][0]}"
    problem = (
        f"Let ${f}({v})$ be {ctx['what']}. At ${v} = {a}$, ${f}({a}) = {base}$ and ${f}'({a}) = {num(rate)}$ "
        f"({unit_rate}). Use a local linear approximation to estimate ${f}({num(a + h)})$. "
        "Give the exact value of the estimate."
    )
    s = Steps()
    s.formula(
        f"Near ${v} = {a}$ the tangent line approximates ${f}$. The local linear approximation",
        rf"{f}({a} + \Delta {v}) \approx {f}({a}) + {f}'({a})\,\Delta {v}",
    )
    s.step(f"The change in ${v}$ is $\\Delta {v} = {num(a + h)} - {a} = {num(h)}$.")
    s.substitute(rf"{f}({num(a + h)}) \approx {base} + {paren(num(rate))}({num(h)}) = {base} + {paren(num(rate * h))} = {ans}")
    s.answer(ans, lead=f"The estimate, in {ctx['fu'][0]}, is")
    forms = _with_units([ans], ctx["fu"][:3])
    return problem, ans, s.done(), forms[1:]


@calc_derivative_in_context.variant("model_rate")
def _context_model_rate():
    """The rate of change of a non-motion model at one time, from its formula."""
    kind = random.choice(["population", "cost", "plant", "tank", "temperature"])
    s = Steps()
    units = []
    if kind == "population":
        c, b, a, t = random.randrange(1000, 5001, 100), random.randint(10, 60), random.randint(1, 9), random.randint(1, 10)
        problem = (
            f"The population of a town $t$ years after 2020 is modeled by $P(t) = {_poly_tex({2: a, 1: b, 0: c}, 't')}$ people. "
            f"At what rate is the population changing at $t = {t}$, in people per year?"
        )
        value = Fraction(b + 2 * a * t)
        s.step("The rate of change of the population is the derivative $P'(t)$. Differentiate with the power rule.",
               f"P'(t) = {_poly_tex({1: 2 * a, 0: b}, 't')}")
        s.substitute(f"P'({t}) = {b} + {2 * a}({t}) = {frac_from(value)}", text=f"Evaluate at $t = {t}$.")
        units = ["people per year", "people/year", "people/yr"]
        hint = ""
    elif kind == "cost":
        F, b = random.randrange(100, 1001, 50), random.randint(5, 30)
        k = random.choice([1, 2, 5]) * random.choice([1, -1])
        a = Fraction(k, 100)
        x = random.randrange(10, 101, 10)
        while b + 2 * a * x <= 0:
            x -= 10
        a_tex = num(abs(a))
        problem = (
            f"The cost, in dollars, of producing $x$ chairs is $C(x) = {F} + {b}x {'+' if a > 0 else '-'} {a_tex}x^{{2}}$. "
            f"Find the marginal cost $C'({x})$, in dollars per chair. Give the exact value."
        )
        value = b + 2 * a * x
        s.step("Marginal cost is the derivative of the cost function. Differentiate with the power rule.",
               f"C'(x) = {b} {'+' if a > 0 else '-'} {num(abs(2 * a))}x")
        s.substitute(f"C'({x}) = {b} {'+' if a > 0 else '-'} {num(abs(2 * a))}({x}) = {num(value)}",
                     text=f"Evaluate at $x = {x}$.")
        units = ["dollars per chair", "dollars/chair"]
        hint = ""
    elif kind == "plant":
        a, k = random.randint(2, 12), random.randint(1, 5)
        t = k * k
        problem = (
            f"The height of a plant $t$ days after it sprouts is $H(t) = {a}\\sqrt{{t}}$ centimeters. "
            f"How fast is the plant growing at $t = {t}$, in centimeters per day? {_FRACTION_HINT}"
        )
        value = Fraction(a, 2 * k)
        s.step(r"The growth rate is $H'(t)$. Write $\sqrt{t} = t^{1/2}$ and use the power rule.",
               rf"H'(t) = {a} \cdot \frac{{1}}{{2}}t^{{-1/2}} = \frac{{{a}}}{{2\sqrt{{t}}}}")
        s.substitute(rf"H'({t}) = \frac{{{a}}}{{2\sqrt{{{t}}}}} = \frac{{{a}}}{{{2 * k}}} = {_ftex(value)}",
                     text=f"Evaluate at $t = {t}$.")
        units = ["cm per day", "cm/day", "centimeters per day"]
        hint = "fraction"
    elif kind == "tank":
        c, T = random.randint(2, 9), random.randint(10, 30)
        t = random.randint(1, T - 1)
        problem = (
            f"Water drains from a tank so that the volume after $t$ minutes is $V(t) = {c}({T} - t)^{{2}}$ liters. "
            f"At what rate is the volume changing at $t = {t}$, in liters per minute? "
            "(A negative rate means the volume is decreasing.)"
        )
        value = Fraction(-2 * c * (T - t))
        s.step("The rate of change of the volume is $V'(t)$. Use the chain rule; the inner function "
               f"${T} - t$ has derivative $-1$.",
               f"V'(t) = {c} \\cdot 2({T} - t) \\cdot (-1) = {-2 * c}({T} - t)")
        s.substitute(f"V'({t}) = {-2 * c}({T - t}) = {frac_from(value)}", text=f"Evaluate at $t = {t}$.")
        units = ["liters per minute", "L/min", "liters/min"]
        hint = ""
    else:
        R, D = random.randint(18, 25), random.randrange(50, 81, 5)
        k = Fraction(random.choice([5, 10, 20]), 100)
        t = random.randint(1, 10)
        kD = k * D
        expo = k * t
        raw = -float(kD) * math.exp(-float(expo))
        ans_text = num(raw)
        problem = (
            f"A cup of coffee cools so that its temperature after $t$ minutes is $T(t) = {R} + {D}e^{{-{num(k)}t}}$ "
            f"degrees Celsius. At what rate is the temperature changing at $t = {t}$, in degrees Celsius per minute? "
            f"{_ROUND}"
        )
        s.step(rf"The rate of change is $T'(t)$. Use the chain rule $\frac{{d}}{{dt}}e^{{kt}} = ke^{{kt}}$ with $k = -{num(k)}$.",
               rf"T'(t) = {D}(-{num(k)})e^{{-{num(k)}t}} = -{num(kD)}e^{{-{num(k)}t}}")
        s.substitute(rf"T'({t}) = -{num(kD)}e^{{-{num(expo)}}} \approx {ans_text}", text=f"Evaluate at $t = {t}$.")
        s.answer(ans_text, lead=_ROUNDED)
        forms = _with_units([ans_text], ["degrees Celsius per minute", "degrees per minute", "°C/min"])
        return problem, ans_text, s.done(), forms[1:]
    if hint == "fraction":
        forms = _exact_forms(value)
    else:
        forms = [num(value)]
    forms = _with_units(forms, units)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ================================= 4.6 =================================

def _approx_forms(value):
    return _exact_forms(value)


@register
@with_variants
def calc_linear_approximation(min_a=-3, max_a=3):
    r"""Local Linear Approximation

    Estimate $f(a + h)$ for a polynomial with the tangent line at $x = a$.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Use the tangent line to $f(x) = x^{3} - 2x$ at $x = 2$ to approximate $f(2.1)$. Give the exact value of the approximation. | 5 |
    """
    f = {e: random.randint(-4, 4) for e in range(3)}
    deg = random.randint(2, 3)
    f[deg] = _nonzero(-3, 3)
    f = {e: c for e, c in f.items() if c != 0}
    a = random.randint(min_a, max_a)
    h = Fraction(random.choice([-2, -1, 1, 2]), 10) if random.random() < 0.8 else Fraction(random.choice([-1, 1]), 20)
    x1 = a + h
    fa, d = _poly_eval(f, a), _poly_deriv(f)
    ma = _poly_eval(d, a)
    est = fa + ma * h
    forms = _approx_forms(est)
    problem = (
        f"Use the tangent line to $f(x) = {_poly_tex(f)}$ at $x = {a}$ to approximate $f({num(x1)})$. "
        "Give the exact value of the approximation."
    )
    s = Steps()
    s.formula("The tangent line (local linearization) at $x = a$", r"L(x) = f(a) + f'(a)(x - a)")
    s.step(f"Evaluate $f$ at $x = {a}$.", f"f({a}) = {_at(f, a)}")
    s.step("Differentiate with the power rule and evaluate the slope.",
           rf"f'(x) = {_poly_tex(d)}, \quad f'({a}) = {_at(d, a) if d else '0'}")
    s.substitute(
        rf"f({num(x1)}) \approx L({num(x1)}) = {fa} + {paren(ma)}({num(x1)} - {paren(a)}) = {fa} + {paren(ma)}({num(h)}) = {_dtex(est)}",
        text=f"Substitute $x = {num(x1)}$ into $L(x)$.",
    )
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_linear_approximation.variant("root")
def _linear_approx_root():
    """Estimate a square or cube root near a perfect power with the tangent line."""
    cube = random.random() < 0.35
    if cube:
        k = random.randint(2, 5)
        a = k ** 3
        d = _nonzero(-3, 3)
        est = k + Fraction(d, 3 * k * k)
        name, sym, fa_tex, deriv_tex, slope = (r"\sqrt[3]{x}", rf"\sqrt[3]{{{a + d}}}", f"\\sqrt[3]{{{a}}} = {k}",
                                                r"f'(x) = \frac{1}{3}x^{-2/3} = \frac{1}{3\sqrt[3]{x^{2}}}",
                                                Fraction(1, 3 * k * k))
        slope_tex = rf"f'({a}) = \frac{{1}}{{3({k})^{{2}}}} = {_ftex(slope)}"
    else:
        k = random.randint(2, 10)
        a = k * k
        d = _nonzero(-min(3, k - 1), min(3, k - 1))
        est = k + Fraction(d, 2 * k)
        name, sym, fa_tex, deriv_tex, slope = (r"\sqrt{x}", rf"\sqrt{{{a + d}}}", f"\\sqrt{{{a}}} = {k}",
                                                r"f'(x) = \frac{1}{2}x^{-1/2} = \frac{1}{2\sqrt{x}}",
                                                Fraction(1, 2 * k))
        slope_tex = rf"f'({a}) = \frac{{1}}{{2\sqrt{{{a}}}}} = {_ftex(slope)}"
    forms = _approx_forms(est)
    # The fraction is canonical here: the decimal rarely terminates.
    forms = accept.words(frac_from(est), *forms)
    problem = (
        f"Use the tangent line to $f(x) = {name}$ at $x = {a}$ to approximate ${sym}$. "
        "Express your answer as a fraction in the form a/b, or a decimal rounded to the nearest thousandth."
    )
    s = Steps()
    s.formula("The tangent line at $x = a$", r"L(x) = f(a) + f'(a)(x - a)")
    s.step(f"Use $a = {a}$, a perfect {'cube' if cube else 'square'} near ${a + d}$.", f"f({a}) = {fa_tex}")
    s.step("Differentiate with the power rule and evaluate the slope.", rf"{deriv_tex}, \quad {slope_tex}")
    s.substitute(rf"{sym} \approx {k} + {_ftex(slope)}({a + d} - {a}) = {_join([str(k), _ftex(slope * d)])} = {_ftex(est)}",
                 text=f"Substitute $x = {a + d}$.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_linear_approximation.variant("transcendental")
def _linear_approx_transcendental():
    """Tangent-line estimates of e^h, ln(1 + h), sin h, and 1/x near an easy point."""
    kind = random.choice(["exp", "ln", "sin", "recip"])
    h = Fraction(random.choice([-2, -1, 1, 2, 3]), 10) if random.random() < 0.8 else Fraction(random.choice([-1, 1]), 20)
    if kind == "exp":
        a, fname, target = 0, "e^{x}", rf"e^{{{num(h)}}}"
        fa, slope, x1 = Fraction(1), Fraction(1), h
        facts = (r"f(0) = e^{0} = 1", r"f'(x) = e^{x}, \quad f'(0) = 1")
    elif kind == "ln":
        a, fname, x1 = 1, r"\ln x", 1 + h
        target = rf"\ln({num(x1)})"
        fa, slope = Fraction(0), Fraction(1)
        facts = (r"f(1) = \ln 1 = 0", r"f'(x) = \frac{1}{x}, \quad f'(1) = 1")
    elif kind == "sin":
        a, fname, x1 = 0, r"\sin x", h
        target = rf"\sin({num(h)})"
        fa, slope = Fraction(0), Fraction(1)
        facts = (r"f(0) = \sin 0 = 0", r"f'(x) = \cos x, \quad f'(0) = \cos 0 = 1")
    else:
        # The estimate 1/a - h/a^2 must terminate within 3 decimal places.
        while True:
            a = random.choice([1, 2, 5, 10])
            if Fraction(num(Fraction(1, a) - h / (a * a))) == Fraction(1, a) - h / (a * a):
                break
            h = Fraction(random.choice([-2, -1, 1, 2, 3]), 10)
        fname, x1 = r"\frac{1}{x}", a + h
        target = rf"\frac{{1}}{{{num(x1)}}}"
        fa, slope = Fraction(1, a), Fraction(-1, a * a)
        facts = (rf"f({a}) = {_ftex(fa)}", rf"f'(x) = -\frac{{1}}{{x^{{2}}}}, \quad f'({a}) = {_ftex(slope)}")
    est = fa + slope * (x1 - a)
    forms = _approx_forms(est)
    problem = (
        f"Use the tangent line to $f(x) = {fname}$ at $x = {a}$ to approximate ${target}$. "
        "Give the exact value of the approximation, as a decimal or a fraction a/b."
    )
    s = Steps()
    s.formula("The tangent line at $x = a$", r"L(x) = f(a) + f'(a)(x - a)")
    s.step(f"Evaluate $f$ at $x = {a}$.", facts[0])
    s.step("Differentiate and evaluate the slope.", facts[1])
    s.substitute(rf"{target} \approx {_ftex(fa)} + {paren(_ftex(slope))}({num(x1)} - {a}) = {_dtex(est)}",
                 text=f"Substitute $x = {num(x1)}$.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


_OVER = ("overestimate", "over", "over estimate", "an overestimate", "overestimates", "too high", "too large",
         "too big", "over-estimate")
_UNDER = ("underestimate", "under", "under estimate", "an underestimate", "underestimates", "too low",
          "too small", "under-estimate")


@calc_linear_approximation.variant("over_or_under")
def _linear_approx_over_under():
    """Over- or underestimate, from the concavity (sign of f'') near the point."""
    kind = random.choice(["poly", "named", "given_second"])
    s = Steps()
    s.step("The tangent line lies below a curve that is concave up and above a curve that is concave down, so the "
           "sign of $f''$ near $x = a$ decides.")
    if kind == "poly":
        while True:
            f = {3: _nonzero(-3, 3), 2: random.randint(-6, 6), 1: random.randint(-5, 5), 0: random.randint(-5, 5)}
            a = random.randint(-3, 3)
            h = Fraction(random.choice([-2, -1, 1, 2]), 10)
            d2 = _poly_deriv(_poly_deriv(f))
            v1, v2 = _poly_eval(d2, a), _poly_eval(d2, a + h)
            if v1 != 0 and (v1 > 0) == (v2 > 0):
                break
        problem = (
            f"The tangent line to $f(x) = {_poly_tex(f)}$ at $x = {a}$ is used to approximate $f({num(a + h)})$. "
            "Is the approximation an overestimate or an underestimate?"
        )
        s.step("Differentiate twice with the power rule.",
               rf"f'(x) = {_poly_tex(_poly_deriv(f))}, \quad f''(x) = {_poly_tex(d2)}")
        s.step(f"Evaluate $f''$ at $x = {a}$; it keeps that sign between ${a}$ and ${num(a + h)}$.",
               rf"f''({a}) = {_at(d2, a)} {_sign_word(v1)} 0")
        up = v1 > 0
    elif kind == "named":
        name, up, a, d2tex = random.choice([
            (r"\sqrt{x}", False, random.choice([4, 9, 16, 25]), r"f''(x) = -\frac{1}{4}x^{-3/2} < 0 \text{ for } x > 0"),
            ("e^{x}", True, 0, r"f''(x) = e^{x} > 0"),
            (r"\ln x", False, 1, r"f''(x) = -\frac{1}{x^{2}} < 0"),
            (r"\frac{1}{x}", True, random.choice([1, 2, 4, 5]), r"f''(x) = \frac{2}{x^{3}} > 0 \text{ for } x > 0"),
        ])
        h = Fraction(random.choice([-2, -1, 1, 2]), 10)
        problem = (
            f"The tangent line to $f(x) = {name}$ at $x = {a}$ is used to approximate $f({num(a + h)})$. "
            "Is the approximation an overestimate or an underestimate?"
        )
        s.step("Find the second derivative.", d2tex)
        s.step(f"So $f$ is concave {'up' if up else 'down'} near $x = {a}$.")
    else:
        while True:
            m, q = _nonzero(-4, 4), random.randint(-9, 9)
            a = random.randint(-3, 5)
            h = Fraction(random.choice([-3, -2, -1, 1, 2, 3]), 10)
            v1, v2 = m * a + q, m * (a + h) + q
            if v1 != 0 and (v1 > 0) == (v2 > 0):
                break
        fa, fpa = random.randint(-9, 9), random.randint(-9, 9)
        d2 = {1: m, 0: q}
        problem = (
            f"A function $f$ has $f({a}) = {fa}$, $f'({a}) = {fpa}$, and $f''(x) = {_poly_tex(d2)}$. The tangent line at "
            f"$x = {a}$ is used to approximate $f({num(a + h)})$. Is the approximation an overestimate or an "
            "underestimate?"
        )
        s.step(f"Evaluate $f''$ at $x = {a}$; it keeps that sign between ${a}$ and ${num(a + h)}$.",
               rf"f''({a}) = {_at(d2, a)} {_sign_word(v1)} 0")
        up = v1 > 0
    if kind != "named":
        s.step(f"So $f$ is concave {'up' if up else 'down'} there, and the tangent line lies "
               f"{'below' if up else 'above'} the curve.")
    words = _UNDER if up else _OVER
    forms = accept.choice(words[0], (_OVER[0], _UNDER[0]), *words[1:])
    s.answer(forms[0], lead="The tangent-line approximation is an")
    return problem, forms[0], s.done(), forms[1:]


# ================================= 5.3 =================================

def _sign_chart(s, roots, fp):
    """Steps: test a point in each interval cut by `roots`; returns [(lo, hi, sign)]."""
    pts = _test_points(roots)
    bounds = [None, *roots, None]
    rows, pieces = [], []
    for (lo, hi), p in zip(zip(bounds, bounds[1:]), pts):
        val = fp(p)
        rows.append(rf"f'({_ftex(p)}) {_sign_word(val)} 0")
        pieces.append((lo, hi, 1 if val > 0 else -1))
    s.step("The critical points split the number line into intervals. Test one value of $f'$ in each.",
           r",\quad ".join(rows))
    return pieces


def _interval_tex(lo, hi):
    left = r"-\infty" if lo is None else str(lo)
    right = r"\infty" if hi is None else str(hi)
    return f"({left}, {right})"


def _inc_dec_answer(s, pieces, want):
    """Merge the intervals with sign `want` (+1 increasing) into the answer forms."""
    chosen = [(lo, hi) for lo, hi, sg in pieces if sg == want]
    forms = accept.union(chosen, either_ends=True)
    word = "increasing" if want > 0 else "decreasing"
    s.step(f"$f$ is {word} where $f'(x) {'>' if want > 0 else '<'} 0$.",
           r" \cup ".join(_interval_tex(lo, hi) for lo, hi in chosen))
    s.answer(forms[0], lead=f"So $f$ is {word} on")
    return forms


@register
@with_variants
def calc_increasing_decreasing(min_root=-4, max_root=4):
    r"""Increasing and Decreasing Intervals

    Where a cubic with integer critical points increases or decreases.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | On what interval(s) is $f(x) = 2x^{3} - 3x^{2} - 12x + 1$ decreasing? | (-1, 2) |
    """
    r1, r2 = sorted(random.sample(range(min_root, max_root + 1), 2))
    a = random.choice([1, -1])
    f = _cubic_with_critical(a, r1, r2, random.randint(-9, 9))
    d = _poly_deriv(f)
    want = random.choice([1, -1])
    problem = (
        f"On what interval(s) is $f(x) = {_poly_tex(f)}$ {'increasing' if want > 0 else 'decreasing'}? "
        f"{_INTERVAL_HINT}"
    )
    s = Steps()
    s.step("Differentiate with the power rule.", f"f'(x) = {_poly_tex(d)}")
    s.step(f"Factor out ${6 * a}$ and set $f'(x) = 0$ to find the critical points.",
           rf"{_factored(6 * a, [(r1, 1), (r2, 1)])} = 0 \implies x = {r1}, \ x = {r2}")
    pieces = _sign_chart(s, [r1, r2], lambda x: _poly_eval(d, x))
    forms = _inc_dec_answer(s, pieces, want)
    return problem, forms[0], s.done(), forms[1:]


@calc_increasing_decreasing.variant("from_derivative")
def _inc_dec_from_derivative():
    """Given f'(x) in factored form (sometimes with a positive factor), where f increases/decreases."""
    count = random.choice([2, 3])
    roots = sorted(random.sample(range(-5, 6), count))
    lead = random.choice([1, 1, -1, 2, -2, 3])
    positive = random.choice([None, None, "exp", "square"])
    tex = _factored(lead, [(r, 1) for r in roots])
    k = random.randint(1, 5)
    if positive == "exp":
        tex = f"{tex}e^{{x}}"
        note = "The factor $e^{x}$ is always positive, so it never changes the sign of $f'$."
    elif positive == "square":
        tex = f"{tex}(x^{{2}} + {k})"
        note = f"The factor $x^{{2}} + {k}$ is always positive, so it never changes the sign of $f'$."
    else:
        note = None

    def fp(x):
        val = lead * math.prod(x - r for r in roots)
        if positive == "square":
            val *= x * x + k
        return val

    want = random.choice([1, -1])
    problem = (
        f"The derivative of a function $f$ is $f'(x) = {tex}$. On what interval(s) is $f$ "
        f"{'increasing' if want > 0 else 'decreasing'}? {_INTERVAL_HINT}"
    )
    s = Steps()
    zeros = r", \ ".join(f"x = {r}" for r in roots)
    s.step("The critical points are where $f'(x) = 0$: set each linear factor equal to $0$." + (f" {note}" if note else ""),
           zeros)
    pieces = _sign_chart(s, roots, fp)
    forms = _inc_dec_answer(s, pieces, want)
    return problem, forms[0], s.done(), forms[1:]


# ================================= 5.4 =================================

def _random_factored_derivative():
    """``(lead, [(root, multiplicity), ...])`` with 2-3 roots, at least one simple."""
    count = random.choice([2, 3])
    roots = sorted(random.sample(range(-5, 6), count))
    mults = [random.choice([1, 1, 2]) for _ in roots]
    if all(m == 2 for m in mults):
        mults[random.randrange(count)] = 1
    return random.choice([1, -1, 2, -2, 3]), list(zip(roots, mults))


def _fp_factored(lead, factors):
    return lambda x: lead * math.prod((x - r) ** m for r, m in factors)


def _classify(fp, r):
    left, right = fp(r - Fraction(1, 2)), fp(r + Fraction(1, 2))
    if left > 0 > right:
        return "relative maximum"
    if left < 0 < right:
        return "relative minimum"
    return "neither"


@register
@with_variants
def calc_first_derivative_test():
    r"""First Derivative Test

    Classify a critical point from the sign of $f'$ on each side.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | The derivative of $f$ is $f'(x) = (x - 1)(x + 2)^{2}$. At $x = -2$, does $f$ have a relative minimum, a relative maximum, or neither? | neither |
    """
    lead, factors = _random_factored_derivative()
    fp = _fp_factored(lead, factors)
    # Ask about a squared factor about a third of the time, so "neither" comes up.
    doubles = [r for r, m in factors if m == 2]
    c = random.choice(doubles) if doubles and random.random() < 0.4 else random.choice([r for r, _ in factors])
    verdict = _classify(fp, c)
    problem = (
        f"The derivative of a function $f$ is $f'(x) = {_factored(lead, factors)}$. At $x = {c}$, does $f$ have a "
        "relative minimum, a relative maximum, or neither?"
    )
    roots = [r for r, _ in factors]
    pts = _test_points(roots)
    i = roots.index(c)
    lp, rp = pts[i], pts[i + 1]
    lv, rv = fp(lp), fp(rp)
    s = Steps()
    s.step(f"$f'({c}) = 0$, so $x = {c}$ is a critical point. The First Derivative Test checks whether $f'$ "
           "changes sign there.")
    s.step(f"Test a value on each side of ${c}$ (before the next critical point).",
           rf"f'({_ftex(lp)}) = {_ftex(lv)} {_sign_word(lv)} 0, \quad f'({_ftex(rp)}) = {_ftex(rv)} {_sign_word(rv)} 0")
    if verdict == "neither":
        s.step(f"$f'$ has the same sign on both sides (the factor ${_lin_factor(c)}^{{2}}$ is never negative), so $f$ "
               "doesn't change direction: there is no relative extremum.")
    else:
        up = verdict.endswith("minimum")
        s.step(f"$f'$ changes from {'negative to positive' if up else 'positive to negative'}, so $f$ changes from "
               f"{'decreasing to increasing' if up else 'increasing to decreasing'}.")
    forms = _verdict_forms(verdict, _FIRST_TEST_OPTIONS)
    s.answer(forms[0], lead=f"At $x = {c}$, $f$ has a" if verdict != "neither" else "The answer is")
    return problem, forms[0], s.done(), forms[1:]


@calc_first_derivative_test.variant("locate")
def _first_derivative_locate():
    """At which x does f have a relative maximum (or minimum)?"""
    while True:
        lead, factors = _random_factored_derivative()
        fp = _fp_factored(lead, factors)
        kind = random.choice(["maximum", "minimum"])
        xs = [r for r, _ in factors if _classify(fp, r) == f"relative {kind}"]
        if xs:
            break
    roots = [r for r, _ in factors]
    problem = (
        f"The derivative of a function $f$ is $f'(x) = {_factored(lead, factors)}$. At what x-value(s) does $f$ have a "
        f"relative {kind}? {_LIST_HINT}"
    )
    s = Steps()
    s.step("The critical points are where $f'(x) = 0$.", r", \ ".join(f"x = {r}" for r in roots))
    pts = _test_points(roots)
    s.step("Test the sign of $f'$ in each interval between them.",
           r",\quad ".join(rf"f'({_ftex(p)}) {_sign_word(fp(p))} 0" for p in pts))
    s.step(f"A relative {kind} is where $f'$ changes from "
           f"{'positive to negative' if kind == 'maximum' else 'negative to positive'}; a critical point where the "
           "sign doesn't change is neither.")
    forms = accept.values(xs, var="x")
    s.answer(forms[0], lead=f"So the relative {kind} occurs at x =")
    return problem, forms[0], s.done(), forms[1:]


# ================================= 5.7 =================================

def _second_test_finish(s, c, value):
    if value > 0:
        s.step(f"$f''({c}) > 0$, so $f$ is concave up at $x = {c}$: the critical point is a relative minimum.")
        verdict = "relative minimum"
    elif value < 0:
        s.step(f"$f''({c}) < 0$, so $f$ is concave down at $x = {c}$: the critical point is a relative maximum.")
        verdict = "relative maximum"
    else:
        s.step(f"$f''({c}) = 0$, so the Second Derivative Test gives no information here; another method (such as "
               "the First Derivative Test) is needed.")
        verdict = "inconclusive"
    forms = _verdict_forms(verdict, _SECOND_TEST_OPTIONS)
    s.answer(forms[0], lead="The Second Derivative Test result is:")
    return forms


@register
@with_variants
def calc_second_derivative_test():
    r"""Second Derivative Test

    Classify a critical point of a cubic from the sign of $f''$, including the
    inconclusive $f''(c) = 0$ case.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | $f(x) = 2x^{3} - 3x^{2} - 12x + 5$ has a critical point at $x = 2$. What does the Second Derivative Test say about it? | relative minimum |
    """
    if random.random() < 0.25:
        a, c, e = random.choice([1, -1, 2, -2]), random.randint(-3, 3), random.randint(-5, 5)
        f = {3: a, 2: -3 * a * c, 1: 3 * a * c * c, 0: e - a * c ** 3}
    else:
        r1, r2 = random.sample(range(-4, 5), 2)
        f = _cubic_with_critical(random.choice([1, -1]), r1, r2, random.randint(-9, 9))
        c = r1
    f = {k: v for k, v in f.items() if v != 0}
    d1 = _poly_deriv(f)
    d2 = _poly_deriv(d1)
    problem = (
        f"The function $f(x) = {_poly_tex(f)}$ has a critical point at $x = {c}$. Use the Second Derivative Test to "
        f"classify it."
    )
    s = Steps()
    s.step(f"Differentiate with the power rule; $f'({c}) = {_poly_eval(d1, c)}$ confirms the critical point.",
           f"f'(x) = {_poly_tex(d1)}")
    s.step("Differentiate again and evaluate at the critical point.",
           rf"f''(x) = {_poly_tex(d2)}, \quad f''({c}) = {_at(d2, c) if d2 else '0'}")
    forms = _second_test_finish(s, c, _poly_eval(d2, c) if d2 else 0)
    return problem, forms[0], s.done(), forms[1:]


@calc_second_derivative_test.variant("from_derivative")
def _second_test_from_derivative():
    """Given f'(x) (expanded) with f'(c) = 0; differentiate once more."""
    c = random.randint(-3, 3)
    k = random.choice([1, -1, 2, -2])
    kind = random.choice(["quadratic", "cubic", "flat", "flat"])
    others = [r for r in range(-4, 5) if r != c]
    if kind == "quadratic":
        factors = [(c, 1), (random.choice(others), 1)]
    elif kind == "cubic":
        r, q = random.sample(others, 2)
        factors = [(c, 1), (r, 1), (q, 1)]
    else:
        factors = [(c, 2), (random.choice(others), 1)] if random.random() < 0.7 else [(c, 3)]
    d1 = _expand(k, factors)
    d2 = _poly_deriv(d1)
    problem = (
        f"A function $f$ has derivative $f'(x) = {_poly_tex(d1)}$, and $f'({c}) = 0$. Use the Second Derivative "
        f"Test to classify the critical point $x = {c}$."
    )
    s = Steps()
    s.step("The Second Derivative Test uses the sign of $f''$ at the critical point. Differentiate $f'$ with the "
           "power rule.", f"f''(x) = {_poly_tex(d2)}")
    s.step(f"Evaluate at $x = {c}$.", f"f''({c}) = {_at(d2, c)}")
    forms = _second_test_finish(s, c, _poly_eval(d2, c))
    return problem, forms[0], s.done(), forms[1:]


# ============================== 5.2, 5.5 ==============================

def _absolute_setup():
    while True:
        r1, r2 = sorted(random.sample(range(-3, 4), 2))
        a = random.choice([1, -1])
        f = _cubic_with_critical(a, r1, r2, random.randint(-9, 9))
        lo = random.randint(-4, 2)
        hi = random.randint(lo + 2, min(lo + 5, 4))
        inside = [r for r in (r1, r2) if lo < r < hi]
        cands = sorted({lo, hi, *inside})
        vals = {x: _poly_eval(f, x) for x in cands}
        ask_max = random.random() < 0.5
        best = max(vals.values()) if ask_max else min(vals.values())
        where = [x for x, v in vals.items() if v == best]
        if len(where) == 1 and max(abs(v) for v in vals.values()) <= 150:
            return f, (r1, r2), lo, hi, inside, vals, ask_max, best, where[0]


def _absolute_steps(f, crit, lo, hi, inside, vals, ask_max):
    d = _poly_deriv(f)
    s = Steps()
    s.step("By the Extreme Value Theorem, the absolute extrema on a closed interval occur at critical points or "
           "endpoints. Differentiate with the power rule.", f"f'(x) = {_poly_tex(d)}")
    r1, r2 = crit
    a6 = d[2]
    out = [r for r in crit if r not in inside]
    if not out:
        note = ""
    elif inside:
        note = f" Only $x = {inside[0]}$ lies inside $({lo}, {hi})$."
    else:
        note = f" Neither lies inside $({lo}, {hi})$, so only the endpoints are candidates."

    s.step(f"Set $f'(x) = 0$: factor out ${a6}$ to find the critical points.{note}",
           rf"{_factored(a6, [(r1, 1), (r2, 1)])} = 0 \implies x = {r1}, \ x = {r2}")
    s.step("Evaluate $f$ at each candidate (endpoints and critical points inside the interval).",
           r",\quad ".join(f"f({x}) = {v}" for x, v in vals.items()))
    s.step(f"The {'largest' if ask_max else 'smallest'} of these values is the absolute "
           f"{'maximum' if ask_max else 'minimum'}.")
    return s


@register
@with_variants
def calc_absolute_extrema():
    r"""Absolute Extrema on a Closed Interval

    The candidates test: compare $f$ at the endpoints and the critical points
    inside $[a, b]$.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | What is the absolute maximum value of $f(x) = 2x^{3} - 3x^{2} - 12x$ on $[-2, 3]$? | 7 |
    """
    f, crit, lo, hi, inside, vals, ask_max, best, _ = _absolute_setup()
    problem = (
        f"What is the absolute {'maximum' if ask_max else 'minimum'} value of $f(x) = {_poly_tex(f)}$ on the "
        f"closed interval $[{lo}, {hi}]$?"
    )
    s = _absolute_steps(f, crit, lo, hi, inside, vals, ask_max)
    forms = accept.words(str(best), f"y = {best}", f"f(x) = {best}")
    s.answer(forms[0], lead=f"The absolute {'maximum' if ask_max else 'minimum'} value is")
    return problem, forms[0], s.done(), forms[1:]


@calc_absolute_extrema.variant("location")
def _absolute_location():
    """Where on [a, b] the absolute max (or min) occurs."""
    f, crit, lo, hi, inside, vals, ask_max, best, where = _absolute_setup()
    problem = (
        f"At what x-value does $f(x) = {_poly_tex(f)}$ attain its absolute {'maximum' if ask_max else 'minimum'} "
        f"on the closed interval $[{lo}, {hi}]$?"
    )
    s = _absolute_steps(f, crit, lo, hi, inside, vals, ask_max)
    forms = accept.value(where, var="x")
    s.answer(forms[0], lead=f"The value ${best}$ occurs at x =")
    return problem, forms[0], s.done(), forms[1:]


# =============================== 5.10-5.11 ===============================

@register
@with_variants
def calc_optimization():
    r"""Optimization

    An open box folded from a square sheet: the cut that maximizes the volume,
    or the maximum volume.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Squares of side $x$ are cut from the corners of a $12$ cm by $12$ cm sheet ... What is the largest possible volume, in cubic centimeters? | 128 |
    """
    side = random.choice(range(6, 37, 6))
    x = side // 6
    vol = x * (side - 2 * x) ** 2
    ask_vol = random.random() < 0.5
    problem = (
        f"Squares of side $x$ are cut from the corners of a ${side}$ cm by ${side}$ cm square sheet of cardboard, and "
        "the sides are folded up to make an open box. "
        + ("What is the largest possible volume of the box, in cubic centimeters?" if ask_vol
           else "What cut size $x$, in centimeters, gives the box the largest volume?")
    )
    s = Steps()
    s.step(f"The base is ${side} - 2x$ on each side and the height is $x$, so the volume is", rf"V(x) = x({side} - 2x)^{{2}}, \quad 0 < x < {side // 2}")
    s.step("Differentiate with the product and chain rules, then factor.",
           rf"V'(x) = ({side} - 2x)^{{2}} - 4x({side} - 2x) = ({side} - 2x)({side} - 6x)")
    s.step(f"Set $V'(x) = 0$: $x = {side // 2}$ is an endpoint (a flat box with no volume), so the only critical "
           f"point inside is $x = {x}$. $V$ is $0$ at both ends, so this is the maximum.",
           rf"x = \frac{{{side}}}{{6}} = {x}")
    if ask_vol:
        s.step("Evaluate the volume there.", f"V({x}) = {x}({side} - {2 * x})^{{2}} = {x}({side - 2 * x})^{{2}} = {vol}")
        forms = _with_units([str(vol)], ["cm^3", "cubic centimeters", "cubic cm"])
    else:
        forms = _with_units([str(x)], ["cm", "centimeters"])
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_optimization.variant("fencing")
def _optimization_fencing():
    """Maximize a fenced rectangle's area: against a wall, or with a divider."""
    s = Steps()
    if random.random() < 0.5:
        L = 4 * random.randint(5, 50)
        x, y, area = L // 4, L // 2, L * L // 8
        ask = random.choice(["area", "width"])
        problem = (
            f"A farmer has ${L}$ meters of fencing to enclose a rectangular field along a straight river; no fence is "
            "needed along the river. "
            + ("What is the largest area that can be enclosed, in square meters?" if ask == "area"
               else "To enclose the largest area, how long should each side perpendicular to the river be, in meters?")
        )
        s.step("Let $x$ be each side perpendicular to the river and $y$ the side parallel to it. The fence gives the "
               "constraint, so solve it for $y$.", rf"2x + y = {L} \implies y = {L} - 2x")
        s.step("Write the area as a function of $x$ alone.", rf"A(x) = x({L} - 2x) = {L}x - 2x^{{2}}")
        s.step("Set $A'(x) = 0$. Since $A''(x) = -4 < 0$, this critical point is a maximum.",
               rf"A'(x) = {L} - 4x = 0 \implies x = {x}, \quad y = {L} - 2({x}) = {y}")
    else:
        L = 12 * random.randint(2, 20)
        x, y, area = L // 6, L // 4, L * L // 24
        ask = random.choice(["area", "width"])
        problem = (
            f"A rectangular pen is divided into two parts by a fence parallel to two of its sides. A total of ${L}$ "
            "meters of fencing is used for the outside and the divider. "
            + ("What is the largest total area the pen can have, in square meters?" if ask == "area"
               else "Let $x$ be the length of each of the three parallel fences (two sides and the divider). What value "
                    "of $x$, in meters, gives the largest area?")
        )
        s.step("Let $x$ be the length of each of the three parallel fences and $y$ the length of each of the other "
               "two sides. Solve the fence constraint for $y$.",
               rf"3x + 2y = {L} \implies y = \frac{{{L} - 3x}}{{2}}")
        s.step("Write the area as a function of $x$ alone.",
               rf"A(x) = x \cdot \frac{{{L} - 3x}}{{2}} = {_ftex(Fraction(L, 2))}x - \frac{{3}}{{2}}x^{{2}}")
        s.step("Set $A'(x) = 0$. Since $A''(x) = -3 < 0$, this critical point is a maximum.",
               rf"A'(x) = {L // 2} - 3x = 0 \implies x = {x}, \quad y = {y}")
    if ask == "area":
        s.step("Compute the area.", rf"A = {x} \cdot {y} = {area}")
        forms = _with_units([str(area)], ["m^2", "square meters", "sq m"])
    else:
        forms = _with_units([str(x)], ["m", "meters"])
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_optimization.variant("numbers")
def _optimization_numbers():
    """Two positive numbers with a fixed sum: maximize xy or xy^2."""
    s = Steps()
    if random.random() < 0.5:
        S = 2 * random.randint(3, 30)
        best = S * S // 4
        problem = f"Two positive numbers have a sum of ${S}$. What is the largest possible value of their product?"
        s.step("Call the numbers $x$ and $y$. Use the sum to write $y$ in terms of $x$, then write the product.",
               rf"y = {S} - x, \quad P(x) = x({S} - x) = {S}x - x^{{2}}")
        s.step(r"Set $P'(x) = 0$. Since $P''(x) = -2 < 0$, it is a maximum.",
               rf"P'(x) = {S} - 2x = 0 \implies x = {S // 2}, \quad y = {S // 2}")
        s.step("Compute the product.", rf"P = {S // 2} \cdot {S // 2} = {best}")
    else:
        S = 3 * random.randint(2, 8)
        x, y = S // 3, 2 * S // 3
        best = x * y * y
        problem = (
            f"Two positive numbers $x$ and $y$ have a sum of ${S}$. What is the largest possible value of $xy^{{2}}$?"
        )
        s.step("Use the sum to write $x$ in terms of $y$, then write the quantity as a function of $y$.",
               rf"x = {S} - y, \quad Q(y) = ({S} - y)y^{{2}} = {S}y^{{2}} - y^{{3}}, \quad 0 < y < {S}")
        s.step("Set $Q'(y) = 0$. $Q$ is $0$ at both ends of $(0, " + str(S) + ")$, so the critical point inside is the maximum.",
               rf"Q'(y) = {2 * S}y - 3y^{{2}} = y({2 * S} - 3y) = 0 \implies y = {y}, \quad x = {x}")
        s.step("Compute the value.", rf"xy^{{2}} = {x}({y})^{{2}} = {best}")
    forms = [str(best)]
    s.answer(forms[0])
    return problem, forms[0], s.done(), []


@calc_optimization.variant("surface_area")
def _optimization_surface():
    """A square-based box of fixed volume with the least surface area (closed or open top)."""
    s = Steps()
    closed = random.random() < 0.5
    if closed:
        k = random.randint(2, 10)
        V, x, h = k ** 3, k, k
        area = 6 * k * k
        s.step("With base side $x$ and height $h$, the volume fixes $h$; substitute it into the surface area of all "
               "six faces.", rf"x^{{2}}h = {V} \implies h = \frac{{{V}}}{{x^{{2}}}}, \quad S(x) = 2x^{{2}} + 4xh = 2x^{{2}} + \frac{{{4 * V}}}{{x}}")
        s.step("Set $S'(x) = 0$. $S'$ changes from negative to positive there, so it is a minimum.",
               rf"S'(x) = 4x - \frac{{{4 * V}}}{{x^{{2}}}} = 0 \implies x^{{3}} = {V} \implies x = {x}")
        s.step("Find the height and the surface area.",
               rf"h = \frac{{{V}}}{{{x}^{{2}}}} = {h}, \quad S = 2({x})^{{2}} + 4({x})({h}) = {area}")
    else:
        m = random.randint(1, 6)
        V, x, h = 4 * m ** 3, 2 * m, m
        area = 12 * m * m
        s.step("With base side $x$ and height $h$, the volume fixes $h$; substitute it into the area of the base and "
               "four sides.", rf"x^{{2}}h = {V} \implies h = \frac{{{V}}}{{x^{{2}}}}, \quad S(x) = x^{{2}} + 4xh = x^{{2}} + \frac{{{4 * V}}}{{x}}")
        s.step("Set $S'(x) = 0$. $S'$ changes from negative to positive there, so it is a minimum.",
               rf"S'(x) = 2x - \frac{{{4 * V}}}{{x^{{2}}}} = 0 \implies x^{{3}} = {2 * V} \implies x = {x}")
        s.step("Find the height and the surface area.",
               rf"h = \frac{{{V}}}{{{x}^{{2}}}} = {h}, \quad S = ({x})^{{2}} + 4({x})({h}) = {area}")
    ask_area = random.random() < 0.6
    problem = (
        f"{'A closed' if closed else 'An open-top'} box with a square base must hold ${V}$ cubic inches. "
        + ("What is the least possible surface area of the box, in square inches?" if ask_area
           else "What side length of the base, in inches, makes the surface area as small as possible?")
    )
    if ask_area:
        forms = _with_units([str(area)], ["in^2", "square inches", "sq in"])
    else:
        forms = _with_units([str(x)], ["in", "inches"])
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_optimization.variant("distance")
def _optimization_distance():
    """The point on y = sqrt(x) closest to (a, 0): its x-coordinate, or the minimum distance."""
    a = random.randint(1, 9)
    xs = Fraction(2 * a - 1, 2)
    d2 = Fraction(4 * a - 1, 4)
    ask_x = random.random() < 0.5
    problem = (
        f"Consider the point on the curve $y = \\sqrt{{x}}$ that is closest to the point $({a}, 0)$. "
        + (f"What is its x-coordinate? {_FRACTION_HINT}" if ask_x else f"What is the minimum distance? {_ROUND}")
    )
    s = Steps()
    s.step(r"Minimize the squared distance instead of the distance (same minimizer). A point on the curve is "
           r"$(x, \sqrt{x})$.", rf"D(x) = (x - {a})^{{2}} + (\sqrt{{x}})^{{2}} = (x - {a})^{{2}} + x")
    s.step("Set $D'(x) = 0$. $D''(x) = 2 > 0$, so it is a minimum.",
           rf"D'(x) = 2(x - {a}) + 1 = 0 \implies x = {_ftex(xs)}")
    if ask_x:
        forms = accept.value(xs, var="x")
        forms = accept.words(*forms, num(xs))
    else:
        s.step("Evaluate the squared distance, then take the square root.",
               rf"D\left({_ftex(xs)}\right) = \left({_ftex(xs - a)}\right)^{{2}} + {_ftex(xs)} = {_ftex(d2)}, "
               rf"\quad d = \sqrt{{{_ftex(d2)}}} = \frac{{\sqrt{{{4 * a - 1}}}}}{{2}} \approx {num(math.sqrt(4 * a - 1) / 2)}")
        forms = [num(math.sqrt(4 * a - 1) / 2)]
        s.answer(forms[0], lead=_ROUNDED)
        return problem, forms[0], s.done(), []
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ================================= 5.12 =================================

Y1SQ = "(y')^{2}"


def _conic_tex(terms):
    """``[(coef, body), ...]`` -> LaTeX with clean signs, dropping zero terms."""
    return _join([_coef(c, b) for c, b in terms if c != 0])


def _ellipse():
    """``p(x - h)^2 + q(y - k)^2 = p m^2`` expanded: returns (p, q, h, k, m, tex)."""
    p, q = random.choice([(1, 1), (1, 1), (1, 2), (2, 1), (1, 4), (4, 1), (1, 3), (3, 1), (2, 3)])
    h, k, m = random.randint(-4, 4), random.randint(-4, 4), random.randint(1, 4)
    rhs = p * m * m - p * h * h - q * k * k
    tex = _conic_tex([(p, "x^{2}"), (q, "y^{2}"), (-2 * p * h, "x"), (-2 * q * k, "y")]) + f" = {rhs}"
    return p, q, h, k, m, tex


def _ellipse_derivative_step(s, p, q, h, k):
    num_tex = _conic_tex([(2 * p, "x"), (-2 * p * h, "")])
    den_tex = _conic_tex([(2 * q, "y"), (-2 * q * k, "")])
    s.step(r"Differentiate both sides implicitly ($\frac{d}{dx}y^{2} = 2y\frac{dy}{dx}$) and solve for "
           r"$\frac{dy}{dx}$.", rf"\frac{{dy}}{{dx}} = -\frac{{{num_tex}}}{{{den_tex}}}")


@register
@with_variants
def calc_implicit_curve_behavior():
    r"""Behavior of Implicit Curves

    x-values where an implicit curve has horizontal tangent lines.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | At what x-value(s) does $x^{2} + xy + y^{2} = 12$ have a horizontal tangent line? | -2, 2 |
    """
    s = Steps()
    if random.random() < 0.5:
        p, q, h, k, m, tex = _ellipse()
        xs = [h]
        problem = f"At what x-value(s) does the curve ${tex}$ have a horizontal tangent line? {_LIST_HINT}"
        _ellipse_derivative_step(s, p, q, h, k)
        s.step(r"A horizontal tangent has $\frac{dy}{dx} = 0$: the numerator is $0$ while the denominator isn't.",
               rf"{_conic_tex([(2 * p, 'x'), (-2 * p * h, '')])} = 0 \implies x = {h}")
        s.step(f"At $x = {h}$ the curve has points with $y \\neq {k}$, so the denominator is nonzero there.")
    else:
        sg, m = random.choice([1, -1]), random.randint(1, 4)
        K = 3 * m * m
        tex = f"x^{{2}} {'+' if sg > 0 else '-'} xy + y^{{2}} = {K}"
        xs = [-m, m]
        problem = f"At what x-value(s) does the curve ${tex}$ have a horizontal tangent line? {_LIST_HINT}"
        num_tex = _conic_tex([(2, "x"), (sg, "y")])
        den_tex = _conic_tex([(sg, "x"), (2, "y")])
        s.step(r"Differentiate implicitly, using the product rule on $xy$, and solve for $\frac{dy}{dx}$.",
               rf"\frac{{dy}}{{dx}} = -\frac{{{num_tex}}}{{{den_tex}}}")
        s.step(r"A horizontal tangent needs $\frac{dy}{dx} = 0$: set the numerator to $0$.",
               rf"{num_tex} = 0 \implies y = {_coef(-2 * sg, 'x')}")
        s.step("Substitute into the curve's equation and solve for $x$.",
               rf"x^{{2}} {'+' if sg > 0 else '-'} x({_coef(-2 * sg, 'x')}) + 4x^{{2}} = 3x^{{2}} = {K} \implies x = \pm {m}")
    forms = accept.values(xs, var="x")
    s.answer(forms[0], lead="The x-value(s) are")
    return problem, forms[0], s.done(), forms[1:]


@calc_implicit_curve_behavior.variant("vertical_tangent")
def _implicit_vertical():
    """x-values where an implicit curve has vertical tangent lines."""
    s = Steps()
    if random.random() < 0.5:
        p, q, h, k, m, tex = _ellipse()
        xs = [h - m, h + m]
        problem = f"At what x-value(s) does the curve ${tex}$ have a vertical tangent line? {_LIST_HINT}"
        _ellipse_derivative_step(s, p, q, h, k)
        s.step(r"A vertical tangent is where the denominator of $\frac{dy}{dx}$ is $0$ (and the numerator isn't).",
               rf"{_conic_tex([(2 * q, 'y'), (-2 * q * k, '')])} = 0 \implies y = {k}")
        rhs = p * m * m - p * h * h - q * k * k
        lin = _conic_tex([(p, "x^{2}"), (-2 * p * h, "x"), (-q * k * k, "")])
        square = _coef(p, _lin_factor(h) + "^{2}")
        s.step(f"Substitute $y = {k}$ into the curve's equation, complete the square, and solve for $x$.",
               rf"{lin} = {rhs} \implies {square} = {p * m * m} \implies x = {h} \pm {m}")
    else:
        sg, m = random.choice([1, -1]), random.randint(1, 4)
        K = 3 * m * m
        tex = f"x^{{2}} {'+' if sg > 0 else '-'} xy + y^{{2}} = {K}"
        xs = [-2 * m, 2 * m]
        problem = f"At what x-value(s) does the curve ${tex}$ have a vertical tangent line? {_LIST_HINT}"
        num_tex = _conic_tex([(2, "x"), (sg, "y")])
        den_tex = _conic_tex([(sg, "x"), (2, "y")])
        s.step(r"Differentiate implicitly, using the product rule on $xy$, and solve for $\frac{dy}{dx}$.",
               rf"\frac{{dy}}{{dx}} = -\frac{{{num_tex}}}{{{den_tex}}}")
        s.step(r"A vertical tangent is where the denominator is $0$: solve for $x$ in terms of $y$.",
               rf"{den_tex} = 0 \implies x = {_coef(-2 * sg, 'y')}")
        s.step("Substitute into the curve's equation, solve for $y$, then find $x$.",
               rf"4y^{{2}} - 2y^{{2}} + y^{{2}} = 3y^{{2}} = {K} \implies y = \pm {m} \implies x = {_coef(-2 * sg, 'y')} = \pm {2 * m}")
    forms = accept.values(xs, var="x")
    s.answer(forms[0], lead="The x-value(s) are")
    return problem, forms[0], s.done(), forms[1:]


@calc_implicit_curve_behavior.variant("second_derivative")
def _implicit_second_derivative():
    """d^2y/dx^2 at a point on p x^2 + q y^2 = R, or on xy = k."""
    s = Steps()
    if random.random() < 0.3:
        x0, y0 = _nonzero(-5, 5), _nonzero(-5, 5)
        K = x0 * y0
        problem = (
            f"For the curve $xy = {K}$, find $\\frac{{d^{{2}}y}}{{dx^{{2}}}}$ at the point $({x0}, {y0})$. {_FRACTION_HINT}"
        )
        y1 = Fraction(-y0, x0)
        y2 = -2 * y1 / x0
        s.step(r"Differentiate implicitly with the product rule and solve for $y'$.",
               r"y + xy' = 0 \implies y' = -\frac{y}{x}")
        s.step(f"At $({x0}, {y0})$:", rf"y' = -\frac{{{y0}}}{{{x0}}} = {_ftex(y1)}")
        s.step("Differentiate $y + xy' = 0$ again (product rule on $xy'$) and solve for $y''$.",
               r"y' + y' + xy'' = 0 \implies y'' = -\frac{2y'}{x}")
        s.substitute(rf"y'' = -\frac{{2\left({_ftex(y1)}\right)}}{{{x0}}} = {_ftex(y2)}",
                     text="Substitute $x = " + str(x0) + "$ and the value of $y'$.")
    else:
        p, q = random.choice([(1, 1), (1, 1), (1, 2), (2, 1), (1, 3), (3, 1), (1, -1), (2, -1), (1, -2)])
        while True:
            x0, y0 = random.randint(-4, 4), _nonzero(-4, 4)
            R = p * x0 * x0 + q * y0 * y0
            # Keep the answer's denominator small: y'' = -pR / (q^2 y^3).
            if R != 0 and Fraction(-p * R, q * q * y0 ** 3).denominator <= 100:
                break
        tex = _conic_tex([(p, "x^{2}"), (q, "y^{2}")]) + f" = {R}"
        problem = (
            f"For the curve ${tex}$, find $\\frac{{d^{{2}}y}}{{dx^{{2}}}}$ at the point $({x0}, {y0})$. {_FRACTION_HINT}"
        )
        y1 = Fraction(-p * x0, q * y0)
        y2 = -(p + q * y1 * y1) / (q * y0)
        first =_conic_tex([(p, "x"), (q, "yy'")])
        s.step(r"Differentiate implicitly (chain rule: $\frac{d}{dx}y^{2} = 2yy'$), divide by $2$, and solve for $y'$.",
               rf"{first} = 0 \implies y' = -\frac{{{_coef(p, 'x')}}}{{{_coef(q, 'y')}}}")
        top = _coef(p, f"({x0})") if x0 else "0"
        s.step(f"At $({x0}, {y0})$:", rf"y' = -\frac{{{top}}}{{{_coef(q, f'({y0})')}}} = {_ftex(y1)}")
        second = _conic_tex([(p, ""), (q, "(y')^{2}"), (q, "yy''")])
        s.step(r"Differentiate again; the product rule on $yy'$ gives $(y')^{2} + yy''$. Solve for $y''$.",
               rf"{second} = 0 \implies y'' = -\frac{{{_conic_tex([(p, ''), (q, Y1SQ)])}}}{{{_coef(q, 'y')}}}")
        y1sq = f"\\left({_ftex(y1)}\\right)^{{2}}"
        s.substitute(rf"y'' = -\frac{{{_conic_tex([(p, ''), (q, y1sq)])}}}{{{_coef(q, f'({y0})')}}} = {_ftex(y2)}",
                     text=f"Substitute $y = {y0}$ and $y' = {_ftex(y1)}$.")
    forms = accept.value(y2)
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]
