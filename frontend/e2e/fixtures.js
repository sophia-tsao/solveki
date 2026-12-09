import { expect } from '@playwright/test';

const API_URL = process.env.E2E_API_URL || 'http://localhost:8000';

// The runner's local calendar day (YYYY-MM-DD). Deck-touching endpoints take
// this as ?today= so the backend resets on the user's local day rather than the
// server's UTC day. Fixtures send the same value the app does (auth.localDay)
// so fixture setup and the UI agree on which day's deck they're acting on.
function localDay() {
  return new Date().toLocaleDateString('en-CA');
}

// All helpers issue requests through `page.request`, which shares the browser
// context's cookie jar. This matters because Django rotates the session key on
// every login: a request made through a separate context would strand the
// browser on the old cookie. Going through page.request keeps the browser's
// session in sync (and lets these calls reuse the page's existing session).

// Log in as an E2E user with a clean slate and refresh the session. Call in
// beforeEach so each test starts from a known state regardless of ordering:
// the backend deletes and recreates the user, so nothing an earlier test did
// (selections, decks, SM-2 reviews, classes) survives.
//
// `user` names the account (e2e-<user>), so a test can drive a teacher and a
// student side by side, each in its own browser context. `role` is "student",
// "teacher", or "none" (a new user who still has to pick a role).
export async function loginAs(page, { user = 'user', role = 'student', firstName, lastName } = {}) {
  const res = await page.request.post(`${API_URL}/auth/test-login/`, {
    data: { user, role, first_name: firstName ?? 'E2E', last_name: lastName ?? 'User' },
  });
  if (!res.ok()) {
    throw new Error(`test login as ${user} failed (${res.status()})`);
  }
  return (await res.json()).user;
}

// The default student, reset to a clean slate.
export async function resetUser(page) {
  return loginAs(page);
}

// A second, separately logged-in browser (its own cookie jar) for multi-user
// tests. Close it with `await ctx.close()`.
// `baseURL` is the test's `baseURL` fixture: a context made by hand doesn't
// inherit the config's `use` options.
export async function newUserPage(browser, baseURL, login) {
  const ctx = await browser.newContext({ baseURL, storageState: { cookies: [], origins: [] } });
  const page = await ctx.newPage();
  const user = await loginAs(page, login);
  return { ctx, page, user };
}

export { API_URL, localDay };

// Select every topic in the first course via the API, so deck tests don't
// depend on the courses UI. Returns the selected topics ({ id, topic_name, ... }).
export async function selectFirstCourse(page) {
  const coursesRes = await page.request.get(`${API_URL}/courses/`);
  const { courses } = await coursesRes.json();
  const courseId = courses[0].id;
  await page.request.patch(`${API_URL}/courses/${courseId}/select?today=${localDay()}`, {
    data: { is_selected: true },
  });
  const topicsRes = await page.request.get(`${API_URL}/courses/${courseId}/topics`);
  const { topics } = await topicsRes.json();
  return topics;
}

// Set the user's questions-per-day via the API. Handy for making the deck
// short enough to complete within a test.
export async function setQuestionsPerDay(page, count) {
  await page.request.patch(`${API_URL}/settings/?today=${localDay()}`, {
    data: { questions_per_day: count },
  });
}

// Answer the currently-shown problem: types its solution, or a deliberately
// wrong answer when `correct` is false. The deck payload never carries the
// solution, so it comes from the E2E-only /deck/test-solution/ endpoint (404
// unless ENABLE_TEST_LOGIN, like test-login). `assignment` (an id) answers that
// assignment's deck; `review` answers the review deck while assignments are
// open. With neither, it's the deck the backend picks: the one open
// assignment's, or the review deck.
export async function answerProblem(page, { correct = true, assignment, review = false } = {}) {
  let value = 'definitely-wrong'; // non-numeric, so never equal to a solution
  if (correct) {
    const scope = assignment ? `&assignment=${assignment}` : review ? '&review=1' : '';
    const res = await page.request.get(`${API_URL}/deck/test-solution/?today=${localDay()}${scope}`);
    if (!res.ok()) throw new Error(`test-solution failed (${res.status()})`);
    ({ solution: value } = await res.json());
  }
  await fillAndSubmit(page, value);
}

// Fill the answer box and click Submit once the app has taken the answer.
//
// Right after a card renders, the box can still be the plain <input> that
// stands in while MathLive downloads, or a <math-field> whose input listener
// isn't attached yet; an answer filled in that moment never reaches React and
// Submit stays disabled (this flaked in CI). So retry the fill, re-finding the
// box each time, until Submit is enabled.
export async function fillAndSubmit(page, value) {
  // Not the assignment deck's "Finish it now", which shares the class.
  const submit = page.locator('.math-problem-submit:not(.math-problem-finish-now)');
  await expect(async () => {
    await fillAnswer(page.locator('.math-problem-input').first(), value);
    await expect(submit).toBeEnabled({ timeout: 1000 });
  }).toPass({ timeout: 15_000 });
  await submit.click();
}

// Put `value` in the answer box. A plain <input> (or the dropdown's <select>)
// takes it directly. The MathLive <math-field> is filled the way an edit would:
// set its content and fire `input`, which MathAnswerField turns into the
// submitted text. Plain answers such as "6*sqrt(2)" or "x >= 5" pass through
// that conversion unchanged.
export async function fillAnswer(input, value) {
  const tag = await input.evaluate((el) => el.tagName.toLowerCase());
  if (tag !== 'math-field') {
    await input.fill(value);
    return;
  }
  await input.evaluate((el, v) => {
    el.value = v;
    el.dispatchEvent(new Event('input', { bubbles: true }));
  }, value);
}

// ---- API setup for teacher/student tests -------------------------------
// Setup that isn't what a test is about goes through the API, so each test
// drives only the UI it checks.

async function api(page, method, path, data) {
  const res = await page.request.fetch(`${API_URL}${path}`, { method, data });
  if (!res.ok()) throw new Error(`${method} ${path} failed (${res.status()}): ${await res.text()}`);
  return res.json();
}

// A class owned by the teacher logged in on `page`: { id, name, join_code }.
export function createClass(page, name) {
  return api(page, 'POST', '/classes/', { name });
}

export function joinClass(page, code) {
  return api(page, 'POST', '/classes/join/', { code });
}

// A seeded topic's id, looked up by its exact name.
export async function topicId(page, name) {
  const { topics } = await api(page, 'GET', '/topics/');
  const topic = topics.find((t) => t.topic_name === name);
  if (!topic) throw new Error(`No seeded topic named "${name}"`);
  return topic.id;
}

// An assignment on the named topics, assigned to `classId`, due `dueAt` (an
// ISO timestamp, or null for no due date). Returns its id.
export async function createAssignment(page, { title, topics, deckSize, classId, dueAt = null }) {
  const ids = await Promise.all(topics.map((name) => topicId(page, name)));
  const { id } = await api(page, 'POST', '/assignments/', {
    title,
    description: '',
    deck_size: deckSize,
    allow_late: true,
    topics: ids.map((topic_id) => ({ topic_id })),
  });
  await api(page, 'POST', `/assignments/${id}/assign/`, { classes: [{ class_id: classId, due_at: dueAt }] });
  return id;
}

// The deck's progress bar; it shows no text, so tests read its accessible value
// ("Question 2 of 5").
export const progress = (page) => page.getByRole('progressbar', { name: "Today's practice" });

// Answer every card correctly until the deck's completion screen shows. Waits
// for each answer to move the deck on before fetching the next solution, so
// the solution always belongs to the card on screen. Returns the number of
// cards answered.
export async function answerUntilDone(page, { assignment, review, max = 40 } = {}) {
  const done = page.getByText(/You've finished (all|today's) \d+ question/);
  for (let answered = 0; answered < max; answered++) {
    await expect(progress(page).or(done)).toBeVisible();
    if (await done.isVisible()) return answered;
    const before = await progress(page).getAttribute('aria-valuetext');
    await answerProblem(page, { assignment, review });
    await expect(async () => {
      const moved = (await done.isVisible())
        || (await progress(page).getAttribute('aria-valuetext', { timeout: 500 })) !== before;
      expect(moved).toBe(true);
    }).toPass();
  }
  throw new Error(`Deck not finished after ${max} cards`);
}
