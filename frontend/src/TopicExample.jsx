import { useState, useRef, useEffect, useLayoutEffect, useId, useCallback } from 'react';
import { createPortal } from 'react-dom';
import { useQuery } from '@tanstack/react-query';
import { apiFetch } from './auth.js';
import { renderMixedLatex } from './mathRender.jsx';
import { SolutionStepsList } from './SolutionSteps.jsx';
import './SolutionSteps.css';
import './TopicExample.css';

// How long the pointer must rest on a topic before its example opens. Short
// enough to feel immediate, long enough that sweeping the mouse down a list
// doesn't fire a request for every topic it crosses.
const HOVER_OPEN_MS = 300;
// Grace period for moving the pointer from the topic into the popover (or back)
// without the popover closing in between.
const HOVER_CLOSE_MS = 150;
// Gap between the topic name and the popover, and the popover and the viewport edge.
const GAP = 6;
const MARGIN = 8;

async function fetchExample(topicId) {
  const res = await apiFetch(`/topics/${topicId}/example/`);
  if (!res.ok) throw new Error(`HTTP error! Status: ${res.status}`);
  return res.json();
}

// Fixed-position coordinates for the popover: under the trigger, left-aligned
// with it and kept inside the viewport, or above the trigger if there's more
// room there. `maxHeight` caps it to the space on that side (it scrolls past).
function placePopover(trigger, popover) {
  const t = trigger.getBoundingClientRect();
  const width = popover.offsetWidth;
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const left = Math.max(MARGIN, Math.min(t.left, vw - width - MARGIN));
  const below = vh - t.bottom - GAP - MARGIN;
  const above = t.top - GAP - MARGIN;
  const natural = popover.scrollHeight;
  if (natural <= below || below >= above) {
    return { left, top: t.bottom + GAP, maxHeight: below };
  }
  const maxHeight = above;
  return { left, top: t.top - GAP - Math.min(natural, maxHeight), maxHeight };
}

/**
 * A topic's name that previews a sample problem from it. Hovering the name
 * shows the example; clicking pins it open until the user clicks elsewhere or
 * presses Escape. Shared by the student's courses page (CourseBar) and the
 * teacher's assignment builder (AssignmentTopicPicker). The example is fetched
 * on first open and cached for the session; "Another example" draws a new one.
 *
 * The popover is portalled to <body>: both pickers collapse their topic lists
 * with `overflow: hidden`, which would otherwise clip it.
 */
export default function TopicExample({ topicId, topicName }) {
  const [open, setOpen] = useState(false);
  const [pinned, setPinned] = useState(false);
  const [pos, setPos] = useState(null);
  const triggerRef = useRef(null);
  const popoverRef = useRef(null);
  const timer = useRef(null);
  const popoverId = useId();

  const { data, error, isFetching, refetch } = useQuery({
    queryKey: ['topic-example', topicId],
    queryFn: () => fetchExample(topicId),
    enabled: open,
    staleTime: Infinity,
    retry: false,
  });

  const clearTimer = () => {
    clearTimeout(timer.current);
    timer.current = null;
  };
  useEffect(() => clearTimer, []);

  const close = useCallback(() => {
    clearTimer();
    setOpen(false);
    setPinned(false);
  }, []);

  const scheduleOpen = () => {
    clearTimer();
    if (open) return;
    timer.current = setTimeout(() => setOpen(true), HOVER_OPEN_MS);
  };
  const scheduleClose = () => {
    clearTimer();
    if (pinned) return;
    timer.current = setTimeout(() => setOpen(false), HOVER_CLOSE_MS);
  };

  const handleClick = (e) => {
    // The courses page collapses a course when anything inside its bar is
    // clicked; a click on a topic name is for the example only.
    e.stopPropagation();
    clearTimer();
    if (pinned) {
      close();
    } else {
      setOpen(true);
      setPinned(true);
    }
  };

  // Re-place the popover whenever its content changes size, and follow the
  // trigger as the page scrolls or resizes.
  useLayoutEffect(() => {
    if (!open || !popoverRef.current || !triggerRef.current) return undefined;
    const update = () => {
      if (popoverRef.current && triggerRef.current) {
        setPos(placePopover(triggerRef.current, popoverRef.current));
      }
    };
    update();
    window.addEventListener('scroll', update, true);
    window.addEventListener('resize', update);
    return () => {
      window.removeEventListener('scroll', update, true);
      window.removeEventListener('resize', update);
    };
  }, [open, data, error, isFetching]);

  // A pinned popover closes on Escape or on a click outside it and its trigger.
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape') {
        close();
        triggerRef.current?.focus();
      }
    };
    const onPointer = (e) => {
      if (popoverRef.current?.contains(e.target) || triggerRef.current?.contains(e.target)) return;
      close();
    };
    document.addEventListener('keydown', onKey);
    document.addEventListener('mousedown', onPointer);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('mousedown', onPointer);
    };
  }, [open, close]);

  let body;
  if (error) {
    body = <p className="topic-example-status">No example is available for this topic yet.</p>;
  } else if (!data || isFetching) {
    body = <p className="topic-example-status">Loading example…</p>;
  } else {
    body = (
      <>
        <p className="topic-example-problem">{renderMixedLatex(data.problem)}</p>
        {data.choices?.length > 0 && (
          <p className="topic-example-choices">
            Choices: {data.choices.join(', ')}
          </p>
        )}
        <p className="topic-example-answer">
          <span className="topic-example-label">Answer:</span> {data.solution}
        </p>
        {data.steps?.length > 0 && (
          <>
            <h4 className="topic-example-label">Solution</h4>
            <SolutionStepsList steps={data.steps} />
          </>
        )}
      </>
    );
  }

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        className={`topic-example-trigger${open ? ' active' : ''}`}
        aria-expanded={open}
        aria-controls={open ? popoverId : undefined}
        title="See an example problem"
        onMouseEnter={scheduleOpen}
        onMouseLeave={scheduleClose}
        onClick={handleClick}
      >
        {topicName}
      </button>
      {open && createPortal(
        <div
          ref={popoverRef}
          id={popoverId}
          role="dialog"
          aria-label={`Example problem: ${topicName}`}
          className="topic-example-popover"
          style={pos ? { left: pos.left, top: pos.top, maxHeight: pos.maxHeight } : { visibility: 'hidden' }}
          onMouseEnter={clearTimer}
          onMouseLeave={scheduleClose}
          onClick={(e) => e.stopPropagation()}
        >
          <div className="topic-example-header">
            <span className="topic-example-title">Example: {topicName}</span>
            {pinned && (
              <button type="button" className="topic-example-close" aria-label="Close example" onClick={close}>
                ×
              </button>
            )}
          </div>
          {body}
          {data && !error && (
            <button
              type="button"
              className="topic-example-another"
              disabled={isFetching}
              onClick={() => refetch()}
            >
              Another example
            </button>
          )}
        </div>,
        document.body,
      )}
    </>
  );
}
