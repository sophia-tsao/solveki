import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { screen, waitFor, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithClient } from './test-utils.jsx';

// App is pure shell/routing: it gates on the ['me'] session query, then renders
// a page based on the URL hash. The page bodies and the network layer are
// irrelevant here, so every child is stubbed to a marker and fetchMe is scripted.
// The Header stub exposes buttons that drive linkClicked, and the Settings stub
// exposes onLoggedOut, so navigation and logout can be exercised end to end.
vi.mock('./auth.js', () => ({ fetchMe: vi.fn() }));
vi.mock('./logger.js', () => ({
  createLogger: () => ({ debug() {}, info() {}, warn() {}, error() {} }),
}));
vi.mock('./MathProblem.jsx', () => ({
  default: ({ assignmentId, onExit }) => (
    <div>
      deck-page
      <span>deck-{assignmentId ?? 'review'}</span>
      {onExit && <button onClick={onExit}>exit-deck</button>}
    </div>
  ),
}));
vi.mock('./Assignments.jsx', () => ({
  default: ({ onStarted }) => (
    <div>
      assignments-page
      <button onClick={() => onStarted(7)}>open-deck-7</button>
    </div>
  ),
}));
vi.mock('./Dashboard.jsx', () => ({ default: () => <div>dashboard-page</div> }));
vi.mock('./CourseList.jsx', () => ({ default: () => <div>courses-page</div> }));
vi.mock('./Settings.jsx', () => ({
  default: ({ onLoggedOut }) => (
    <div>
      settings-page
      <button onClick={onLoggedOut}>do-logout</button>
    </div>
  ),
}));
vi.mock('./LoginPage.jsx', () => ({
  default: ({ onLoggedIn }) => (
    <div>
      login-page
      <button onClick={() => onLoggedIn({ user: { name: 'Ada', role: 'student', role_chosen: true } })}>
        do-login
      </button>
      <button onClick={() => onLoggedIn({ user: { name: 'Ada', role_chosen: false }, is_new_user: true })}>
        do-login-new
      </button>
    </div>
  ),
}));
vi.mock('./RolePicker.jsx', () => ({
  default: ({ onChosen }) => (
    <div>
      role-picker
      <button onClick={() => onChosen('student')}>choose-student</button>
      <button onClick={() => onChosen('teacher')}>choose-teacher</button>
    </div>
  ),
}));
vi.mock('./ClassList.jsx', () => ({ default: () => <div>classes-page</div> }));
vi.mock('./TeacherGuide.jsx', () => ({ default: () => <div>teacher-guide-page</div> }));
vi.mock('./Header.jsx', () => ({
  default: ({ currentPage, linkClicked }) => (
    <div>
      <span>header-on-{currentPage}</span>
      {['review', 'assignments', 'dashboard', 'courses', 'settings'].map((p) => (
        <button key={p} onClick={() => linkClicked(p)}>
          go-{p}
        </button>
      ))}
    </div>
  ),
}));

import { fetchMe } from './auth.js';
import App from './App.jsx';

const AUTHED = { authenticated: true, user: { name: 'Ada', role: 'student', role_chosen: true } };
const ANON = { authenticated: false };

beforeEach(() => {
  fetchMe.mockReset();
  window.location.hash = '';
});

afterEach(() => {
  window.location.hash = '';
});

describe('App — auth gate', () => {
  it('shows the login page when there is no active session', async () => {
    fetchMe.mockResolvedValue(ANON);
    renderWithClient(<App />);
    expect(await screen.findByText('login-page')).toBeInTheDocument();
    expect(screen.queryByText(/header-on/)).not.toBeInTheDocument();
  });

  it('shows the app shell once authenticated', async () => {
    fetchMe.mockResolvedValue(AUTHED);
    renderWithClient(<App />);
    expect(await screen.findByText('header-on-review')).toBeInTheDocument();
    expect(screen.getByText('deck-review')).toBeInTheDocument();
  });

  it('falls back to logged-out when the session check fails', async () => {
    fetchMe.mockRejectedValue(new Error('offline'));
    renderWithClient(<App />);
    expect(await screen.findByText('login-page')).toBeInTheDocument();
  });

  it('renders the app after a successful login writes the session', async () => {
    fetchMe.mockResolvedValue(ANON);
    const user = userEvent.setup();
    renderWithClient(<App />);
    await user.click(await screen.findByText('do-login'));
    expect(await screen.findByText('header-on-review')).toBeInTheDocument();
  });

  it('sends a brand-new user to the role picker after login', async () => {
    fetchMe.mockResolvedValue(ANON);
    const user = userEvent.setup();
    renderWithClient(<App />);
    await user.click(await screen.findByText('do-login-new'));
    expect(await screen.findByText('role-picker')).toBeInTheDocument();
  });

  it('routes a new user to courses once they choose the student role', async () => {
    fetchMe.mockResolvedValue(ANON);
    const user = userEvent.setup();
    renderWithClient(<App />);
    await user.click(await screen.findByText('do-login-new'));
    await user.click(await screen.findByText('choose-student'));
    expect(await screen.findByText('courses-page')).toBeInTheDocument();
    expect(window.location.hash).toBe('#/courses');
  });

  it('routes a new teacher to the guide once they choose the teacher role', async () => {
    fetchMe.mockResolvedValue(ANON);
    const user = userEvent.setup();
    renderWithClient(<App />);
    await user.click(await screen.findByText('do-login-new'));
    await user.click(await screen.findByText('choose-teacher'));
    expect(await screen.findByText('teacher-guide-page')).toBeInTheDocument();
    expect(window.location.hash).toBe('#/teacher-guide');
  });
});

describe('App — routing', () => {
  it('opens on the page named in the URL hash', async () => {
    window.location.hash = '#/settings';
    fetchMe.mockResolvedValue(AUTHED);
    renderWithClient(<App />);
    expect(await screen.findByText('settings-page')).toBeInTheDocument();
  });

  it('opens the review deck from the Review link', async () => {
    fetchMe.mockResolvedValue(AUTHED);
    const user = userEvent.setup();
    renderWithClient(<App />);
    await user.click(await screen.findByText('go-dashboard'));
    await user.click(screen.getByText('go-review'));
    expect(await screen.findByText('header-on-review')).toBeInTheDocument();
    expect(screen.getByText('deck-review')).toBeInTheDocument();
    expect(window.location.hash).toBe('#/review');
  });

  it('defaults to the Review page for an unknown hash', async () => {
    window.location.hash = '#/bogus';
    fetchMe.mockResolvedValue(AUTHED);
    renderWithClient(<App />);
    expect(await screen.findByText('deck-review')).toBeInTheDocument();
  });

  it('sends the old practice page without an assignment to Review', async () => {
    window.location.hash = '#/math';
    fetchMe.mockResolvedValue(AUTHED);
    renderWithClient(<App />);
    expect(await screen.findByText('deck-review')).toBeInTheDocument();
    await waitFor(() => expect(window.location.hash).toBe('#/review'));
  });

  it('switches pages when the header requests navigation', async () => {
    fetchMe.mockResolvedValue(AUTHED);
    const user = userEvent.setup();
    renderWithClient(<App />);
    await screen.findByText('deck-page');

    await user.click(screen.getByText('go-dashboard'));
    expect(screen.getByText('dashboard-page')).toBeInTheDocument();
    expect(window.location.hash).toBe('#/dashboard');
  });

  it("opens an assignment's deck from the Assignments page, under that tab", async () => {
    fetchMe.mockResolvedValue(AUTHED);
    const user = userEvent.setup();
    renderWithClient(<App />);
    await user.click(await screen.findByText('go-assignments'));
    await user.click(screen.getByText('open-deck-7'));
    expect(window.location.hash).toBe('#/math/7');
    expect(screen.getByText('deck-7')).toBeInTheDocument();
    expect(screen.getByText('header-on-assignments')).toBeInTheDocument();

    // Its way out goes back to the Assignments page.
    await user.click(screen.getByText('exit-deck'));
    expect(screen.getByText('assignments-page')).toBeInTheDocument();
    expect(window.location.hash).toBe('#/assignments');
  });

  it('follows browser hashchange events (back/forward)', async () => {
    fetchMe.mockResolvedValue(AUTHED);
    renderWithClient(<App />);
    await screen.findByText('deck-page');

    act(() => {
      window.location.hash = '#/courses';
      window.dispatchEvent(new Event('hashchange'));
    });
    expect(await screen.findByText('courses-page')).toBeInTheDocument();
  });

  it('keeps a teacher on their deep-linked page across a reload', async () => {
    // The first render happens before the session resolves, while the role is
    // still the "student" fallback — the teacher's hash must survive that.
    window.location.hash = '#/classes';
    // Let jsdom's async hashchange for that assignment fire before mounting —
    // a real reload has no hashchange, and the listener would mask the bug.
    await new Promise((r) => setTimeout(r, 0));
    fetchMe.mockResolvedValue({
      authenticated: true,
      user: { name: 'Grace', role: 'teacher', role_chosen: true },
    });
    renderWithClient(<App />);
    expect(await screen.findByText('classes-page')).toBeInTheDocument();
    expect(window.location.hash).toBe('#/classes');
  });
});

describe('App — logout', () => {
  it('returns to the login page and resets the hash to the landing page', async () => {
    window.location.hash = '#/settings';
    fetchMe.mockResolvedValue(AUTHED);
    const user = userEvent.setup();
    renderWithClient(<App />);

    await user.click(await screen.findByText('do-logout'));
    expect(await screen.findByText('login-page')).toBeInTheDocument();
    expect(window.location.hash).toBe('#/');
  });
});
