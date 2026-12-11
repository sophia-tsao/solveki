"""Several question types ("variants") behind one topic's generator.

A topic is served by one registered generator. To ask its concept in more than
one way, the generator becomes a dispatcher that picks one variant at random;
its original body stays as the ``classic`` variant::

    @register
    @with_variants
    def pre_two_step_equation(max_a=9):          # body unchanged: "classic"
        ...

    @pre_two_step_equation.variant("scaled_expression")
    def _pre_two_step_scaled_expression(max_a=9):
        ...

The dispatcher keeps the generator contract: it's callable with no arguments
and returns ``(problem, solution, steps)``. ``variant="name"`` forces one variant
(for tests and ``preview_steps``); other keyword arguments are the tunable
``*_min``/``*_max`` params, forwarded only to variants that accept them. The
pick uses the global ``random``, so ``random.seed`` still makes runs repeatable.

AP-style variants (``@gen.ap_variant("ap_...")``) ask the concept the way the
AP Precalculus / AP Calculus exams do. When a topic has any, they're served most
often: together they get ``AP_SHARE`` of draws, ``classic`` gets
``CLASSIC_SHARE`` and the remaining variants share ``OTHER_SHARE``. Topics with
no AP variant keep the classic-weight-2 rule.

Variant functions are private and not registered: they're never a topic's
generator on their own. See docs/generator-variations.md for what each topic's
variants should ask.
"""
import functools
import inspect
import random

from ._angles import note_variant

CLASSIC = "classic"
# The familiar question stays the most common one: each new variant is weight 1.
CLASSIC_WEIGHT = 2

AP = "ap"
OTHER = "other"
AP_PREFIX = "ap_"
# With AP-style variants: AP-style most often, then classic, then the rest.
AP_SHARE, CLASSIC_SHARE, OTHER_SHARE = 0.5, 0.3, 0.2


def _draw_weights(variants, tiers):
    """Selection weight for each name in `variants` (same order).

    `variants` is ``{name: (fn, weight)}`` and `tiers` maps each name to
    ``CLASSIC``, ``AP`` or ``OTHER``. Within a tier, a variant's share is
    proportional to its own weight. ``random.choices`` normalises, so a topic
    with no "other" variants splits 0.5 : 0.3 (62.5% AP, 37.5% classic).
    """
    names = list(variants)
    if not any(tiers[n] == AP for n in names):
        return [variants[n][1] for n in names]
    share = {CLASSIC: CLASSIC_SHARE, AP: AP_SHARE, OTHER: OTHER_SHARE}
    totals = {}
    for n in names:
        totals[tiers[n]] = totals.get(tiers[n], 0) + variants[n][1]
    return [share[tiers[n]] * variants[n][1] / totals[tiers[n]] for n in names]


def _accepted(fn, params):
    """The subset of `params` that `fn`'s signature accepts."""
    signature = inspect.signature(fn)
    if any(p.kind is p.VAR_KEYWORD for p in signature.parameters.values()):
        return params
    return {k: v for k, v in params.items() if k in signature.parameters}


def with_variants(fn):
    """Turn generator `fn` into a dispatcher whose ``classic`` variant is `fn`."""
    variants = {CLASSIC: (fn, CLASSIC_WEIGHT)}
    tiers = {CLASSIC: CLASSIC}

    @functools.wraps(fn)
    def dispatcher(*, variant=None, **params):
        if variant is None:
            if len(variants) == 1:
                variant = CLASSIC
            else:
                names = list(variants)
                variant = random.choices(names, _draw_weights(variants, tiers))[0]
        chosen, _ = variants[variant]  # KeyError for an unknown variant
        # So switching the card's angle unit can regenerate this same type.
        note_variant(variant)
        return chosen(**_accepted(chosen, params))

    def add_variant(name, weight=1, *, _tier=OTHER):
        """Decorator: add the decorated function as variant `name`."""
        if _tier != AP and name.startswith(AP_PREFIX):
            raise ValueError(f"Variant {name!r}: use .ap_variant for AP-style variants")
        if name in variants:
            raise ValueError(f"Duplicate variant {name!r} for {fn.__name__}")
        if weight <= 0:
            raise ValueError(f"Variant {name!r} needs a positive weight")

        def decorate(variant_fn):
            variants[name] = (variant_fn, weight)
            tiers[name] = _tier
            return variant_fn
        return decorate

    def add_ap_variant(name, weight=1):
        """Decorator: add an AP-exam-style variant; its name must start with ``ap_``."""
        if not name.startswith(AP_PREFIX):
            raise ValueError(f"AP-style variant {name!r} must start with {AP_PREFIX!r}")
        return add_variant(name, weight, _tier=AP)

    dispatcher.variants = variants
    dispatcher.tiers = tiers
    dispatcher.variant = add_variant
    dispatcher.ap_variant = add_ap_variant
    return dispatcher


def iter_variants(generator):
    """``(label, callable)`` for every variant of `generator`.

    A plain generator yields ``("", generator)``; a dispatcher yields
    ``("[name]", callable forcing that variant)`` for each of its variants.
    """
    variants = getattr(generator, "variants", None)
    if not variants:
        return [("", generator)]
    return [(f"[{name}]", functools.partial(generator, variant=name)) for name in variants]


def classic(generator):
    """`generator` pinned to its original question, for tests written against it."""
    if getattr(generator, "variants", None):
        return functools.partial(generator, variant=CLASSIC)
    return generator
