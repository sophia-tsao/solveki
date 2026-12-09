import { test, expect } from '@playwright/test';
import {
  loginAs, resetUser, selectFirstCourse, setQuestionsPerDay, answerProblem, progress,
  localDay, API_URL,
} from './fixtures.js';

// Student features beyond the daily deck: onboarding, the dashboard and its
// practice calendar, the diagnostic, and topic examples.

test.describe('onboarding', () => {
  for (const { role, card, landing, nav, page: pageMarker } of [
    // New students start by picking a course; new teachers on the guide.
    { role: 'student', card: "I'm a student", landing: /#\/courses$/, nav: 'Review', page: '.course-bar' },
    { role: 'teacher', card: "I'm a teacher", landing: /#\/teacher-guide$/, nav: 'Overview', page: '.teacher-page, .tg-page, main' },
  ]) {
    test(`a new user picks "${role}", gives a name and lands in that app`, async ({ page }) => {
      await loginAs(page, { user: 'newcomer', role: 'none' });
      await page.goto('/');
      await expect(page.getByText('How will you be using Solveki?')).toBeVisible();
      await page.getByRole('button', { name: new RegExp(card) }).click();

      // Both names are required.
      const continueButton = page.getByRole('button', { name: 'Continue' });
      await page.getByLabel('First name').fill('Nova');
      await expect(continueButton).toBeDisabled();
      await page.getByLabel('Last name').fill('Newton');
      // The URL already holds a default page before the role is chosen, so
      // wait for the save before checking where the user was sent.
      const saved = page.waitForResponse((res) => res.url().includes('/settings/role/'));
      await continueButton.click();
      expect((await saved).ok()).toBe(true);

      await expect(page).toHaveURL(landing);
      await expect(page.locator(pageMarker).first()).toBeVisible();
      await expect(page.getByRole('navigation').getByRole('button', { name: nav, exact: true })).toBeVisible();

      // The role is locked in: a reload doesn't bring the picker back.
      await page.reload();
      await expect(page.getByRole('navigation').getByRole('button', { name: nav, exact: true })).toBeVisible();
      await expect(page.getByText('How will you be using Solveki?')).toHaveCount(0);
    });
  }
});

test.describe('dashboard', () => {
  test.beforeEach(async ({ page }) => {
    await resetUser(page);
  });

  test('is empty before any practice', async ({ page }) => {
    await page.goto('/#/dashboard');
    await expect(page.getByRole('heading', { name: 'Your progress' })).toBeVisible();
    await expect(page.locator('.dash-card')).toHaveCount(0);
    await expect(page.locator('.cal-today')).toHaveAttribute('title', `${localDay()}: not practiced`);
  });

  test("shows the selected topics and today's practice on the calendar", async ({ page }) => {
    const topics = await selectFirstCourse(page);
    await setQuestionsPerDay(page, 3);
    await page.goto('/#/review');
    await expect(progress(page)).toHaveAttribute('aria-valuetext', /^Question 1 of /);
    await answerProblem(page);
    await expect(progress(page)).toHaveAttribute('aria-valuetext', /^Question 2 of /);

    await page.getByRole('navigation').getByRole('button', { name: 'Dashboard' }).click();
    // Every selected topic is on the dashboard (some behind "Show N more"; a
    // topic can also show again under what's coming up).
    // The dashboard loads (and can re-render) after the page shows, so expand
    // whatever is collapsed and look again until every topic is there.
    await expect(async () => {
      for (const more of await page.getByRole('button', { name: /^Show \d+ more$/ }).all()) await more.click();
      for (const { topic_name: name } of topics) {
        await expect(page.locator('.dash-card-name').getByText(name, { exact: true }).first())
          .toBeVisible({ timeout: 500 });
      }
    }).toPass();
    // One card of the day answered: partly practiced.
    await expect(page.locator('.cal-today')).toHaveAttribute('title', `${localDay()}: partial`);
  });
});

test.describe('diagnostic', () => {
  test.beforeEach(async ({ page }) => {
    await resetUser(page);
  });

  test('profiles the student, grades a right, a wrong and a skip, and selects topics', async ({ page }) => {
    await page.goto('/#/courses');
    await page.getByRole('button', { name: /Take the 45-question diagnostic/ }).click();
    await expect(page.getByRole('heading', { name: 'Diagnostic' })).toBeVisible();

    await page.getByLabel(/What math course are you currently taking/).selectOption({ label: 'Grade 3' });
    await page.getByRole('button', { name: 'Next' }).click();
    const unit = page.getByLabel(/Which unit are you currently learning/);
    await unit.selectOption({ index: 1 });

    // The problems (and their answers: the diagnostic grades in the browser)
    // come from /diagnostic/start/.
    const started = page.waitForResponse((res) => res.url().includes('/diagnostic/start/'));
    await page.getByRole('button', { name: 'Start problems' }).click();
    const { problems } = await (await started).json();
    expect(problems.length).toBeGreaterThan(3);

    const card = page.locator('.diagnostic-card');
    const answer = async (value) => {
      const box = card.getByLabel('Your answer');
      if ((await box.evaluate((el) => el.tagName)) === 'SELECT') await box.selectOption(value);
      else await box.fill(value);
      await card.locator('.math-problem-submit').click();
    };

    // 1: right first time.
    await expect(card.locator('.diagnostic-attempt')).toHaveText(/Attempt 1 of/);
    await answer(problems[0].solution);
    // 2: wrong twice, so the answer is shown, then accepted as a miss.
    await expect(card.locator('.diagnostic-attempt')).toHaveText(/Attempt 1 of/);
    const wrong = problems[1].choices?.find((c) => c !== problems[1].solution) ?? '-987654';
    await answer(wrong);
    await expect(card.locator('.diagnostic-attempt')).toHaveText(/Attempt 2 of/);
    await answer(wrong);
    await expect(page.getByText(`The answer was ${problems[1].solution}.`)).toBeVisible();
    await page.getByRole('button', { name: 'Continue' }).click();
    // The rest: not learned yet.
    for (let i = 2; i < problems.length; i++) {
      await page.getByRole('button', { name: "I haven't learned this yet" }).click();
    }

    await expect(page.getByRole('heading', { name: "You're all set!" })).toBeVisible();
    await expect(page.getByText(/We selected \d+ topics? for you to review/)).toBeVisible();

    // The run is remembered: the Courses page now offers a retake, and the
    // selected topics feed the review deck.
    await page.getByRole('button', { name: 'Start practicing' }).click();
    await expect(page).toHaveURL(/#\/review/);
    await expect(progress(page)).toHaveAttribute('aria-valuetext', /^Question 1 of \d+$/);
    await page.getByRole('navigation').getByRole('button', { name: 'Available Courses' }).click();
    await expect(page.getByRole('button', { name: 'Retake diagnostic' })).toBeVisible();
  });

  test('can be left and resumed where it stopped', async ({ page }) => {
    await page.goto('/#/diagnostic');
    await page.getByLabel(/What math course are you currently taking/).selectOption({ label: 'Grade 2' });
    await page.getByRole('button', { name: 'Next' }).click();
    await page.getByLabel(/Which unit are you currently learning/).selectOption({ index: 1 });
    await page.getByRole('button', { name: 'Start problems' }).click();
    await page.getByRole('button', { name: "I haven't learned this yet" }).click();
    const second = await page.locator('.diagnostic-problem').textContent();

    await page.getByRole('button', { name: 'Exit diagnostic' }).click();
    await expect(page).toHaveURL(/#\/courses/);
    await page.getByRole('button', { name: 'Resume diagnostic' }).click();
    await expect(page.locator('.diagnostic-problem')).toHaveText(second);
  });
});

test.describe('topic examples', () => {
  test('clicking a topic shows an example problem without selecting it', async ({ page }) => {
    await resetUser(page);
    await page.goto('/#/courses');
    const grade1 = page.locator('.course-bar').filter({ has: page.locator('.course-bar-name', { hasText: /^Grade 1$/ }) });
    await grade1.locator('.course-bar-name').click();
    await grade1.getByRole('button', { name: 'Addition of two numbers' }).click();

    const example = page.getByRole('dialog', { name: 'Example problem: Addition of two numbers' });
    await expect(example.locator('.topic-example-problem')).not.toBeEmpty();
    await expect(example.locator('.topic-example-answer')).toContainText('Answer:');
    await page.keyboard.press('Escape');
    await expect(example).toHaveCount(0);

    // Looking isn't choosing: the topic stays unselected, and the course stays open.
    await expect(grade1.locator('.topic-name').first()).toBeVisible();
    const res = await page.request.get(`${API_URL}/topics/`);
    const { topics } = await res.json();
    expect(topics.find((t) => t.topic_name === 'Addition of two numbers').selection_status).toBe('unselected');
  });
});
