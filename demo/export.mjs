// Writes src/hunchcard/exam.json, the same customers for the command `hunchcard exam`: node demo/export.mjs
import { writeFileSync } from 'node:fs';
import { ALONE, CASES } from './exam.js';
import { NEEDS } from './reader.js';

export const text = JSON.stringify({ needs: NEEDS, alone: ALONE, cases: CASES.map(([kind, c]) => ({ kind, allow: [], en: 0, ...c })) }, null, 1) + '\n';
if (process.argv[1]?.endsWith('export.mjs')) writeFileSync(new URL('../src/hunchcard/exam.json', import.meta.url), text);
