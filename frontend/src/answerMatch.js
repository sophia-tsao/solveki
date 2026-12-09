// Whether a typed answer is the same as a problem's solution. A port of
// backend/myapp/answers.py (the deck grades on the server; the diagnostic
// grades here): whitespace and case don't matter, numbers compare by exact
// value ("1/2" is "0.5"), a fraction matches the rounded decimal it rounds to
// ("1/3" is "0.333"), a typed fraction must be in lowest terms ("6/8" is never
// "3/4"), and a unit after a lone number is optional ("216" is "216 m^2").
// Both are tested against the cases in answerCases.json.

// An integer or decimal, optionally over an integer denominator. Signs stay in
// the surrounding text. Global, for split/match; never used with .test/.exec.
const NUMBER_RE = /(?:\d+(?:\.\d*)?|\.\d+)(?:\/\d+)?/g;
// A solution that is one number followed by a unit ("216 m^2", "4.5 cm").
const WITH_UNIT_RE = /^(-?(?:\d+(?:\.\d*)?|\.\d+)(?:\/\d+)?)(?!pi(?:\^\d)?$)[a-z]+(?:\^\d)?$/;
// What Python's float() accepts that matters here (no hex, no empty string).
const FLOAT_RE = /^\s*[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?\s*$/i;

function normalize(text) {
  return String(text).replace(/\s+/g, '').replaceAll('$', '').replaceAll('−', '-').toLowerCase();
}

function gcd(a, b) {
  while (b) [a, b] = [b, a % b];
  return a;
}

// An unsigned decimal string as an exact fraction [numerator, denominator].
function decimalValue(text) {
  const [whole, fraction = ''] = text.split('.');
  return [BigInt((whole || '0') + fraction), 10n ** BigInt(fraction.length)];
}

// A number token's exact value as [numerator, denominator], or null for a zero
// denominator.
function value(token) {
  const [numerator, denominator] = token.split('/');
  const [p, q] = decimalValue(numerator);
  if (denominator === undefined) return [p, q];
  const d = BigInt(denominator);
  return d === 0n ? null : [p, q * d];
}

function isReduced(token) {
  const [numerator, denominator] = token.split('/');
  if (denominator === undefined) return true;
  if (numerator.includes('.')) return false;
  const p = BigInt(numerator);
  const q = BigInt(denominator);
  return q > 1n && gcd(p, q) === 1n;
}

// Mirrors generators._format.num for a non-negative fraction: round half up to
// three places, then drop trailing zeros.
function roundedText([p, q]) {
  const thousandths = (2n * p * 1000n + q) / (2n * q);
  const whole = thousandths / 1000n;
  const rest = String(thousandths % 1000n).padStart(3, '0').replace(/0+$/, '');
  return rest ? `${whole}.${rest}` : String(whole);
}

function numbersMatch(typed, expected) {
  if (!isReduced(typed)) return false;
  const a = value(typed);
  if (a === null) return false;
  const e = value(expected);
  if (e !== null && a[0] * e[1] === e[0] * a[1]) return true;
  // A fraction for an answer that was rounded: right if it rounds to it.
  return typed.includes('/') && !expected.includes('/') && roundedText(a) === expected;
}

// ---- exact values (see "exact:" in answers.py) ----
// A card whose exact answer is irrational lists an "exact:" alternative with
// the value(s) at full precision; then any simplified expression for that
// value counts ("sqrt(2)/2", "1/sqrt2", "sin(pi/4)=sqrt(2)/2", but not
// "2sqrt3/6" or "3/sqrt3"), and so does each value rounded or truncated to the
// thousandth.
const EXACT = 'exact:';
const EXACT_TOLERANCE = 1e-9;
const IRRATIONAL_RE = /sqrt|√|pi|π/;
const EXPR_TOKEN_RE = /\d+(?:\.\d*)?|\.\d+|sqrt|√|pi|π|[-+*/^()]/g;

// Recursive-descent parser for + - * / ^, sqrt/√, pi/π and parentheses, with
// implicit multiplication ("2sqrt3"). Throws on anything else. Builds the same
// tree as answers.py's _Parser: ['num', '2'], ['pi'], ['sqrt', x], ['neg', x],
// and [op, a, b] for op in add/sub/mul/div/pow.
function parseExpression(text) {
  const tokens = text.match(EXPR_TOKEN_RE) ?? [];
  if (tokens.join('') !== text) throw new Error(text);
  let i = 0;
  const peek = () => tokens[i];
  const take = (expected) => {
    const token = tokens[i];
    if (token === undefined || (expected !== undefined && token !== expected)) throw new Error(expected);
    i += 1;
    return token;
  };
  function sum() {
    let node = product();
    while (peek() === '+' || peek() === '-') node = [take() === '+' ? 'add' : 'sub', node, product()];
    return node;
  }
  function product() {
    let node = unary();
    for (;;) {
      const token = peek();
      if (token === '*' || token === '/') {
        take();
        node = [token === '*' ? 'mul' : 'div', node, unary()];
      } else if (token !== undefined && !['+', '-', ')', '^'].includes(token)) {
        node = ['mul', node, power()];
      } else {
        return node;
      }
    }
  }
  function unary() {
    if (peek() === '+' || peek() === '-') return take() === '+' ? unary() : ['neg', unary()];
    return power();
  }
  function power() {
    const base = atom();
    if (peek() === '^') {
      take();
      return ['pow', base, unary()];
    }
    return base;
  }
  function atom() {
    const token = take();
    if (token === '(') {
      const inner = sum();
      take(')');
      return inner;
    }
    if (token === 'pi' || token === 'π') return ['pi'];
    if (token === 'sqrt' || token === '√') return ['sqrt', power()];
    if (/^[\d.]/.test(token)) return ['num', token];
    throw new Error(token);
  }
  const tree = sum();
  if (peek() !== undefined) throw new Error(peek());
  return tree;
}

function treeValue(node) {
  const [kind] = node;
  if (kind === 'num') return Number(node[1]);
  if (kind === 'pi') return Math.PI;
  if (kind === 'sqrt') {
    const radicand = treeValue(node[1]);
    if (radicand < 0) throw new Error('sqrt of a negative');
    return Math.sqrt(radicand);
  }
  if (kind === 'neg') return -treeValue(node[1]);
  const a = treeValue(node[1]);
  const b = treeValue(node[2]);
  if (kind === 'add') return a + b;
  if (kind === 'sub') return a - b;
  if (kind === 'mul') return a * b;
  if (kind === 'div') {
    if (b === 0) throw new Error('division by zero');
    return a / b;
  }
  return a ** b;
}

// [tree, value] of an arithmetic expression, or null if it isn't one.
function parse(text) {
  try {
    const tree = parseExpression(text);
    const result = treeValue(tree);
    return Number.isFinite(result) ? [tree, result] : null;
  } catch {
    return null;
  }
}

const unsigned = (node) => (node[0] === 'neg' ? unsigned(node[1]) : node);

const gcdNumber = (a, b) => (b ? gcdNumber(b, a % b) : Math.abs(a));

function squareFree(n) {
  if (n < 2) return false;
  for (let k = 2; k * k <= n; k++) if (n % (k * k) === 0) return false;
  return true;
}

// [coefficient, radicand, pi] for an integer times at most one simplified
// radical (and pi), or null: see _monomial in answers.py.
function monomial(node) {
  const factors = [];
  const stack = [unsigned(node)];
  while (stack.length) {
    const part = stack.pop();
    if (part[0] === 'mul') stack.push(unsigned(part[1]), unsigned(part[2]));
    else factors.push(part);
  }
  let coefficient = null;
  let radicand = null;
  let pis = 0;
  for (const part of factors) {
    if (part[0] === 'num') {
      if (coefficient !== null || !/^\d+$/.test(part[1])) return null;
      coefficient = Number(part[1]);
    } else if (part[0] === 'sqrt') {
      const inside = part[1];
      if (radicand !== null || inside[0] !== 'num' || !/^\d+$/.test(inside[1])) return null;
      radicand = Number(inside[1]);
      if (!squareFree(radicand)) return null;
    } else if (part[0] === 'pi' && !pis) {
      pis = 1;
    } else {
      return null;
    }
  }
  if (coefficient === 0) return null;
  return [coefficient ?? 1, radicand ?? 1, pis];
}

// The monomials of a sum, or null (see _terms in answers.py).
function terms(node) {
  const parts = [];
  const stack = [unsigned(node)];
  while (stack.length) {
    const part = stack.pop();
    if (part[0] === 'add' || part[0] === 'sub') stack.push(unsigned(part[1]), unsigned(part[2]));
    else parts.push(monomial(part));
  }
  if (parts.includes(null)) return null;
  if (new Set(parts.map(([, r, p]) => `${r}:${p}`)).size !== parts.length) return null;
  return parts;
}

// True if an exact answer is in simplest form (see _simplified in answers.py):
// square-free radicals, nothing left to cancel, like terms combined.
function simplified(tree) {
  tree = unsigned(tree);
  if (tree[0] !== 'div') return terms(tree) !== null;
  const top = terms(tree[1]);
  const bottom = monomial(tree[2]);
  if (top === null || bottom === null) return false;
  const [coefficient, radicand, pis] = bottom;
  if (coefficient === 1 && radicand === 1 && pis === 0) return false;
  if (top.reduce((g, [c]) => gcdNumber(g, c), coefficient) !== 1) return false;
  if (radicand !== 1) {
    if (top.length !== 1 || top[0][1] !== 1 || top[0][2] !== 0 || gcdNumber(top[0][0], radicand) !== 1) {
      return false;
    }
  }
  return !(pis && top.some(([, , p]) => p));
}

// `text` split at commas outside parentheses.
function splitTop(text) {
  const parts = [];
  let depth = 0;
  let start = 0;
  [...text].forEach((c, i) => {
    if (c === '(') depth += 1;
    if (c === ')') depth -= 1;
    if (c === ',' && depth === 0) {
      parts.push(text.slice(start, i));
      start = i + 1;
    }
  });
  return [...parts, text.slice(start)];
}

// `value` rounded half-up and truncated to the thousandth, as the generators
// write them (generators/_format.num). String(value) is the shortest
// round-trip form, as Python's repr is, so both round the same digits.
function thousandths(value) {
  const sign = value < 0 ? '-' : '';
  const digits = String(Math.abs(value));
  if (/e/i.test(digits)) return [Number(value.toFixed(3)).toString()];
  const [p, q] = decimalValue(digits);
  const format = (k) => {
    const whole = k / 1000n;
    const rest = String(k % 1000n).padStart(3, '0').replace(/0+$/, '');
    const text = rest ? `${whole}.${rest}` : String(whole);
    return text === '0' ? '0' : sign + text;
  };
  const rounded = format((2n * p * 1000n + q) / (2n * q));
  const truncated = format((p * 1000n) / q);
  return rounded === truncated ? [rounded] : [rounded, truncated];
}

// A rational `value` as a fraction in lowest terms ("1/2", "-1", "0"), or null.
function fractionText(value) {
  for (let q = 1; q <= 1000; q++) {
    const p = Math.round(value * q);
    if (Math.abs(p / q - value) <= EXACT_TOLERANCE) return q === 1 ? String(p) : `${p}/${q}`;
  }
  return null;
}

function exactPartMatches(typed, value) {
  if (IRRATIONAL_RE.test(typed)) {
    const parsed = parse(typed);
    if (parsed === null || !simplified(parsed[0])) return false;
    return Math.abs(parsed[1] - value) <= EXACT_TOLERANCE * Math.max(1, Math.abs(value));
  }
  const accepted = thousandths(value);
  const fraction = fractionText(value);
  if (fraction !== null) accepted.push(fraction);
  return accepted.some((form) => matches(typed, form));
}

function exactMatches(answer, expected) {
  const values = expected.trim().replace(/^\(|\)$/g, '').split(',').map(Number);
  let typed = normalize(answer).replaceAll('·', '*').replaceAll('×', '*');
  // "sin(pi/4)=sqrt(2)/2": the question in front is fine; grade what it equals.
  const eq = typed.lastIndexOf('=');
  if (eq !== -1) {
    if (!/[a-z]/.test(typed.slice(0, eq))) return false;
    typed = typed.slice(eq + 1);
  }
  if (values.length > 1) {
    if (!(typed.startsWith('(') && typed.endsWith(')'))) return false;
    typed = typed.slice(1, -1);
  }
  const parts = splitTop(typed);
  return parts.length === values.length && parts.every((part, i) => part !== '' && exactPartMatches(part, values[i]));
}

export function answerMatches(answer, solution) {
  if (String(solution).startsWith(EXACT)) return exactMatches(answer, String(solution).slice(EXACT.length));
  const withUnit = normalize(solution).match(WITH_UNIT_RE);
  if (withUnit && matches(answer, withUnit[1])) return true;
  return matches(answer, solution);
}

function matches(answer, solution) {
  if (answer === solution) return true;
  if (FLOAT_RE.test(answer) && FLOAT_RE.test(solution)) {
    const a = Number(answer);
    if (Number.isFinite(a) && a === Number(solution)) return true;
  }
  const typed = normalize(answer);
  const expected = normalize(solution);
  if (!typed) return false;
  const typedNumbers = typed.match(NUMBER_RE) ?? [];
  const expectedNumbers = expected.match(NUMBER_RE) ?? [];
  if (typedNumbers.length !== expectedNumbers.length) return false;
  const typedText = typed.split(NUMBER_RE);
  const expectedText = expected.split(NUMBER_RE);
  if (typedText.join('\u0000') !== expectedText.join('\u0000')) return false;
  return typedNumbers.every((t, i) => numbersMatch(t, expectedNumbers[i]));
}
