r"""AP Calculus generators for Units 6-8: integration, differential equations, applications.

Fills AP Calculus AB/BC gaps (BC-only topics included): the derivative of an
accumulation function, partial fractions, improper integrals, slope fields,
Euler's method, logistic growth, washer volumes and arc length. Each generator
returns ``(problem, solution, steps, accepted)``; see ``generators/__init__.py``
for the step-writing guide and ``_accept`` for the accepted answer forms.
"""
import math
import random
from fractions import Fraction

from . import _accept as accept
from ._format import frac_from, num
from ._registry import register
from ._steps import Steps, paren
from ._variants import with_variants
from .calculus import _at, _coef, _ftex, _join, _poly_deriv, _poly_eval, _poly_sub, _poly_tex

_FRACTION_HINT = "Express your answer as a fraction in the form a/b, or an integer."
_ROUND = "Round your answer to the nearest thousandth."
_ROUNDED = "Rounded to the nearest thousandth, the answer is"


def _nz(lo, hi):
    return random.choice([i for i in range(lo, hi + 1) if i != 0])


def _rand_poly(degree, lo=-5, hi=5):
    poly = {e: random.randint(lo, hi) for e in range(degree)}
    poly[degree] = _nz(lo, hi)
    return poly


def _xm(root, var="x"):
    """``x - root`` in LaTeX: ``x - 3``, ``x + 2``, or ``x`` for a zero root."""
    return _poly_tex({1: 1, 0: -root}, var)


def _factor(root, var="x"):
    """The factor ``(x - root)``, or just ``x`` for a zero root."""
    return var if root == 0 else f"({_xm(root, var)})"


def _dec(value):
    """An exact value with at most three decimals, as typed (``2.75``)."""
    value = Fraction(value)
    assert (value * 1000).denominator == 1, value
    return num(value)


def _dec_coef(value, body):
    """``value`` (a short decimal) times ``body``, dropping a unit coefficient."""
    if value == 1:
        return body
    if value == -1:
        return f"-{body}"
    return f"{_dec(value)}{body}"


def _exact3(value):
    return (Fraction(value) * 1000).denominator == 1


# ===================== 1. FTC: derivative of an integral (AP 6.4-6.6) =====================

# (n, c, k): c^n + k is a perfect square, so sqrt(t^n + k) at t = c is an integer.
_SQRT_CASES = [(2, 0, 4), (2, 1, 3), (2, 1, 8), (2, 2, 5), (2, 2, 12), (2, 3, 7), (2, 3, 16),
               (2, 4, 9), (3, 1, 3), (3, 1, 8), (3, 2, 1), (3, 2, 8), (3, 3, 9)]


def _integrand(min_c=-3, max_c=3):
    r"""A random integrand: ``(tex in t, tex in x, c, f(c), evaluation tex)``.

    Either a small polynomial or a root you can't antidifferentiate, e.g.
    $\sqrt{t^3 + 1}$, evaluated where it's an integer.
    """
    if random.random() < 0.55:
        f = _rand_poly(random.randint(1, 2))
        c = random.randint(min_c, max_c)
        f_t, f_x = _poly_tex(f, "t"), _poly_tex(f)
        if len(f) > 1 and sum(1 for v in f.values() if v) > 1:
            f_t = rf"\left({f_t}\right)"
        return f_t, f_x, c, _poly_eval(f, c), _at(f, c)
    n, c, k = random.choice(_SQRT_CASES)
    if n == 2 and random.random() < 0.5:
        c = -c
    value = math.isqrt(c ** n + k)
    ev = rf"\sqrt{{{paren(c)}^{{{n}}} + {k}}} = \sqrt{{{c ** n + k}}} = {value}"
    return rf"\sqrt{{t^{{{n}}} + {k}}}", rf"\sqrt{{x^{{{n}}} + {k}}}", c, value, ev


@register
@with_variants
def calc_ftc_derivative(min_c=-3, max_c=3):
    r"""Fundamental Theorem of Calculus: Derivative of an Integral

    $g(x) = \int_a^x f(t)\,dt$ has $g'(x) = f(x)$; evaluate at a point. The
    integrand is a polynomial or a root with no elementary antiderivative.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Let $g(x) = \int_{1}^{x} \sqrt{t^{3} + 1} \, dt$. Find $g'(2)$. | $3$ |
    """
    f_t, f_x, c, value, ev = _integrand(min_c, max_c)
    a = random.randint(0, 2) if "sqrt" in f_t else random.randint(-2, 2)
    problem = rf"Let $g(x) = \int_{{{a}}}^{{x}} {f_t} \, dt$. Find $g'({c})$."
    s = Steps()
    s.formula("The Fundamental Theorem of Calculus (Part 1)", r"\frac{d}{dx}\int_a^x f(t)\,dt = f(x)")
    s.step("So $g'$ is the integrand with $t$ replaced by $x$; the lower limit doesn't matter.",
           rf"g'(x) = {f_x}")
    s.step(f"Evaluate at $x = {c}$.", rf"g'({c}) = {ev}")
    solution = frac_from(value)
    s.answer(solution)
    return problem, solution, s.done(), []


@calc_ftc_derivative.variant("chain_rule")
def _ftc_chain_rule():
    r"""Upper (or lower) limit $u(x)$: $\frac{d}{dx}\int_a^{u(x)} f(t)\,dt = f(u(x))\,u'(x)$."""
    kind = random.choice(["square", "cube", "linear"])
    if kind == "square":
        u, c, f = {2: 1}, random.choice([-2, -1, 1, 2]), _rand_poly(1, -4, 4)
    elif kind == "cube":
        u, c, f = {3: 1}, random.choice([-1, 1, 2]), _rand_poly(1, -3, 3)
    else:
        u, c, f = {1: random.choice([2, 3, -2])}, random.choice([-2, -1, 1, 2]), _rand_poly(random.randint(1, 2), -4, 4)
    a = random.randint(-2, 2)
    lower = random.random() < 0.3
    u_tex, du = _poly_tex(u), _poly_deriv(u)
    uc, duc = _poly_eval(u, c), _poly_eval(du, c)
    fu = _poly_eval(f, uc)
    sign = -1 if lower else 1
    value = sign * fu * duc
    limits = rf"\int_{{{u_tex}}}^{{{a}}}" if lower else rf"\int_{{{a}}}^{{{u_tex}}}"
    f_t = rf"\left({_poly_tex(f, 't')}\right)" if sum(1 for v in f.values() if v) > 1 else _poly_tex(f, "t")
    problem = rf"Let $h(x) = {limits} {f_t} \, dt$. Find $h'({c})$."
    s = Steps()
    if lower:
        s.step("Swap the limits so $x$ is in the upper limit; swapping changes the sign.",
               rf"h(x) = -\int_{{{a}}}^{{{u_tex}}} {f_t} \, dt")
    s.formula("The Fundamental Theorem of Calculus with the chain rule",
              r"\frac{d}{dx}\int_a^{u(x)} f(t)\,dt = f(u(x)) \cdot u'(x)")
    lead = "-" if lower else ""
    s.step(f"Here $u(x) = {u_tex}$, so $u'(x) = {_poly_tex(du)}$.",
           rf"h'(x) = {lead}\left({_poly_sub(f, u_tex)}\right) \cdot {paren(_poly_tex(du))}")
    s.step(f"Evaluate at $x = {c}$: $u({c}) = {uc}$ and $u'({c}) = {duc}$.",
           rf"h'({c}) = {lead}f({uc}) \cdot {paren(duc)} = {lead}({fu}) \cdot {paren(duc)} = {value}")
    solution = str(value)
    s.answer(solution)
    return problem, solution, s.done(), []


@calc_ftc_derivative.variant("lower_limit")
def _ftc_lower_limit():
    r"""$x$ in the lower limit: $\frac{d}{dx}\int_x^b f(t)\,dt = -f(x)$."""
    f_t, f_x, c, value, ev = _integrand()
    b = random.randint(3, 5)
    problem = rf"Let $g(x) = \int_{{x}}^{{{b}}} {f_t} \, dt$. Find $g'({c})$."
    s = Steps()
    s.step("Swap the limits so $x$ is the upper limit; swapping changes the sign.",
           rf"g(x) = -\int_{{{b}}}^{{x}} {f_t} \, dt")
    s.formula("By the Fundamental Theorem of Calculus, the derivative", rf"g'(x) = -\left({f_x}\right)")
    s.step(f"Evaluate at $x = {c}$.", rf"f({c}) = {ev} \Rightarrow g'({c}) = -f({c}) = {_ftex(-value)}")
    solution = frac_from(-value)
    s.answer(solution)
    return problem, solution, s.done(), []


def _ftc_quadratic():
    """A quadratic integrand k(t - p)(t - q) with integer roots p < q."""
    p, q = sorted(random.sample(range(-4, 5), 2))
    k = random.choice([1, -1, 2, -2, 3, -3])
    f = {2: k, 1: -k * (p + q), 0: k * p * q}
    a = random.randint(-2, 2)
    return p, q, k, f, a


def _sign_chart(s, f, k, p, q):
    factored = _coef(k, f"{_factor(p)}{_factor(q)}")
    s.formula("By the Fundamental Theorem of Calculus, the derivative", rf"g'(x) = {_poly_tex(f)}")
    s.step("Factor to find the critical points, where $g'(x) = 0$.",
           rf"g'(x) = {factored} = 0 \Rightarrow x = {p}, \; x = {q}")
    outer, inner = ("+", "-") if k > 0 else ("-", "+")
    s.step(f"Test the sign of $g'$ on each side: it is ${outer}$ for $x < {p}$, ${inner}$ between "
           f"${p}$ and ${q}$, and ${outer}$ for $x > {q}$.")


@calc_ftc_derivative.variant("relative_extremum")
def _ftc_relative_extremum():
    """Where an accumulation function has a relative max/min: g' = f changes sign."""
    p, q, k, f, a = _ftc_quadratic()
    want = random.choice(["maximum", "minimum"])
    x = p if (want == "maximum") == (k > 0) else q
    problem = (rf"Let $g(x) = \int_{{{a}}}^{{x}} \left({_poly_tex(f, 't')}\right) dt$. "
               f"At what value of $x$ does $g$ have a relative {want}?")
    s = Steps()
    _sign_chart(s, f, k, p, q)
    change = "positive to negative" if want == "maximum" else "negative to positive"
    s.step(f"$g$ has a relative {want} where $g'$ changes from {change}: at $x = {x}$.")
    forms = accept.value(x, var="x")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_ftc_derivative.variant("increasing_interval")
def _ftc_increasing_interval():
    """Where an accumulation function increases (g' = f > 0) or decreases."""
    p, q, k, f, a = _ftc_quadratic()
    want = random.choice(["increasing", "decreasing"])
    problem = (rf"Let $g(x) = \int_{{{a}}}^{{x}} \left({_poly_tex(f, 't')}\right) dt$. "
               f"On what open interval or intervals is $g$ {want}? Answer in interval notation, "
               "such as (a, b), using U for a union and inf for infinity.")
    s = Steps()
    _sign_chart(s, f, k, p, q)
    need = "+" if want == "increasing" else "-"
    middle = "-" if k > 0 else "+"
    if need == middle:
        forms = accept.interval(p, q, either_ends=True)
        s.step(f"$g$ is {want} where $g'$ is ${need}$: between ${p}$ and ${q}$.")
    else:
        forms = accept.union([(None, p), (q, None)], either_ends=True)
        s.step(f"$g$ is {want} where $g'$ is ${need}$: for $x < {p}$ and for $x > {q}$.")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ===================== 2. Integration by partial fractions (AP 6.12, BC) =====================

def _partial_setup():
    """p != q roots and integer A, B; the numerator A(x - q) + B(x - p)."""
    p, q = random.sample(range(-5, 6), 2)
    A, B = _nz(-5, 5), _nz(-5, 5)
    N = {1: A + B, 0: -(A * q + B * p)}
    D = {2: 1, 1: -(p + q), 0: p * q}
    return p, q, A, B, N, D


def _cover_up_steps(s, p, q, A, B, N, D):
    s.step("Factor the denominator.", rf"{_poly_tex(D)} = {_factor(p)}{_factor(q)}")
    s.step("Write the fraction as a sum of partial fractions and clear the denominators.",
           rf"\frac{{{_poly_tex(N)}}}{{{_factor(p)}{_factor(q)}}} = \frac{{A}}{{{_xm(p)}}} + \frac{{B}}{{{_xm(q)}}}"
           rf"\;\Rightarrow\; {_poly_tex(N)} = A{_factor(q)} + B{_factor(p)}")
    s.step(f"Substitute $x = {p}$ to zero out the $B$ term.",
           rf"{_at(N, p)} = A({p} - {paren(q)}) \Rightarrow A = {A}")
    s.step(f"Substitute $x = {q}$ to zero out the $A$ term.",
           rf"{_at(N, q)} = B({q} - {paren(p)}) \Rightarrow B = {B}")


def _ln_terms(A, p, B, q, bars=True):
    """``A\\ln|x - p| + B\\ln|x - q|`` in LaTeX (``bars=False``: p, q are the log arguments)."""
    def term(c, inner):
        arg = rf"|{_xm(inner)}|" if bars else f" {_ftex(inner)}"
        return _coef(c, rf"\ln{arg}")
    return _join([term(A, p), term(B, q)])


@register
@with_variants
def calc_partial_fractions():
    r"""Integration by Partial Fractions

    Decompose $\frac{ax + b}{(x - p)(x - q)}$ into $\frac{A}{x - p} + \frac{B}{x - q}$,
    either as a decomposition or as the coefficients of the logs in the integral.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | $\int \frac{5x - 4}{x^{2} - x - 2} \, dx = A\ln|x - 2| + B\ln|x + 1| + C$. Find $A$ and $B$. Answer as an ordered pair (A, B). | $(2, 3)$ |
    """
    p, q, A, B, N, D = _partial_setup()
    frac_tex = rf"\frac{{{_poly_tex(N)}}}{{{_poly_tex(D)}}}"
    if random.random() < 0.5:
        problem = (rf"$\int {frac_tex} \, dx = A\ln|{_xm(p)}| + B\ln|{_xm(q)}| + C$. "
                   "Find the constants $A$ and $B$. Answer as an ordered pair (A, B).")
        integral = True
    else:
        problem = (rf"Find the constants $A$ and $B$ such that "
                   rf"${frac_tex} = \frac{{A}}{{{_xm(p)}}} + \frac{{B}}{{{_xm(q)}}}$. "
                   "Answer as an ordered pair (A, B).")
        integral = False
    s = Steps()
    _cover_up_steps(s, p, q, A, B, N, D)
    if integral:
        s.step(r"Integrate each term with $\int \frac{1}{x - p} \, dx = \ln|x - p|$.",
               rf"\int {frac_tex} \, dx = {_ln_terms(A, p, B, q)} + C")
    forms = accept.pair(A, B, names=("A", "B"))
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_partial_fractions.variant("definite")
def _partial_definite():
    """A definite integral by partial fractions, on an interval avoiding both poles."""
    while True:
        p, q, A, B, N, D = _partial_setup()
        c = random.randint(-3, 5)
        d = random.randint(c + 1, min(c + 3, 7))
        if any(c <= r <= d for r in (p, q)):
            continue
        r1, r2 = Fraction(abs(d - p), abs(c - p)), Fraction(abs(d - q), abs(c - q))
        value = A * math.log(r1) + B * math.log(r2)
        if abs(value) >= 0.01:
            break
    frac_tex = rf"\frac{{{_poly_tex(N)}}}{{{_poly_tex(D)}}}"
    problem = rf"Evaluate $\int_{{{c}}}^{{{d}}} {frac_tex} \, dx$. {_ROUND}"
    s = Steps()
    _cover_up_steps(s, p, q, A, B, N, D)
    s.step("Integrate each term, then evaluate from the lower to the upper limit.",
           rf"\left[{_ln_terms(A, p, B, q)}\right]_{{{c}}}^{{{d}}}")
    s.step(r"Combine the logs with $\ln a - \ln b = \ln \frac{a}{b}$.",
           rf"{_ln_terms(A, r1, B, r2, bars=False)} \approx {num(value)}")
    solution = num(value)
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done(), []


# ===================== 3. Improper integrals (AP 6.13, BC) =====================

_DIVERGES = ("diverges", "divergent", "diverge", "does not converge", "DNE", "does not exist",
             "inf", "infinity", "+inf", "+infinity", "oo", "∞", "positive infinity")
_IMPROPER_HINT = ("If it converges, give its value as a fraction in the form a/b or an integer; "
                  "if it diverges, type diverges.")


def _improper_answer(value):
    """``(solution, accepted)``: the value (or "diverges") and its other spellings."""
    if value is None:
        forms = accept.words(*_DIVERGES)
    else:
        v = frac_from(value)
        forms = accept.words(v, f"converges to {v}")
    return forms[0], forms[1:]


def _xpow_tex(p):
    """``x^p`` for a rational p, as LaTeX: ``x``, ``\\sqrt{x}``, ``x^{3/2}``."""
    p = Fraction(p)
    if p == 1:
        return "x"
    if p == Fraction(1, 2):
        return r"\sqrt{x}"
    return f"x^{{{frac_from(p)}}}"


def _unit(c):
    """A coefficient in front of a term: blank for 1, a minus sign for -1."""
    return {1: "", -1: "-"}.get(Fraction(c), _ftex(c))


def _diverge_steps(s):
    s.step("The limit is infinite, so the improper integral diverges.")


@register
@with_variants
def calc_improper_integral():
    r"""Improper Integrals

    $\int_L^\infty \frac{k}{x^p}\,dx$: converges to $\frac{kL^{1-p}}{p-1}$ when
    $p > 1$, diverges when $p \le 1$.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Evaluate $\int_{1}^{\infty} \frac{6}{x^{3}} \, dx$. If it converges, give its value ...; if it diverges, type diverges. | $3$ |
    """
    k = random.randint(1, 9)
    if random.random() < 0.7:
        p, L = random.choice([(2, 1), (2, 2), (2, 3), (3, 1), (3, 2), (4, 1),
                              (Fraction(3, 2), 1), (Fraction(5, 2), 1), (Fraction(4, 3), 1), (Fraction(5, 4), 1)])
    else:
        p, L = random.choice([(1, 1), (1, 2), (Fraction(1, 2), 1), (Fraction(2, 3), 1)])
    p = Fraction(p)
    kl = "" if k == 1 else k
    problem = rf"Evaluate $\int_{{{L}}}^{{\infty}} \frac{{{k}}}{{{_xpow_tex(p)}}} \, dx$. {_IMPROPER_HINT}"
    s = Steps()
    s.step("An integral to infinity is a limit of definite integrals.",
           rf"\int_{{{L}}}^{{\infty}} \frac{{{k}}}{{{_xpow_tex(p)}}} \, dx = "
           rf"\lim_{{b \to \infty}} \int_{{{L}}}^{{b}} {_coef(k, f"x^{{{frac_from(-p)}}}")} \, dx")
    if p == 1:
        s.step(r"The antiderivative of $\frac{1}{x}$ is $\ln x$.",
               rf"\lim_{{b \to \infty}} {kl}\left(\ln b - \ln {L}\right)")
        s.step(r"As $b \to \infty$, $\ln b \to \infty$.", rf"\lim_{{b \to \infty}} {kl}\left(\ln b - \ln {L}\right) = \infty")
        _diverge_steps(s)
        value = None
    else:
        e = 1 - p
        s.step(r"Integrate with the power rule $\int x^n \, dx = \frac{x^{n+1}}{n+1}$.",
               rf"\lim_{{b \to \infty}} \left[{_unit(k / e)}x^{{{frac_from(e)}}}\right]_{{{L}}}^{{b}}")
        if p < 1:
            s.step(f"The exponent ${frac_from(e)}$ is positive, so $b^{{{frac_from(e)}}} \\to \\infty$ as $b \\to \\infty$.",
                   rf"\lim_{{b \to \infty}} {_unit(k / e)}\left(b^{{{frac_from(e)}}} - {L}\right) = \infty")
            _diverge_steps(s)
            value = None
        else:
            value = k * Fraction(L) ** e.numerator / -e if e.denominator == 1 else Fraction(k) / -e
            s.step(f"Since $p = {frac_from(p)} > 1$, the exponent is negative and $b^{{{frac_from(e)}}} \\to 0$.",
                   rf"0 - \left({_ftex(k / e)}\right)({L})^{{{frac_from(e)}}} = {_ftex(value)}")
    solution, accepted = _improper_answer(value)
    s.answer(solution)
    return problem, solution, s.done(), accepted


@calc_improper_integral.variant("exponential")
def _improper_exponential():
    r"""$\int_0^\infty k e^{-ax}\,dx = \frac{k}{a}$, $\int_0^\infty kxe^{-ax^2}\,dx = \frac{k}{2a}$, or $ke^{ax}$ (diverges)."""
    k, a = random.randint(1, 9), random.randint(1, 5)
    kind = random.choices(["decay", "gauss", "growth"], [5, 3, 2])[0]
    kt = "" if k == 1 else str(k)
    at = "" if a == 1 else str(a)
    s = Steps()
    if kind == "decay":
        integrand = rf"{kt}e^{{-{at}x}}"
        s.step("Write the improper integral as a limit.", rf"\lim_{{b \to \infty}} \int_{{0}}^{{b}} {integrand} \, dx")
        s.step(rf"Integrate: $\int e^{{-{at}x}} \, dx = -\frac{{1}}{{{a}}}e^{{-{at}x}}$.",
               rf"\lim_{{b \to \infty}} \left[{_unit(Fraction(-k, a))}e^{{-{at}x}}\right]_{{0}}^{{b}}")
        value = Fraction(k, a)
        s.step(rf"As $b \to \infty$, $e^{{-{at}b}} \to 0$, and $e^0 = 1$.", rf"0 - \left({_ftex(Fraction(-k, a))}\right) = {_ftex(value)}")
    elif kind == "gauss":
        integrand = rf"{kt}xe^{{-{at}x^{{2}}}}"
        s.step("Write the improper integral as a limit.", rf"\lim_{{b \to \infty}} \int_{{0}}^{{b}} {integrand} \, dx")
        s.step(rf"Substitute $u = {at}x^2$, $du = {2 * a}x \, dx$.",
               rf"\lim_{{b \to \infty}} \left[{_unit(Fraction(-k, 2 * a))}e^{{-{at}x^{{2}}}}\right]_{{0}}^{{b}}")
        value = Fraction(k, 2 * a)
        s.step(rf"As $b \to \infty$, $e^{{-{at}b^2}} \to 0$, and $e^0 = 1$.",
               rf"0 - \left({_ftex(Fraction(-k, 2 * a))}\right) = {_ftex(value)}")
    else:
        integrand = rf"{kt}e^{{{at}x}}"
        s.step("Write the improper integral as a limit.", rf"\lim_{{b \to \infty}} \int_{{0}}^{{b}} {integrand} \, dx")
        s.step(rf"Integrate: $\int e^{{{at}x}} \, dx = {'' if a == 1 else rf'\frac{{1}}{{{a}}}'}e^{{{at}x}}$.",
               rf"\lim_{{b \to \infty}} {_unit(Fraction(k, a))}\left(e^{{{at}b}} - 1\right) = \infty")
        _diverge_steps(s)
        value = None
    problem = rf"Evaluate $\int_{{0}}^{{\infty}} {integrand} \, dx$. {_IMPROPER_HINT}"
    solution, accepted = _improper_answer(value)
    s.answer(solution)
    return problem, solution, s.done(), accepted


@calc_improper_integral.variant("infinite_integrand")
def _improper_infinite_integrand():
    r"""$\int_0^L \frac{k}{x^p}\,dx$: converges when $p < 1$, diverges when $p \ge 1$."""
    k = random.randint(1, 9)
    if random.random() < 0.7:
        # (p, base): L = base^(denominator of p), so L^(1-p) is an integer.
        p, base = random.choice([(Fraction(1, 2), 1), (Fraction(1, 2), 2), (Fraction(1, 2), 3), (Fraction(1, 3), 1),
                                 (Fraction(1, 3), 2), (Fraction(2, 3), 1), (Fraction(2, 3), 2), (Fraction(1, 4), 1),
                                 (Fraction(3, 4), 1), (Fraction(1, 4), 2)])
        L = base ** p.denominator
    else:
        p, L = random.choice([(Fraction(1), 1), (Fraction(1), 2), (Fraction(2), 1), (Fraction(3, 2), 1), (Fraction(3, 2), 4)])
    kl = "" if k == 1 else k
    problem = rf"Evaluate $\int_{{0}}^{{{L}}} \frac{{{k}}}{{{_xpow_tex(p)}}} \, dx$. {_IMPROPER_HINT}"
    s = Steps()
    s.step(r"The integrand is unbounded at $x = 0$, so write the integral as a limit as the lower limit approaches $0$.",
           rf"\lim_{{a \to 0^+}} \int_{{a}}^{{{L}}} {_coef(k, f"x^{{{frac_from(-p)}}}")} \, dx")
    e = 1 - p
    if p == 1:
        s.step(r"The antiderivative of $\frac{1}{x}$ is $\ln x$.", rf"\lim_{{a \to 0^+}} {kl}\left(\ln {L} - \ln a\right)")
        s.step(r"As $a \to 0^+$, $\ln a \to -\infty$.", rf"\lim_{{a \to 0^+}} {kl}\left(\ln {L} - \ln a\right) = \infty")
        _diverge_steps(s)
        value = None
    else:
        s.step(r"Integrate with the power rule $\int x^n \, dx = \frac{x^{n+1}}{n+1}$.",
               rf"\lim_{{a \to 0^+}} \left[{_unit(k / e)}x^{{{frac_from(e)}}}\right]_{{a}}^{{{L}}}")
        if p > 1:
            s.step(f"The exponent ${frac_from(e)}$ is negative, so $a^{{{frac_from(e)}}} \\to \\infty$ as $a \\to 0^+$.",
                   rf"\lim_{{a \to 0^+}} {_unit(-k / e)}\left(a^{{{frac_from(e)}}} - {L}^{{{frac_from(e)}}}\right) = \infty")
            _diverge_steps(s)
            value = None
        else:
            root = round(L ** (1 / p.denominator))
            power = Fraction(root) ** (p.denominator - p.numerator)
            value = Fraction(k) / e * power
            s.step(f"Since $p = {frac_from(p)} < 1$, the exponent is positive and $a^{{{frac_from(e)}}} \\to 0$.",
                   rf"{_unit(k / e)}\left({L}^{{{frac_from(e)}}} - 0\right) = {_ftex(k / e)} \cdot {_ftex(power)} = {_ftex(value)}")
    solution, accepted = _improper_answer(value)
    s.answer(solution)
    return problem, solution, s.done(), accepted


# ===================== 4. Slope fields (AP 7.3-7.4) =====================
# A right-hand side f(x, y) is (kind, params):
#   "lin"  (a, b, c): ax + by + c        "prod" (k,): kxy        "quad" (b, c): x^2 + by + c

def _rhs_random(kinds=("lin", "prod", "quad")):
    kind = random.choice(kinds)
    if kind == "lin":
        a, b = _nz(-4, 4), _nz(-4, 4)
        return kind, (a, b, random.randint(-5, 5))
    if kind == "prod":
        return kind, (random.choice([1, 2, -1, -2, 3]),)
    return kind, (_nz(-3, 3), random.randint(-4, 4))


def _rhs_tex(kind, params):
    if kind == "lin":
        a, b, c = params
        return _join([t for t in (_coef(a, "x") if a else "", _coef(b, "y") if b else "", str(c) if c else "") if t])
    if kind == "prod":
        return _coef(params[0], "xy")
    b, c = params
    return _join(["x^{2}", _coef(b, "y"), *([str(c)] if c else [])])


def _rhs(kind, params, x, y):
    if kind == "lin":
        a, b, c = params
        return a * x + b * y + c
    if kind == "prod":
        return params[0] * x * y
    b, c = params
    return x * x + b * y + c


def _rhs_sub(kind, params, x, y, fmt=_ftex):
    """``f(x, y)`` with the point substituted: ``2(1) - 3(-2) + 4``."""
    X, Y = f"({fmt(x)})", f"({fmt(y)})"
    if kind == "lin":
        a, b, c = params
        return _join([t for t in (_coef(a, X) if a else "", _coef(b, Y) if b else "", str(c) if c else "") if t])
    if kind == "prod":
        return _coef(params[0], X + Y)
    b, c = params
    return _join([f"{X}^{{2}}", _coef(b, Y), *([str(c)] if c else [])])


@register
@with_variants
def calc_slope_field():
    r"""Slope Fields

    The segment of a slope field at $(a, b)$ has slope $\frac{dy}{dx}$ at that point.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | What is the slope of the segment at the point $(2, -1)$ in the slope field for $\frac{dy}{dx} = 3x + 2y$? | $4$ |
    """
    kind, params = _rhs_random()
    x0, y0 = random.randint(-3, 3), random.randint(-3, 3)
    value = _rhs(kind, params, x0, y0)
    rhs = _rhs_tex(kind, params)
    problem = (rf"What is the slope of the segment at the point $({x0}, {y0})$ in the slope field for "
               rf"$\frac{{dy}}{{dx}} = {rhs}$?")
    s = Steps()
    s.step(r"Each segment in a slope field has the slope $\frac{dy}{dx}$ at its point, so substitute the "
           f"point's coordinates $x = {x0}$, $y = {y0}$.",
           rf"\frac{{dy}}{{dx}} = {_rhs_sub(kind, params, x0, y0)} = {value}")
    solution = str(value)
    s.answer(solution)
    return problem, solution, s.done(), []


@calc_slope_field.variant("horizontal_segments")
def _slope_field_horizontal():
    """The segments are horizontal along the line where dy/dx = 0."""
    a, c = random.randint(-4, 4), random.randint(-6, 6)
    b = _nz(-4, 4) if random.random() < 0.85 or a == 0 else 0
    rhs = _rhs_tex("lin", (a, b, c)) if (a or b) else ""
    problem = (rf"In the slope field for $\frac{{dy}}{{dx}} = {rhs}$, along which line are all the segments "
               "horizontal? Give its equation in the form y = mx + b, y = k, or x = k.")
    s = Steps()
    s.step(r"A segment is horizontal where its slope is $0$, so set $\frac{dy}{dx} = 0$.", rf"{rhs} = 0")
    if b:
        m, k = Fraction(-a, b), Fraction(-c, b)
        forms = accept.linear(m, k)
        rest = _join([t for t in (_coef(-a, "x") if a else "", str(-c) if c else "") if t])
        s.step("Solve for $y$." if b == 1 else f"Move the other terms across and divide by ${b}$.",
               rf"{_coef(b, 'y')} = {rest} \Rightarrow y = {_poly_tex({1: m, 0: k}) or '0'}")
    else:
        k = Fraction(-c, a)
        forms = [f"x = {frac_from(k)}"]
        s.step("There is no $y$ term, so solve for $x$; the segments are horizontal along a vertical line.",
               rf"x = {_ftex(k)}")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


def _second_derivative(kind, params, x, y, s):
    """Add implicit-differentiation steps for d2y/dx2 at (x, y); return its value."""
    yp = _rhs(kind, params, x, y)
    if kind == "lin":
        a, b, _ = params
        general = rf"\frac{{d^2y}}{{dx^2}} = {_join([str(a), _coef(b, r'\frac{dy}{dx}')])}"
        value = a + b * yp
        at = rf"{a} + {paren(b)}({yp}) = {value}"
    elif kind == "prod":
        k = params[0]
        general = rf"\frac{{d^2y}}{{dx^2}} = {_coef(k, r'\left(y + x\frac{dy}{dx}\right)')}"
        value = k * (y + x * yp)
        at = _coef(k, rf"\left({y} + ({x})({yp})\right)") + f" = {value}"
    else:
        b, _ = params
        general = rf"\frac{{d^2y}}{{dx^2}} = {_join(['2x', _coef(b, r'\frac{dy}{dx}')])}"
        value = 2 * x + b * yp
        at = rf"2({x}) + {paren(b)}({yp}) = {value}"
    rule = " (product rule on $xy$)" if kind == "prod" else ""
    s.step(f"Differentiate both sides with respect to $x$, treating $y$ as a function of $x${rule}.", general)
    s.step(f"At $({x}, {y})$, the first derivative is $\\frac{{dy}}{{dx}} = {_rhs_sub(kind, params, x, y)} = {yp}$.")
    s.step("Substitute both values.", rf"\frac{{d^2y}}{{dx^2}} = {at}")
    return value


_CONCAVITY = ("concave up", "concave down")


@calc_slope_field.variant("concavity")
def _slope_field_concavity():
    """d2y/dx2 at a point by implicit differentiation: its value or the concavity it gives."""
    kind, params = _rhs_random()
    if kind == "prod":
        params = (random.choice([1, 2, -1, -2]),)
        x0, y0 = random.randint(-2, 2), random.randint(-2, 2)
    else:
        x0, y0 = random.randint(-3, 3), random.randint(-3, 3)
    s = Steps()
    value = _second_derivative(kind, params, x0, y0, s)
    rhs = _rhs_tex(kind, params)
    curve = (rf"For the differential equation $\frac{{dy}}{{dx}} = {rhs}$, consider the solution curve "
             f"through the point $({x0}, {y0})$.")
    if value != 0 and random.random() < 0.5:
        problem = f"{curve} Is the curve concave up or concave down at that point?"
        if value > 0:
            forms = accept.choice("concave up", _CONCAVITY, "up", "concave upward", "concave upwards")
            s.step(r"$\frac{d^2y}{dx^2} > 0$, so the curve is concave up there.")
        else:
            forms = accept.choice("concave down", _CONCAVITY, "down", "concave downward", "concave downwards")
            s.step(r"$\frac{d^2y}{dx^2} < 0$, so the curve is concave down there.")
    else:
        problem = rf"{curve} Find the value of $\frac{{d^2y}}{{dx^2}}$ at that point."
        forms = [str(value)]
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


# ===================== 5. Euler's method (AP 7.5, BC) =====================

_HS = [Fraction(1, 10), Fraction(1, 5), Fraction(1, 2), Fraction(1)]


@register
@with_variants
def calc_euler_method():
    r"""Euler's Method

    Step along the tangent: $y_{n+1} = y_n + h \cdot f(x_n, y_n)$, two or three
    times. Every value is an exact decimal.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Let $y = f(x)$ be the solution to $\frac{dy}{dx} = x + y$ with $f(0) = 1$. Use Euler's method with 2 steps of size $h = 0.5$ to approximate $f(1)$. ... | $2.75$ |
    """
    while True:
        kind, params = _rhs_random()
        h, n = random.choice(_HS), random.choice([2, 3])
        x0, y0 = random.randint(-1, 2), random.randint(-3, 4)
        rows, x, y = [], Fraction(x0), Fraction(y0)
        for _ in range(n):
            slope = _rhs(kind, params, x, y)
            rows.append((x, y, slope, y + h * slope))
            x, y = x + h, y + h * slope
        if all(_exact3(v) and abs(v) < 1000 for row in rows for v in row):
            break
    xn = x0 + n * h
    rhs = _rhs_tex(kind, params)
    problem = (rf"Let $y = f(x)$ be the solution to the differential equation $\frac{{dy}}{{dx}} = {rhs}$ "
               rf"with $f({x0}) = {y0}$. Use Euler's method with {n} steps of size $h = {_dec(h)}$ to "
               rf"approximate $f({_dec(xn)})$. Give the exact value of the approximation as a decimal or integer.")
    s = Steps()
    s.formula("Euler's method steps along the tangent line. Its update rule", r"y_{n+1} = y_n + h \cdot f(x_n, y_n)")
    for i, (xi, yi, slope, ynext) in enumerate(rows):
        s.step(f"Step {i + 1}: at $({_dec(xi)}, {_dec(yi)})$ the slope is "
               f"${_rhs_sub(kind, params, xi, yi, _dec)} = {_dec(slope)}$.",
               rf"x_{i + 1} = {_dec(xi + h)}, \quad y_{i + 1} = {_dec(yi)} + {_dec(h)}({_dec(slope)}) = {_dec(ynext)}")
    solution = _dec(rows[-1][3])
    s.answer(solution, lead=f"So $f({_dec(xn)}) \\approx {solution}$; the answer is")
    return problem, solution, s.done(), []


@calc_euler_method.variant("find_initial")
def _euler_find_initial():
    """Work one Euler step backward: the starting value that gives a stated estimate."""
    while True:
        a, b, c = random.randint(-4, 4), _nz(-4, 4), random.randint(-5, 5)
        h = random.choice(_HS)
        if 1 + h * b != 0:
            break
    x0, y0 = random.randint(-1, 2), random.randint(-5, 5)
    y1 = y0 + h * (a * x0 + b * y0 + c)
    rhs = _rhs_tex("lin", (a, b, c))
    x1 = x0 + h
    problem = (rf"Let $y = f(x)$ be the solution to $\frac{{dy}}{{dx}} = {rhs}$. Using Euler's method with one "
               rf"step of size $h = {_dec(h)}$, starting at $x = {x0}$, gives the approximation "
               rf"$f({_dec(x1)}) \approx {_dec(y1)}$. What is the value of $f({x0})$?")
    rest = h * (a * x0 + c)
    s = Steps()
    s.formula("One step of Euler's method", r"y_1 = y_0 + h \cdot f(x_0, y_0)")
    terms = _join([t for t in (_coef(a, f"({x0})") if a else "", _coef(b, "y_0"), str(c) if c else "") if t])
    s.substitute(rf"{_dec(y1)} = y_0 + {_dec(h)}\left({terms}\right)",
                 text=f"Substitute $x_0 = {x0}$, $h = {_dec(h)}$ and the estimate, with $y_0 = f({x0})$ unknown.")
    s.step("Collect the $y_0$ terms.", rf"{_dec(y1)} = {_dec_coef(1 + h * b, 'y_0')} + {paren(_dec(rest))}")
    s.step("Solve for $y_0$.", rf"y_0 = \frac{{{_dec(y1)} - {paren(_dec(rest))}}}{{{_dec(1 + h * b)}}} = {y0}")
    s.answer(str(y0))
    return problem, str(y0), s.done(), []


# ===================== 6. Logistic growth (AP 7.9, BC) =====================

_CONTEXTS = [("the number of fish in a lake", "years"), ("the number of rabbits on an island", "months"),
             ("the number of people who have heard a rumor", "days"), ("the number of bacteria in a dish", "hours"),
             ("the number of deer in a forest", "years")]


def _logistic_model():
    """``(form, k-ish params, M, rate function, tex)`` for a random logistic equation."""
    form = random.choice(["standard", "factored", "expanded"])
    while True:
        M = random.choice([100, 200, 300, 400, 500, 600, 800, 1000, 1200, 2000])
        if form == "standard":
            k = Fraction(random.randint(1, 9), 10)
            tex = rf"{_dec(k)}P\left(1 - \frac{{P}}{{{M}}}\right)"
            rate = (lambda P, k=k, M=M: k * P * (1 - Fraction(P, M)))
            return form, (k,), M, rate, tex
        if form == "factored":
            k = random.choice([Fraction(1, 1000), Fraction(1, 500), Fraction(1, 200), Fraction(1, 100), Fraction(1, 250)])
            if k * M > 3:
                continue
            tex = rf"{_dec(k)}P({M} - P)"
            rate = (lambda P, k=k, M=M: k * P * (M - P))
            return form, (k,), M, rate, tex
        b = random.choice([Fraction(1, 1000), Fraction(1, 500), Fraction(1, 250), Fraction(1, 200)])
        a = b * M
        if a > 2 or not _exact3(a):
            continue
        tex = rf"{_dec_coef(a, 'P')} - {_dec(b)}P^{{2}}"
        rate = (lambda P, a=a, b=b: a * P - b * P * P)
        return form, (a, b), M, rate, tex


def _capacity_step(s, form, params, M):
    if form == "standard":
        s.step(r"The equation has the logistic form $kP\left(1 - \frac{P}{M}\right)$, with carrying capacity "
               f"$M = {M}$.")
    elif form == "factored":
        s.step(f"$\\frac{{dP}}{{dt}} = 0$ when $P = 0$ or $P = {M}$, so the carrying capacity is ${M}$.")
    else:
        a, b = params
        s.step("Factor out $P$: the rate is $0$ when $P = 0$ or when the other factor is $0$.",
               rf"P\left({_dec(a)} - {_dec(b)}P\right) = 0 \Rightarrow P = \frac{{{_dec(a)}}}{{{_dec(b)}}} = {M}")


@register
@with_variants
def calc_logistic_growth():
    r"""Logistic Growth

    For $\frac{dP}{dt} = kP\left(1 - \frac{P}{M}\right)$ (or $kP(M - P)$, or
    $aP - bP^2$), every positive solution tends to the carrying capacity $M$.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | The number of fish in a lake satisfies $\frac{dP}{dt} = 0.4P\left(1 - \frac{P}{600}\right)$, with $P(0) = 50$. Find $\lim_{t \to \infty} P(t)$. | $600$ |
    """
    form, params, M, rate, tex = _logistic_model()
    what, unit = random.choice(_CONTEXTS)
    P0 = random.choice([M // 10, M // 5, M // 4, M // 2 + M // 10, M + M // 2, 2 * M])
    problem = (f"Let $P(t)$ be {what} after $t$ {unit}, where $\\frac{{dP}}{{dt}} = {tex}$ and $P(0) = {P0}$. "
               r"Find $\lim_{t \to \infty} P(t)$.")
    s = Steps()
    _capacity_step(s, form, params, M)
    side = "below" if P0 < M else "above"
    move = "grows" if P0 < M else "decreases"
    s.step(f"$P(0) = {P0}$ is {side} ${M}$, so $P$ {move} toward the carrying capacity but never passes it.",
           rf"\lim_{{t \to \infty}} P(t) = {M}")
    forms = accept.value(M, var="P")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_logistic_growth.variant("fastest_growth")
def _logistic_fastest():
    """The population grows fastest at half the carrying capacity."""
    form, params, M, rate, tex = _logistic_model()
    what, unit = random.choice(_CONTEXTS)
    P0 = random.choice([M // 10, M // 5, M // 4])
    problem = (f"Let $P(t)$ be {what} after $t$ {unit}, where $\\frac{{dP}}{{dt}} = {tex}$ and $P(0) = {P0}$. "
               "What is the population when it is growing fastest?")
    s = Steps()
    _capacity_step(s, form, params, M)
    s.step(r"$\frac{dP}{dt}$ is a downward-opening parabola in $P$ with zeros $0$ and "
           f"${M}$, so it is largest at the vertex, halfway between them.", rf"P = \frac{{M}}{{2}} = \frac{{{M}}}{{2}} = {M // 2}")
    forms = accept.value(M // 2, var="P")
    s.answer(forms[0])
    return problem, forms[0], s.done(), forms[1:]


@calc_logistic_growth.variant("rate_at_value")
def _logistic_rate_at():
    """dP/dt at a given population: substitute into the differential equation."""
    while True:
        form, params, M, rate, tex = _logistic_model()
        P = M * random.randint(1, 9) // 10
        value = rate(P)
        if _exact3(value) and value != 0:
            break
    what, unit = random.choice(_CONTEXTS)
    problem = (f"Let $P(t)$ be {what} after $t$ {unit}, where $\\frac{{dP}}{{dt}} = {tex}$. Find the rate "
               f"$\\frac{{dP}}{{dt}}$, per {unit[:-1]}, when $P = {P}$. Give the exact value.")
    s = Steps()
    sub = tex.replace("P", f"({P})")
    s.substitute(rf"\frac{{dP}}{{dt}} = {sub}", text=f"Substitute $P = {P}$ into the differential equation.")
    s.step("Simplify.", rf"\frac{{dP}}{{dt}} = {_dec(value)}")
    solution = _dec(value)
    s.answer(solution)
    return problem, solution, s.done(), []


@calc_logistic_growth.variant("explicit_solution")
def _logistic_explicit():
    r"""The solution $P(t) = \frac{M}{1 + Ae^{-kt}}$: find A from P(0), then P(t) or the time of fastest growth."""
    A = random.randint(2, 9)
    P0 = random.choice([10, 20, 25, 40, 50, 60, 100])
    M = P0 * (A + 1)
    k = Fraction(random.choice([1, 2, 3, 4, 5, 6, 8, 10, 15, 20]), 10)
    kt = "" if k == 1 else _dec(k)
    what, unit = random.choice(_CONTEXTS)
    model = rf"P(t) = \frac{{{M}}}{{1 + Ae^{{-{kt}t}}}}"
    s = Steps()
    s.step(f"At $t = 0$, $e^0 = 1$, so $P(0) = \\frac{{{M}}}{{1 + A}}$. Solve for $A$.",
           rf"\frac{{{M}}}{{1 + A}} = {P0} \Rightarrow 1 + A = {A + 1} \Rightarrow A = {A}")
    if random.random() < 0.5:
        t1 = random.randint(1, 10)
        value = M / (1 + A * math.exp(-float(k) * t1))
        problem = (f"Let $P(t)$ be {what} after $t$ {unit}, modeled by ${model}$ for some constant $A$, with "
                   f"$P(0) = {P0}$. Find $P({t1})$. {_ROUND}")
        s.step(f"Substitute $t = {t1}$.",
               rf"P({t1}) = \frac{{{M}}}{{1 + {A}e^{{-{_dec(k * t1)}}}}} \approx {num(value)}")
    else:
        value = math.log(A) / float(k)
        problem = (f"Let $P(t)$ be {what} after $t$ {unit}, modeled by ${model}$ for some constant $A$, with "
                   f"$P(0) = {P0}$. At what time $t$ is the population growing fastest? {_ROUND}")
        s.step(f"A logistic population grows fastest at half its carrying capacity, $P = \\frac{{{M}}}{{2}}$, "
               f"which happens when the denominator is $2$.", rf"{A}e^{{-{kt}t}} = 1")
        s.step("Take the natural log and solve for $t$.",
               rf"-{kt}t = \ln \frac{{1}}{{{A}}} \Rightarrow t = \frac{{\ln {A}}}{{{_dec(k)}}} \approx {num(value)}")
    solution = num(value)
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done(), []


# ===================== 7. Volume by washers (AP 8.10-8.12) =====================
# Polynomials with rational exponents: {Fraction exponent: Fraction coefficient}.

def _pmul(p, q):
    out = {}
    for e1, c1 in p.items():
        for e2, c2 in q.items():
            out[e1 + e2] = out.get(e1 + e2, 0) + c1 * c2
    return {e: c for e, c in out.items() if c}


def _padd(p, q, sign=1):
    out = dict(p)
    for e, c in q.items():
        out[e] = out.get(e, 0) + sign * c
    return {e: c for e, c in out.items() if c}


def _anti(poly):
    return {e + 1: Fraction(c) / (e + 1) for e, c in poly.items()}


def _peval(poly, x):
    """``poly`` at x >= 0 (a fractional power only at x = 0 or 1)."""
    total = Fraction(0)
    for e, c in poly.items():
        e = Fraction(e)
        if x == 0:
            term = 0 if e > 0 else 1
        elif e.denominator == 1:
            term = Fraction(x) ** e.numerator
        else:
            assert x == 1
            term = 1
        total += c * term
    return total


def _pi_forms(K):
    """Exact spellings of K*pi: ``12pi``, ``12*pi``, ``12π``, ``4pi/15``, ``(4/15)pi`` ..."""
    K = Fraction(K)
    p, q = K.numerator, K.denominator
    forms = []
    for pi in ("pi", "π"):
        if q == 1:
            c = "" if p == 1 else str(p)
            forms += [f"{c}{pi}", f"{p}*{pi}", f"{pi}*{p}"] if c else [pi, f"1{pi}"]
        else:
            forms += [f"{p}{pi}/{q}", f"{p}*{pi}/{q}", f"({p}/{q}){pi}", f"{p}/{q}{pi}", f"{p}/{q}*{pi}",
                      f"({p}/{q})*{pi}", f"{pi}*{p}/{q}"]
            if p == 1:
                forms += [f"{pi}/{q}"]
    return forms


def _washer_family():
    """``(top, bottom, end, top_tex, bottom_tex, y_axis)`` for a region from x = 0 to x = end.

    `y_axis` is ``(R(y), r(y), y_end)`` for revolving about the y-axis, or None.
    """
    family = random.choice(["line_parabola", "line_cubic", "parabola_cap", "root_parabola"])
    if family == "line_parabola":
        m = random.randint(1, 3)
        return ({1: m}, {2: 1}, m, _poly_tex({1: m}), "x^{2}",
                ({Fraction(1, 2): 1}, {1: Fraction(1, m)}, m * m))
    if family == "line_cubic":
        return ({1: 1}, {3: 1}, 1, "x", "x^{3}", ({Fraction(1, 3): 1}, {1: 1}, 1))
    if family == "parabola_cap":
        a = random.choice([2, 4, 6])
        return ({1: a, 2: -1}, {2: 1}, a // 2, f"{a}x - x^{{2}}", "x^{2}", None)
    return ({Fraction(1, 2): 1}, {2: 1}, 1, r"\sqrt{x}", "x^{2}", ({Fraction(1, 2): 1}, {2: 1}, 1))


def _washer(axis):
    top, bottom, end, top_tex, bottom_tex, y_axis = _washer_family()
    while axis == "y" and y_axis is None:
        top, bottom, end, top_tex, bottom_tex, y_axis = _washer_family()
    quadrant = " in the first quadrant" if bottom == {3: 1} else ""
    region = f"The region{quadrant} bounded by the graphs of $y = {top_tex}$ and $y = {bottom_tex}$"
    s = Steps()
    var, lo, hi = "x", 0, end
    if axis == "y":
        R, r, hi = y_axis
        var = "y"
        about = "the y-axis"
        s.step(f"The curves meet at $(0, 0)$ and $({end}, {hi})$. Revolving about the y-axis, use horizontal "
               "washers: solve each curve for $x$. The curve farther from the axis is the outer radius.",
               rf"R(y) = {_poly_tex(R, 'y')}, \quad r(y) = {_poly_tex(r, 'y')}")
    else:
        s.step(f"The curves meet at $x = 0$ and $x = {end}$; between them $y = {top_tex}$ is on top.")
        if axis == "x":
            about = "the x-axis"
            R, r = top, bottom
            s.step("Revolving about the x-axis, the outer radius is the top curve and the inner radius is the bottom one.",
                   rf"R(x) = {_poly_tex(R)}, \quad r(x) = {_poly_tex(r)}")
        else:
            # Every top curve rises on [0, end], so it peaks at x = end.
            peak = _peval(top, end)
            k = random.choice([-3, -2, -1]) if random.random() < 0.5 else math.ceil(peak) + random.randint(0, 2)
            about = f"the line $y = {k}$"
            if k < 0:
                R, r = _padd(top, {0: -k}), _padd(bottom, {0: -k})
                s.step(f"The axis $y = {k}$ is below the region: each radius is a curve minus $({k})$, and the "
                       "top curve is farther away.",
                       rf"R(x) = {_poly_tex(R)}, \quad r(x) = {_poly_tex(r)}")
            else:
                R, r = _padd({0: k}, bottom, -1), _padd({0: k}, top, -1)
                s.step(f"The axis $y = {k}$ is above the region: each radius is ${k}$ minus a curve, and the "
                       "bottom curve is farther away.",
                       rf"R(x) = {_poly_tex(R)}, \quad r(x) = {_poly_tex(r)}")
    integrand = _padd(_pmul(R, R), _pmul(r, r), -1)
    s.formula("The washer method formula", rf"V = \pi \int_{{{lo}}}^{{{hi}}} \left(R({var})^2 - r({var})^2\right) d{var}")
    s.step("Square the radii and subtract.", rf"R({var})^2 - r({var})^2 = {_poly_tex(integrand, var)}")
    F = _anti(integrand)
    K = _peval(F, hi) - _peval(F, lo)
    s.step("Integrate term by term and evaluate.",
           rf"V = \pi\left[{_poly_tex(F, var)}\right]_{{{lo}}}^{{{hi}}} = {_ftex(K) if K != 1 else ''}\pi")
    value = math.pi * K
    s.step("Multiply by $\\pi$.", rf"V = {_ftex(K) if K != 1 else ''}\pi \approx {num(value)}")
    problem = f"{region} is revolved about {about}. Find the volume of the solid. {_ROUND}"
    solution = num(value)
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done(), _pi_forms(K)


@register
@with_variants
def calc_washer_volume():
    r"""Volume by the Washer Method

    The region between two curves that meet at $x = 0$ and $x = e$, revolved
    about the x-axis: $V = \pi\int_0^e (R^2 - r^2)\,dx$. Rounded, with the
    exact $k\pi$ accepted too.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | The region bounded by the graphs of $y = x$ and $y = x^{2}$ is revolved about the x-axis. Find the volume of the solid. Round your answer to the nearest thousandth. | $0.419$ |
    """
    return _washer("x")


@calc_washer_volume.variant("y_axis")
def _washer_y_axis():
    """Revolve about the y-axis with washers in y."""
    return _washer("y")


@calc_washer_volume.variant("horizontal_line")
def _washer_horizontal_line():
    """Revolve about a horizontal line y = k above or below the region."""
    return _washer("line")


# ===================== 8. Arc length (AP 8.13, BC) =====================

def _arc_exact():
    """A curve whose 1 + (y')^2 is a perfect square: ``(tex, a, b, steps-fn, L)``."""
    family = random.choice(["three_halves", "root_cubed", "cubic_reciprocal", "quartic_reciprocal"])
    s = Steps()
    s.formula("The arc length of $y = f(x)$ from $x = a$ to $x = b$", r"L = \int_a^b \sqrt{1 + \left(f'(x)\right)^2} \, dx")
    if family == "three_halves":
        a, b = sorted(random.sample([0, 3, 8, 15, 24], 2))
        ra, rb = math.isqrt(1 + a), math.isqrt(1 + b)
        tex = r"\frac{2}{3}x^{3/2}"
        L = Fraction(2, 3) * (rb ** 3 - ra ** 3)
        s.step("Differentiate.", r"f'(x) = x^{1/2}, \quad 1 + \left(f'(x)\right)^2 = 1 + x")
        s.step(r"Integrate $\sqrt{1 + x}$.",
               rf"L = \int_{{{a}}}^{{{b}}} \sqrt{{1 + x}} \, dx = \left[\frac{{2}}{{3}}(1 + x)^{{3/2}}\right]_{{{a}}}^{{{b}}}")
        s.step("Evaluate; the roots are whole numbers.",
               rf"\frac{{2}}{{3}}\left({1 + b}^{{3/2}} - {1 + a}^{{3/2}}\right) = \frac{{2}}{{3}}({rb ** 3} - {ra ** 3}) = {_ftex(L)}")
    elif family == "root_cubed":
        a, b = sorted(random.sample([0, 1, 2, 3], 2))
        tex = r"\frac{1}{3}\left(x^{2} + 2\right)^{3/2}"
        L = Fraction(b ** 3, 3) + b - Fraction(a ** 3, 3) - a
        s.step("Differentiate with the chain rule.",
               r"f'(x) = \frac{1}{2}\left(x^{2} + 2\right)^{1/2}(2x) = x\sqrt{x^{2} + 2}")
        s.step("Square and add $1$: it is a perfect square.",
               r"1 + x^{2}\left(x^{2} + 2\right) = x^{4} + 2x^{2} + 1 = \left(x^{2} + 1\right)^2")
        s.step("Integrate.", rf"L = \int_{{{a}}}^{{{b}}} \left(x^{{2}} + 1\right) dx = \left[\frac{{x^{{3}}}}{{3}} + x\right]_{{{a}}}^{{{b}}} = {_ftex(L)}")
    elif family == "cubic_reciprocal":
        a, b = sorted(random.sample([1, 2, 3], 2))
        tex = r"\frac{x^{3}}{6} + \frac{1}{2x}"
        F = lambda x: Fraction(x ** 3, 6) - Fraction(1, 2 * x)  # noqa: E731
        L = F(b) - F(a)
        s.step("Differentiate.", r"f'(x) = \frac{x^{2}}{2} - \frac{1}{2x^{2}}")
        s.step("Square and add $1$: the middle term's sign flips, giving a perfect square.",
               r"1 + \left(\frac{x^{2}}{2} - \frac{1}{2x^{2}}\right)^2 = \left(\frac{x^{2}}{2} + \frac{1}{2x^{2}}\right)^2")
        s.step("Integrate.", rf"L = \int_{{{a}}}^{{{b}}} \left(\frac{{x^{{2}}}}{{2}} + \frac{{1}}{{2x^{{2}}}}\right) dx = "
               rf"\left[\frac{{x^{{3}}}}{{6}} - \frac{{1}}{{2x}}\right]_{{{a}}}^{{{b}}} = {_ftex(L)}")
    else:
        # Only [1, 3] keeps the denominator small (92/9): [1, 2] gives 33/16
        # and [2, 3] gives 1175/144.
        a, b = 1, 3
        tex = r"\frac{x^{4}}{8} + \frac{1}{4x^{2}}"
        F = lambda x: Fraction(x ** 4, 8) - Fraction(1, 4 * x * x)  # noqa: E731
        L = F(b) - F(a)
        s.step("Differentiate.", r"f'(x) = \frac{x^{3}}{2} - \frac{1}{2x^{3}}")
        s.step("Square and add $1$: the middle term's sign flips, giving a perfect square.",
               r"1 + \left(\frac{x^{3}}{2} - \frac{1}{2x^{3}}\right)^2 = \left(\frac{x^{3}}{2} + \frac{1}{2x^{3}}\right)^2")
        s.step("Integrate.", rf"L = \int_{{{a}}}^{{{b}}} \left(\frac{{x^{{3}}}}{{2}} + \frac{{1}}{{2x^{{3}}}}\right) dx = "
               rf"\left[\frac{{x^{{4}}}}{{8}} - \frac{{1}}{{4x^{{2}}}}\right]_{{{a}}}^{{{b}}} = {_ftex(L)}")
    return tex, a, b, s, L


@register
@with_variants
def calc_arc_length():
    r"""Arc Length of a Curve

    $L = \int_a^b \sqrt{1 + (f'(x))^2}\,dx$ for curves where $1 + (f')^2$ is a
    perfect square, so the length is an exact fraction.

    | Ex. Problem | Ex. Solution |
    | --- | --- |
    | Find the length of the curve $y = \frac{2}{3}x^{3/2}$ from $x = 0$ to $x = 3$. Express your answer as a fraction ... | $14/3$ |
    """
    tex, a, b, s, L = _arc_exact()
    problem = f"Find the length of the curve $y = {tex}$ from $x = {a}$ to $x = {b}$. {_FRACTION_HINT}"
    solution = frac_from(L)
    s.answer(solution)
    return problem, solution, s.done(), []


@calc_arc_length.variant("line")
def _arc_line():
    """A line segment: the formula gives the distance formula's answer."""
    p, q, r = random.choice([(3, 4, 5), (4, 3, 5), (5, 12, 13), (12, 5, 13)])
    m = Fraction(p, q) * random.choice([1, -1])
    c = random.randint(-5, 5)
    a = random.randint(-3, 2)
    b = a + random.randint(1, 6)
    L = (b - a) * Fraction(r, q)
    line = _poly_tex({1: m, 0: c})
    problem = f"Use the arc length formula to find the length of the line $y = {line}$ from $x = {a}$ to $x = {b}$. {_FRACTION_HINT}"
    s = Steps()
    s.formula("The arc length of $y = f(x)$ from $x = a$ to $x = b$", r"L = \int_a^b \sqrt{1 + \left(f'(x)\right)^2} \, dx")
    s.step("The slope is constant.", rf"f'(x) = {_ftex(m)}, \quad \sqrt{{1 + \left({_ftex(m)}\right)^2}} = "
           rf"\sqrt{{\frac{{{r * r}}}{{{q * q}}}}} = {_ftex(Fraction(r, q))}")
    s.step("Integrate the constant over the interval.", rf"L = {_ftex(Fraction(r, q))}\left({b} - {paren(a)}\right) = {_ftex(L)}")
    solution = frac_from(L)
    s.answer(solution)
    return problem, solution, s.done(), []


def _simpson(f, a, b, n=4000):
    h = (b - a) / n
    total = f(a) + f(b)
    for i in range(1, n):
        total += (4 if i % 2 else 2) * f(a + i * h)
    return total * h / 3


@calc_arc_length.variant("numeric")
def _arc_numeric():
    """A curve whose arc length integral needs a calculator; round the result."""
    kind = random.choice(["power", "power", "log", "exp"])
    if kind == "power":
        n = random.choice([2, 3])
        c = random.choice([Fraction(1), Fraction(1, 2), Fraction(2)] if n == 2 else [Fraction(1), Fraction(1, 3)])
        a = random.randint(0, 1)
        b = a + random.randint(1, 2)
        tex = _poly_tex({n: c})
        dc = c * n
        d_tex = _poly_tex({n - 1: dc})
        inner = rf"1 + {_poly_tex({2 * n - 2: dc * dc})}"
        df = lambda x: float(dc) * x ** (n - 1)  # noqa: E731
    elif kind == "log":
        a, b = 1, random.randint(2, 5)
        tex, d_tex, inner = r"\ln x", r"\frac{1}{x}", r"1 + \frac{1}{x^{2}}"
        df = lambda x: 1 / x  # noqa: E731
    else:
        a, b = 0, random.randint(1, 2)
        tex, d_tex, inner = "e^{x}", "e^{x}", "1 + e^{2x}"
        df = math.exp
    value = _simpson(lambda x: math.sqrt(1 + df(x) ** 2), a, b)
    problem = f"Find the length of the curve $y = {tex}$ from $x = {a}$ to $x = {b}$. {_ROUND}"
    s = Steps()
    s.formula("The arc length of $y = f(x)$ from $x = a$ to $x = b$", r"L = \int_a^b \sqrt{1 + \left(f'(x)\right)^2} \, dx")
    s.step("Differentiate and substitute.", rf"f'(x) = {d_tex}, \quad L = \int_{{{a}}}^{{{b}}} \sqrt{{{inner}}} \, dx")
    s.step("This integral is not practical to do by hand, so evaluate it with a calculator.",
           rf"L \approx {num(value)}")
    solution = num(value)
    s.answer(solution, lead=_ROUNDED)
    return problem, solution, s.done(), []
