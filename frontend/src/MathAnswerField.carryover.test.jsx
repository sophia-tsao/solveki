import { describe, it, expect, vi } from 'vitest';
import { render, screen, waitFor, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import MathProblemResponse from './MathProblemResponse.jsx';

// MathLive's download is held open until the test releases it, so the student
// can type into the plain box first.
const gate = vi.hoisted(() => {
  let release;
  const promise = new Promise((resolve) => { release = resolve; });
  return { promise, release };
});

vi.mock('mathlive', async () => {
  await gate.promise;
  class FakeMathField extends HTMLElement {
    value = '';
    inlineShortcuts = {};
  }
  if (!customElements.get('math-field')) customElements.define('math-field', FakeMathField);
  return { MathfieldElement: FakeMathField };
});

describe('MathAnswerField while MathLive is loading', () => {
  it('carries what was typed in the plain box into the math field', async () => {
    const onSubmit = vi.fn(async () => true);
    const { container } = render(<MathProblemResponse resetKey="1" onSubmit={onSubmit} />);
    const user = userEvent.setup();
    await user.type(screen.getByRole('textbox', { name: 'Your answer' }), '12');
    expect(container.querySelector('math-field')).toBeNull();

    await act(async () => { gate.release(); });
    await screen.findByRole('toolbar', { name: 'Math symbols' });
    const field = container.querySelector('math-field');
    await waitFor(() => expect(field.smartFence).toBe(true));
    expect(field.value).toBe('12');
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
    // Submit is still enabled: the parent kept the typed answer.
    expect(screen.getByRole('button', { name: 'Submit' })).toBeEnabled();
  });
});
