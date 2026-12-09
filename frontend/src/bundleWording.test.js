import { describe, it, expect } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// The wording of teacher check-ins (which student to check in about, and why)
// is written by the server and only sent to teachers. None of it may live in
// the JS bundle every student downloads, where it could be read to learn what
// gets flagged. This scans every non-test source file under src/.
const SRC = path.dirname(fileURLToPath(import.meta.url));
const FORBIDDEN = [/check-in/i, /check in about/i, /unusual/i, /suspicious/i];

// Tests (and the test setup) aren't shipped, and may quote server wording.
const isTestFile = (file) => /\.test\.[jt]sx?$/.test(file) || file.split(path.sep).includes('test');

function sourceFiles(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) return sourceFiles(full);
    return isTestFile(path.relative(SRC, full)) ? [] : [full];
  });
}

describe('the student-facing bundle', () => {
  const files = sourceFiles(SRC);

  it('scans the app source', () => {
    expect(files.some((f) => f.endsWith('App.jsx'))).toBe(true);
    expect(files.some((f) => f.endsWith('TeacherOverview.jsx'))).toBe(true);
    expect(files.some((f) => /\.test\./.test(f))).toBe(false);
  });

  it('contains no check-in wording', () => {
    const hits = files.flatMap((file) => {
      const text = fs.readFileSync(file, 'utf8');
      return FORBIDDEN.filter((re) => re.test(text)).map((re) => `${path.relative(SRC, file)}: ${re}`);
    });
    expect(hits).toEqual([]);
  });
});
