"""Round once, at the end, and accept a truncated answer as well as a rounded one.

`num` rounds half up for display; inside `track_rounding` it also records the
truncated form of every value it rounds, and `_make_problem_for_topic` turns
those into the card's accepted `alternatives`.
"""
import math
import random
import re
from fractions import Fraction
from unittest import mock

from django.test import SimpleTestCase

from myapp.generators import LOCAL_GENERATORS
from myapp.generators._format import num, track_rounding, truncations
from myapp.views.problems import _make_problem_for_topic, _round_decimals, _truncated_alternatives


class _Topic:
    id = 1

    def __init__(self, generator_name):
        self.generator_name = generator_name


class TrackRoundingTests(SimpleTestCase):
    def test_records_the_truncated_form_of_a_rounded_value(self):
        with track_rounding() as record:
            self.assertEqual(num(Fraction(8, 3)), "2.667")
            self.assertEqual(num(-2 / 3), "-0.667")
            self.assertEqual(num(math.sqrt(50), 1), "7.1")
        self.assertEqual(truncations(record), {"2.667": "2.666", "0.667": "0.666", "7.1": "7"})

    def test_exact_and_rounded_down_values_need_no_alternative(self):
        with track_rounding() as record:
            num(Fraction(3, 2))
            num(Fraction(1, 3))  # 0.333 either way
        self.assertEqual(truncations(record), {})

    def test_float_noise_is_not_truncated(self):
        # sin(30 deg) is 0.49999999999999994 as a float; it is 0.5, not 0.499...
        with track_rounding() as record:
            self.assertEqual(num(math.sin(math.radians(30))), "0.5")
            self.assertEqual(num(0.1 * 3), "0.3")
        self.assertEqual(truncations(record), {})

    def test_text_from_two_different_values_is_ambiguous(self):
        with track_rounding() as record:
            num(Fraction(8, 3))  # 2.666...
            num(2.6671)
        self.assertEqual(truncations(record), {})

    def test_showing_a_rounded_value_again_keeps_its_truncation(self):
        with track_rounding() as record:
            num(Fraction(num(Fraction(8, 3))))
        self.assertEqual(truncations(record), {"2.667": "2.666"})

    def test_nothing_is_recorded_outside_the_block(self):
        with track_rounding() as record:
            pass
        num(Fraction(8, 3))
        self.assertEqual(record, {})


class TruncatedAlternativesTests(SimpleTestCase):
    def test_every_combination_of_rounded_or_truncated(self):
        self.assertEqual(
            _truncated_alternatives("(1.667, -2.667)", {"1.667": "1.666", "2.667": "2.666"}),
            ["(1.667, -2.666)", "(1.666, -2.667)", "(1.666, -2.666)"],
        )

    def test_numbers_without_a_truncation_are_kept(self):
        self.assertEqual(_truncated_alternatives("1.616*10^-7", {"1.616": "1.615"}), ["1.615*10^-7"])
        self.assertEqual(_truncated_alternatives("y = 2x + 1", {}), [])


class ServedAlternativesTests(SimpleTestCase):
    """Every generator's alternatives really are its answers: truncated, or forms it declared.

    A generator may list other correct spellings of its answer as a fourth
    return value (see generators/_accept.py). Each alternative must be the
    solution or one of those declared forms, possibly with rounded numbers
    truncated, and never the solution itself.
    """

    SAMPLES = 40

    def test_alternatives_differ_from_the_solution_only_by_truncation(self):
        random.seed(0)
        failures = []
        for name, generator in LOCAL_GENERATORS.items():
            declared = []

            def capture(*args, _generator=generator, **kwargs):
                out = _generator(*args, **kwargs)
                declared[:] = [str(f).replace("$", "").strip() for f in (out[3] if len(out) > 3 else [])]
                return out

            for _ in range(self.SAMPLES):
                with mock.patch.dict(LOCAL_GENERATORS, {name: capture}):
                    made = _make_problem_for_topic(_Topic(name))
                # An exact value (see `_accept.exact`) is kept unrounded on purpose.
                bases = [made["solution"], *(f if f.startswith("exact:") else _round_decimals(f)
                                             for f in declared)]
                for alt in made["alternatives"]:
                    if alt == made["solution"] or not any(
                        alt == base or self._is_truncation(base, alt) for base in bases
                    ):
                        failures.append(f"{name}: {alt!r} for {made['solution']!r}")
                        break
        self.assertEqual(failures, [])

    @staticmethod
    def _is_truncation(solution, alt):
        """Whether `alt` is `solution` with some numbers one unit lower in their last place."""
        number = re.compile(r"\d+(?:\.\d+)?")
        if number.split(solution) != number.split(alt):
            return False
        for s, a in zip(number.findall(solution), number.findall(alt)):
            if s == a:
                continue
            places = len(s.split(".")[1]) if "." in s else 0
            unit = Fraction(1, 10 ** places)
            # "3" from 2.9996 truncates to "2.999": below by at most one unit.
            if not 0 < Fraction(s) - Fraction(a) <= unit:
                return False
        return True


class RoundingSkillIsStrictTests(SimpleTestCase):
    """Rounding *is* the skill on these cards: a truncated answer is wrong.

    `arith_rounding` and `arith_round_decimal` round by hand rather than through
    `num`, so the served card must carry no truncated `alternatives`. Each test
    forces a value that rounds *up*, where truncating would give a different
    (wrong) answer.
    """

    def _serve(self, name, randint, choice):
        from myapp.generators import arithmetic
        with mock.patch.object(arithmetic.random, "randint", side_effect=randint), \
                mock.patch.object(arithmetic.random, "choice", side_effect=choice):
            return _make_problem_for_topic(_Topic(name), variant="classic")

    def test_round_decimal_rounding_up_accepts_no_truncation(self):
        from decimal import Decimal
        made = self._serve("arith_round_decimal", randint=[3, 476],
                           choice=lambda seq: ("hundredth", Decimal("0.01")))
        self.assertIn("3.476", made["problem"])
        self.assertEqual(made["solution"], "3.48")
        self.assertEqual(made["alternatives"], [])

    def test_rounding_whole_number_up_accepts_no_truncation(self):
        made = self._serve("arith_rounding", randint=[4768],
                           choice=lambda seq: ("hundred", 100))
        self.assertIn("4768", made["problem"])
        self.assertEqual(made["solution"], "4800")
        self.assertEqual(made["alternatives"], [])

    def test_every_variant_serves_no_alternatives(self):
        for name in ("arith_rounding", "arith_round_decimal"):
            for variant in LOCAL_GENERATORS[name].variants:
                random.seed(0)
                for _ in range(200):
                    made = _make_problem_for_topic(_Topic(name), variant=variant)
                    self.assertEqual(made["alternatives"], [],
                                     f"{name}[{variant}]: {made['problem']!r}")
