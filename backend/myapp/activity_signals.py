"""Unusual-activity signals: correct answers that came after opening a side panel.

The student's card reports raw page-focus measurements with each deck advance
(frontend `cardFocus.js`): time the page was hidden, time it was visible but
unfocused, and settled changes of the page's size. All interpretation happens
here, server-side, so the rules never ship to the browser.

What the measurements can and can't show (from hands-on tests on desktop
Chrome, 2026-12):

- Google Lens, started from the right-click menu or the address bar, takes
  focus from the page while leaving it visible, then about 2s later narrows
  the page by roughly half inside an unchanged browser window. Chrome's other
  side panels look the same, only smaller; several are AI tools (Gemini, AI
  Mode), so they are fair to treat alike. That is a "panel open".
- Switching tabs or apps hides the page (`hidden_ms`). Time away is recorded
  but never makes a card unusual on its own: students leave the page for
  plenty of innocent reasons, so only a panel opening counts.
- Zooming changes the zoom level, and snapping or resizing the window changes
  the window itself, so neither counts as a panel open.
- A second device (a phone camera pointed at the screen) leaves no trace.

So an "unusual" card is only ever a prompt for a teacher to check in, never a
finding: nothing here says the student cheated. The student is never told.
"""
import logging

from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q

from .models import ActivityFlag, AnswerRecord, Settings

logger = logging.getLogger(__name__)

# A settled resize counts as a side panel opening when the page narrowed by at
# least this fraction of its width ...
PANEL_MIN_SHRINK = 0.15
# ... starting within this long after the page lost focus (Lens: ~2s) ...
PANEL_MAX_DELAY_MS = 4000
# ... while the browser window and zoom level stayed the same.

# A deck's day is flagged once at least this many correct answers were
# unusual, making up at least this share of the day's graded cards.
FLAG_MIN_CARDS = 3
FLAG_MIN_SHARE = 0.3

_CORRECT = ("correct_first", "correct_second")
# Bounds on client-reported values: a card's time is capped at 10 minutes
# server-side anyway, and the client sends at most 10 resizes.
_MAX_MS = 10 * 60 * 1000
_MAX_BLURS = 1000
_MAX_RESIZES = 10
_NO_FOCUS = {"hidden_ms": 0, "blur_ms": 0, "blurs": 0, "resizes": []}


def _number(value):
    """A real number from the client, or None (bools and non-numbers rejected)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value != value:  # NaN
        return None
    return value


def _clamped_int(value, high):
    n = _number(value)
    return 0 if n is None else int(max(0, min(high, n)))


def parse_focus(raw):
    """The advance body's `focus` measurements, validated and clamped.

    Tolerant like the rest of the advance body: anything missing or malformed
    reads as "nothing happened", so older clients and garbage never fail an
    advance or raise a signal.
    """
    if not isinstance(raw, dict):
        return dict(_NO_FOCUS, resizes=[])
    resizes = []
    raw_resizes = raw.get("resizes")
    for r in raw_resizes[:_MAX_RESIZES] if isinstance(raw_resizes, list) else []:
        if not isinstance(r, dict):
            continue
        dw, dh = _number(r.get("dw")), _number(r.get("dh"))
        if dw is None or dh is None:
            continue
        after = _number(r.get("after_blur_ms"))
        resizes.append({
            "after_blur_ms": None if after is None else max(0, after),
            "dw": max(-1.0, min(10.0, float(dw))),
            "dh": max(-1.0, min(10.0, float(dh))),
            # Anything but an explicit False counts as changed, so a malformed
            # entry can't pass as a panel.
            "outer": r.get("outer") is not False,
            "zoom": r.get("zoom") is not False,
        })
    return {
        "hidden_ms": _clamped_int(raw.get("hidden_ms"), _MAX_MS),
        "blur_ms": _clamped_int(raw.get("blur_ms"), _MAX_MS),
        "blurs": _clamped_int(raw.get("blurs"), _MAX_BLURS),
        "resizes": resizes,
    }


def count_panel_opens(focus):
    """How many of the card's resizes look like a browser side panel opening."""
    return sum(
        1 for r in focus["resizes"]
        if not r["outer"] and not r["zoom"]
        and r["after_blur_ms"] is not None and r["after_blur_ms"] <= PANEL_MAX_DELAY_MS
        and r["dw"] <= -PANEL_MIN_SHRINK
    )


def is_unusual_card(focus, outcome, panel_opens=None):
    """True for a correct answer that came after a browser side panel opened.

    Time away from the page (hidden or unfocused) doesn't count on its own.
    Wrong answers are never unusual: whatever the student did didn't help.
    """
    if outcome not in _CORRECT:
        return False
    if panel_opens is None:
        panel_opens = count_panel_opens(focus)
    return panel_opens >= 1


def card_signals(raw_focus, outcome):
    """The `AnswerRecord` fields for one advance's `focus` measurements."""
    focus = parse_focus(raw_focus)
    panels = count_panel_opens(focus)
    return {
        "hidden_ms": focus["hidden_ms"],
        "blur_ms": focus["blur_ms"],
        "panel_opens": min(panels, 32767),
        "unusual": is_unusual_card(focus, outcome, panels),
    }


def maybe_flag(user, date, assignment_id):
    """Raise or refresh the `ActivityFlag` for this user's deck on `date`.

    Counts the day's graded cards in the deck (`assignment_id`, None for the
    review deck) and how many were unusual. Once both thresholds are met, the
    day's flag is created, bumping `Settings.flag_count` exactly once, or, if
    it already exists, updated with the latest counts. Returns the flag, or
    None while the day stays below the thresholds.
    """
    counts = AnswerRecord.objects.filter(
        user=user, date=date, assignment_id=assignment_id,
    ).aggregate(graded=Count("id"), unusual=Count("id", filter=Q(unusual=True)))
    graded, unusual = counts["graded"], counts["unusual"]
    if unusual < FLAG_MIN_CARDS or unusual < FLAG_MIN_SHARE * graded:
        return None
    lookup = {"user": user, "date": date, "assignment_id": assignment_id}
    try:
        with transaction.atomic():
            flag, created = ActivityFlag.objects.get_or_create(
                **lookup, defaults={"unusual_cards": unusual, "graded_cards": graded},
            )
            if created:
                Settings.load(user)
                Settings.objects.filter(user=user).update(flag_count=F("flag_count") + 1)
                logger.info("Activity flag raised for user %s on %s", user.id, date)
    except IntegrityError:
        # A concurrent advance created it first and bumped the count.
        flag, created = ActivityFlag.objects.get(**lookup), False
    if not created and (flag.unusual_cards, flag.graded_cards) != (unusual, graded):
        flag.unusual_cards, flag.graded_cards = unusual, graded
        flag.save(update_fields=["unusual_cards", "graded_cards"])
    return flag
