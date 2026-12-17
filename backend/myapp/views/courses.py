import json
import logging

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt

from ..models import Course, Topic, UserTopicSelection
from ..diagnostic_config import topic_order_key, unit_for_topic
from .common import _require_auth
from .deck import _mark_deck_stale, _client_today
from .assignments import _assigned_topic_ids
from .problems import _make_problem_for_topic

logger = logging.getLogger(__name__)


def _course_selection(course, selected_ids):
    # Read topic ids from the prefetched objects (see view_courses) rather than a
    # fresh .values_list() query: .values_list() ignores the prefetch cache and
    # issues one query per course (an N+1 against the DB), whereas .all() returns
    # the already-in-memory topics, keeping the whole view at 2 queries total.
    #
    # Collapsed to a single tri-state string instead of two booleans:
    #   "all"     – every topic selected
    #   "partial" – some but not all selected
    #   "none"    – nothing selected (or the course has no topics)
    topic_ids = [topic.id for topic in course.topics.all()]
    selected_count = sum(1 for tid in topic_ids if tid in selected_ids)
    if topic_ids and selected_count == len(topic_ids):
        return "all"
    if selected_count > 0:
        return "partial"
    return "none"


def view_courses(request):
    auth = _require_auth(request)
    if auth:
        return auth
    selected_ids = set(
        UserTopicSelection.objects.filter(user=request.user).values_list("topic_id", flat=True)
    )
    courses = []
    for course in Course.objects.order_by("id").prefetch_related("topics"):
        courses.append({
            "id": course.id,
            "course_name": course.course_name,
            "grade_level": course.grade_level,
            "is_exam_prep": course.is_exam_prep,
            "topic_selection_status": _course_selection(course, selected_ids),
        })
    return JsonResponse({"courses": courses})


def view_topics(request):
    auth = _require_auth(request)
    if auth:
        return auth
    # Every topic across every course, with this user's selection state. Backs
    # the course-search box, which matches on topic names for courses the user
    # hasn't expanded (and so hasn't lazily loaded topics for) yet.
    #
    # One row per course a topic is in: a topic shared by Algebra I and SAT Math
    # is listed under both, each time with that course's id and unit, so the
    # frontend can group rows by course_id. Its id and selection state are the
    # same in every row (selection is per topic, not per course).
    selected_ids = set(
        UserTopicSelection.objects.filter(user=request.user).values_list("topic_id", flat=True)
    )
    assigned_ids = _assigned_topic_ids(request.user)
    topics = []
    for course in Course.objects.order_by("id").prefetch_related("topics"):
        # Within a course, list topics in its unit order rather than insertion
        # (id) order.
        ordered = sorted(
            course.topics.all(),
            key=lambda t: topic_order_key(course.course_name, t.topic_name),
        )
        for topic in ordered:
            unit = unit_for_topic(course.course_name, topic.topic_name)
            topics.append({
                "id": topic.id,
                "topic_name": topic.topic_name,
                "course_id": course.id,
                "selection_status": "selected" if topic.id in selected_ids else "unselected",
                # Assigned by a teacher: stays selected, and the student can't deselect it.
                "assigned": topic.id in assigned_ids,
                "unit_key": unit["key"] if unit else None,
                "unit_name": unit["name"] if unit else None,
            })
    return JsonResponse({"topics": topics})


def view_course_topics(request, courseID):
    auth = _require_auth(request)
    if auth:
        return auth
    # Returns topics for specific course, with this user's selection state.
    selected_ids = set(
        UserTopicSelection.objects.filter(user=request.user).values_list("topic_id", flat=True)
    )
    assigned_ids = _assigned_topic_ids(request.user)
    course = Course.objects.get(id=courseID)
    # List topics in curriculum unit order (unit 1's topics first, …), not the
    # order they happened to be inserted.
    course_topics = sorted(
        course.topics.all(),
        key=lambda t: topic_order_key(course.course_name, t.topic_name),
    )
    topics = []
    for topic in course_topics:
        unit = unit_for_topic(course.course_name, topic.topic_name)
        topics.append({
            "id": topic.id,
            "topic_name": topic.topic_name,
            "course_id": course.id,
            "generator_name": topic.generator_name,
            "selection_status": "selected" if topic.id in selected_ids else "unselected",
            # Assigned by a teacher: stays selected, and the student can't deselect it.
            "assigned": topic.id in assigned_ids,
            "unit_key": unit["key"] if unit else None,
            "unit_name": unit["name"] if unit else None,
        })
    return JsonResponse({"topics": topics})


@require_http_methods(["GET"])
def topic_example(request, topicID):
    """A sample problem for one topic, with its answer and worked steps.

    Backs the topic pickers (the student's courses page and the teacher's
    assignment builder), so a user can see what a topic's cards look like
    before choosing it. The problem is freshly generated and never stored, so
    unlike a deck card it's safe to send the solution with it.
    """
    auth = _require_auth(request)
    if auth:
        return auth
    try:
        topic = Topic.objects.get(id=topicID)
    except Topic.DoesNotExist:
        return JsonResponse({"error": "Topic not found"}, status=404)
    made = _make_problem_for_topic(topic)
    if made is None:
        return JsonResponse({"error": "No example available for this topic"}, status=404)
    example = {
        "problem": made["problem"],
        "solution": made["solution"].replace("$", "").strip(),
        "steps": made["steps"],
    }
    if made.get("choices"):
        example["choices"] = made["choices"]
    return JsonResponse(example)


@csrf_exempt
@require_http_methods(["PATCH"])
def toggle_topic(request, topicID):
    auth = _require_auth(request)
    if auth:
        return auth
    try:
        topic = Topic.objects.get(id=topicID)
    except Topic.DoesNotExist:
        return JsonResponse({"error": "Topic not found"}, status=404)
    body = json.loads(request.body)
    is_selected = body["is_selected"]
    if not is_selected and topic.id in _assigned_topic_ids(request.user):
        return JsonResponse(
            {"error": "This topic was assigned by your teacher and can't be deselected."},
            status=403,
        )
    if is_selected:
        UserTopicSelection.objects.get_or_create(user=request.user, topic=topic)
    else:
        UserTopicSelection.objects.filter(user=request.user, topic=topic).delete()
    logger.info(
        "User %s %s topic %s", request.user.id,
        "selected" if is_selected else "deselected", topic.id,
    )
    # Flag today's deck for lazy tail regeneration on the next practice-page
    # load rather than rebuilding it here (see helper docstring). Keeps the
    # toggle a fast, tiny write.
    _mark_deck_stale(request.user, _client_today(request))
    return JsonResponse({"id": topic.id, "is_selected": is_selected})


@csrf_exempt
@require_http_methods(["PATCH"])
def set_course_topics_selected(request, courseID):
    auth = _require_auth(request)
    if auth:
        return auth
    try:
        course = Course.objects.get(id=courseID)
    except Course.DoesNotExist:
        return JsonResponse({"error": "Course not found"}, status=404)
    body = json.loads(request.body)
    new_value = body["is_selected"]
    topics = course.topics.all()
    if new_value:
        UserTopicSelection.objects.bulk_create(
            [UserTopicSelection(user=request.user, topic=t) for t in topics],
            ignore_conflicts=True,
        )
    else:
        # Topics a teacher assigned stay selected; only the rest are cleared.
        UserTopicSelection.objects.filter(user=request.user, topic__in=topics).exclude(
            topic_id__in=_assigned_topic_ids(request.user)
        ).delete()
    logger.info(
        "User %s %s all %d topics in course %s", request.user.id,
        "selected" if new_value else "deselected", len(topics), courseID,
    )
    # Flag today's deck for lazy tail regeneration on the next practice-page
    # load rather than rebuilding it here (see helper docstring). Keeps the
    # toggle a fast, tiny write.
    _mark_deck_stale(request.user, _client_today(request))
    return JsonResponse({"course_id": courseID, "is_selected": new_value})
