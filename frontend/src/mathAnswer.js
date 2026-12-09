// What a student wrote in the math answer box, in the plain text the grader
// reads. The box (a MathLive <math-field>) holds LaTeX so it can show a stacked
// fraction or a real radical; the grader (backend/myapp/answers.py, mirrored by
// answerMatch.js) compares typed text such as "3/4", "x^2", "6*sqrt(2)" and
// "x >= 3". This turns the first into the second, following the conventions the
// generators write solutions in:
//
//   \frac{3}{4}        -> 3/4          \frac{x+1}{x-2}  -> (x+1)/(x-2)
//   x^{2}, x^{-1}      -> x^2, x^(-1)  e^{2x}           -> e^(2x)
//   6\sqrt{2}          -> 6*sqrt(2)    \sqrt[3]{x}      -> x^(1/3)
//   x^{2}y^{2}         -> x^2*y^2      \left|x-3\right| -> |x-3|
//   \ge \le \ne        -> >= <= !=     \pi \theta \infty -> pi theta inf
//   \times \cdot       -> *            30^{\circ}        -> 30
//
// A "*" is written only where plain text would otherwise misread the answer: a
// number before sqrt(...), and anything after a power (x^2y would read as
// x^(2y)). Everything else passes through as typed, so the grader's own rules
// (lowest terms, numbers by value, optional units) still decide the verdict.

// Commands that are just a word: Greek letters and named functions.
const WORDS = new Set([
  'alpha', 'beta', 'gamma', 'delta', 'epsilon', 'varepsilon', 'zeta', 'eta',
  'theta', 'vartheta', 'iota', 'kappa', 'lambda', 'mu', 'nu', 'xi', 'pi', 'rho',
  'sigma', 'tau', 'upsilon', 'phi', 'varphi', 'chi', 'psi', 'omega',
  'Gamma', 'Delta', 'Theta', 'Lambda', 'Sigma', 'Phi', 'Psi', 'Omega',
  'sin', 'cos', 'tan', 'csc', 'sec', 'cot', 'arcsin', 'arccos', 'arctan',
  'sinh', 'cosh', 'tanh', 'ln', 'log', 'exp', 'lim', 'max', 'min', 'det',
  'int', 'sum',
]);

// Commands with a fixed plain-text spelling.
const SYMBOLS = {
  ge: '>=', geq: '>=', geqslant: '>=', le: '<=', leq: '<=', leqslant: '<=',
  ne: '!=', neq: '!=', infty: 'inf', times: '*', cdot: '*', div: '/', pm: '+-',
  cup: ' U ', cap: ' n ', to: '->', rightarrow: '->', ldots: '...', cdots: '...',
  colon: ':', lbrace: '{', rbrace: '}', '{': '{', '}': '}', '%': '%', '$': '',
  '|': '|', vert: '|', lvert: '|', rvert: '|', mid: '|', lparen: '(', rparen: ')',
  lbrack: '[', rbrack: ']', langle: '<', rangle: '>', exponentialE: 'e',
  imaginaryI: 'i', degree: '', circ: '', lt: '<', gt: '>',
  // Spacing, sizing and invisible delimiters.
  ',': '', ';': '', ':': '', '!': '', ' ': '', quad: '', qquad: '',
  left: '', right: '', bigl: '', bigr: '', Bigl: '', Bigr: '', '.': '',
  displaystyle: '', textstyle: '',
};

// Commands whose single argument is shown as-is (text, units, styling).
const PASS_THROUGH = new Set([
  'text', 'textrm', 'textit', 'textbf', 'mathrm', 'mathit', 'mathbf', 'mathbb',
  'operatorname', 'boxed',
]);

// Split LaTeX into tokens: a command ("\frac", "\,"), a brace, or one character.
function tokenize(latex) {
  const tokens = [];
  for (let i = 0; i < latex.length; i++) {
    const c = latex[i];
    if (c === '\\') {
      let j = i + 1;
      if (/[a-zA-Z]/.test(latex[j] ?? '')) {
        while (/[a-zA-Z]/.test(latex[j] ?? '')) j++;
      } else {
        j++;
      }
      tokens.push(latex.slice(i, j));
      i = j - 1;
    } else if (!/\s/.test(c)) {
      tokens.push(c);
    }
  }
  return tokens;
}

// A sub-expression that needs no parentheses as a fraction part or exponent: one
// number, one name, or a product with no operator in it ("3pi", "sqrt(3)",
// "x^2"). `leadingSign` allows a leading "-" (fine in a numerator, not after "^").
function isAtom(text, leadingSign) {
  let body = leadingSign ? text.replace(/^-/, '') : text;
  // Ignore what's inside parentheses: "sqrt(x+1)" is still one factor.
  for (let prev; prev !== body;) {
    prev = body;
    body = body.replace(/\([^()]*\)/g, '');
  }
  return body !== '' && !/[+\-*/,=<>!| ]/.test(body);
}

// An exponent stays bare only when it's one number or one name: "x^2", "e^x",
// "2^pi". Anything longer is parenthesized, since "e^2x" reads as (e^2)x.
function wrapExponent(text) {
  return /^(\d+(\.\d+)?|[a-zA-Z])$/.test(text) || WORDS.has(text) ? text : `(${text})`;
}

function wrap(text, leadingSign = false) {
  return isAtom(text, leadingSign) ? text : `(${text})`;
}

class Parser {
  constructor(tokens) {
    this.tokens = tokens;
    this.pos = 0;
  }

  peek() {
    return this.tokens[this.pos];
  }

  next() {
    return this.tokens[this.pos++];
  }

  // Everything up to the closing brace (or the end), as plain text.
  sequence(stop) {
    let out = '';
    // True right after a power, so a following factor gets an explicit "*".
    let afterPower = false;
    while (this.pos < this.tokens.length && this.peek() !== stop) {
      const before = this.pos;
      const { text, kind } = this.item();
      if (this.pos === before) this.pos++; // never stall on a stray token
      if (text === '') continue;
      if (kind === 'power') {
        out += text;
        afterPower = true;
        continue;
      }
      const startsFactor = /^[a-zA-Z0-9.(]/.test(text);
      if (afterPower && startsFactor) out += '*';
      else if (kind === 'root' && /[0-9a-zA-Z.)]$/.test(out)) out += '*';
      // A whole number before a number fraction is a mixed number: 2 1/2 is 5/2.
      const mixed = kind === 'fraction' && out.match(/(^|[^0-9.a-zA-Z^_)])(\d+)$/);
      if (mixed && /^\d+\/\d+$/.test(text)) {
        const [p, q] = text.split('/').map(Number);
        out = out.slice(0, out.length - mixed[2].length) + `${Number(mixed[2]) * q + p}/${q}`;
        afterPower = false;
        continue;
      }
      out += text;
      afterPower = false;
    }
    return out;
  }

  // One braced group ("{x+1}") or a single token ("2" in "x^2").
  argument() {
    if (this.peek() === '{') {
      this.next();
      const text = this.sequence('}');
      this.next();
      return text;
    }
    if (this.pos >= this.tokens.length) return '';
    if (this.peek() === '\\left' && this.tokens[this.pos + 1] === '(') this.next();
    if (this.peek() === '(') return this.parenthesized();
    return this.item().text;
  }

  // A "(...)" group used as an argument, as in a pasted "a^(m+n)": its inside,
  // which the caller re-wraps as needed.
  parenthesized() {
    let depth = 0;
    let end = this.pos;
    for (; end < this.tokens.length; end++) {
      if (this.tokens[end] === '(') depth++;
      if (this.tokens[end] === ')' && --depth === 0) break;
    }
    const inside = this.tokens.slice(this.pos + 1, end).filter((t, i, all) => !(t === '\\right' && i === all.length - 1));
    this.pos = Math.min(end + 1, this.tokens.length);
    return new Parser(inside).sequence(undefined);
  }

  // An optional "[n]" argument, as in \sqrt[3]{x}.
  optional() {
    if (this.peek() !== '[') return null;
    this.next();
    const text = this.sequence(']');
    this.next();
    return text;
  }

  // The next item, with a kind the sequence uses to place "*": 'power' for a
  // superscript, 'root' for sqrt(...), 'fraction' for a/b, 'plain' otherwise.
  item() {
    const token = this.next();
    if (token === '{') {
      const text = this.sequence('}');
      this.next();
      return { text, kind: 'plain' };
    }
    if (token === '^') {
      const exponent = this.argument();
      // A degree mark (30^{\circ}) isn't part of the number.
      if (exponent === '') return { text: '', kind: 'plain' };
      return { text: `^${wrapExponent(exponent)}`, kind: 'power' };
    }
    if (token === '_') return { text: `_${wrap(this.argument())}`, kind: 'plain' };
    if (token === '−') return { text: '-', kind: 'plain' };
    if (token === '°') return { text: '', kind: 'plain' };
    if (!token.startsWith('\\')) return { text: token, kind: 'plain' };

    const name = token.slice(1);
    if (name === 'frac' || name === 'dfrac' || name === 'tfrac') {
      const numerator = this.argument();
      const denominator = this.argument();
      return { text: `${wrap(numerator, true)}/${wrap(denominator)}`, kind: 'fraction' };
    }
    if (name === 'sqrt') {
      const index = this.optional();
      const radicand = this.argument();
      if (index === null || index === '2') return { text: `sqrt(${radicand})`, kind: 'root' };
      return { text: `${wrap(radicand)}^(1/${index})`, kind: 'power' };
    }
    if (name === 'placeholder') {
      this.optional();
      this.argument();
      return { text: '', kind: 'plain' };
    }
    if (PASS_THROUGH.has(name)) return { text: this.argument(), kind: 'plain' };
    if (name in SYMBOLS) return { text: SYMBOLS[name], kind: 'plain' };
    if (WORDS.has(name)) return { text: name, kind: 'plain' };
    // Unknown command: keep its name rather than lose what the student typed.
    return { text: name, kind: 'plain' };
  }
}

export function latexToAnswer(latex) {
  const parser = new Parser(tokenize(String(latex ?? '')));
  return parser.sequence(undefined).replace(/\s+/g, ' ').trim();
}
