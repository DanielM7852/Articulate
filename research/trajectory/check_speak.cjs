// Standalone smoke test for the generated page. Uses Chromium via Playwright.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const { pathToFileURL } = require("node:url");

async function check(page) {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (r) => {
    if (/^https?:/.test(r.url())) errors.push(r.url());
  });
  await page.goto(pathToFileURL(process.argv[2]).href);
  const click = (selector) => page.locator(selector).click();
  const text = (id) => page.locator("#" + id).textContent();
  const select = (id) => click("[data-id=" + id + "]");
  const mode = (id) => click("[data-mode=" + id + "]");
  for (const id of ["slow", "seek", "us", "uk"]) {
    await select(id);
    await page.waitForFunction(() => document.querySelector("audio").readyState > 1);
    const duration = await page.locator("audio").evaluate((a) => a.duration);
    assert.ok(Math.abs(duration * 1000 - Number(await page.locator("#scrub").getAttribute("max"))) < 1);
    const cue = await text("cue");
    assert.equal(cue, id === "seek" ? "Possible missing /p/" : "Brief closure cue");
    for (const view of ["time", "progress"]) {
      await mode(view);
      await page.locator("#scrub").fill("250");
      assert.match(await text("timer"), /0.250/);
      assert.equal(await text("cue"), cue);
      assert.doesNotMatch(await page.locator("#chart").innerHTML(), /NaN|undefined/);
    }
    await click("#play");
    await page.waitForFunction(() => document.querySelector("audio").ended, null, { timeout: 4000 });
  }

  // The band must include every observed reference marker at repeated positions.
  for (const id of ["us", "uk"]) {
    await select(id);
    const contained = await page.evaluate(() => {
      const path = document.querySelector("#band");
      return [...document.querySelectorAll("#chart > circle")].every((c) => {
        const { x, y } = new DOMPoint(c.cx.baseVal.value, c.cy.baseVal.value);
        // Allow for path coordinates rounded to hundredths of a pixel.
        return path.isPointInFill(new DOMPoint(x, y)) || path.isPointInStroke(new DOMPoint(x, y));
      });
    });
    assert.ok(contained, "reference outside band: " + id);
  }
  await select("slow");
  const marker = await page.evaluate(() => {
    const pts = [...document.querySelectorAll("#chart > circle")];
    const index = pts.findIndex(
      (p, i) =>
        i &&
        p.cx.baseVal.value === pts[i - 1].cx.baseVal.value &&
        Math.abs(p.cy.baseVal.value - pts[i - 1].cy.baseVal.value) > 12,
    );
    if (index < 0) return null;
    const box = pts[index].getBoundingClientRect();
    return { x: box.x + box.width / 2, y: box.y + box.height / 2, index };
  });
  assert.ok(marker, "need a repeated position to test marker selection");
  await page.mouse.click(marker.x, marker.y);
  const scrub = await page.locator("#scrub").inputValue();
  assert.ok(Math.abs(Number(scrub) - (12.47 + 20 * marker.index)) < 1);
  await click("#all");
  await page.selectOption("#rate", "0.25");
  await page.locator("#scrub").fill("0");
  await click("#play");
  await page.waitForFunction(() => document.querySelector("audio").currentTime > 0.05);
  await click("#play");
  assert.ok(await page.locator("audio").evaluate((a) => a.paused && a.playbackRate === 0.25 && !a.ended));
  await mode("time");
  await page.setViewportSize({ width: 380, height: 820 });
  await page.waitForFunction(() => document.querySelector("#chart").viewBox.baseVal.width < 380);
  assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
  assert.deepEqual(errors, []);
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  try {
    const page = await browser.newPage({ viewport: { width: 1200, height: 900 } });
    page.setDefaultTimeout(5000);
    await check(page);
    console.log("Speak replay browser checks passed");
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
