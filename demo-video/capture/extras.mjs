// Captures live / school / recap screen clips. Usage: node capture/extras.mjs [--only=live|school|recap|all] [--audio=x.wav]
import { chromium } from 'playwright';
import { mkdtempSync, mkdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { startRecording } from './screencast.mjs';

const args = process.argv.slice(2);
const opt = (n, d) => args.find((a) => a.startsWith(`--${n}=`))?.split('=')[1] ?? d;
const ONLY = opt('only', 'all');
const FIXTURE = resolve(opt('audio', 'C:/Users/Omkar/calhacks/Articulate/fixtures/voices/Karsten.wav'));
const BASE = 'http://127.0.0.1:5173';
const here = dirname(fileURLToPath(import.meta.url));
const OUT = join(here, '..', 'public', 'extras');
mkdirSync(OUT, { recursive: true });
const FFMPEG = ['npx', 'remotion', 'ffmpeg'];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const log = (m) => console.log(`[${new Date().toLocaleTimeString()}] ${m}`);

async function launch(withMic) {
  const profile = mkdtempSync(join(tmpdir(), 'xa-profile-'));
  const a = ['--disable-infobars', '--autoplay-policy=no-user-gesture-required', '--use-fake-ui-for-media-stream', '--no-first-run', '--no-default-browser-check', '--hide-scrollbars'];
  if (withMic) a.push('--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${FIXTURE}`);
  const context = await chromium.launchPersistentContext(profile, {
    channel: 'chrome', headless: true, viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1,
    ignoreDefaultArgs: ['--enable-automation'], args: a,
  });
  await context.grantPermissions(['microphone', 'camera'], { origin: BASE }).catch(() => {});
  await context.addInitScript(() => {
    try { if (!localStorage.getItem('articulate.voice')) localStorage.setItem('articulate.voice', JSON.stringify({ factor: 0, group: null })); } catch {}
    const s = document.createElement('style');
    s.textContent = '*{cursor:none !important}';
    document.addEventListener('DOMContentLoaded', () => document.head.appendChild(s));
  });
  const page = context.pages()[0] ?? (await context.newPage());
  const close = async () => { await context.close().catch(() => {}); try { rmSync(profile, { recursive: true, force: true }); } catch {} };
  return { context, page, close };
}

async function smoothScroll(page, to, ms) {
  await page.evaluate(([to, ms]) => new Promise((res) => {
    const from = window.scrollY, t0 = performance.now();
    const step = (now) => {
      const p = Math.min(1, (now - t0) / ms), e = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
      window.scrollTo(0, from + (to - from) * e);
      p < 1 ? requestAnimationFrame(step) : res();
    };
    requestAnimationFrame(step);
  }), [to, ms]);
}

async function finish(rec, name) {
  const r = await rec.stop(join(OUT, `${name}.mp4`), join(OUT, `${name}-timeline.json`), FFMPEG);
  log(`${name}: ${r.durationS}s, ${r.count} frames, events=${r.events.map((e) => e.kind).join(',')}`);
}

async function live() {
  const { context, page, close } = await launch(false);
  try {
    await page.goto(`${BASE}/teach.html#/live?demo=1`, { waitUntil: 'domcontentloaded' });
    await sleep(6000);
    const rec = await startRecording(context, page);
    rec.mark('start');
    await sleep(18000);
    const sum = page.locator('summary', { hasText: 'Activity' });
    await sum.click();
    rec.mark('activity-open');
    await sleep(22000);
    rec.mark('end');
    await finish(rec, 'live');
  } finally { await close(); }
}

async function school() {
  const { context, page, close } = await launch(false);
  try {
    await page.goto(`${BASE}/teach.html#/school`, { waitUntil: 'domcontentloaded' });
    await sleep(4000);
    const rec = await startRecording(context, page);
    rec.mark('start');
    await sleep(2000);
    const max = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
    log(`school scroll max ${max}`);
    rec.mark('scroll-down');
    await smoothScroll(page, max, 3000);
    await sleep(2000);
    rec.mark('scroll-up');
    await smoothScroll(page, 0, 3000);
    await sleep(2000);
    rec.mark('end');
    await finish(rec, 'school');
  } finally { await close(); }
}

async function recap() {
  const { context, page, close } = await launch(true);
  let rec = null;
  page.on('response', async (r) => { const u = r.url(); if (u.includes("/live/")) { let b = ''; if (/recap|coach/.test(u)) b = (await r.text().catch(() => '')).slice(0, 500); log('net ' + r.request().method() + ' ' + u.replace(BASE, '').slice(0, 80) + ' ' + r.status() + ' ' + b); } });
  try {
    await page.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' });
    const begin = page.getByRole('button', { name: 'Begin' });
    await begin.waitFor({ timeout: 30000 });
    await page.getByLabel('Name').fill('maya');
    await begin.click();
    const heading = (re) => page.getByRole('heading', { name: re });
    await heading(/feel more comfortable with/i).waitFor({ timeout: 120000 });
    const cont = page.getByRole('button', { name: 'Continue' });
    const advance = async () => {
      await page.waitForFunction(() => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent?.trim() === 'Continue'); return b && !b.disabled; });
      await cont.click();
    };
    await page.getByRole('checkbox', { name: /Everyday conversations/ }).click(); await advance();
    await heading(/Which sounds most like your routine/i).waitFor();
    await page.getByRole('radio', { name: /A regular routine/ }).click();
    await page.getByRole('radio', { name: 'Unhurried' }).click(); await advance();
    await heading(/When a sound feels new/i).waitFor();
    await page.getByRole('radio', { name: /Watching the mouth/ }).click();
    await page.getByRole('radio', { name: 'A little guidance' }).click(); await advance();
    await page.waitForURL(/lesson|tutorial/, { timeout: 30000 });
    log('in lesson ' + page.url());
    await sleep(2000);
    const lessonBegin = page.getByRole('button', { name: 'Begin', exact: true });
    const sd = Date.now() + 8000;
    while (Date.now() < sd) {
      if (await page.locator('.wl-status-text').count()) break;
      if (await lessonBegin.isEnabled().catch(() => false)) { await lessonBegin.click(); break; }
      await sleep(300);
    }
    const finishBtn = page.getByRole('button', { name: 'Finish', exact: true });
    const lessonStart = Date.now();
    let lastSt = '';
    while (!(await finishBtn.isVisible().catch(() => false))) {
      if (Date.now() - lessonStart > 25 * 60000) throw new Error('lesson never reached Finish');
      const st = await page.evaluate(() => document.querySelector('.wl-status-text')?.textContent?.trim() || '').catch(() => '');
      if (st !== lastSt) { lastSt = st; log('lesson: ' + st); }
      if (Date.now() - lessonStart > 6 * 60000 && Date.now() - (globalThis.__lastSkip ?? 0) > 20000) {
        globalThis.__lastSkip = Date.now();
        const r = await page.evaluate(() => {
          const bs = [...document.querySelectorAll('button')];
          const names = bs.map((b) => b.textContent.trim() + (b.disabled ? '(disabled)' : ''));
          const t = bs.find((b) => /Next part|^Skip/.test(b.textContent.trim()) && !b.disabled);
          if (t) t.click();
          return names.join(' / ') + ' -> ' + (t ? 'clicked ' + t.textContent.trim() : 'none');
        }).catch((e) => String(e));
        log('hurry: ' + r);
      }
      await sleep(1000);
    }
    await sleep(12000);
    rec = await startRecording(context, page);
    await sleep(500);
    rec.mark('finish-click');
    await finishBtn.click();
    const title = () => page.locator('h1.recap-title').first().textContent({ timeout: 500 }).then((t) => t?.trim() ?? '', () => '');
    const errTitles = ["This recap isn't available", 'Taking longer than expected', 'Nothing to recap yet', "We couldn't write your recap"];
    let pending = false, ready = false, errored = '';
    const dl = Date.now() + 6 * 60000;
    while (Date.now() < dl) {
      const t = await title();
      if (t) {
        if (/Writing your recap/i.test(t)) { if (!pending) { pending = true; rec.mark('recap-pending'); log('pending'); } }
        else if (errTitles.some((e) => t.includes(e))) { errored = t; break; }
        else { rec.mark('recap-ready', t); log('ready: ' + t); ready = true; break; }
      }
      await sleep(400);
    }
    if (!ready) {
      rec.mark('recap-error', errored || 'timeout');
      await sleep(2000); rec.mark('end');
      await finish(rec, 'recap');
      throw new Error('recap error: ' + (errored || 'timeout'));
    }
    await sleep(3500);
    const h2s = await page.locator('h2.recap-h2').allTextContents();
    for (let i = 0; i < h2s.length; i++) {
      const txt = h2s[i].trim();
      rec.mark('section', txt);
      await page.evaluate((i) => {
        const el = document.querySelectorAll('h2.recap-h2')[i];
        const y = el.getBoundingClientRect().top + window.scrollY - 80;
        const from = window.scrollY, t0 = performance.now();
        return new Promise((res) => {
          const step = (now) => { const p = Math.min(1, (now - t0) / 1500), e = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2; window.scrollTo(0, from + (y - from) * e); p < 1 ? requestAnimationFrame(step) : res(); };
          requestAnimationFrame(step);
        });
      }, i);
      await sleep(4000);
    }
    rec.mark('end');
    await finish(rec, 'recap');
  } finally { await close(); }
}

const jobs = { live, school, recap };
const run = ONLY === 'all' ? ['live', 'school', 'recap'] : [ONLY];
for (const j of run) { log('=== ' + j); await jobs[j](); }
log('done');
