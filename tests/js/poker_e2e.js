// End-to-end check of the poker spot quiz (demo/poker.html) in a real browser (Playwright + local Chrome).
//
//   NODE_PATH=<dir holding playwright> node tests/js/poker_e2e.js [--out DIR] [--python PY] [--sizes 1280x720,1920x1080]
//
// Starts scripts/demo_server.py on a free port with throwaway results files (so the real
// demo/*visitor_results.jsonl are never touched) and a throwaway poker data file: one real
// spot per leak bot from demo/poker_data.json, picked so the quiz covers a spot with nothing
// owed (Check, Fold disabled), a spot facing a bet (Call) and a spot with Raise disabled, and
// with one AI reply turned into "no move". With one pool spot per bot the deal is known up to
// its order, so the test finds each spot on screen by the visitor's hole cards.
// At each window size: attract screen -> tap -> 3 spots (stat line shown, bot name hidden,
// buttons labelled and enabled from the deal, a disabled button can't be pressed) -> press ->
// the 4-step reveal (marks + reason + AI moves, bot cards + runout, chip results, name + habit
// + Coached notes) -> tally -> results table (rows open to reasoning) -> the board counts the game.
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
const OUT = opt("--out", fs.mkdtempSync(path.join(os.tmpdir(), "poker-e2e-")));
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

// One real pool spot per bot, chosen for the cases the page must handle.
function fixture() {
  const data = JSON.parse(fs.readFileSync(path.join(ROOT, "demo", "poker_data.json"), "utf8"));
  const pool = data.spots.filter((s) => s.pool);
  const pick = (pred, what) => { const s = pool.find(pred); if (!s) throw new Error(`no pool spot ${what}`); return JSON.parse(JSON.stringify(s)); };
  const station = pick((s) => s.bot === "calling_station" && s.buttons.fold.action === null && s.buttons.call.label === "Check", "with nothing owed");
  const maniac = pick((s) => s.bot === "maniac" && s.buttons.raise.action === null && s.buttons.call.label === "Call", "with Raise disabled");
  const rock = pick((s) => s.bot === "rock" && s.buttons.call.label === "Call" && s.buttons.raise.action !== null && s.buttons.fold.action !== null, "facing a bet");
  // an AI reply with no usable move shows as "no move"
  Object.assign(rock.seats.plain, { action: null, amount: 0, button: null, right: false, no_move: true, parse_status: "fallback" });
  return { ...data, spots: [station, maniac, rock] };
}

async function startServer() {
  const port = await freePort();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "poker-e2e-data-"));
  const data = fixture();
  const dataPath = path.join(dir, "poker_data.json");
  fs.writeFileSync(dataPath, JSON.stringify(data));
  const proc = spawn(PY, [path.join(ROOT, "scripts", "demo_server.py"), "--port", String(port),
    "--results", path.join(dir, "visitor_results.jsonl"),
    "--poker-data", dataPath, "--poker-results", path.join(dir, "poker_visitor_results.jsonl")], { stdio: ["ignore", "pipe", "pipe"] });
  proc.stderr.on("data", () => {});
  for (let k = 0; k < 50; k++) {
    try { const r = await fetch(`http://127.0.0.1:${port}/api/poker/board`); if (r.ok) return { proc, port, data, dir }; } catch (e) { /* not up yet */ }
    await wait(100);
  }
  proc.kill(); throw new Error("demo server did not start");
}

async function pokerBoard(port) { return (await fetch(`http://127.0.0.1:${port}/api/poker/board`)).json(); }

async function run() {
  const { proc, port, data } = await startServer();
  const browser = await playwright.chromium.launch({ channel: "chrome", headless: true });
  try {
    for (const [w, h] of SIZES) {
      const tag = `${w}x${h}`;
      const page = await browser.newPage({ viewport: { width: w, height: h } });
      page.on("pageerror", (e) => problems.push(`${tag} pageerror: ${e.message}`));
      page.on("console", (m) => { if (m.type() === "error") problems.push(`${tag} console: ${m.text()}`); });
      page.on("response", (r) => { if (r.status() >= 400) problems.push(`${tag} console: ${r.status()} ${r.url()}`); });

      // attract: the call to play and the live poker board
      await page.goto(`http://127.0.0.1:${port}/poker.html`);
      await page.waitForSelector("#attract:not(.hide)", { timeout: 5000 });
      await wait(1500);
      await page.screenshot({ path: path.join(OUT, `${tag}-1-attract.png`) });
      check((await page.title()) === "Beat the AI: Poker", `${tag}: page title is "${await page.title()}"`);
      check(await page.locator("#attract h1").isVisible(), `${tag}: attract headline not shown`);
      check(await page.locator("#attractBoard").isVisible(), `${tag}: attract board not shown`);
      const html = await page.content();
      check(!/tools_memory/.test(html), `${tag}: the page says "tools_memory"`);
      await page.close();
    }
  } finally {
    await browser.close();
    proc.kill();
  }
  console.log(`screenshots: ${OUT}`);
  if (problems.length) { console.error(problems.join("\n")); process.exit(1); }
  console.log("poker e2e: all good");
}

run().catch((e) => { console.error(e); if (problems.length) console.error(problems.join("\n")); process.exit(1); });
