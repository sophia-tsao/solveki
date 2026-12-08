import { useEffect, useRef, useState } from 'react';
import katex from 'katex';
import 'katex/dist/katex.min.css';
import './MathAnswerField.css';
import { latexToAnswer } from './mathAnswer.js';
import { createLogger } from './logger.js';

const log = createLogger('math-field');

// MathLive is big (~800 KB), so it loads on first use instead of with the app.
// One shared promise: every answer box waits on the same download. It resolves
// to null if the library can't load, and the box stays a plain text field.
let mathLive;
function loadMathLive() {
  mathLive ??= import('mathlive')
    .then((module) => {
      const { MathfieldElement } = module;
      // The fonts are KaTeX's, already loaded with katex.min.css; keypress
      // sounds are off.
      MathfieldElement.fontsDirectory = null;
      MathfieldElement.soundsDirectory = null;
      return module;
    })
    .catch((error) => {
      log.warn('MathLive failed to load; using a plain answer box', error);
      return null;
    });
  return mathLive;
}

// Typed shortcuts on top of MathLive's own (sqrt, pi, theta, >=, <=, ...).
const SHORTCUTS = {
  abs: '\\left|#?\\right|',
  inf: '\\infty',
  oo: '\\infty',
  deg: '\\degree',
  '!=': '\\ne',
};

// The buttons under the box, DeltaMath-style. `insert` uses MathLive's template
// syntax: #@ is what's selected or just typed, #? an empty slot, #0 the cursor.
const SYMBOL_BUTTONS = [
  { label: 'Fraction', latex: '\\frac{a}{b}', insert: '\\frac{#@}{#?}' },
  { label: 'Exponent', latex: 'x^{n}', insert: '#@^{#?}' },
  { label: 'Square root', latex: '\\sqrt{x}', insert: '\\sqrt{#0}' },
  { label: 'Nth root', latex: '\\sqrt[n]{x}', insert: '\\sqrt[#?]{#0}' },
  { label: 'Absolute value', latex: '|x|', insert: '\\left|#0\\right|' },
  { label: 'Pi', latex: '\\pi', insert: '\\pi' },
  { label: 'Greater than or equal to', latex: '\\ge', insert: '\\ge' },
  { label: 'Less than or equal to', latex: '\\le', insert: '\\le' },
  { label: 'Not equal to', latex: '\\ne', insert: '\\ne' },
  { label: 'Infinity', latex: '\\infty', insert: '\\infty' },
];

// A button's face: its symbol rendered the way it'll look in the box.
function SymbolFace({ latex }) {
  return <span dangerouslySetInnerHTML={{ __html: katex.renderToString(latex, { throwOnError: false }) }} />;
}

// The answer box for a typed (not multiple-choice) answer: a MathLive
// <math-field>, so "/" stacks a fraction, "^" raises an exponent and "sqrt"
// draws a radical, with a row of symbol buttons under it. What it reports
// through `onChange` is the plain text the grader reads ("3/4", "6*sqrt(2)";
// see mathAnswer.js), never LaTeX. Until MathLive loads, or if it can't, it's a
// plain text field and reports exactly what's typed.
//
// `value` is that plain text; the parent resets it to "" to clear the box.
// `onEnter` submits. `focusRef` receives an object with `focus()`.
export default function MathAnswerField({ value, onChange, onEnter, className, focusRef }) {
  const [ready, setReady] = useState(false);
  const fieldRef = useRef(null);
  const inputRef = useRef(null);
  // The latest callbacks, for listeners attached once.
  const handlers = useRef({ onChange, onEnter });
  handlers.current = { onChange, onEnter };
  // The text typed into the plain field, carried into the math field when it
  // appears so nothing typed during the download is lost.
  const typedRef = useRef(value);
  typedRef.current = value;

  useEffect(() => {
    let live = true;
    loadMathLive().then((module) => {
      if (live && module) setReady(true);
    });
    return () => { live = false; };
  }, []);

  // Wire up the math field once it exists.
  useEffect(() => {
    const field = fieldRef.current;
    if (!ready || !field) return undefined;
    field.inlineShortcuts = { ...field.inlineShortcuts, ...SHORTCUTS };
    field.smartFence = true;
    // No right-click/hamburger menu: it offers LaTeX editing and color, which
    // only get in a student's way.
    field.menuItems = [];
    if (typedRef.current) field.value = typedRef.current;
    const hadFocus = document.activeElement === inputRef.current || document.activeElement === document.body;
    const onInput = () => handlers.current.onChange(latexToAnswer(field.value));
    const onKeyDown = (event) => {
      if (event.key === 'Enter') {
        event.preventDefault();
        handlers.current.onEnter?.();
      }
    };
    field.addEventListener('input', onInput);
    field.addEventListener('keydown', onKeyDown, true);
    if (hadFocus) field.focus();
    return () => {
      field.removeEventListener('input', onInput);
      field.removeEventListener('keydown', onKeyDown, true);
    };
  }, [ready]);

  // The parent cleared the answer (a verdict, or a new card): clear the box.
  useEffect(() => {
    const field = fieldRef.current;
    if (ready && field && value === '' && field.value !== '') field.value = '';
  }, [value, ready]);

  useEffect(() => {
    if (!focusRef) return;
    focusRef.current = {
      focus: () => (ready ? fieldRef.current : inputRef.current)?.focus(),
    };
  }, [focusRef, ready]);

  function insert(template) {
    const field = fieldRef.current;
    if (!field) return;
    field.executeCommand(['insert', template, { selectionMode: 'placeholder' }]);
    field.focus();
    handlers.current.onChange(latexToAnswer(field.value));
  }

  if (!ready) {
    return (
      <input
        ref={inputRef}
        className={className}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={(event) => { if (event.key === 'Enter') onEnter?.(); }}
        aria-label="Your answer"
      />
    );
  }
  return (
    <div className="math-answer">
      <math-field
        ref={fieldRef}
        class={`${className} math-answer-field`}
        aria-label="Your answer"
        math-virtual-keyboard-policy="auto"
      />
      <div className="math-answer-symbols" role="toolbar" aria-label="Math symbols">
        {SYMBOL_BUTTONS.map((button) => (
          <button
            key={button.label}
            type="button"
            className="math-answer-symbol"
            title={button.label}
            aria-label={button.label}
            // Keep focus (and the cursor position) in the math field.
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => insert(button.insert)}
          >
            <SymbolFace latex={button.latex} />
          </button>
        ))}
      </div>
    </div>
  );
}
