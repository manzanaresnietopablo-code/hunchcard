// Writes src/hunchcard/exam.json, the same customers for the command `hunchcard exam`, and copies packs.json here: node demo/export.mjs
import { readFileSync, writeFileSync } from 'node:fs';
import { ALONE, CASES } from './exam.js';
import { NEEDS } from './reader.js';

export const text = JSON.stringify({ needs: NEEDS, alone: ALONE, cases: CASES.map(([kind, c]) => ({ kind, allow: [], en: 0, ...c })) }, null, 1) + '\n';
export const packs = readFileSync(new URL('../src/hunchcard/packs.json', import.meta.url), 'utf8');
if (process.argv[1]?.endsWith('export.mjs')) { writeFileSync(new URL('../src/hunchcard/exam.json', import.meta.url), text); writeFileSync(new URL('./packs.json', import.meta.url), packs); }
