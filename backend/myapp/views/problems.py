import itertools
import logging
import re

logger = logging.getLogger(__name__)

# Prefix of an accepted form that holds an exact value (`answers.EXACT`; not
# imported, since `answers` loads the generators, see the note below).
EXACT = "exact:"

# NOTE: ``mathgenerator`` and the local ``..generators`` package are imported
# inside the functions below, not at module top level, so that importing this
# module (and the URLconf) stays cheap for tests and management commands. In
# the server they're loaded at startup instead: config/wsgi.py calls
# `warm_generators`, inside Cloud Run's startup CPU boost and before the
# instance takes traffic. Leaving the import to the first /deck/ request made
# that request take ~17 s on a fresh instance (2026-12-03 and 2026-12-08);
# test_perf_budgets.ColdStartBudgetTests guards against that coming back.


def warm_generators():
    """Import the generators and make one problem from each local generator.

    Run once at server startup (config/wsgi.py) so the first student's deck
    doesn't pay for the imports, or for anything a generator loads lazily on
    its first call. Needs no database. A generator that raises is skipped: it
    fails the same way later, where `_make_problem_for_topic` handles it.
    Returns how many generators ran.
    """
    from types import SimpleNamespace

    import mathgenerator  # noqa: F401
    from ..generators import LOCAL_GENERATORS

    ran = 0
    for name in LOCAL_GENERATORS:
        try:
            _make_problem_for_topic(SimpleNamespace(generator_name=name, id=None))
            ran += 1
        except Exception:  # noqa: BLE001 - warm-up must never stop the server
            logger.warning("Warm-up: generator %s raised", name, exc_info=True)
    return ran


# Matches an *over-precise* decimal (4+ fractional digits) anywhere in a string,
# e.g. the ``523.5987755982989`` inside ``"523.5987755982989 m^3"``. Decimals
# already at three or fewer places are left exactly as written, so a generator's
# intentional formatting (``5.0*10^4``, ``46.7``) is never disturbed — only the
# long floats some library generators emit get normalised. A leading sign is
# captured so negatives round correctly.
_LONG_DECIMAL_RE = re.compile(r"-?\d+\.\d{4,}")

# An unsigned number in a solution, such as the 2.667 in "(1.5, -2.667)".
_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")

# Most truncated variants kept for one solution (each rounded number in it can
# be typed rounded or truncated, so a list of n numbers has up to 2^n - 1).
_MAX_ALTERNATIVES = 63


def _round_decimals(text):
    """Round every over-precise decimal in `text` to the nearest thousandth.

    Operates per-number rather than requiring the whole string to be a single
    float, so answers carrying units or extra words (``"523.5987755982989
    m^3"``) are rounded too — the previous logic ran ``float()`` on the whole
    string and left any unit-suffixed answer at full precision. Only decimals
    with four or more fractional digits are touched (see `_LONG_DECIMAL_RE`);
    each is reformatted via the shared `num` helper (round to 3 places, drop a
    trailing ``.0``). Integers and already-short decimals pass through unchanged.
    """
    from ..generators._format import num as _num  # lazy; see module-top note
    return _LONG_DECIMAL_RE.sub(lambda m: _num(m.group()), text)


def _truncated_alternatives(solution, cuts):
    """Every other way to type `solution` with some rounded numbers truncated.

    `cuts` maps a rounded number's text to its truncated text (see
    `generators._format.truncations`): a student who truncates 2.6666... to
    2.666 instead of rounding to 2.667 is also right. Each rounded number in
    the solution may independently be typed either way.
    """
    parts = _NUMBER_RE.split(solution)
    numbers = _NUMBER_RE.findall(solution)
    choices = [[n, cuts[n]] if n in cuts else [n] for n in numbers]
    alternatives = []
    for combo in itertools.product(*choices):
        if list(combo) == numbers:
            continue
        alternatives.append("".join(
            part + (combo[i] if i < len(combo) else "") for i, part in enumerate(parts)
        ))
        if len(alternatives) >= _MAX_ALTERNATIVES:
            break
    return alternatives


def _alternatives(solution, accepted, cuts):
    """Every accepted answer besides `solution`: its other correct forms and truncations.

    `accepted` is the generator's list of equivalent forms (rounded like the
    solution, `$` stripped); each form, and the solution, may also be typed
    with its rounded numbers truncated (see `_truncated_alternatives`).
    Duplicates of the solution or of each other are dropped. An ``exact:``
    form (see `_accept.exact`) is kept as written: it holds the exact value at
    full precision, which rounding would destroy.
    """
    seen = {_squash(solution)}
    out = []
    forms = [str(form).replace("$", "").strip() for form in accepted]
    out += [f for f in forms if f.startswith(EXACT)]
    forms = [f for f in forms if not f.startswith(EXACT)]
    for form in [solution, *(_round_decimals(f) for f in forms if f)]:
        for alt in ([] if form is solution else [form]) + _truncated_alternatives(form, cuts):
            key = _squash(alt)
            if key not in seen:
                seen.add(key)
                out.append(alt)
    return out


def _squash(text):
    """`text` without whitespace, lowercased: how the grader compares words."""
    return re.sub(r"\s+", "", text).lower()


def _make_problem_for_topic(topic, *, variant=None, angle_unit=None):
    """Generate a single problem for one specific topic.

    Returns a dict with 'problem', 'solution', 'alternatives', 'steps', and
    'topic_id' (plus 'choices', the dropdown options, for a worded answer from
    a fixed set), or None if the topic has no usable generator. `angle_unit`
    ("degrees"/"radians", or None for the generator's own) asks for a problem
    whose angles are in that unit; a problem that could be in either carries
    'angle_unit' (the unit it's in) and 'variant' (its question type, so the
    same type can be made again in the other unit; None for a single-type
    generator), and no such keys otherwise (see generators._angles). `alternatives`
    lists other accepted answers: the generator's other correct forms of the
    answer, and each with rounded numbers truncated instead (see
    `_alternatives`). The `topic_id` ties the stored problem back to the topic
    it came from, so an answer can be attributed to that topic
    for spaced-repetition scheduling (see myapp.srs); it isn't sent to the
    client. `steps` is the generator's step-by-step explanation (see
    generators._steps), or [] for a generator that doesn't provide one; it's
    only sent once the student has used up their attempts.
    """
    name = topic.generator_name
    if not name:
        return None
    import mathgenerator  # lazy; see module-top note
    from ..generators import LOCAL_GENERATORS  # lazy; see module-top note
    from ..generators._angles import angle_units  # lazy
    from ..generators._format import track_rounding, truncations  # lazy
    # Prefer our own generators, then fall back to the mathgenerator library.
    generator = LOCAL_GENERATORS.get(name) or getattr(mathgenerator, name, None)
    if generator is None:
        # The stored generator name isn't a real generator (e.g. renamed or
        # removed by a library upgrade). Treat it as "no problem available"
        # rather than 500-ing the student. The contract test in
        # test_generators.py exists to catch this before it ships.
        logger.warning("No generator found for name %r; skipping problem", name)
        return None
    # Library generators (and local ones not yet given explanations) return
    # just (problem, solution); ours return (problem, solution, steps).
    with track_rounding() as rounding, angle_units(angle_unit) as angles:
        # `variant` forces one question type of a multi-variant generator
        # (tests, preview_steps); library generators never receive it.
        kwargs = {} if variant is None else {"variant": variant}
        problem, solution, *rest = generator(**kwargs)
        steps = rest[0] if rest else []
        # An optional fourth value lists other correct ways to type the answer
        # (see generators/_accept.py), e.g. "x > 2" for "(2, inf)".
        accepted = rest[1] if len(rest) > 1 else []
        made = _finish_problem(problem, solution, steps)
    made["alternatives"] = _alternatives(made["solution"], accepted, truncations(rounding))
    # A worded answer from a fixed set (see `_accept.choice`) is picked from a
    # dropdown of these options instead of typed.
    options = getattr(accepted, "options", None)
    if options:
        if _squash(made["solution"]) not in {_squash(o) for o in options}:
            raise ValueError(f"{name}: solution {made['solution']!r} isn't one of its options {options!r}")
        made["choices"] = list(options)
    made["topic_id"] = topic.id
    if angles["used"]:
        made["angle_unit"] = angles["used"]
        made["variant"] = variant or angles["variant"]
    return made


def _finish_problem(problem, solution, steps):
    """Normalise a generator's output into the card's problem/solution/steps."""
    # Strip the surrounding LaTeX '$' delimiters so every solution is returned
    # consistently, whether it's an integer, a decimal, or a symbolic answer.
    sol_str = str(solution).strip().replace('$', '').strip()

    # Round every decimal in the solution to the nearest thousandth. This runs
    # per-number, so it also handles answers that carry units or extra text
    # (e.g. "523.5987755982989 m^3"), which a whole-string float() cannot. If
    # rounding actually changed the answer, tell the student to round too, so
    # their typed answer can match the (now-rounded) solution.
    rounded_sol = _round_decimals(sol_str)
    if rounded_sol != sol_str:
        problem = problem.rstrip() + " Round to the nearest thousandth if necessary."
    sol_str = rounded_sol

    # The problem text can also contain unrounded decimals (some library
    # generators embed computed values in the prompt). Round those too so a
    # student never sees a 16-digit decimal anywhere on the card. LaTeX in the
    # problem uses no bare decimal tokens that this would corrupt.
    problem = _round_decimals(problem)
    # The explanation is left as the generator wrote it: its intermediate
    # values are exact (rounding happens only at the end), so rounding them
    # here would be the mid-calculation rounding the steps avoid.
    steps = [{"text": step["text"], "math": step.get("math") or None} for step in steps]

    return {"problem": problem, "solution": sol_str, "steps": steps}
