#!/usr/bin/env node
// Guards the split that keeps the first paint small.
//
// The app shell and the landing page ship on first load; every screen behind the
// sign-in wall is a lazy chunk. If someone turns a lazy import back into a static one,
// the entry bundle absorbs that screen and nothing else notices, so the budget is
// checked here and in CI.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { join } from 'node:path';

const dir = process.argv[2] ?? 'dist/assets';
const ENTRY_BUDGET_BYTES = 150 * 1024; // gzip, the shell only
const MIN_ROUTE_CHUNKS = 10;

let files;
try {
  files = readdirSync(dir).filter((name) => name.endsWith('.js'));
} catch {
  console.error(`No build found at ${dir}. Run \`npm run build\` first.`);
  process.exit(1);
}

const measured = files.map((name) => {
  const path = join(dir, name);
  const raw = readFileSync(path);
  return { name, raw: statSync(path).size, gzip: gzipSync(raw).length };
});

const entry = measured.find((file) => /^index-.*\.js$/.test(file.name));
if (!entry) {
  console.error('No entry chunk (index-*.js) in the build output.');
  process.exit(1);
}

const routeChunks = measured.filter((file) => file !== entry);
const failures = [];
if (entry.gzip > ENTRY_BUDGET_BYTES) {
  failures.push(
    `entry chunk ${entry.name} is ${(entry.gzip / 1024).toFixed(1)} kB gzipped, budget is ${(
      ENTRY_BUDGET_BYTES / 1024
    ).toFixed(0)} kB`,
  );
}
if (routeChunks.length < MIN_ROUTE_CHUNKS) {
  failures.push(
    `only ${routeChunks.length} route chunks; expected at least ${MIN_ROUTE_CHUNKS}. ` +
      'A screen is probably imported eagerly again.',
  );
}

console.log(`entry ${entry.name}: ${(entry.gzip / 1024).toFixed(1)} kB gzipped`);
console.log(`route chunks: ${routeChunks.length}`);
if (failures.length > 0) {
  for (const failure of failures) console.error(`FAIL ${failure}`);
  process.exit(1);
}
console.log('bundle split within budget');
