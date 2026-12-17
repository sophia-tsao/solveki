"""Diagnostic-test endpoints: onboarding "cold start" solver.

Three views back the diagnostic (two profile questions + ~43 problems):
  - GET  /diagnostic/config/  the course list, the Georgia-curriculum units per
                              course for the "which unit" question, and the
                              problem budget (for the progress bar).
  - POST /diagnostic/start/   generated problems spread across the units of the
                              current course (reached so far), the prior-year
                              course, and the course before that.
  - POST /diagnostic/submit/  current course + unit + per-problem outcomes ->
                              per-topic selections + SM-2 seeds.

The unit taxonomy and seeding rules are pure and live in
``myapp.diagnostic_config``; this module resolves them against the database,
reuses the existing problem generator, and writes the user's selections/schedule.
"""

import datetime
import json
import logging
import random

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt

from ..models import Course, UserTopicSelection, TopicReview
from ..diagnostic_config import (
    FOCUS_THRESHOLD,
    NUM_CALIBRATION_PROBLEMS,
    assess_section,
    band_for_score,
    category_of_course_name,
    course_sort_key,
    learned_units,
    plan_calibration,
    seed_state_for_band,
    units_for_course,
)
from .common import _require_auth
from .problems import _make_problem_for_topic
from .deck import _regenerate_deck_tail, _client_today
from .assignments import _assigned_topic_ids

logger = logging.getLogger(__name__)

def _prior_course(current_course):
    """The single course the student most likely took the year before, or None.

    "The year before" = the course with the greatest grade level strictly below
    the current course's. Ties (multiple courses at that grade) are broken toward
    the one in the same curriculum track (category), then by curriculum order, so
    e.g. Algebra I picks the grade below it rather than a same-grade elective.
    Test-prep courses (SAT/ACT) aren't a school year, so they're never picked.
    """
    below = [
        c for c in Course.objects.filter(is_exam_prep=False)
        if c.grade_level < current_course.grade_level
    ]
    if not below:
        return None
    top_grade = max(c.grade_level for c in below)
    candidates = [c for c in below if c.grade_level == top_grade]
    current_category = category_of_course_name(current_course.course_name)
    candidates.sort(
        key=lambda c: (
            category_of_course_name(c.course_name) != current_category,
            course_sort_key(c.course_name, c.grade_level),
        )
    )
    return candidates[0]


def _usable_topics(course):
    """Topics in a course that have a resolvable problem generator."""
    return list(
        course.topics.exclude(generator_name__isnull=True).exclude(generator_name="")
    )


@csrf_exempt
@require_http_methods(["GET"])
def diagnostic_config(request):
    """Course list (for the "current course" dropdown) plus, keyed by course id,
    the ordered Georgia-curriculum units that have at least one usable topic (for
    the "which unit are you learning" dropdown). Test-prep courses are left
    out: the diagnostic places a student by the school course they're in."""
    auth = _require_auth(request)
    if auth:
        return auth

    courses_qs = sorted(
        Course.objects.filter(is_exam_prep=False),
        key=lambda c: course_sort_key(c.course_name, c.grade_level),
    )
    units_by_course = {}
    for course in courses_qs:
        usable = {t.topic_name for t in _usable_topics(course)}
        units = [
            {"key": u["key"], "name": u["name"]}
            for u in units_for_course(course.course_name)
            if any(name in usable for name in u["topics"])
        ]
        units_by_course[course.id] = units

    courses = [
        {"id": c.id, "course_name": c.course_name, "grade_level": c.grade_level}
        for c in courses_qs
    ]
    return JsonResponse({
        "courses": courses,
        "units_by_course": units_by_course,
        "num_calibration_problems": NUM_CALIBRATION_PROBLEMS,
    })


def _unit_groups(course, units):
    """Group ``course``'s usable topics by ``units`` (authored unit dicts).

    Returns ``[(unit_key, unit_name, [Topic, ...]), ...]`` in unit order, topics
    by id, units with no usable topic dropped.
    """
    by_name = {t.topic_name: t for t in _usable_topics(course)}
    groups = []
    for unit in units:
        topics = sorted((by_name[n] for n in unit["topics"] if n in by_name), key=lambda t: t.id)
        if topics:
            groups.append((unit["key"], unit["name"], topics))
    return groups


def _sections(current_course, unit_key):
    """The diagnostic's sections for a student: ``[(key, course, groups), ...]``.

    In priority order: "current" (the reached units of the current course),
    "prior" (all of the prior-year course) and "foundation" (all of the course
    before that). ``groups`` is as returned by ``_unit_groups``. A course with no
    authored units is treated as one unnamed unit holding all its usable topics.
    """
    def groups_for(course, units):
        if not units_for_course(course.course_name):
            topics = sorted(_usable_topics(course), key=lambda t: t.id)
            return [(None, None, topics)] if topics else []
        return _unit_groups(course, units)

    sections = [("current", current_course,
                 groups_for(current_course, learned_units(current_course.course_name, unit_key)))]
    prior = _prior_course(current_course)
    if prior is not None:
        sections.append(("prior", prior, groups_for(prior, units_for_course(prior.course_name))))
        foundation = _prior_course(prior)
        if foundation is not None:
            sections.append(("foundation", foundation,
                             groups_for(foundation, units_for_course(foundation.course_name))))
    return sections


@csrf_exempt
@require_http_methods(["POST"])
def diagnostic_start(request):
    """Generate the calibration problems for the student.

    Up to NUM_CALIBRATION_PROBLEMS problems, one per topic, spread round-robin
    across the units of each section (see ``plan_calibration``): the reached
    units of the current course (never units beyond the reported one), the
    prior-year course, and the course two years back. Ships the solution
    (matching the deck/problem contract: grading is client-side).
    """
    auth = _require_auth(request)
    if auth:
        return auth
    body = json.loads(request.body)
    course_id = body.get("current_course_id")
    unit_key = body.get("current_unit_key")

    problems = []
    course = Course.objects.filter(id=course_id).first() if course_id else None
    if course is not None:
        sections = _sections(course, unit_key)
        plan = plan_calibration(
            [(key, [topics for _, _, topics in groups]) for key, _, groups in sections],
            NUM_CALIBRATION_PROBLEMS,
            random.Random(),
        )
        for _section, topic in plan:
            try:
                made = _make_problem_for_topic(topic)
            except Exception:  # one broken generator mustn't sink the whole run
                logger.exception("Diagnostic problem generation failed for topic %s", topic.id)
                made = None
            if made is None:
                continue
            problems.append({
                "topic_id": made["topic_id"],
                "problem": made["problem"],
                "solution": made["solution"],
                "alternatives": made["alternatives"],
                # Dropdown options for a worded answer from a fixed set.
                **({"choices": made["choices"]} if made.get("choices") else {}),
            })
    return JsonResponse({"problems": problems})


def _seed_reviews(user, seeds):
    """Create TopicReview rows for the seed plan, never clobbering existing state.

    `seeds` is a list of ``(topic_id, ease, interval, repetitions, due_date)``.
    A topic the user already has a review for (e.g. from a prior diagnostic or
    real practice) is left untouched, so re-running the diagnostic can't erase
    genuine history — it only fills in schedules for newly seeded topics.
    """
    topic_ids = [s[0] for s in seeds]
    existing = set(
        TopicReview.objects.filter(user=user, topic_id__in=topic_ids)
        .values_list("topic_id", flat=True)
    )
    to_create = [
        TopicReview(
            user=user, topic_id=topic_id,
            ease=ease, interval=interval, repetitions=reps, due_date=due,
        )
        for (topic_id, ease, interval, reps, due) in seeds
        if topic_id not in existing
    ]
    TopicReview.objects.bulk_create(to_create, ignore_conflicts=True)


@csrf_exempt
@require_http_methods(["POST"])
def diagnostic_submit(request):
    """Turn the current course + unit + problem results into selections + SM-2 seeds.

    Every topic of each section gets a 0..1 mastery estimate (``assess_section``):
    a tested topic from its own answer, an untested one from its unit's answers,
    blended with the section's overall result so thin evidence can't swing a
    unit. The estimate picks the topic's band (``band_for_score``):
      - current unit (being learned now): "new", or "learning" if aced;
      - earlier reached units of the current course: "new" / "learning" /
        "familiar";
      - prior-year course: "new" ... "proficient" (presumed proficient where
        untested, as before);
      - foundation course (two years back): selected only where it looks weak,
        so a solid foundation doesn't clutter the deck.
    Units the student hasn't reached yet are left unselected. The response also
    lists ``focus_units``: probed units (outside the current one) that came out
    weak, weakest first.

    The diagnostic owns the whole selection set: the user's existing selections
    are cleared first, so retaking with different answers resets to a clean slate
    rather than accumulating. SM-2 review *history* is preserved (see
    ``_seed_reviews``), matching manual deselect/reselect. Rebuilds today's deck
    once at the end.
    """
    auth = _require_auth(request)
    if auth:
        return auth
    today = _client_today(request)
    body = json.loads(request.body)
    course_id = body.get("current_course_id")
    unit_key = body.get("current_unit_key")
    results = body.get("results") or []
    user = request.user

    outcomes_by_topic = {}
    for r in results:
        if isinstance(r, dict) and isinstance(r.get("topic_id"), int):
            outcomes_by_topic.setdefault(r["topic_id"], []).append(r.get("outcome"))

    current_course = Course.objects.filter(id=course_id).first() if course_id else None
    selections = []
    seeds = []
    summary = {}  # course_name -> selected topic count
    focus = []    # (observed score, course order, unit order, entry)
    seed_states = {}

    if current_course is not None:
        for order, (section, course, groups) in enumerate(_sections(current_course, unit_key)):
            def is_current_unit(key):
                return section == "current" and key is not None and key == unit_key

            topic_scores, unit_scores = assess_section(
                section,
                [(key, [t.id for t in topics]) for key, _, topics in groups],
                outcomes_by_topic,
            )
            for unit_index, (key, name, topics) in enumerate(groups):
                rule = "current_unit" if is_current_unit(key) else section
                for topic in topics:
                    score = topic_scores[topic.id]
                    if rule == "current_unit" and topic.id not in outcomes_by_topic:
                        # The unit being learned right now: only a topic the
                        # student actually showed they know moves off "new".
                        score = 0.0
                    band = band_for_score(rule, score)
                    if band is None:
                        continue
                    if band not in seed_states:
                        seed_states[band] = seed_state_for_band(band)
                    ease, interval, reps = seed_states[band]
                    due = today if interval == 0 else today + datetime.timedelta(days=interval)
                    selections.append(UserTopicSelection(user=user, topic=topic))
                    seeds.append((topic.id, ease, interval, reps, due))
                    summary[course.course_name] = summary.get(course.course_name, 0) + 1

                _, observed, asked = unit_scores[key]
                if not is_current_unit(key) and asked and observed < FOCUS_THRESHOLD:
                    focus.append((observed, order, unit_index, {
                        "course_name": course.course_name,
                        "unit_name": name or course.course_name,
                        "correct": round(observed * asked, 1),
                        "asked": asked,
                    }))

    # Reset to a clean slate so a retake reflects only the new results (any topics
    # selected before — by a prior diagnostic or by hand — are cleared), except
    # topics a teacher assigned, which stay selected. Review history is left
    # untouched: _seed_reviews skips topics that already have a schedule, so
    # genuine practice progress survives a retake.
    UserTopicSelection.objects.filter(user=user).exclude(
        topic_id__in=_assigned_topic_ids(user)
    ).delete()
    UserTopicSelection.objects.bulk_create(selections, ignore_conflicts=True)
    _seed_reviews(user, seeds)

    # Apply the new selections to today's deck immediately (one batched rebuild
    # rather than the per-toggle rebuild the courses endpoints do).
    _regenerate_deck_tail(user, today)

    selected_count = sum(summary.values())
    focus.sort(key=lambda f: f[:3])
    logger.info(
        "Diagnostic for user %s selected %d topics across %s (%d focus units, %d answers)",
        user.id, selected_count, sorted(summary), len(focus), len(results),
    )
    return JsonResponse({
        "selected_count": selected_count,
        "by_course": summary,
        "focus_units": [f[3] for f in focus],
    })
