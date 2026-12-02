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

async function run() {
  const { proc, port } = await startServer();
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
      await page.close();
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
