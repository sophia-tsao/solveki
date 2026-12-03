import { useState, useEffect, useRef } from 'react';
import { loginWithGoogle } from './auth.js';
import { createLogger } from './logger.js';
import SpacedRepetitionChart from './SpacedRepetitionChart.jsx';
import './Header.css';
import './LoginPage.css';

const log = createLogger('login');

const GSI_SRC = 'https://accounts.google.com/gsi/client';
const CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID;

// Landing views that carry their own URL hash so the address bar matches the
// page on screen. Anything else (including an empty hash) is the landing page.
const HASH_VIEWS = ['why', 'faq', 'login'];

function viewFromHash() {
  const h = window.location.hash.replace(/^#\/?/, '');
  return HASH_VIEWS.includes(h) ? h : 'landing';
}

// Load the Google Identity Services script once, resolving when ready.
let gsiPromise = null;
function loadGsi() {
  if (gsiPromise) return gsiPromise;
  gsiPromise = new Promise((resolve, reject) => {
    if (window.google?.accounts?.id) {
      resolve();
      return;
    }
    const script = document.createElement('script');
    script.src = GSI_SRC;
    script.async = true;
    script.defer = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error('Failed to load Google sign-in'));
    document.head.appendChild(script);
  });
  return gsiPromise;
}

// Public marketing header, formatted like the in-app Header the user sees
// after logging in. Lets visitors move between the landing, "Why Solveki",
// and FAQ pages before authenticating.
function LandingHeader({ view, onNavigate }) {
  return (
    <header className="header">
      <button
        className="header-logo header-logo-button"
        onClick={() => onNavigate('landing')}
      >
        Solveki
      </button>
      <nav className="header-nav">
        <button
          className={view === 'why' ? 'active' : ''}
          onClick={() => onNavigate('why')}
        >
          Why Solveki
        </button>
        <button
          className={view === 'faq' ? 'active' : ''}
          onClick={() => onNavigate('faq')}
        >
          FAQ
        </button>
        <button
          className={view === 'landing' ? 'header-login active' : 'header-login'}
          onClick={() => onNavigate('landing')}
        >
          Log in / Register
        </button>
      </nav>
    </header>
  );
}

function WhySolveki() {
  return (
    <section className="landing-content">
      <h1>Why Solveki?</h1>
      <p>
        Most math practice is forgotten within days. Solveki is built around{' '}
        <strong>spaced repetition</strong> so the work you put in actually
        sticks &mdash; you review each topic at the moment you're about to
        forget it, and never a moment sooner.
      </p>

      <SpacedRepetitionChart />

      <div className="landing-features">
        <div className="landing-feature">
          <h2>Remember it for good</h2>
          <p>
            Cramming fades fast. By timing each review to just before you'd
            forget, Solveki turns short-term effort into durable, long-term
            memory &mdash; with far less total study time.
          </p>
        </div>
        <div className="landing-feature">
          <h2>Spend time only where it counts</h2>
          <p>
            The proven SM-2 algorithm schedules every review for you. Topics you
            find easy come back after longer and longer gaps, while the ones you
            struggle with return sooner &mdash; so no minute is wasted on what
            you already know.
          </p>
        </div>
        <div className="landing-feature">
          <h2>Real skill, not memorized answers</h2>
          <p>
            Every problem is randomly generated with fresh numbers and setups.
            You build genuine problem-solving ability instead of memorizing the
            answer to one specific question.
          </p>
        </div>
        <div className="landing-feature">
          <h2>From counting to calculus</h2>
          <p>
            Choose from <strong>324 topics</strong> spanning grades 1 through
            12, including AP courses &mdash; from early arithmetic and fractions
            all the way through algebra, geometry, statistics, precalculus, and
            AP Calculus.
          </p>
        </div>
        <div className="landing-feature">
          <h2>Start at the right level</h2>
          <p>
            A short diagnostic asks where you are and generates a few real
            problems to gauge your level &mdash; then it picks your starting
            topics and seeds your review schedule, so you skip what you've
            mastered and begin where it counts.
          </p>
        </div>
        <div className="landing-feature">
          <h2>Free, and always saved</h2>
          <p>
            Sign in with your Google account to get started. Your progress and
            review schedule are saved automatically, so you can pick up right
            where you left off.
          </p>
        </div>
      </div>

      <h2 className="landing-subhead">For teachers and classrooms</h2>
      <p>
        Choose a teacher account at sign-up to create classes and set work for
        your students &mdash; all on the same spaced-repetition engine your
        students practice on.
      </p>

      <div className="landing-features">
        <div className="landing-feature">
          <h2>Create a class, share a code</h2>
          <p>
            Spin up a class and hand out its join code. Students enter the code
            to join &mdash; no rosters to upload, no invites to chase.
          </p>
        </div>
        <div className="landing-feature">
          <h2>Assign topics to practice</h2>
          <p>
            Pick the topics you want a class working on and how many cards they
            should answer. Solveki adds those topics to each student's practice,
            gives extra practice to students who struggle, and schedules reviews
            with spaced repetition &mdash; give every class its own due date.
          </p>
        </div>
        <div className="landing-feature">
          <h2>See who needs help</h2>
          <p>
            Watch familiarity climb across each class over time, see who's
            finished by the due date, and open any student to view their
            progress and assignment history.
          </p>
        </div>
      </div>
    </section>
  );
}

function Faq() {
  const items = [
    {
      q: 'What is spaced repetition?',
      a: 'Spaced repetition schedules your reviews at growing intervals timed to just before you would forget. It is one of the most effective ways to build durable, long-term memory.',
    },
    {
      q: 'What is SM-2?',
      a: 'SM-2 is the spaced-repetition algorithm Solveki uses to decide when each topic should come back. Based on how well you answer, it adjusts the interval before you see that topic again.',
    },
    {
      q: 'Which topics can I practice?',
      a: 'Solveki offers 324 topics across grades 1 through 12, including AP courses — covering arithmetic, pre-algebra, algebra, geometry, statistics, precalculus, and AP Calculus.',
    },
    {
      q: 'Are the problems the same every time?',
      a: 'No. Every problem is randomly generated, so you always get fresh numbers and setups. This means you learn the underlying skill rather than memorizing specific answers.',
    },
    {
      q: 'How much does it cost?',
      a: 'Sign in with your Google account to get started. Your progress and review schedule are saved so you can pick up right where you left off.',
    },
    {
      q: 'Do I have to pick topics myself?',
      a: 'You can, but you do not have to. A short diagnostic asks a couple of questions and gives you a few real problems, then chooses your starting topics and seeds your review schedule for you. You can adjust your selected topics any time afterward.',
    },
    {
      q: 'Am I a student or a teacher?',
      a: 'You choose once when you first sign in. Students practice and take assignments; teachers create classes, assign work, and track progress. The choice is set at sign-up and does not change afterward.',
    },
    {
      q: 'How do students join my class?',
      a: 'As a teacher, create a class and share its join code. Students enter that code to join — there are no rosters to upload or invitations to send.',
    },
    {
      q: 'What can teachers assign?',
      a: 'You pick the topics you want a class practicing and the fewest cards each student should answer, reviews of earlier topics included. Those topics are added to each student’s practice and scheduled with spaced repetition; students who struggle get extra practice. You can give every class its own due date.',
    },
    {
      q: 'What can teachers see?',
      a: 'Familiarity across each class over time, who has finished their assignments by the due date, and a per-student view of their progress and assignment history — the same spaced-repetition progress the student sees on their own dashboard.',
    },
  ];
  return (
    <section className="landing-content">
      <h1>Frequently asked questions</h1>
      <dl className="landing-faq">
        {items.map(({ q, a }) => (
          <div key={q} className="landing-faq-item">
            <dt>{q}</dt>
            <dd>{a}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function LoginPage({ onLoggedIn }) {
  const [view, setView] = useState(viewFromHash); // landing | login | why | faq
  const [error, setError] = useState(null);
  const buttonRef = useRef(null);

  // Drive the view from the URL hash so links are shareable and the browser
  // back/forward buttons move between landing, "Why Solveki", FAQ, and login.
  const navigate = (next) => {
    window.location.hash = next === 'landing' ? '#/' : `#/${next}`;
    setView(next);
  };

  useEffect(() => {
    const onHashChange = () => setView(viewFromHash());
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  useEffect(() => {
    if (view !== 'login') return;
    let cancelled = false;

    loadGsi()
      .then(() => {
        if (cancelled) return;
        if (!CLIENT_ID) {
          setError('Google sign-in is not configured (missing VITE_GOOGLE_CLIENT_ID).');
          return;
        }
        window.google.accounts.id.initialize({
          client_id: CLIENT_ID,
          // Sign in through the browser's FedCM dialog instead of a popup
          // window. The popup flow postMessages across a COOP boundary, which
          // Chrome flags with "Cross-Origin-Opener-Policy policy would block
          // the window.postMessage call"; FedCM has no popup to message.
          use_fedcm_for_button: true,
          callback: async (response) => {
            try {
              const data = await loginWithGoogle(response.credential);
              onLoggedIn(data);
            } catch (err) {
              log.error('Sign-in failed:', err.message);
              setError(err.message);
            }
          },
        });
        window.google.accounts.id.renderButton(buttonRef.current, {
          theme: 'outline',
          size: 'large',
          text: 'continue_with',
          shape: 'pill',
        });
      })
      .catch((err) => {
        log.error('Google sign-in failed to initialize:', err.message);
        if (!cancelled) setError(err.message);
      });

    return () => { cancelled = true; };
  }, [view, onLoggedIn]);

  if (view !== 'login') {
    return (
      <div className="landing">
        <LandingHeader view={view} onNavigate={navigate} />
        <main className="landing-main">
          {view === 'landing' && (
            <div className="landing-hero">
              <h1 className="login-brand">Solveki</h1>
              <p className="login-subtitle">
                Master math for grades 1&ndash;12 and AP with spaced repetition.
              </p>
              <button className="login-cta" onClick={() => navigate('login')}>
                Log in / Register
              </button>
            </div>
          )}
          {view === 'why' && <WhySolveki />}
          {view === 'faq' && <Faq />}
        </main>
      </div>
    );
  }

  return (
    <div className="login-page">
      <h1 className="login-brand">Solveki</h1>
      <p className="login-subtitle">Log in or register to continue</p>
      <div ref={buttonRef} className="login-google-button" />
      {error && <p className="login-error">{error}</p>}
      <button className="login-back" onClick={() => { setError(null); navigate('landing'); }}>
        Back
      </button>
    </div>
  );
}

export default LoginPage;
