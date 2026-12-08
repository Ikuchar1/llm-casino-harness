// End-to-end check of the showcase demo in a real browser (Playwright + local Chrome).
//
//   NODE_PATH=<dir holding playwright> node tests/js/demo_e2e.js [--out DIR] [--python PY] [--sizes 1280x720,1920x1080]
//
// Starts scripts/demo_server.py on a free port with a throwaway results file (so the
// real demo/visitor_results.jsonl is never touched), then at each window size:
//   attract screen -> tap -> play 3 hands, each followed by the automatic in-place reveal
//   (it runs with no taps; one tap mid-reveal checks fast-forward, with no hint on screen) and
//   a "Next hand" that waits for a tap (no countdown) -> tally (waits for its button too) ->
//   results (every row collapsed; at the first size, left idle it returns to attract) ->
//   presenter mode (Shift+Alt+P), search a deal, play it, a random one, See results ->
//   results -> forced deals from the presenter chart (a 9-card hand, split hands, agent
//   splits, a long dealer hand, a pair of 10s, a soft hand, a double, an AI reply with no
//   move) with a geometry check that nothing overlaps. Also an attract screen with an empty board,
//   and the friendly "not ready" screen (no deal ready / no demo_data.json; the command only in the console).
//   Then the settings popup (gear / Shift+Alt+S): it clears the header board, the table and
//   the controls; its text is >= 14px on screen; Escape and a click outside close it without
//   starting a game; its switch turns presenter mode on (closing the popup, so "16 vs 10" +
//   Enter in the search box deals) and off; "Reset live board" needs two taps, then the board
//   (header and attract) reads empty and the old results sit in an archive file next to the
//   throwaway results file; a server error on reset leaves the board alone. Settings screenshots go to <out>/settings/.
// Fails on any page error or console error, if the board did not count exactly the
// one visitor game, if a presenter hand was posted, if a reveal needed a tap, or if any
// badge, name label, seat or control overlaps another. Screenshots go to --out.
"use strict";
const { spawn } = require("child_process");
const fs = require("fs");
const net = require("net");
const os = require("os");
const path = require("path");

let playwright;
try { playwright = require("playwright"); } catch (e) {
  console.error("playwright not found: set NODE_PATH to a node_modules dir that has it"); process.exit(2);
}

const ROOT = path.join(__dirname, "..", "..");
const args = process.argv.slice(2);
const opt = (name, dflt) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : dflt; };
const OUT = opt("--out", fs.mkdtempSync(path.join(os.tmpdir(), "demo-e2e-")));
// a git worktree (.claude/worktrees/<name>) has no .venv of its own: fall back to the main checkout's
const PY = opt("--python", [path.join(ROOT, ".venv", "bin", "python"), path.join(ROOT, "..", "..", "..", ".venv", "bin", "python")]
  .find((p) => fs.existsSync(p)) || "python3");
const SIZES = opt("--sizes", "1280x720,1920x1080,2560x1440").split(",").map((s) => s.split("x").map(Number));
const ONLY = opt("--only", "");   // "gear": just the kiosk gear checks; "empty": just the "not ready" screens
fs.mkdirSync(OUT, { recursive: true });

function freePort() {
  return new Promise((resolve) => { const s = net.createServer(); s.listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => resolve(p)); }); });
}
const problems = [];
const INTRO = "Both AIs are the same free, open-source model. The Coached AI also gets the odds, a few tips, and a second look.";
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

async function startServer() {
  const port = await freePort();
  const results = path.join(OUT, "visitor_results.jsonl");
  if (fs.existsSync(results)) fs.unlinkSync(results);
  const proc = spawn(PY, [path.join(ROOT, "scripts", "demo_server.py"), "--port", String(port), "--results", results], { stdio: ["ignore", "pipe", "pipe"] });
  proc.stderr.on("data", () => {});
  for (let k = 0; k < 50; k++) {
    try { const r = await fetch(`http://127.0.0.1:${port}/api/board`); if (r.ok) return { proc, port }; } catch (e) { /* not up yet */ }
    await wait(100);
  }
  proc.kill(); throw new Error("demo server did not start");
}

// Click whatever moves the flow forward until `done()` is true.
async function drive(page, done, { label, chip = "stand", shots = {}, tag, limit = 240000, ctas = true } = {}) {
  const t0 = Date.now();
  while (!(await done())) {
    if (Date.now() - t0 > limit) throw new Error(`timed out driving ${label}`);
    const errs = problems.filter((p) => / (pageerror|console):/.test(p));
    if (errs.length) throw new Error(`page errors while driving ${label}:\n${errs.join("\n")}`);
    // ctas: false for presenter hands, whose "Next deal" opens the panel: the reveal can end
    // between the done() check and this one, and clicking it then would cover the CTAs
    const cta = page.locator("#ctas .cta.next");
    if (ctas && await cta.count()) {
      const text = (await cta.first().textContent()).trim();
      if (shots[text]) { await page.screenshot({ path: path.join(OUT, `${tag}-${shots[text]}.png`) }); delete shots[text]; }
      await cta.first().click();
      await wait(250);
      continue;
    }
    if (await clickChip(page, chip, shots, tag)) continue;
    await wait(150);
  }
}

// Click one enabled chip. `chip` is an action or a list of them used in order (the last one
// repeats); an action that is not legal falls back to the first enabled chip.
const chipCount = new WeakMap();
async function clickChip(page, chip, shots = {}, tag) {
  const enabled = page.locator("#chips .chip:not([disabled]):not(.hide)");
  if (!(await enabled.count())) return false;
  const seq = Array.isArray(chip) ? chip : [chip];
  const n = chipCount.get(page) || 0;
  chipCount.set(page, n + 1);
  const act = seq[Math.min(n, seq.length - 1)];
  const want = page.locator(`#chips .chip[data-act="${act}"]:not([disabled])`);
  if (shots.chips) { await page.screenshot({ path: path.join(OUT, `${tag}-${shots.chips}.png`) }); delete shots.chips; }
  await ((await want.count()) ? want : enabled.first()).click();
  await wait(250);
  return true;
}

const phase = (page) => page.evaluate(() => window.__demo.state.phase);
const revealing = (page) => page.evaluate(() => window.__demo.state.revealing);

// Everything that must not overlap once a reveal has finished: outcome badges, seat name
// labels, each seat's cards, the dealer's cards, the controls; and all of it on screen.
async function layoutProblems(page) {
  return page.evaluate(() => {
    const out = [], pad = 2;
    const R = (el) => el.getBoundingClientRect();
    const union = (els) => els.map(R).reduce((a, b) => a ? { left: Math.min(a.left, b.left), top: Math.min(a.top, b.top), right: Math.max(a.right, b.right), bottom: Math.max(a.bottom, b.bottom) } : b, null);
    const hit = (a, b) => a && b && a.left < b.right - pad && b.left < a.right - pad && a.top < b.bottom - pad && b.top < a.bottom - pad;
    const boxes = [];
    for (const seat of document.querySelectorAll(".seat")) {
      if (getComputedStyle(seat).display === "none") continue;
      const k = seat.dataset.seat;
      boxes.push([`${k} cards`, union([...seat.querySelectorAll(".card")]), k]);
      boxes.push([`${k} name`, R(seat.querySelector(".name")), k]);
      seat.querySelectorAll(".badge.on").forEach((b, i) => boxes.push([`${k} badge ${i}`, R(b), k]));
      seat.querySelectorAll(".slot").forEach((b) => boxes.push([`${k} chip`, R(b), k]));
    }
    boxes.push(["dealer cards", union([...document.querySelectorAll("#dealerHand .card")]), "dealer"]);
    document.querySelectorAll("#ctas .cta").forEach((b, i) => boxes.push([`button ${i}`, R(b), "controls"]));
    for (let i = 0; i < boxes.length; i++) {
      const [ni, ri, si] = boxes[i];
      if (!ri) continue;
      if (ri.left < -pad || ri.top < -pad || ri.right > innerWidth + pad || ri.bottom > innerHeight + pad) out.push(`${ni} off screen`);
      for (let j = i + 1; j < boxes.length; j++) {
        const [nj, rj, sj] = boxes[j];
        // inside one seat the badge sits on its cards by design; it must still clear the
        // name label, the chip and the other hand's badge
        const kind = (n) => n.split(" ")[1];
        if (si === sj) {
          const pair = [kind(ni), kind(nj)].sort().join("+");
          if (!["badge+name", "badge+chip", "badge+badge"].includes(pair)) continue;
        }
        if (hit(ri, rj)) out.push(`${ni} overlaps ${nj}`);
      }
    }
    // the "Best move" line under the situation must clear the situation line and every total pill
    const best = document.querySelector("#bestMove.on");
    if (best) {
      const near = [["situation", document.querySelector(".situation")], ...[...document.querySelectorAll(".seat .tot.on, .dealer .tot.on")].map((t) => [`${t.closest(".seat, .dealer").dataset.seat || "dealer"} total`, t])];
      for (const [n, el] of near) if (el && getComputedStyle(el).opacity !== "0" && hit(R(best), R(el))) out.push(`best move line covers ${n}`);
    }
    // the gold ring on the best chip only lasts through the reveal
    if (!window.__demo.state.revealing && document.querySelector("#chips .chip.best")) out.push("best-move ring left on a chip after the reveal");
    // the gold outline marks the split hand being played; none is left once the hand is over
    document.querySelectorAll(".hand.active").forEach((h) => out.push(`${h.closest(".seat").dataset.seat} hand still outlined`));
    return out;
  });
}

// Play the visitor's hand to the reveal, then let the reveal run with no taps.
// Returns how long the reveal took (ms) from the first chip flip to the hold.
async function playAndReveal(page, tag, { chip = "stand", shots = {}, ffAt = null, label }) {
  const t0 = Date.now();
  chipCount.set(page, 0);
  while (!(await revealing(page))) {
    if (Date.now() - t0 > 90000) throw new Error(`${tag}: ${label} never reached the reveal`);
    if (await clickChip(page, chip, shots, tag)) continue;
    await wait(80);
  }
  const start = Date.now(), seen = new Set();
  while ((await phase(page)) !== "hold") {
    if (Date.now() - start > 20000) throw new Error(`${tag}: ${label} reveal did not finish on its own`);
    const ph = await phase(page);
    if (!seen.has(ph)) {
      seen.add(ph);
      if (shots[ph]) { await wait(ph === "playout" ? 700 : 350); await page.screenshot({ path: path.join(OUT, `${tag}-${shots[ph]}.png`) }); }
      if (ph === ffAt) {
        // tap the (disabled) chip bar: the tap must fall through to the table and speed things up
        const bar = await page.locator("#chips.reveal").boundingBox().catch(() => null);
        const vp = page.viewportSize();
        if (!bar) problems.push(`${tag}: ${label} has no chip bar during the "${ph}" phase to tap`);
        if (await page.locator("#tapnote:not(.hide)").count()) problems.push(`${tag}: ${label} a tap hint shows during the reveal`);
        if (bar) await page.mouse.click(bar.x + bar.width / 2, bar.y + bar.height / 2);
        else await page.mouse.click(vp.width * 0.5, vp.height * 0.06);
        await wait(60);
        if (!(await page.evaluate(() => window.__demo.fastForwarded))) problems.push(`${tag}: ${label} a tap on the chip bar during the reveal did not fast-forward`);
      }
    }
    await wait(40);
  }
  return Date.now() - start;
}

// The operator settings popup. Leaves the board empty (the next size counts from there).
async function settingsCheck(page, port, tag, first) {
  const SHOTS = path.join(OUT, "settings");
  fs.mkdirSync(SHOTS, { recursive: true });
  const isOpen = () => page.locator("#settings.on").count().then(Boolean);
  const mode = () => page.evaluate(() => window.__demo.state.mode);
  await page.goto("about:blank");
  await page.goto(`http://127.0.0.1:${port}/index.html`);
  await page.waitForSelector("#attract:not(.hide)");
  await wait(1500);

  // the gear is on screen and clear of the header board, the table and the controls
  const clash = await page.evaluate(() => {
    const R = (el) => el.getBoundingClientRect(), out = [];
    const hit = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
    const g = R(document.querySelector("#gearBtn"));
    if (g.left < 0 || g.top < 0 || g.right > innerWidth || g.bottom > innerHeight || g.width < 10) out.push("gear off screen");
    for (const [n, sel] of [["header board", ".plaque"], ["table", ".table"], ["chips", "#chips"], ["note", ".note"], ["attract board", "#attractBoard"]]) {
      const el = document.querySelector(sel);
      if (el && hit(g, R(el))) out.push(`gear overlaps the ${n}`);
    }
    return out;
  });
  if (clash.length) problems.push(`${tag}: ${clash.join("; ")}`);

  // Shift+Alt+S opens it; Escape closes it and does not start a game
  await page.keyboard.press("Shift+Alt+KeyS");
  await page.waitForSelector("#settings.on");
  await wait(300);
  const popup = await page.evaluate(() => {
    const r = document.querySelector("#settings").getBoundingClientRect(), p = document.querySelector(".plaque").getBoundingClientRect();
    return { off: r.left < 0 || r.top < 0 || r.right > innerWidth || r.bottom > innerHeight, coversBoard: r.left < p.right && p.left < r.right && r.top < p.bottom && p.top < r.bottom };
  });
  if (popup.off) problems.push(`${tag}: settings popup runs off screen`);
  if (popup.coversBoard) problems.push(`${tag}: settings popup covers the header board`);
  if ((await page.locator("#presSwitch").getAttribute("aria-checked")) !== "false") problems.push(`${tag}: presenter switch is on outside presenter mode`);
  // its smallest text is readable on screen (canvas px times the canvas scale)
  const smallest = await page.evaluate(() => {
    const scale = document.querySelector("#settings").getBoundingClientRect().width / document.querySelector("#settings").offsetWidth;
    return Math.min(...[...document.querySelectorAll("#settings h3, #settings kbd, #settings b, #settings small, #settings button")]
      .filter((el) => el.textContent.trim()).map((el) => parseFloat(getComputedStyle(el).fontSize) * scale));
  });
  if (smallest < 14) problems.push(`${tag}: settings popup text renders at ${smallest.toFixed(1)}px (< 14px)`);
  await page.screenshot({ path: path.join(SHOTS, `${tag}-1-open-attract.png`) });
  await page.keyboard.press("Escape");
  await wait(300);
  if (await isOpen()) problems.push(`${tag}: Escape did not close the settings popup`);
  if ((await mode()) !== "attract") problems.push(`${tag}: Escape on the settings popup started a game`);
  await page.keyboard.press("Shift+Alt+KeyS");
  await page.waitForSelector("#settings.on");
  await page.keyboard.press("Shift+Alt+KeyS");
  await wait(300);
  if (await isOpen()) problems.push(`${tag}: Shift+Alt+S did not close the settings popup`);

  // the gear opens it; the switch turns presenter mode on and closes the popup, so the
  // panel's search box gets its keys ("16 vs 10" + Enter deals); the switch turns it off again
  await page.locator("#gearBtn").click();
  await page.waitForSelector("#settings.on");
  await page.locator("#presSwitch").click();
  await page.waitForFunction(() => window.__demo.state.presenter && document.querySelector("#panel.on"));
  await wait(700);
  if ((await page.locator("#presSwitch").getAttribute("aria-checked")) !== "true") problems.push(`${tag}: presenter switch did not turn on`);
  if (await isOpen()) problems.push(`${tag}: the settings popup stayed open over the presenter panel`);
  await page.screenshot({ path: path.join(SHOTS, `${tag}-2-presenter-via-switch.png`) });
  await page.locator("#search").click();
  await page.keyboard.type("16 vs 10");
  await wait(300);
  if (!(await page.locator("#matches button:not([disabled])").count())) problems.push(`${tag}: typing in the presenter search found no ready "16 vs 10" deal`);
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => window.__demo.state.presenter && window.__demo.state.mode === "play" && !document.querySelector("#panel.on"), null, { timeout: 5000 })
    .catch(() => problems.push(`${tag}: Enter in the presenter search did not deal (after turning presenter on from the settings popup)`));
  await wait(400);
  await page.locator("#gearBtn").click();
  await page.waitForSelector("#settings.on");
  await page.locator("#presSwitch").click();
  await page.waitForFunction(() => !window.__demo.state.presenter && window.__demo.state.mode === "attract");
  if (await isOpen()) problems.push(`${tag}: the settings popup stayed open after the switch turned presenter mode off`);
  if ((await page.locator("#presSwitch").getAttribute("aria-checked")) !== "false") problems.push(`${tag}: presenter switch did not turn off`);
  if (await page.locator("#panel.on").count()) problems.push(`${tag}: presenter panel still open after the switch turned it off`);
  // Shift+Alt+P still works, and the switch follows it
  await page.keyboard.press("Shift+Alt+KeyP");
  await page.waitForFunction(() => window.__demo.state.presenter);
  if ((await page.locator("#presSwitch").getAttribute("aria-checked")) !== "true") problems.push(`${tag}: switch does not follow Shift+Alt+P`);
  await page.keyboard.press("Shift+Alt+KeyP");
  await page.waitForFunction(() => !window.__demo.state.presenter && window.__demo.state.mode === "attract");

  // Shift+Alt+P with the popup open closes it too (it would sit over the panel)
  await page.locator("#gearBtn").click();
  await page.waitForSelector("#settings.on");
  await page.keyboard.press("Shift+Alt+KeyP");
  await page.waitForFunction(() => window.__demo.state.presenter);
  if (await isOpen()) problems.push(`${tag}: Shift+Alt+P left the settings popup open over the presenter panel`);
  await page.keyboard.press("Shift+Alt+KeyP");
  await page.waitForFunction(() => !window.__demo.state.presenter && window.__demo.state.mode === "attract");

  // a click outside closes it and does not start a game
  await page.locator("#gearBtn").click();
  await page.waitForSelector("#settings.on");
  const vp = page.viewportSize();
  await page.mouse.click(vp.width * 0.3, vp.height * 0.5);
  await wait(300);
  if (await isOpen()) problems.push(`${tag}: a click outside did not close the settings popup`);
  if ((await mode()) !== "attract") problems.push(`${tag}: the click that closed the settings popup started a game`);

  // reset: two taps; the board empties everywhere; the old results are archived, not deleted
  const archives = () => fs.readdirSync(OUT).filter((f) => /^visitor_results\.\d{8}-\d{6}(-\d+)?\.jsonl$/.test(f));
  const results = path.join(OUT, "visitor_results.jsonl");
  const had = fs.existsSync(results) ? fs.readFileSync(results, "utf8") : "";
  const archivedBefore = archives().length;
  const before = (await board(port)).visitors;
  if (!before) problems.push(`${tag}: nothing on the board to reset`);
  await page.locator("#gearBtn").click();
  await page.waitForSelector("#settings.on");
  await page.locator("#resetBtn").click();
  await wait(300);
  if ((await page.locator("#resetBtn").textContent()).trim() !== "Tap again to reset") problems.push(`${tag}: reset did not ask for a second tap`);
  if ((await board(port)).visitors !== before) problems.push(`${tag}: one tap reset the board`);
  await page.screenshot({ path: path.join(SHOTS, `${tag}-3-reset-armed.png`) });
  if (first) {
    await wait(4300);
    if ((await page.locator("#resetBtn").textContent()).trim() !== "Reset live board") problems.push(`${tag}: armed reset did not time out`);
    await page.locator("#resetBtn").click();
  }
  await page.locator("#resetBtn").click();
  await page.waitForFunction(() => /Board reset/.test(document.querySelector("#settingsMsg").textContent), null, { timeout: 5000 })
    .catch(() => problems.push(`${tag}: no message after the reset`));
  await wait(600);
  await page.screenshot({ path: path.join(SHOTS, `${tag}-4-reset-done.png`) });
  const afterBoard = await board(port);
  if (afterBoard.visitors !== 0) problems.push(`${tag}: board has ${afterBoard.visitors} visitors after the reset`);
  if ((await page.locator("#plaqueN").textContent()).trim() !== "Be the first to play") problems.push(`${tag}: header board did not empty after the reset`);
  if (!(await page.locator("#attractBoard.zero").count())) problems.push(`${tag}: attract board did not empty after the reset`);
  const made = archives().length - archivedBefore;
  if (made !== 1) problems.push(`${tag}: reset made ${made} archive files, expected 1`);
  else {
    const newest = archives().map((f) => [f, fs.statSync(path.join(OUT, f)).mtimeMs]).sort((a, b) => b[1] - a[1])[0][0];
    if (fs.readFileSync(path.join(OUT, newest), "utf8") !== had) problems.push(`${tag}: archive ${newest} does not hold the old results`);
    const msg = await page.locator("#settingsMsg").textContent();
    if (!msg.includes(newest)) problems.push(`${tag}: reset message "${msg}" does not name ${newest}`);
  }
  if (fs.existsSync(results) && fs.readFileSync(results, "utf8")) problems.push(`${tag}: results file not empty after the reset`);

  // a server error: the board is left as it is and the popup says so
  if (first) {
    const errMark = problems.length;
    await page.route("**/api/reset", (r) => r.fulfill({ status: 500, contentType: "application/json", body: '{"error":"boom"}' }));
    const archivedNow = archives().length;
    await page.locator("#resetBtn").click();
    await page.locator("#resetBtn").click();
    await page.waitForFunction(() => /Reset failed .* board not changed/.test(document.querySelector("#settingsMsg").textContent), null, { timeout: 5000 })
      .catch(async () => problems.push(`${tag}: a server error on reset said "${await page.locator("#settingsMsg").textContent()}"`));
    if (!(await page.locator("#settingsMsg.err").count())) problems.push(`${tag}: reset error not shown as an error`);
    if (!(await page.evaluate(() => window.__demo.state.online))) problems.push(`${tag}: a server error on reset marked the board offline`);
    if (archives().length !== archivedNow) problems.push(`${tag}: failed reset touched the server's files`);
    await page.screenshot({ path: path.join(SHOTS, `${tag}-5-reset-server-error.png`) });
    await page.unroute("**/api/reset");
    // the 500 logs one expected "Failed to load resource" console error
    const e500 = problems.slice(errMark).findIndex((x) => / console: Failed to load resource: the server responded with a status of 500/.test(x));
    if (e500 >= 0) problems.splice(errMark + e500, 1);
  }

  // network failure while online: not offline, so the board is not changed either
  if (first) {
    const mark = problems.length;
    await page.route("**/api/reset", (r) => r.abort());
    await page.locator("#resetBtn").click();
    await page.locator("#resetBtn").click();
    await page.waitForFunction(() => /board not changed/.test(document.querySelector("#settingsMsg").textContent), null, { timeout: 5000 })
      .catch(() => problems.push(`${tag}: a failed reset while online did not say "board not changed"`));
    await page.unroute("**/api/reset");
    const expected = problems.slice(mark).findIndex((x) => / console: Failed to load resource: net::ERR_FAILED/.test(x));
    if (expected >= 0) problems.splice(mark + expected, 1);
  }

  // no server (the board is offline, the fetch fails): only this screen's results are cleared
  if (first) {
    const mark = problems.length;
    await page.evaluate(() => { window.__demo.state.online = false; });
    await page.route("**/api/reset", (r) => r.abort());
    await page.locator("#resetBtn").click();
    await page.locator("#resetBtn").click();
    await page.waitForFunction(() => /this screen/.test(document.querySelector("#settingsMsg").textContent), null, { timeout: 5000 })
      .catch(() => problems.push(`${tag}: offline reset gave no "this screen" message`));
    if (archives().length - archivedBefore !== 1) problems.push(`${tag}: offline reset touched the server's files`);
    await page.unroute("**/api/reset");
    // the aborted request logs one expected "Failed to load resource" console error
    const expected = problems.slice(mark).findIndex((x) => / console: Failed to load resource: net::ERR_FAILED/.test(x));
    if (expected >= 0) problems.splice(mark + expected, 1);
  }
  await page.keyboard.press("Escape");
}

// The attract board is a tidy centred stack: a short title, the three columns, and at most one
// short foot line (none with 0 visitors). `lines` lists its exact text lines when given.
async function boardTidy(page, tag, what, title, lines, foot) {
  const b = await page.evaluate(() => {
    const box = document.querySelector("#attractBoard"), R = (e) => e.getBoundingClientRect();
    const mid = (e) => { const r = R(e); return (r.left + r.right) / 2; };
    const vis = (e) => e && e.offsetParent !== null && R(e).height > 0;
    const t = box.querySelector(".title"), f = box.querySelector(".foot"), first = box.querySelector(".first");
    const scale = R(document.querySelector("#canvas")).height / 1080;
    return {
      text: box.innerText.split("\n").map((x) => x.trim()).filter(Boolean),
      title: t.textContent.trim(), center: mid(box), scale, zero: box.classList.contains("zero"),
      titleMid: mid(t.firstChild && t.firstChild.nodeType === 3 ? (() => { const r = document.createRange(); r.selectNodeContents(t); return r; })() : t),
      foot: vis(f) ? { text: f.innerText.trim(), mid: (() => { const r = document.createRange(); r.selectNodeContents(f); return (r.getBoundingClientRect().left + r.getBoundingClientRect().right) / 2; })(), h: R(f).height / scale } : null,
      first: vis(first) ? (() => { const r = document.createRange(); r.selectNodeContents(first); return (r.getBoundingClientRect().left + r.getBoundingClientRect().right) / 2; })() : null,
    };
  });
  const off = (x) => Math.abs(x - b.center) / b.scale;
  if (b.title !== title) problems.push(`${tag}: ${what} title reads "${b.title}"`);
  if (off(b.titleMid) > 3) problems.push(`${tag}: ${what} title is not centred (${Math.round(off(b.titleMid))}px off)`);
  if (b.first != null && off(b.first) > 3) problems.push(`${tag}: ${what} "Be the first to play" is not centred`);
  if (lines && JSON.stringify(b.text) !== JSON.stringify(lines)) problems.push(`${tag}: ${what} reads ${JSON.stringify(b.text)}`);
  if (b.text.some((l) => l.includes(INTRO))) problems.push(`${tag}: ${what} repeats the intro copy`);
  if (b.zero && b.foot) problems.push(`${tag}: ${what} shows a foot with 0 visitors ("${b.foot.text}")`);
  if (foot && !b.zero) {
    if (!b.foot || !foot.test(b.foot.text)) problems.push(`${tag}: ${what} foot reads "${b.foot && b.foot.text}"`);
    else {
      if (off(b.foot.mid) > 3) problems.push(`${tag}: ${what} foot is not centred`);
      if (b.foot.h > 40) problems.push(`${tag}: ${what} foot runs to more than one line (${Math.round(b.foot.h)}px)`);
    }
  }
}

// The intro copy (corner note, bigboard foot) fits its box at this size: nothing clipped or
// running past its container, and the note stays on screen.
async function copyFits(page, tag, where) {
  const bad = await page.evaluate(() => {
    const out = [], R = (el) => el.getBoundingClientRect();
    const note = document.querySelector(".note");
    if (note && getComputedStyle(note).display !== "none") {
      const r = R(note);
      // a few px of italic descender spill is not clipping (overflow is visible)
      if (note.scrollWidth > note.clientWidth + 4 || note.scrollHeight > note.clientHeight + 4) out.push("corner note overflows");
      if (r.left < 0 || r.bottom > innerHeight || r.top < 0) out.push("corner note off screen");
      for (const sel of [".seat", "#chips", "#ctas .cta", ".plaque"]) for (const el of document.querySelectorAll(sel)) {
        if (getComputedStyle(el).display === "none" || !el.offsetParent) continue;
        const b = R(el);
        if (b.width && r.left < b.right && b.left < r.right && r.top < b.bottom && b.top < r.bottom && !el.closest(".attract")) {
          const cards = el.querySelectorAll ? [...el.querySelectorAll(".card, .name")] : [];
          if (cards.some((c) => { const q = R(c); return r.left < q.right && q.left < r.right && r.top < q.bottom && q.top < r.bottom; })) out.push(`corner note overlaps ${sel}`);
        }
      }
    }
    for (const foot of document.querySelectorAll(".bigboard .foot")) {
      if (!foot.offsetParent) continue;
      const bb = R(foot.closest(".bigboard"));
      for (const sp of foot.children) {
        const r = R(sp);
        if (sp.scrollWidth > sp.clientWidth + 1) out.push(`bigboard foot text clipped (${foot.closest(".bigboard").id})`);
        if (r.right > bb.right + 1 || r.bottom > bb.bottom + 1 || r.left < bb.left - 1) out.push(`bigboard foot text runs past its board (${foot.closest(".bigboard").id})`);
      }
    }
    return out;
  });
  bad.forEach((b) => problems.push(`${tag} ${where}: ${b}`));
}

async function board(port) { return (await fetch(`http://127.0.0.1:${port}/api/board`)).json(); }

// A finger on the gear: touchStart, hold for holdMs, touchEnd (CDP, so it is a real touch).
async function gearTouch(page, holdMs) {
  const cdp = await page.context().newCDPSession(page);
  const b = await page.locator("#gearBtn").boundingBox();
  await cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x: b.x + b.width / 2, y: b.y + b.height / 2 }] });
  await wait(holdMs);
  await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
  await cdp.detach();
}

// Kiosk gear: a tap by a visitor's finger opens nothing; the operator holds it for 1.5s.
// Presenter mode turned on from the gear's switch is not left on: it idles back to attract.
async function gearKioskCheck(browser, port, w, h, tag) {
  let where = `${tag} gear by touch`;
  let page = await browser.newPage({ viewport: { width: w, height: h }, hasTouch: true });
  page.on("pageerror", (e) => problems.push(`${where} pageerror: ${e.message}`));
  await page.goto(`http://127.0.0.1:${port}/index.html`);
  await page.waitForSelector("#attract:not(.hide)");
  await wait(800);
  await gearTouch(page, 100);
  await wait(400);
  if (await page.locator("#settings.on").count()) problems.push(`${where}: a tap on the gear opened the settings`);
  if ((await page.evaluate(() => window.__demo.state.mode)) !== "attract") problems.push(`${where}: a tap on the gear left attract`);
  await gearTouch(page, 1700);
  await wait(400);
  if (!(await page.locator("#settings.on").isVisible())) problems.push(`${where}: holding the gear for 1.7s did not open the settings`);
  await page.close();

  where = `${tag} gear presenter idle`;
  page = await browser.newPage({ viewport: { width: w, height: h } });
  page.on("pageerror", (e) => problems.push(`${where} pageerror: ${e.message}`));
  await page.clock.install();
  await page.goto(`http://127.0.0.1:${port}/index.html`);
  await page.waitForSelector("#attract:not(.hide)");
  await page.locator("#gearBtn").click();
  await page.waitForSelector("#settings.on");
  await page.locator("#presSwitch").click();
  await page.waitForFunction(() => window.__demo.state.presenter && document.querySelector("#panel.on"), null, { timeout: 5000 })
    .catch(() => problems.push(`${where}: the switch did not start presenter mode`));
  await page.clock.runFor(121000);
  await wait(300);
  const st = await page.evaluate(() => ({ mode: window.__demo.state.mode, presenter: window.__demo.state.presenter }));
  if (st.mode !== "attract" || st.presenter) problems.push(`${where}: 121s left alone went to ${JSON.stringify(st)}`);
  await page.close();

  // presenter mode from #presenter stays on
  where = `${tag} hash presenter stays`;
  page = await browser.newPage({ viewport: { width: w, height: h } });
  page.on("pageerror", (e) => problems.push(`${where} pageerror: ${e.message}`));
  await page.clock.install();
  await page.goto(`http://127.0.0.1:${port}/index.html#presenter`);
  await page.waitForFunction(() => window.__demo.state.presenter, null, { timeout: 5000 })
    .catch(() => problems.push(`${where}: #presenter did not start presenter mode`));
  await page.clock.runFor(150000);
  await wait(300);
  if (!(await page.evaluate(() => window.__demo.state.presenter))) problems.push(`${where}: #presenter mode idled out`);
  await page.close();
}

// With no deal ready (or no demo_data.json), visitors see a friendly "not ready" screen with a
// way home; the command that fixes it goes to the console only.
async function notReadyCheck(browser, port, w, h, tag) {
  const data = await (await fetch(`http://127.0.0.1:${port}/demo_data.json`)).json();
  data.scenarios.forEach((s) => { s.ready = false; });
  for (const [why, reply] of [["no deal ready", { status: 200, contentType: "application/json", body: JSON.stringify(data) }], ["no data file", { status: 404, body: "" }]]) {
    const where = `${tag} not ready (${why})`;
    const page = await browser.newPage({ viewport: { width: w, height: h } });
    page.on("pageerror", (e) => problems.push(`${where} pageerror: ${e.message}`));
    const logs = [];
    page.on("console", (m) => logs.push(m.text()));
    await page.route("**/demo_data.json*", (r) => r.fulfill(reply));
    await page.goto(`http://127.0.0.1:${port}/index.html`);
    await page.waitForSelector("#empty:not(.hide)", { timeout: 5000 }).catch(() => problems.push(`${where}: no "not ready" screen`));
    await page.screenshot({ path: path.join(OUT, `${tag}-0-not-ready-${why.replace(/ /g, "-")}.png`) });
    const text = await page.locator("#empty").innerText();
    if (/export_demo_data|demo_server|\.py|localhost/.test(text)) problems.push(`${where}: the screen shows a command: "${text.replace(/\s+/g, " ")}"`);
    if (!/warming up/i.test(text)) problems.push(`${where}: the screen reads "${text.replace(/\s+/g, " ")}"`);
    if (!logs.some((l) => /export_demo_data\.py/.test(l))) problems.push(`${where}: the export command is not in the console`);
    const home = page.locator("#empty a.homelink");
    if (!(await home.count())) problems.push(`${where}: no link back to the games`);
    else {
      await home.click();
      await page.waitForURL(`http://127.0.0.1:${port}/`, { timeout: 3000 }).catch(() => problems.push(`${where}: the link went to ${page.url()}`));
    }
    await page.close();
  }
}

async function run() {
  const { proc, port } = await startServer();
  const browser = await playwright.chromium.launch({ channel: "chrome", headless: true });
  try {
    for (const [w, h] of SIZES) {
      const tag = `${w}x${h}`;
      if (tag === `${SIZES[0][0]}x${SIZES[0][1]}`) {
        if (ONLY !== "empty") await gearKioskCheck(browser, port, w, h, tag);
        if (ONLY !== "gear") await notReadyCheck(browser, port, w, h, tag);
      }
      if (ONLY) continue;
      const page = await browser.newPage({ viewport: { width: w, height: h } });
      page.on("pageerror", (e) => problems.push(`${tag} pageerror: ${e.message}`));
      page.on("console", (m) => { if (m.type() === "error") problems.push(`${tag} console: ${m.text()}`); });
      page.on("response", (r) => { if (r.status() === 404) problems.push(`${tag} console: 404 ${r.url()}`); });
      const before = (await board(port)).visitors;

      // attract with nobody on the board yet: "Be the first to play"
      const blank = await browser.newPage({ viewport: { width: w, height: h } });
      blank.on("pageerror", (e) => problems.push(`${tag} (empty board) pageerror: ${e.message}`));
      await blank.route("**/api/board", (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ visitors: 0, visitor: null, baseline: null, full: null }) }));
      await blank.goto(`http://127.0.0.1:${port}/index.html`);
      await blank.waitForSelector("#attract:not(.hide)");
      await wait(2500);
      await blank.screenshot({ path: path.join(OUT, `${tag}-0-attract-empty.png`) });
      if (!(await blank.locator("#attractBoard.zero .first").isVisible())) problems.push(`${tag}: empty board does not say "Be the first to play"`);
      await boardTidy(blank, tag, "empty attract board", "Who plays it best?", ["Who plays it best?", "Be the first to play"]);
      await blank.close();

      await page.goto(`http://127.0.0.1:${port}/index.html`);
      await page.waitForSelector("#attract:not(.hide)");
      await wait(3500);
      await page.screenshot({ path: path.join(OUT, `${tag}-1-attract.png`) });
      await copyFits(page, tag, "attract");
      const FIX = path.join(OUT, "fixes");
      fs.mkdirSync(FIX, { recursive: true });
      await page.screenshot({ path: path.join(FIX, `${tag}-attract.png`) });
      const note = (await page.locator(".note").textContent()).trim();
      if (note !== INTRO) problems.push(`${tag}: corner note reads "${note}"`);
      await boardTidy(page, tag, "attract board", "Who plays it best?", null, /^% of first moves that match the best move · \d+ visitors?$/);
      if ((await page.title()) !== "Beat the AI") problems.push(`${tag}: page title is "${await page.title()}"`);
      const icon = await page.evaluate(async () => {
        const l = document.querySelector('link[rel="icon"]'), r = await fetch(l.href);
        return { type: l.type, status: r.status, ctype: r.headers.get("content-type") || "" };
      });
      if (icon.type !== "image/svg+xml" || icon.status !== 200 || !icon.ctype.startsWith("image/svg+xml")) problems.push(`${tag}: favicon not served as SVG (${JSON.stringify(icon)})`);

      // a visitor game
      // Each hand: play it, then the reveal runs on its own and "Next hand" waits for a tap
      // (no countdown, no hint). Hand 2 is tapped once mid-reveal (fast-forward); hands 1 and 3
      // run untouched. Hand 1's hold is left alone for 8 s to check nothing moves on.
      await page.mouse.click(w / 2, h / 2);
      const times = [], decisions = [];
      for (let k = 0; k < 3; k++) {
        const shots = k === 0
          ? { chips: "2-play", flip: "3a-reveal-flip", best: "3b-reveal-best", marks: "3c-reveal-marks", playout: "3d-reveal-playout", dealer: "3e-reveal-dealer" }
          : {};
        // time from the hand starting to the chips lighting up (no decision on a dealt blackjack)
        const d0 = Date.now();
        await page.waitForFunction(() => document.querySelector("#yourMove.on") || window.__demo.state.revealing, null, { timeout: 15000 });
        if (await page.locator("#yourMove.on").count()) decisions.push(Date.now() - d0);
        const ms = await playAndReveal(page, tag, { label: `hand ${k + 1}`, shots, ffAt: k === 1 ? "best" : null });
        const held = Date.now();
        times.push(ms);
        const badges = await page.locator(".seat.you .badge.on").count();
        if (!badges) problems.push(`${tag}: hand ${k + 1} reveal ended without an outcome on the You seat`);
        if (await page.locator("#ctas .cta.timed, #ctas .ring").count()) problems.push(`${tag}: hand ${k + 1} Next button has a countdown`);
        if (await page.locator("#tapnote:not(.hide)").count()) problems.push(`${tag}: hand ${k + 1} shows a tap hint`);
        if (k === 0) { await wait(1500); await page.screenshot({ path: path.join(OUT, `${tag}-4-hold.png`) }); }
        const issues = await layoutProblems(page);
        if (issues.length) problems.push(`${tag}: hand ${k + 1} layout: ${issues.join("; ")}`);
        // nothing moves on by itself: the hold waits for Next
        if (k === 0) {
          await wait(8000 - (Date.now() - held));
          if ((await phase(page)) !== "hold") problems.push(`${tag}: hand 1 moved on without a tap on Next`);
        }
        // Next ignores taps for 600 ms after a fast-forward (the second tap of a double tap)
        if (k === 1) await wait(700);
        await page.locator("#ctas .cta.next").click();
        if (k < 2) await page.waitForFunction(() => window.__demo.state.phase === "deal", null, { timeout: 4000 });
        else await page.waitForFunction(() => !!document.querySelector("#tally.on"), null, { timeout: 4000 });
      }
      console.log(`${tag}: reveal took ${times.map((t) => (t / 1000).toFixed(1) + " s").join(", ")} (hand 2 fast-forwarded); ` +
        `deal to decision ${decisions.map((t) => (t / 1000).toFixed(1) + " s").join(", ")}`);
      // hand 1 includes the tap on attract; later hands start at the end of the hold
      if (decisions.slice(1).some((t) => t > 3200)) problems.push(`${tag}: deal to decision too slow: ${decisions.join(", ")} ms`);
      if (times[0] > 9000 || times[2] > 9000) problems.push(`${tag}: reveal too slow: ${times.join(", ")} ms`);
      if (times[1] >= Math.min(times[0], times[2])) problems.push(`${tag}: fast-forward did not shorten the reveal (${times.join(", ")} ms)`);
      await page.waitForSelector("#ctas .cta.next", { timeout: 8000 });
      await page.screenshot({ path: path.join(OUT, `${tag}-6-tally.png`) });
      // the tally waits for its button
      if (await page.locator("#ctas .cta.timed, #ctas .ring").count()) problems.push(`${tag}: tally button has a countdown`);
      await wait(7000);
      if (await page.locator("#results.on").count()) problems.push(`${tag}: tally moved on without a tap`);
      await page.locator("#ctas .cta.next").click();
      await page.waitForSelector("#results.on", { timeout: 4000 }).catch(() => problems.push(`${tag}: tally button did not open the results`));
      await wait(1500);
      if (await page.locator("#resBody tr.row.open").count()) problems.push(`${tag}: a results row opened on its own (all should start collapsed)`);
      await page.screenshot({ path: path.join(OUT, `${tag}-7-results.png`) });
      const gearOnSheet = await page.evaluate(() => {
        const a = document.querySelector("#gearBtn").getBoundingClientRect(), b = document.querySelector("#results").getBoundingClientRect();
        return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
      });
      if (gearOnSheet) problems.push(`${tag}: the settings gear overlaps the results sheet`);
      if (!(await page.locator(".res-hint").isVisible())) problems.push(`${tag}: "Tap a hand" hint not shown under the results table`);
      await page.locator("#resBody tr.row").first().click();
      await wait(700);
      if (!(await page.locator("#resBody tr.row").first().evaluate((r) => r.classList.contains("open")))) problems.push(`${tag}: first results row did not open on a tap`);
      if (await page.locator(".res-hint").isVisible()) problems.push(`${tag}: "Tap a hand" hint still shown after a hand was opened`);
      // a long reply shows its first sentence; "more" shows the whole reply
      const more = page.locator("#resBody tr.detail.open .why .more").first();
      if (await more.count()) {
        await more.click();
        if (!(await page.locator("#resBody tr.detail.open .why.full").count())) problems.push(`${tag}: "more" did not open the full reply`);
        if (!(await page.locator("#resBody tr.row").first().evaluate((r) => r.classList.contains("open")))) problems.push(`${tag}: "more" closed the row`);
        await more.click();
      }
      await page.screenshot({ path: path.join(OUT, `${tag}-7a-results-open.png`) });
      await page.screenshot({ path: path.join(OUT, "fixes", `${tag}-results-open.png`) });
      await copyFits(page, tag, "results");
      if (await page.locator(".oddsline").count()) problems.push(`${tag}: the old separate odds line is still there`);
      const odds = await page.evaluate(() => [...document.querySelectorAll("#resBody tr.detail")].map((d) => {
        const boxes = d.querySelectorAll(".why");
        return { base: !!boxes[0].querySelector(".odds"), full: boxes[1].querySelector(".odds") ? boxes[1].querySelector(".odds").textContent : null };
      }));
      odds.forEach((o, i) => {
        if (o.base) problems.push(`${tag}: row ${i + 1} shows odds in the Plain AI box`);
        if (o.full != null && !/^Odds it was shown: [1-9]\d*% chance to bust if it hits$/.test(o.full)) problems.push(`${tag}: row ${i + 1} odds line reads "${o.full}"`);
      });
      // with the first hand open, every hand's row label is still on the sheet (none scrolled
      // or pushed below the bottom edge)
      const hidden = await page.evaluate(() => {
        const t = document.querySelector(".res-table").getBoundingClientRect(), sh = document.querySelector("#results").getBoundingClientRect();
        const box = { top: Math.max(t.top, sh.top), bottom: Math.min(t.bottom, sh.bottom), left: Math.max(t.left, sh.left), right: Math.min(t.right, sh.right) };
        return [...document.querySelectorAll("#resBody .rowlabel")].map((l, i) => [i + 1, l.getBoundingClientRect()])
          .filter(([, r]) => r.top < box.top - 1 || r.bottom > box.bottom + 1 || r.left < box.left - 1 || r.right > box.right + 1).map(([i]) => i);
      });
      if (hidden.length) problems.push(`${tag}: results row label(s) ${hidden.join(", ")} are off the sheet with row 1 open`);
      const rows = await page.locator("#resBody tr.row").count();
      if (rows !== 3) problems.push(`${tag}: results table has ${rows} rows, expected 3`);
      const after = await board(port);
      if (after.visitors !== before + 1) problems.push(`${tag}: board went ${before} -> ${after.visitors} visitors, expected +1`);
      const plaque = await page.locator("#plaqueN").textContent();
      if (!plaque.includes(String(after.visitors))) problems.push(`${tag}: plaque says "${plaque}", board has ${after.visitors}`);

      // results left alone: no ring on Play again; after the idle timeout (30 s) it goes to attract
      if (tag === `${SIZES[0][0]}x${SIZES[0][1]}`) {
        await page.mouse.click(w * 0.3, h * 0.08);
        const idleAt = Date.now();
        await wait(16000);
        if (await page.locator("#againBtn.timed, #againBtn .ring").count()) problems.push(`${tag}: Play again shows a countdown ring`);
        await page.screenshot({ path: path.join(OUT, `${tag}-7b-results-idle.png`) });
        await page.waitForSelector("#attract:not(.hide)", { timeout: 24000 }).catch(() => problems.push(`${tag}: idle results never went back to attract`));
        if (Date.now() - idleAt < 28000) problems.push(`${tag}: idle results left after only ${Date.now() - idleAt} ms`);
        await wait(2000);
        await page.screenshot({ path: path.join(OUT, `${tag}-7c-attract-with-data.png`) });
        await boardTidy(page, tag, "attract board with data", "Who plays it best?", null, /^% of first moves that match the best move · \d+ visitors?$/);
        if (await page.locator("#attractBoard.zero").count()) problems.push(`${tag}: attract board still empty after a game`);
      }

      // presenter mode
      await page.keyboard.press("Shift+Alt+KeyP");
      await page.waitForSelector("#panel.on");
      await page.fill("#search", "16 vs 10");
      await wait(300);
      await page.screenshot({ path: path.join(OUT, `${tag}-8-presenter.png`) });
      const matches = await page.locator("#matches button:not([disabled])").count();
      if (matches) await page.keyboard.press("Enter");
      else await page.locator("#randomBtn").click();
      await drive(page, () => page.locator("#ctas .cta", { hasText: "See results" }).count().then(Boolean), { label: "presenter hand 1", tag, chip: "hit", ctas: false });
      await page.locator("#ctas .cta", { hasText: "Random" }).click();
      await page.waitForFunction(() => !document.querySelector("#ctas .cta"));
      await drive(page, () => page.locator("#ctas .cta", { hasText: "See results" }).count().then(Boolean), { label: "presenter hand 2", tag, ctas: false });
      await page.screenshot({ path: path.join(OUT, `${tag}-9-presenter-hand.png`) });
      await page.locator("#ctas .cta", { hasText: "See results" }).click();
      await drive(page, () => page.locator("#results.on").count().then(Boolean), { label: "presenter reveal", tag });
      await wait(1200);
      await page.screenshot({ path: path.join(OUT, `${tag}-10-presenter-results.png`) });
      const prow = await page.locator("#resBody tr.row").count();
      if (prow !== 2) problems.push(`${tag}: presenter results have ${prow} rows, expected 2`);
      // 16 vs 10 can bust: its Coached AI box shows the odds it was shown, muted, and only there
      if (matches) {
        await page.locator("#resBody tr.row").first().click();
        await wait(700);
        const oddsTxt = await page.locator("#resBody tr.detail.open .why").nth(1).locator(".odds").textContent().catch(() => null);
        if (!oddsTxt || !/^Odds it was shown: [1-9]\d*% chance to bust if it hits$/.test(oddsTxt)) problems.push(`${tag}: 16 vs 10 shows no bust odds in the Coached AI box ("${oddsTxt}")`);
        if (await page.locator("#resBody tr.detail.open .why").first().locator(".odds").count()) problems.push(`${tag}: odds shown in the Plain AI box`);
        await page.screenshot({ path: path.join(OUT, "fixes", `${tag}-results-odds.png`) });
        await page.locator("#resBody tr.row").first().click();
      }
      if ((await board(port)).visitors !== after.visitors) problems.push(`${tag}: a presenter hand was posted to the board`);

      // forced deals from the presenter chart: long hands and splits on every seat
      const forced = [
        ["soft14_vs_10", ["hit"], "visitor hits to 9 cards"],
        ["pair2_vs_6", ["split", "hit"], "visitor splits, hits both hands"],
        ["pair2_vs_8", ["split", "hit"], "both agents split"],
        ["hard6_vs_3", ["stand"], "dealer draws to 5 cards"],
        ["pair10_vs_6", ["stand"], "pair of 10s; Baseline doubles (sideways card)"],
        ["soft18_vs_9", ["stand"], "soft total"],
        ["hard11_vs_6", ["double"], "visitor doubles (sideways card)"],
        ["hard17_vs_2", ["stand"], "Baseline reply had no move"],
      ];
      await page.locator("#againBtn").click();
      for (const [id, chips, what] of forced) {
        await page.waitForSelector("#panel.on");
        await wait(400);
        await page.locator(`#chart button.cell[data-id="${id}"]`).click();
        await playAndReveal(page, tag, { label: `forced ${id}`, chip: chips, shots: { playout: `11-forced-${id}-playout` } });
        await wait(700);
        await page.screenshot({ path: path.join(OUT, `${tag}-11-forced-${id}.png`) });
        const issues = await layoutProblems(page);
        if (issues.length) problems.push(`${tag}: forced ${id} (${what}): ${issues.join("; ")}`);
        if (id === "hard17_vs_2" && !(await page.locator(".seat.baseline .mini-chip.inv").count())) problems.push(`${tag}: hard17_vs_2 shows no "No move" chip for Baseline`);
        if ((id === "pair10_vs_6" || id === "hard11_vs_6") && !(await page.locator(".card.sideways").count())) problems.push(`${tag}: forced ${id} has no sideways doubled card`);
        await page.locator("#ctas .cta", { hasText: "Next deal" }).click();
        if (await page.locator("#ctas .cta").count()) problems.push(`${tag}: presenter buttons stayed up after Next deal`);
      }
      // the presenter panel must leave the live board in the header visible
      await page.waitForSelector("#panel.on");
      await wait(700);
      const covered = await page.evaluate(() => {
        const a = document.querySelector(".plaque").getBoundingClientRect(), b = document.querySelector("#panel").getBoundingClientRect();
        return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
      });
      if (covered) problems.push(`${tag}: the presenter panel covers the live board`);
      // the presenter header (brand, badge, live board, hand count) fits on one line
      const header = await page.evaluate(() => {
        const R = (s) => document.querySelector(s).getBoundingClientRect(), out = [];
        const [b, p, q, h] = [R(".brand"), R(".plaque"), R(".pips"), R("header")];
        if (b.right > p.left || p.right > q.left) out.push("items overlap");
        if (p.top < h.top || p.bottom > h.bottom) out.push("live board taller than the header");
        return out;
      });
      if (header.length) problems.push(`${tag}: presenter header: ${header.join("; ")}`);
      await page.screenshot({ path: path.join(OUT, `${tag}-12-presenter-panel.png`) });

      // #presenter hash on a fresh load opens the panel straight away
      await page.goto("about:blank");
      await page.goto(`http://127.0.0.1:${port}/index.html#presenter`);
      await page.waitForSelector("#panel.on");
      const pending = await page.locator("#chart button.cell[disabled]").count();
      const cells = await page.locator("#chart button.cell").count();
      if (cells !== 330) problems.push(`${tag}: presenter chart has ${cells} cells, expected 330`);
      console.log(`${tag}: ok (${cells - pending} deals ready, ${pending} pending)`);

      await settingsCheck(page, port, tag, tag === `${SIZES[0][0]}x${SIZES[0][1]}`);
      await page.close();
    }
  } finally {
    await browser.close();
    proc.kill();
  }
  console.log(`screenshots: ${OUT}`);
  if (problems.length) { console.error(problems.join("\n")); process.exit(1); }
  console.log("demo e2e: all good");
}

run().catch((e) => { console.error(e); if (problems.length) console.error(problems.join("\n")); process.exit(1); });
