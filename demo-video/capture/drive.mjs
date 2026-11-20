// Drives the Articulate web app through intro -> survey -> "track" lesson in real Chrome.
// Usage: node capture/drive.mjs [--dry] [--delay=15] [--voice-check] [--max-min=12] [--hold] [--url=...] [--audio=file.wav]
import { chromium } from 'playwright';
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const args = process.argv.slice(2);
const flag = (n) => args.includes(`--${n}`);
const opt = (n, d) => args.find((a) => a.startsWith(`--${n}=`))?.split('=')[1] ?? d;
const DRY = flag('dry');
const HOLD = flag('hold');
const VOICE_GROUP = opt('voice-group', '');
const VOICE_CHECK = flag('voice-check');
const DELAY = Number(opt('delay', 15));
const MAX_MIN = Number(opt('max-min', 12));
const APP_URL = opt('url', 'http://127.0.0.1:5173/');
const FIXTURE = opt('audio', 'C:/Users/Omkar/calhacks/Articulate/fixtures/voices/Karsten.wav');
const here = dirname(fileURLToPath(import.meta.url));
const shots = join(here, 'shots');

const t0 = Date.now();
const log = (m) => console.log(`[${((Date.now() - t0) / 1000).toFixed(1).padStart(6)}s] ${m}`);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Machine-readable timeline (driver seconds), flushed on every event so a crash keeps data.
const nowS = () => (Date.now() - t0) / 1000;
const localStamp = (() => {
  const d = new Date(t0);
  const p = (x) => String(x).padStart(2, '0');
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
})();
const timeline = { startedAtIso: new Date(t0).toISOString(), syncT: null, events: [] };
const tlFiles = [join(here, `timeline-${localStamp}.json`), join(here, 'timeline-latest.json')];
const flush = () => {
  for (const f of tlFiles) writeFileSync(f, JSON.stringify(timeline, null, 2));
};
const ev = (kind, extra = {}) => {
  const e = { t: Number(nowS().toFixed(3)), kind };
  for (const [k, v] of Object.entries(extra)) if (v !== undefined && v !== '') e[k] = v;
  timeline.events.push(e);
  flush();
};
flush();

if (DRY) {
  rmSync(shots, { recursive: true, force: true });
  mkdirSync(shots, { recursive: true });
}

if (!DRY && DELAY > 0) {
  for (let s = DELAY; s > 0; s--) {
    console.log(`Start your screen recording now - starting in ${s} s`);
    await sleep(1000);
  }
}

const profile = mkdtempSync(join(tmpdir(), 'articulate-demo-'));
const launchArgs = [
  '--disable-infobars',
  '--autoplay-policy=no-user-gesture-required',
  '--use-fake-ui-for-media-stream',
  '--no-first-run',
  '--no-default-browser-check',
];
if (DRY) {
  launchArgs.push('--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${resolve(FIXTURE)}`);
} else {
  launchArgs.push('--kiosk');
}
const context = await chromium.launchPersistentContext(profile, {
  channel: 'chrome',
  headless: DRY,
  viewport: DRY ? { width: 1440, height: 900 } : null,
  ignoreDefaultArgs: ['--enable-automation'],
  args: launchArgs,
});
const origin = new URL(APP_URL).origin;
await context.grantPermissions(['microphone', 'camera'], { origin }).catch(() => {});
if (!VOICE_CHECK) {
  // Skip the voice check: persist what the app stores itself for the default voice (storeVoice({factor: DEFAULT_FACTOR, group: null})).
  await context.addInitScript(() => {
    try {
      if (!localStorage.getItem('articulate.voice')) localStorage.setItem('articulate.voice', JSON.stringify({ factor: 0, group: null }));
    } catch {}
  });
  log('Voice check skipped: seeded articulate.voice = {"factor":0,"group":null}');
}
const page = context.pages()[0] ?? (await context.newPage());
if (!DRY) {
  // --kiosk gives true fullscreen (no tab strip, no infobars); also request fullscreen through the browser's window API.
  try {
    const cdp = await context.newCDPSession(page);
    const { windowId } = await cdp.send('Browser.getWindowForTarget');
    await cdp.send('Browser.setWindowBounds', { windowId, bounds: { windowState: 'fullscreen' } });
  } catch (e) {
    log(`fullscreen via CDP failed: ${e.message}`);
  }
}

let n = 0;
const shot = async (name) => {
  if (!DRY) return;
  const f = join(shots, `${String(++n).padStart(2, '0')}-${name}.png`);
  await page.screenshot({ path: f });
  log(`screenshot ${f}`);
};
const cleanup = async () => {
  await context.close().catch(() => {});
  try {
    rmSync(profile, { recursive: true, force: true });
  } catch {}
};
process.on('SIGINT', async () => {
  await cleanup();
  process.exit(130);
});

try {
  // SYNC FLASH: white 500 ms then black 300 ms, so the recording can be aligned to driver time.
  const flashPage = (color) =>
    page.setContent(`<!doctype html><html><head><style>html,body{margin:0;height:100%;background:${color};cursor:none}</style></head><body></body></html>`);
  await flashPage('#fff');
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r()))));
  timeline.syncT = Number(nowS().toFixed(3));
  flush();
  log(`SYNC FLASH white painted (syncT=${timeline.syncT}s)`);
  await sleep(500);
  await flashPage('#000');
  await sleep(300);
  log('Loading app');
  await page.goto(APP_URL, { waitUntil: 'domcontentloaded' });
  const begin = page.getByRole('button', { name: 'Begin' });
  if (flag('probe')) {
    // Launch check: load, wait, screenshot, report window vs screen size, close cleanly.
    await begin.waitFor({ timeout: 30000 });
    await sleep(6000);
    mkdirSync(shots, { recursive: true });
    await page.screenshot({ path: join(shots, 'probe.png') });
    log('probe ' + JSON.stringify(await page.evaluate(() => ({ inner: [innerWidth, innerHeight], outer: [outerWidth, outerHeight], screen: [screen.width, screen.height], fullscreen: !!document.fullscreenElement || (innerHeight === screen.height) }))));
    await cleanup();
    process.exit(0);
  }
  await begin.waitFor({ timeout: 30000 });
  ev('app-loaded');
  await sleep(DRY ? 500 : 2500); // let viewers see the landing page
  await shot('landing');
  await begin.click();
  ev('greeting');
  log('Ava intro: greeting playing (hands off)');
  await sleep(3000);
  await shot('greeting');

  // Greeting ends -> head dissolves -> /quiz/1
  const heading = (re) => page.getByRole('heading', { name: re });
  await heading(/feel more comfortable with/i).waitFor({ timeout: 120000 });
  log('Survey Q1');
  ev('survey-q', { text: 'Q1: What would you like to feel more comfortable with?' });
  await sleep(1500);
  await shot('quiz1');

  const pause = () => sleep(1500);
  const cont = page.getByRole('button', { name: 'Continue' });
  const advance = async () => {
    await page.waitForFunction(() => {
      const b = [...document.querySelectorAll('button')].find((x) => x.textContent?.trim() === 'Continue');
      return b && !b.disabled;
    });
    await cont.click();
  };

  await page.getByRole('checkbox', { name: /Everyday conversations/ }).click();
  log('Q1: Everyday conversations');
  ev('survey-q', { text: 'Q1 answer: Everyday conversations' });
  await pause();
  await shot('quiz1-answered');
  await advance();

  await heading(/Which sounds most like your routine/i).waitFor();
  log('Survey Q2');
  ev('survey-q', { text: 'Q2: Which sounds most like your routine?' });
  await pause();
  await shot('quiz2');
  await page.getByRole('radio', { name: /A regular routine/ }).click();
  log('Q2: A regular routine');
  ev('survey-q', { text: 'Q2 answer: A regular routine' });
  await pause();
  await page.getByRole('radio', { name: 'Unhurried' }).click();
  log('Q2 pace: Unhurried');
  ev('survey-q', { text: 'Q2 pace: Unhurried' });
  await pause();
  await shot('quiz2-answered');
  await advance();

  await heading(/When a sound feels new/i).waitFor();
  log('Survey Q3');
  ev('survey-q', { text: 'Q3: When a sound feels new...' });
  await pause();
  await shot('quiz3');
  await page.getByRole('radio', { name: /Watching the mouth/ }).click();
  log('Q3: Watching the mouth');
  ev('survey-q', { text: 'Q3 answer: Watching the mouth' });
  await pause();
  await page.getByRole('radio', { name: 'A little guidance' }).click();
  log('Q3 guidance: A little guidance');
  ev('survey-q', { text: 'Q3 guidance: A little guidance' });
  await pause();
  await shot('quiz3-answered');
  await advance();

  await page.waitForURL(/lesson|tutorial/, { timeout: 30000 });
  if (/tutorial/.test(page.url())) throw new Error('Routed to tutorial instead of lesson: ' + page.url());
  log('Lesson: track');
  // On first run the lesson opens straight into a voice check ("Hold uh") once the mic starts; if a Begin
  // button shows up instead (setup phase), press it. Learner turns are never clicked past.
  await sleep(2000);
  await shot('lesson-setup');
  log(`Reached lesson at ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  const lessonBegin = page.getByRole('button', { name: 'Begin', exact: true });
  const setupDeadline = Date.now() + 8000;
  while (Date.now() < setupDeadline) {
    if (await page.locator('.wl-status-text').count()) break;
    if (await lessonBegin.isEnabled().catch(() => false)) {
      await lessonBegin.click();
      log('Pressed lesson Begin');
      break;
    }
    await sleep(300);
  }
  log('Lesson running (hands off from here)');
  ev('lesson-start');

  // Observe phases; never click.
  const read = () =>
    page.evaluate(() => {
      const st = document.querySelector('.wl-status-text')?.textContent?.trim() || '';
      const warn = document.querySelector('.wl-status [role=alert]')?.textContent?.trim() || '';
      const cap = document.querySelector('.wl-caption .cap-text')?.textContent?.trim() || '';
      const head = document.querySelector('.lp-head h1, .lp-head h2')?.textContent?.trim() || '';
      const vc = document.querySelector('.vc-title')?.textContent?.trim() || '';
      const fb = document.querySelector('.wl-feedback')?.getAttribute('aria-pressed') ?? null;
      return { st, warn, cap, head, vc, fb };
    });
  const deadline = Date.now() + MAX_MIN * 60000;
  let last = '';
  let lastCap = '';
  let lastVc = '';
  let turnShot = false;
  let introShot = false;
  let complete = false;
  let reachedTurn = false;
  // Event-mapping state
  const PRAISE = ['Great!', 'Good job!', 'Well done!', 'Nice!', "That's it!", 'Nicely done!', 'There you go!'];
  const undouble = (c) => {
    const h = c.length / 2;
    return Number.isInteger(h) && h > 0 && c.slice(0, h) === c.slice(h) ? c.slice(0, h) : c;
  };
  const partOf = (st) => (st.match(/Part \d+ of \d+ \u00b7 ([^\u00b7]+?)(?: \u00b7|$)/) || [])[1]?.trim();
  let curPart = null;
  let attemptOpen = false; // a live attempt started and has not yet passed
  let afterAttempt = false; // an attempt ended without a pass: Ava lines are feedback
  let partTurned = false; // saw 'Your turn' for the current part
  let lastFb = null;
  let wordDone = false;
  const markPass = (part) => {
    if (!attemptOpen) return;
    attemptOpen = false;
    afterAttempt = false;
    ev('pass', { part });
  };
  while (Date.now() < deadline) {
    const s = await read().catch(() => null);
    if (!s) {
      await sleep(500);
      continue;
    }
    // Voice check sub-stages (first run only): the learner speaks uh / eee / ah / oo / eh / a, then a group is picked.
    if (s.vc && s.vc !== lastVc) {
      lastVc = s.vc;
      log(`VOICE CHECK: ${s.vc}${/^Hold/.test(s.vc) ? '  <-- speak now' : ''}`);
      if (/Whose voice/.test(s.vc)) {
        await shot('voice-group');
        if (VOICE_GROUP) {
          await sleep(1500);
          await page.getByRole('radio', { name: VOICE_GROUP, exact: true }).click();
          log(`Voice group picked by script: ${VOICE_GROUP}`);
        } else {
          log('PICK YOUR VOICE GROUP NOW (click Man/Woman/Boy/Girl)');
          const ok = await page
            .waitForFunction(() => !document.querySelector('.vc-title')?.textContent?.includes('Whose voice'), null, { timeout: 120000 })
            .then(() => true, () => false);
          if (!ok) throw new Error('Voice group was not picked within 2 minutes');
          log('Voice group picked by user; continuing hands-off');
        }
      } else if (DRY && /again|try/i.test(s.vc)) {
        // headless fake mic cannot say vowels: skip retries so the test reaches the lesson
        await sleep(500);
        const skip = page.getByRole('button', { name: /^(Skip|Try again)/ });
        if (await skip.count()) await skip.first().click();
      }
    }
    if (s.fb !== null && s.fb !== undefined) {
      const on = s.fb === 'true';
      if (lastFb !== null && on !== lastFb) ev('feedback-toggle', { text: on ? 'on' : 'off' });
      lastFb = on;
    }
    const key = `${s.st}|${s.warn}|${s.head}`;
    if (key !== last) {
      last = key;
      const part = partOf(s.st);
      if (/^Your turn/.test(s.st)) {
        if (!attemptOpen) ev('attempt-live', { status: s.st, part });
        attemptOpen = true;
        afterAttempt = false;
      } else if (/ready when you are/i.test(s.st)) {
        attemptOpen = false;
        afterAttempt = true;
        ev('ready', { status: s.st, part });
      } else if (/try \d/.test(s.st)) {
        if (attemptOpen) afterAttempt = true;
        attemptOpen = false;
      } else if (/complete$/.test(s.st)) {
        markPass(curPart);
        if (!wordDone) {
          wordDone = true;
          ev('word-complete', { status: s.st });
        }
      } else if (part && part !== curPart) {
        markPass(curPart);
        curPart = part;
        partTurned = false;
        afterAttempt = false;
        ev('part-intro', { part, status: s.st, prompt: s.head });
      }
      let tag = 'phase';
      if (/^Your turn/.test(s.st)) {
        tag = 'Your turn - speak now';
        reachedTurn = true;
      } else if (/Voice check/.test(s.st)) tag = 'Voice check - hold "uh" about a second (speak now)';
      else if (/complete$/.test(s.st)) tag = 'Word complete';
      else if (/try \d/.test(s.st)) tag = 'Retry';
      else if (/Say .*or ask Ava/.test(s.st)) tag = 'Coaching (Ava talking, you may reply)';
      else if (s.st) tag = 'Ava intro / watch';
      log(`${tag} | status="${s.st}"${s.warn ? ` warn="${s.warn}"` : ''} | prompt="${s.head}"`);
      if (!introShot && s.st && !/Voice check|Your turn/.test(s.st)) {
        introShot = true;
        await shot('part-intro');
      }
      if (/^Your turn/.test(s.st) && !turnShot) {
        turnShot = true;
        await sleep(800);
        await shot('your-turn');
      }
      if (/complete$/.test(s.st)) {
        complete = true;
        break;
      }
    }
    if (s.cap && s.cap !== lastCap) {
      lastCap = s.cap;
      log(`  Ava: ${s.cap.slice(0, 140)}`);
      if (/^That[’']s \w+\. Nice work/.test(s.cap)) complete = true;
      const c = undouble(s.cap).replace(/\u2019/g, "'");
      const cp = curPart || undefined;
      if (PRAISE.includes(c)) {
        markPass(cp);
        ev('praise', { text: c, part: cp });
      } else if (/^That's \w+\. Nice work/.test(c)) {
        markPass(cp);
        if (!wordDone) {
          wordDone = true;
          ev('word-complete', { text: c });
        }
      } else if (/^Your turn/.test(c)) {
        partTurned = true;
        ev('your-turn', { text: c, part: cp });
      } else if (/replay/i.test(c)) {
        ev('replay', { text: c, part: cp });
      } else if (afterAttempt) {
        ev('feedback', { text: c, part: cp });
      } else if (!partTurned && !/\s/.test(c) && c.length <= 8) {
        ev('pronounce', { text: c, part: cp });
      } else {
        ev('caption', { text: c, part: cp });
      }
    }
    if (DRY && reachedTurn && turnShot) {
      log('DRY: reached first Your turn, stopping');
      break;
    }
    await sleep(400);
  }
  if (complete) {
    log('Word complete');
    await shot('complete');
  } else if (!(DRY && reachedTurn)) log(`Timed out after ${MAX_MIN} min without completion`);
  await sleep(3000);
  if (HOLD && !DRY) {
    log('--hold: leaving window open; Ctrl+C to exit');
    await new Promise(() => {});
  }
} catch (e) {
  log(`ERROR: ${e.message}`);
  await page.screenshot({ path: join(here, 'error.png') }).catch(() => {});
  process.exitCode = 1;
} finally {
  await cleanup();
}
