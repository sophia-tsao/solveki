import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { screen, fireEvent, act, waitFor } from '@testing-library/react';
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

  it('draws a new example on "Another example"', async () => {
    const { trigger } = setup();
    await userEvent.click(trigger);
    await screen.findByText(/Find the GCD of/);
    respond({ ...EXAMPLE, problem: 'Find the GCD of $8$ and $20$.', solution: '4' });
    await userEvent.click(screen.getByRole('button', { name: 'Another example' }));
    await waitFor(() => expect(screen.getByRole('dialog')).toHaveTextContent('Answer: 4'));
    expect(apiFetch).toHaveBeenCalledTimes(2);
  });

  it('says so when the topic has no example', async () => {
    respond({ error: 'No example' }, false);
    const { trigger } = setup();
    await userEvent.click(trigger);
    expect(await screen.findByText(/No example is available/)).toBeInTheDocument();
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
