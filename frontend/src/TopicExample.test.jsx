import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { screen, fireEvent, act, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithClient } from './test-utils.jsx';
import TopicExample from './TopicExample.jsx';
import { apiFetch } from './auth.js';

vi.mock('./auth.js', () => ({ apiFetch: vi.fn() }));

const EXAMPLE = {
  problem: 'Find the GCD of $12$ and $18$.',
  solution: '6',
  steps: [{ text: 'List the factors of each number.', math: null }],
};

function respond(body, ok = true) {
  apiFetch.mockResolvedValue({ ok, status: ok ? 200 : 404, json: async () => body });
}

function setup() {
  const onParentClick = vi.fn();
  renderWithClient(
    <div onClick={onParentClick}>
      <TopicExample topicId={5} topicName="Greatest Common Divisor" />
    </div>,
  );
  return { onParentClick, trigger: screen.getByRole('button', { name: 'Greatest Common Divisor' }) };
}

describe('TopicExample', () => {
  beforeEach(() => {
    apiFetch.mockReset();
    respond(EXAMPLE);
  });

  it('does not fetch until opened', () => {
    setup();
    expect(apiFetch).not.toHaveBeenCalled();
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('shows the problem, answer and steps when the topic is clicked', async () => {
    const { trigger } = setup();
    await userEvent.click(trigger);
    const dialog = await screen.findByRole('dialog', { name: /Greatest Common Divisor/ });
    expect(apiFetch).toHaveBeenCalledWith('/topics/5/example/');
    expect(await screen.findByText(/Find the GCD of/)).toBeInTheDocument();
    expect(dialog).toHaveTextContent('Answer: 6');
    expect(screen.getByText('List the factors of each number.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Another example' })).not.toBeInTheDocument();
    expect(trigger).toHaveAttribute('aria-expanded', 'true');
  });

  it("doesn't let the click reach the parent (the course bar's collapse)", async () => {
    const { trigger, onParentClick } = setup();
    await userEvent.click(trigger);
    await screen.findByText(/Find the GCD of/);
    await userEvent.click(screen.getByRole('dialog'));
    expect(onParentClick).not.toHaveBeenCalled();
  });

  it('closes a pinned example on a second click, Escape, or the close button', async () => {
    const { trigger } = setup();
    await userEvent.click(trigger);
    await screen.findByRole('dialog');
    await userEvent.click(trigger);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();

    await userEvent.click(trigger);
    await screen.findByRole('dialog');
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();

    await userEvent.click(trigger);
    await userEvent.click(await screen.findByRole('button', { name: 'Close example' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('says so when the topic has no example', async () => {
    respond({ error: 'No example' }, false);
    const { trigger } = setup();
    await userEvent.click(trigger);
    expect(await screen.findByText(/No example is available/)).toBeInTheDocument();
  });

  it('closes on a mousedown outside it, but not inside it', async () => {
    const { trigger } = setup();
    await userEvent.click(trigger);
    const dialog = await screen.findByRole('dialog');
    await screen.findByText(/Find the GCD of/);
    fireEvent.mouseDown(dialog);
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(trigger).toHaveAttribute('aria-expanded', 'false');
  });

  it('is portalled to <body>, outside an overflow:hidden parent', async () => {
    renderWithClient(
      <div data-testid="clipper" style={{ overflow: 'hidden', height: 20 }}>
        <TopicExample topicId={5} topicName="Greatest Common Divisor" />
      </div>,
    );
    const clipper = screen.getByTestId('clipper');
    await userEvent.click(within(clipper).getByRole('button', { name: 'Greatest Common Divisor' }));
    const dialog = await screen.findByRole('dialog');
    expect(dialog.parentElement).toBe(document.body);
    expect(clipper).not.toContainElement(dialog);
  });

  it('reuses the cached example when closed and reopened', async () => {
    const { trigger } = setup();
    await userEvent.click(trigger);
    const first = (await screen.findByText(/Find the GCD of/)).textContent;
    await userEvent.click(trigger);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();

    // A refetch would get a different problem; the cache must win.
    respond({ ...EXAMPLE, problem: 'Find the GCD of $8$ and $20$.' });
    await userEvent.click(trigger);
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText(/Find the GCD of/).textContent).toBe(first);
    expect(apiFetch).toHaveBeenCalledTimes(1);
  });

  describe('placement', () => {
    const innerHeight = window.innerHeight;
    afterEach(() => {
      vi.restoreAllMocks();
      Object.defineProperty(window, 'innerHeight', { value: innerHeight, configurable: true, writable: true });
    });

    // The trigger sits at `top`..`top + 20` in a 768px-tall viewport, and the
    // popover's natural height is 300px.
    function layout(top) {
      Object.defineProperty(window, 'innerHeight', { value: 768, configurable: true, writable: true });
      vi.spyOn(Element.prototype, 'scrollHeight', 'get').mockReturnValue(300);
      const { trigger } = setup();
      vi.spyOn(trigger, 'getBoundingClientRect').mockReturnValue({
        top, bottom: top + 20, left: 40, right: 240, width: 200, height: 20, x: 40, y: top,
      });
      return trigger;
    }

    it('opens below the topic when there is room', async () => {
      const trigger = layout(100);
      await userEvent.click(trigger);
      await screen.findByText(/Find the GCD of/);
      const { style } = screen.getByRole('dialog');
      expect(style.top).toBe('126px'); // bottom 120 + 6px gap
      expect(style.maxHeight).toBe(`${768 - 120 - 6 - 8}px`);
    });

    it('flips above the topic when there is no room below', async () => {
      const trigger = layout(700);
      await userEvent.click(trigger);
      await screen.findByText(/Find the GCD of/);
      const { style } = screen.getByRole('dialog');
      // Its bottom edge sits 6px above the trigger: 700 - 6 - 300.
      expect(style.top).toBe('394px');
      expect(style.maxHeight).toBe(`${700 - 6 - 8}px`);
    });
  });

  describe('hover', () => {
    beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }));
    afterEach(() => vi.useRealTimers());

    it('opens after resting on the topic and closes when the pointer leaves', async () => {
      const { trigger } = setup();
      fireEvent.mouseEnter(trigger);
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
      await act(async () => { vi.advanceTimersByTime(350); });
      expect(screen.getByRole('dialog')).toBeInTheDocument();

      fireEvent.mouseLeave(trigger);
      await act(async () => { vi.advanceTimersByTime(200); });
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });

    it('stays open while the pointer moves into the popover', async () => {
      const { trigger } = setup();
      fireEvent.mouseEnter(trigger);
      await act(async () => { vi.advanceTimersByTime(350); });
      fireEvent.mouseLeave(trigger);
      fireEvent.mouseEnter(screen.getByRole('dialog'));
      await act(async () => { vi.advanceTimersByTime(500); });
      expect(screen.getByRole('dialog')).toBeInTheDocument();
    });

    it('a quick sweep past the topic never fetches', async () => {
      const { trigger } = setup();
      fireEvent.mouseEnter(trigger);
      await act(async () => { vi.advanceTimersByTime(100); });
      fireEvent.mouseLeave(trigger);
      await act(async () => { vi.advanceTimersByTime(500); });
      expect(apiFetch).not.toHaveBeenCalled();
    });
  });
});
