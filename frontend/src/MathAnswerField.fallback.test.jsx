import { describe, it, expect, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import MathProblemResponse from './MathProblemResponse.jsx';

// MathLive can't be downloaded (offline, blocked CDN, ...): the import rejects.
vi.mock('mathlive', () => Promise.reject(new Error('offline')));

describe('MathAnswerField when MathLive fails to load', () => {
  it('stays a plain text box that still submits', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const onSubmit = vi.fn(async () => true);
    const { container } = render(<MathProblemResponse resetKey="1" onSubmit={onSubmit} />);
    // The failure has been handled (logged) before we look at the box.
    await waitFor(() => expect(warn).toHaveBeenCalledWith(
      '[math-field]', expect.stringContaining('MathLive failed to load'), expect.any(Error),
    ));
    expect(container.querySelector('math-field')).toBeNull();
    expect(screen.queryByRole('toolbar', { name: 'Math symbols' })).not.toBeInTheDocument();

    const user = userEvent.setup();
    await user.type(screen.getByRole('textbox', { name: 'Your answer' }), '3/4{Enter}');
    expect(onSubmit).toHaveBeenCalledWith('3/4');
    warn.mockRestore();
  });
});
