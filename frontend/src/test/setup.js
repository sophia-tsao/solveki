// Vitest setup, loaded once before the test suite (see vite.config.js).
//
// - Adds jest-dom matchers (toBeInTheDocument, toHaveTextContent, ...).
// - Clears mocks and unmounts React trees between tests so state never leaks.
// - Keeps MathLive from loading (see the bottom of this file).

import '@testing-library/jest-dom/vitest';
import { afterEach, vi } from 'vitest';
import { cleanup } from '@testing-library/react';

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

// MathLive's <math-field> needs a real browser (layout, shadow-DOM focus), so
// under jsdom its import never settles and every answer box stays the plain
// text field it starts as (see MathAnswerField.jsx). The math field itself is
// exercised in the browser by the Playwright specs.
vi.mock('mathlive', () => new Promise(() => {}));
