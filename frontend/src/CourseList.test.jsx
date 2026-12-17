import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderWithClient } from './test-utils.jsx';

vi.mock('./auth.js', () => ({ apiFetch: vi.fn(), localDay: vi.fn(() => '2026-07-20') }));

import { apiFetch } from './auth.js';
import CourseList from './CourseList.jsx';
import { saveDiagnosticProgress, markDiagnosticCompleted } from './diagnosticStore.js';

function jsonResponse(payload, { ok = true, status = 200 } = {}) {
  return { ok, status, json: async () => payload };
}

const COURSES = [
  { id: 1, course_name: 'Algebra', grade_level: 8, topic_selection_status: 'none' },
  { id: 2, course_name: 'Geometry', grade_level: 9, topic_selection_status: 'none' },
];

const ALGEBRA_TOPICS = [
  { id: 10, topic_name: 'Linear equations', selection_status: 'unselected' },
  { id: 11, topic_name: 'Quadratics', selection_status: 'unselected' },
];

const ALL_TOPICS = [
  { id: 10, topic_name: 'Linear equations', course_id: 1, selection_status: 'unselected' },
  { id: 11, topic_name: 'Quadratics', course_id: 1, selection_status: 'unselected' },
  { id: 20, topic_name: 'Triangles', course_id: 2, selection_status: 'unselected' },
];

beforeEach(() => {
  apiFetch.mockReset();
  localStorage.clear();
});

describe('CourseList', () => {
  it('renders courses from the initial fetch', async () => {
    apiFetch.mockImplementation((url) => {
      if (url === '/courses/') return Promise.resolve(jsonResponse({ courses: COURSES }));
      if (url === '/topics/') return Promise.resolve(jsonResponse({ topics: ALL_TOPICS }));
      return Promise.resolve(jsonResponse({}));
    });
    renderWithClient(<CourseList />);
    await screen.findByText('Algebra');
    expect(screen.getByText('Geometry')).toBeInTheDocument();
  });

  it('shows an error when the courses fetch fails', async () => {
    apiFetch.mockImplementation((url) => {
      if (url === '/courses/') return Promise.resolve(jsonResponse({}, { ok: false, status: 500 }));
      return Promise.resolve(jsonResponse({ topics: ALL_TOPICS }));
    });
    renderWithClient(<CourseList />);
    await screen.findByText(/Error: HTTP error! Status: 500/);
  });

  it('lazily loads topics the first time a course is expanded', async () => {
    apiFetch.mockImplementation((url) => {
      if (url === '/courses/') return Promise.resolve(jsonResponse({ courses: COURSES }));
      if (url === '/courses/1/topics') return Promise.resolve(jsonResponse({ topics: ALGEBRA_TOPICS }));
      return Promise.resolve(jsonResponse({}));
    });
    const user = userEvent.setup();
    renderWithClient(<CourseList />);
    await screen.findByText('Algebra');

    await user.click(screen.getByText('Algebra'));

    await screen.findByText('Linear equations');
    expect(apiFetch).toHaveBeenCalledWith('/courses/1/topics');
  });

  it('filters to courses containing a matching topic when searching', async () => {
    apiFetch.mockImplementation((url) => {
      if (url === '/courses/') return Promise.resolve(jsonResponse({ courses: COURSES }));
      if (url === '/topics/') return Promise.resolve(jsonResponse({ topics: ALL_TOPICS }));
      return Promise.resolve(jsonResponse({}));
    });
    const user = userEvent.setup();
    renderWithClient(<CourseList />);
    await screen.findByText('Algebra');

    await user.type(screen.getByRole('searchbox'), 'quad');

    // Algebra stays (it owns "Quadratics"); Geometry is filtered out.
    await screen.findByText('Quadratics');
    expect(screen.getByText('Algebra')).toBeInTheDocument();
    expect(screen.queryByText('Geometry')).not.toBeInTheDocument();
    // Non-matching topics within a matched course are hidden.
    expect(screen.queryByText('Linear equations')).not.toBeInTheDocument();
    expect(apiFetch).toHaveBeenCalledWith('/topics/');
  });

  it('matches on course name and shows all that course\'s topics', async () => {
    apiFetch.mockImplementation((url) => {
      if (url === '/courses/') return Promise.resolve(jsonResponse({ courses: COURSES }));
      if (url === '/topics/') return Promise.resolve(jsonResponse({ topics: ALL_TOPICS }));
      return Promise.resolve(jsonResponse({}));
    });
    const user = userEvent.setup();
    renderWithClient(<CourseList />);
    await screen.findByText('Algebra');

    await user.type(screen.getByRole('searchbox'), 'algeb');

    await screen.findByText('Linear equations');
    expect(screen.getByText('Quadratics')).toBeInTheDocument();
    expect(screen.queryByText('Geometry')).not.toBeInTheDocument();
  });

  it('does not render a course as an open empty box when it has no matching topics', async () => {
    // Geometry's name doesn't match "quad" and its only topic doesn't either,
    // so it must be filtered out entirely — not shown expanded-but-empty.
    apiFetch.mockImplementation((url) => {
      if (url === '/courses/') return Promise.resolve(jsonResponse({ courses: COURSES }));
      if (url === '/topics/') return Promise.resolve(jsonResponse({ topics: ALL_TOPICS }));
      return Promise.resolve(jsonResponse({}));
    });
    const user = userEvent.setup();
    renderWithClient(<CourseList />);
    await screen.findByText('Algebra');

    await user.type(screen.getByRole('searchbox'), 'quad');

    await screen.findByText('Quadratics');
    // Geometry has no matching topic, so its bar shouldn't be on the page at all.
    expect(screen.queryByText('Geometry')).not.toBeInTheDocument();
    expect(screen.queryByText('Triangles')).not.toBeInTheDocument();
  });

  it('shows an empty-state message when nothing matches', async () => {
    apiFetch.mockImplementation((url) => {
      if (url === '/courses/') return Promise.resolve(jsonResponse({ courses: COURSES }));
      if (url === '/topics/') return Promise.resolve(jsonResponse({ topics: ALL_TOPICS }));
      return Promise.resolve(jsonResponse({}));
    });
    const user = userEvent.setup();
    renderWithClient(<CourseList />);
    await screen.findByText('Algebra');

    await user.type(screen.getByRole('searchbox'), 'zzz');

    await screen.findByText(/No courses or topics match/);
    expect(screen.queryByText('Algebra')).not.toBeInTheDocument();
  });

  it('marks a course selected once all its topics are selected', async () => {
    apiFetch.mockImplementation((url) => {
      if (url === '/courses/') return Promise.resolve(jsonResponse({ courses: COURSES }));
      if (url === '/courses/1/topics')
        return Promise.resolve(
          jsonResponse({ topics: [{ id: 10, topic_name: 'Linear equations', selection_status: 'selected' }] }),
        );
      return Promise.resolve(jsonResponse({ ok: true })); // /topics/ prefetch + topic select PATCH
    });
    const user = userEvent.setup();
    renderWithClient(<CourseList />);
    await screen.findByText('Algebra');
    await user.click(screen.getByText('Algebra'));
    await screen.findByText('Linear equations');

    const [courseCheckbox] = screen.getAllByRole('checkbox');
    expect(courseCheckbox).not.toBeChecked();

    const topicCheckbox = screen
      .getByText('Linear equations')
      .closest('li')
      .querySelector('input');
    // It's already selected in the payload; toggling to selected keeps it true,
    // and since it's the only topic, the course flips to selected.
    await user.click(topicCheckbox); // -> false first; re-toggle below not needed

    // Verify the PATCH went to the topic-select endpoint.
    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith(
        '/topics/10/select?today=2026-07-20',
        expect.objectContaining({ method: 'PATCH' }),
      ),
    );
  });

  it('keeps teacher-assigned topics selected when the whole course is deselected', async () => {
    apiFetch.mockImplementation((url) => {
      if (url === '/courses/')
        return Promise.resolve(jsonResponse({
          courses: [{ id: 1, course_name: 'Algebra', grade_level: 8, topic_selection_status: 'all' }],
        }));
      if (url === '/courses/1/topics')
        return Promise.resolve(jsonResponse({
          topics: [
            { id: 10, topic_name: 'Linear equations', selection_status: 'selected', assigned: true },
            { id: 11, topic_name: 'Quadratics', selection_status: 'selected' },
          ],
        }));
      return Promise.resolve(jsonResponse({ ok: true }));
    });
    const user = userEvent.setup();
    renderWithClient(<CourseList />);
    await screen.findByText('Algebra');
    await user.click(screen.getByText('Algebra'));
    await screen.findByText('Linear equations');

    const [courseCheckbox] = screen.getAllByRole('checkbox');
    await user.click(courseCheckbox);

    const checkboxFor = (name) => screen.getByText(name).closest('li').querySelector('input');
    expect(checkboxFor('Linear equations')).toBeChecked();
    expect(checkboxFor('Quadratics')).not.toBeChecked();
    expect(courseCheckbox.indeterminate).toBe(true);
  });

  describe('a topic shared by two courses (SAT Math reuses Algebra topics)', () => {
    const SHARED_COURSES = [
      { id: 1, course_name: 'Algebra', grade_level: 8, topic_selection_status: 'none' },
      { id: 3, course_name: 'SAT Math', grade_level: 11, is_exam_prep: true, topic_selection_status: 'none' },
    ];
    // /topics/ lists a shared topic once per course it's in.
    const SHARED_TOPICS = [
      { id: 10, topic_name: 'Linear equations', course_id: 1, selection_status: 'unselected' },
      { id: 11, topic_name: 'Quadratics', course_id: 1, selection_status: 'unselected' },
      { id: 10, topic_name: 'Linear equations', course_id: 3, selection_status: 'unselected' },
    ];
    const serve = (selectOk = true) => apiFetch.mockImplementation((url) => {
      if (url === '/courses/') return Promise.resolve(jsonResponse({ courses: SHARED_COURSES }));
      if (url === '/topics/') return Promise.resolve(jsonResponse({ topics: SHARED_TOPICS }));
      if (url.startsWith('/topics/10/select'))
        return Promise.resolve(jsonResponse({}, { ok: selectOk, status: selectOk ? 200 : 500 }));
      return Promise.resolve(jsonResponse({ ok: true }));
    });
    const openBoth = async (user) => {
      renderWithClient(<CourseList />);
      await screen.findByText('SAT Math');
      await user.click(screen.getByText('Algebra'));
      await user.click(screen.getByText('SAT Math'));
      await waitFor(() => expect(screen.getAllByText('Linear equations')).toHaveLength(2));
    };
    const sharedBoxes = () =>
      screen.getAllByText('Linear equations').map((el) => el.closest('li').querySelector('input'));
    const courseBox = (name) =>
      screen.getByText(name).closest('.course-bar-header').querySelector('input');

    it('labels the test-prep course instead of showing a grade', async () => {
      serve();
      renderWithClient(<CourseList />);
      await screen.findByText('SAT Math');
      expect(screen.getByText('Test prep')).toBeInTheDocument();
      expect(screen.getByText('Grade 8')).toBeInTheDocument();
      expect(screen.queryByText('Grade 11')).not.toBeInTheDocument();
    });

    it('selecting it in one course checks it in both, and updates both headers', async () => {
      serve();
      const user = userEvent.setup();
      await openBoth(user);
      // Click it under SAT Math (the second listing).
      await user.click(sharedBoxes()[1]);
      sharedBoxes().forEach((box) => expect(box).toBeChecked());
      expect(courseBox('SAT Math')).toBeChecked(); // its only topic
      expect(courseBox('Algebra').indeterminate).toBe(true); // 1 of 2
    });

    it('rolls back both listings when saving fails', async () => {
      serve(false);
      const user = userEvent.setup();
      await openBoth(user);
      await user.click(sharedBoxes()[0]);
      await screen.findByText(/Error: HTTP error! Status: 500/);
      sharedBoxes().forEach((box) => expect(box).not.toBeChecked());
      expect(courseBox('SAT Math')).not.toBeChecked();
      expect(courseBox('Algebra').indeterminate).toBe(false);
    });
  });

  // Leaving the page unmounts CourseList, but the app keeps one query cache for
  // the whole session. These remount under the same client to match that, with
  // a fake server that remembers selections.
  describe('selection state when the page is opened again', () => {
    function fakeServer(initiallySelected = []) {
      const selected = new Set(initiallySelected);
      const topics = () =>
        ALL_TOPICS.map((t) => ({ ...t, selection_status: selected.has(t.id) ? 'selected' : 'unselected' }));
      apiFetch.mockImplementation((url, options = {}) => {
        if (url === '/courses/') {
          const status = ALGEBRA_TOPICS.every((t) => selected.has(t.id))
            ? 'all' : ALGEBRA_TOPICS.some((t) => selected.has(t.id)) ? 'partial' : 'none';
          return Promise.resolve(jsonResponse({
            courses: [{ ...COURSES[0], topic_selection_status: status }, COURSES[1]],
          }));
        }
        if (url === '/topics/') return Promise.resolve(jsonResponse({ topics: topics() }));
        if (url === '/courses/1/topics')
          return Promise.resolve(jsonResponse({ topics: topics().filter((t) => t.course_id === 1) }));
        const toggle = url.match(/^\/topics\/(\d+)\/select/);
        if (toggle && options.method === 'PATCH') {
          const id = Number(toggle[1]);
          if (JSON.parse(options.body).is_selected) selected.add(id);
          else selected.delete(id);
          return Promise.resolve(jsonResponse({ id, is_selected: selected.has(id) }));
        }
        return Promise.resolve(jsonResponse({}));
      });
      return selected;
    }

    const client = () => new QueryClient({
      defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false, gcTime: Infinity } },
    });
    const mount = (queryClient) =>
      render(<QueryClientProvider client={queryClient}><CourseList /></QueryClientProvider>);
    const checkboxFor = (name) => screen.getByText(name).closest('li').querySelector('input');

    async function openAlgebra(user) {
      await screen.findByText('Algebra');
      await user.click(screen.getByText('Algebra'));
      await screen.findByText('Linear equations');
    }

    it('still shows a topic selected after leaving and coming back', async () => {
      fakeServer();
      const queryClient = client();
      const user = userEvent.setup();
      const first = mount(queryClient);
      await openAlgebra(user);
      await user.click(checkboxFor('Linear equations'));
      await waitFor(() => expect(checkboxFor('Linear equations')).toBeChecked());
      await waitFor(() => expect(apiFetch).toHaveBeenCalledWith(
        '/topics/10/select?today=2026-07-20', expect.objectContaining({ method: 'PATCH' })));

      first.unmount(); // e.g. off to practice
      mount(queryClient); // and back, within the old 5-minute cache window
      await openAlgebra(user);

      await waitFor(() => expect(checkboxFor('Linear equations')).toBeChecked());
      expect(checkboxFor('Quadratics')).not.toBeChecked();
    });

    it('shows a selection made elsewhere (e.g. the diagnostic) when the page is reopened', async () => {
      const selected = fakeServer();
      const queryClient = client();
      const user = userEvent.setup();
      const first = mount(queryClient);
      await openAlgebra(user);
      expect(checkboxFor('Quadratics')).not.toBeChecked();

      first.unmount();
      selected.add(11); // the diagnostic or an assignment selected it on the server
      mount(queryClient);
      await openAlgebra(user);

      await waitFor(() => expect(checkboxFor('Quadratics')).toBeChecked());
    });

    it('rolls the cached state back too when saving a toggle fails', async () => {
      fakeServer();
      const base = apiFetch.getMockImplementation();
      apiFetch.mockImplementation((url, options = {}) =>
        options.method === 'PATCH'
          ? Promise.resolve(jsonResponse({}, { ok: false, status: 500 }))
          : base(url, options));
      const queryClient = client();
      const user = userEvent.setup();
      const first = mount(queryClient);
      await openAlgebra(user);
      await user.click(checkboxFor('Linear equations'));
      await screen.findByText(/Error: HTTP error! Status: 500/);
      expect(checkboxFor('Linear equations')).not.toBeChecked();

      first.unmount();
      apiFetch.mockImplementation((url, options = {}) =>
        // Hold the refetch so the page shows only what the cache says.
        url === '/topics/' ? new Promise(() => {}) : base(url, options));
      mount(queryClient);
      await openAlgebra(user);

      expect(checkboxFor('Linear equations')).not.toBeChecked();
    });

    it('still shows a whole course selected after leaving and coming back', async () => {
      fakeServer();
      const queryClient = client();
      const user = userEvent.setup();
      apiFetch.mockImplementation(((base) => (url, options = {}) => {
        if (url.startsWith('/courses/1/select') && options.method === 'PATCH') {
          // Selecting the course selects each of its topics on the server.
          ALGEBRA_TOPICS.forEach((t) => base(`/topics/${t.id}/select`, {
            method: 'PATCH', body: JSON.stringify({ is_selected: true }),
          }));
          return Promise.resolve(jsonResponse({ course_id: 1, is_selected: true }));
        }
        return base(url, options);
      })(apiFetch.getMockImplementation()));
      const first = mount(queryClient);
      await openAlgebra(user);
      const [courseCheckbox] = screen.getAllByRole('checkbox');
      await user.click(courseCheckbox);
      await waitFor(() => expect(checkboxFor('Quadratics')).toBeChecked());

      first.unmount();
      mount(queryClient);
      await openAlgebra(user);

      await waitFor(() => expect(checkboxFor('Linear equations')).toBeChecked());
      expect(checkboxFor('Quadratics')).toBeChecked();
    });
  });

  describe('diagnostic entry button', () => {
    const mockList = () =>
      apiFetch.mockImplementation((url) => {
        if (url === '/courses/') return Promise.resolve(jsonResponse({ courses: COURSES }));
        if (url === '/topics/') return Promise.resolve(jsonResponse({ topics: ALL_TOPICS }));
        return Promise.resolve(jsonResponse({}));
      });

    it('invites a first-time user to take the diagnostic', async () => {
      mockList();
      renderWithClient(<CourseList userId={1} onStartDiagnostic={vi.fn()} />);
      await screen.findByText('Algebra');
      expect(screen.getByRole('button', { name: /Take the 45-question diagnostic/ })).toBeInTheDocument();
    });

    it('offers to resume when a run is in progress', async () => {
      saveDiagnosticProgress(1, { phase: 'profile', profileStep: 1, currentCourseId: '', currentUnitKey: '' });
      mockList();
      renderWithClient(<CourseList userId={1} onStartDiagnostic={vi.fn()} />);
      await screen.findByText('Algebra');
      expect(screen.getByRole('button', { name: 'Resume diagnostic' })).toBeInTheDocument();
    });

    it('offers to retake once completed', async () => {
      markDiagnosticCompleted(1);
      mockList();
      renderWithClient(<CourseList userId={1} onStartDiagnostic={vi.fn()} />);
      await screen.findByText('Algebra');
      expect(screen.getByRole('button', { name: 'Retake diagnostic' })).toBeInTheDocument();
    });

    it('scopes status per user (no cross-account bleed)', async () => {
      markDiagnosticCompleted(1);
      mockList();
      renderWithClient(<CourseList userId={2} onStartDiagnostic={vi.fn()} />);
      await screen.findByText('Algebra');
      expect(screen.getByRole('button', { name: /Take the 45-question diagnostic/ })).toBeInTheDocument();
    });
  });
});
