// End-to-end check of the home screen (demo/home.html at "/") and the game switcher on the
// blackjack (demo/index.html) and poker (demo/poker.html) pages, in a real browser (Playwright + local Chrome).
//
//   NODE_PATH=<dir holding playwright> node tests/js/home_e2e.js [--out DIR] [--python PY] [--sizes 1280x720,1920x1080]
//
// Starts scripts/demo_server.py on a free port with throwaway results files (the real
// demo/*visitor_results.jsonl are never touched) and posts one blackjack game and one poker
// quiz so both live boards have numbers. At each window size:
//   home: two halves (Blackjack, Poker), each with its live-board line; a tap anywhere on a
//   half opens that game.
// blackjack and poker: the game switcher (house | Blackjack | Poker) sits top-left on attract and
//   mid-hand / mid-quiz with the current game filled, never overlapping the live board or the
//   hand/spot dots (also in blackjack presenter mode); house goes home, the other segment opens
//   the other game; leaving mid-hand / mid-quiz posts nothing; left idle, a game goes back to its
//   own attract screen, not home.
// not ready: with the poker API down (503) or the blackjack data missing, the game's "not ready"
//   screen still leaves the switcher tappable, so the house goes back home.
// Fails on any page error or console error. Screenshots go to --out.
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
const OUT = opt("--out", fs.mkdtempSync(path.join(os.tmpdir(), "home-e2e-")));
// a git worktree (.claude/worktrees/<name>) has no .venv of its own: fall back to the main checkout's
const PY = opt("--python", [path.join(ROOT, ".venv", "bin", "python"), path.join(ROOT, "..", "..", "..", ".venv", "bin", "python")]
  .find((p) => fs.existsSync(p)) || "python3");
const SIZES = opt("--sizes", "1280x720,1920x1080").split(",").map((s) => s.split("x").map(Number));
fs.mkdirSync(OUT, { recursive: true });

const problems = [];
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const check = (ok, msg) => { if (!ok) problems.push(msg); };

function freePort() {
  return new Promise((resolve) => { const s = net.createServer(); s.listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => resolve(p)); }); });
}

async function startServer() {
  const port = await freePort();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "home-e2e-data-"));
  const files = { bj: path.join(dir, "visitor_results.jsonl"), pk: path.join(dir, "poker_visitor_results.jsonl") };
  const proc = spawn(PY, [path.join(ROOT, "scripts", "demo_server.py"), "--port", String(port),
    "--results", files.bj, "--poker-results", files.pk], { stdio: ["ignore", "pipe", "pipe"] });
  proc.stderr.on("data", () => {});
  for (let k = 0; k < 50; k++) {
    try { const r = await fetch(`http://127.0.0.1:${port}/api/board`); if (r.ok) return { proc, port, files }; } catch (e) { /* not up yet */ }
    await wait(100);
  }
  proc.kill(); throw new Error("demo server did not start");
}

const post = (port, url, body) => fetch(`http://127.0.0.1:${port}${url}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
  .then((r) => { if (!r.ok) throw new Error(`${url} ${r.status}`); return r.json(); });

// One blackjack game and one poker quiz, so both boards show numbers.
async function seedBoards(port) {
  const data = JSON.parse(fs.readFileSync(path.join(ROOT, "demo", "demo_data.json"), "utf8"));
  const ready = data.scenarios.filter((s) => s.ready).slice(0, 3);
  await post(port, "/api/results", { deals: ready.map((s) => ({ id: s.id, action: "stand" })) });
  const deal = await (await fetch(`http://127.0.0.1:${port}/api/poker/deal`)).json();
  await post(port, "/api/poker/results", { answers: deal.spots.map((s) => ({ spot_id: s.id, button: "call" })) });
}

const boardOf = async (port, game) => (await fetch(`http://127.0.0.1:${port}/api/${game === "pk" ? "poker/" : ""}board`)).json();
const pct = (t) => (t && t.accuracy != null ? Math.round(t.accuracy * 100) + "%" : "—");
function boardLine(game, b) {
  const [plain, coached] = game === "pk" ? [b.plain, b.coached] : [b.baseline, b.full];
  return `Live board: Visitors ${pct(b.visitor)} · Plain AI ${pct(plain)} · Coached AI ${pct(coached)}`;
}
const flat = (t) => t.replace(/\s+/g, " ").trim();

async function openHome(page, port) {
  await page.goto(`http://127.0.0.1:${port}/`);
  await page.waitForFunction(() => [...document.querySelectorAll(".home-line")].every((e) => e.dataset.ready === "1"), null, { timeout: 5000 });
}

async function homeScreen(page, port, tag, w, h) {
  await openHome(page, port);
  await wait(600);
  await page.screenshot({ path: path.join(OUT, `${tag}-home.png`) });
  check((await page.title()) === "Beat the AI", `${tag}: home title is "${await page.title()}"`);
  for (const [game, title, suit] of [["bj", "Blackjack", "♠"], ["pk", "Poker", "♥"]]) {
    const half = page.locator(`.home-half[data-game="${game}"]`);
    check(await half.isVisible(), `${tag}: home has no ${title} half`);
    if (!(await half.count())) continue;
    const t = flat(await half.textContent());
    check(t.includes(title) && t.includes(suit) && /tap to play/i.test(t), `${tag}: ${title} half reads "${t}"`);
    const line = flat(await half.locator(".home-line").textContent());
    const want = boardLine(game, await boardOf(port, game));
    check(line === want, `${tag}: ${title} board line reads "${line}", expected "${want}"`);
  }
  // halves split the screen: blackjack left, poker right
  const box = async (sel) => ((await page.locator(sel).count()) ? page.locator(sel).boundingBox() : null);
  const [l, r] = [await box('.home-half[data-game="bj"]'), await box('.home-half[data-game="pk"]')];
  if (l && r) check(Math.abs(l.width - w / 2) < 4 && Math.abs(r.x - w / 2) < 4 && l.height > h * 0.95, `${tag}: halves are ${JSON.stringify([l, r])}`);
  // a tap anywhere on a half opens that game
  for (const [game, x, y, page_] of [["bj", w * 0.08, h * 0.93, "/index.html"], ["pk", w * 0.92, h * 0.12, "/poker.html"]]) {
    await openHome(page, port);
    await page.mouse.click(x, y);
    await page.waitForURL(`**${page_}`, { timeout: 5000 }).catch(() => problems.push(`${tag}: a tap on the ${game} half went to ${page.url()}`));
  }
}

const sizeOf = (f) => (fs.existsSync(f) ? fs.statSync(f).size : 0);
const GAMES = {
  bj: { url: "/index.html", api: "/api/results", hook: "__demo", title: "Blackjack",
    playing: () => window.__demo.state.mode === "play" && !!document.querySelector("#chips button:not(:disabled)") },
  pk: { url: "/poker.html", api: "/api/poker/results", hook: "__poker", title: "Poker",
    playing: () => window.__poker.state.mode === "play" && !!document.querySelector("#chips .chip:not(:disabled)") },
};

async function openGame(page, port, game, hash = "") {
  await page.goto(`http://127.0.0.1:${port}${GAMES[game].url}${hash}`);
  if (!hash) await page.waitForSelector("#attract:not(.hide)", { timeout: 5000 });
  await wait(400);
}

// The switcher: three segments, the current game filled; ~72px tall on the 1920 canvas; clear of
// the live board and the dots.
async function switcherLayout(page, game, where, w, h) {
  const nav = page.locator("header .gameswitch");
  if (!(await nav.count()) || !(await nav.isVisible())) { problems.push(`${where}: no game switcher`); return false; }
  const segs = await nav.locator("a").evaluateAll((as) => as.map((a) => ({ game: a.dataset.game || "home", on: a.classList.contains("on"), href: a.getAttribute("href"), text: a.textContent.trim() })));
  check(segs.map((s) => s.game).join(",") === "home,bj,pk", `${where}: switcher segments are ${JSON.stringify(segs)}`);
  check(segs.filter((s) => s.on).map((s) => s.game).join(",") === game, `${where}: switcher highlights ${JSON.stringify(segs.filter((s) => s.on))}`);
  const scale = Math.min(w / 1920, h / 1080);
  const sw = await nav.boundingBox();
  check(Math.abs(sw.height / scale - 72) <= 4, `${where}: switcher is ${Math.round(sw.height / scale)}px tall on the canvas, expected about 72`);
  for (const sel of [".plaque", ".pips"]) {
    const loc = page.locator(`header ${sel}`);
    if (!(await loc.count()) || !(await loc.first().isVisible())) continue;
    const b = await loc.first().boundingBox();
    const hit = sw.x < b.x + b.width && b.x < sw.x + sw.width && sw.y < b.y + b.height && b.y < sw.y + sw.height;
    check(!hit, `${where}: switcher ${JSON.stringify(sw)} overlaps ${sel} ${JSON.stringify(b)}`);
  }
  check(sw.x >= 0 && sw.y >= 0 && sw.x + sw.width <= w, `${where}: switcher off screen ${JSON.stringify(sw)}`);
  return true;
}

async function gameScreens(page, port, files, tag, w, h) {
  const other = { bj: "pk", pk: "bj" };
  for (const game of ["bj", "pk"]) {
    const g = GAMES[game], name = `${tag} ${g.title}`;
    // attract
    await openGame(page, port, game);
    await page.screenshot({ path: path.join(OUT, `${tag}-${game}-attract.png`) });
    if (!(await switcherLayout(page, game, `${name} attract`, w, h))) continue;
    // house -> home, from attract (and it must not start a game on the way)
    await page.locator("header .gameswitch a:not([data-game])").click();
    await page.waitForURL(`http://127.0.0.1:${port}/`, { timeout: 5000 }).catch(() => problems.push(`${name}: the house segment went to ${page.url()}`));
    // the other game, straight from attract
    await openGame(page, port, game);
    await page.locator(`header .gameswitch a[data-game="${other[game]}"]`).click();
    await page.waitForURL(`**${GAMES[other[game]].url}`, { timeout: 5000 }).catch(() => problems.push(`${name}: the ${GAMES[other[game]].title} segment went to ${page.url()}`));
    // the current game's own segment keeps the visitor here
    await openGame(page, port, game);
    // mid-hand / mid-quiz: still there, still clear; leaving posts nothing
    const before = [sizeOf(files.bj), sizeOf(files.pk)];
    const posts = [];
    const onReq = (r) => { if (r.method() === "POST" && /\/api\/(poker\/)?results$/.test(r.url())) posts.push(r.url()); };
    page.on("request", onReq);
    await page.mouse.click(w / 2, h / 2);
    await page.waitForFunction(g.playing, null, { timeout: 15000 }).catch(() => problems.push(`${name}: the game did not start`));
    await wait(700);
    await page.screenshot({ path: path.join(OUT, `${tag}-${game}-playing.png`) });
    await switcherLayout(page, game, `${name} mid-game`, w, h);
    const chip = page.locator(game === "bj" ? "#chips button:not(:disabled)" : "#chips .chip:not(:disabled)").first();
    await chip.click();     // one decision made, the rest abandoned
    await wait(300);
    await page.locator(`header .gameswitch a[data-game="${other[game]}"]`).click();
    await page.waitForURL(`**${GAMES[other[game]].url}`, { timeout: 5000 }).catch(() => problems.push(`${name}: switching mid-game went to ${page.url()}`));
    await wait(500);
    page.off("request", onReq);
    check(!posts.length, `${name}: leaving mid-game posted ${posts.join(", ")}`);
    check(sizeOf(files.bj) === before[0] && sizeOf(files.pk) === before[1], `${name}: leaving mid-game changed a results file`);
    // left idle mid-game, the game goes back to its own attract screen, not home
    await openGame(page, port, game);
    await page.mouse.click(w / 2, h / 2);
    await page.waitForFunction(g.playing, null, { timeout: 15000 }).catch(() => {});
    await page.evaluate((k) => { window[k].state.lastInput = 0; }, g.hook);
    await page.waitForFunction((k) => window[k].state.mode === "attract", g.hook, { timeout: 4000 }).catch(() => problems.push(`${name}: an idle game did not go back to attract`));
    await wait(1500);
    check(new URL(page.url()).pathname === g.url, `${name}: idle went to ${page.url()}`);
    await switcherLayout(page, game, `${name} attract after idle`, w, h);
  }
  // blackjack presenter mode: the presenter tag still fits beside the switcher
  await openGame(page, port, "bj", "#presenter");
  await page.waitForFunction(() => window.__demo.state.presenter, null, { timeout: 5000 }).catch(() => problems.push(`${tag}: presenter mode did not start`));
  await wait(600);
  await page.screenshot({ path: path.join(OUT, `${tag}-bj-presenter.png`) });
  await switcherLayout(page, "bj", `${tag} Blackjack presenter`, w, h);
  // poker presenter mode: the same, with "Presenter · Pick 1 of 15" in the header
  await openGame(page, port, "pk", "#presenter");
  await page.waitForFunction(() => window.__poker.state.presenter && window.__poker.state.mode === "play", null, { timeout: 5000 })
    .catch(() => problems.push(`${tag}: poker presenter mode did not start`));
  await wait(600);
  await page.screenshot({ path: path.join(OUT, `${tag}-pk-presenter.png`) });
  check(await page.locator("#presTag").isVisible(), `${tag} Poker presenter: no presenter tag`);
  await switcherLayout(page, "pk", `${tag} Poker presenter`, w, h);
}

// A kiosk page can't be zoomed and has no long-press menu: the viewport fixes the scale, the page
// takes taps without double-tap zoom, and a context menu (a touch long-press) is cancelled.
async function kioskLockdown(page, port, where) {
  for (const url of ["/", GAMES.bj.url, GAMES.pk.url]) {
    await page.goto(`http://127.0.0.1:${port}${url}`);
    await wait(300);
    const k = await page.evaluate(() => {
      const ev = new MouseEvent("contextmenu", { bubbles: true, cancelable: true });
      document.body.dispatchEvent(ev);
      return { meta: (document.querySelector('meta[name="viewport"]') || {}).content || "", touch: getComputedStyle(document.documentElement).touchAction, menu: ev.defaultPrevented };
    });
    check(/maximum-scale=1\b/.test(k.meta) && /user-scalable=no/.test(k.meta), `${where} ${url}: viewport is "${k.meta}"`);
    check(k.touch === "pan-x pan-y", `${where} ${url}: touch-action is "${k.touch}"`);
    check(k.menu, `${where} ${url}: the context menu is not cancelled`);
  }
}

// Desktop Chrome ignores the viewport meta: a touch pinch or a trackpad pinch (ctrl+wheel) must
// still leave the page at scale 1, and a tap must still start poker after it.
async function pinchLocked(browser, port, w, h) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, hasTouch: true });
  const page = await ctx.newPage();
  const cdp = await ctx.newCDPSession(page);
  for (const url of ["/", GAMES.bj.url, GAMES.pk.url]) {
    for (const source of ["touch", "mouse"]) {
      await page.goto(`http://127.0.0.1:${port}${url}`);
      await wait(500);
      await cdp.send("Input.synthesizePinchGesture", { x: w / 2, y: h / 2, scaleFactor: 2, gestureSourceType: source });
      await wait(300);
      const scale = await page.evaluate(() => window.visualViewport.scale);
      check(Math.abs(scale - 1) < 0.01, `${w}x${h} ${url}: a ${source} pinch zoomed the page to ${scale.toFixed(2)}`);
    }
  }
  await page.mouse.click(w / 2, h / 2);
  await page.waitForFunction(() => window.__poker && window.__poker.state.mode !== "attract", null, { timeout: 5000 })
    .catch(() => problems.push(`${w}x${h} poker: a tap after the pinches did not start the quiz`));
  await ctx.close();
}

// A game that can't load shows its "not ready" screen; the switcher must stay above it.
// Own page (no error listeners): the 503s / 404 here are the point.
async function notReadyScreens(browser, port, w, h) {
  const tag = `${w}x${h}`;
  for (const [game, block, pattern] of [["pk", "/api/poker/", "**/api/poker/**"], ["bj", "demo_data.json", "**/demo_data.json*"]]) {
    const name = `${tag} ${GAMES[game].title} not ready`;
    const page = await browser.newPage({ viewport: { width: w, height: h } });
    await page.route(pattern, (r) => r.fulfill({ status: game === "pk" ? 503 : 404, contentType: "application/json", body: "{}" }));
    await openHome(page, port).catch(() => {});
    await page.mouse.click(game === "pk" ? w * 0.75 : w * 0.25, h / 2);
    await page.waitForURL(`**${GAMES[game].url}`, { timeout: 5000 }).catch(() => problems.push(`${name}: the home half did not open the game`));
    await wait(800);
    if (game === "pk") { await page.mouse.click(w / 2, h / 2); }   // tap to start: the deal fails
    await page.waitForFunction((k) => window[k] && window[k].state.mode === "empty", GAMES[game].hook, { timeout: 8000 })
      .catch(() => problems.push(`${name}: the "not ready" screen did not show`));
    await page.screenshot({ path: path.join(OUT, `${tag}-${game}-not-ready.png`) });
    await page.locator("header .gameswitch a.home").click({ timeout: 3000 }).catch(() => problems.push(`${name}: the house button cannot be tapped`));
    await page.waitForURL(`http://127.0.0.1:${port}/`, { timeout: 3000 }).catch(() => problems.push(`${name}: the house button went to ${page.url()}`));
    await page.close();
  }
}

async function run() {
  const { proc, port, files } = await startServer();
  await seedBoards(port);
  const browser = await playwright.chromium.launch({ channel: "chrome", headless: true });
  try {
    for (const [w, h] of SIZES) {
      const tag = `${w}x${h}`;
      const page = await browser.newPage({ viewport: { width: w, height: h } });
      page.on("pageerror", (e) => problems.push(`${tag} pageerror: ${e.message}`));
      page.on("console", (m) => { if (m.type() === "error") problems.push(`${tag} console: ${m.text()}`); });
      page.on("response", (r) => { if (r.status() >= 400) problems.push(`${tag} console: ${r.status()} ${r.url()}`); });
      await homeScreen(page, port, tag, w, h);
      await kioskLockdown(page, port, tag);
      await gameScreens(page, port, files, tag, w, h);
      await page.close();
      await notReadyScreens(browser, port, w, h);
      await pinchLocked(browser, port, w, h);
    }
  } finally {
    await browser.close();
    proc.kill();
  }
  console.log(`screenshots: ${OUT}`);
  if (problems.length) { console.error(problems.join("\n")); process.exit(1); }
  console.log("home e2e: all good");
}

run().catch((e) => { console.error(e); if (problems.length) console.error(problems.join("\n")); process.exit(1); });
