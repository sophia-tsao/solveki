import { describe, expect, it } from 'vitest';
import { latexToAnswer } from './mathAnswer';
import { answerMatches } from './answerMatch';

describe('latexToAnswer', () => {
  it.each([
    // Numbers and plain text pass through.
    ['42', '42'],
    ['-0.5', '-0.5'],
    ['y=2x+1', 'y=2x+1'],
    ['1,2,3', '1,2,3'],
    ['\\left(1,2\\right)', '(1,2)'],
    ['\\left[1,2\\right)', '[1,2)'],
    // Fractions: bare when each part is one factor, parenthesized otherwise.
    ['\\frac{3}{4}', '3/4'],
    ['-\\frac{1}{2}', '-1/2'],
    ['\\frac{-1}{2}', '-1/2'],
    ['\\frac{1}{-2}', '1/(-2)'],
    ['\\frac{x+1}{x-2}', '(x+1)/(x-2)'],
    ['\\frac{x^{2}}{4}+\\frac{y^{2}}{9}=1', 'x^2/4+y^2/9=1'],
    ['\\frac{3\\pi}{4}', '3pi/4'],
    ['\\frac{\\sqrt{3}}{2}', 'sqrt(3)/2'],
    ['\\frac{1}{x^{2}}', '1/x^2'],
    ['\\frac{2}{3}x+1', '2/3x+1'],
    ['\\dfrac{1}{2}', '1/2'],
    // A mixed number is its improper fraction.
    ['2\\frac{1}{2}', '5/2'],
    ['-1\\frac{3}{4}', '-7/4'],
    ['x^{2}\\frac{1}{2}', 'x^2*1/2'],
    // Powers: bare for one factor, parenthesized otherwise, "*" after.
    ['x^{2}', 'x^2'],
    ['x^2', 'x^2'],
    ['x^{10}', 'x^10'],
    ['x^{-1}', 'x^(-1)'],
    ['e^{2x}', 'e^(2x)'],
    ['2^{\\frac{1}{2}}', '2^(1/2)'],
    ['a^{m+n}', 'a^(m+n)'],
    ['x^{2}y^{2}', 'x^2*y^2'],
    ['(x-3)^{2}+4', '(x-3)^2+4'],
    // An exponent written with parentheses instead of braces.
    ['a^(m+n)', 'a^(m+n)'],
    ['a^((m+n)/2)', 'a^((m+n)/2)'],
    ['e^\\left(2x\\right)+1', 'e^(2x)+1'],
    ['2^(3)', '2^3'],
    ['5\\times10^{4}', '5*10^4'],
    ['4.5\\cdot 10^{4}', '4.5*10^4'],
    // Roots.
    ['\\sqrt{2}', 'sqrt(2)'],
    ['6\\sqrt{2}', '6*sqrt(2)'],
    ['-\\sqrt{2}', '-sqrt(2)'],
    ['\\sqrt{x+1}', 'sqrt(x+1)'],
    ['\\sqrt[3]{8}', '8^(1/3)'],
    ['\\sqrt[3]{x-3}', '(x-3)^(1/3)'],
    // Relations, symbols, absolute value.
    ['x\\ge 3', 'x>=3'],
    ['x\\geq 3', 'x>=3'],
    ['x\\le 2', 'x<=2'],
    ['x\\ne 1', 'x!=1'],
    ['x\\lt 2', 'x<2'],
    ['\\left|x-3\\right|', '|x-3|'],
    ['|x|', '|x|'],
    ['81\\pi', '81pi'],
    ['\\theta', 'theta'],
    ['\\left(2,\\infty\\right)', '(2,inf)'],
    ['-\\infty', '-inf'],
    ['x<-4\\cup x>2', 'x<-4 U x>2'],
    ['\\sin(x)', 'sin(x)'],
    ['\\ln\\left(x\\right)', 'ln(x)'],
    ['\\exponentialE^{x}', 'e^x'],
    // Units, degrees and text.
    ['216\\,\\mathrm{m}^2', '216m^2'],
    ['216\\text{ m}^{2}', '216m^2'],
    ['30^{\\circ}', '30'],
    ['30\\degree', '30'],
    ['\\text{DNE}', 'DNE'],
    ['3:4', '3:4'],
    // Empty slots and stray markup.
    ['\\frac{\\placeholder{}}{4}', '()/4'],
    ['', ''],
    ['\\', ''],
  ])('%j -> %j', (latex, expected) => {
    expect(latexToAnswer(latex)).toBe(expected);
  });

  // What a student sees in the box, graded against the solution the generator
  // wrote: the converted text must be what the grader accepts.
  it.each([
    ['\\frac{3}{4}', '3/4'],
    ['\\frac{3}{4}', '0.75'],
    ['\\frac{6}{8}', '3/4', false],
    ['6\\sqrt{2}', '6*sqrt(2)'],
    ['x^{2}y^{2}', 'x^2*y^2'],
    ['\\frac{x+1}{x-2}', '(x+1)/(x-2)'],
    ['\\frac{x^{2}}{4}-\\frac{y^{2}}{9}=1', 'x^2/4-y^2/9=1'],
    ['x\\geq 5', 'x >= 5'],
    ['\\left(\\frac{1}{2},-3\\right)', '(0.5, -3)'],
    ['5\\cdot 10^{4}', '5*10^4'],
    ['216\\text{ m}^2', '216 m^2'],
    ['81\\pi', '81pi'],
    ['2^{m+n}', '2^(m+n)'],
  ])('%j is graded against %j', (latex, solution, expected = true) => {
    expect(answerMatches(latexToAnswer(latex), solution)).toBe(expected);
  });
});
