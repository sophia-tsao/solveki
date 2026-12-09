import { test, expect } from '@playwright/test';
import {
  loginAs, newUserPage, createClass, joinClass, createAssignment, answerProblem, answerUntilDone, progress,
} from './fixtures.js';

// The teacher side, and how it meets the student side. Each test logs in a
// teacher (e2e-teacher) on `page` and, where needed, a student (e2e-student)
// in a second browser context with its own session, the way two people on two
// computers would use the app.

const TEACHER = { user: 'teacher', role: 'teacher', firstName: 'Tess', lastName: 'Teach' };
const STUDENT = { user: 'student', role: 'student', firstName: 'Sam', lastName: 'Student' };
// Grade 1 addition: whole-number answers, one plain answer box.
const TOPIC = 'Addition of two numbers';

test.describe('teacher', () => {
  let student;

  test.beforeEach(async ({ page, browser, baseURL }) => {
    await loginAs(page, TEACHER);
    student = await newUserPage(browser, baseURL, STUDENT);
  });

  test.afterEach(async () => {
    await student?.ctx.close();
  });

  test('creates a class that a student joins with its code, then removes them', async ({ page }) => {
    await page.goto('/#/classes');
    await expect(page.getByRole('heading', { name: 'No classes yet' })).toBeVisible();
    await page.getByLabel('New class name').fill('Period 1');
    await page.getByRole('button', { name: 'Create class' }).click();
    const card = page.locator('.class-card', { hasText: 'Period 1' });
    await expect(card).toContainText('0 students');
    const code = (await card.locator('.teacher-code').textContent()).trim();
    expect(code).toMatch(/^[A-Z0-9]{4,12}$/);

    // The student joins on their Classes page and sees the teacher's name.
    const s = student.page;
    await s.goto('/#/student-classes');
    await expect(s.getByText("You haven't joined any classes yet.")).toBeVisible();
    await s.getByPlaceholder('Enter class code').fill(code);
    await s.getByRole('button', { name: 'Join', exact: true }).click();
    await expect(s.getByText('Joined "Period 1"')).toBeVisible();
    await expect(s.locator('.student-classes-item')).toContainText('Period 1');
    await expect(s.locator('.student-classes-item')).toContainText('Tess Teach');

    // A wrong code is refused with a message, not an error page.
    await s.getByPlaceholder('Enter class code').fill('NOPE00');
    await s.getByRole('button', { name: 'Join', exact: true }).click();
    await expect(s.locator('.student-classes-join-message')).not.toHaveText('Joined "Period 1"');
    await expect(s.locator('.student-classes-item')).toHaveCount(1);

    // The teacher sees the student, by the name they gave, on the roster.
    await page.reload();
    await expect(card).toContainText('1 student');
    await card.click();
    await expect(page.getByRole('heading', { name: 'Period 1' })).toBeVisible();
    await expect(page.getByRole('tab', { name: /Students/ })).toHaveAttribute('aria-selected', 'true');
    const row = page.getByRole('row', { name: /Sam Student/ });
    await expect(row).toBeVisible();

    // Opening the student shows their page.
    await row.getByRole('button', { name: 'Sam Student', exact: true }).click();
    await expect(page).toHaveURL(/#\/student-detail\/\d+/);
    await expect(page.getByRole('heading', { name: 'Sam Student' })).toBeVisible();
    await page.goBack();

    // Removing them empties the roster, and the class leaves their list.
    await page.getByRole('button', { name: 'Actions for Sam Student' }).click();
    await page.getByRole('menuitem', { name: 'Remove from class' }).click();
    await page.getByRole('dialog').getByRole('button', { name: 'Remove student' }).click();
    await expect(page.getByRole('heading', { name: 'No students yet' })).toBeVisible();
    await s.reload();
    await expect(s.getByText("You haven't joined any classes yet.")).toBeVisible();
  });

  test('builds an assignment in the UI that the student completes and the teacher sees', async ({ page }) => {
    const cls = await createClass(page, 'Period 2');
    await joinClass(student.page, cls.join_code);

    // Build it in the assignment builder: one topic, 2 cards, no due date.
    await page.goto('/#/teacher-assignments');
    await page.getByRole('button', { name: '+ New assignment' }).click();
    await expect(page.getByRole('heading', { name: 'New assignment' })).toBeVisible();
    await page.locator('.teacher-field', { hasText: 'Title' }).locator('input').fill('Addition practice');
    await page.getByLabel('Search courses and topics').fill(TOPIC);
    await page.locator('.atp-course-header', { hasText: 'Grade 1' }).click();
    await page.getByRole('checkbox', { name: TOPIC, exact: true }).check();
    await page.getByLabel('Minimum cards').fill('2');
    await page.locator('.ab-class-row', { hasText: 'Period 2' }).getByRole('checkbox').check();
    await page.getByRole('button', { name: 'Save assignment' }).click();
    // Back on the list, which refetches: it can show "No assignments yet" for
    // a moment before the new one arrives.
    await expect(page.getByRole('heading', { name: 'Assignments', exact: true })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Addition practice', exact: true })).toBeVisible();

    // The student finds it under "To do", begins, and answers its cards.
    const s = student.page;
    await s.goto('/#/assignments');
    const item = s.locator('.assignments-item', { hasText: 'Addition practice' });
    await expect(item).toContainText('Period 2');
    await item.getByRole('button', { name: 'Begin' }).click();
    await expect(s).toHaveURL(/#\/math\/\d+/);
    const assignmentId = Number(s.url().match(/#\/math\/(\d+)/)[1]);
    await expect(s.locator('.math-problem-assignment')).toHaveText('Addition practice');
    expect(await answerUntilDone(s, { assignment: assignmentId })).toBeGreaterThanOrEqual(2);

    // Done: the assignment moves to "Done" and offers practice again.
    await s.getByRole('button', { name: 'Back to assignments' }).click();
    const done = s.locator('section', { has: s.getByRole('heading', { name: 'Done' }) });
    await expect(done.locator('.assignments-item', { hasText: 'Addition practice' })).toBeVisible();
    await expect(done.getByRole('button', { name: 'Practice again' })).toBeVisible();

    // Its topic joined the student's selection (and is locked there).
    await s.goto('/#/courses');
    const grade1 = s.locator('.course-bar').filter({ has: s.locator('.course-bar-name', { hasText: /^Grade 1$/ }) });
    await grade1.locator('.course-bar-name').click();
    const topicRow = grade1.locator('.topic-row, li, div').filter({ hasText: TOPIC }).last();
    await expect(topicRow.locator('.topic-checkbox')).toBeChecked();

    // The teacher's report shows the student's finished work.
    await page.getByRole('button', { name: 'Addition practice', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Addition practice' })).toBeVisible();
    const row = page.getByRole('row', { name: /Sam Student/ });
    await expect(row).toContainText(/\d+ of 2 cards/);
    await expect(row).toContainText('100%');
  });

  test('a student can finish a multi-day assignment early with "Finish it now"', async ({ page }) => {
    const cls = await createClass(page, 'Period 3');
    await joinClass(student.page, cls.join_code);
    // Due in 4 days, so today's share is only part of the 8 cards.
    const due = new Date(Date.now() + 4 * 24 * 3600 * 1000);
    due.setHours(23, 0, 0, 0);
    const assignmentId = await createAssignment(page, {
      title: 'Spread out', topics: [TOPIC], deckSize: 8, classId: cls.id, dueAt: due.toISOString(),
    });

    const s = student.page;
    await s.goto('/#/assignments');
    await s.locator('.assignments-item', { hasText: 'Spread out' }).getByRole('button', { name: 'Begin' }).click();
    const today = await answerUntilDone(s, { assignment: assignmentId });
    expect(today).toBeLessThan(8);
    await expect(s.getByText(/You've finished today's \d+ questions? for this assignment/)).toBeVisible();
    await expect(s.getByText(/more questions? (is|are) left/)).toBeVisible();

    // Finishing now brings the rest into today's deck; then it's complete.
    await s.getByRole('button', { name: 'Finish it now' }).click();
    await expect(progress(s)).toBeVisible();
    const rest = await answerUntilDone(s, { assignment: assignmentId });
    expect(today + rest).toBeGreaterThanOrEqual(8);
    await expect(s.getByText(/You've finished all \d+ questions? for today/)).toBeVisible();
    await expect(s.getByRole('button', { name: 'Finish it now' })).toHaveCount(0);
  });

  test('the review deck stays available while an assignment is open', async ({ page }) => {
    const cls = await createClass(page, 'Period 4');
    await joinClass(student.page, cls.join_code);
    await createAssignment(page, { title: 'Open work', topics: [TOPIC], deckSize: 4, classId: cls.id });

    // Review covers the selected topics, assignment's included, and answering
    // there works with the assignment still open.
    const s = student.page;
    await s.goto('/#/review');
    await expect(progress(s)).toHaveAttribute('aria-valuetext', /^Question 1 of \d+$/);
    await expect(s.locator('.math-problem-assignment')).toHaveCount(0);
    const before = await progress(s).getAttribute('aria-valuetext');
    await answerProblem(s, { review: true });
    await expect(progress(s)).not.toHaveAttribute('aria-valuetext', before);
  });

  test('teacher pages load with a class, a student and an assignment', async ({ page }) => {
    const cls = await createClass(page, 'Period 5');
    await joinClass(student.page, cls.join_code);
    await createAssignment(page, { title: 'Overview work', topics: [TOPIC], deckSize: 3, classId: cls.id });

    // The header is the teacher's, not the student's.
    await page.goto('/');
    await expect(page).toHaveURL(/#\/teacher-overview/);
    for (const name of ['Overview', 'Classes', 'Assignments', 'Guide', 'Settings']) {
      await expect(page.getByRole('navigation').getByRole('button', { name, exact: true })).toBeVisible();
    }
    await expect(page.getByRole('button', { name: 'Review', exact: true })).toHaveCount(0);

    // Each page renders without an error message.
    const errors = page.locator('.teacher-error, .dash-error');
    await page.getByRole('button', { name: 'Guide', exact: true }).click();
    await expect(page).toHaveURL(/#\/teacher-guide/);
    await page.getByRole('button', { name: 'Classes', exact: true }).click();
    await page.locator('.class-card', { hasText: 'Period 5' }).click();
    for (const tab of ['Progress', 'Assignments', 'Settings', 'Students']) {
      await page.getByRole('tab', { name: new RegExp(`^${tab}`) }).click();
      await expect(page.getByRole('tab', { name: new RegExp(`^${tab}`) })).toHaveAttribute('aria-selected', 'true');
    }
    await expect(page.getByRole('row', { name: /Sam Student/ })).toBeVisible();
    await page.getByRole('tab', { name: /^Assignments/ }).click();
    await expect(page.getByRole('button', { name: 'Overview work', exact: true })).toBeVisible();
    await expect(errors).toHaveCount(0);

    // A reload keeps a teacher on their deep-linked page.
    await page.getByRole('tab', { name: /^Students/ }).click();
    await page.getByRole('row', { name: /Sam Student/ }).getByRole('button', { name: 'Sam Student', exact: true }).click();
    await expect(page).toHaveURL(/#\/student-detail\/\d+/);
    await page.reload();
    await expect(page).toHaveURL(/#\/student-detail\/\d+/);
    await expect(page.getByRole('heading', { name: 'Sam Student' })).toBeVisible();

    // Students can't open teacher pages: they're sent to their own home.
    await student.page.goto('/#/classes');
    await expect(student.page).toHaveURL(/#\/review/);
  });
});
