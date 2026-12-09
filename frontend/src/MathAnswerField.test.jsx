import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent, act, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import MathProblemResponse from './MathProblemResponse.jsx';

// A stand-in for MathLive's <math-field>: holds LaTeX in `value`, fires `input`
// like the real one, and records what the symbol buttons insert.
vi.mock('mathlive', () => {
  class FakeMathField extends HTMLElement {
    static fontsDirectory = './fonts';
    static soundsDirectory = './sounds';
    value = '';
    inlineShortcuts = {};
    inserted = [];
    executeCommand([command, template]) {
      if (command === 'insert') this.inserted.push(template);
    }
    type(latex) {
      this.value = latex;
      this.dispatchEvent(new Event('input', { bubbles: true }));
    }
  }
  if (!customElements.get('math-field')) customElements.define('math-field', FakeMathField);
  return { MathfieldElement: FakeMathField };
});

async function setup(verdict = true) {
  const onSubmit = vi.fn(async () => verdict);
  const { container } = render(<MathProblemResponse resetKey="1" onSubmit={onSubmit} />);
  await screen.findByRole('toolbar', { name: 'Math symbols' });
  const field = container.querySelector('math-field');
  // The toolbar appears on the render after MathLive loads, but the field's
  // input/keydown listeners are attached in a passive effect that can run a
  // tick later. Wait for that effect (it sets smartFence) so a typed value or
  // an Enter is never dispatched before anything is listening.
  await waitFor(() => expect(field.smartFence).toBe(true));
  return { onSubmit, field, user: userEvent.setup() };
}

describe('MathAnswerField', () => {
  it('replaces the plain box with a math field once MathLive loads', async () => {
    const { field } = await setup();
    expect(field).toHaveAttribute('aria-label', 'Your answer');
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
  });

  it('submits the plain-text form of what the student wrote', async () => {
    const { onSubmit, field, user } = await setup();
    act(() => field.type('6\\sqrt{2}'));
    await user.click(screen.getByRole('button', { name: 'Submit' }));
    expect(onSubmit).toHaveBeenCalledWith('6*sqrt(2)');
  });

  it('submits on Enter', async () => {
    const { onSubmit, field } = await setup();
    act(() => field.type('\\frac{3}{4}'));
    await act(async () => { fireEvent.keyDown(field, { key: 'Enter' }); });
    expect(onSubmit).toHaveBeenCalledWith('3/4');
  });

  it('clears the math field after a verdict', async () => {
    const { field, user } = await setup(false);
    act(() => field.type('x^{2}'));
    await user.click(screen.getByRole('button', { name: 'Submit' }));
    expect(field.value).toBe('');
    expect(screen.getByRole('button', { name: 'Incorrect!' })).toBeDisabled();
  });

  it('inserts a symbol template from its button', async () => {
    const { field, user } = await setup();
    await user.click(screen.getByRole('button', { name: 'Square root' }));
    await user.click(screen.getByRole('button', { name: 'Fraction' }));
    expect(field.inserted).toEqual(['\\sqrt{#0}', '\\frac{#@}{#?}']);
  });

  it('turns off MathLive font and sound downloads', async () => {
    await setup();
    const { MathfieldElement } = await import('mathlive');
    expect(MathfieldElement.fontsDirectory).toBeNull();
    expect(MathfieldElement.soundsDirectory).toBeNull();
  });
});
