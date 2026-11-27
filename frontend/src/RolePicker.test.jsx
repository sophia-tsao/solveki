import { describe, it, expect, beforeEach, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithClient } from './test-utils.jsx';

vi.mock('./auth.js', () => ({ setRole: vi.fn() }));

import { setRole } from './auth.js';
import RolePicker from './RolePicker.jsx';

beforeEach(() => setRole.mockReset());

// Google's name isn't kept, so both roles type the name others will see.
describe('RolePicker', () => {
  it.each([
    ['student', "I'm a student", /Your teachers will see it/],
    ['teacher', "I'm a teacher", /Your students will see it/],
  ])('asks a %s for their name before saving the role', async (role, button, prompt) => {
    setRole.mockResolvedValueOnce({ name: 'Ada Lovelace' });
    const onChosen = vi.fn();
    const user = userEvent.setup();
    renderWithClient(<RolePicker onChosen={onChosen} />);

    await user.click(screen.getByRole('button', { name: new RegExp(button) }));
    expect(screen.getByText(prompt)).toBeInTheDocument();
    expect(setRole).not.toHaveBeenCalled();
    await user.type(screen.getByLabelText('First name'), 'Ada');
    await user.type(screen.getByLabelText('Last name'), 'Lovelace');
    await user.click(screen.getByRole('button', { name: 'Continue' }));

    await waitFor(() => expect(onChosen).toHaveBeenCalledWith(role, 'Ada Lovelace'));
    expect(setRole).toHaveBeenCalledWith(role, { firstName: 'Ada', lastName: 'Lovelace' });
  });
});
