// Capture the README screenshots of the demo UI (docs/images/ui-*.png) in a real browser
// (Playwright + local Chrome).
//
//   NODE_PATH=<dir holding playwright> node scripts/capture_ui_screenshots.js [--out docs/images] [--python PY] [--size 1440x900]
//
// Starts scripts/demo_server.py on a free port with fresh, empty results files in a temp dir,
// so no visitor data (demo/*visitor_results*.jsonl) can appear on any screen. Uses the committed
// demo/demo_data.json and demo/poker_data.json. Deals are random, so each run shows other hands.
// Each PNG is then cut to 256 colours with Pillow (in the project .venv) to keep it small.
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

const ROOT = path.join(__dirname, "..");
const args = process.argv.slice(2);
const opt = (name, dflt) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : dflt; };
const OUT = path.resolve(opt("--out", path.join(ROOT, "docs", "images")));
// a git worktree (.claude/worktrees/<name>) has no .venv of its own: fall back to the main checkout's
const PY = opt("--python", [path.join(ROOT, ".venv", "bin", "python"), path.join(ROOT, "..", "..", "..", ".venv", "bin", "python")]
  .find((p) => fs.existsSync(p)) || "python3");
const [W, H] = opt("--size", "1440x900").split("x").map(Number);
fs.mkdirSync(OUT, { recursive: true });

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const problems = [];

function freePort() {
  return new Promise((resolve) => { const s = net.createServer(); s.listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => resolve(p)); }); });
}

async function startServer() {
  const port = await freePort();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ui-shots-data-"));
  const proc = spawn(PY, [path.join(ROOT, "scripts", "demo_server.py"), "--port", String(port),
    "--results", path.join(dir, "visitor_results.jsonl"), "--poker-results", path.join(dir, "poker_visitor_results.jsonl")],
    { stdio: ["ignore", "pipe", "pipe"] });
  proc.stderr.on("data", () => {});
  for (let k = 0; k < 50; k++) {
    try { const r = await fetch(`http://127.0.0.1:${port}/api/board`); if (r.ok) return { proc, port }; } catch (e) { /* not up yet */ }
    await wait(100);
  }
  proc.kill(); throw new Error("demo server did not start");
}

const shot = (page, name) => page.screenshot({ path: path.join(OUT, `ui-${name}.png`) });

async function home(page, base) {
  await page.goto(`${base}/`);
  await page.waitForFunction(() => [...document.querySelectorAll(".home-line")].every((e) => e.dataset.ready === "1"), null, { timeout: 5000 });
  await wait(600);
  await shot(page, "home");
}

async function blackjack(page, base) {
  await page.goto(`${base}/index.html`);
  await page.waitForSelector("#attract:not(.hide)", { timeout: 5000 });
  await wait(2500);   // let the attract hand and the live board settle
  await shot(page, "attract-board");
  await page.mouse.click(W / 2, H / 2);
  const chips = "#chips .chip:not([disabled]):not(.hide)";
  await page.waitForFunction((sel) => window.__demo.state.mode === "play" && !!document.querySelector(sel), chips, { timeout: 15000 });
  await wait(800);
  await shot(page, "blackjack-decision");
  // stand if it can, else the first legal move; keep going until the reveal starts
  for (let t0 = Date.now(); !(await page.evaluate(() => window.__demo.state.revealing));) {
    if (Date.now() - t0 > 60000) throw new Error("blackjack never reached the reveal");
    const stand = page.locator('#chips .chip[data-act="stand"]:not([disabled])');
    const any = page.locator(chips);
    if (await any.count()) { await ((await stand.count()) ? stand : any.first()).click(); await wait(300); } else await wait(100);
  }
  await page.waitForFunction(() => window.__demo.state.phase === "hold", null, { timeout: 20000 });
  await wait(800);
  await shot(page, "blackjack-reveal");
}

async function poker(page, base) {
  await page.goto(`${base}/poker.html`);
  await page.waitForSelector("#attract:not(.hide)", { timeout: 5000 });
  await wait(600);
  await page.mouse.click(W / 2, H / 2);
  const chips = "#chips .chip:not(:disabled)";
  await page.waitForFunction((sel) => window.__poker.state.mode === "play" && !!document.querySelector(sel), chips, { timeout: 15000 });
  await wait(800);
  await shot(page, "poker-spot");
  const call = page.locator('#chips .chip[data-btn="call"]:not(:disabled)');
  await ((await call.count()) ? call : page.locator(chips).first()).click();
  await page.waitForFunction(() => window.__poker.state.phase === "done", null, { timeout: 20000 });
  await wait(600);
  const btn = page.locator('.pk-seat[data-seat="coached"] .pk-showr');
  if (await btn.count()) { await btn.click(); await wait(400); } else problems.push("poker: no Show reasoning button on the Coached AI");
  await shot(page, "poker-reveal");
}

// Quantize to 256 colours (about a third of the size); skipped with a warning if Pillow is missing.
function shrink() {
  const files = fs.readdirSync(OUT).filter((f) => /^ui-.*\.png$/.test(f)).map((f) => path.join(OUT, f));
  const code = "import sys\nfrom PIL import Image\nfor f in sys.argv[1:]:\n" +
    "    Image.open(f).convert('RGB').quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).save(f, optimize=True)\n";
  const r = require("child_process").spawnSync(PY, ["-c", code, ...files], { encoding: "utf8" });
  if (r.status !== 0) console.warn(`could not shrink the PNGs (needs Pillow in ${PY}): ${(r.stderr || "").trim().split("\n").pop()}`);
}

async function run() {
  const { proc, port } = await startServer();
  const base = `http://127.0.0.1:${port}`;
  const browser = await playwright.chromium.launch({ channel: "chrome", headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: W, height: H } });
    page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
    page.on("console", (m) => { if (m.type() === "error") problems.push(`console: ${m.text()}`); });
    await home(page, base);
    await blackjack(page, base);
    await poker(page, base);
  } finally {
    await browser.close();
    proc.kill();
  }
  shrink();
  for (const f of fs.readdirSync(OUT).filter((f) => /^ui-.*\.png$/.test(f))) console.log(`${path.join(OUT, f)}  ${Math.round(fs.statSync(path.join(OUT, f)).size / 1024)} KB`);
  if (problems.length) { console.error(problems.join("\n")); process.exit(1); }
}

run().catch((e) => { console.error(e); if (problems.length) console.error(problems.join("\n")); process.exit(1); });
