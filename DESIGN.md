# Solveki — Design

Solveki is a math-practice web app. A Django JSON API backend serves generated
math problems to a React single-page frontend. Users sign in with Google, pick
course topics, and work through a daily deck of problems. A Bruno collection
documents the API for manual QA.

Every user chooses a **role** once at sign-up — *student* or *teacher* — which
decides which half of the app they see. Students practice, take a diagnostic to
onboard, complete teacher assignments, and review all their topics on a
separate Review deck; teachers create classes, author
assignments, and track student progress. See [Roles, classes, and
assignments](#roles-classes-and-assignments).

## Architecture

```mermaid
%%{init: {"themeVariables": {"fontSize": "32px"}, "flowchart": {"wrappingWidth": 600, "nodeSpacing": 40, "subGraphTitleMargin": {"top": 8, "bottom": 16}}}}%%
flowchart TB
    subgraph Frame[" "]
        direction TB

        subgraph Ext["External#nbsp;services"]
            GIS["Google Identity Services<br/>Sign in with Google"]
            CDN["Vercel<br/>static SPA build"]
            KA["Khan Academy / YouTube<br/>lesson videos"]
        end

        SPA["<b>Browser · React 19 SPA</b><br/>role-keyed pages · KaTeX · answer box"]

        subgraph CR["Cloud#nbsp;Run#nbsp;·#nbsp;Django#nbsp;6"]
            MW["Middleware<br/>CORS · sessions · CSRF · request log"]
            subgraph Views["Views#nbsp;·#nbsp;JSON#nbsp;endpoints"]
                direction TB
                VStudent["Student<br/>deck · dashboard<br/>courses · diagnostic"]
                VTeacher["Teacher<br/>classes · assignments<br/>overview · insights"]
                VAuth["Account<br/>auth · settings"]
                Admin["Django admin"]
            end
            subgraph Core["Domain#nbsp;modules"]
                direction TB
                GEN["generators/<br/>problems + steps"]
                ANS["answers.py<br/>answer matching"]
                SRS["srs.py<br/>SM-2 scheduling"]
                PRAC["practice.py<br/>deck sizing"]
                PRIV["privacy.py<br/>hashed IDs · sealed names"]
            end
            ORM["models.py · Django ORM"]
        end

        subgraph Data["Data#nbsp;and#nbsp;secrets"]
            DB[("Neon Postgres")]
            SM["Secret Manager<br/>identity pepper"]
            KMS["Cloud KMS<br/>name data key"]
            LOG["Cloud Logging<br/>audit bucket"]
        end

        CDN -- "#nbsp;serves#nbsp;app#nbsp;" --> SPA
        GIS -- "#nbsp;ID#nbsp;token#nbsp;" --> SPA
        KA -. "#nbsp;Watch#nbsp;Video#nbsp;links#nbsp;" .-> SPA
        SPA == "#nbsp;JSON#nbsp;+#nbsp;session#nbsp;cookie#nbsp;" ==> MW
        MW --> Views
        Views --> Core
        Views --> ORM
        Core ~~~ ORM
        ORM -- "#nbsp;TLS#nbsp;" --> DB
        PRIV -.-> SM
        PRIV -.-> KMS
        PRIV -.-> LOG
    end

    classDef ext fill:#f1f3f5,stroke:#868e96,color:#212529
    classDef app fill:#e7f0ff,stroke:#4263eb,color:#1c2b6b
    classDef data fill:#fff4e6,stroke:#e8590c,color:#5c2b00
    class GIS,CDN,KA ext
    class SPA,MW,VStudent,VTeacher,VAuth,Admin,GEN,ANS,SRS,PRAC,PRIV,ORM app
    class DB,SM,KMS,LOG data

    style Frame fill:#ffffff,stroke:#ffffff
    style Ext fill:#ffffff,stroke:#adb5bd
    style CR fill:#ffffff,stroke:#4263eb
    style Views fill:#f8f9fa,stroke:#adb5bd
    style Core fill:#f8f9fa,stroke:#adb5bd
    style Data fill:#ffffff,stroke:#e8590c
```

Blue is Solveki's own code, grey is third-party services, and amber is where
data and keys live. Solid arrows carry requests and data; dotted ones are links
or key and audit traffic.

- **Request path.** The SPA is static files on Vercel; every API call goes
  straight from the browser to Cloud Run with an HttpOnly session cookie (CORS
  with credentials). Sign-in hands Google's ID token to `POST /auth/google/`,
  which verifies it against Google's public signing certs and opens a Django
  session; after that Google isn't involved.
- **Backend layering.** Views own HTTP, permissions (role checks on every
  endpoint) and persistence through the ORM. Student views use the generators,
  `answers`, `srs` and `practice`; teacher views use `practice` and `privacy`;
  account views use `privacy`. The scheduling, sizing, answer-checking and
  generator code has no database or clock access, so it is unit-tested on its
  own. Solutions never leave the server until a card's attempts run out.
- **Privacy services.** Secret Manager, Cloud KMS and the audit log bucket
  back `privacy.py`. They have been live in production since 2026-11-30 (see
  [Implementation status](#implementation-status)). In local dev and CI the
  keys fall back to values derived from `SECRET_KEY`.
- **Local dev** swaps the managed pieces for local ones: Vite on `:5173`,
  `runserver` on `:8000`, and SQLite unless `DATABASE_URL` is set. See
  [Deployment](#deployment) for the production services and the
  [environment-variable principle](#the-environment-variable-principle).

## Repo layout

```
solveki/
├── backend/          Django project — JSON API, problem generators, DB (SQLite dev / Postgres prod)
│   ├── config/       project package (settings, urls, asgi/wsgi)
│   └── myapp/        the single app (models, views, generators, tests, commands)
├── frontend/         React 19 SPA built with Vite (unit tests + Playwright e2e)
├── bruno/            Bruno API client collection (one request per endpoint)
├── docs/             reference docs, incl. the Khan Academy catalog + crawl scripts
├── README.md
└── .github/          CI
```

## Backend (Django 6.0.4)

Plain Django with function-based views returning `JsonResponse` — no DRF.
Dependencies (`backend/pyproject.toml`): `django==6.0.4`,
`django-cors-headers`, `google-auth`, `mathgenerator==1.5.0`, plus deployment
deps (`gunicorn`, `psycopg`, `dj-database-url`, `whitenoise`). Python ≥ 3.12.
The database is SQLite in local development and Postgres in production (see
[Deployment](#deployment)).

### Authentication

Sign-in is **"Sign in with Google"** (Google Identity Services, GIS), which is
OpenID Connect *authentication*, not an OAuth grant of API access. Google tells
Solveki once who the user is. It gives Solveki no token for asking Google about
the user later, and Solveki never calls Google on the user's behalf.

```mermaid
sequenceDiagram
    autonumber
    participant B as Solveki page (SPA)
    participant F as Browser<br/>(FedCM dialog)
    participant G as Google<br/>(accounts.google.com)
    participant S as Solveki API<br/>(Cloud Run)
    B->>G: Load GIS script
    B->>F: User clicks "Continue with Google"<br/>GIS asks the browser for a credential
    F->>G: Fetch FedCM config and Solveki's client metadata<br/>(no cookies)
    F->>G: Fetch account list<br/>(Google cookies, no Solveki origin)
    G-->>F: Google accounts signed in to this browser
    Note over F: Browser shows the account picker<br/>User picks an account<br/>First time: "share name, email, picture with Solveki?"
    F->>G: Request ID token<br/>(Google cookies, chosen account, client ID, Solveki origin)
    G-->>F: ID token (JWT signed by Google)
    F-->>B: ID token, passed to the GIS callback as credential
    B->>S: POST /auth/google/ {credential: ID token}
    S->>G: GET Google's public signing certs<br/>(cached, carry no user data)
    G-->>S: Public keys
    Note over S: Verify signature, aud, iss, exp<br/>Find or create user, log in
    S-->>B: Set-Cookie: sessionid (HttpOnly)
    B->>S: Later API calls carry only the session cookie
```

- **Steps 2–6: choosing the Google account.** The user picks their account
  here, in a dialog the **browser** draws, not on a Google page or in a pop-up
  (FedCM is the browser's Federated Credential Management API). The browser
  fills the dialog from Google:
  - It fetches Google's FedCM config and Solveki's client metadata (the name
    and privacy-policy link shown in the dialog) without cookies, so Google
    can't tell which user is looking.
  - It fetches the list of Google accounts signed in to this browser *with*
    Google's cookies, but without saying which site is asking.
  - Google learns that this user is signing in to Solveki only at step 6, after
    they pick an account.

  The first time someone signs in, the dialog also asks them to agree to share
  their name, email address and profile picture with Solveki. Returning users
  just pick an account and continue. A user who isn't signed in to Google in
  this browser gets Google's normal sign-in page first, and then the flow
  continues. Solveki never sees the Google password or cookies, only the ID
  token at the end.
- **Steps 7–8: what Google hands the browser.** A *credential*: a Google-signed
  JWT (the ID token) whose audience is Solveki's OAuth client ID. Its claims are
  `iss`, `aud`/`azp` (our client ID), `sub` (Google's permanent account ID),
  `email`, `email_verified`, `name`, `given_name`, `family_name`, `picture`,
  `hd` (Workspace domain, if any), `iat`, `exp` (about 1 hour later), and `jti`.
  These are the "name, email address, and profile picture" on Google's consent
  prompt. GIS gives no way to ask for fewer of them.
- **Steps 9–11: what Solveki does with it.** `google_login` checks the signature,
  audience, issuer and expiry
  (`google.oauth2.id_token.verify_oauth2_token`, 10 s clock skew) and rejects
  unverified emails. It then finds or creates the Django `User` whose
  `username` is a keyed hash of `sub` (`privacy.login_key`), and stores a keyed
  hash of the email for the audited support lookup. Nothing else from the token
  is kept: no email, name or picture. Users type their own display name at
  sign-up (see [Student privacy](#student-privacy)). Before that change, which
  was deployed on 2026-11-30, `username` was the raw `sub`, and the email and
  Google name were copied onto the `User`. The token itself is **not stored or logged**; it's dropped once the request
  ends. Steps 10–11 fetch Google's public keys only, and that response is
  cached (`cachecontrol`), so Google learns nothing about the user from it.
- **Step 12: what Solveki keeps.** A normal Django session: a random
  `session_key` in the `django_session` table, mapped to the user ID and sent
  to the browser as the `sessionid` cookie.
- **No Google access or refresh token exists.** Solveki never runs the OAuth
  authorization-code flow and has no client secret in use. It therefore can't
  call any Google API (People, Gmail, Drive, ...) as the user, and can't re-fetch
  a user's name or email after sign-in.

**What the service admin could do with these credentials.** There is no stored
Google token for an admin to use. The ID token is only good for logging in to
Solveki, and only until it expires about an hour later. Anyone who captured one
(say, from a request body) could replay it to `/auth/google/` in that window,
so request bodies must never be logged. Before the student-privacy rollout
(2026-11-30), what actually revealed student data was not a Google token but:

1. **The database.** `auth_user` holds every student's email and real name in
   plain text, readable from the Neon console, a `DATABASE_URL` connection, any
   Neon branch or point-in-time restore, and the Django admin (`User`,
   `Settings` and `ProblemReport` are all searchable by email).
2. **Live sessions.** `django_session.session_key` is stored in plain text, so
   anyone who can read that table can set the cookie and act as any signed-in
   user, teachers included. That lets them see every name a teacher sees.
3. **`SECRET_KEY`** (a Cloud Run env var). With database-backed sessions it
   can't forge a login by itself, but it signs every other signed value, and
   it would forge sessions outright if they moved to signed cookies.

None of these reads left a trail inside Solveki. [Student
privacy](#student-privacy) describes the design that closes these gaps. The
rollout closed the first one: `auth_user` no longer holds emails or names, and
`SECRET_KEY` now comes from Secret Manager. Two gaps remain. Copies made before
the migration (Neon branches and point-in-time history) still hold the old
plain text until they're purged. Live sessions (item 2) are still stored in
plain text. See [Implementation status](#implementation-status).

The SPA sends the session cookie cross-origin, so
`CORS_ALLOW_CREDENTIALS = True`; the allowed origins and cookie flags are
environment-driven — the Vite dev origin (`http://localhost:5173`) with `Lax`
cookies locally, the Vercel origin with `SameSite=None; Secure` cookies in
production (see [Deployment](#deployment)). `settings.py` uses a small
dependency-free `_load_dotenv()` to read `backend/.env`.

**Roles.** Each user's role (`student` / `teacher`) lives on their `Settings`
row and is chosen once at first sign-in via `POST /settings/role/`. The endpoint
refuses to change a role already marked `role_chosen`, so a student can't later
promote themselves to teacher to read other students' data — the frontend's
role picker is a convenience, this check is the real guard. Teacher-only
endpoints call `_require_teacher` (401 if anonymous, else 403 for a non-teacher)
the same way every view calls `_require_auth`.

### Data model (`backend/myapp/models.py`)

- **Course** — `course_name`, `grade_level`, and `is_exam_prep` (true for the
  SAT Math and ACT Math test-prep courses).
- **Topic** — `topic_name`, many-to-many `courses` (reverse: `course.topics`),
  and `generator_name` (the string that
  maps a topic to a generator callable). This field is the linchpin of the
  generator system. Also `learn_more_url`, the practice card's "Learn more"
  link (blank = no link), which is edited in the Django admin; see
  [Learn more links](#learn-more-links-learn_morepy).

  A topic can belong to several courses. Each one is taught in exactly one
  school course (Grade 1 to AP Calculus) and can also be listed by any number
  of test-prep courses, which reuse curriculum topics instead of copying them.
  So selection, SM-2 state and assignments stay per topic: practicing
  "Factoring Quadratic" from SAT Math is the same progress as from Algebra I.
  Where one course has to be shown for a topic (dashboard cards, teacher
  reports, the admin), `Topic.home_course` picks the school course, or the
  test-prep course if that's all it has (prefetch `courses` when listing).
  `legacy_course` is the old one-course `course_id` column, kept by migration
  0034 only because the previous revision still reads it while a deploy
  migrates. Nothing uses it. A later migration drops it.
- **UserTopicSelection** — per-user selection row (user, topic), unique
  together; row existence means "selected".
- **TopicReview** — per (user, topic) SM-2 scheduling state: `ease`, `interval`,
  `repetitions`, `due_date`. Solveki schedules *topics*, not individual problems
  (every problem is freshly generated), so the schedulable unit is the user's
  mastery of a topic. Kept separate from `UserTopicSelection` on purpose:
  deselecting a topic drops the selection row but preserves its review state for
  when it's selected again. A null `due_date` means "never practiced → due now".
- **DailyTopicGrade** — per (user, topic, date), supports the once-per-day
  grading rule (see below). Stores a snapshot of the topic's SM-2 state *before*
  the day's first answer (including its due date and whether it was early), the
  quality today's answers last gave, and any lift from finishing an assignment
  (`floor_interval`), so every answer recomputes from a fixed base instead of
  compounding.
- **DailyPractice** — one row per (user, date), tracking `answered`/`total` for a
  day's deck. `DailyDeck` rows are pruned when a new day starts and
  `DailyTopicGrade` counts topics rather than problems, so neither can say after
  the fact whether a past day was finished; this durable record gives the
  dashboard calendar a stable "completed / partial / none" signal.
- **Settings** — one-to-one per user; `language`, `questions_per_day`, and the
  user's `role` (`student`/`teacher`) plus `role_chosen`. Role rides along with
  the per-user config that `Settings.load(user)` provisions on demand rather than
  living on a separate profile. Also `angle_unit` (`degrees`/`radians`, blank
  until the student picks one; see [Angle units](#angle-units)) and
  `flag_count`, an admin-only count of the user's `ActivityFlag`s.
- **AnswerRecord** — one row per graded card: `outcome`, `seconds`, the deck's
  `assignment` (null for the review deck), and the card's page-focus summary
  (`hidden_ms`, `blur_ms`, `panel_opens`, `unusual`; see
  [Unusual-activity check-ins](#unusual-activity-check-ins)). It backs the
  once-per-day grade and the teacher's accuracy and time figures.
- **ActivityFlag** — one row per (user, date, deck) on which enough correct
  answers were unusual (`unusual_cards` of `graded_cards`); never shown to the
  student.
- **DailyDeck** — per user + date + `assignment` (null for the student's
  review deck; see "Which deck" below); `problems` (JSON list of `{problem, solution,
  topic_id, kind}`), `current_index`, `attempts`, and `needs_regen`. `kind` is
  `required`, `pool` or `extra` (see "Deck sizing" below). `attempts` counts
  wrong answers on the current card (reset when the card changes), so the
  server decides when the solution is revealed. `topic_id` attributes each
  stored problem back to its source topic so an answer can be graded against that
  topic. `needs_regen` is a dirty flag: a topic/course selection change sets it
  (a tiny write) instead of rebuilding the deck inline, and the unanswered tail
  is regenerated lazily on the next `GET /deck` (see "Filling the deck" below).

The teacher/student class-and-assignment feature adds a further cluster of
models (detailed in [Roles, classes, and assignments](#roles-classes-and-assignments)):

- **Classroom** / **ClassEnrollment** — a teacher-owned class with a unique
  `join_code`, and one enrollment row per (class, student).
- **Assignment** / **AssignmentTopic** / **AssignmentClass** — a teacher-authored
  task (a `title`/`description`, a `deck_size` — the fewest cards the student
  answers on its topics — and `allow_late`), its picked topic set, and the links
  handing it to classes with per-class `available_at`/`due_at`.
- **StudentAssignment** — one student's progress on one assignment (`status`,
  `started_at`, `cards_answered`, `cards_needed`, `completion_pct`,
  `max_reached`, `late`, `completed_at`), created in progress as soon as the
  assignment reaches the student. There's no fixed problem set: the
  assignment's deck is built each day by the normal deck logic (see below).
- **ProficiencySnapshot** — one row per (user, date) with a count of the user's
  selected topics in each proficiency band (`new`/`learning`/`familiar`/
  `proficient`), captured daily so the teacher's familiarity-over-time charts have
  history to draw.

Student privacy adds three more (see [Student privacy](#student-privacy)):

- **Settings** gains `display_name_ct`, the student's name as AES-GCM
  ciphertext, and `email_lookup`, a keyed hash of their email.
- **WrappedKey** — the name-encryption data key, stored only wrapped by Cloud
  KMS.
- **AccessEvent** — append-only record of each time someone sees another
  user's name: a teacher viewing their students, or an admin's break-glass
  reveal.

### Endpoints (`backend/myapp/urls.py`)

| Method | Path | View |
| --- | --- | --- |
| GET | `auth/me/` | `me` |
| POST | `auth/google/` | `google_login` |
| POST | `auth/test-login/` | `test_login` (E2E only; 404 unless `ENABLE_TEST_LOGIN`) |
| POST | `auth/logout/` | `logout_view` |
| DELETE | `auth/delete/` | `delete_account` |
| GET | `deck/` | `get_deck` (`?assignment=<id>` picks an assignment's deck, `?review=1` the review deck; see "Which deck") |
| POST | `deck/advance/` | `advance_deck` |
| POST | `deck/check/` | `check_answer` (grades an answer; the deck payload never carries the solution) |
| POST | `deck/finish-now/` | `finish_assignment_now` (student: finish an assignment early) |
| POST | `deck/angle-unit/` | `set_angle_unit` (switch the current card, and later ones, to degrees or radians) |
| GET | `deck/test-solution/` | `test_solution` (E2E only; 404 unless `ENABLE_TEST_LOGIN`) |
| GET | `dashboard/` | `view_dashboard` |
| GET | `practice-calendar/` | `view_practice_calendar` |
| GET/PATCH | `settings/` | `settings_view` |
| POST | `settings/role/` | `set_role` (one-time role choice) |
| GET | `courses/` | `view_courses` |
| GET | `topics/` | `view_topics` |
| GET | `courses/<id>/topics` | `view_course_topics` |
| PATCH | `courses/<id>/select` | `set_course_topics_selected` |
| PATCH | `topics/<id>/select` | `toggle_topic` |
| GET | `topics/<id>/example/` | `topic_example` (a fresh example problem with its answer and steps, for the topic pickers) |
| GET | `diagnostic/config/` | `diagnostic_config` |
| POST | `diagnostic/start/` | `diagnostic_start` |
| POST | `diagnostic/submit/` | `diagnostic_submit` |
| GET/POST | `classes/` | `classes` (teacher: list/create) |
| GET/PATCH/DELETE | `classes/<id>/` | `class_detail` (teacher) |
| GET | `classes/<id>/students/` | `class_students` (teacher: roster with band mix, week, overdue) |
| GET | `classes/<id>/progress/` | `class_progress` (teacher: students x topics band grid) |
| DELETE | `classes/<id>/students/<sid>/` | `remove_student` (teacher) |
| POST | `classes/join/` | `join_class` (student) |
| GET | `classes/mine/` | `my_classes` (student) |
| GET/POST | `assignments/` | `assignments` (teacher: list with classes, due dates, status counts / create) |
| GET/PATCH/DELETE | `assignments/<id>/` | `assignment_detail` (teacher) |
| POST | `assignments/<id>/assign/` | `assign_to_classes` (teacher) |
| GET | `assignments/<id>/results/` | `assignment_results` (teacher analytics) |
| POST | `assignments/<id>/duplicate/` | `duplicate_assignment` (teacher) |
| GET | `assignments/mine/` | `my_assignments` (student) |
| GET | `assignments/<id>/play/` | `play_assignment` (student: start → the assignment's deck) |
| GET | `teacher/overview/` | `teacher_overview` (teacher analytics) |
| GET | `teacher/overview/focus/` | `overview_focus` (teacher: newly taught topics, weak spots) |
| GET | `teacher/overview/summary/` | `overview_summary` (teacher home: KPIs, needs attention, due soon) |
| GET | `teacher/proficiency-history/` | `proficiency_history` (teacher analytics) |
| GET | `teacher/students/<sid>/` | `student_detail` (teacher analytics) |

Selection is exposed as strings, not booleans. Each topic in `view_topics` /
`view_course_topics` carries a `selection_status` of `"selected"` |
`"unselected"`, and each course in `view_courses` a `topic_selection_status` of
`"all"` | `"partial"` | `"none"` derived from its topics (`_course_selection`).
`view_topics` returns one row per (course, topic) link, so a topic shared by
Algebra I and SAT Math appears once under each, with that course's `course_id`
and unit. Its `id` and selection are the same in both, and the course picker
updates every listing of a topic when it's toggled.
The `PATCH .../select` endpoints are the exception: they still take a boolean
`is_selected` body because they express a select/deselect *command*, distinct
from the displayed state. The frontend applies these optimistically (flip the
checkbox before the request, roll back on failure) so a slow round-trip doesn't
read as a dead click.

Deck logic (`_get_or_create_today_deck`, `_generate_problems`, `_deck_payload`)
builds a per-day deck of `questions_per_day` problems and discards stale
prior-day decks. Problems are chosen by spaced-repetition due order
(`_ordered_topics`): most-overdue topics first, never-practiced topics treated
as due today, not-yet-due topics only once the due ones run out (ties break by
topic id for a deterministic order). Distinct topics fill the deck first for
variety; when fewer topics are selected than `questions_per_day`, topics repeat
by cycling the same due order. `advance_deck` only ever steps an *existing* deck
forward — it never builds one. Otherwise a new day's deck (fresh at index 0)
could be advanced to index 1 without the student answering, stranding them on
"2 of N"; this bites because the correct-answer handler advances on a timer, so
finishing a problem just before midnight fires the advance after the day rolls
over.

When the student advances past a card, the client reports how it was answered
(`correct_first` / `correct_second` / `incorrect`) in the advance body; the
deck layer maps that outcome to an SM-2 quality grade and updates the card's
topic schedule (`_grade_topic`). The outcome is optional, so a stray advance
with no answer (the midnight-rollover case) simply doesn't grade.

Each card in the payload carries its topic's `topic_name` and `learn_more_url`.
Stored deck problems keep only a `topic_id`, so `_deck_payload` looks both up
on the `Topic` row when the card is shown. A rename or an admin's link change
therefore shows up at once, even on a deck already built that day. A blank link,
or an old deck entry with no `topic_id`, is sent as `null`, and the card shows
no link.

"The day" is the *user's* local day, not the server's. The server clock is UTC
(`TIME_ZONE`), so every deck-touching request carries the client's local date
as `?today=YYYY-MM-DD` (`_client_today`); the deck then resets at the user's
midnight rather than UTC's. Requests without the param fall back to the server
date. The SPA also re-fetches the deck when the tab is refocused on a new local
day, so a page left open overnight rolls over instead of stranding the student
on yesterday's finished deck.

## Spaced repetition (SM-2)

### Why spaced repetition

Solveki is built for one problem: **students lose math they once learned.**
They pass a unit and move on. Without practice, the skill fades, and it gets
found out later, when a new topic depends on it (factoring when rational
expressions start, fractions in algebra, everything after a summer break).
Most homework is *massed* practice: twenty problems of the same kind on the
night it's taught, then nothing. That feels like it works, because performance
that night is high, but long-term retention is poor. Spaced repetition goes
straight at this gap.

**The evidence is strong, and it holds for math.** Two of the best-replicated
results in learning science are the *spacing effect* (the same amount of
practice spread out beats practice crammed together; Ebbinghaus 1885; Cepeda et
al. 2006, a meta-analysis of hundreds of experiments) and the *testing effect*
(trying to retrieve an answer strengthens memory more than re-reading it;
Roediger & Karpicke 2006). Dunlosky et al. (2013) reviewed ten common study
techniques and rated only these two as "high utility". The effects aren't
limited to vocabulary-style facts. In math, spaced practice beat the same
practice massed on a delayed test (Rohrer & Taylor 2006). Mixing problem types
instead of blocking them raised scores on later tests sharply (Rohrer & Taylor
2007). The gain held up in a classroom randomized trial, where interleaved
practice nearly doubled delayed test scores (Rohrer, Dedrick & Stershic 2015). Solveki gets all three at once: every card is a retrieval
attempt, SM-2 spaces the attempts, and the deck interleaves topics (each
topic's repeats are spread through the deck, not run in a block; see
`_build_cards`).

**Generated problems are what make it work for math.** Classic flashcard
spaced repetition has a known failure mode: students memorize *the card* (this
prompt → this answer) instead of the skill. Solveki's generators make a fresh
problem every time, so the schedulable unit is a *topic*, not a problem (see
`TopicReview`), and a successful review shows the student can still do the
procedure, not that they remember an answer. Without generators, spaced
repetition over a fixed problem bank would wear out the bank. With generators,
it is cheap and endless.

**It answers "what should I practice today?" automatically.** A student with
dozens of selected topics, plus teacher assignments, can't hand-pick a good
daily mix, and neither can a teacher for 30 students. The schedule does the
allocation: shaky and lapsed topics come back tomorrow and take more of the
deck, mastered ones fade to weeks or months apart (capped at a year), and the
daily deck stays bounded (no day over 100 cards; see [Deck sizing](#deck-sizing)).
Time goes where forgetting is happening, not to re-drilling what a student
already knows. This is also why the onboarding diagnostic seeds schedules
instead of just picking topics: material a student has mastered starts far
out, so they don't spend their first week on it.

**It keeps assignments from being one-and-done.** In a typical class, an
assignment is done once and forgotten. Here an assignment adds its topics to
the student's own practice, so the same engine keeps bringing them back after
the due date: as reviews mixed into that teacher's later assignments, and on
the student's Review deck. A teacher who assigned linear equations in September
still has them reviewed, at a rate set by each student's results, in November.

**The schedule doubles as a mastery signal.** A topic's interval and ease say
how well a student holds it over time, which a one-day score can't. "Due back
in 23 days" means the student has passed it repeatedly at growing gaps. Teacher
analytics and the student progress page both read this state directly, not a
separate gradebook.

#### Why SM-2 in particular

SM-2 is the simplest scheduler that still adapts to each student. Its whole
state is three numbers (`ease`, `interval`, `repetitions`), it is a pure
function (`srs.py` is easy to test and reason about), and its output can be
shown to students and teachers as-is ("due in 8 days"). The alternatives
were weighed against that:

- **Leitner boxes** are simpler but coarse: every topic in a box shares a
  fixed interval, so they can't tell an easy topic from a hard one.
- **FSRS and other fitted models** schedule more efficiently for flashcards,
  but they fit parameters to a long per-user history of individual card
  recalls. Solveki's review is a *day's accuracy on a topic*, not a single
  remembered/forgotten event. New users have no history, and a fitted model is
  harder for a teacher to understand.
- **Mastery-only progression** (practice until it's mastered, then move on)
  handles first learning well but has no notion of forgetting, which is the
  problem Solveki exists to solve.

#### What it costs, and how the design compensates

SM-2 was designed for recalling facts, not for procedural skill, and its
assumptions don't all hold here. The rest of this section is mostly the
adaptations:

- *Procedures are noisy:* one arithmetic slip isn't forgetting. So a topic is
  graded **once per day from that day's accuracy**, in tiers, never from its
  worst answer ([once-per-day rule](#the-once-per-day-grading-rule)).
- *A new topic is learned during the session, not recalled.* On a learning day
  only the last 5 answers count, so early mistakes while working it out aren't
  held against the student.
- *SM-2 assumes reviews happen on their due day.* Early reviews don't count as
  passes, and an assignment's card budget makes some reviews late on purpose
  ([card budget](#an-assignments-card-budget)).
- *Spaced repetition needs a daily habit, and missed days pile up.* Deck sizing
  caps each day and spreads the backlog. The practice calendar makes the habit
  visible.
- *Spaced practice feels harder than massed practice* (that difficulty is
  part of why it works). The two-attempt UI, half credit for a second try, and
  a video link on every card keep it from feeling punishing.

These rules were tuned by simulating weeks of practice for several kinds of
student, and `tests/test_deck_simulation.py` checks them continually. The bet
is that a scheduler students can understand, with a few adaptations for math,
beats both no scheduling and a black-box model.

### How it works

Solveki schedules practice with SuperMemo-2. The design splits cleanly into
*pure scheduling math* and *stateful application*:

- **`backend/myapp/srs.py`** is the whole SM-2 algorithm and nothing else: pure
  functions with no database, request, or clock access. It maps
  `(ease, interval, repetitions, quality) -> (ease, interval, repetitions)` and
  can be reasoned about and unit-tested in isolation. State is the SM-2 triple:
  `ease` (interval multiplier, starts 2.5, floored at 1.3), `interval` (days to
  the next review), and `repetitions` (consecutive successful recalls, reset on
  a lapse). A successful recall (`quality >= 3`) grows the interval — 1 day,
  then `interval * ease` (at least a day longer) each time, Anki's ladder rather
  than SM-2's fixed 6-day second step: 1 → 3 → 8 → 23 days at the starting ease
  — capped at `MAX_INTERVAL` (365 days, borrowed from Anki's notion of a max
  interval but tuned so a mastered topic still resurfaces at least yearly). A
  lapse resets `repetitions` to 0 and `interval` to 1 day. A review before the
  topic is due (`early`; the deck fills with not-yet-due topics) is a no-op on a
  pass — SM-2 assumes reviews happen when due, and counting early passes would
  climb a rung per day — while an early lapse still resets.
- **A topic is graded once per day from all of that day's answers**
  (`srs.grade_day`). Each answer earns credit (right first try 1, second try ½,
  wrong 0) and the day's accuracy picks the quality, like Anki's buttons: 90%+
  → 5 (ease up), 75%+ → 4 (a normal pass; one slip in four cards lands here),
  60%+ → 3 (a *hard pass*: the streak continues but the interval only grows
  1.2×), below that a lapse. On a learning day (a new or lapsed topic) only the
  last 5 answers are judged, so misses made while first working it out don't
  count. An ease gain is scaled by the day's first-try-correct volume (÷4, up to
  3×), so a struggling student who practises more and gets it right recovers
  ease faster; losses are never scaled.
- **The deck layer owns persistence and dates.** `_grade_topic` (in
  `views/deck.py`) reads today's `AnswerRecord`s for the topic, calls
  `srs.grade_day`, and writes the topic's `TopicReview` (including its new
  `due_date = today + interval`). `_ordered_topics` reads those `due_date`s to
  order the deck but never computes them.

### The loop at a glance

How a topic moves through one day: it's picked for the deck by its due date,
graded once from all of that day's answers, and given its next due date. Read
the columns left to right; the sections below give the detail behind each box.

```mermaid
%%{init: {"themeVariables": {"fontSize": "24px"}, "flowchart": {"wrappingWidth": 600, "subGraphTitleMargin": {"top": 8, "bottom": 16}, "padding": 16, "nodeSpacing": 30, "rankSpacing": 40}}}%%
flowchart LR
    subgraph Pick["1#nbsp;·#nbsp;Pick#nbsp;today's#nbsp;deck"]
        direction TB
        P1["Selected topics<br/>from the diagnostic,<br/>assignments, own picks"]
        P2["Sort by due date<br/>most overdue first<br/>new topic = due today"]
        P3["Required cards first<br/>assignment share,<br/>due reviews, lapses"]
        P4["Pool cards fill the rest<br/>more for overdue topics<br/>none in an open<br/>assignment's deck"]
        P1 --> P2 --> P3 --> P4
    end

    subgraph Answer["2#nbsp;·#nbsp;Answer#nbsp;each#nbsp;card"]
        direction TB
        A1["Student answers<br/>up to two attempts"]
        A2["Credit per answer<br/>first try: 1<br/>second try: ½<br/>wrong: 0"]
        A3["Saved as an<br/>AnswerRecord"]
        A1 --> A2 --> A3
    end

    subgraph Grade["3#nbsp;·#nbsp;Grade#nbsp;the#nbsp;day"]
        direction TB
        G1["First answer today<br/>snapshots the topic's<br/>morning schedule"]
        G2["Accuracy of all<br/>today's answers<br/>new or lapsed topic:<br/>last 5 only"]
        G3["One grade per topic<br/>per day, redone<br/>after every answer"]
        G1 --> G2 --> G3
    end

    subgraph Schedule["4#nbsp;·#nbsp;Schedule#nbsp;next#nbsp;review"]
        direction TB
        S1["90%+: interval × ease<br/>75%+: interval × ease<br/>60%+: interval × 1.2<br/>below 60%: 1 day<br/>early pass: no change"]
        S2["Finished an assignment<br/>at 85%+ accuracy?<br/>next review in 6+ days"]
        S3["due_date =<br/>today + interval<br/>at most 365 days"]
        L1["Still struggling today?<br/>one more card,<br/>2 cards later<br/>Failed the day?<br/>due again tomorrow"]
        S1 --> S2 --> S3 -.-> L1
    end

    Pick --> Answer --> Grade --> Schedule

    classDef pick fill:#ffffff,stroke:#4f6fd0,color:#1b1b1b
    classDef answer fill:#ffffff,stroke:#2e9c6a,color:#1b1b1b
    classDef grade fill:#ffffff,stroke:#c98a1b,color:#1b1b1b
    classDef schedule fill:#ffffff,stroke:#b5527e,color:#1b1b1b
    classDef loop fill:#f4f4f4,stroke:#888888,stroke-dasharray:4 3,color:#1b1b1b
    class P1,P2,P3,P4 pick
    class A1,A2,A3 answer
    class G1,G2,G3 grade
    class S1,S2,S3 schedule
    class L1 loop
    style Pick fill:#eef2fc,stroke:#4f6fd0,color:#1b1b1b
    style Answer fill:#eaf6f0,stroke:#2e9c6a,color:#1b1b1b
    style Grade fill:#fbf3e4,stroke:#c98a1b,color:#1b1b1b
    style Schedule fill:#f9ecf2,stroke:#b5527e,color:#1b1b1b
```

### Deck sizing

`backend/myapp/practice.py` holds the pure rules for how much practice a day
asks for (no database, like `srs.py`); `views/deck.py` gathers the state and
builds the cards. The rules were tuned with a day-by-day simulation of two weeks
of practice — seven teacher patterns (a new 50-card topic every day due the next
day, 20 cards every three days, 10 cards a week, 25 cards over five topics a
week, overlapping assignments, and variants that reassign an old topic) against
eight kinds of student (perfect, one mistake a day, strong, average, a
struggler who needs ~100 answers to grasp a topic, one who gets everything
wrong on day one, one for whom each topic is as hard as for one of the strong,
average or struggling students, and a strong student who struggles with about
one topic in four) — against these constraints: no day over 100 cards; a
student who gets an assignment all right is "familiar" (6+ days) when they
finish it and isn't due back the next day; a topic answered mostly wrong is due
the next day with at least 5 cards; a single mistake in a day is never
punished; an assignment's decks stay within 1.5 times its card count; and a
student who gets a one-topic assignment all right finishes at exactly its card
count, reviews included. `tests/test_deck_simulation.py` re-runs that simulation on the real
functions and asserts the constraints. The simulation itself lives in
`tests/deck_sim.py` (`python -m myapp.tests.deck_sim` from `backend/` prints
the comparison below).

Each stored card has a `kind`:

- **required** — planned at the start of the day by `_required_plan`, and
  placed first. What it holds depends on the deck:
  - in an open assignment's deck, *reviews* of the due topics the same
    teacher assigned before, then *assignment cards*: the assignment spreads
    what's left of its remaining cards over the days until it's due
    (`practice.assignment_cards`), at least 4 per topic practised (with one or
    two cards a single slip is half the evidence). Topics not answered yet
    come first, so each gets a turn before any repeats, then the shakiest; a
    topic that's failing still comes back as a due review. Reviews count
    toward the assignment's card count, within its card budget (below);
  - in the review deck (`practice.plan_required`), *assignment-topic reviews*:
    a due topic from any of the student's assignments gets `20 / ease` cards
    (8 at the starting ease, 15 at the floor), so a topic the student
    struggles with gets more practice; and *lapses*: a selected topic that
    lapsed yesterday gets its review ahead of the rest. The review deck
    carries no assignment's cards; those stay in the assignment's own deck.

  In the review deck the required total is capped at 80 cards: yesterday's
  lapses get their full review if it fits, else 5 cards, never past a hard
  ceiling of 100; other reviews share what's left, lowest ease first, and any
  that don't fit stay due until tomorrow.
- **pool** — the student's own practice on every selected topic, filling the deck up to
  `questions_per_day` after the required cards. `_generate_problems` weights how
  much of the pool each selected topic gets by *how overdue* it is
  (`_due_weight`): every topic keeps at least one slot (a variety floor) and the
  rest are split by weight with the largest-remainder method, preferring topics
  not already in the deck. So a self-directed student's deck size is still their
  setting. Only the review deck and a finished assignment's "practice again"
  deck take pool cards (`_takes_pool`); an open assignment's deck doesn't.
- **extra** — added one at a time during the day by `_add_practice`, right
  after the next card, when an answer shows the topic needs more today:
  - a topic that started the day new or lapsed keeps coming back until 3 of its
    last 4 answers today are right (`practice.is_enough_today`), up to 15
    cards — one right answer isn't enough practice on a new topic;
  - a known topic graded below a normal pass on fewer than 4 cards gets more
    (a *confirming* card), so one slip on a lone card can't reset it;
  - in its own deck, an assignment due today that still needs more cards
    than are left in the deck keeps adding them.

  Extras stop when the deck shows 80 cards, or, in an assignment's deck, at its
  budget.

The deck shows (`_visible_total`) everything up to the last required or extra
card, and, in a deck that takes pool cards, at least `questions_per_day` plus
one per extra. Pool cards come after
the required ones they were built with, so lowering the setting mid-day hides
only unanswered pool cards at the end — display-only, so raising it again shows
them without regenerating.

### An assignment's card budget

An assignment of N cards is N cards in all, reviews of older topics included:
a student who gets everything right finishes at exactly N. Every assignment's
deck mixes its own topics with reviews of the topics the same teacher assigned
before, so a student who only ever opens their assignments still reviews the
earlier units, and the teacher's later assignments carry the retention of the
earlier ones. The deck still adapts: misses on the assignment's own topics add
cards past N, and the assignment's decks never hold more than
`practice.max_cards(N)` = ⌈1.5·N⌉ cards over its whole life, on any topic
(`StudentAssignment.deck_answered` counts them). `_assignment_deck_plan` /
`practice.plan_assignment_deck` plan each day:

1. **Reviews of the teacher's earlier topics**: the due topics of every other
   assignment from the same teacher that reached the student no later than
   this one, done or open (`_prior_assigned_topics`). Topics the student
   picked themselves, and other teachers' topics, aren't reviewed here; the
   student's Review deck (see "Which deck") covers those. Each gets a 4-card
   session (a lapse, 5 cards), most at risk of being forgotten first
   (`practice.review_urgency`: yesterday's lapses, then days overdue ÷
   interval, then lowest ease). Reviews take at most ¼ of N over the
   assignment's life (`practice.review_room`, `REVIEW_SHARE`), never past N,
   and leave the assignment's own topics at least a 4-card session that day,
   so an assignment needs 16 cards before a review fits. A topic already
   planned in another open assignment's deck that day is left to that deck.
   Reviews that don't fit stay due; the next day's plan takes the most urgent
   first.
2. **The assignment's own share** of what's left (`practice.assignment_cards`).
   An own topic that's due gets at least a review's worth (a lapse, 5 cards).
3. **Extra cards** (learning, confirming, finishing) only while the budget has
   room (`practice.extra_fits`). A review that grades below a normal pass on
   its 4 cards gets confirming cards up to a full review (`20 / ease`), while
   it's within the review share.

Every card answered in the assignment's deck counts toward it: its own topics
through `_count_assignment_card` (wherever they're answered), reviews through
`_count_review_card`. It's done once N cards are counted and every own topic
is solid (`practice.is_complete`); past N, the cards it still needs go to its
own topics, never to new reviews.

A topic that can't get its full count gets at least 4 cards or none (with
two, one slip is a lapse), unless the whole deck can't hold 4: a 2-card
assignment's deck holds 3. Once less than a session of budget is left, and
none of the assignment's cards are still in the deck (no extra card was just
added), the assignment completes, at its maximum
(`max_reached`, "needs help") unless every topic is solid
(`practice.budget_spent`, `_settle_budget`). Once it completes, its leftover
cards leave the deck, except that a topic that lapsed yesterday keeps its
cards up to a lapse review (5 today): because reviews count, a student
relearning a topic can finish partway through that session. Reviews already
planned stay.

**How the rule was chosen.** The simulation (above) runs one deck per open
assignment, multi-topic and overlapping assignments, and a backlog of 20
older topics from one teacher's earlier assignments (the topics an
assignment's deck reviews). The simulated student never opens the review deck
while an assignment is open, so these numbers are the worst case for reviews.
The first budget put reviews on top of N, up to ¾ of the extra 0.5·N, so a
student who got everything right did about 1.2·N cards on an N-card
assignment. Counting reviews inside N fixed that at the same retention. With
the backlog, two weeks, averaged over every teacher pattern and student:

| Policy | Over 1.5·N | C3 misses | Topics overdue at the end | Mean days late | Recall at the end | Cards/day | Strugglers at max | Perfect student's cards ÷ N | Own-topic cards ÷ N |
|---|---|---|---|---|---|---|---|---|---|
| No budget (before budgets) | 1620 assignments, up to 7.6× | 0 | 0.2 | 0.9 | 0.62 | 39 | 10% | — | — |
| Reviews on top of N, ¾ of the extra | 0 | 45 | 4.8 | 3.6 | 0.59 | 27 | 10% | 1.19 | 1.02 |
| **Reviews within N, up to ¼ of it (shipped)** | **0** | **40** | **5.4** | **3.7** | **0.59** | **26** | **10%** | **1.02** | **0.86** |
| Reviews within N, up to 40% of it | 0 | 27 | 2.9 | 2.6 | 0.61 | 27 | 12% | 1.03 | 0.71 |

C3 misses are out of about 1,080 failed topic-days. "Recall at the end" is the
simulated student's chance of answering each topic correctly on day 14.
"Own-topic cards" is for the strong, average, mixed and weak-spot students:
counting reviews inside N costs them about 15% of the practice on the new
topic when older topics are due, which is why the share stays at ¼; 40%
would keep more topics reviewed but cut the new topic's practice to 0.71·N.
The perfect student's 1.02 is the five-topic weekly assignment: its own
topics' due reviews use up the days, so the fifth topic starts late and the
assignment runs a few cards past N. C3 can't always hold under the budget: a
student who keeps failing a small assignment can spend its whole ⌈1.5·N⌉ in
a few days, and then a failed topic waits for the assignment to complete;
most of the remaining C3 misses are that.

How this sits with SM-2: each topic is still graded once a day from that
day's accuracy, so more or fewer cards change only how reliable the grade
is, and 4 cards is the fewest where one slip still grades as a normal pass.
The departure is timing: SM-2 assumes every review happens on its due day,
and under the budget some are late. A late pass grows the interval from the
scheduled interval, not the days actually elapsed, and a late lapse costs
ease like any other, so the algorithm can't tell "forgotten because it
waited" from "hard".

### Regenerating on selection changes: the dirty flag

When a student changes their topic selection mid-day, the deck's *unanswered
tail* has to be rebuilt against the new set (answered cards are kept). Doing that
inline on every `PATCH .../select` was the wrong place for it: regeneration runs
the problem generators, whose first call per process warms up the (sympy-backed)
generator library — a one-off cost that made the first toggle after a cold start
take ~12s while later ones were sub-second, and rapid clicks piled up. So a
toggle now only sets `DailyDeck.needs_regen` (`_mark_deck_stale`, a boolean
`UPDATE`), and the next `GET /deck` — the practice-page load — sees the flag,
rebuilds the tail once (`_regenerate_deck_tail`), and clears it. This keeps
toggles cheap regardless of deck size or click speed, and moves the heavy work to
a page load where a brief spinner is expected. (The diagnostic still regenerates
eagerly: it's a one-shot after onboarding, not a hot path.)

### The once-per-day grading rule

A topic usually appears several times in a day's deck. The rule: **the day
counts as one review, graded by the accuracy of all that day's answers on the
topic** (`srs.grade_day`, above) — so one slip among right answers isn't a lapse,
and a day mostly wrong is, however the answers are ordered.

To apply that without compounding, `DailyTopicGrade` snapshots the topic's SM-2
state *before* the day's first answer (and whether it was early, i.e. not due
yet). Every answer recomputes the `TopicReview` from that fixed snapshot and the
day's answers so far, so the day's net effect is always "one SM-2 update from a
single base", never a chain of them. An early day that ends as a pass restores
the snapshot's schedule, due date included, even if an early miss had reset it.
Finishing an assignment well stores a `floor_interval` on today's grade (see
below) so later recomputes keep the lift.

### Tests

`tests/test_srs.py` unit-tests the pure algorithm (including the accuracy tiers);
`tests/test_practice.py` the deck-sizing and completion rules;
`tests/test_srs_integration.py` covers the deck-layer wiring (due ordering,
grading, the once-per-day rule) end to end; `tests/test_classes_assignments.py`
covers the decks themselves: an assignment's share and card budget, which
earlier topics its reviews come from (the same teacher's, assigned before;
not the student's own picks or another teacher's), and the review deck
(reachable with assignments open, every selected topic, no assignment share,
answers still counting toward open assignments); `tests/test_deck_simulation.py`
checks the design constraints over simulated weeks.

## The onboarding diagnostic

A new user faces 300-plus topics with no idea which to pick — a cold-start problem.
The diagnostic (`backend/myapp/diagnostic_config.py` + `views/diagnostic.py`)
solves it with about 45 questions: two profile questions (current course, unit
reached) and up to 43 freshly generated calibration problems, one per topic. The
problems come from three **sections**: the reached units of the current course
(22), the prior-year course (15), and the course two years back as a foundations
check (6). A section with too few topics passes its unused share to the others.
Within a section the problems go round-robin across units, so every unit is
probed once before any is probed twice. The run starts on the oldest material and
ends on the current course. The student can answer "I haven't learned this yet"
(outcome `unfamiliar`, scored like a miss).

Scoring is **per unit and per topic**, not one blended number. A tested topic is
scored on its own answer. An untested topic inherits its unit's estimate. That
estimate is the unit's answers shrunk toward the section's overall result, which
is in turn shrunk toward the section's presumed default, so one answer can't
swing a whole unit. Each estimate maps to an SM-2 seeding band per section:
- Current unit: stays "new" unless the student aced that very topic.
- Earlier reached units: "new" / "learning" / "familiar".
- Prior-year course: "new" through "proficient". It is still presumed proficient
  where untested, but is no longer assumed so blindly.
- Foundation course: selected only where it looks weak.

Probed units (outside the current unit) that average under 50% come back as
`focus_units` and appear on the results card.

The split mirrors `srs.py`: `diagnostic_config.py` holds the unit taxonomy and
the pure planning/scoring/seeding rules (`plan_calibration`, `assess_section`,
`band_for_score`; no Django, no HTTP), so they can be unit-tested in isolation;
`views/diagnostic.py` resolves the sections to `Topic` rows, generates the
calibration problems, and writes the resulting `UserTopicSelection` /
`TopicReview`. The categories list course names verbatim
from `seed_courses.CURRICULUM`, so the feature needs no schema change.
Test-prep courses (`is_exam_prep`) are left out of the diagnostic: they aren't
offered as a current course and are never a prior-year course, since the
diagnostic places students by school year.

### Test-prep courses (SAT Math, ACT Math)

`seed_courses.EXAM_PREP_COURSES` defines SAT Math and ACT Math. Each one's topic
list is its entry in `diagnostic_config.COURSE_UNITS`, grouped into the exam's
own content domains:

- **SAT Math** (the digital SAT): Algebra; Advanced Math; Problem-Solving and
  Data Analysis; Geometry and Trigonometry.
- **ACT Math**: Integrating Essential Skills; Number & Quantity; Algebra;
  Functions; Geometry; Statistics & Probability.

Every topic in them is an existing curriculum topic (a test enforces this), so
the courses add no generators of their own. Topics were chosen where the
generator asks what the exam asks. Generators that ask for computation the
exams don't require (a margin-of-error formula, a least-squares fit, a
variance) are left out. Exam content with no generator yet is listed in
[docs/sat-act-coverage.md](docs/sat-act-coverage.md).

## Roles, classes, and assignments

The teacher side of the app is built on top of the same problem-generation and
SM-2 machinery students use, so a teacher's assignment is graded and (optionally)
scheduled exactly the way normal practice is.

### Roles

Every user has a role on their `Settings` row, chosen once at first sign-in
(`POST /settings/role/`). The endpoint is the authority — it refuses to change a
role already marked `role_chosen`, so the choice can't be escalated later; the
frontend's role picker just makes the choice. `_require_teacher` gates every
teacher-only endpoint (401 anonymous → 403 non-teacher), and the SPA restricts
navigation to the pages of the current role. Both roles type a first/last name at
sign-up. A student's (the name teachers see) is stored encrypted in
`Settings.display_name_ct`; a teacher's (the name students see) stays on the
Django user. See [Student privacy](#student-privacy).

### Classes

A **Classroom** is teacher-owned and carries a short, unique `join_code` drawn
from an unambiguous alphabet (no `O/0/I/1`) so it's safe to read off a board. A
student joins by posting the code (`POST /classes/join/`), creating a
**ClassEnrollment**. Every teacher class endpoint runs an ownership guard
(`_get_owned_class`, 404/403) so a teacher can only act on classes they created;
a student can only see the classes they're enrolled in. Classes can be archived
(hidden from the default lists but retained so past analytics still resolve
them).

### Assignments: one authoring, many classes

An **Assignment** is authored once and handed to any number of classes through
**AssignmentClass** links (each carrying that class's `available_at`/`due_at`),
so editing or deleting the assignment affects every class it reached. The model
is deliberately a single idea: a teacher picks a set of topics
(`AssignmentTopic` rows), a `deck_size` — the fewest cards each student answers
on those topics — and whether late work counts (`allow_late`). There is no
separate delivery kind or SM-2 toggle; assignments always flow through the
student's normal practice, which SM-2 always schedules.

### Taking an assignment

There is no per-assignment problem set and no separate player. An assignment
reaches a student, through `_start_assignment_for`, at whichever comes first:
the teacher assigns it to a class they're in (`assign_to_classes`), or they join
a class that already has it (`join_class`). Editing an assignment's topics
re-runs this for everyone already assigned, so added topics reach them too. For
each student it:

1. adds the assignment's topics to their own selections (`_ensure_selected`);
2. creates their **StudentAssignment** row as `IN_PROGRESS` (an existing row,
   and its progress, is left alone, so re-assigning doesn't reset anyone);
3. flags today's deck stale (`needs_regen`), so the unanswered tail is rebuilt
   with the assignment's cards on the next practice-page load.

Each day the assignment's deck carries a share of its remaining cards (see
"Deck sizing" and "Which deck"). Every card the student answers *on one of the assignment's
topics* bumps `cards_answered` (`_count_assignment_card`), and so does a review
of an older topic answered in the assignment's own deck (`_count_review_card`);
cards after the due date only count if `allow_late`. Completion is adaptive (`practice.is_complete`):

- after `deck_size` cards, reviews included, the student is done if every
  assignment topic is *solid* — all answers on it right while there are fewer
  than four, otherwise 3 of the last 4 — so a student who gets it right does
  exactly the teacher's count;
- otherwise `cards_needed` grows to what the shakiest topic still needs, and
  the deck keeps giving those topics (extra cards on the last day), up to
  1.5 × `deck_size` (`practice.max_cards`). Finishing at that maximum without
  being solid sets `max_reached`, shown to the teacher as "needs help";
- finishing after the due date sets `late`.

`completion_pct` (answered ÷ needed) is what teachers see; it never goes down —
when a miss raises the cards needed, it pauses instead. Students see the same
percentage but aren't told they've been given extra cards. Finishing a topic's
assignment at 85%+ accuracy lifts it to at least 6 days ("familiar") so a
student who got it right isn't sent straight back to it.

Opening an assignment (`POST /assignments/<id>/play/`, `play_assignment`) checks
the student is assigned it, re-runs the start (a no-op unless they were assigned
before topics were added on assign), builds or tops up the assignment's deck
for today, and returns `{ "goto": "practice", "assignment_id" }` so the client
opens that deck (`#/math/<id>`). The Assignments page is the only way into an
assignment's deck.

### Which deck

A student has one deck per day for each assignment they open, plus a
**review deck** (`DeckScope` in `views/deck.py`). The review deck is separate
from assignments: it's the student's own review of every topic they've
selected, whether a teacher assigned it, the diagnostic picked it, or they
chose it themselves. It holds due reviews of assigned topics and yesterday's
lapses as required cards, then pool practice up to `questions_per_day`,
weighted toward the most overdue topics. It never carries an assignment's
share. The **Review** page, the student's home page, opens it (`?review=1`);
the Assignments page opens an assignment's deck (`?assignment=<id>`). The
client always names one of the two. A request that names neither still gets
a deck (`_request_scope`), for API clients: with no assignment open (none
assigned, or all done or past due without late work), the review deck; with
one open, its deck; with several, no deck, but `{"choose": [...]}`, the open
assignments soonest due first.

An open assignment's deck holds *its* share of today (other open assignments'
cards stay in their own decks), mixed with due reviews of the topics the same
teacher assigned before and extra practice, all within the assignment's card
budget (see "An assignment's card budget"); it takes no pool practice, so
`questions_per_day` doesn't apply. A
finished assignment's deck ("Practice again") is pool practice on just its
topics, up to `questions_per_day`, with no required cards. The payload of an
assignment's deck names it (`assignment`, with `open` false when it's done) and
counts the open ones (`open_assignments`); the client shows its title on each
card and a "Back to assignments" button to the Assignments page, and keeps
sending `?assignment=` on that deck, so a student who finishes the assignment
mid-deck stays on it. The review deck's payload carries `review: true` and
`open_assignments`.

Grading doesn't depend on the deck. A card counts toward the topic's day grade
and every open assignment on its topic, whichever deck it's in (so reviewing an
assigned topic on the Review page also moves that assignment along), and the
required plan subtracts cards already answered on a topic today, so a review
done in one deck isn't asked for again in the next one built. The dashboard's
practice record sums the decks opened that day.

From there the assigned topics are practised like the rest of the student's
topics: the same two-attempt UI, the same `_grade_topic` SM-2 grading and
once-per-day rule. What differs is dose: assignment topics get their share of
the teacher's cards each day and, when due, a review in the teacher's later
assignments (and `20 / ease` cards on the review deck), where the student's own
topics share the review deck's `questions_per_day`.

### Teacher analytics

Because assignment work *is* normal practice, analytics read the same
spaced-repetition state rather than a separate attempt log: `TopicReview` for
where a topic stands now, `DailyTopicGrade` snapshots for how it got there,
`AnswerRecord` for accuracy and time, and `DailyPractice` for cards per day.
The read-side helpers shared by these views live in `views/insights.py`
(band counts, struggled topics, bulk weekly activity, the weekly goal, the
band matrix) and `views/assignments.py` (due maps, status counts, overdue).

Teachers see an assignment's status as *done*, *in progress* or *not started*,
where a student it reached who hasn't answered a card on it yet reads as not
started (the row itself starts in progress the moment it's assigned; students
still see that). A student is *on track* when their cards over the last 7
days reach `WEEKLY_GOAL_DAYS` (3) times their daily card setting.

- `assignment_results` is a progress and proficiency report over the
  assignment's topic set: per student, their status, cards answered and
  needed, `completion_pct`, first-try accuracy and topics solid since it
  reached them, last active day, the "needs help" (`max_reached`), `late` and
  overdue flags, a band timeline since it reached them, plus per-topic band
  counts, status `counts`, and the topics students struggled with most.
- `assignments` (GET) gives each assignment its classes and due dates, next
  due date, topic count and status counts in a fixed number of queries.
- `overview_summary` backs the teacher home: KPIs for the week (students on
  track and last week's figure, cards, cards per active student, first-try
  accuracy this week and last, overdue student-assignments), a ranked
  `needs_attention` list (overdue and/or quiet students, students who hit the
  card cap without getting solid, trouble-spot topics with who missed them,
  work due within 48 hours that students haven't started), and what's due in
  the next week. `overview_focus` gives the newly taught topics and weak spots.
- `class_progress` is the class grid: each student's band on each topic of one
  of the class's assignments (the most recently assigned open one by default),
  `null` where they haven't answered it, flagged when missed in the last 14
  days, plus the share of the class at Familiar or above per topic.
- `teacher_overview` returns class sizes and student counts; the
  familiarity-over-time chart is served separately by `proficiency_history`,
  which counts the group's topics per band each day, each topic banded by its
  average interval across the students, rebuilt from `DailyTopicGrade`.
- `student_detail` combines a student's SM-2 topic stats — the *same* view their
  own dashboard shows, plus 30-day accuracy per topic — with their assignment
  practice status, the teacher's classes they're in, and benchmarks against one
  class (median cards and time this week, class accuracy over 30 days), gated so
  a teacher can only open a student enrolled in one of their classes.

Proficiency bands follow `TopicReview.interval`: `<= 1` → New, `< 6` → Learning,
`< 21` → Familiar, else → Proficient.

### Unusual-activity check-ins

A teacher can't see a student's screen, but a few browser signals hint that a
correct answer may not be the student's own work. Solveki turns them into a
prompt to check in, never a finding: each signal has innocent explanations,
and a second device (a phone camera on the screen) leaves no trace at all.
The student is never told and nothing changes on their side.

- **Measuring (client).** `cardFocus.js` records raw measurements for the
  card being answered: time the page was hidden (`hidden_ms`, another tab or
  app), time it was visible but unfocused (`blur_ms`, `blurs`), and up to 10
  settled page resizes, each with the time since focus was lost, the relative
  width/height change, and whether the window or zoom changed too. They ride
  along with `POST /deck/advance/` as `focus`. The browser only measures; it
  holds no rules.
- **Interpreting (server).** `activity_signals.py` validates and clamps the
  values, then marks a correct answer `unusual` if a browser side panel
  appeared to open (the page narrowed by at least 15% within 4s of losing
  focus while the window and zoom stayed put, which is how Google Lens and
  Chrome's AI side panels look on desktop) or the page was away for 10s or
  more in total. Zooming, snapping or resizing the window doesn't count.
- **Flagging.** `maybe_flag` raises one `ActivityFlag` for a deck-day once at
  least 3 correct answers were unusual and they make up at least 30% of the
  day's graded cards, and bumps `Settings.flag_count` when it does. Admins can
  read that count in the database next to the user id, without names.
- **Showing.** `overview_summary` adds a `check_in` item ("Worth a check-in:
  …") to the teacher's Needs attention list for flags in recent days, and
  `student_detail` lists them under `check_ins`. The wording
  (`_check_in_note` in `views/teacher.py`) is built on the server and frames
  the note as a reason to talk, so none of it ships in the JavaScript students
  download.

## Student privacy

> **Status: approved 2026-11-15. Deployed to production 2026-11-30 ([rollout](#rollout)
> steps 1–3).** See [Implementation status](#implementation-status) for what's
> live and what's left (steps 4–5, sessions, and alerts). The school-facing summary
> is [docs/student-privacy-for-schools.md](docs/student-privacy-for-schools.md).
> Keep both documents' "in place / planned" status in step as items ship.

**Goal.** A student's identity (real name, email, Google account) should be
visible only to the student and to the teachers of classes they joined. The
service admin, meaning whoever holds the GCP project, the Neon database and the
Django admin, should find it **hard to get that identity, and impossible to get
it without leaving a record**. Practice data (answers, timings, SM-2 state)
stays tied to an internal user ID and is pseudonymous rather than anonymous.
That's acceptable once it can't be joined to a name without a logged step.

**What this can't promise.** An admin who can deploy code can ship a build
that copies names as they are decrypted. No server-side design prevents that.
What this design does is make every such route a recorded GCP action: a
deploy, an IAM grant, a secret access or a key use. Each lands in Cloud Audit
Logs, which the admin can't edit or delete.

### Can Google do the name lookup at runtime?

No. Storing only Google's `sub` and asking Google for the name whenever a
teacher opens a roster doesn't work, for two reasons:

- Solveki holds no Google token (see [Authentication](#authentication)). To
  look up a profile later it would need the OAuth code flow with offline access,
  plus a **refresh token** stored per user. That token is exactly the credential
  an admin *could* use: together with the client secret, it fetches the user's
  profile from anywhere, and Solveki would never see it happen. The change would
  make privacy worse.
- Even with such a token, Google's profile APIs return the *signed-in user's
  own* profile. There's no consumer API that lets a teacher's session resolve
  another person's `sub` to a name. (The Workspace Directory API can, but only
  for a domain admin inside one school's Workspace.)

So the name has to come from the student, live on Solveki's side, and be
protected there. The mapping "user ID → name" still happens only at runtime,
for an authorized viewer. The difference is that the server holds an
**encrypted** copy instead of asking Google.

### Proposed design

**1. Pseudonymous identity, no email.**

- **`user_id` is not a hash.** It's Django's auto-increment `User.id`, today and
  under this proposal. Every table's foreign key and every log line use it, and
  on its own it says nothing about who the user is. The value that changes is
  `User.username`, the field login uses to find the account.
- The login key is derived from Google's `sub`, not from the email. Emails can
  change, and an unkeyed hash of an email is easy to reverse: hash each address
  on a class list and look for matches.
- `User.username` becomes `"g_" + HMAC-SHA256(IDENTITY_PEPPER, "google-sub:" + sub)` (hex).
  Google's `sub` is the same in every app the student signs in to, so storing it
  raw would let anyone link the student's records across services. The HMAC
  can't be reversed or linked without the pepper. The pepper is held in
  **Secret Manager**, not in an env var or `.env`.
- `google_login` still checks the token and `email_verified`, but saves none of
  `email`, `name`, `given_name`, `family_name` or `picture`. `User.email`,
  `first_name` and `last_name` stay blank for every account.
- Never log a token, a request body, a name, or an email. Logs keep using
  `user.id`, as they already do. A unit test should check that the auth and
  teacher views' log records contain no email or name.
- Losing the pepper locks every user out, because `sub` isn't kept and the
  username can't be recomputed. Back it up as a second secret version. Rotating
  it is lazy: on login, compute the HMAC with both the old and new pepper, then
  rewrite the username.

**2. Display name: typed by the student, encrypted at rest.**

- At sign-up the student types the name their teacher knows them by, as they
  already do on the role step. Google's name is no longer used to fill it in.
- The name is stored only as ciphertext in a new `Settings.display_name_ct`
  (binary) field. It's sealed with AES-GCM using a **data key** (DEK) that is
  itself encrypted ("wrapped") by a **Cloud KMS** key.
- Only the Cloud Run **service account** has `cloudkms.cryptoKeyDecrypter` on
  that KMS key. The admin's own Google account does not. At startup the
  container asks KMS to unwrap the DEK and keeps the result in memory only.
- What that buys:
  - Neon console reads, `pg_dump` files, Neon branches and point-in-time
    restores, and the Django admin all show ciphertext.
  - Getting plaintext takes either running code as the service account (a
    deploy) or granting yourself decrypt rights (an IAM change). Both are
    *Admin Activity* audit-log entries, which are always on and can't be
    disabled.
  - Turn on *Data Access* audit logs for Cloud KMS and Secret Manager as well,
    so every unwrap and every pepper read is recorded.
- **What stops the admin from reading the KMS key itself.** Cloud KMS keys
  can't be exported. The key material never leaves Google's KMS service, and no
  account, including the project Owner, can download or view it. The only thing
  anyone can do with the key is ask KMS to encrypt or decrypt, and that needs
  IAM permission. What remains is the admin *using* the key, not reading it.
  The admin can use it in four ways, each of which leaves a record:

  | Admin route | What records it |
  | --- | --- |
  | Grant themselves `cryptoKeyDecrypter` | IAM change, Admin Activity log (always on, kept 400 days in the `_Required` bucket, which can't be deleted) |
  | Act as the service account (`actAs`, token creation) | IAM grant in the Admin Activity log. Token use in the IAM Credentials Data Access log |
  | Deploy code that leaks the in-memory data key or the decrypted names | Cloud Run deploy, Admin Activity log |
  | Turn off Data Access logging to hide decrypts | Audit-config change, Admin Activity log |

  The project Owner holds every one of these permissions. So in a one-person
  project the technical barrier is "every route is logged", not "impossible".
  Two steps make it stronger:
  - **Separate the duties.** Put the KMS key in a second GCP project owned by
    someone else, such as a co-maintainer, the school or a trusted adviser.
    Grant decrypt only to Solveki's service account. The Solveki admin then has
    no IAM rights on the key project at all, and changing that needs the other
    owner.
  - **Alert, don't just log.** Add log-based alerts on any IAM change to the key
    or the service account, any audit-config change, any deploy, and any admin
    `AccessEvent`. Send them to an address the admin doesn't control alone.
- Teacher display names, which students see on their class list, may stay in
  plain text. A teacher's name is in effect public to their class. Teachers
  still store no email.

**3. Decrypt in one place, for authorized viewers only.**

- One helper does all decryption:
  `reveal_names(viewer, student_ids, purpose) -> {id: name}` (a new
  `views/identity.py`). It decrypts a name only when one of these holds:
  - the viewer is that student;
  - the viewer teaches a class the student is enrolled in (the same check
    `student_detail` and `_get_owned_class` already run).
- Every teacher view that shows a name today (`class_students`,
  `class_progress`, `assignment_results`, `overview_summary`, `student_detail`,
  `_display_name`) calls this helper instead of reading `user.get_full_name()`.
  JSON payloads drop the `email` field, and the email columns in
  `ClassDetail.jsx` and `StudentDetail.jsx` are removed.
- Teachers keep everything they need to find who needs help (the needs-help
  list, overdue work, band grids, student detail), because names are decrypted
  per request for them.
- Two students with the same name in one class can be told apart: teachers get
  an optional per-enrollment **note**, such as "period 3" or a last initial,
  encrypted the same way.

**4. An audit trail for every reveal.**

- A new append-only `AccessEvent` model records each reveal, one row per
  request rather than one per name: `at`, `actor_id`, `actor_kind`
  (`self` / `teacher` / `admin`), `purpose` (such as `class_roster` or
  `student_detail`), `student_ids`, `request_path`.
- Each row is also written to Cloud Logging, routed to a log bucket with a
  **locked retention policy**. Locked buckets can't be deleted or shortened, so
  an admin who edits or wipes the `AccessEvent` table in Neon still leaves the
  Cloud Logging copy intact.
- Teacher reveals are routine and recorded at low cost. The trail exists mainly
  for the admin path.

**5. A break-glass path for the admin.** When an admin truly needs a student's
name (a parent's request, a safety issue, an account-deletion dispute):

- They run a Cloud Run **job**, `manage.py reveal_student <user_id> --reason
  "<ticket/explanation>"`, using the service account. They don't decrypt
  locally.
- The command refuses to run without a reason. It writes an `AccessEvent`
  with `actor_kind = admin` and the reason, and prints only the one name asked
  for.
- The job execution itself also shows up in GCP audit logs.
- The Django admin gets a custom `UserAdmin` and updated `SettingsAdmin` and
  `ProblemReportAdmin` that display IDs and roles only and drop email search.
  The admin site never decrypts.

**Finding the `user_id` for an issue reported offline.** With no email or name
stored, an admin can't search by either. Use these routes, in order:

1. **The student quotes their Support ID.** The Settings page shows
   `Support ID: <user.id>`. It's also shown next to each student in the
   teacher's roster and student detail. A student who can still sign in, or
   their teacher, reads it out, and the admin works from that ID. No reveal
   happens and nothing personal changes hands.
2. **In-app reports carry the ID already.** `ProblemReport` rows hold `user_id`,
   so "Report issue" needs no lookup.
3. **Teacher view of the student.** For a student who can't sign in, their
   teacher finds them by name (an ordinary teacher reveal) and passes on the
   Support ID.
4. **Audited lookup by email, as a last resort.** Store
   `Settings.email_lookup = HMAC-SHA256(IDENTITY_PEPPER, "email:" + lowercased email)`,
   recomputed on each login because emails can change. Without the pepper,
   which sits in Secret Manager and only the service account can read, the
   column can't be searched. The admin runs a Cloud Run job,
   `manage.py find_user --email <address> --reason "<ticket>"`. It prints the
   matching `user_id`, or nothing, and writes an admin `AccessEvent` with the
   reason.

   Even a successful lookup shows only that this email has an account. The
   name still needs `reveal_student`, which is a second audited step. This
   lookup is optional. Leave it out and route 4 doesn't exist, at the cost of
   a student who can't sign in and has no teacher being impossible to find.

**6. Close the session-hijack gap.** Because `django_session.session_key` is
stored in plain text, a database read is enough to act as a teacher. Two
options:

- **(a, recommended)** Use the `signed_cookies` session engine with a short
  `SESSION_COOKIE_AGE` (say 7 days) and keep `SECRET_KEY` in Secret Manager.
  Forging a login then requires a Secret Manager read, which is audited,
  rather than a database read, which isn't. The cost: logout can't revoke a
  copied cookie before it expires.
- **(b)** Keep database sessions behind a small custom backend that stores
  `sha256(session_key)`, so the table never holds a usable key.

Even when an admin does get into a teacher's account, every name they view
still creates teacher-labelled `AccessEvent` rows. Logging `iat` and the
client IP hash alongside makes an unusual session easy to spot.

**7. Other personal data to tidy up.**

- `ProblemReport.details` and `AnswerRecord`/`ProblemReport.user_answer` are
  free text a student could put their name in. Show a "don't include personal
  info" hint under the report box, and treat these fields as pseudonymous
  rather than anonymous.
- `RequestLoggingMiddleware` logs `get_full_path()`. The query strings in use
  (`today`, `assignment`, `month`) contain nothing personal; keep it that way,
  and never put an email or name in a URL.

### Rollout

1. Create the infrastructure and point Cloud Run at it:
   - a Cloud KMS key, granting `roles/cloudkms.cryptoKeyEncrypterDecrypter` to
     the Cloud Run service account only. Set its resource name as the
     `NAME_KMS_KEY` env var. There's no data key to create: the service
     generates one on first use and stores it only in wrapped form;
   - Secret Manager secrets for `IDENTITY_PEPPER` (random, 32+ bytes) and
     `SECRET_KEY`, exposed to the service as env vars;
   - Data Access audit logs for KMS and Secret Manager;
   - the locked log bucket, with a sink for `logName` ending in `myapp.audit`
     lines. The audit logger writes to stdout, so match on the text
     `"event": "name_reveal"`.

   The new code refuses to start without `DEBUG` unless both env vars are set,
   so this step has to come first.
2. Ship the code with both read paths: the helper decrypts `display_name_ct`
   when it's set and otherwise falls back to the old plain-text name.
3. Run a migration job (a Cloud Run job, as the service account) that:
   - encrypts each user's current first and last name into `display_name_ct`;
   - rewrites `username` from raw `sub` to its HMAC (e2e and seeded test users
     are skipped);
   - fills `email_lookup` from the current email, if the audited email lookup
     is adopted;
   - blanks `email`, `first_name` and `last_name`.
4. Remove the fallback and the `email` fields from the API and UI. Update
   `seed_demo_sm2` and the seed scripts to write encrypted names.
5. **Purge the old plain-text copies.** Delete Neon branches made before the
   migration and let the point-in-time-restore window pass, or shorten it.
   Delete any local `pg_dump` files. Until then, the old names can still be
   restored from history.

### Implementation status

Merged to `main` and live in production since 2026-11-30 (Cloud Run revision
`solveki-backend-00024`, with the frontend on Vercel):

- **`myapp/privacy.py`** holds all of it:
  - `login_key` and `email_lookup_key`: HMACs under `IDENTITY_PEPPER`, kept
    apart by labels (`google-sub:` / `email:`). The doc's separate
    `LOOKUP_PEPPER` turned out unnecessary;
  - AES-GCM `encrypt_name` / `decrypt_name`, bound to the user's ID;
  - the KMS-wrapped data key, created in-service and stored in `WrappedKey`.
    It's unwrapped over Cloud KMS's REST API with `google-auth`, so there's no
    new SDK;
  - `reveal_names`, `reveal_for_admin`, `scrub_legacy_identity`;
  - `record_access`, which writes the `AccessEvent` row and the `myapp.audit`
    log line.
- **Login.** `google_login` stores nothing from the token except the two hashes.
  On first login after the change it rewrites a legacy raw-`sub` username and
  scrubs the stored email and plain-text name.
- **Sign-up.** Both roles now type their name on the role step, because
  Google's name is no longer kept. A student's name is stored encrypted, a
  teacher's in plain text.
- **Teacher views.** Every name goes through `reveal_names`, and `email` is
  gone from every payload.
- **Support ID.** The roster and student detail show the Support ID, and the
  Settings page shows the user's own.
- **Audit scope.** A user seeing their own name isn't audited, because nobody
  else's data is involved.
- **Django admin.** The User, Settings and ProblemReport admins show IDs only
  and search by `=id`. The `AccessEvent` admin is read-only.
- **Commands.** `reveal_student`, `find_user` and `privacy_migrate`.
- **Report box.** It now asks students not to include personal information.

Still to do:

Rollout done (2026-11-30):

- **Step 1, infrastructure.** The Cloud KMS key `display-names` (key ring
  `solveki`, `us-central1`) is usable only by the Cloud Run service account.
  `IDENTITY_PEPPER` and `SECRET_KEY` are Secret Manager secrets. Data Access
  audit logs are on for KMS and Secret Manager. The `name-reveal-audit` log
  bucket is locked with 400-day retention, and a sink routes `name_reveal`
  lines into it.
- **Step 2, code.** Deployed with both read paths.
- **Step 3, migration.** The `privacy-migrate` Cloud Run job ran once for real.
  It hashed 5 usernames, scrubbed 32 accounts and created the wrapped name key.
  The job is left set to `--dry-run`.

- [Rollout](#rollout) step 4: removing the plain-text fallback for students,
  now that the migration has run;
- rollout step 5: purging Neon branches and point-in-time history from before
  the migration, which still hold the old plain-text names and emails;
- section 6 (sessions);
- the log-based alerts and the separate key project from section 2.

### A stronger option for later: teacher-held keys

To keep names away from the server entirely, the teacher's browser would
create a key pair for each class and keep the private key in IndexedDB, with a
passphrase-protected backup stored on the server. A joining student's browser
encrypts their name to the class's public key, and only the teacher's browser
can decrypt it. The service would then hold nothing it can read. Shipping a
malicious frontend build would remain an attack, though a Vercel deploy is also
logged. The costs:

- a teacher on a new device needs the passphrase;
- a lost key means students re-enter their names;
- adding a co-teacher means re-wrapping the class key;
- the server can no longer sort or search by name.

This is worth doing only if the KMS design above proves too weak in practice.

## Frontend (React 19 + Vite 8)

Located at `frontend/` (top-level, a sibling of `backend/`). Uses KaTeX for
math rendering and oxlint for linting. `App.jsx` is a top-level hash router
(`#/page`, `#/page/42` for the detail pages, and `?key=value` params for page
context such as `?class=3` or `?tab=progress`; see `router.js`, no router library).
`LoginPage` shows when unauthenticated; a brand-new user then hits `RolePicker`
before entering the app. The set of reachable pages is **keyed by role**
(`STUDENT_PAGES` / `TEACHER_PAGES`), so a student can't navigate to a teacher
page by editing the URL — and the backend enforces the same on every endpoint.

- **Student pages.** Practice UI in `MathProblem.jsx` /
  `MathProblemDisplay.jsx` / `MathProblemResponse.jsx` (problem rendering, answer
  box, two-attempt flow). The answer box is `MathAnswerField.jsx`, a MathLive
  math field ("/" stacks a fraction, "^" raises an exponent, `sqrt`, `pi`,
  `theta`, `>=`, `abs`, `oo` draw their symbols) with a button row for the
  same. MathLive loads in its own chunk on first use; until it loads, or if it
  fails, the box is a plain text field. `mathAnswer.js` turns the field's LaTeX
  into the plain text the generators write solutions in (`\frac{3}{4}` →
  `3/4`, `6\sqrt{2}` → `6*sqrt(2)`, `2\frac{1}{2}` → `5/2`), so the graders
  never see LaTeX. A wrong answer returns focus to the box. Cards whose problem
  can be in either angle unit show a degrees/radians dropdown (see
  [Angle units](#angle-units)), and `cardFocus.js` measures page focus for the
  [check-ins](#unusual-activity-check-ins). The card's top-right "Watch Video ↗" link opens the
  backend-sent `learn_more_url` in a new tab, on both the question face and
  the wrong-answer face. Course selection is in `CourseList.jsx` / `CourseBar.jsx`;
  hovering or clicking a topic name there (and in the teacher's
  `AssignmentTopicPicker.jsx`) opens `TopicExample.jsx`, a popover with a
  freshly generated example problem, its answer and its steps, fetched from
  `GET /topics/<id>/example/` once per topic per session;
  `Dashboard.jsx`; the onboarding `Diagnostic.jsx`; `Assignments.jsx` (opening an
  assignment routes to its deck; its topics are already in the student's selection); `StudentClasses.jsx`.
  The student top bar has Review · Dashboard · Available Courses · Classes ·
  Assignments · Settings; there is no Practice page. Review (`#/review`) is the
  student's home page and shows `MathProblem` on the review deck. An
  assignment's deck is `MathProblem` with an `assignmentId` (`#/math/<id>`),
  opened only from Assignments, which stays highlighted in the top bar; its
  "Back to assignments" button returns there. A bare `#/math` (an old link)
  lands on Review.
- **Teacher pages.** The top bar has Overview · Classes · Assignments · Guide ·
  Settings; detail pages carry breadcrumbs back to where they belong.
  - `TeacherOverview.jsx` (Overview): KPI tiles, Needs attention, Due soon, Topics
    to revisit, and the `ProficiencyTrend.jsx` familiarity-over-time chart.
  - `ClassList.jsx` / `ClassDetail.jsx`: the class page has Students, Progress
    (`ClassProgressGrid.jsx`, the students x topics grid with "Hide names" for
    projecting), Assignments and Settings tabs.
  - `StudentDetail.jsx`: alerts, practice tiles with class benchmarks,
    assignments, a topics table, Prev / Next through the roster, print report.
  - `TeacherAssignments.jsx` (with the shared `AssignmentsTable.jsx`) /
    `AssignmentBuilder.jsx` / `AssignmentDetail.jsx` (status counters that filter
    the table, Students / Topics tabs).
  - `TeacherGuide.jsx`, which new teachers land on first.
  - Shared pieces live in `ui/`: `PageHeader`, `StatusChip` (status is always an
    icon + label), `StatusCounters`, `Tabs`, `OverflowMenu`, `ConfirmDialog`
    (destructive actions ask first), `KpiTile`, `useSortable`, and `format.js`.
  - Styling: `tokens.css` holds the design tokens (font stack, ink/line/surface,
    one brand blue, status colors, and the teacher proficiency ramp). Teacher
    pages show bands on a single blue ramp (`BANDS` in `BandBar.jsx`) so a level
    never borrows a status color; student pages keep `TopicProgress`'s palette.

Auth helpers (including the `apiFetch` credentialed wrapper) live in `auth.js`.

## Testing

Three layers. Backend unit tests (`backend/myapp/tests/`) and frontend unit
tests (Vitest, colocated `*.test.jsx`) cover units in isolation; for the
decks, see [Tests](#tests) under spaced repetition, and on the frontend
`MathProblem.test.jsx` (the review deck and assignment decks) and
`App.test.jsx` (routing: Review as the student home, assignment decks opened
from Assignments). A Playwright
end-to-end suite (`frontend/e2e/`) drives a real browser through the built SPA
against a live Django API, covering the login gate, topic selection, the daily
deck flow, and settings. Since Google OAuth can't run headless, E2E auth goes
through `POST /auth/test-login/`, gated behind `ENABLE_TEST_LOGIN` (404 when
off) and resetting the shared test user's state on each call. The suite runs
serially (one shared backend user → no DB isolation between tests) and has its
own CI workflow (`.github/workflows/e2e-tests.yml`). See the README for how to
run it.

## Deployment

The app runs entirely on free tiers, split across three services chosen so that
nothing has to stay always-on:

```mermaid
flowchart LR
    U([Browser])
    FE["Frontend (Vercel)<br/>Vite SPA, static assets on CDN"]
    BE["Backend (Cloud Run)<br/>Django + Gunicorn"]
    DB[("Database (Neon)<br/>Postgres")]
    G["Google Identity Services"]

    U -- "loads SPA (HTTPS)" --> FE
    U -- "JSON API calls<br/>(HTTPS + session cookie)" --> BE
    U -- "Sign in with Google" --> G
    BE -- "TLS" --> DB
    BE -. "fetches public signing certs" .-> G
```

- **Frontend → Vercel.** The Vite SPA builds to static assets (`npm run build`
  → `dist/`), which Vercel serves from its CDN.
- **Backend → Google Cloud Run.** Cloud Run runs a container that listens for
  HTTP on `$PORT`; it scales to zero when idle (so an unused app costs nothing)
  and its always-free quota does not expire. It was chosen over the two
  serverless options that first come to mind: **Firebase** can't run a Django
  WSGI app at all (its functions are Node/Flask-shaped and event-triggered), and
  **AWS Lambda** can only via an adapter (Mangum) plus VPC networking and
  native-dependency packaging. Cloud Run runs our existing Gunicorn/WSGI app
  *unchanged* — the same `config.wsgi:application` a normal server would use — so
  no serverless-specific code enters the project.
- **Database → Neon Postgres.** Neon is managed, serverless Postgres on a
  free-forever tier that also scales to zero, matching Cloud Run. It replaces the
  dev SQLite file (see below for why SQLite can't follow us to production).

### The environment-variable principle

Every production behavior is gated behind an environment variable with a
development-friendly fallback. **With no env vars set the app behaves exactly as
it does on a developer's machine** (SQLite, `DEBUG` on, `Lax` cookies over
HTTP); Cloud Run supplies the env vars that flip each setting into its production
form. This keeps `python manage.py runserver` working with zero configuration
while the same `settings.py` serves production.

| Env var | Unset (local dev) | Set (Cloud Run) |
| --- | --- | --- |
| `SECRET_KEY` | insecure `django-insecure-…` fallback | strong per-deploy secret |
| `DEBUG` | `True` | `0` (off) |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | the `*.run.app` host |
| `DATABASE_URL` | local `db.sqlite3` | Neon Postgres URL |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173` | the Vercel origin |
| `CSRF_TRUSTED_ORIGINS` | (empty) | the Vercel origin |
| `GOOGLE_OAUTH_CLIENT_ID` | from `.env` | set directly |

### `SECRET_KEY`

`SECRET_KEY` is Django's cryptographic signing key. Django uses it to sign
anything a user shouldn't be able to forge — session cookies, CSRF tokens,
password-reset tokens, and other signed values. If the key leaks, an attacker
can mint valid session cookies and impersonate any user, so it must be secret
and unpredictable. The project ships a `django-insecure-…` placeholder (fine for
local dev, and it's in git), but production reads a real key from the
environment: `SECRET_KEY = os.environ.get('SECRET_KEY', <local fallback>)`. The
deploy generates a fresh one with `python -c 'import secrets;
print(secrets.token_urlsafe(50))'` and passes it as a Cloud Run env var, so the
real key never lives in the repo.

### Database: `dj-database-url` (SQLite stays the local default)

SQLite is a single file on local disk. Cloud Run's filesystem is **ephemeral and
per-instance** — wiped when an instance recycles, and not shared between the
parallel instances Cloud Run spins up under load — so a `db.sqlite3` there would
silently lose writes. Production therefore needs a networked database (Neon),
which every instance connects to over TLS.

Rather than branch on the environment by hand, the `DATABASES` setting delegates
to `dj-database-url`:

```python
DATABASES = {
    'default': dj_database_url.config(
        default=f'sqlite:///{BASE_DIR / "db.sqlite3"}',
        conn_max_age=600,
        ssl_require=os.environ.get('DATABASE_URL', '').startswith('postgres'),
    )
}
```

`dj_database_url.config()` reads the `DATABASE_URL` env var and parses that one
connection string into the verbose dict Django expects (engine, name, host,
user, …). The `default=` argument is used **only when `DATABASE_URL` is unset**,
and it points at the local SQLite file — so a developer's `runserver` is
unchanged, while Cloud Run's `DATABASE_URL` switches the app to Postgres with no
code edit. `conn_max_age=600` keeps a connection alive up to ten minutes so
requests reuse it instead of paying network-connection latency every time;
`ssl_require` forces TLS, but only for Postgres (the local SQLite file has no
network to encrypt).

### Static files: WhiteNoise + `STATIC_ROOT`

Django does not serve static files (the Django admin's CSS/JS, etc.) in
production — in development `runserver` does it as a convenience, but the real
WSGI app expects a separate web server or CDN in front. Cloud Run has no nginx,
so the app serves its own static files via **WhiteNoise**:

- `python manage.py collectstatic` copies every app's static files into one
  directory, `STATIC_ROOT` (`backend/staticfiles/`). This runs at image-build
  time in the Dockerfile, so the files are baked into the container.
- `whitenoise.middleware.WhiteNoiseMiddleware` (placed immediately after
  `SecurityMiddleware`) serves files from `STATIC_ROOT` on matching requests.
- The `CompressedManifestStaticFilesStorage` backend gzip-compresses each file
  and adds a content hash to its name (e.g. `admin.abc123.css`) so browsers can
  cache aggressively yet still pick up changes.

### CSRF and cross-site cookies

In production the SPA (`*.vercel.app`) and the API (`*.run.app`) are on
different sites, which changes how the session cookie and CSRF protection must
be configured versus local dev (where both sit on `localhost`):

- **Session cookie.** Locally it's `SameSite=Lax` over HTTP. In production it
  must be `SameSite=None; Secure` — `None` so the browser sends it on cross-site
  requests, `Secure` because browsers require that pairing (and only send it over
  HTTPS). These flip on automatically when `DEBUG` is off.
- **CORS.** `CORS_ALLOWED_ORIGINS` lists the Vercel origin and
  `CORS_ALLOW_CREDENTIALS = True` lets the browser include the session cookie on
  cross-origin calls — the counterpart to the frontend's `credentials: 'include'`
  in `apiFetch` (`frontend/src/auth.js`).
- **CSRF.** For state-changing requests Django checks the request's origin
  against `CSRF_TRUSTED_ORIGINS`, so the Vercel URL must be listed there or those
  requests are rejected.
- **Proxy scheme.** Cloud Run terminates TLS at its proxy and forwards the
  original scheme in `X-Forwarded-Proto`. `SECURE_PROXY_SSL_HEADER` tells Django
  to trust that header so it knows the request was HTTPS — without it Django
  thinks the request is plain HTTP and refuses to set `Secure` cookies.

### Build and deploy mechanics

- **Backend.** A `Dockerfile` (`python:3.13-slim` → `pip install .` →
  `collectstatic` → `gunicorn --bind :$PORT config.wsgi:application`) defines the
  image. Deploy from the `backend/` directory with the service named explicitly:
  `gcloud run deploy solveki-backend --project solveki --region us-central1
  --source .`. Naming it matters — a bare `gcloud run deploy` defaults the service
  name to the current folder, which creates a *new* service (new URL) instead of
  redeploying. Production config (secret, database URL, allowed hosts, origins) is
  passed as Cloud Run env vars.
- **Database.** A Neon project provides the Postgres instance; use its **pooled**
  connection string (host contains `-pooler`) for serverless compute. Migrations
  are a **separate step from the code deploy** and must be run against Neon
  whenever a deploy includes a new migration (`DATABASE_URL=… python manage.py
  migrate`). The deployed image does *not* run `migrate` on boot, so shipping code
  that references a new column without applying its migration first 500s every
  request that touches that table (`UndefinedColumn`) until the migration is run.
  The reverse also bites: migrating ahead of the deploy left a NOT NULL column
  without a default that the old code couldn't insert into, which broke
  sign-up on 2026-11-30. So deploy and migrate together, and give new columns
  a `db_default` so code that predates them can still insert rows. CI's
  schema-compatibility job runs main's tests against each branch's migrated
  schema to catch this before it ships.
- **Idle connections.** Neon drops idle connections when its compute
  suspends, and reusing a dead one failed the first request after a quiet
  spell ("SSL connection has been closed unexpectedly"). Connections are kept
  at most 60s (`conn_max_age=60`) and health-checked before reuse
  (`conn_health_checks`). `test_db_resilience.py` kills the connection
  server-side, as Neon does, and checks sign-in still works, and
  `staging-idle-check.yml` idles the staging backend past Neon's suspend before
  requiring every request to succeed. Sign-in in the SPA also retries once on a
  5xx or network error.
- **Staging first.** New code reaches the `staging` branch, and the staging
  frontend and backend (`solveki-backend-staging`), before `main`. A pull
  request then promotes `staging` to `main`; branch protection on `main`
  requires the `from-staging` check from `promotion-gate.yml`, which fails any
  pull request whose source isn't this repo's `staging`. After the merge,
  production's backend is redeployed and migrated from `main`.
- **Frontend.** Vercel builds with root directory `frontend`, framework preset
  Vite. `VITE_API_URL` (the Cloud Run URL) and `VITE_GOOGLE_CLIENT_ID` are set as
  build-time env vars — Vite inlines `VITE_*` values at build time.
- **Google OAuth.** The deployed Vercel (and Cloud Run) URLs must be added to the
  OAuth client's *Authorized JavaScript origins* in the Google Cloud Console, or
  Google sign-in is rejected.

## The math generator system

Every topic's problems come from a **generator**: a Python function that draws
random numbers and returns one problem, its answer, and a worked solution. All
360 seeded topics are served by Solveki's own generators in
`backend/myapp/generators/` (about 30 category modules).

### Background: from library to first-party

The app started on the [mathgenerator](https://github.com/lukew3/mathgenerator)
library, first as a vendored fork, then (commit *"De-vendor mathgenerator, add
generator contract tests"*) as the pip dependency `mathgenerator==1.5.0` plus
three first-party generators. The library's generators had answers students
couldn't type (matrices, sets, `\infty`), missing rounding or format
instructions, broken rendering, some wrong answers, and no way to explain a
solution. So every seeded topic now has a local generator. New topics are
written locally, and the `lib_*_gen.py` modules override, under the same
names, the library generators that topics still used.
`test_every_seeded_topic_uses_a_local_generator` keeps it that way.
`mathgenerator` remains a dependency only as the resolver's fallback (below).

### The generator contract

A generator is a **zero-required-arg callable that returns `(problem,
solution, steps)`**:

- `problem`: a string. LaTeX in `$...$` is rendered with KaTeX. When the answer
  isn't always a plain integer, the problem ends with one sentence stating the
  format ("Express your answer as a fraction in the form a/b.", "Round your
  answer to the nearest thousandth.", "Format your answer as (x, y).").
- `solution`: what the student must **type**. The answer box matches it
  exactly (or numerically), so it has no LaTeX commands (`\frac`, `\sqrt`,
  `\times`, ...), no matrices or set braces, and no trailing `.0`. Allowed:
  integers, decimals to the nearest thousandth, `a/b`, `a^b`, `(x, y)`, ASCII
  relations (`>=`, `!=`), `m*10^e`, `y = mx+b`, and comma-separated lists.
  Build numbers with the `_format.py` helpers: `num` (rounds half-up to three
  places, drops `.0`), `frac` / `frac_from`, and `pair`.
- `steps`: a list of `{"text", "math"}` dicts built with `_steps.Steps`, shown
  behind "See step-by-step solution" once the student has missed both
  attempts. Steps may use any LaTeX. The writing guide is the
  `generators/__init__.py` docstring: 2–6 steps using the problem's own
  numbers, name the rule first, and end with `s.answer(solution)`.

Generators declare tunable keyword parameters (`min_*`/`max_*`, degree, count)
with review-level defaults, but must be callable with none.

**Round only at the end.** Neither answers nor steps reuse a rounded
intermediate. Steps keep exact values (fractions, roots, full terminating
decimals), and the answer is rounded once, by `num`, from the unrounded value.
Inside `track_rounding`, `num` also records the *truncated* form, which the
server stores as the card's `alternatives`, so a student who truncates to the
stated place (2.666 for 8/3) is also marked correct.

**Exact values.** A rounded answer whose exact value has a radical or pi
(unit-circle sines, cosines, tangents and coordinates) also lists it with
`_accept.exact(...)`, stored as an `exact:` alternative holding the value to
full precision. Typed text with a radical or pi (`sqrt(2)/2`, `1/sqrt2`,
`√2/2`, also after the question, as in `sin(pi/4)=sqrt(2)/2`) is parsed
(numbers, `sqrt`, `pi`, `+ - * / ^` and parentheses only) and must equal that
value *and* be simplified, as a typed fraction must be in lowest terms, so
`2sqrt3/6` and `sqrt(8)/4` are wrong. `answers.py` and the frontend's
`answerMatch.js` implement the same rules, kept in step by the shared cases in
`frontend/src/answerCases.json`.

### Angle units

Trig problems that make sense in either unit can be served in degrees or
radians. A generator that supports both calls `angle_unit()`
(`generators/_angles.py`), which returns the student's choice while the deck
builds a card, and its own default outside one (tests, `preview_steps`).
Calling it is also what marks the problem as switchable, so only those cards
show the dropdown. Picking a unit (`POST /deck/angle-unit/`) saves it to
`Settings.angle_unit`, which later cards follow, and remakes the current card
in the new unit: same topic and question type, new numbers. Attempts already
used still count, and a card whose solution has been revealed can't switch
(409), since that would hand out a fresh problem with the answer in view.

The resolver still accepts a 2-tuple `(problem, solution)`, served with empty
steps, which is what library generators return.

### The local registry and package init

Local generators register themselves by name with a decorator
(`generators/_registry.py`):

```python
# name -> generator callable. Populated by @register at import time.
LOCAL_GENERATORS = {}

def register(fn):
    """Register `fn` under its own name. Raises on a duplicate name."""
    name = fn.__name__
    if name in LOCAL_GENERATORS:
        raise ValueError(f"Duplicate local generator name: {name!r}")
    LOCAL_GENERATORS[name] = fn
    return fn
```

Registration only happens when a module is imported, so `generators/__init__.py`
imports every module for its side effects, in three groups: the category
modules (`arithmetic`, `prealgebra`, `algebra1`, `geometry_hs`, `calculus`,
...), the `lib_*_gen` library overrides, and the `*_variants` modules. A new
module must be added there, or its generators never register.

### Variants: several question types per topic

`generators/_variants.py` lets one topic ask its concept in more than one way.
`@with_variants` turns a generator into a dispatcher whose original body is
the `classic` variant, and `@gen.variant("name")` attaches more. Each variant
is a private, unregistered function with the same contract. The dispatcher
picks one at random, still takes no required arguments, and accepts
`variant="name"` to force one, for tests and `preview_steps`. Every
Pre-Calculus and AP Calculus topic also has AP-exam-style variants, added with
`@gen.ap_variant("ap_...")` in the `ap_style_*.py` modules. Where a topic has
them, AP-style variants are served 50% of the time, classic 30% and the rest
20%. Everywhere else classic has weight 2 and every other variant weight 1. [docs/generator-variations.md](docs/generator-variations.md)
lists what each topic's variants should ask.

### An example generator (`generators/algebra.py`)

```python
@register
@with_variants
def vertex_form(min_val=-10, max_val=10, min_a=-5, max_a=5):
    r"""Vertex of a Quadratic in Vertex Form ..."""
    a = random.choice([i for i in range(min_a, max_a + 1) if i != 0])
    h = random.randint(min_val, max_val)
    k = random.randint(min_val, max_val)
    h_str = f"x{'+' if -h >= 0 else '-'}{abs(h)}" if h != 0 else "x"
    a_str = "" if a == 1 else ("-" if a == -1 else str(a))
    problem = f"Find the coordinates of the vertex of $y={a_str}({h_str})^2{'+' if k >= 0 else '-'}{abs(k)}$"
    solution = f"$({h}, {k})$"

    s = Steps()
    s.step("A quadratic in vertex form $y=a(x-h)^2+k$ has its vertex at $(h, k)$.")
    ...  # one step each for reading off h and k
    s.answer(solution)
    return problem, solution, s.done()
```

Preview any generator's output and steps with
`python manage.py preview_steps <generator_name>`.

### Resolving a name to a generator (`views/problems.py`, `_make_problem_for_topic`)

```python
# Prefer our own generators, then fall back to the mathgenerator library.
generator = LOCAL_GENERATORS.get(name) or getattr(mathgenerator, name, None)
if generator is None:
    # Unknown name (renamed/removed by a library upgrade) -> no problem,
    # rather than 500-ing the student.
    return None
with track_rounding() as rounding:
    problem, solution, *rest = generator(**kwargs)
    steps = rest[0] if rest else []
    made = _finish_problem(problem, solution, steps)
made["alternatives"] = _truncated_alternatives(made["solution"], truncations(rounding))
made["topic_id"] = topic.id
```

Because local names win, an override in `lib_*_gen.py` replaces the library
generator of the same name. `_finish_problem` strips the solution's `$` and
rounds any long decimal in the problem and solution to the nearest thousandth,
adding "Round to the nearest thousandth if necessary." when that changed the
answer. It leaves the steps' exact values alone. Both `mathgenerator` and the
generators package are imported inside the functions that need them, so tests
and management commands that never make a problem don't pay for sympy. The
server doesn't wait for the first problem, though: `config/wsgi.py` imports
them and makes one problem per generator at startup (`warm_generators`).

#### Startup warm-ups

Everything the first request on a new server process would otherwise pay for
is done in `config/wsgi.py`. gunicorn runs it with `--preload`, inside Cloud
Run's startup CPU boost and before the instance takes traffic:

- **Generators** (`problems.warm_generators`): importing sympy, scipy and
  mathgenerator in the first `/deck/` request made it take 12.8 s in production
  on 2026-12-22 (about 17 s on 2026-12-03 and 2026-12-08).
- **Database and name key** (`myapp/startup.py`): the first `/auth/me/` took
  14.3 s on 2026-12-22, opening a database connection to a Neon compute that
  had suspended and unwrapping the name-encryption key with KMS. Startup opens
  a connection and loads the key, which gunicorn's forked worker inherits, then
  closes the connection so the two processes don't share it.

A warm-up that fails logs `Warm-up: ...` and startup carries on, so a KMS or
database outage can't stop the server from starting. The `cold start` log line
reports each warm-up's time and result, and the staging deploy fails if either
the database or the key warm-up didn't succeed.

Each request's log line and `Server-Timing` header split out time in queries,
the query count, and time spent opening connections (`config/db/base.py`).
`scripts/perf/perf_check.py` checks latency budgets on staging after each deploy
and, from `staging-idle-check.yml`, after an idle spell long enough for Neon to
suspend.

### Wiring topics to generators (`management/commands/seed_topics.py`)

`Topic.generator_name` is the only link. The `TOPICS` seed list maps each topic
name to a registered generator name, and `seed_courses.py` then groups topics
into courses:

```python
("Addition of two numbers", "addition"),       # lib_arith_gen override
("Convert minutes to hours and minutes", "arith_minutes_to_hours"),
("Vertex of a Quadratic in Vertex Form", "vertex_form"),
```

### Learn more links (`learn_more.py`)

Every topic has a "Learn more" link to a video that teaches it, stored in
`Topic.learn_more_url`. Seeded data has one owner per field, either the code or
the admin, and the seed command respects that:

- **`generator_name` is owned by code.** `seed_topics` overwrites it on every
  run to match `TOPICS`, since a generator only exists in code.
- **`learn_more_url` is owned by the admin.** `seed_topics` writes the default
  from `LEARN_MORE_VIDEOS` (generator name → YouTube ID) only while the link is
  blank. Once set, reseeding never changes it, so an admin's choice survives.

So changing a default in `learn_more.py` affects only new topics and topics
whose link is blank. To change an existing topic's video, edit it in the admin
(**Topics** list, editable inline), or clear the link and reseed. The admin
field is a URL field, so any resource works, not only YouTube.

Databases that existed before the field was added get their links from data
migration `0019_fill_topic_learn_more_url`. It fills only blank links, from its
own frozen copy of the video IDs, so later edits to `learn_more.py` can't change
what the migration does.

The defaults are Khan Academy videos wherever one exists. They were matched
against a crawl of Khan Academy's math courses:
- [docs/khan_academy_math_catalog.md](docs/khan_academy_math_catalog.md) is the
  full catalog of each video's title, summary, Khan Academy URL and YouTube URL.
- [docs/khan_academy_coverage_gaps.md](docs/khan_academy_coverage_gaps.md) lists
  the lessons Khan Academy teaches that Solveki has no topic for, and the
  Solveki topics with no Khan Academy video, which fall back to another
  educational YouTube channel.
- [docs/ka-crawl/](docs/ka-crawl/) holds the scripts that produced them. They
  use headless Playwright, because Khan Academy blocks plain HTTP clients, and
  Khan Academy's internal GraphQL queries, whose hashes can change when the
  site is redeployed.

Tests: `test_learn_more` fails if a seeded generator has no default or a
default is keyed by an unknown generator. `test_seed_topics` covers the
fill-only-when-blank rule and the data migration, and `test_admin` covers
editing the link.

### Generator tests

`myapp/tests/test_generators.py` covers every generator and variant
automatically:

- **`SeedGeneratorContractTests`**: every seeded `generator_name` exists
  (`test_names_exist`), is a local generator
  (`test_every_seeded_topic_uses_a_local_generator`), and produces output
  (`test_names_produce_output`, retrying up to 5 times under a fixed seed so a
  degenerate random draw can't flake CI).
- **`LocalGeneratorTests`**: every registered generator and variant returns a
  non-empty string problem and solution, and output is stable under a fixed
  seed.
- **`ServedProblemQualityTests`**: runs every seeded topic and variant through
  `_make_problem_for_topic` over many samples and rejects anything a student
  couldn't type or would see broken: LaTeX commands, set or list brackets or
  e-notation in the solution, decimals past three places, and unbalanced `$`
  in the problem.
- **`StepsReachAnswerTests`** / **`ServedStepsTests`**: the last step states
  the served answer, steps are served unrounded, and a generator without steps
  serves `[]`.

Math correctness is tested per module in `test_<module>_math.py`. Each test
parses the generated problem, recomputes the answer independently over about
2000 seeded samples, and compares. Unpack generators with `gen()[:2]`, and
don't compute expected values with Python's `round` (banker's rounding):
`num` rounds half-up, so 0.0625 → 0.063. Rounding and truncated alternatives
are covered by `test_rounding.py`.

## How generators are exposed via the API

There is **no endpoint that lists generators**. They are exposed indirectly
through topics: `view_courses` / `view_course_topics` return topics (including
`generator_name`) with per-user selection state, and the frontend lets the user
select topics. The deck builds each day's cards by calling
`_make_problem_for_topic` for the selected topics (weighted by how due each
is) and stores each `{problem, solution, alternatives, steps, topic_id}` on
the `DailyDeck`. The client gets the problem only. The solution and steps are
sent once the student has used both attempts, and `check_answer` accepts the
solution or any of its `alternatives`. Unknown names degrade gracefully to "no
problem".

## Adding a new custom generator

1. Write `@register def foo(): ... return problem, solution, steps` in the
   appropriate category module under `backend/myapp/generators/` (or a new
   module), following the contract above. To add a question type to an
   existing topic, attach a variant in its `*_variants.py` module instead.
2. If it's a new module, import it in `generators/__init__.py` so its
   `@register` runs.
3. Add a `("Some Topic", "foo")` entry to `TOPICS` in `seed_topics.py`, and
   the topic to its course in `seed_courses.py` (and its unit in
   `diagnostic_config.COURSE_UNITS`). If it's SAT or ACT content, also add
   it to that course's unit in `COURSE_UNITS`.
4. Add a default "Learn more" video for `foo` to `LEARN_MORE_VIDEOS` in
   `learn_more.py` (`test_learn_more` fails until you do). See
   [Learn more links](#learn-more-links-learn_morepy) for how the seed applies it.
5. Check the wording with `python manage.py preview_steps foo`, and add a
   math-correctness test to the module's `test_<module>_math.py`.

The contract, quality and steps tests then cover it automatically.
