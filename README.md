# Solveki

Solveki is a math practice web app. It serves an endless deck of auto-generated
math problems organized into courses and topics, checks answers, and lets each
signed-in user pick which topics they want to practice. Courses run from Grade 1
to AP Calculus, plus **SAT Math** and **ACT Math** test-prep courses that
reuse the curriculum's topics, grouped into each exam's content areas, so a
topic shared by two courses has one practice history. Everyone chooses a role
once at sign-up — **student** or **teacher** — which decides what they see.

Practice is scheduled with spaced repetition: each answer grades the underlying
topic on the SM-2 algorithm, and the daily deck surfaces topics in due order and
gives more of the deck to the topics that are due, so struggled-with topics come
back soon and take up more of your session while mastered ones resurface less
often. Each card has a **Watch Video** link to a video that teaches its topic (a
Khan Academy video wherever one exists), shown on the question and again after
a wrong answer. Admins can change any topic's video from the Django admin.

Answers are typed as textbook math: the answer box is a
[MathLive](https://mathlive.io) field where "/" stacks a fraction, "^" raises
an exponent and `sqrt`, `pi` or `>=` draw their symbols, with a button row for
the same. Every correct spelling of an answer is accepted (equivalent forms,
answers truncated instead of rounded, and exact values such as `sqrt(2)/2` on
unit-circle cards, which must be simplified), and answers that come from a
fixed set of words are dropdowns. Trig cards that can use either unit have a
**degrees / radians** switch, remembered for later cards. Hovering or clicking
a topic in the course picker (or the teacher's assignment builder) previews a
freshly generated example problem with its answer and worked steps.

A progress dashboard shows each selected topic's SM-2 state (ease, interval,
repetitions, due date), what's coming up in the next deck, and a per-day
practice calendar that marks each day as completed, partial, or unpracticed. New
students can skip manual topic-picking with a ~45-question **diagnostic**: two
profile questions plus generated problems spread across the units of their current
course and the two courses before it estimate mastery per unit and topic, surface
weak spots, and pick starting topics with a pre-seeded review schedule.

Teachers get a separate side of the app: create **classes** that students join
with a code, author **assignments** (a set of topics plus the fewest cards to
answer on them), and assign them to classes with due dates. Assigning it adds
its topics to each enrolled student's own practice (and to anyone who joins the
class later), and each assignment gets its own daily deck for the student
carrying its cards until the due date, opened from the student's
**Assignments** page, so assignment work is graded and scheduled by the same
SM-2 engine as normal practice. Every assignment's deck is a mix: its own topics, plus reviews of
the topics that teacher assigned the student before, as SM-2 brings them due.
Students who get the topics right finish at the teacher's count;
students who struggle get extra practice, up to 1.5 times as many cards.

Separately from assignments, students have a **Review** page, their home
page: a daily deck over every topic they've selected, including ones no
teacher assigned. It's always available, whatever is assigned. Answers there
feed the same SM-2 schedule and still count toward any open assignment on the
topic. There's no separate Practice page: students review from Review and do
assignments from Assignments.
Teachers track progress from an overview that leads with what needs them
(this week's numbers against a weekly goal, a ranked list of overdue, quiet or
struggling students and trouble-spot topics, and what's due soon), a class page
with a students × topics progress grid, a per-assignment report with status
counters that filter each student's completion, accuracy and proficiency on
the assigned topics, and a per-student view of their SM-2 progress, assignment
history and how they compare with their class. When several of a student's
correct answers in a day came right after they left the page or opened a
browser side panel (such as Google Lens), the teacher sees a "Worth a
check-in" note: a prompt to talk, never a finding, and the student is never
told. See [DESIGN.md](DESIGN.md#unusual-activity-check-ins).

Problems are produced by Solveki's own generators under
`backend/myapp/generators/`: one per topic, each returning a problem, an answer
a student can type, and a step-by-step solution shown after two missed attempts.
They started from (and still override, by name) the
[mathgenerator](https://github.com/lukew3/mathgenerator) library, which remains
a pip dependency as a fallback.

## Repository structure

```
solveki/
├── backend/     Django JSON API (problem generation, decks, auth, settings)
│   ├── config/          Django project (settings, URLs, WSGI/ASGI)
│   └── myapp/           App: models, views, generators, migrations, seed commands
├── frontend/    React + Vite single-page app (unit tests + Playwright e2e)
├── bruno/       Bruno API collection for exercising the backend
├── docs/        Reference docs: Khan Academy video catalog, coverage gaps, crawl scripts
└── .github/     CI workflows
```

See [DESIGN.md](DESIGN.md) for the architecture, including the generator system.

## Prerequisites

- Python 3.11+
- Node.js 20+
- A Google OAuth client ID (sign-in uses Google)

## Getting started

### Backend (Django, port 8000)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .                   # installs deps from pyproject.toml
python manage.py migrate
python manage.py seed_topics       # load topics and their default "Learn more" videos
python manage.py seed_courses      # create courses and link the topics to them
python manage.py runserver
```

### Editing topic videos

Each topic's "Learn more" link is stored in the database and edited in the
Django admin. Create an admin account with `python manage.py createsuperuser`,
open `http://localhost:8000/admin/`, go to **Topics**, and change the link in
the list or on the topic's page. Any URL works. Leave it blank to hide the
link.

Rerunning `seed_topics` never overwrites a link you've set: it only fills
links that are blank. The defaults live in
[backend/myapp/learn_more.py](backend/myapp/learn_more.py), so changing one
there only affects new topics, or topics whose link you've cleared.

Configuration is read from environment variables or a `backend/.env` file
(git-ignored). At minimum turn on debug mode and set the Google OAuth client ID:

```
DEBUG=1
GOOGLE_OAUTH_CLIENT_ID=your-client-id.apps.googleusercontent.com
```

`DEBUG` is off unless set. With it off, the server refuses to start unless
`SECRET_KEY`, `IDENTITY_PEPPER` and `NAME_KMS_KEY` are all set, so production
must set all three (and leave `DEBUG` unset). `IDENTITY_PEPPER` keys the hashes
that replace Google IDs and emails, and `NAME_KMS_KEY` is the Cloud KMS key that
protects students' encrypted names. In production `SECRET_KEY` and
`IDENTITY_PEPPER` come from Secret Manager. With `DEBUG` on, both privacy keys
fall back to values derived from `SECRET_KEY`. See "Student privacy" in
[DESIGN.md](DESIGN.md).

### Frontend (React + Vite, port 5173)

```bash
cd frontend
npm install
npm run dev
```

Set the backend URL and Google OAuth client ID in `frontend/.env`:

```
VITE_API_URL=http://localhost:8000
VITE_GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
```

The Vite dev server (`:5173`) talks to Django (`:8000`) with credentialed
requests, so the backend allows that origin via CORS.

## API

The backend exposes a small JSON API under the app's URLs, including:

- `GET /auth/me/`, `POST /auth/google/`, `POST /auth/logout/`,
  `DELETE /auth/delete/` — authentication and account deletion
- `GET /deck/`, `POST /deck/advance/` — the daily practice deck; each card
  includes its topic name and "Learn more" link, but not its solution. Advancing
  may report an answer outcome that updates the topic's spaced-repetition
  schedule. `?assignment=<id>` picks an assignment's deck (its topics mixed
  with reviews of the teacher's earlier assignments) and `?review=1` the review
  deck (every selected topic); the app always sends one of them. Without
  either, one open assignment opens its deck, several return a list to choose
  from, and none opens the review deck. Each advance also carries the card's
  raw page-focus measurements, which feed the teacher's check-in notes.
- `POST /deck/angle-unit/` — switch the current card (and later ones) between
  degrees and radians
- `POST /deck/check/` — grade an answer to the current card on the server; the
  solution is only returned once the card's attempts run out
- `GET /dashboard/` — selected/upcoming topics with their SM-2 state
- `GET /practice-calendar/` — per-day practice status for a calendar month
- `GET /courses/`, `GET /courses/<id>/topics`, `PATCH /courses/<id>/select`,
  `GET /topics/`, `PATCH /topics/<id>/select` — course/topic browsing and selection
- `GET /topics/<id>/example/` — a freshly generated example problem for a topic,
  with its answer and steps (never stored, so sending the solution is safe)
- `GET|PATCH /settings/`, `POST /settings/role/` — user settings and the one-time
  role choice (student/teacher)
- `GET /diagnostic/config/`, `POST /diagnostic/start/`, `POST /diagnostic/submit/`
  — the onboarding diagnostic (infers level, then selects and seeds topics)
- **Teacher — classes:** `GET|POST /classes/`, `GET|PATCH|DELETE /classes/<id>/`,
  `GET /classes/<id>/students/`, `DELETE /classes/<id>/students/<sid>/`,
  `GET /classes/<id>/progress/` (students × topics grid)
- **Teacher — assignments:** `GET|POST /assignments/`,
  `GET|PATCH|DELETE /assignments/<id>/`, `POST /assignments/<id>/assign/`,
  `GET /assignments/<id>/results/`, `POST /assignments/<id>/duplicate/`
- **Teacher — analytics:** `GET /teacher/overview/`, `GET /teacher/overview/summary/`
  (KPIs, needs attention, due soon), `GET /teacher/overview/focus/`,
  `GET /teacher/proficiency-history/`, `GET /teacher/students/<sid>/`
- **Student — classes & assignments:** `POST /classes/join/`, `GET /classes/mine/`,
  `GET /assignments/mine/`, `POST /assignments/<id>/play/` (builds the
  assignment's deck for today and routes the student to it)

See [backend/myapp/urls.py](backend/myapp/urls.py) for the full list. The
[bruno/](bruno/) collection contains ready-to-run requests against these
endpoints.

## Testing

- **Backend unit tests:** `cd backend && python manage.py test` (needs
  Postgres; see below). Deck behaviour lives in `test_deck.py`,
  `test_srs_integration.py`, `test_classes_assignments.py` (assignment decks,
  their review mix, and the review deck) and `test_deck_simulation.py`
  (the scheduling constraints over simulated weeks).
- **Frontend unit tests (Vitest):** `cd frontend && npm test`.
  `MathProblem.test.jsx` covers the deck UI (the review deck and assignment
  decks); `App.test.jsx` the routing (Review as the student home page,
  assignment decks opened from Assignments).
- **End-to-end tests (Playwright):** see below.

The backend models use `CharField`s without `max_length`, which SQLite rejects,
so point `DATABASE_URL` at Postgres before running the backend tests.

### End-to-end tests

Playwright specs in [frontend/e2e/](frontend/e2e/) drive a real browser through
the full stack — the built React SPA against a live Django API — covering the
login gate, course/topic selection, the daily deck flow, and settings.

Because sign-in is Google-OAuth-only (which can't run headless), the suite
authenticates through a **test-only** endpoint, `POST /auth/test-login/`. It
logs in a fixed test user and is gated behind the `ENABLE_TEST_LOGIN` setting:
it returns **404 unless `ENABLE_TEST_LOGIN=1`**, so it can never be reached in a
normal or production run. Each call also resets that user's practice state
(selections, deck, settings) so tests start from a clean slate.

Run locally:

```bash
# 1. Backend with the test-login endpoint enabled (after migrate + seed).
cd backend
ENABLE_TEST_LOGIN=1 python manage.py runserver 8000

# 2. In another terminal: run the E2E suite. Playwright builds and serves the
#    SPA on :5173 itself (the origin the backend's CORS allows).
cd frontend
npm run test:e2e            # headless
npm run test:e2e:ui         # interactive UI mode for debugging
npx playwright show-report  # open the HTML report after a run
```

The suite runs on every push via
[.github/workflows/e2e-tests.yml](.github/workflows/e2e-tests.yml).

## Branches and releases

New work goes to the `staging` branch first. Every push to any branch runs the
backend, frontend and E2E workflows (each limited by a `paths` filter), and
the backend workflow also runs main's tests against the branch's migrated
schema, so a migration that would break the code still in production fails
CI. A push to `staging` deploys the staging frontend, and
[staging-idle-check.yml](.github/workflows/staging-idle-check.yml) lets the
staging backend sit idle past Neon's suspend before requiring every request to
succeed. Once staging works, a pull request promotes `staging` to `main`.
Branch protection on `main` requires
[promotion-gate.yml](.github/workflows/promotion-gate.yml)'s `from-staging`
check, which fails any pull request into `main` that doesn't come from this
repo's `staging`. See [DESIGN.md](DESIGN.md#build-and-deploy-mechanics) for
how a release reaches production.
