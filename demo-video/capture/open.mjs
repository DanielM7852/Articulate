// Open the app in a normal Chrome window for hands-on testing: voice check skipped, mic and camera allowed, no automation.
// Usage: node capture/open.mjs [--url=http://localhost:5173/]. Exits when the window is closed.
import { chromium } from 'playwright';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const urlArg = process.argv.find((a) => a.startsWith('--url='));
const APP_URL = urlArg ? urlArg.slice(6) : 'http://localhost:5173/';

const profile = mkdtempSync(join(tmpdir(), 'articulate-test-'));
const context = await chromium.launchPersistentContext(profile, {
  channel: 'chrome',
  headless: false,
  viewport: null,
  ignoreDefaultArgs: ['--enable-automation'],
  args: ['--start-maximized', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required', '--no-first-run', '--no-default-browser-check'],
});
await context.grantPermissions(['microphone', 'camera'], { origin: new URL(APP_URL).origin }).catch(() => {});
await context.addInitScript(() => {
  try {
    if (!localStorage.getItem('articulate.voice')) localStorage.setItem('articulate.voice', JSON.stringify({ factor: 0, group: null }));
  } catch {}
});
const page = context.pages()[0] ?? (await context.newPage());
await page.goto(APP_URL);
console.log(`Opened ${APP_URL} (voice check skipped). Close the window to exit.`);
await new Promise((done) => context.on('close', done));
