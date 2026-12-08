import { useEffect, useMemo, useRef } from 'react';

// Page-focus measurements for the card the student is answering, reported
// with the deck advance alongside the time spent. Only raw measurements are
// collected here; the backend decides what, if anything, they mean.
//
// While a card is unanswered this tracks:
// - hidden_ms: time the page was hidden (another tab or app in front);
// - blur_ms / blurs: time and count of the page losing focus while visible;
// - resizes: up to MAX_RESIZES settled changes of the page's size, each with
//   the time since the page last lost focus, the relative change in width and
//   height, and whether the browser window itself (`outer`) or the zoom level
//   (`zoom`) changed too.

const MAX_RESIZES = 10;
// Resize events arrive in bursts while the browser animates; one settled
// change is recorded once no event has fired for this long.
const RESIZE_SETTLE_MS = 400;

function pageShape() {
  return {
    inW: window.innerWidth, inH: window.innerHeight,
    outW: window.outerWidth, outH: window.outerHeight,
    x: window.screenX, y: window.screenY,
    ratio: window.devicePixelRatio,
  };
}

const relative = (to, from) => (from ? Math.round(((to - from) / from) * 1000) / 1000 : 0);

function freshState() {
  const now = Date.now();
  return {
    hiddenMs: 0, blurMs: 0, blurs: 0, resizes: [],
    hiddenSince: document.visibilityState === 'hidden' ? now : null,
    blurSince: null, lastBlurAt: null, frozen: false,
  };
}

// Fold any open hidden/unfocused stretch into the totals, up to `now`.
function closeIntervals(st, now) {
  if (st.hiddenSince != null) { st.hiddenMs += now - st.hiddenSince; st.hiddenSince = null; }
  if (st.blurSince != null) { st.blurMs += now - st.blurSince; st.blurSince = null; }
}

/**
 * Returns a stable `{ reset, freeze, snapshot }`:
 * - reset(): start measuring a newly shown card;
 * - freeze(): stop at the card's final answer (the dwell after it doesn't count);
 * - snapshot(): the measurements so far, shaped for the advance body.
 */
export function useCardFocus() {
  const state = useRef(null);
  if (state.current === null) state.current = freshState();

  useEffect(() => {
    let shape = pageShape();
    let burst = null; // { start, at } of the resize burst in progress
    let timer = null;

    const onBlur = () => {
      const st = state.current;
      if (st.frozen || document.visibilityState === 'hidden' || st.blurSince != null) return;
      const now = Date.now();
      st.blurSince = now;
      st.lastBlurAt = now;
      st.blurs += 1;
    };
    const onFocus = () => {
      const st = state.current;
      if (st.frozen || st.blurSince == null) return;
      st.blurMs += Date.now() - st.blurSince;
      st.blurSince = null;
    };
    const onVisibility = () => {
      const st = state.current;
      if (st.frozen) return;
      const now = Date.now();
      if (document.visibilityState === 'hidden') {
        // Hidden time is counted on its own, not also as unfocused time.
        if (st.blurSince != null) { st.blurMs += now - st.blurSince; st.blurSince = null; }
        if (st.hiddenSince == null) st.hiddenSince = now;
      } else if (st.hiddenSince != null) {
        st.hiddenMs += now - st.hiddenSince;
        st.hiddenSince = null;
      }
    };
    const settle = () => {
      const st = state.current;
      const end = pageShape();
      const { start, at } = burst;
      burst = null;
      timer = null;
      shape = end;
      if (st.frozen || st.resizes.length >= MAX_RESIZES) return;
      st.resizes.push({
        after_blur_ms: st.lastBlurAt != null ? Math.max(0, at - st.lastBlurAt) : null,
        dw: relative(end.inW, start.inW),
        dh: relative(end.inH, start.inH),
        outer: end.outW !== start.outW || end.outH !== start.outH
          || end.x !== start.x || end.y !== start.y,
        zoom: end.ratio !== start.ratio,
      });
    };
    const onResize = () => {
      if (!burst) burst = { start: shape, at: Date.now() };
      clearTimeout(timer);
      timer = setTimeout(settle, RESIZE_SETTLE_MS);
    };

    window.addEventListener('blur', onBlur);
    window.addEventListener('focus', onFocus);
    window.addEventListener('resize', onResize);
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      clearTimeout(timer);
      window.removeEventListener('blur', onBlur);
      window.removeEventListener('focus', onFocus);
      window.removeEventListener('resize', onResize);
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, []);

  return useMemo(() => ({
    reset() {
      state.current = freshState();
    },
    freeze() {
      const st = state.current;
      if (st.frozen) return;
      closeIntervals(st, Date.now());
      st.frozen = true;
    },
    snapshot() {
      const st = state.current;
      const now = Date.now();
      const open = (since) => (since != null && !st.frozen ? now - since : 0);
      return {
        hidden_ms: st.hiddenMs + open(st.hiddenSince),
        blur_ms: st.blurMs + open(st.blurSince),
        blurs: st.blurs,
        resizes: st.resizes.map((r) => ({ ...r })),
      };
    },
  }), []);
}
