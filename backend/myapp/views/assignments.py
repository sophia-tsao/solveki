import datetime
import json
import logging

from django.db import transaction
from django.db.models import Count
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt

from .. import privacy
from ..models import (
    AnswerRecord, Assignment, AssignmentTopic, AssignmentClass, Classroom, ClassEnrollment,
    DailyDeck, DailyTopicGrade, StudentAssignment, Topic, UserTopicSelection, TopicReview,
)
from .common import _require_auth, _require_teacher
from .deck import _client_today, _get_or_create_today_deck, _interval_band, _scope_for
from .insights import BANDS, activity_by_student, empty_bands, is_overdue, struggled_topics
from .. import practice

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Assignment model, simplified
# ---------------------------------------------------------------------------
#
# An assignment is a single idea: the teacher picks topics to add to students'
# spaced-repetition decks, and the fewest cards the student must answer on them.
# The teacher-picked topics (stored as `AssignmentTopic` rows) are added to each
# assigned student's own selections as soon as the assignment reaches them —
# when the teacher assigns it to their class, or when they join a class that
# already has it — so the work flows through the student's normal daily
# practice, with SM-2 always scheduling it, and those same topics drive the
# familiarity report. Each day's deck carries a share of the remaining cards
# until the due date, reviews of the teacher's earlier topics included (they
# count toward the card count). Completion is adaptive: a student who's solid
# on the topics after the card count is done; one who isn't gets more cards on
# them, up to `practice.MAX_CARDS_MULTIPLIER` times as many (see
# `deck._count_assignment_card` and `deck._count_review_card`).


def _ensure_selected(student_ids, topics):
    """Add `topics` to each student's own selections (idempotent).

    Returns the ids of students who gained at least one new selection.
    """
    if not topics or not student_ids:
        return set()
    existing = set(
        UserTopicSelection.objects.filter(
            user_id__in=student_ids, topic__in=topics
        ).values_list("user_id", "topic_id")
    )
    to_create = [
        UserTopicSelection(user_id=sid, topic=t)
        for sid in student_ids for t in topics if (sid, t.id) not in existing
    ]
    if to_create:
        UserTopicSelection.objects.bulk_create(to_create, ignore_conflicts=True)
    return {row.user_id for row in to_create}


def _assigned_topic_ids(student):
    """Ids of topics a teacher assigned to `student`, which they can't deselect.

    A topic counts as assigned while it's in an assignment given to a class the
    student is enrolled in (the same reach as `my_assignments`).
    """
    class_ids = ClassEnrollment.objects.filter(student=student).values_list("classroom_id", flat=True)
    return set(
        AssignmentTopic.objects.filter(
            assignment__class_links__classroom_id__in=class_ids
        ).values_list("topic_id", flat=True)
    )


def _start_assignment_for(assignment, classroom_id, student_ids):
    """Put `assignment` into each student's practice (idempotent).

    Adds its topics to the students' selections and marks it in progress, so
    every card they answer on its topics from now on counts toward it and their
    daily decks carry its cards. Progress on an already-started or completed
    assignment is left alone. Each student's deck for today is flagged stale so
    its unanswered tail is rebuilt with the assignment's cards on the next
    practice-page load.
    """
    student_ids = list(set(student_ids))
    if not student_ids:
        return
    _ensure_selected(student_ids, _assignment_topics(assignment))

    rows = StudentAssignment.objects.filter(assignment=assignment, student_id__in=student_ids)
    have = set(rows.values_list("student_id", flat=True))
    now = timezone.now()
    rows.filter(status=StudentAssignment.NOT_STARTED, started_at__isnull=True).update(started_at=now)
    rows.filter(status=StudentAssignment.NOT_STARTED).update(status=StudentAssignment.IN_PROGRESS)
    StudentAssignment.objects.bulk_create(
        [
            StudentAssignment(
                assignment=assignment, classroom_id=classroom_id, student_id=sid,
                status=StudentAssignment.IN_PROGRESS, started_at=now,
            )
            for sid in student_ids if sid not in have
        ],
        ignore_conflicts=True,
    )
    DailyDeck.objects.filter(user_id__in=student_ids).update(needs_regen=True)


def _start_assignment_for_class_students(assignment):
    """Start `assignment` for every student enrolled in a class it's assigned to.

    A student in several of those classes is tied to the earliest-due one,
    matching `_assignment_link_for_student`.
    """
    seen = set()
    for link in assignment.class_links.order_by("due_at", "id"):
        ids = [
            sid for sid in ClassEnrollment.objects.filter(
                classroom_id=link.classroom_id
            ).values_list("student_id", flat=True)
            if sid not in seen
        ]
        seen.update(ids)
        _start_assignment_for(assignment, link.classroom_id, ids)


_STATUS_LABEL = {
    StudentAssignment.NOT_STARTED: "not_started",
    StudentAssignment.IN_PROGRESS: "in_progress",
    StudentAssignment.COMPLETED: "done",
}


_NO_PROGRESS = {
    "status": "not_started", "cards_answered": 0, "cards_needed": 0, "completion_pct": 0,
    "max_reached": False, "late": False,
}


def _progress_row(row):
    """A `StudentAssignment`'s progress as shown to teachers and the student.

    `cards_needed` is 0 until the student's first card on it (teachers see it
    filled in with the deck size; see `_teacher_progress`).
    """
    return {
        "status": _STATUS_LABEL.get(row.status, "not_started"),
        "cards_answered": row.cards_answered,
        "cards_needed": row.cards_needed,
        "completion_pct": row.completion_pct,
        "max_reached": row.max_reached,
        "late": row.late,
    }


def _teacher_progress(progress, deck_size):
    """A progress dict as teachers see it.

    An assignment starts "in progress" the moment it reaches a student, so for
    teachers a student with no cards answered on it yet reads as not started.
    `cards_needed` is filled in with the deck size until it's first set.
    """
    out = dict(progress)
    if out["status"] != "done" and not out["cards_answered"]:
        out["status"] = "not_started"
    out["cards_needed"] = out.get("cards_needed") or deck_size
    return out


def _progress_by_assignment(student, assignment_ids=None):
    """Map assignment id -> progress dict (see `_progress_row`) for `student`.

    Status is "not_started" / "in_progress" / "done"; assignments that haven't
    reached the student are simply absent (callers default them to
    `_NO_PROGRESS`).
    """
    rows = StudentAssignment.objects.filter(student=student)
    if assignment_ids is not None:
        rows = rows.filter(assignment_id__in=assignment_ids)
    return {row.assignment_id: _progress_row(row) for row in rows}


def _assignment_topics(assignment):
    """The assignment's teacher-picked topics that have a usable generator."""
    topic_ids = list(assignment.assignment_topics.values_list("topic_id", flat=True))
    return list(Topic.objects.filter(id__in=topic_ids, generator_name__isnull=False))


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------

def _serialize_assignment(assignment, include_topics=True):
    data = {
        "id": assignment.id,
        "title": assignment.title,
        "description": assignment.description,
        "deck_size": assignment.deck_size,
        "max_cards": practice.max_cards(assignment.deck_size),
        "allow_late": assignment.allow_late,
        "created_at": assignment.created_at.isoformat(),
    }
    if include_topics:
        data["topics"] = [
            {
                "topic_id": at.topic_id,
                "topic_name": at.topic.topic_name,
                "course_id": home.id if (home := at.topic.home_course) else None,
            }
            for at in assignment.assignment_topics.select_related("topic")
            .prefetch_related("topic__courses").order_by("id")
        ]
        data["classes"] = [
            {
                "class_id": link.classroom_id,
                "class_name": link.classroom.name,
                "due_at": link.due_at.isoformat() if link.due_at else None,
                "available_at": link.available_at.isoformat() if link.available_at else None,
            }
            for link in assignment.class_links.select_related("classroom")
        ]
    return data


# ---------------------------------------------------------------------------
# Teacher: assignment authoring
# ---------------------------------------------------------------------------

def _apply_assignment_body(assignment, body):
    """Set assignment fields from a create/update body. Returns None or an error response.

    Delivery is fixed: every assignment is a spaced-repetition deck scoped to all
    of each student's selected topics, with SM-2 on. Only the title,
    description, deck size (the teacher's minimum card count) and whether late
    work counts are teacher-editable.
    """
    if "title" in body:
        title = (body.get("title") or "").strip()
        if not title:
            return JsonResponse({"error": "title is required"}, status=400)
        assignment.title = title
    if "description" in body:
        assignment.description = body.get("description") or ""
    if "deck_size" in body:
        try:
            assignment.deck_size = max(1, int(body["deck_size"]))
        except (ValueError, TypeError):
            return JsonResponse({"error": "deck_size must be an integer"}, status=400)
    if "allow_late" in body:
        if not isinstance(body["allow_late"], bool):
            return JsonResponse({"error": "allow_late must be true or false"}, status=400)
        assignment.allow_late = body["allow_late"]
    return None


def _set_assignment_topics(assignment, topics_spec):
    """Replace an assignment's topic list from [{topic_id}, ...].

    These are the topics added to each assigned student's deck. Per-topic counts
    no longer apply (deck size governs the total), so only the topic id matters.
    """
    assignment.assignment_topics.all().delete()
    seen = set()
    rows = []
    for spec in topics_spec or []:
        topic_id = spec.get("topic_id")
        if topic_id is None or topic_id in seen:
            continue
        if not Topic.objects.filter(id=topic_id).exists():
            continue
        seen.add(topic_id)
        rows.append(AssignmentTopic(assignment=assignment, topic_id=topic_id))
    AssignmentTopic.objects.bulk_create(rows)


def _get_owned_assignment(request, assignment_id):
    assignment = Assignment.objects.filter(id=assignment_id).first()
    if assignment is None:
        return None, JsonResponse({"error": "Assignment not found"}, status=404)
    if assignment.teacher_id != request.user.id:
        return None, JsonResponse({"error": "Not your assignment"}, status=403)
    return assignment, None


@csrf_exempt
@require_http_methods(["GET", "POST"])
def assignments(request):
    """List the teacher's assignments, or create one."""
    guard = _require_teacher(request)
    if guard:
        return guard
    if request.method == "POST":
        try:
            body = json.loads(request.body)
        except (ValueError, TypeError):
            return JsonResponse({"error": "Invalid request body"}, status=400)
        with transaction.atomic():
            assignment = Assignment(teacher=request.user)
            err = _apply_assignment_body(assignment, body)
            if err:
                return err
            if not assignment.title:
                return JsonResponse({"error": "title is required"}, status=400)
            assignment.save()
            _set_assignment_topics(assignment, body.get("topics"))
        logger.info("Teacher %s created assignment %s", request.user.id, assignment.id)
        return JsonResponse(_serialize_assignment(assignment), status=201)

    # Each row carries what the list shows without opening it: the classes it's
    # assigned to with due dates, the next due date, its topic count, and how
    # many students sit in each status. `?class=` narrows to one class.
    qs = Assignment.objects.filter(teacher=request.user).order_by("-created_at")
    class_id = None
    if request.GET.get("class"):
        try:
            class_id = int(request.GET["class"])
        except (TypeError, ValueError):
            return JsonResponse({"error": "class must be an id"}, status=400)
        qs = qs.filter(class_links__classroom_id=class_id).distinct()
    rows = list(qs)
    summaries = assignment_summaries(rows, timezone.now(), class_id=class_id)
    return JsonResponse({"assignments": [
        {**_serialize_assignment(a, include_topics=False), **summaries[a.id]} for a in rows
    ]})


@csrf_exempt
@require_http_methods(["POST"])
def duplicate_assignment(request, assignment_id):
    """Copy an assignment (its settings and topics, not its classes) as "<title> (copy)"."""
    guard = _require_teacher(request)
    if guard:
        return guard
    source, err = _get_owned_assignment(request, assignment_id)
    if err:
        return err
    with transaction.atomic():
        copy = Assignment.objects.create(
            teacher=request.user,
            title=f"{source.title} (copy)",
            description=source.description,
            deck_size=source.deck_size,
            allow_late=source.allow_late,
        )
        AssignmentTopic.objects.bulk_create([
            AssignmentTopic(assignment=copy, topic_id=tid)
            for tid in source.assignment_topics.order_by("id").values_list("topic_id", flat=True)
        ])
    logger.info("Teacher %s duplicated assignment %s as %s", request.user.id, assignment_id, copy.id)
    return JsonResponse(_serialize_assignment(copy), status=201)


@csrf_exempt
@require_http_methods(["GET", "PATCH", "DELETE"])
def assignment_detail(request, assignment_id):
    guard = _require_teacher(request)
    if guard:
        return guard
    assignment, err = _get_owned_assignment(request, assignment_id)
    if err:
        return err
    if request.method == "DELETE":
        assignment.delete()
        logger.info("Teacher %s deleted assignment %s", request.user.id, assignment_id)
        return JsonResponse({"ok": True})
    if request.method == "PATCH":
        try:
            body = json.loads(request.body)
        except (ValueError, TypeError):
            return JsonResponse({"error": "Invalid request body"}, status=400)
        with transaction.atomic():
            err = _apply_assignment_body(assignment, body)
            if err:
                return err
            assignment.save()
            if "topics" in body:
                _set_assignment_topics(assignment, body.get("topics"))
                # Topics the teacher just added reach already-assigned students.
                _start_assignment_for_class_students(assignment)
    return JsonResponse(_serialize_assignment(assignment))


@csrf_exempt
@require_http_methods(["POST"])
def assign_to_classes(request, assignment_id):
    """Assign (or re-assign) an assignment to a set of classes with due dates.

    Body: {"classes": [{"class_id": 1, "due_at": "...", "available_at": "..."}, ...]}.
    Replaces the assignment's class links with the given set, so the same call
    both assigns to new classes and edits/removes existing ones. Only classes the
    teacher owns are accepted.
    """
    guard = _require_teacher(request)
    if guard:
        return guard
    assignment, err = _get_owned_assignment(request, assignment_id)
    if err:
        return err
    try:
        body = json.loads(request.body)
    except (ValueError, TypeError):
        return JsonResponse({"error": "Invalid request body"}, status=400)
    specs = body.get("classes") or []
    owned = set(
        Classroom.objects.filter(teacher=request.user).values_list("id", flat=True)
    )
    with transaction.atomic():
        assignment.class_links.all().delete()
        links = []
        for spec in specs:
            cid = spec.get("class_id")
            if cid not in owned:
                continue
            links.append(AssignmentClass(
                assignment=assignment, classroom_id=cid,
                due_at=parse_datetime(spec["due_at"]) if spec.get("due_at") else None,
                available_at=parse_datetime(spec["available_at"]) if spec.get("available_at") else None,
            ))
        AssignmentClass.objects.bulk_create(links)
        _start_assignment_for_class_students(assignment)
    logger.info("Teacher %s assigned assignment %s to %d classes", request.user.id, assignment_id, len(links))
    return JsonResponse(_serialize_assignment(assignment))


# ---------------------------------------------------------------------------
# Teacher: analytics
# ---------------------------------------------------------------------------

def _band_timelines(starts, topic_ids, current, end):
    """Each student's familiarity band on the topics, day by day, as segments.

    `starts` maps student id -> the first day to report (when the assignment
    reached them); `current` maps (student, topic) -> today's SM-2 interval.
    A student's band each day is that of their *average* interval across the
    topics (0 for a topic not yet practiced), rebuilt from `DailyTopicGrade`
    snapshots like `teacher._topic_band_history`: the interval at the end of
    day `d` is the snapshot of the first graded day after `d`, or the current
    interval when there is none.

    Returns student id -> [{"band", "start", "end"}], oldest first, with
    consecutive days in the same band merged and `end` inclusive.
    """
    if not starts or not topic_ids:
        return {sid: [] for sid in starts}
    grades = {}  # (student, topic) -> [(date, interval before that day's grade)], oldest first
    for uid, tid, day, interval in (
        DailyTopicGrade.objects.filter(user_id__in=list(starts), topic_id__in=topic_ids)
        .order_by("date")
        .values_list("user_id", "topic_id", "date", "snapshot_interval")
    ):
        grades.setdefault((uid, tid), []).append((day, interval))

    out = {}
    for sid, start in starts.items():
        start = min(start, end)
        # Per topic: its interval before the first graded day, then the
        # interval it ends each graded day on.
        values, changes = {}, {}  # topic -> interval; date -> [(topic, interval)]
        for tid in topic_ids:
            gs = grades.get((sid, tid), [])
            now = current.get((sid, tid), 0)
            values[tid] = gs[0][1] if gs else now
            for i, (day, _) in enumerate(gs):
                after = gs[i + 1][1] if i + 1 < len(gs) else now
                changes.setdefault(day, []).append((tid, after))
        for day in sorted(d for d in changes if d < start):
            values.update(changes[day])

        segments = []
        day = start
        while day <= end:
            values.update(changes.get(day, ()))
            band = _interval_band(sum(values.values()) / len(topic_ids))
            if segments and segments[-1]["band"] == band:
                segments[-1]["end"] = day.isoformat()
            else:
                segments.append({"band": band, "start": day.isoformat(), "end": day.isoformat()})
            day += datetime.timedelta(days=1)
        out[sid] = segments
    return out


def _due_maps(assignment_ids):
    """Per assignment: each assigned student's id -> (class_id, due_at), earliest due wins.

    A student reaches an assignment through a class they're enrolled in that the
    assignment was assigned to; if several match, the earliest-due link wins (the
    same rule as `_assignment_link_for_student`), giving one due date per student.
    Two queries for any number of assignments.
    """
    out = {aid: {} for aid in assignment_ids}
    links = list(
        AssignmentClass.objects.filter(assignment_id__in=assignment_ids)
        .order_by("due_at", "id")
        .values_list("assignment_id", "classroom_id", "due_at")
    )
    roster = {}  # class id -> [student ids]
    for cid, sid in ClassEnrollment.objects.filter(
        classroom_id__in={cid for _, cid, _ in links}
    ).values_list("classroom_id", "student_id"):
        roster.setdefault(cid, []).append(sid)
    for aid, cid, due_at in links:
        for sid in roster.get(cid, []):
            # First link wins because links are already ordered earliest-due.
            out[aid].setdefault(sid, (cid, due_at))
    return out


def _student_due_map(assignment):
    """`_due_maps` for one assignment."""
    return _due_maps([assignment.id])[assignment.id]


STATUS_COUNT_KEYS = ("assigned", "done", "in_progress", "not_started", "overdue", "needs_help")


def _status_counts(due_map, rows_by_student, deck_size, now):
    """Tally students by teacher-facing status for one assignment.

    `rows_by_student` maps student id -> progress dict (`_progress_row`).
    Overdue students are also counted under their status; needs help counts
    students who finished only at the card cap.
    """
    counts = {k: 0 for k in STATUS_COUNT_KEYS}
    for sid, (_, due_at) in due_map.items():
        row = _teacher_progress(rows_by_student.get(sid, _NO_PROGRESS), deck_size)
        counts["assigned"] += 1
        counts[row["status"]] += 1
        if is_overdue(due_at, row["status"], now):
            counts["overdue"] += 1
        if row["max_reached"]:
            counts["needs_help"] += 1
    return counts


def overdue_by_student(assignments, now, class_id=None):
    """Map student id -> the assignments they're overdue on, earliest due first.

    Each entry is {"assignment_id", "title", "due_at"}. With `class_id`, only
    students reaching an assignment through that class count. A fixed handful
    of queries for any number of assignments.
    """
    by_id = {a.id: a for a in assignments}
    due_maps = _due_maps(list(by_id))
    rows = {
        (row.assignment_id, row.student_id): _progress_row(row)
        for row in StudentAssignment.objects.filter(assignment_id__in=list(by_id))
    }
    out = {}
    for aid, due_map in due_maps.items():
        for sid, (cid, due_at) in due_map.items():
            if class_id is not None and cid != class_id:
                continue
            row = _teacher_progress(rows.get((aid, sid), _NO_PROGRESS), by_id[aid].deck_size)
            if is_overdue(due_at, row["status"], now):
                out.setdefault(sid, []).append({
                    "assignment_id": aid, "title": by_id[aid].title, "due_at": due_at.isoformat(),
                })
    for items in out.values():
        items.sort(key=lambda i: i["due_at"])
    return out


def assignment_summaries(assignments, now, class_id=None):
    """List-view facts per assignment: its classes, next due date, topic count, status counts.

    Maps assignment id -> {"classes", "next_due_at", "topic_count", "counts"}.
    With `class_id`, the classes and counts cover only that class. A fixed
    handful of queries for the whole list.
    """
    ids = [a.id for a in assignments]
    due_maps = _due_maps(ids)
    if class_id is not None:
        due_maps = {aid: {s: v for s, v in m.items() if v[0] == class_id} for aid, m in due_maps.items()}
    classes = {aid: [] for aid in ids}
    for link in (
        AssignmentClass.objects.filter(assignment_id__in=ids)
        .select_related("classroom").order_by("due_at", "id")
    ):
        classes[link.assignment_id].append({
            "class_id": link.classroom_id,
            "class_name": link.classroom.name,
            "due_at": link.due_at.isoformat() if link.due_at else None,
            "available_at": link.available_at.isoformat() if link.available_at else None,
        })
    topic_counts = dict(
        AssignmentTopic.objects.filter(assignment_id__in=ids)
        .values("assignment_id").annotate(n=Count("id")).values_list("assignment_id", "n")
    )
    rows = {aid: {} for aid in ids}
    for row in StudentAssignment.objects.filter(assignment_id__in=ids):
        rows[row.assignment_id][row.student_id] = _progress_row(row)
    out = {}
    for a in assignments:
        links = classes[a.id]
        if class_id is not None:
            links = [c for c in links if c["class_id"] == class_id]
        dues = sorted(c["due_at"] for c in links if c["due_at"])
        out[a.id] = {
            "classes": links,
            "next_due_at": dues[0] if dues else None,
            "topic_count": topic_counts.get(a.id, 0),
            "counts": _status_counts(due_maps[a.id], rows[a.id], a.deck_size, now),
        }
    return out


def _assignment_work(student_ids, topic_ids, started_at):
    """Each student's answers on the assignment's topics since it reached them.

    Maps student id -> {"accuracy": first-try share (0-100, None before any
    answer), "topics_solid": how many of the topics they're solid on by the
    assignment's completion rule (`practice.is_solid`)}. One query.
    """
    outcomes = {sid: {tid: [] for tid in topic_ids} for sid in student_ids}
    if student_ids and topic_ids:
        for uid, tid, outcome, at in (
            AnswerRecord.objects.filter(user_id__in=student_ids, topic_id__in=topic_ids)
            .order_by("created_at", "id")
            .values_list("user_id", "topic_id", "outcome", "created_at")
        ):
            since = started_at.get(uid)
            if since is None or at >= since:
                outcomes[uid][tid].append(outcome)
    out = {}
    for sid, by_topic in outcomes.items():
        answers = [o for os_ in by_topic.values() for o in os_]
        first = sum(1 for o in answers if o == "correct_first")
        out[sid] = {
            "accuracy": round(first / len(answers) * 100) if answers else None,
            "topics_solid": sum(1 for os_ in by_topic.values() if practice.is_solid(os_)),
        }
    return out


@csrf_exempt
@require_http_methods(["GET"])
def assignment_results(request, assignment_id):
    """Familiarity report for one assignment, optionally filtered to a class.

    Reports, per student: their completion percentage and status (the adaptive
    completion rule), whether they finished only by reaching the most cards the
    assignment can ask for (`max_reached`, shown as "needs help") or after the
    due date (`late`), their proficiency-band mix on the assignment's topics
    (from their SM-2 state), and whether they're overdue (past due date without
    finishing), plus a `timeline` of the bands they've sat in since it reached
    them (see `_band_timelines`). Assignments are practiced through the
    student's normal deck, so familiarity is measured by the SM-2 schedule the
    practice builds — not a one-off quiz score.

    Also reports the band mix per assigned topic (across the students) and the
    topics they've struggled with most since the assignment was created, from
    their answered cards.
    """
    guard = _require_teacher(request)
    if guard:
        return guard
    assignment, err = _get_owned_assignment(request, assignment_id)
    if err:
        return err

    topics = _assignment_topics(assignment)
    topic_ids = [t.id for t in topics]

    due_map = _student_due_map(assignment)
    class_filter = request.GET.get("class")
    if class_filter:
        try:
            cid = int(class_filter)
            due_map = {sid: v for sid, v in due_map.items() if v[0] == cid}
        except (ValueError, TypeError):
            pass
    student_ids = list(due_map.keys())

    # Bulk-fetch the SM-2 state for every (student, topic), and each student's
    # card-count progress on this assignment.
    intervals = {}  # (student_id, topic_id) -> interval
    for uid, tid, interval in TopicReview.objects.filter(
        user_id__in=student_ids, topic_id__in=topic_ids
    ).values_list("user_id", "topic_id", "interval"):
        intervals[(uid, tid)] = interval
    progress = {}  # student_id -> progress dict (see `_progress_row`)
    created = timezone.localdate(assignment.created_at)
    starts = {sid: created for sid in student_ids}  # student_id -> first timeline day
    started_at = {}  # student_id -> when the assignment reached them
    for row in StudentAssignment.objects.filter(assignment=assignment, student_id__in=student_ids):
        progress[row.student_id] = _progress_row(row)
        if row.started_at:
            starts[row.student_id] = timezone.localdate(row.started_at)
            started_at[row.student_id] = row.started_at
    today = _client_today(request)
    timelines = _band_timelines(starts, topic_ids, intervals, today)
    work = _assignment_work(student_ids, topic_ids, started_at)
    activity = activity_by_student(student_ids, today)

    names = privacy.reveal_names(request.user, student_ids, "assignment_results", request)

    now = timezone.now()
    students_out = []
    totals = empty_bands()
    by_topic = {tid: empty_bands() for tid in topic_ids}
    num_completed = 0
    for sid in student_ids:
        class_id, due_at = due_map[sid]
        bands = empty_bands()
        for tid in topic_ids:
            band = _interval_band(intervals.get((sid, tid), 0))
            bands[band] += 1
            by_topic[tid][band] += 1
        row = _teacher_progress(progress.get(sid, _NO_PROGRESS), assignment.deck_size)
        done = row["status"] == "done"
        if done:
            num_completed += 1
        for b in BANDS:
            totals[b] += bands[b]
        last_active = activity[sid]["last_active"]
        students_out.append({
            "student_id": sid,
            "name": names.get(sid, "(unknown)"),
            "class_id": class_id,
            "due_at": due_at.isoformat() if due_at else None,
            **row,
            "overdue": is_overdue(due_at, row["status"], now),
            "accuracy": work[sid]["accuracy"],
            "topics_solid": work[sid]["topics_solid"],
            "last_active": last_active.isoformat() if last_active else None,
            "proficiency": bands,
            "timeline": timelines[sid],
        })
    students_out.sort(key=lambda s: s["name"].lower())
    counts = _status_counts(due_map, progress, assignment.deck_size, now)

    return JsonResponse({
        "assignment": _serialize_assignment(assignment),
        "topics": [
            {"topic_id": t.id, "topic_name": t.topic_name, "proficiency": by_topic[t.id]}
            for t in topics
        ],
        "struggled": struggled_topics(
            student_ids, topic_ids=topic_ids,
            since=timezone.localdate(assignment.created_at),
        ),
        "num_students": len(student_ids),
        "num_completed": num_completed,
        "counts": counts,
        "band_totals": totals,
        # The span every student's timeline is drawn against.
        "timeline_range": {
            "start": min([*starts.values(), today]).isoformat(),
            "end": today.isoformat(),
        },
        "students": students_out,
    })


# ---------------------------------------------------------------------------
# Student: viewing and starting assignments
# ---------------------------------------------------------------------------

def _assignment_link_for_student(assignment, student):
    """The AssignmentClass through which `student` receives `assignment`, or None.

    A student reaches an assignment via a class they're enrolled in that the
    assignment was assigned to. If several match (rare), the earliest-due wins so
    there's a single deterministic instance per (assignment, student).
    """
    class_ids = ClassEnrollment.objects.filter(student=student).values_list("classroom_id", flat=True)
    return (
        AssignmentClass.objects.filter(assignment=assignment, classroom_id__in=class_ids)
        .order_by("due_at", "id")
        .first()
    )


@csrf_exempt
@require_http_methods(["GET"])
def my_assignments(request):
    """The current student's assignments: to-do and done.

    An assignment is "done" once the adaptive completion rule says so (see
    `deck._count_assignment_card`); otherwise it's outstanding, with its
    completion percentage. Progress is tracked through the student's normal
    deck, so there's no separate assignment quiz to complete. Students aren't
    told when they've been given extra cards (`max_reached` is teacher-only).
    """
    auth = _require_auth(request)
    if auth:
        return auth
    class_ids = list(
        ClassEnrollment.objects.filter(student=request.user).values_list("classroom_id", flat=True)
    )
    links = (
        AssignmentClass.objects.filter(classroom_id__in=class_ids)
        .select_related("assignment", "classroom")
        .order_by("due_at", "id")
    )
    progress = _progress_by_assignment(request.user)
    now = timezone.now()
    seen = set()
    upcoming, completed = [], []
    for link in links:
        a = link.assignment
        if a.id in seen:
            continue
        seen.add(a.id)
        progress_row = progress.get(a.id, _NO_PROGRESS)
        done = progress_row["status"] == "done"
        row = {
            "assignment_id": a.id,
            "title": a.title,
            "class_name": link.classroom.name,
            "due_at": link.due_at.isoformat() if link.due_at else None,
            "cards_answered": progress_row["cards_answered"],
            "completion_pct": progress_row["completion_pct"],
            "deck_size": a.deck_size,
            "status": progress_row["status"],
            "late": progress_row["late"],
            "overdue": bool(link.due_at and link.due_at < now and not done),
        }
        (completed if done else upcoming).append(row)
    return JsonResponse({"upcoming": upcoming, "completed": completed})


@csrf_exempt
@require_http_methods(["POST"])
def play_assignment(request, assignment_id):
    """Send the current student to practice for an assignment.

    The assignment's topics are already in the student's selection (added when
    it was assigned, or when they joined the class). Starting it again here is
    a no-op except for students assigned before topics were added on assign.
    Builds today's deck for the assignment (see `deck.DeckScope`): its share of
    today if it's open, or practice on its topics if it's done. Returns
    {"goto": "practice", "assignment_id"} for the client to open that deck; the
    actual practice happens through the deck endpoints.
    """
    auth = _require_auth(request)
    if auth:
        return auth
    assignment = Assignment.objects.filter(id=assignment_id).first()
    if assignment is None:
        return JsonResponse({"error": "Assignment not found"}, status=404)
    link = _assignment_link_for_student(assignment, request.user)
    if link is None:
        return JsonResponse({"error": "This assignment is not assigned to you"}, status=403)

    _start_assignment_for(assignment, link.classroom_id, [request.user.id])

    # Build or top up the assignment's deck for today. Starting the assignment
    # flagged an existing one stale, so it's rebuilt with today's share of the
    # assignment's cards on top of the student's daily setting.
    _get_or_create_today_deck(
        request.user, _client_today(request), _scope_for(request.user, assignment.id)
    )

    logger.info("Student %s started assignment %s", request.user.id, assignment_id)
    return JsonResponse({
        "goto": "practice", "assignment_id": assignment.id,
        "title": assignment.title, "deck_size": assignment.deck_size,
    })
