"""Serving one problem in degrees or radians, whichever the student picked.

A student practicing a topic whose angles could be in either unit picks one
from a dropdown on the card. A generator that supports both asks which to use::

    unit = angle_unit()            # DEGREES unless the student picked radians
    if unit == RADIANS:
        ...                        # radian numbers in the problem and answer

Calling `angle_unit` is also what marks the problem as switchable: the card
shows the dropdown only for problems whose generator asked. A generator that
asks for some of its question types and not others (a multi-variant topic)
gets the dropdown only on the ones that asked.

Outside `angle_units` (tests, ``preview_steps``), `angle_unit` returns the
generator's own default, so a generator behaves exactly as it did before it
learned the other unit.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from fractions import Fraction

DEGREES = "degrees"
RADIANS = "radians"
UNITS = (DEGREES, RADIANS)

# While `angle_units` is active: {"unit": requested unit or None, "used": the
# unit a generator served (None if none asked), "variant": the question type
# a multi-variant generator picked (None for a plain generator)}.
_request = ContextVar("angle_unit", default=None)


@contextmanager
def angle_units(unit=None):
    """Serve the problem generated inside the block in `unit` (None: the generator's default).

    Yields the record of what happened: ``record["used"]`` is the unit the
    problem was served in, or None if its generator doesn't support both;
    ``record["variant"]`` is the question type picked (see `note_variant`), so
    the same type can be regenerated in the other unit.
    """
    record = {"unit": unit if unit in UNITS else None, "used": None, "variant": None}
    token = _request.set(record)
    try:
        yield record
    finally:
        _request.reset(token)


def angle_unit(default=DEGREES):
    """The angle unit this problem should use, marking it switchable between the two."""
    record = _request.get()
    if record is None:
        return default
    unit = record["unit"] or default
    record["used"] = unit
    return unit


def note_variant(name):
    """Record the question type a multi-variant generator picked (the outermost one wins)."""
    record = _request.get()
    if record is not None and record["variant"] is None:
        record["variant"] = name


def pi_tex(value):
    r"""A rational multiple of pi as LaTeX: ``0``, ``\pi``, ``-\frac{\pi}{6}``, ``\frac{5\pi}{4}``."""
    fr = Fraction(value)
    if fr == 0:
        return "0"
    sign = "-" if fr < 0 else ""
    fr = abs(fr)
    top = (r"\pi" if fr.numerator == 1 else rf"{fr.numerator}\pi")
    if fr.denominator == 1:
        return sign + top
    return rf"{sign}\frac{{{top}}}{{{fr.denominator}}}"


def angle_tex(deg, unit):
    r"""An angle given in whole degrees, written in `unit`: ``150^\circ`` or ``\frac{5\pi}{6}``."""
    if unit == RADIANS:
        return pi_tex(Fraction(deg, 180))
    return rf"{deg}^\circ"


def unit_word(unit):
    """``degrees`` or ``radians``, for problem text."""
    return RADIANS if unit == RADIANS else DEGREES
