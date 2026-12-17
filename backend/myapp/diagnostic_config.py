"""Category taxonomy and pure selection/seeding logic for the diagnostic test.

The diagnostic solves the onboarding "cold start": a new user faces ~340 topics
with no idea which to pick. Two profile questions (current course and unit) plus
~43 real generated problems, spread across the units of the current course, the
prior-year course, and the course before that, estimate the user's mastery per
unit and per topic, and this module turns that into (a) which topics to select
and (b) how to seed each selected topic's SM-2 schedule.

Kept free of Django models and HTTP so the level-inference and seeding rules can
be unit-tested in isolation (mirrors how ``myapp.srs`` is structured). The view
layer (``myapp.views.diagnostic``) resolves these course names to ``Topic`` rows,
generates calibration problems, and writes ``UserTopicSelection`` / ``TopicReview``.
"""

from . import srs

# Each category is an ordered (by grade) list of course names drawn verbatim from
# seed_courses.CURRICULUM. A topic's category comes from its course; grade_level
# supplies the within-category level ramp. Authored here rather than as a DB field
# so adding the feature needs no migration and no fragile generator-module guessing.
DIAGNOSTIC_CATEGORIES = [
    {"key": "elementary", "label": "Elementary Math",
     "courses": ["Grade 1", "Grade 2", "Grade 3", "Grade 4", "Grade 5"]},
    {"key": "middle", "label": "Middle School Math",
     "courses": ["Grade 6", "Grade 7", "Grade 8"]},
    {"key": "algebra", "label": "Algebra",
     "courses": ["Algebra I", "Algebra II"]},
    {"key": "geometry", "label": "Geometry",
     "courses": ["Geometry"]},
    {"key": "statistics", "label": "Statistics & Probability",
     "courses": ["Statistical Reasoning"]},
    {"key": "precalculus", "label": "Pre-Calculus",
     "courses": ["Pre-Calculus"]},
    {"key": "calculus", "label": "Calculus",
     "courses": ["AP Calculus"]},
]

# Curriculum order of course names, flattened from the categories low->high. Used
# to break grade-level ties in the course dropdown: Statistical Reasoning,
# Pre-Calculus and AP Calculus are all grade 12, and plain alphabetical order
# would list AP Calculus before Pre-Calculus. Following the taxonomy keeps the
# pedagogical sequence (… Pre-Calculus, then AP Calculus).
_COURSE_ORDER = {
    name: i
    for i, name in enumerate(n for cat in DIAGNOSTIC_CATEGORIES for n in cat["courses"])
}


def course_sort_key(course_name, grade_level):
    """Sort key for listing courses: by grade, then curriculum order, then name.

    Courses absent from the taxonomy fall back to name order within their grade.
    """
    return (grade_level, _COURSE_ORDER.get(course_name, len(_COURSE_ORDER)), course_name)

def category_of_course_name(course_name):
    """Return the category key a course belongs to, or None if it's uncategorized."""
    for cat in DIAGNOSTIC_CATEGORIES:
        if course_name in cat["courses"]:
            return cat["key"]
    return None


# SM-2 seed state per band, chosen so each topic lands in its dashboard mastery
# bucket (see ``intervalLevel`` in Dashboard.jsx): New (interval <= 1), Learning
# (2-5), Familiar (6-20), Proficient (>= 21). "new" is seeded explicitly (unseen);
# the others replay real grade sequences through the scheduler for authentic
# ease/interval/repetitions (its ladder runs 1 -> 3 -> 8 -> 23 days).
_BAND_EXPLICIT = {
    "new": (srs.INITIAL_EASE, 0, 0),       # unseen, due today (New)
}
_BAND_SEQUENCES = {
    "learning": [5, 5],          # -> interval 3  (Learning)
    "familiar": [5, 5, 5],       # -> interval 8  (Familiar)
    "proficient": [5, 5, 5, 5],  # -> interval 23 (Proficient)
}


def seed_state_for_band(band):
    """Return the SM-2 (ease, interval, repetitions) for a seeding band.

    New uses an explicit state; the other bands are computed by
    replaying the band's quality sequence through the real scheduler, so those
    numbers are authentic algorithm output rather than hand-typed.
    """
    if band in _BAND_EXPLICIT:
        return _BAND_EXPLICIT[band]
    ease, interval, reps = srs.INITIAL_EASE, 0, 0
    for quality in _BAND_SEQUENCES[band]:
        ease, interval, reps = srs.update(ease, interval, reps, quality)
    return ease, interval, reps


# ---------------------------------------------------------------------------
# Calibration: which problems to ask, and how to read the answers.
#
# The diagnostic asks ~43 generated problems (plus the two profile questions, ~45
# in all) drawn from three *sections*, each a course split into units:
#   - "current":    the units the student has reached in their current course
#                   (the reported unit and every unit before it);
#   - "prior":      the whole course they most likely took the year before;
#   - "foundation": the whole course two years back, a short check for gaps.
# Problems are spread round-robin across each section's units, so every unit is
# probed once before any is probed twice. Answers are scored per topic and per
# unit, so one weak unit no longer drags down (or hides behind) the rest.
# ---------------------------------------------------------------------------

# Calibration problems per run. With the two profile questions the diagnostic is
# 45 questions; a student with less material (e.g. Grade 1, no prior course) gets
# fewer, since a topic is never asked twice.
NUM_CALIBRATION_PROBLEMS = 43

# How the problem budget is split between sections, in priority order. A section
# with fewer topics than its share hands the remainder to the others (current
# first), so the budget is spent wherever there is material.
SECTION_SHARES = [("current", 22), ("prior", 15), ("foundation", 6)]

# Outcome -> 0..1 score. "unfamiliar" is the student saying "I haven't learned
# this yet": as weak a signal of mastery as a miss, but recorded distinctly.
OUTCOME_SCORE = {
    "correct_first": 1.0, "correct_second": 0.5, "incorrect": 0.0, "unfamiliar": 0.0,
}

# Score a section is presumed to have before any evidence, i.e. what an untested
# section falls back to: the current course's reached units default to
# "learning", while the earlier courses are presumed mastered (the prior course
# proficient, the foundation course not worth re-selecting).
_SECTION_DEFAULT_SCORE = {"current": 0.6, "prior": 1.0, "foundation": 1.0}

# Pseudo-observations of the parent estimate mixed into each estimate (simple
# Bayesian shrinkage). A unit probed once leans on how the rest of its course
# went instead of swinging all the way on a single answer.
_SHRINK = 1.0

# Per band rule, (minimum score, band) thresholds checked top-down; the band None
# means "don't select". The current unit is what the student is learning right
# now, so it tops out at "learning" however well its problems go (and the view
# keeps its untested topics at "new").
_SECTION_BANDS = {
    "current_unit": [(0.75, "learning"), (0.0, "new")],
    "current": [(0.8, "familiar"), (0.4, "learning"), (0.0, "new")],
    "prior": [(0.8, "proficient"), (0.55, "familiar"), (0.3, "learning"), (0.0, "new")],
    "foundation": [(0.75, None), (0.4, "learning"), (0.0, "new")],
}

# A probed unit (other than the current one) whose answers average below this is
# reported back to the student as a focus area.
FOCUS_THRESHOLD = 0.5


def band_for_score(rule, score):
    """The SM-2 seeding band for a 0..1 mastery estimate under band rule ``rule``
    (a section key, or "current_unit").

    Returns None when the topic shouldn't be selected at all (a solid foundation
    topic would only clutter the deck).
    """
    for minimum, band in _SECTION_BANDS[rule]:
        if score >= minimum:
            return band
    return _SECTION_BANDS[rule][-1][1]


def _allocate(capacities, total):
    """Split ``total`` problems across sections, capped at each one's capacity.

    ``capacities`` is a list of ``(section_key, available_topic_count)`` in
    priority order. Each section first gets its proportional share (capped at
    its capacity); leftover budget then flows to sections with spare capacity,
    in priority order.
    """
    shares = dict(SECTION_SHARES)
    present = [k for k, cap in capacities if cap > 0]
    share_total = sum(shares.get(k, 0) for k in present) or 1
    quota = {
        key: min(cap, round(total * shares.get(key, 0) / share_total)) if cap > 0 else 0
        for key, cap in capacities
    }
    left = total - sum(quota.values())
    for key, cap in capacities:
        if left <= 0:
            break
        extra = min(left, cap - quota[key])
        quota[key] += extra
        left -= extra
    # Rounding can overshoot by one; trim from the lowest-priority section.
    for key, _ in reversed(capacities):
        while left < 0 and quota[key] > 0:
            quota[key] -= 1
            left += 1
    return quota


def plan_calibration(sections, total, rng):
    """Choose which topics to ask about, in the order to ask them.

    ``sections`` is a list of ``(section_key, units)`` in priority order, where
    ``units`` is an ordered list of topic lists (opaque items, one list per unit).
    Returns ``[(section_key, topic), ...]`` with no topic repeated: each section's
    quota is spread round-robin over its units (topics within a unit picked at
    random), and the result is ordered foundation -> prior -> current, units in
    curriculum order, so the run warms up on older material before reaching the
    current course.
    """
    pools = [(key, [rng.sample(list(u), len(u)) for u in units if u]) for key, units in sections]
    quota = _allocate([(k, sum(len(u) for u in us)) for k, us in pools], total)

    picked = {}
    for key, units in pools:
        per_unit = [[] for _ in units]
        need, depth = quota[key], 0
        while need > 0:
            progressed = False
            for i, unit in enumerate(units):
                if need > 0 and depth < len(unit):
                    per_unit[i].append(unit[depth])
                    need -= 1
                    progressed = True
            if not progressed:
                break
            depth += 1
        picked[key] = [(key, t) for unit_picks in per_unit for t in unit_picks]

    order = ["foundation", "prior", "current"]
    keys = [k for k in order if k in picked] + [k for k in picked if k not in order]
    return [item for k in keys for item in picked[k]]


def _shrunk_mean(scores, prior_score):
    return (sum(scores) + _SHRINK * prior_score) / (len(scores) + _SHRINK)


def assess_section(section, units, outcomes_by_topic):
    """Estimate mastery for every topic of a section from the calibration answers.

    ``units`` is an ordered list of ``(unit_key, [topic_id, ...])``;
    ``outcomes_by_topic`` maps a topic id to the outcome strings it got (unknown
    strings are ignored). Returns ``(topic_scores, unit_scores)``:

      - ``topic_scores``: topic id -> 0..1 estimate. A tested topic is scored on
        its own answers; an untested one inherits its unit's estimate.
      - ``unit_scores``: unit key -> ``(estimate, observed_mean_or_None, asked)``.
        The estimate blends the unit's answers with the section's overall
        estimate, which in turn blends all the section's answers with the
        section's presumed default, so thin evidence never swings a whole unit.
    """
    def scores_for(tid):
        return [OUTCOME_SCORE[o] for o in outcomes_by_topic.get(tid, ()) if o in OUTCOME_SCORE]

    all_scores = [s for _, tids in units for t in tids for s in scores_for(t)]
    section_score = _shrunk_mean(all_scores, _SECTION_DEFAULT_SCORE.get(section, 0.6))

    topic_scores, unit_scores = {}, {}
    for unit_key, tids in units:
        unit_obs = [s for t in tids for s in scores_for(t)]
        unit_score = _shrunk_mean(unit_obs, section_score)
        observed = sum(unit_obs) / len(unit_obs) if unit_obs else None
        unit_scores[unit_key] = (unit_score, observed, len(unit_obs))
        for t in tids:
            own = scores_for(t)
            topic_scores[t] = sum(own) / len(own) if own else unit_score
    return topic_scores, unit_scores


# Georgia-curriculum unit taxonomy. Each course maps to an ordered list of units
# (following the unit structure of Georgia's K-12 Mathematics course sequence);
# each unit lists the exact topic names (from ``seed_courses.CURRICULUM``) that
# belong to it. The unit the student reports they're "currently learning" is the
# learning frontier: every topic in that unit and the units before it counts as
# already learned. Authored here (rather than as a DB field) so the mapping needs
# no migration; a completeness test asserts every course topic lands in exactly
# one unit so the taxonomy can't silently drift from the curriculum.
COURSE_UNITS = {
    "Grade 1": [
        {"key": "g1-u1", "name": "Number Sense & Place Value", "topics": [
            "Place Value", "Compare Numbers", "Missing Number in a Sequence",
            "Even or Odd", "Ordinal Numbers"]},
        {"key": "g1-u2", "name": "Addition & Subtraction within 20", "topics": [
            "Addition of two numbers", "Subtraction of two numbers",
            "Add and Subtract Word Problem within 20"]},
    ],
    "Grade 2": [
        {"key": "g2-u1", "name": "Place Value within 1000", "topics": [
            "Add and Subtract within 1000", "Compare 3-Digit Numbers"]},
        {"key": "g2-u2", "name": "Money & Time", "topics": [
            "Convert minutes to hours and minutes", "Elapsed Time",
            "Add and Subtract Money", "Tell Time to the Nearest 5 Minutes",
            "Count Money Value"]},
        {"key": "g2-u3", "name": "Foundations of Multiplication", "topics": [
            "Arrays and Repeated Addition"]},
    ],
    "Grade 3": [
        {"key": "g3-u1", "name": "Multiplication & Division", "topics": [
            "Multiplication", "Division", "Missing Factor"]},
        {"key": "g3-u2", "name": "Fractions", "topics": [
            "Equivalent Fractions", "Fraction on a Number Line"]},
        {"key": "g3-u3", "name": "Measurement & Geometry", "topics": [
            "Perimeter of Polygons", "Area of a Rectangle", "Rounding"]},
        {"key": "g3-u4", "name": "Problem Solving", "topics": [
            "Two-Step Word Problem"]},
    ],
    "Grade 4": [
        {"key": "g4-u1", "name": "Factors & Multiples", "topics": [
            "Is Prime", "Is Composite", "Factors of a number",
            "Nth Multiple of a Number", "Factor Pairs Count"]},
        {"key": "g4-u2", "name": "Fractions", "topics": [
            "Compare Fractions", "Add Fractions", "Subtract Fractions",
            "Multiply a Fraction by a Whole Number", "Mixed and Improper Fractions"]},
        {"key": "g4-u3", "name": "Decimals", "topics": [
            "Fraction to Decimal", "Compare Decimals", "Add Decimals",
            "Subtract Decimals"]},
        {"key": "g4-u4", "name": "Operations & Geometry", "topics": [
            "Long Division with Remainder", "Angle Addition"]},
    ],
    "Grade 5": [
        {"key": "g5-u1", "name": "Operations & Expressions", "topics": [
            "Order of Operations", "Powers of Ten"]},
        {"key": "g5-u2", "name": "Fractions", "topics": [
            "Fraction Multiplication", "Divide Fractions",
            "Add and Subtract Unlike Denominators"]},
        {"key": "g5-u3", "name": "Decimals", "topics": [
            "Multiply Decimals", "Round Decimals", "Divide Decimals"]},
        {"key": "g5-u4", "name": "Measurement & Volume", "topics": [
            "Volume of a cube", "Volume of a cuboid", "Length Unit Conversion",
            "Metric Unit Conversion"]},
    ],
    "Grade 6": [
        {"key": "g6-u1", "name": "The Number System", "topics": [
            "Absolute difference between two numbers",
            "Greatest Common Divisor of N Numbers ( GCD / HCF )",
            "LCM (Least Common Multiple)", "Prime Factors", "Common Factors",
            "Signed Integer Operations", "Signed Fraction Operations",
            "Absolute Value Expression", "Order Rational Numbers",
            "Coordinate Distance"]},
        {"key": "g6-u2", "name": "Ratios & Proportional Relationships", "topics": [
            "Percentage of a number", "Unit Rate", "Equivalent Ratios",
            "Convert Between Fractions, Decimals, and Percents"]},
        {"key": "g6-u3", "name": "Expressions & Equations", "topics": [
            "Exponentiation", "Square", "Combine Like Terms",
            "Evaluate an Algebraic Expression", "Distributive Property",
            "One-Step Inequality"]},
        {"key": "g6-u4", "name": "Geometry", "topics": [
            "Area of Triangle", "Area of Trapezoid", "Surface area of a cube",
            "Surface area of a cuboid"]},
        {"key": "g6-u5", "name": "Statistics", "topics": [
            "Mean and Median", "Mean Absolute Deviation", "Interquartile Range",
            "Range of a Data Set", "Mode of a Data Set"]},
    ],
    "Grade 7": [
        {"key": "g7-u1", "name": "Proportional Relationships", "topics": [
            "Solve a Proportion", "Constant of Proportionality",
            "Scale Factor Length"]},
        {"key": "g7-u2", "name": "Percent Applications", "topics": [
            "Simple Interest", "Profit or Loss Percent",
            "Percentage difference between two numbers", "Percentage error",
            "Percent Increase or Decrease", "Discount, Tax, and Tip"]},
        {"key": "g7-u3", "name": "Expressions & Equations", "topics": [
            "Basic Algebra", "Two-Step Equation", "Multi-Step Equation",
            "Multi-Step Inequality", "Celsius to Fahrenheit"]},
        {"key": "g7-u4", "name": "Geometry", "topics": [
            "Complementary and Supplementary Angle", "Third Angle of Triangle",
            "Fourth Angle of Quadrilateral", "Area of Circle",
            "Circumference of Circle",
            "Area of Circle given center and a point on circle",
            "Surface area of a cone", "Surface area of a cylinder",
            "Curved surface area of a cylinder", "Surface area of a pyramid"]},
        {"key": "g7-u5", "name": "Probability", "topics": [
            "Probability of a certain sum appearing on faces of dice",
            "Probability of Compound Events"]},
    ],
    "Grade 8": [
        {"key": "g8-u1", "name": "Real Numbers, Exponents & Scientific Notation",
         "topics": [
            "Square Root", "Cube Root", "Approximate an Irrational Square Root",
            "Product of scientific notations", "Scientific Notation Operations",
            "Integer Exponent Rules"]},
        {"key": "g8-u2", "name": "Linear Equations & Systems", "topics": [
            "Linear Equations", "Variables on Both Sides",
            "Solve a System of Equations in R^2",
            "Number of Solutions of a Linear System", "Slope from Two Points",
            "Slope-Intercept Form from Standard Form", "Line from Slope and a Point"]},
        {"key": "g8-u3", "name": "Functions", "topics": [
            "Evaluate a Function", "Linear Function Value", "Compare Two Functions"]},
        {"key": "g8-u4", "name": "Geometry & Transformations", "topics": [
            "Pythagorean Theorem", "Translate a Point", "Reflect a Point",
            "Rotate a Point", "Dilate a Point", "Volume of a cylinder",
            "Volume of a cone", "Volume of a sphere", "Volume of a hemisphere",
            "Surface area of a sphere"]},
    ],
    "Algebra I": [
        {"key": "alg1-u1", "name": "Expressions & Exponent Rules", "topics": [
            "Simplify Square Root", "Comparing Surds", "Power of Powers",
            "Quotient of Powers with Same Base", "Quotient of Powers with Same Power",
            "Product of Powers with the Same Base", "Power of a Product",
            "Negative Exponents"]},
        {"key": "alg1-u2", "name": "Linear Equations & Inequalities", "topics": [
            "Solve a Literal Equation", "Absolute Value Equation",
            "Solve a Linear Inequality", "Absolute-Value Inequality",
            "Equation of Line from Two Points", "Point-Slope Form",
            "Intersection of two lines", "Solve a System of Equations",
            "Direct and Inverse Variation"]},
        {"key": "alg1-u3", "name": "Quadratic Functions", "topics": [
            "Expanding Factored Binomial", "Multiply Binomials",
            "Factoring Quadratic", "Quadratic Equation",
            "Vertex of a Quadratic in Vertex Form", "Axis of Symmetry of a Parabola",
            "Completing the Square", "Discriminant and Number of Real Roots",
            "Sum and Product of the Roots"]},
        {"key": "alg1-u4", "name": "Exponential Functions & Sequences", "topics": [
            "Evaluate an Exponential Function", "Exponential Growth and Decay",
            "Compound Interest", "Arithmetic Progression Term",
            "Arithmetic Progression Sum", "Geometric Progression"]},
        {"key": "alg1-u5", "name": "Functions & Rational Expressions", "topics": [
            "Domain of a Function", "Simplify a Rational Expression"]},
    ],
    "Geometry": [
        {"key": "geo-u1", "name": "Coordinate Geometry", "topics": [
            "Distance between 2 points", "Midpoint of two points",
            "Polygon Area from Vertices"]},
        {"key": "geo-u2", "name": "Congruence, Similarity & Polygons", "topics": [
            "Sum of Angles of Polygon", "Angle of a Regular Polygon",
            "Valid Triangle", "Similar Triangles Missing Side",
            "Scale Factor to Area or Volume Ratio", "Area of a Regular Polygon"]},
        {"key": "geo-u3", "name": "Right Triangle Trigonometry", "topics": [
            "Right Triangle Side with Trigonometry",
            "Right Triangle Side with the Pythagorean Theorem",
            "Special Right Triangles", "Degrees to Radians", "Radians to Degrees"]},
        {"key": "geo-u4", "name": "Circles & Volume", "topics": [
            "Arc length of Angle", "Area of a Sector", "Inscribed Angle Theorem",
            "Segment Lengths in Circles",
            "Equation of a Circle from Center and Radius",
            "Center and Radius from a Circle Equation", "Volume of a pyramid",
            "Volume of the frustum of a cone", "Composite Solid Volume"]},
        {"key": "geo-u5", "name": "Probability", "topics": [
            "Conditional Probability from a Two-Way Table",
            "Compound Probability of Independent Events",
            "Expected Value of a Discrete Distribution"]},
    ],
    "Algebra II": [
        {"key": "alg2-u1", "name": "Complex Numbers & Systems", "topics": [
            "Add and Subtract Complex Numbers", "Multiplication of 2 complex numbers",
            "Complex Number Division", "Modulus of a Complex Number",
            "System of Three Equations",
            "Solve a 2x2 Linear System"]},
        {"key": "alg2-u2", "name": "Polynomial Functions", "topics": [
            "Evaluate a Polynomial", "Polynomial Division by a Linear Factor",
            "Remainder Theorem", "Rational Root Theorem",
            "Build a Polynomial from Its Roots", "Solve a Polynomial by Factoring",
            "End Behavior of a Polynomial", "Average Rate of Change over Interval",
            "Conic Equation from Features"]},
        {"key": "alg2-u3", "name": "Rational & Radical Functions", "topics": [
            "Rational Exponents", "Solve a Radical Equation",
            "Rationalize a Denominator Using the Conjugate",
            "Solve a Radical Equation Using the Conjugate", "Solve a Rational Equation",
            "Rational Expression Operations"]},
        {"key": "alg2-u4", "name": "Exponential & Logarithmic Functions", "topics": [
            "Logarithm", "Evaluate a Logarithm", "Logarithm Product Rule",
            "Logarithm Quotient Rule", "Logarithm Power Rule", "Change of Base Formula",
            "Solve an Exponential Equation with Logarithms"]},
        {"key": "alg2-u5", "name": "Functions & Sets", "topics": [
            "Function Composition", "Inverse of a Linear Function",
            "Inverse of a Non-Linear Function",
            "Union, Intersection, Difference of Two Sets"]},
        {"key": "alg2-u6", "name": "Counting & Statistics", "topics": [
            "Factorial", "Combinations of Objects", "Permutations",
            "Z-Score of a Data Value", "Empirical Rule (68-95-99.7)"]},
    ],
    "Statistical Reasoning": [
        {"key": "stat-u1", "name": "Descriptive Statistics", "topics": [
            "Mean, Standard Deviation and Variance", "Five-Number Summary", "Z-Score",
            "Percentile Rank", "Relative Frequency", "Correlation Coefficient",
            "Least-Squares Regression Line"]},
        {"key": "stat-u2", "name": "Probability", "topics": [
            "Conditional Probability", "Counting to Probability",
            "Odds from Probability", "Expected Value and Variance"]},
        {"key": "stat-u3", "name": "Probability Distributions", "topics": [
            "Binomial distribution", "Normal Distribution Probability"]},
        {"key": "stat-u4", "name": "Statistical Inference", "topics": [
            "Confidence interval For sample S", "Margin of Error",
            "Standard Error of the Mean", "Sample Proportion Confidence Interval",
            "Test Statistic for a Mean or Proportion"]},
    ],
    "Pre-Calculus": [
        {"key": "precalc-u1", "name": "Trigonometric Functions & the Unit Circle",
         "topics": [
            "Coordinates on the Unit Circle", "Sine on the Unit Circle",
            "Cosine on the Unit Circle", "Tangent on the Unit Circle",
            "Inverse Trigonometric Values", "Sinusoid Features",
            "Values of a Periodic Function", "Sinusoid Transformations",
            "Sinusoidal Models in Context", "Tangent Function Features",
            "Secant, Cosecant, and Cotangent Values"]},
        {"key": "precalc-u2", "name": "Trigonometric Identities & Equations",
         "topics": [
            "Angle Sum", "Double-Angle Values", "Half-Angle Formula Values",
            "Sum and Difference Formula Values", "Simplify Using Trig Identities",
            "Solve a Trigonometric Equation", "Quadratic-Form Trigonometric Equation",
            "Trigonometric Inequalities"]},
        {"key": "precalc-u3", "name": "Triangle Trigonometry", "topics": [
            "Law of Sines", "Law of Cosines", "Area of an Oblique Triangle"]},
        {"key": "precalc-u4", "name": "Vectors & Complex Numbers", "topics": [
            "Vector Operations (2D)", "Angle between 2 vectors",
            "Dot product of 2 vectors", "Orthogonal Projection",
            "Euclidian norm or L2 norm of a vector", "Complex to polar form",
            "De Moivre's Theorem", "Vector-Valued Functions"]},
        {"key": "precalc-u5", "name": "Polar & Parametric", "topics": [
            "Polar to Rectangular Coordinates", "Rectangular to Polar Coordinates",
            "Polar and Rectangular Equation Conversion", "Polar Graph Features",
            "Rates of Change in Polar Functions", "Eliminate the Parameter",
            "Position of a Parametric Particle",
            "Average Rate of Change of a Parametric Function",
            "Parametric Circles and Line Segments",
            "Points on an Implicitly Defined Curve", "Parametrize an Ellipse",
            "Classify a Conic from General Form"]},
        {"key": "precalc-u6", "name": "Rational Functions", "topics": [
            "Vertical Asymptotes of a Rational Function",
            "Zeros of a Rational Function", "Holes of a Rational Function",
            "Horizontal Asymptote of a Rational Function",
            "Slant Asymptote of a Rational Function",
            "Y-Intercept of a Rational Function", "Rational Inequality",
            "Partial Fraction Decomposition"]},
        {"key": "precalc-u8", "name": "Polynomial Functions & Modeling", "topics": [
            "Change in Tandem: Increasing and Concavity",
            "Second Differences of a Quadratic",
            "Polynomial Degree from Finite Differences", "Complex Conjugate Zeros",
            "Even and Odd Functions (Symmetry)",
            "Transform a Point on a Function's Graph",
            "Identify a Linear, Quadratic, or Exponential Model",
            "Predict with a Quadratic Model"]},
        {"key": "precalc-u9", "name": "Exponential & Logarithmic Functions", "topics": [
            "Exponential Function from Two Points", "Rewrite an Exponential Expression",
            "Residual of a Regression Model",
            "Evaluate the Inverse of an Exponential Function",
            "Features of a Logarithmic Function", "Solve a Logarithmic Equation",
            "Exponential and Logarithmic Inequalities",
            "Logarithmic Scales in Context (pH, Decibels, Richter)",
            "Exponential Model from a Semi-Log Plot"]},
        {"key": "precalc-u7", "name": "Sequences & Series", "topics": [
            "Finite Geometric Series Sum", "Sigma-Notation Arithmetic Sum",
            "Recursive Sequence Nth Term", "Limit of a Rational Sequence",
            "Binomial Theorem Term"]},
    ],
    "AP Calculus": [
        {"key": "calc-u1", "name": "Limits & Continuity", "topics": [
            "Limit of a Rational Function", "Limit Using the Conjugate",
            "L'Hopital's Rule", "Limit from a Table",
            "One-Sided Limits of a Piecewise Function", "Limit of a Complex Fraction",
            "Squeeze Theorem and Special Trig Limits", "Classify a Discontinuity",
            "Continuity at a Point and on an Interval", "Make a Function Continuous",
            "Infinite Limits and Vertical Asymptotes",
            "Limits at Infinity and Horizontal Asymptotes",
            "Intermediate Value Theorem"]},
        {"key": "calc-u2", "name": "Differentiation", "topics": [
            "Derivative Using the Limit Definition", "Power Rule Differentiation",
            "Derivative of a Polynomial", "Trigonometric Differentiation",
            "Derivative of Exponential, Log, or Trig Function",
            "Product Rule at a Point", "Quotient Rule at a Point",
            "Chain Rule at a Point", "Higher-Order Derivative at a Point",
            "Implicit Differentiation", "Average and Instantaneous Rate of Change",
            "Estimate a Derivative from a Table", "Differentiability and Continuity",
            "Power Rule with Negative and Fractional Exponents",
            "Normal Line to a Curve", "Make a Piecewise Function Differentiable",
            "Derivative of an Inverse Function",
            "Derivatives of Inverse Trigonometric Functions"]},
        {"key": "calc-u3", "name": "Applications of Derivatives", "topics": [
            "Tangent Line to a Polynomial", "Critical Points and Extrema",
            "Inflection Point of a Cubic", "Concavity Interval", "Mean Value Theorem",
            "Particle Motion", "Related Rates", "Derivatives in Context",
            "Local Linear Approximation", "Increasing and Decreasing Intervals",
            "First Derivative Test", "Second Derivative Test",
            "Absolute Extrema on a Closed Interval", "Optimization",
            "Behavior of Implicit Curves"]},
        {"key": "calc-u4", "name": "Integration", "topics": [
            "Power Rule Integration", "Indefinite Integral of a Polynomial",
            "Definite Integral of a Polynomial",
            "Definite Integral of Quadratic Equation",
            "Definite Integral by u-Substitution", "Integration by Parts",
            "Riemann Sum", "Trapezoidal Rule",
            "Derivative of an Accumulation Function (FTC)",
            "Integration by Partial Fractions", "Improper Integrals"]},
        {"key": "calc-u8", "name": "Differential Equations", "topics": [
            "Separable Differential Equation", "Slope Fields", "Euler's Method",
            "Logistic Growth"]},
        {"key": "calc-u5", "name": "Applications of Integration", "topics": [
            "Area Between Curves", "Average Value of a Function",
            "Volume of a Solid of Revolution", "Volume by the Washer Method",
            "Arc Length of a Curve"]},
        {"key": "calc-u9", "name": "Parametric, Polar & Vector Functions", "topics": [
            "Derivatives of Parametric Equations", "Parametric and Vector Motion",
            "Polar Area and Slope"]},
        {"key": "calc-u6", "name": "Series", "topics": [
            "Taylor/Maclaurin Coefficient", "Infinite Geometric Series",
            "Series Convergence Tests", "Radius and Interval of Convergence",
            "Series Error Bounds"]},
    ],
    # Test-prep courses (seed_courses.EXAM_PREP_COURSES): units are the exams'
    # own content domains, and these lists are the courses' topics.
    "SAT Math": [
        {"key": "sat-u1", "name": "Algebra", "topics": [
            "Multi-Step Equation",
            "Variables on Both Sides",
            "Solve a Literal Equation",
            "Linear Function Value",
            "Slope from Two Points",
            "Slope-Intercept Form from Standard Form",
            "Line from Slope and a Point",
            "Equation of Line from Two Points",
            "Compare Two Functions",
            "Solve a System of Equations",
            "Number of Solutions of a Linear System",
            "Intersection of two lines",
            "Solve a Linear Inequality",
        ]},
        {"key": "sat-u2", "name": "Advanced Math", "topics": [
            "Evaluate a Function",
            "Function Composition",
            "Multiply Binomials",
            "Expanding Factored Binomial",
            "Factoring Quadratic",
            "Quadratic Equation",
            "Completing the Square",
            "Discriminant and Number of Real Roots",
            "Sum and Product of the Roots",
            "Vertex of a Quadratic in Vertex Form",
            "Axis of Symmetry of a Parabola",
            "Rational Exponents",
            "Negative Exponents",
            "Simplify Square Root",
            "Absolute Value Equation",
            "Solve a Radical Equation",
            "Solve a Rational Equation",
            "Simplify a Rational Expression",
            "Polynomial Division by a Linear Factor",
            "Remainder Theorem",
            "Transform a Point on a Function's Graph",
            "Exponential Growth and Decay",
            "Exponential Function from Two Points",
            "Rewrite an Exponential Expression",
            "Compound Interest",
        ]},
        {"key": "sat-u3", "name": "Problem-Solving and Data Analysis", "topics": [
            "Unit Rate",
            "Solve a Proportion",
            "Direct and Inverse Variation",
            "Length Unit Conversion",
            "Percentage of a number",
            "Percent Increase or Decrease",
            "Discount, Tax, and Tip",
            "Mean and Median",
            "Range of a Data Set",
            "Interquartile Range",
            "Identify a Linear, Quadratic, or Exponential Model",
            "Residual of a Regression Model",
            "Relative Frequency",
            "Conditional Probability from a Two-Way Table",
            "Probability of Compound Events",
        ]},
        {"key": "sat-u4", "name": "Geometry and Trigonometry", "topics": [
            "Complementary and Supplementary Angle",
            "Third Angle of Triangle",
            "Sum of Angles of Polygon",
            "Similar Triangles Missing Side",
            "Pythagorean Theorem",
            "Special Right Triangles",
            "Right Triangle Side with Trigonometry",
            "Area of Triangle",
            "Area of Circle",
            "Circumference of Circle",
            "Arc length of Angle",
            "Area of a Sector",
            "Degrees to Radians",
            "Inscribed Angle Theorem",
            "Equation of a Circle from Center and Radius",
            "Center and Radius from a Circle Equation",
            "Distance between 2 points",
            "Midpoint of two points",
            "Volume of a cylinder",
            "Volume of a cone",
            "Volume of a sphere",
            "Volume of a pyramid",
            "Surface area of a cuboid",
            "Scale Factor to Area or Volume Ratio",
        ]},
    ],
    "ACT Math": [
        {"key": "act-u1", "name": "Integrating Essential Skills", "topics": [
            "Percentage of a number",
            "Percent Increase or Decrease",
            "Discount, Tax, and Tip",
            "Simple Interest",
            "Unit Rate",
            "Solve a Proportion",
            "Length Unit Conversion",
            "Convert Between Fractions, Decimals, and Percents",
            "LCM (Least Common Multiple)",
            "Greatest Common Divisor of N Numbers ( GCD / HCF )",
            "Scientific Notation Operations",
            "Signed Fraction Operations",
        ]},
        {"key": "act-u2", "name": "Number & Quantity", "topics": [
            "Simplify Square Root",
            "Rational Exponents",
            "Integer Exponent Rules",
            "Rationalize a Denominator Using the Conjugate",
            "Add and Subtract Complex Numbers",
            "Multiplication of 2 complex numbers",
            "Complex Number Division",
            "Vector Operations (2D)",
            "Euclidian norm or L2 norm of a vector",
        ]},
        {"key": "act-u3", "name": "Algebra", "topics": [
            "Multi-Step Equation",
            "Solve a Literal Equation",
            "Solve a Linear Inequality",
            "Absolute Value Equation",
            "Absolute-Value Inequality",
            "Slope from Two Points",
            "Equation of Line from Two Points",
            "Point-Slope Form",
            "Solve a System of Equations",
            "Multiply Binomials",
            "Factoring Quadratic",
            "Quadratic Equation",
            "Discriminant and Number of Real Roots",
            "Simplify a Rational Expression",
            "Rational Expression Operations",
            "Solve a Radical Equation",
            "Solve a Rational Equation",
            "Direct and Inverse Variation",
        ]},
        {"key": "act-u4", "name": "Functions", "topics": [
            "Evaluate a Function",
            "Function Composition",
            "Inverse of a Linear Function",
            "Domain of a Function",
            "Vertex of a Quadratic in Vertex Form",
            "Transform a Point on a Function's Graph",
            "Build a Polynomial from Its Roots",
            "Remainder Theorem",
            "Exponential Growth and Decay",
            "Compound Interest",
            "Evaluate a Logarithm",
            "Logarithm Product Rule",
            "Solve an Exponential Equation with Logarithms",
            "Arithmetic Progression Term",
            "Arithmetic Progression Sum",
            "Geometric Progression",
            "Sinusoid Features",
        ]},
        {"key": "act-u5", "name": "Geometry", "topics": [
            "Complementary and Supplementary Angle",
            "Sum of Angles of Polygon",
            "Angle of a Regular Polygon",
            "Pythagorean Theorem",
            "Special Right Triangles",
            "Similar Triangles Missing Side",
            "Area of Triangle",
            "Area of Trapezoid",
            "Area of Circle",
            "Circumference of Circle",
            "Arc length of Angle",
            "Area of a Sector",
            "Volume of a cylinder",
            "Volume of a cone",
            "Volume of a sphere",
            "Surface area of a cuboid",
            "Distance between 2 points",
            "Midpoint of two points",
            "Equation of a Circle from Center and Radius",
            "Center and Radius from a Circle Equation",
            "Conic Equation from Features",
            "Right Triangle Side with Trigonometry",
            "Coordinates on the Unit Circle",
            "Degrees to Radians",
            "Law of Sines",
            "Law of Cosines",
            "Simplify Using Trig Identities",
        ]},
        {"key": "act-u6", "name": "Statistics & Probability", "topics": [
            "Mean and Median",
            "Mode of a Data Set",
            "Range of a Data Set",
            "Counting to Probability",
            "Probability of Compound Events",
            "Conditional Probability from a Two-Way Table",
            "Expected Value of a Discrete Distribution",
            "Permutations",
            "Combinations of Objects",
        ]},
    ],
}


def units_for_course(course_name):
    """Ordered list of unit dicts (``{"key", "name", "topics"}``) for a course.

    Returns ``[]`` for a course with no authored units, so callers degrade to
    "whole course" behavior rather than raising.
    """
    return COURSE_UNITS.get(course_name, [])


# Per course, each topic name -> its position in the course's flattened unit
# order (unit 1's topics, then unit 2's, …). Lets topics be listed in curriculum
# unit order regardless of the order they were inserted / their database id.
_TOPIC_ORDER = {
    course_name: {
        topic_name: i
        for i, topic_name in enumerate(t for u in units for t in u["topics"])
    }
    for course_name, units in COURSE_UNITS.items()
}


def topic_order_key(course_name, topic_name):
    """Sort key placing a topic in its course's unit order.

    Topics outside the taxonomy (or in an uncatalogued course) sort after the
    known ones, then by name, so any stray still renders deterministically.
    """
    order = _TOPIC_ORDER.get(course_name, {})
    return (order.get(topic_name, len(order)), topic_name)


# Per course, each topic name -> its unit dict (``{"key", "name"}``). Lets the
# API tag each topic with the unit it belongs to, so the frontend can group
# topics under unit headings.
_TOPIC_UNIT = {
    course_name: {
        topic_name: {"key": unit["key"], "name": unit["name"]}
        for unit in units
        for topic_name in unit["topics"]
    }
    for course_name, units in COURSE_UNITS.items()
}


def unit_for_topic(course_name, topic_name):
    """The unit (``{"key", "name"}``) a topic belongs to, or ``None``.

    ``None`` for a topic outside the taxonomy (or an uncatalogued course), so the
    frontend can group those stray topics on their own.
    """
    return _TOPIC_UNIT.get(course_name, {}).get(topic_name)


def learned_unit_topic_names(course_name, unit_key):
    """Topic names in the units up to and including ``unit_key`` (a set).

    Units are ordered pedagogically, so the reported current unit is the learning
    frontier: every topic in it and the earlier units counts as already learned.
    If ``unit_key`` isn't found (or the course has no authored units), returns all
    the course's unit topics — treating the whole course as learned — so the
    current course is never left empty for want of a match.
    """
    names = set()
    for unit in units_for_course(course_name):
        names.update(unit["topics"])
        if unit["key"] == unit_key:
            return names
    return names


def learned_units(course_name, unit_key):
    """The unit dicts up to and including ``unit_key``, in curriculum order.

    Same frontier rule (and same whole-course fallback for an unknown key) as
    ``learned_unit_topic_names``, but keeps the unit grouping so the calibration
    can spread its problems across units.
    """
    units = units_for_course(course_name)
    for i, unit in enumerate(units):
        if unit["key"] == unit_key:
            return units[: i + 1]
    return list(units)


def current_unit_topic_names(course_name, unit_key):
    """Topic names in just the reported current unit (a set).

    Empty if the unit isn't found (or none authored) — the caller then treats the
    whole learned set as earlier units, so no topic is wrongly marked "new".
    """
    for unit in units_for_course(course_name):
        if unit["key"] == unit_key:
            return set(unit["topics"])
    return set()
