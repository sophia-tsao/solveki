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

// Reset the shared E2E user to a clean slate (no selections, no deck, default
// settings) and refresh the session. Call in beforeEach so each test starts
// from a known state regardless of ordering — the whole suite shares one
// backend user, so the database can't isolate tests on its own.
export async function resetUser(page) {
  const res = await page.request.post(`${API_URL}/auth/test-login/`);
  if (!res.ok()) {
    throw new Error(`resetUser failed (${res.status()})`);
  }
}

// Select every topic in the first course via the API, so deck tests don't
// depend on the courses UI. Returns the number of topics selected.
export async function selectFirstCourse(page) {
  const coursesRes = await page.request.get(`${API_URL}/courses/`);
  const { courses } = await coursesRes.json();
  const courseId = courses[0].id;
  await page.request.patch(`${API_URL}/courses/${courseId}/select?today=${localDay()}`, {
    data: { is_selected: true },
  });
  const topicsRes = await page.request.get(`${API_URL}/courses/${courseId}/topics`);
  const { topics } = await topicsRes.json();
  return topics.length;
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
// unless ENABLE_TEST_LOGIN, like test-login).
export async function answerProblem(page, { correct = true } = {}) {
  const input = page.locator('.math-problem-input');
  let value = 'definitely-wrong'; // non-numeric, so never equal to a solution
  if (correct) {
    const res = await page.request.get(`${API_URL}/deck/test-solution/?today=${localDay()}`);
    if (!res.ok()) throw new Error(`test-solution failed (${res.status()})`);
    ({ solution: value } = await res.json());
  }
  await fillAnswer(input, value);
  await page.locator('.math-problem-submit').click();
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
