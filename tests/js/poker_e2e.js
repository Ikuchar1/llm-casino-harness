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
const SHOTS = opt("--shots", OUT);   // where the presenter screenshots go
// a git worktree (.claude/worktrees/<name>) has no .venv of its own: fall back to the main checkout's
const PY = opt("--python", [path.join(ROOT, ".venv", "bin", "python"), path.join(ROOT, "..", "..", "..", ".venv", "bin", "python")]
  .find((p) => fs.existsSync(p)) || "python3");
const SIZES = opt("--sizes", "1280x720,1920x1080").split(",").map((s) => s.split("x").map(Number));
// --only quiz | presenter | booth runs one part (all by default)
const ONLY = opt("--only", "");
fs.mkdirSync(OUT, { recursive: true });
fs.mkdirSync(SHOTS, { recursive: true });

const problems = [];
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const check = (ok, msg) => { if (!ok) problems.push(msg); };

function freePort() {
  return new Promise((resolve) => { const s = net.createServer(); s.listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => resolve(p)); }); });
}

// One real pool spot per bot, chosen for the cases the page must handle.
function fixture() {
  const data = JSON.parse(fs.readFileSync(path.join(ROOT, "demo", "poker_data.json"), "utf8"));
  // the quiz pool leaves out the presenter picks, so the deal stays one known spot per bot
  const pool = data.spots.filter((s) => s.pool && !s.presenter);
  const picks = data.spots.filter((s) => s.presenter).map((s) => ({ ...JSON.parse(JSON.stringify(s)), pool: false }));
  const pick = (pred, what) => { const s = pool.find(pred); if (!s) throw new Error(`no pool spot ${what}`); return JSON.parse(JSON.stringify(s)); };
  const station = pick((s) => s.bot === "calling_station" && s.buttons.fold.action === null && s.buttons.call.label === "Check", "with nothing owed");
  const maniac = pick((s) => s.bot === "maniac" && s.buttons.raise.action === null && s.buttons.call.label === "Call", "with Raise disabled");
  const rock = pick((s) => s.bot === "rock" && s.buttons.call.label === "Call" && s.buttons.raise.action !== null && s.buttons.fold.action !== null, "facing a bet");
  // an AI reply with no usable move shows as "no move"
  Object.assign(rock.seats.plain, { action: null, amount: 0, button: null, right: false, no_move: true, parse_status: "fallback" });
  // the station spot carries the longest Coached reasoning in the pool, so its reveal box overflows
  const words = (s) => [s.seats.coached.reasoning, s.seats.coached.recheck, ...(s.seats.coached.notes || [])].join(" ").length;
  const longest = pool.reduce((a, s) => (words(s) > words(a) ? s : a));
  for (const k of ["reasoning", "recheck", "notes"]) station.seats.coached[k] = JSON.parse(JSON.stringify(longest.seats.coached[k]));
  return { ...data, spots: [station, maniac, rock, ...picks] };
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
    try { const r = await fetch(`http://127.0.0.1:${port}/api/poker/board`); if (r.ok) return { proc, port, data, dir, results: path.join(dir, "poker_visitor_results.jsonl") }; } catch (e) { /* not up yet */ }
    await wait(100);
  }
  proc.kill(); throw new Error("demo server did not start");
}

// The fixture spot whose hole cards the visitor holds.
async function spotOnScreen(page, data) {
  const cards = await page.$$eval("#youCards .card", (els) => els.map((e) => e.dataset.card));
  return data.spots.find((s) => s.pool && s.view.hole_cards.join() === cards.join());
}

// Everything on screen before the visitor answers; then a disabled button can't be pressed.
async function beforeAnswer(page, spot, where, reveals, answered) {
  const v = spot.view;
  check((await page.locator("#oppStat").textContent()).trim() === spot.stat.text, `${where}: stat line reads "${await page.locator("#oppStat").textContent()}"`);
  check(await page.locator("#oppStat").isVisible(), `${where}: stat line not visible`);
  const text = await page.evaluate(() => document.body.innerText + document.documentElement.outerHTML);
  for (const secret of [spot.reveal.name, spot.reveal.habit, spot.bot, spot.reason]) {
    check(!text.includes(secret), `${where}: "${secret}" is on the page before the visitor answers`);
  }
  check((await page.locator("#oppName").textContent()).trim() === "Opponent", `${where}: opponent label is not "Opponent"`);
  const board = await page.$$eval("#boardCards .card", (els) => els.map((e) => e.dataset.card));
  check(board.join() === v.board.join(), `${where}: board shows ${board} not ${v.board}`);
  const pot = await page.locator("#pot").textContent();
  check(pot.includes(String(v.pot)), `${where}: pot line "${pot}" lacks the pot ${v.pot}`);
  // no hand line and no call price in words: the cards, board, pot and chips say it
  check(!(await page.locator("#youHand").count()), `${where}: the "You have" hand line is still on the page`);
  const onScreen = await page.evaluate(() => document.body.innerText);
  check(!/You have:|call costs|nothing to call|to call \d/i.test(onScreen), `${where}: the screen still spells out the hand or the call price`);
  const log = await page.$$eval("#logList li", (els) => els.map((e) => e.textContent));
  // the blinds read in plain words: who put in what before the flop, then the names
  const plainLog = (e) => e.who !== "blinds" ? e.text : e.text.replace(/^(You|Opponent) posts? (\d+) \(small blind\), (you|opponent) posts? (\d+) \(big blind\)$/,
    (m, a, x, b, y) => `Both put money in before the flop: ${a.toLowerCase()} ${x} (small blind), ${b} ${y} (big blind)`);
  check(log.length === v.log.length && v.log.every((e, i) => log[i].includes(plainLog(e))), `${where}: action log is ${JSON.stringify(log)}`);
  check(!log.some((t) => /\bposts?\b/.test(t)), `${where}: the action log still says "post": ${JSON.stringify(log)}`);
  const lastOpp = [...v.log].reverse().find((e) => e.who === "opponent");
  if (lastOpp) check((await page.locator("#justText").textContent()).includes(lastOpp.text.replace(/^Opponent /, "")), `${where}: "just did" bubble reads "${await page.locator("#justText").textContent()}"`);
  // the bubble reads "OPPONENT / raises to 4", with no "just"
  const bubble = (await page.locator("#justDid").innerText()).replace(/\s+/g, " ").trim();
  check((await page.locator("#justDid small").textContent()).trim() === "Opponent" && !/\bjust\b/i.test(bubble), `${where}: the opponent bubble reads "${bubble}"`);
  check(!(await page.locator(".pk-move .txt:not(:empty)").count()), `${where}: an AI move shows before the visitor answers`);
  for (const name of ["fold", "call", "raise"]) {
    const b = spot.buttons[name], el = page.locator(`#chips .chip[data-btn="${name}"]`);
    const enabled = b.action !== null, label = (await el.textContent()).trim(), want = chipLabel(v, b, name);
    check((await el.isEnabled()) === enabled, `${where}: ${name} button enabled=${!enabled}, deal says ${enabled}`);
    check(label.startsWith(want), `${where}: ${name} button reads "${label}", expected "${want}"`);
    if (enabled && b.amount) check(label.includes(String(b.amount)), `${where}: ${name} button "${label}" lacks its amount ${b.amount}`);
    if (!enabled) {
      const look = await el.evaluate((e) => ({ op: parseFloat(getComputedStyle(e).opacity) }));
      check(look.op < 0.5, `${where}: disabled ${name} button is not visibly disabled (opacity ${look.op})`);
      const before = reveals.length;
      await el.click({ force: true }).catch(() => {});
      await el.dispatchEvent("click").catch(() => {});
      await wait(300);
      check(reveals.length === before, `${where}: pressing the disabled ${name} button sent a reveal`);
      check((await page.evaluate(() => window.__poker.state.mode)) === "play", `${where}: pressing the disabled ${name} button left the spot`);
    }
  }
  // the "Your move" line names the live buttons: "Check or bet against this opponent", "Fold, call or all-in ..."
  const words = ["fold", "call", "raise"].filter((n) => spot.buttons[n].action !== null).map((n) => chipLabel(v, spot.buttons[n], n).toLowerCase());
  const wantMove = (words.length > 1 ? words.slice(0, -1).join(", ") + " or " + words[words.length - 1] : words[0]).replace(/^./, (c) => c.toUpperCase()) + " against this opponent";
  const gotMove = (await page.locator("#yourMove small").textContent()).trim();
  check(gotMove === wantMove, `${where}: "Your move" reads "${gotMove}", expected "${wantMove}"`);
  // Check and Bet when nothing is owed, Call and Raise otherwise
  const call =(await page.locator('#chips .chip[data-btn="call"]').textContent()).trim();
  check(v.to_call === 0 ? call.startsWith("Check") : call.startsWith("Call"), `${where}: to_call ${v.to_call} but the button reads "${call}"`);
  const raise = (await page.locator('#chips .chip[data-btn="raise"]').textContent()).trim();
  if (spot.buttons.raise.action !== null) check(v.to_call === 0 ? /^Bet/.test(raise) : /^Raise/.test(raise), `${where}: to_call ${v.to_call} but the raise button reads "${raise}"`);
  check(reveals.length === answered, `${where}: ${reveals.length - answered} reveal(s) sent before the visitor answered`);
}

// "Betting so far" is a drawer: closed at first, its small button clear of the cards and chips;
// the button opens it, the button or its X closes it, and none of this answers or moves on.
async function drawerChecks(page, spot, where, reveals, answered) {
  const btn = page.locator("#logBtn"), log = page.locator("#log");
  check(await btn.isVisible() && /Betting so far/i.test(await btn.textContent()), `${where}: no "Betting so far" button`);
  check(!(await log.isVisible()), `${where}: the betting drawer is open before it is asked for`);
  const clear = await page.evaluate(() => {
    const R = (el) => el.getBoundingClientRect(), b = R(document.querySelector("#logBtn"));
    const hit = (r) => b.left < r.right && r.left < b.right && b.top < r.bottom && r.top < b.bottom;
    return [...document.querySelectorAll("#youCards .card, #boardCards > *, #oppCards .card, #chips .chip, #pot")].filter((e) => hit(R(e))).map((e) => e.id || e.className);
  });
  check(!clear.length, `${where}: the closed drawer's button covers ${clear.join(", ")}`);
  const shut = async () => !(await log.isVisible());
  await btn.click(); await wait(500);
  check(!(await shut()) && (await page.locator("#logList li").count()) === spot.view.log.length, `${where}: the button did not open the betting drawer`);
  await page.locator("#logClose").click(); await wait(500);
  check(await shut(), `${where}: the X did not close the betting drawer`);
  await btn.click(); await wait(500);
  check(!(await shut()), `${where}: the button did not open the drawer a second time`);
  await btn.click(); await wait(500);
  check(await shut(), `${where}: a second tap on the button did not close the drawer`);
  check(reveals.length === answered && (await page.evaluate(() => window.__poker.state.mode)) === "play", `${where}: the drawer answered or left the spot`);
}

// The button the test presses against each bot, so the quiz covers Check, Call and Raise.
const PRESS = { calling_station: "call", maniac: "call", rock: "raise" };

// Watch the page's reveal phases, with what was on screen when each began.
async function watchPhases(page) {
  await page.evaluate(() => {
    window.__phases = []; let last = null;
    clearInterval(window.__phaseTimer);
    window.__phaseTimer = setInterval(() => {
      const ph = window.__poker.state.phase;
      if (ph === last) return;
      last = ph;
      window.__phases.push({ phase: ph, down: document.querySelectorAll("#oppCards .card.down").length,
        chips: document.querySelectorAll(".pk-chips.on").length, named: document.querySelector("#oppName").classList.contains("named"),
        marks: document.querySelectorAll(".pk-move .m").length });
    }, 30);
  });
}

const ACTION = { fold: "Fold", check: "Check", call: "Call", raise_half_pot: "Raise half pot", raise_pot: "Raise pot", all_in: "All-in" };
// An aggressive move reads as a bet when nothing is owed ("Bet pot (32)"); all-in stays all-in.
const moveLabel = (view, action) => (view.to_call === 0 ? ACTION[action].replace(/^Raise/, "Bet") : ACTION[action]);
// The visitor's chip: "All-in" when that is its only aggressive move, else "Bet" when nothing is owed.
const chipLabel = (view, b, name) => (name !== "raise" || b.action === null ? b.label : b.action === "all_in" ? "All-in" : view.to_call === 0 ? "Bet" : "Raise");

// The 4-step reveal after the visitor presses `button`, checked once it has finished.
async function afterAnswer(page, spot, button, where, reveals, k) {
  check(reveals.length === k + 1 && reveals[k].button === button, `${where}: reveal sent ${JSON.stringify(reveals[k])}, expected button ${button}`);
  await page.waitForFunction(() => window.__poker.state.phase === "done", null, { timeout: 20000 });
  await wait(150);
  const phases = await page.evaluate(() => window.__phases);
  const order = phases.map((p) => p.phase).filter((p) => ["verdict", "runout", "chips", "name", "done"].includes(p));
  check(order.join() === "verdict,runout,chips,name,done", `${where}: reveal steps ran as ${order}`);
  const at = (ph) => phases.find((p) => p.phase === ph) || {};
  check(at("verdict").marks === 3 && at("verdict").down === 2 && !at("verdict").chips && !at("verdict").named, `${where}: step 1 showed ${JSON.stringify(at("verdict"))}`);
  check(!at("runout").chips && !at("runout").named, `${where}: step 2 showed ${JSON.stringify(at("runout"))}`);
  check(at("chips").chips === 2 && !at("chips").named, `${where}: step 3 showed ${JSON.stringify(at("chips"))}`);
  check(at("name").named, `${where}: step 4 showed ${JSON.stringify(at("name"))}`);

  // step 1: a mark on every seat, the reason, each AI's exact move
  const markOf = async (sel) => page.$$eval(sel, (els) => els.map((e) => e.className));
  const youMark = await markOf("#youMove .m");
  check(youMark.length === 1 && youMark[0].includes(spot.buttons[button].right ? "ok" : "no"), `${where}: visitor mark is ${youMark}`);
  check((await page.locator("#reason").textContent()).trim() === spot.reason, `${where}: reason pill reads "${await page.locator("#reason").textContent()}"`);
  for (const seat of ["plain", "coached"]) {
    const e = spot.seats[seat], box = `.pk-seat[data-seat="${seat}"]`;
    const m = await markOf(`${box} .pk-move .m`);
    check(m.length === 1 && m[0].includes(e.right ? "ok" : "no"), `${where}: ${seat} mark is ${m}`);
    const txt = (await page.locator(`${box} .pk-move .txt`).textContent()).trim();
    if (e.no_move) check(/no move/i.test(txt) && (await page.locator(`${box} .pk-move .txt.no-move`).count()) === 1, `${where}: ${seat} had no move but reads "${txt}"`);
    else check(txt.startsWith(moveLabel(spot.view, e.action)) && (["fold", "check"].includes(e.action) || txt.includes(String(e.amount))), `${where}: ${seat} played ${e.action} ${e.amount} but reads "${txt}"`);
  }
  // step 2: the bot's cards face up and the whole board
  const opp = await page.$$eval("#oppCards .card", (els) => els.map((e) => [e.dataset.card, e.classList.contains("down")]));
  check(opp.map((c) => c[0]).join() === spot.runout.bot_hole.join() && opp.every((c) => !c[1]), `${where}: bot cards are ${JSON.stringify(opp)}, expected ${spot.runout.bot_hole}`);
  const board = await page.$$eval("#boardCards .card", (els) => els.map((e) => e.dataset.card));
  check(board.join() === spot.runout.board.join(), `${where}: board after the runout is ${board}, expected ${spot.runout.board}`);
  // step 3: a chip result for each AI, none for the visitor
  for (const seat of ["plain", "coached"]) {
    const n = spot.seats[seat].chips, txt = (await page.locator(`.pk-seat[data-seat="${seat}"] .pk-chips.on`).textContent()).trim();
    const unit = Math.abs(n) === 1 ? "chip" : "chips", want = n > 0 ? `won ${n} ${unit}` : n < 0 ? `lost ${-n} ${unit}` : "broke even";
    check(txt === want, `${where}: ${seat} chip result reads "${txt}", expected "${want}"`);
  }
  check(!/won|lost|broke even/.test(await page.locator("#you").textContent()), `${where}: the visitor got a chip result`);
  // step 4: the bot's name and habit; the Coached AI's notes beside its reasoning
  check((await page.locator("#oppName").textContent()).trim() === spot.reveal.name, `${where}: opponent label is "${await page.locator("#oppName").textContent()}"`);
  check(await page.locator("#oppHabit").isVisible() && (await page.locator("#oppHabit").textContent()).includes(spot.reveal.habit), `${where}: habit not shown`);
  // each AI: its move plus one short "why", the full reply behind a closed "Show reasoning"
  for (const seat of ["plain", "coached"]) {
    const e = spot.seats[seat], box = page.locator(`.pk-seat[data-seat="${seat}"] .pk-why.on`);
    check(await box.isVisible(), `${where}: no ${seat} summary box`);
    if (!(await box.count())) continue;
    const sum = ((await box.locator(".pk-sum").textContent()) || "").trim();
    check(sum && sum === e.why && sum.length <= 111, `${where}: ${seat} summary reads "${sum}", expected the short why "${e.why}"`);
    const btn = box.locator(".pk-showr");
    check(await btn.isVisible() && (await btn.textContent()).trim() === "Show reasoning" && (await btn.getAttribute("aria-expanded")) === "false",
      `${where}: ${seat} has no closed "Show reasoning" toggle`);
    check(!(await box.locator(".pk-full").isVisible()), `${where}: ${seat} full reasoning is open before the toggle`);
    const seen = (await box.innerText()).replace(/\s+/g, " ");
    check(seen.length < 200, `${where}: ${seat} reveal shows ${seen.length} characters before "Show reasoning": "${seen}"`);
  }
  check(!/tools_memory/.test(await page.content()), `${where}: the page says "tools_memory"`);
  // the button to move on waits for a tap: no countdown ring
  const cta = page.locator("#ctas .cta");
  const want = k < 2 ? "Next spot" : "See the score";
  check((await cta.count()) === 1 && (await cta.textContent()).trim() === want, `${where}: the button to move on is missing or not "${want}"`);
  check(!(await page.locator("#ctas .cta.timed, #ctas .ring").count()), `${where}: the Next button counts down`);
}

// Overlap and off-screen problems on the spot table (after the blackjack test's layoutProblems).
async function layoutProblems(page) {
  return page.evaluate(() => {
    const out = [], pad = 2;
    const R = (el) => el.getBoundingClientRect();
    const shown = (el) => el && el.getClientRects().length && getComputedStyle(el).visibility !== "hidden" && getComputedStyle(el).opacity !== "0";
    const union = (els) => els.filter(shown).map(R).reduce((a, b) => a ? { left: Math.min(a.left, b.left), top: Math.min(a.top, b.top), right: Math.max(a.right, b.right), bottom: Math.max(a.bottom, b.bottom) } : b, null);
    const hit = (a, b) => a && b && a.left < b.right - pad && b.left < a.right - pad && a.top < b.bottom - pad && b.top < a.bottom - pad;
    const one = (sel) => { const el = document.querySelector(sel); return shown(el) ? R(el) : null; };
    const boxes = [
      ["opponent cards", union([...document.querySelectorAll("#oppCards .card")])], ["opponent name", one("#oppName")],
      ["stat line", one("#oppStat")], ["habit", one("#oppHabit")], ["just did", one("#justDid")],
      ["board", union([...document.querySelectorAll("#boardCards > *")])], ["pot", one("#pot")], ["reason", one("#reason")],
      ["betting button", one("#logBtn")], ["Plain AI seat", one('.pk-seat[data-seat="plain"]')], ["Coached AI seat", one('.pk-seat[data-seat="coached"]')],
      ["visitor cards", union([...document.querySelectorAll("#youCards .card")])], ["visitor move", one(".pk-youside")],
      ["buttons", union([...document.querySelectorAll("#chips .chip")])], ["next button", union([...document.querySelectorAll("#ctas .cta")])],
    ];
    for (let i = 0; i < boxes.length; i++) {
      const [ni, ri] = boxes[i];
      if (!ri) continue;
      if (ri.left < -pad || ri.top < -pad || ri.right > innerWidth + pad || ri.bottom > innerHeight + pad) out.push(`${ni} off screen`);
      for (let j = i + 1; j < boxes.length; j++) if (hit(ri, boxes[j][1])) out.push(`${ni} overlaps ${boxes[j][0]}`);
    }
    return out;
  });
}

// The spot with the longest Coached text, once its reveal is done: "Show reasoning" opens each
// AI's full reply (the Coached notes, reasoning and self-check), which the visitor can scroll
// to the end, and closes it again. Nothing moves on until Next is tapped, which this then does.
async function readReasoning(page, spot, where) {
  let issues = await layoutProblems(page);
  check(!issues.length, `${where}: layout: ${issues.join("; ")}`);
  const flat = (t) => t.replace(/\s+/g, " ").trim();
  for (const seat of ["plain", "coached"]) {
    const box = page.locator(`.pk-seat[data-seat="${seat}"] .pk-why`), btn = box.locator(".pk-showr"), e = spot.seats[seat];
    await btn.click();
    await wait(300);
    check(await box.locator(".pk-full").isVisible() && (await btn.textContent()).trim() === "Hide reasoning" && (await btn.getAttribute("aria-expanded")) === "true",
      `${where}: "Show reasoning" did not open the ${seat} reply`);
    const full = (await box.locator(".pk-full").textContent()).replace(/\s+/g, " ");
    check(full.includes(flat(e.reasoning || "(no reply)")), `${where}: ${seat} reasoning missing once opened`);
    for (const note of e.notes || []) check(full.includes(flat(note)), `${where}: ${seat} note "${note}" missing once opened`);
    if (e.recheck) check(/self-check reply/i.test(full) && full.includes(flat(e.recheck)), `${where}: ${seat} self-check reply missing once opened`);
    check((await page.evaluate(() => window.__poker.state.phase)) === "done", `${where}: opening the ${seat} reasoning moved on`);
  }
  issues = await layoutProblems(page);
  check(!issues.length, `${where}: layout with the reasoning open: ${issues.join("; ")}`);
  await page.screenshot({ path: path.join(OUT, `${where.split(" ")[0]}-3b-reasoning-open.png`) });
  const why = page.locator("#coachedWhy");
  const look = await why.evaluate((box) => {
    const canvas = document.querySelector("#canvas"), scale = canvas.getBoundingClientRect().height / canvas.offsetHeight;
    const texts = [...box.querySelectorAll("h5, p, li")].map((e) => parseFloat(getComputedStyle(e).fontSize) * scale);
    const sc = [box, ...box.querySelectorAll("*")].find((e) => /auto|scroll/.test(getComputedStyle(e).overflowY));
    return { minPx: Math.min(...texts), overflows: !!sc && sc.scrollHeight > sc.clientHeight + 2 };
  });
  check(look.minPx >= 15.5, `${where}: Coached reveal text is ${look.minPx.toFixed(1)}px on screen, under 16px`);
  check(look.overflows, `${where}: the longest Coached text does not overflow its box, so the scroll cue is untested`);
  const cue = page.locator("#coachedWhy .pk-more");
  check((await cue.count()) === 1 && (await cue.isVisible()) && (await cue.evaluate((e) => getComputedStyle(e).opacity)) !== "0", `${where}: no "scroll for more" cue on an overflowing Coached box`);
  // the panels stop above the rail: each bottom edge, at its middle, is inside the felt's curve
  for (const seat of ["plain", "coached"]) {
    const fit = await page.evaluate((seat) => {
      const f = document.querySelector(".felt").getBoundingClientRect(), s = document.querySelector(`.pk-seat[data-seat="${seat}"]`).getBoundingClientRect();
      const rx = f.width / 2, ry = f.height * 0.74, ex = f.left + rx, ey = f.bottom - ry;
      const x = s.left + s.width / 2, y = s.bottom;
      return y <= ey ? 0 : ((x - ex) / rx) ** 2 + ((y - ey) / ry) ** 2;
    }, seat);
    check(fit <= 1, `${where}: the ${seat} panel runs past the table rail (${fit.toFixed(2)} of the felt curve)`);
  }
  // the cue's background is solid where its words sit, so no text shows through it
  const last = await cue.evaluate((e) => { const m = getComputedStyle(e).backgroundImage.match(/rgba?\([^)]*\)/g); return m ? m[m.length - 1] : ""; });
  check(/^rgb\(/.test(last) || /,\s*1\)$/.test(last), `${where}: the "scroll for more" cue ends in a see-through background (${last})`);
  // a tap in the box does not move on
  await why.locator("#coachedWhyIn").click({ position: { x: 20, y: 20 } });
  await wait(600);
  check((await page.evaluate(() => window.__poker.state.phase)) === "done", `${where}: a tap in the Coached box moved on to the next spot`);
  // the box scrolls to the end, and the cue goes once it has
  await why.hover();
  for (let n = 0; n < 40; n++) {
    await page.mouse.wheel(0, 150);
    await wait(60);
  }
  await wait(400);
  const end = await why.evaluate((box) => {
    const sc = [box, ...box.querySelectorAll("*")].find((e) => /auto|scroll/.test(getComputedStyle(e).overflowY));
    return sc ? sc.scrollTop + sc.clientHeight >= sc.scrollHeight - 2 : false;
  });
  check(end, `${where}: the Coached box did not scroll to the end`);
  check(!(await cue.isVisible()) || (await cue.evaluate((e) => getComputedStyle(e).opacity)) === "0", `${where}: "scroll for more" cue still shown at the end of the box`);
  // "Hide reasoning" closes it again
  for (const seat of ["plain", "coached"]) {
    const box = page.locator(`.pk-seat[data-seat="${seat}"] .pk-why`), btn = box.locator(".pk-showr");
    await btn.click();
    await wait(200);
    check(!(await box.locator(".pk-full").isVisible()) && (await btn.textContent()).trim() === "Show reasoning", `${where}: "Hide reasoning" did not close the ${seat} reply`);
  }
  // left alone, nothing moves on: the visitor presses Next
  await page.mouse.move(5, 5);
  await wait(12000);
  check((await page.evaluate(() => window.__poker.state.phase)) === "done" && (await page.locator("#ctas .cta").count()) === 1, `${where}: the spot moved on without Next`);
  await page.locator("#ctas .cta").click();
}

// After a server error or timeout mid-quiz: a short "Connection lost" message (not the export
// script), then attract, after a few seconds or on a tap.
async function lostThenAttract(page, where, tap) {
  const shown = await page.waitForFunction(() => /connection lost/i.test(document.querySelector("#empty:not(.hide)")?.textContent || ""), null, { timeout: 14000 })
    .then(() => true, () => false);
  check(shown, `${where}: no "Connection lost" message (mode ${await page.evaluate(() => window.__poker.state.mode)})`);
  if (!shown) return;
  check(!/export_poker_demo_data/.test(await page.locator("#empty").textContent()), `${where}: the message tells staff to rerun the export`);
  // the header stops saying LIVE while the connection is down
  const live = (await page.locator("#live").textContent()).trim();
  check(live === "OFFLINE" && !(await page.evaluate(() => window.__poker.state.online)), `${where}: the header still reads "${live}" after the connection was lost`);
  const at = Date.now();
  if (tap) await page.mouse.click(20, 300);
  await page.waitForFunction(() => window.__poker.state.mode === "attract", null, { timeout: 8000 })
    .catch(() => problems.push(`${where}: did not go back to attract`));
  if (tap) check(Date.now() - at < 1500, `${where}: a tap on the message did not go straight back to attract`);
  check(await page.locator("#attract").isVisible() && !(await page.locator("#empty").isVisible()), `${where}: attract not shown after the error`);
}

async function pokerBoard(port) { return (await fetch(`http://127.0.0.1:${port}/api/poker/board`)).json(); }

// ---------- presenter mode ----------

const presenterOn = (page) => page.evaluate(() => window.__poker.state.presenter);
const pipsText = async (page) => (await page.locator("#pips").textContent()).replace(/\s+/g, " ").trim();

// Presenter header: the switcher, the presenter tag hung under it (it tucks onto the switcher's
// bottom edge by design, as in blackjack), the plaque and "Pick N of 15" must not touch or leave the screen. On the end screen, the two buttons must not either.
async function presenterLayout(page) {
  return page.evaluate(() => {
    const out = [], pad = 1;
    const shown = (el) => el && el.getClientRects().length && getComputedStyle(el).visibility !== "hidden";
    const R = (el) => el.getBoundingClientRect();
    const boxes = [["switcher", "header .gameswitch"], ["presenter tag", "#presTag"], ["plaque", "#plaque"], ["header text", "#pips"],
      ["Start over", "#results.on #againBtn"], ["Exit presenter", "#results.on #exitPresBtn"]]
      .map(([n, sel]) => [n, document.querySelector(sel)]).filter(([, el]) => shown(el)).map(([n, el]) => [n, R(el)]);
    const hit = (a, b) => a.left < b.right - pad && b.left < a.right - pad && a.top < b.bottom - pad && b.top < a.bottom - pad;
    boxes.forEach(([n, r], i) => {
      if (r.left < -pad || r.top < -pad || r.right > innerWidth + pad || r.bottom > innerHeight + pad) out.push(`${n} off screen`);
      boxes.slice(i + 1).forEach(([m, q]) => { if (hit(r, q) && !(n === "switcher" && m === "presenter tag")) out.push(`${n} overlaps ${m}`); });
    });
    const pips = document.querySelector("#pips");
    if (shown(pips) && pips.scrollWidth > pips.clientWidth + 2) out.push("header text is cut off");
    return out;
  });
}

// Open a fresh page with a controllable clock, so the reveals and the hold times can be run
// through in an instant. Errors are collected like the quiz page's.
async function presenterPage(browser, w, h, tag, url, opts = {}) {
  const page = await browser.newPage({ viewport: { width: w, height: h }, ...opts });
  page.on("pageerror", (e) => problems.push(`${tag} presenter pageerror: ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error") problems.push(`${tag} presenter console: ${m.text()}`); });
  page.on("response", (r) => { if (r.status() >= 400) problems.push(`${tag} presenter: ${r.status()} ${r.url()}`); });
  await page.clock.install({ time: Date.now() });
  await page.goto(url);
  return page;
}

// A finger on the settings gear for holdMs (the page needs hasTouch).
async function gearTouch(page, holdMs) {
  const cdp = await page.context().newCDPSession(page);
  const b = await page.locator("#gearBtn").boundingBox();
  await cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x: b.x + b.width / 2, y: b.y + b.height / 2 }] });
  await wait(holdMs);
  await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
  await cdp.detach();
}

// The settings gear opens the popup; its presenter switch turns presenter mode on.
async function enterByToggle(page, where) {
  await page.waitForSelector("#attract:not(.hide)", { timeout: 5000 });
  const gear = page.locator("#gearBtn");
  check((await gear.count()) === 1 && (await gear.isVisible()), `${where}: no settings gear`);
  if (!(await gear.count())) return false;
  await gear.click();
  await wait(300);
  check(await page.locator("#settings.on").isVisible(), `${where}: the gear did not open the settings popup`);
  check((await page.locator("#presSwitch").getAttribute("aria-checked")) === "false", `${where}: the presenter switch starts on`);
  check((await page.evaluate(() => window.__poker.state.mode)) === "attract", `${where}: opening the settings started a quiz`);
  await page.locator("#presSwitch").click();
  await wait(300);
  check(!(await page.locator("#settings.on").count()), `${where}: the settings popup stayed open after the switch`);
  return true;
}

// Play the presenter picks in order: each is the next pick, under "Pick N of 15", with the same
// 4-step reveal; its Next button has no countdown, and nothing moves on until it is tapped.
async function playPicks(page, deal, tag, shots) {
  const n = deal.spots.length;
  check(n === 15 && deal.spots.every((s, i) => s.pick === i + 1), `${tag} presenter: the deal holds picks ${deal.spots.map((s) => s.pick)}`);
  for (let k = 0; k < n; k++) {
    const where = `${tag} presenter pick ${k + 1}`, spot = deal.spots[k];
    const ok = await page.waitForFunction(() => window.__poker.state.mode === "play" && !!document.querySelector("#chips .chip:not(:disabled)"), null, { timeout: 5000 })
      .then(() => true, () => false);
    if (!ok) { problems.push(`${where}: the pick did not come up`); return false; }
    check(await presenterOn(page), `${where}: presenter mode is off`);
    check((await pipsText(page)) === `Presenter · Pick ${k + 1} of 15`, `${where}: header reads "${await pipsText(page)}"`);
    const cards = await page.$$eval("#youCards .card", (els) => els.map((e) => e.dataset.card));
    const board = await page.$$eval("#boardCards .card", (els) => els.map((e) => e.dataset.card));
    check(cards.join() === spot.view.hole_cards.join() && board.join() === spot.view.board.join(), `${where}: the table shows ${cards} | ${board}, not pick ${spot.pick}`);
    check((await page.locator("#oppName").textContent()).trim() === "Opponent", `${where}: the opponent is named before the answer`);
    if (k === 9) {
      // pick 10's only aggressive move is all-in: its chip says so
      const raise = (await page.locator('#chips .chip[data-btn="raise"]').textContent()).trim();
      check(raise === `All-in${spot.buttons.raise.amount}`, `${where}: the raise chip reads "${raise}", expected "All-in${spot.buttons.raise.amount}"`);
    }
    await watchPhases(page);
    // pick 10 is answered all-in, so the results table shows it; the rest take the first chip
    await (k === 9 ? page.locator('#chips .chip[data-btn="raise"]') : page.locator("#chips .chip:not(:disabled)").first()).click();
    await page.waitForFunction(() => window.__poker.state.phase === "verdict", null, { timeout: 5000 }).catch(() => problems.push(`${where}: no reveal after the press`));
    if (k === 0) {
      // mid-reveal: step the clock until the opponent's chips are on the table
      for (let t = 0; t < 60 && !["chips", "name", "done"].includes(await page.evaluate(() => window.__poker.state.phase)); t++) await page.clock.runFor(250);
      await page.screenshot({ path: path.join(shots, `${tag}-presenter-mid-reveal.png`) });
    }
    await page.clock.runFor(15000);
    const order = (await page.evaluate(() => window.__phases)).map((p) => p.phase).filter((p) => ["verdict", "runout", "chips", "name", "done"].includes(p));
    check(order.join() === "verdict,runout,chips,name,done", `${where}: reveal steps ran as ${order}`);
    check((await page.locator("#oppName").textContent()).trim() !== "Opponent", `${where}: the opponent was not named at the end of the reveal`);
    const cta = page.locator("#ctas .cta");
    const want = k + 1 < n ? "Next pick" : "See the score";
    check((await cta.count()) === 1 && (await cta.textContent()).trim() === want, `${where}: the button to move on is missing or not "${want}"`);
    check(!(await page.locator("#ctas .cta.timed").count()), `${where}: the Next button has a countdown`);
    if (k === 0 || k === n - 1) {
      // left alone well past the visitor hold and the idle limit: still on this pick
      await page.evaluate(() => { window.__poker.state.lastInput = 0; });
      await page.clock.runFor(150000);
      const st = await page.evaluate(() => ({ mode: window.__poker.state.mode, phase: window.__poker.state.phase }));
      check(st.mode === "reveal" && st.phase === "done" && (await cta.count()) === 1, `${where}: left alone, the pick moved on (${JSON.stringify(st)})`);
      check((await pipsText(page)) === `Presenter · Pick ${k + 1} of 15`, `${where}: left alone, the header reads "${await pipsText(page)}"`);
      const issues = [...await layoutProblems(page), ...await presenterLayout(page)];
      check(!issues.length, `${where}: layout: ${issues.join("; ")}`);
    }
    await cta.click();
  }
  return true;
}

// After pick 15: the tally and the 15-row results table, waiting on the presenter; nothing posted,
// the results file and the live board as they were; "Exit presenter" and "Start over".
const fileSize = (f) => (fs.existsSync(f) ? fs.statSync(f).size : 0);

async function presenterEnd(page, port, results, sizeBefore, boardBefore, posted, tag, shots, viaButton) {
  const where = `${tag} presenter end`;
  const shown = await page.waitForSelector("#tally.on", { timeout: 5000 }).then(() => true, () => false);
  check(shown, `${where}: no tally after pick 15`);
  if (!shown) return;
  await page.clock.runFor(60000);
  check((await page.evaluate(() => window.__poker.state.mode)) === "tally", `${where}: the tally moved on by itself`);
  check(!(await page.locator("#ctas .cta.timed").count()), `${where}: the tally button has a countdown`);
  check(!(await page.locator("#chips").isVisible()), `${where}: the chips show on the tally`);
  await page.locator("#ctas .cta").click();
  await page.waitForSelector("#results.on", { timeout: 5000 }).catch(() => problems.push(`${where}: no results table`));
  await page.clock.runFor(1500);
  await wait(1500);   // the sheet slides in on a CSS transition, which runs on real time
  check((await page.locator("#resBody tr.row").count()) === 15, `${where}: results table has ${await page.locator("#resBody tr.row").count()} rows`);
  // the sidebar shows this run's 15-pick scores and the models line, not the visitor live board
  const side = (await page.locator("#results .res-side").innerText()).replace(/\s+/g, " ");
  const head = (await page.locator("#score").innerText()).replace(/\s+/g, " ");
  const scores = head.match(/\d+\/15/g) || [];
  check(!/be the first to play|live board|board offline|visitors?\b/i.test(side), `${where}: the presenter sidebar shows the live board: "${side}"`);
  check(scores.length === 3 && scores.every((x) => side.includes(x)) && /Both AIs are the same free, open-source model/.test(side),
    `${where}: the presenter sidebar lacks the scores ${scores} or the models line: "${side}"`);
  const you10 = (await page.locator("#resBody tr.row").nth(9).locator("td").nth(1).textContent()).trim();
  check(/^All-in \d+$/.test(you10), `${where}: pick 10's "You" cell reads "${you10}", expected "All-in N"`);
  const again = page.locator("#againBtn"), exit = page.locator("#exitPresBtn");
  check(await again.isVisible() && (await again.textContent()).trim() === "Start over", `${where}: no "Start over" button`);
  check((await exit.count()) === 1 && (await exit.isVisible()) && (await exit.textContent()).trim() === "Exit presenter", `${where}: no "Exit presenter" button`);
  check(/^Presenter$/.test(await pipsText(page)), `${where}: header reads "${await pipsText(page)}"`);
  const issues = await presenterLayout(page);
  check(!issues.length, `${where}: layout: ${issues.join("; ")}`);
  await page.screenshot({ path: path.join(shots, `${tag}-presenter-end.png`) });
  // results never time out in presenter mode
  await page.evaluate(() => { window.__poker.state.lastInput = 0; });
  await page.clock.runFor(60000);
  check((await page.evaluate(() => window.__poker.state.mode)) === "results", `${where}: the results timed out`);
  // nothing recorded
  check(!posted.length, `${where}: results were posted (${posted.join(", ")})`);
  check(fileSize(results) === sizeBefore, `${where}: the poker results file changed (${sizeBefore} -> ${fileSize(results)} bytes)`);
  const boardAfter = await pokerBoard(port);
  check(JSON.stringify(boardAfter) === JSON.stringify(boardBefore), `${where}: the live board changed: ${JSON.stringify(boardBefore)} -> ${JSON.stringify(boardAfter)}`);
  if (viaButton) {
    // "Exit presenter" goes back to the visitor attract screen
    await exit.click();
    await backToNormal(page, `${where} "Exit presenter"`);
    return;
  }
  // "Start over" plays the picks again from pick 1; Shift+Alt+P then leaves mid-pick
  await again.click();
  await page.waitForFunction(() => window.__poker.state.mode === "play" && !!document.querySelector("#chips .chip:not(:disabled)"), null, { timeout: 5000 })
    .catch(() => problems.push(`${where}: "Start over" did not deal pick 1`));
  check((await pipsText(page)) === "Presenter · Pick 1 of 15" && (await presenterOn(page)), `${where}: after "Start over" the header reads "${await pipsText(page)}"`);
  await page.keyboard.press("Shift+Alt+KeyP");
  await backToNormal(page, `${where} Shift+Alt+P`);
}

// Out of presenter mode: the visitor attract screen, no tag, switch off, no #presenter in the URL,
// and the visitor quiz on the next tap.
async function backToNormal(page, where) {
  const ok = await page.waitForFunction(() => window.__poker.state.mode === "attract" && !window.__poker.state.presenter, null, { timeout: 5000 })
    .then(() => true, () => false);
  check(ok, `${where}: not back to attract (${JSON.stringify(await page.evaluate(() => ({ mode: window.__poker.state.mode, presenter: window.__poker.state.presenter })))})`);
  if (!ok) return;
  check(await page.locator("#attract").isVisible() && !(await page.locator("#results.on").count()), `${where}: attract not shown`);
  check(!(await page.locator("#presTag").isVisible()), `${where}: presenter tag still shown`);
  check((await page.locator("#presSwitch").getAttribute("aria-checked")) === "false", `${where}: the switch still shows on`);
  check(!page.url().includes("#presenter"), `${where}: the URL still has #presenter`);
  await page.mouse.click(page.viewportSize().width / 2, page.viewportSize().height / 2);
  await page.waitForFunction(() => window.__poker.state.mode === "play" && !!document.querySelector("#chips .chip:not(:disabled)"), null, { timeout: 5000 })
    .catch(() => problems.push(`${where}: a tap after exit did not start the visitor quiz`));
  check(!(await presenterOn(page)) && !/Presenter/.test(await pipsText(page)), `${where}: the visitor quiz after exit reads "${await pipsText(page)}"`);
  await visitorQuizAfterExit(page, where);
}

// The visitor quiz after presenter mode is the normal one: a plain Next button, and the
// end posts the 3 visitor answers once, none of them a presenter spot.
async function visitorQuizAfterExit(page, where) {
  const origin = new URL(page.url()).origin;
  const presenterIds = new Set((await (await fetch(`${origin}/api/poker/deal?presenter=1`)).json()).spots.map((s) => s.id));
  const posts = [];
  const onReq = (r) => { if (r.method() === "POST" && r.url().includes("/api/poker/results")) posts.push(r.postDataJSON()); };
  page.on("request", onReq);
  for (let k = 0; k < 3; k++) {
    const ok = await page.waitForFunction(() => window.__poker.state.mode === "play" && !!document.querySelector("#chips .chip:not(:disabled)"), null, { timeout: 5000 })
      .then(() => true, () => false);
    if (!ok) { problems.push(`${where}: visitor spot ${k + 1} did not come up`); break; }
    check(!(await presenterOn(page)), `${where}: visitor spot ${k + 1} is in presenter mode`);
    await page.locator("#chips .chip:not(:disabled)").first().click();
    await page.waitForFunction(() => window.__poker.state.phase === "verdict", null, { timeout: 5000 }).catch(() => problems.push(`${where}: no reveal on visitor spot ${k + 1}`));
    for (let t = 0; t < 80 && (await page.evaluate(() => window.__poker.state.phase)) !== "done"; t++) await page.clock.runFor(250);
    const cta = page.locator("#ctas .cta");
    check((await cta.count()) === 1 && !(await page.locator("#ctas .cta.timed").count()), `${where}: visitor spot ${k + 1} has no plain Next button`);
    if (!(await cta.count())) break;
    await cta.click();
  }
  await page.waitForSelector("#tally.on", { timeout: 5000 }).catch(() => problems.push(`${where}: no tally after the visitor quiz`));
  await wait(500);
  page.off("request", onReq);
  check(posts.length === 1, `${where}: the visitor quiz sent ${posts.length} results posts`);
  const answers = (posts[0] && posts[0].answers) || [];
  check(answers.length === 3 && answers.every((a) => !presenterIds.has(a.spot_id)), `${where}: the visitor post holds ${JSON.stringify(answers)}`);
}

async function presenterChecks(browser, port, results, tag, w, h, shots, viaButton) {
  // the gear's switch turns it on (it idles out like a visitor's quiz: see boothChecks)
  let where = `${tag} presenter (toggle)`;
  let page = await presenterPage(browser, w, h, tag, `http://127.0.0.1:${port}/poker.html`);
  if (await enterByToggle(page, where)) {
    await page.waitForFunction(() => window.__poker.state.presenter && window.__poker.state.mode === "play", null, { timeout: 5000 })
      .catch(() => problems.push(`${where}: the switch did not start presenter mode`));
    check(await page.locator("#presTag").isVisible(), `${where}: no presenter tag`);
    check((await page.locator("#presSwitch").getAttribute("aria-checked")) === "true", `${where}: the switch does not show on`);
    check(/Presenter · Pick 1 of 15/.test(await pipsText(page)), `${where}: header reads "${await pipsText(page)}"`);
  }
  await page.close();
  // the #presenter hash: the 15 picks, the tally and the results, never timing out
  where = `${tag} presenter (#presenter)`;
  page = await presenterPage(browser, w, h, tag, "about:blank");
  const deals = [], posted = [];
  page.on("response", async (r) => { if (r.url().includes("/api/poker/deal?presenter=1")) deals.push(await r.json()); });
  page.on("request", (r) => { if (r.method() === "POST" && r.url().includes("/api/poker/results")) posted.push(r.url()); });
  const boardBefore = await pokerBoard(port), sizeBefore = fileSize(results);
  await page.goto(`http://127.0.0.1:${port}/poker.html#presenter`);
  await page.waitForFunction(() => window.__poker.state.presenter && window.__poker.state.mode === "play", null, { timeout: 5000 })
    .catch(() => problems.push(`${where}: the page did not start in presenter mode`));
  check(/Presenter · Pick 1 of 15/.test(await pipsText(page)), `${where}: header reads "${await pipsText(page)}"`);
  const issues = await presenterLayout(page);
  check(!issues.length, `${where}: layout: ${issues.join("; ")}`);
  if (deals.length !== 1) problems.push(`${where}: ${deals.length} presenter deals fetched`);
  else if (await playPicks(page, deals[0], tag, shots)) await presenterEnd(page, port, results, sizeBefore, boardBefore, posted, tag, shots, viaButton);
  await page.close();
  // the gear switch turns it off mid-pick
  where = `${tag} presenter (#presenter) switch off`;
  page = await presenterPage(browser, w, h, tag, `http://127.0.0.1:${port}/poker.html#presenter`);
  await page.waitForFunction(() => window.__poker.state.presenter && window.__poker.state.mode === "play", null, { timeout: 5000 })
    .catch(() => problems.push(`${where}: the page did not start in presenter mode`));
  await page.locator("#gearBtn").click();
  await wait(300);
  check((await page.locator("#presSwitch").getAttribute("aria-checked")) === "true", `${where}: the switch shows off in presenter mode`);
  await page.locator("#presSwitch").click();
  await backToNormal(page, where);
  await page.close();
  // connection lost mid-pick: back to the visitor attract screen, with #presenter gone from the URL
  // (else a reload would silently re-enter presenter mode). Own page with no error listeners: the
  // aborted reveal is the point.
  where = `${tag} presenter connection lost`;
  page = await browser.newPage({ viewport: { width: w, height: h } });
  await page.goto(`http://127.0.0.1:${port}/poker.html#presenter`);
  await page.waitForFunction(() => window.__poker.state.presenter && window.__poker.state.mode === "play" && !!document.querySelector("#chips .chip:not(:disabled)"), null, { timeout: 5000 })
    .catch(() => problems.push(`${where}: the page did not start in presenter mode`));
  await page.route("**/api/poker/reveal", (r) => r.abort());
  await page.locator("#chips .chip:not(:disabled)").first().click();
  await lostThenAttract(page, where, false);
  const st = await page.evaluate(() => ({ presenter: window.__poker.state.presenter, hash: location.hash }));
  check(!st.presenter && st.hash === "", `${where}: after the fallback presenter=${st.presenter}, hash "${st.hash}"`);
  check(!(await page.locator("#presTag").isVisible()), `${where}: presenter tag still shown`);
  await page.close();
}

// ---------- booth robustness: double taps, the tally, idle ----------

const playing = () => window.__poker.state.mode === "play" && !!document.querySelector("#chips .chip:not(:disabled)");

// Answer the spot on screen and run its reveal to the end; returns the Next button's box.
async function answerAndReveal(page, where) {
  await page.waitForFunction(playing, null, { timeout: 5000 }).catch(() => problems.push(`${where}: the spot did not come up`));
  await page.locator("#chips .chip:not(:disabled)").first().click();
  await page.waitForFunction(() => window.__poker.state.phase === "verdict", null, { timeout: 5000 }).catch(() => problems.push(`${where}: no reveal`));
  for (let t = 0; t < 80 && (await page.evaluate(() => window.__poker.state.phase)) !== "done"; t++) await page.clock.runFor(250);
  return page.locator("#ctas .cta").boundingBox();
}

// Attract: a dimmed sample spot loops behind the headline (hole cards dealt, the board
// flipping on a timer), clear of the headline's text and the live board, and the live board
// sits near the bottom with no big empty band under it.
async function attractChecks(browser, port, tag, w, h) {
  const where = `${tag} attract`;
  const page = await browser.newPage({ viewport: { width: w, height: h } });
  page.on("pageerror", (e) => problems.push(`${where} pageerror: ${e.message}`));
  await page.goto(`http://127.0.0.1:${port}/poker.html`);
  await page.waitForSelector("#attract:not(.hide)", { timeout: 5000 });
  await wait(2000);
  const look = () => page.evaluate(() => {
    const vis = (el) => !!el && getComputedStyle(el).display !== "none" && el.getBoundingClientRect().width > 0;
    const op = (el) => { let o = 1; for (let e = el; e && e.id !== "canvas"; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity); return o; };
    const cards = (sel) => [...document.querySelectorAll(sel + " .card")].filter(vis);
    return {
      you: cards("#youCards").length, youUp: cards("#youCards").filter((c) => !c.classList.contains("down")).length,
      opp: cards("#oppCards").length,
      board: cards("#boardCards").length, boardUp: cards("#boardCards").filter((c) => !c.classList.contains("down")).length,
      dim: Math.max(...["#youCards", "#boardCards", "#oppCards"].map((s) => op(document.querySelector(s)))),
    };
  });
  const seen = new Set();
  let first = await look();
  check(first.you === 2 && first.youUp === 2, `${where}: no dealt hole cards for the sample spot (${JSON.stringify(first)})`);
  check(first.opp === 2, `${where}: the sample opponent has ${first.opp} cards`);
  check(first.board === 5, `${where}: the sample board has ${first.board} cards`);
  check(first.dim <= 0.6, `${where}: the sample spot is not dimmed (opacity ${first.dim})`);
  seen.add(first.boardUp);
  for (let k = 0; k < 12; k++) { await wait(700); seen.add((await look()).boardUp); }
  check(seen.size >= 2, `${where}: the board did not flip over 8s (face-up counts seen: ${[...seen].join(",")})`);
  await page.screenshot({ path: path.join(OUT, `${tag}-1-attract-sample.png`) });
  const geo = await page.evaluate(() => {
    const R = (sel) => document.querySelector(sel).getBoundingClientRect();
    const scale = R("#canvas").height / 1080;
    const hit = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
    const board = R("#attractBoard"), canvasR = R("#canvas");
    return {
      gap: (canvasR.bottom - board.bottom) / scale,
      youOverBoard: hit(R("#youCards"), board),
      headOverBoard: hit(R("#attract .call"), board),
    };
  });
  check(geo.gap <= 120, `${where}: ${Math.round(geo.gap)}px empty under the live board`);
  check(!geo.youOverBoard, `${where}: the sample hole cards sit under the live board`);
  check(!geo.headOverBoard, `${where}: the headline runs into the live board`);
  // a tap starts the quiz and the sample is gone: the visitor's cards are the dealt spot's
  await page.mouse.click(w / 2, h / 2);
  await page.waitForFunction(() => window.__poker.state.mode === "play" && !!document.querySelector("#chips .chip:not(:disabled)"), null, { timeout: 15000 })
    .catch(() => problems.push(`${where}: a tap did not start the quiz`));
  await wait(3000);
  const after = await page.evaluate(() => ({ board: [...document.querySelectorAll("#boardCards .card.down")].length, opp: document.querySelectorAll("#oppCards .card").length }));
  check(after.board === 0 && after.opp === 2, `${where}: the sample loop kept running into the quiz (${JSON.stringify(after)})`);
  await page.close();
}

// Chip results in words; the visitor's hand is never named in words (the cards say it).
async function handChecks(browser, port, tag, w, h) {
  const where = `${tag} chip words`;
  const page = await browser.newPage({ viewport: { width: w, height: h } });
  page.on("pageerror", (e) => problems.push(`${where} pageerror: ${e.message}`));
  await page.goto(`http://127.0.0.1:${port}/poker.html`);
  await page.waitForSelector("#attract:not(.hide)", { timeout: 5000 });
  check(!(await page.evaluate(() => "handName" in window.__poker)), `${where}: the page still names the visitor's hand in words`);
  // chip results: "1 chip", never "1 chips"
  const chips = await page.evaluate(() => [1, -1, 108, -200, 0].map((n) => window.__poker.chipsText(n)));
  check(chips.join("|") === "won 1 chip|lost 1 chip|won 108 chips|lost 200 chips|broke even", `${where}: chip results read ${JSON.stringify(chips)}`);
  await page.close();
}

// A tap during the reveal jumps to its last step (like blackjack's fast-forward), with no hint on
// screen; after it, as after a reveal left to run, Next waits for a tap.
async function skipChecks(browser, port, tag, w, h) {
  const where = `${tag} tap to skip`;
  const page = await browser.newPage({ viewport: { width: w, height: h } });
  page.on("pageerror", (e) => problems.push(`${where} pageerror: ${e.message}`));
  await page.goto(`http://127.0.0.1:${port}/poker.html`);
  await page.waitForSelector("#attract:not(.hide)", { timeout: 5000 });
  await page.mouse.click(w / 2, h / 2);
  const answer = async () => {
    await page.waitForFunction(() => window.__poker.state.mode === "play" && !!document.querySelector("#chips .chip:not(:disabled)"), null, { timeout: 15000 });
    await wait(500);
    await page.locator("#chips .chip:not(:disabled)").first().click();
    await page.waitForFunction(() => window.__poker.state.phase === "verdict", null, { timeout: 5000 });
  };
  // spot 1: tapped mid-reveal
  await answer();
  const hint = page.locator("#tapnote");
  check(!(await hint.isVisible()) && !/tap to speed up|tap anywhere/i.test(await page.locator("#canvas").innerText()), `${where}: a tap hint shows during the reveal`);
  await page.screenshot({ path: path.join(OUT, `${tag}-skip-hint.png`) });
  const t0 = Date.now();
  await page.mouse.click(w * 0.5, h * 0.12);
  await page.waitForFunction(() => window.__poker.state.phase === "done", null, { timeout: 2500 })
    .catch(() => problems.push(`${where}: a tap did not jump to the end of the reveal`));
  check(Date.now() - t0 < 1500, `${where}: the skipped reveal still took ${Date.now() - t0} ms`);
  check(await page.locator("#coachedWhy.on").count() && (await page.locator("#oppName").textContent()).trim() !== "Opponent", `${where}: the skipped reveal is missing its last step`);
  check(!(await hint.isVisible()), `${where}: the hint stayed up after the reveal`);
  await page.waitForSelector("#ctas .cta.next", { timeout: 3000 }).catch(() => problems.push(`${where}: no Next button after a skipped reveal`));
  check(!(await page.locator("#ctas .cta.timed").count()), `${where}: Next counts down after a skip`);
  await wait(8000);
  check((await page.evaluate(() => window.__poker.state.played.length)) === 1 && (await page.evaluate(() => window.__poker.state.phase)) === "done", `${where}: a skipped spot moved on without Next`);
  // spot 2: left to run
  await page.locator("#ctas .cta.next").click();
  await answer();
  await page.waitForSelector("#ctas .cta.next", { timeout: 15000 }).catch(() => problems.push(`${where}: no Next button after an untouched reveal`));
  check(!(await page.locator("#ctas .cta.timed").count()), `${where}: Next counts down after a full reveal`);
  // spot 3: a double tap to hurry skips this reveal and stays on this spot
  await page.locator("#ctas .cta.next").click();
  await answer();
  const before = await page.evaluate(() => window.__poker.state.played.length);
  await page.mouse.click(w * 0.5, h * 0.12);
  await wait(150);
  await page.mouse.click(w * 0.5, h * 0.12);
  await wait(1200);
  const after = await page.evaluate(() => ({ mode: window.__poker.state.mode, phase: window.__poker.state.phase, played: window.__poker.state.played.length }));
  check(after.mode !== "tally" && after.phase === "done" && after.played === before,
    `${where}: a double tap during the reveal left ${JSON.stringify(after)} (played was ${before})`);
  await page.screenshot({ path: path.join(OUT, `${tag}-skip-doubletap.png`) });
  await page.close();
}

async function boothChecks(browser, port, tag, w, h) {
  // a double tap on "Next spot": the second tap lands where Raise now is, and must not answer the new spot
  let where = `${tag} double tap on Next`;
  let page = await presenterPage(browser, w, h, tag, `http://127.0.0.1:${port}/poker.html`);
  const reveals = [], posts = [];
  page.on("request", (r) => {
    if (r.method() !== "POST") return;
    if (r.url().includes("/api/poker/reveal")) reveals.push(r.postDataJSON());
    if (r.url().includes("/api/poker/results")) posts.push(r.postDataJSON());
  });
  await page.waitForSelector("#attract:not(.hide)", { timeout: 5000 });
  await page.mouse.click(w / 2, h / 2);
  await page.waitForFunction(playing, null, { timeout: 5000 }).catch(() => problems.push(`${where}: the quiz did not start`));
  const raise = await page.locator('#chips .chip[data-btn="raise"]').boundingBox();
  const next = await answerAndReveal(page, where);
  if (raise && next) {
    const n0 = reveals.length;
    await page.mouse.click(next.x + 60, next.y + next.height / 2);
    await wait(100);
    await page.mouse.click(raise.x + raise.width / 2, raise.y + raise.height / 2);
    await wait(500);
    const st = await page.evaluate(() => ({ mode: window.__poker.state.mode, phase: window.__poker.state.phase }));
    check(st.mode === "play" && reveals.length === n0, `${where}: the second tap answered spot 2 (${JSON.stringify(st)}, reveal posts ${JSON.stringify(reveals.slice(n0))})`);
  } else problems.push(`${where}: no Raise or Next button to tap`);
  // the tally: the last spot's chips are gone, not floating above the overlay
  where = `${tag} visitor tally`;
  for (let k = 1; k < 3; k++) {
    await answerAndReveal(page, `${where} spot ${k + 1}`);
    await page.locator("#ctas .cta").click();
  }
  await page.waitForSelector("#tally.on", { timeout: 5000 }).catch(() => problems.push(`${where}: no tally`));
  await page.clock.runFor(3000);
  check(!(await page.locator("#chips").isVisible()), `${where}: the chips show on the tally`);
  await page.close();

  // walked away mid-quiz: once the clock passes the 2-minute idle limit, back to attract, nothing posted
  where = `${tag} visitor idle mid-quiz`;
  page = await presenterPage(browser, w, h, tag, `http://127.0.0.1:${port}/poker.html`);
  const idlePosts = [];
  page.on("request", (r) => { if (r.method() === "POST" && r.url().includes("/api/poker/results")) idlePosts.push(r.url()); });
  await page.waitForSelector("#attract:not(.hide)", { timeout: 5000 });
  await page.mouse.click(w / 2, h / 2);
  await answerAndReveal(page, `${where} spot 1`);
  await page.locator("#ctas .cta").click();
  await page.waitForFunction(playing, null, { timeout: 5000 }).catch(() => problems.push(`${where}: spot 2 did not come up`));
  await page.clock.runFor(121000);
  await wait(300);
  check((await page.evaluate(() => window.__poker.state.mode)) === "attract" && (await page.locator("#attract").isVisible()), `${where}: not back to attract after 121s`);
  check(!idlePosts.length, `${where}: the abandoned quiz was posted`);
  await page.close();

  // presenter mode under the same fast-forward: never idles out, on a pick or after its reveal
  where = `${tag} presenter idle`;
  page = await presenterPage(browser, w, h, tag, `http://127.0.0.1:${port}/poker.html#presenter`);
  await page.waitForFunction(playing, null, { timeout: 5000 }).catch(() => problems.push(`${where}: presenter mode did not start`));
  await page.clock.runFor(121000);
  let st = await page.evaluate(() => ({ mode: window.__poker.state.mode, presenter: window.__poker.state.presenter }));
  check(st.mode === "play" && st.presenter && (await pipsText(page)) === "Presenter · Pick 1 of 15", `${where}: pick 1 left alone for 121s went to ${JSON.stringify(st)}`);
  await answerAndReveal(page, where);
  await page.clock.runFor(121000);
  st = await page.evaluate(() => ({ mode: window.__poker.state.mode, phase: window.__poker.state.phase, presenter: window.__poker.state.presenter }));
  check(st.mode === "reveal" && st.phase === "done" && st.presenter, `${where}: pick 1's reveal left alone for 121s went to ${JSON.stringify(st)}`);
  await page.close();

  // the gear, by touch: a visitor's tap opens nothing; held 1.5 s, the settings open
  where = `${tag} gear by touch`;
  page = await presenterPage(browser, w, h, tag, `http://127.0.0.1:${port}/poker.html`, { hasTouch: true });
  await page.waitForSelector("#attract:not(.hide)", { timeout: 5000 });
  await gearTouch(page, 100);
  await wait(400);
  check(!(await page.locator("#settings.on").count()) && (await page.evaluate(() => window.__poker.state.mode)) === "attract", `${where}: a tap on the gear opened the settings or started a quiz`);
  await gearTouch(page, 1700);
  await wait(400);
  check(await page.locator("#settings.on").isVisible(), `${where}: holding the gear for 1.7s did not open the settings`);
  await page.close();

  // presenter mode from the gear's switch is not left on: after the idle limit, back to the visitor attract screen
  where = `${tag} gear presenter idle`;
  page = await presenterPage(browser, w, h, tag, `http://127.0.0.1:${port}/poker.html`);
  await enterByToggle(page, where);
  await page.waitForFunction(playing, null, { timeout: 5000 }).catch(() => problems.push(`${where}: presenter mode did not start`));
  await page.clock.runFor(121000);
  await wait(300);
  st = await page.evaluate(() => ({ mode: window.__poker.state.mode, presenter: window.__poker.state.presenter }));
  check(st.mode === "attract" && !st.presenter && !(await page.locator("#presTag").isVisible()), `${where}: 121s left alone went to ${JSON.stringify(st)}`);
  await page.close();
}

async function run() {
  const { proc, port, data, results } = await startServer();
  const browser = await playwright.chromium.launch({ channel: "chrome", headless: true });
  try {
    for (const [w, h] of SIZES) {
      if (!ONLY || ONLY === "presenter") await presenterChecks(browser, port, results, `${w}x${h}`, w, h, SHOTS, w >= 1920);
      if (!ONLY || ONLY === "booth") await boothChecks(browser, port, `${w}x${h}`, w, h);
      if (!ONLY || ONLY === "attract") await attractChecks(browser, port, `${w}x${h}`, w, h);
      if ((!ONLY && w === SIZES[0][0]) || ONLY === "skip") await skipChecks(browser, port, `${w}x${h}`, w, h);
      if ((!ONLY && w === SIZES[0][0]) || ONLY === "hand") await handChecks(browser, port, `${w}x${h}`, w, h);
      if (ONLY) continue;
      const tag = `${w}x${h}`;
      const page = await browser.newPage({ viewport: { width: w, height: h } });
      let serverFaults = false;   // while the test breaks the server on purpose, its errors are expected
      page.on("pageerror", (e) => problems.push(`${tag} pageerror: ${e.message}`));
      page.on("console", (m) => { if (m.type() === "error" && !serverFaults) problems.push(`${tag} console: ${m.text()}`); });
      page.on("response", (r) => { if (r.status() >= 400 && !serverFaults) problems.push(`${tag} console: ${r.status()} ${r.url()}`); });

      // attract: the call to play and the live poker board
      await page.goto(`http://127.0.0.1:${port}/poker.html`);
      await page.waitForSelector("#attract:not(.hide)", { timeout: 5000 });
      await wait(1500);
      await page.screenshot({ path: path.join(OUT, `${tag}-1-attract.png`) });
      check((await page.title()) === "Beat the AI: Poker", `${tag}: page title is "${await page.title()}"`);
      check(await page.locator("#attract h1").isVisible(), `${tag}: attract headline not shown`);
      check(await page.locator("#attractBoard").isVisible(), `${tag}: attract board not shown`);
      // the same tidy board as blackjack: a centred title, the columns, one short foot line
      const pb = await page.evaluate(() => {
        const box = document.querySelector("#attractBoard"), R = (e) => e.getBoundingClientRect();
        const span = (e) => { const r = document.createRange(); r.selectNodeContents(e); const q = r.getBoundingClientRect(); return (q.left + q.right) / 2; };
        const b = R(box), scale = R(document.querySelector("#canvas")).height / 1080, mid = (b.left + b.right) / 2;
        const t = box.querySelector(".title"), f = box.querySelector(".foot");
        const fv = f.offsetParent !== null;
        return { title: t.textContent.trim(), tOff: Math.abs(span(t) - mid) / scale, foot: fv ? f.innerText.trim() : null, fOff: fv ? Math.abs(span(f) - mid) / scale : 0, fH: fv ? R(f).height / scale : 0,
          note: box.innerText.includes(document.querySelector(".note").textContent.trim()), zero: box.classList.contains("zero") };
      });
      check(pb.title === "Who reads the opponent best?", `${tag}: attract board title reads "${pb.title}"`);
      check(pb.tOff <= 3, `${tag}: attract board title is not centred`);
      check(!pb.note, `${tag}: attract board repeats the intro copy`);
      if (pb.zero) check(pb.foot === null, `${tag}: an empty attract board shows a foot ("${pb.foot}")`);
      else check(/^% of spots read right · \d+ visitors?$/.test(pb.foot || "") && pb.fOff <= 3 && pb.fH <= 40, `${tag}: attract board foot reads "${pb.foot}" (${Math.round(pb.fOff)}px off centre, ${Math.round(pb.fH)}px tall)`);
      const html = await page.content();
      check(!/tools_memory/.test(html), `${tag}: the page says "tools_memory"`);

      // a visitor quiz: 3 spots
      const reveals = [], posted = [];
      page.on("request", (r) => {
        if (r.url().endsWith("/api/poker/reveal")) reveals.push(r.postDataJSON());
        if (r.url().endsWith("/api/poker/results")) posted.push(r.postDataJSON());
      });
      const boardBefore = await pokerBoard(port);
      await page.mouse.click(w / 2, h / 2);
      const seen = [];
      for (let k = 0; k < 3; k++) {
        await page.waitForFunction(() => window.__poker.state.mode === "play" && !!document.querySelector("#chips .chip:not(:disabled)"), null, { timeout: 15000 });
        await wait(900);
        const spot = await spotOnScreen(page, data);
        if (!spot) { problems.push(`${tag}: spot ${k + 1}: the visitor's cards match no dealt spot`); break; }
        seen.push(spot.bot);
        if (k === 0) await page.screenshot({ path: path.join(OUT, `${tag}-2-spot.png`) });
        const where = `${tag} spot ${k + 1} (${spot.bot})`;
        await beforeAnswer(page, spot, where, reveals, k);
        if (k === 0) await drawerChecks(page, spot, where, reveals, k);
        await watchPhases(page);
        await page.locator(`#chips .chip[data-btn="${PRESS[spot.bot]}"]`).click();
        await wait(300);
        await afterAnswer(page, spot, PRESS[spot.bot], where, reveals, k);
        if (spot.bot === "calling_station") {
          await page.screenshot({ path: path.join(OUT, `${tag}-3-reveal-done.png`) });
          await readReasoning(page, spot, where);
        } else {
          const issues = await layoutProblems(page);
          check(!issues.length, `${where}: layout: ${issues.join("; ")}`);
          await page.locator("#ctas .cta").click();
        }
      }
      check(seen.slice().sort().join() === "calling_station,maniac,rock", `${tag}: the quiz dealt ${seen}`);

      // the tally, then the results table
      await page.waitForSelector("#tally.on", { timeout: 5000 });
      const played = seen.map((bot) => data.spots.find((s) => s.bot === bot));
      const score = { you: 0, plain: 0, coached: 0 };
      for (const s of played) {
        if (s.buttons[PRESS[s.bot]].right) score.you++;
        for (const k of ["plain", "coached"]) if (s.seats[k].right) score[k]++;
      }
      await page.waitForFunction(() => document.querySelectorAll("#tallyRow .who.on").length === 3, null, { timeout: 5000 });
      await wait(300);
      const tally = await page.$$eval("#tallyRow .who", (els) => els.map((e) => [e.dataset.k, e.querySelector("i").textContent]));
      check(JSON.stringify(tally) === JSON.stringify([["you", String(score.you)], ["plain", String(score.plain)], ["coached", String(score.coached)]]),
        `${tag}: tally shows ${JSON.stringify(tally)}, expected ${JSON.stringify(score)}`);
      // the tally waits for its button
      await wait(7000);
      check((await page.evaluate(() => window.__poker.state.mode)) === "tally" && !(await page.locator("#ctas .cta.timed").count()), `${tag}: the tally moved on without its button, or counts down`);
      await page.locator("#ctas .cta").click();
      await page.waitForSelector("#results.on", { timeout: 10000 });
      await wait(900);
      check(posted.length === 1 && JSON.stringify(posted[0].answers) === JSON.stringify(reveals.map((r) => ({ spot_id: r.spot_id, button: r.button }))),
        `${tag}: results posted ${JSON.stringify(posted)}`);
      const rows = await page.$$eval("#resBody tr.row", (els) => els.map((e) => [...e.children].map((td) => td.textContent.trim())));
      check(rows.length === 3, `${tag}: results table has ${rows.length} rows`);
      const side = (await page.locator("#results .res-side").innerText()).replace(/\s+/g, " ");
      check(/Who reads the opponent best/.test(side) && /% of spots read right · \d+ visitors?/.test(side), `${tag}: the visitor results sidebar lacks the live board: "${side}"`);
      played.forEach((s, i) => {
        const r = rows[i] || [], label = chipLabel(s.view, s.buttons[PRESS[s.bot]], PRESS[s.bot]);
        check((r[1] || "").startsWith(label), `${tag}: results row ${i + 1} "You" reads "${r[1]}"`);
        for (const [col, k] of [[2, "plain"], [3, "coached"]]) {
          const e = s.seats[k];
          check(e.no_move ? /no move/i.test(r[col]) : (r[col] || "").startsWith(moveLabel(s.view, e.action)), `${tag}: results row ${i + 1} ${k} reads "${r[col]}"`);
        }
        check(r[4] === s.reveal.name, `${tag}: results row ${i + 1} opponent reads "${r[4]}"`);
      });
      check(!/tools_memory/.test(await page.content()), `${tag}: the results say "tools_memory"`);
      await page.screenshot({ path: path.join(OUT, `${tag}-4-results.png`) });
      // a row opens to each AI's reasoning, the Coached notes and self-check reply
      let overflowed = 0;
      for (let i = 0; i < 3; i++) {
        const s = played[i];
        await page.locator("#resBody tr.row").nth(i).click();
        await wait(600);
        const det = page.locator("#resBody tr.detail").nth(i);
        check(await det.evaluate((e) => e.classList.contains("open")), `${tag}: results row ${i + 1} did not open`);
        // each AI box: the short why, its full reply behind a closed "Show reasoning"
        for (const [k, name] of [["plain", "Plain AI said"], ["coached", "Coached AI said"]]) {
          const box = det.locator(".why").filter({ hasText: name });
          const sum = ((await box.locator(".txt.short").textContent().catch(() => "")) || "").trim();
          check(sum === s.seats[k].why, `${tag}: results row ${i + 1} ${k} summary reads "${sum}", expected "${s.seats[k].why}"`);
          check(!(await box.locator(".long").isVisible()) && (await box.locator(".more").textContent()).trim() === "Show reasoning", `${tag}: results row ${i + 1} ${k} reasoning is not behind a closed "Show reasoning"`);
        }
        await det.locator(".more").evaluateAll((els) => els.forEach((b) => b.click()));
        check((await det.locator(".more").allTextContents()).every((x) => x.trim() === "Hide reasoning"), `${tag}: results row ${i + 1}: an opened box does not offer "Hide reasoning"`);
        const t = (await det.textContent()).replace(/\s+/g, " ");
        const flat = (x) => x.replace(/\s+/g, " ").trim();
        check(t.includes("Plain AI said") && t.includes("Coached AI said"), `${tag}: results row ${i + 1} lacks the AI reasoning boxes`);
        for (const k of ["plain", "coached"]) if (s.seats[k].reasoning) check(t.includes(flat(s.seats[k].reasoning)), `${tag}: results row ${i + 1} lacks the ${k} reasoning`);
        for (const note of s.seats.coached.notes) check(t.includes(flat(note)), `${tag}: results row ${i + 1} lacks the Coached note "${note}"`);
        if (s.seats.coached.recheck) check(/self-check reply/i.test(t) && t.includes(flat(s.seats.coached.recheck)), `${tag}: results row ${i + 1} lacks the self-check reply`);
        check(t.includes(s.reason), `${tag}: results row ${i + 1} lacks the reason`);
        // the Coached box lists its notes before its reasoning, as the reveal does
        const coachedBox = det.locator(".why").filter({ hasText: "Coached AI said" });
        if (s.seats.coached.notes.length && s.seats.coached.reasoning) {
          const ct = (await coachedBox.textContent()).replace(/\s+/g, " ");
          check(ct.indexOf(flat(s.seats.coached.notes[0])) < ct.indexOf(flat(s.seats.coached.reasoning)), `${tag}: results row ${i + 1}: the Coached notes come after its reasoning`);
        }
        // a box with text below the fold says so, with the reveal's fade and "Scroll for more"
        for (const box of await det.locator(".why").all()) {
          const over = await box.evaluate((e) => e.scrollHeight - e.clientHeight > 4);
          if (!over) continue;
          overflowed++;
          await wait(400);
          const cue = await box.evaluate((e) => { const c = e.parentElement.querySelector(".pk-more"); return c ? { text: c.textContent.trim(), op: parseFloat(getComputedStyle(c).opacity) } : null; });
          check(cue && cue.text === "Scroll for more" && cue.op > 0.5, `${tag}: results row ${i + 1}: an overflowing box has no "Scroll for more" cue (${JSON.stringify(cue)})`);
          if (overflowed === 1) { await box.scrollIntoViewIfNeeded(); await page.screenshot({ path: path.join(OUT, `${tag}-5-results-cue.png`) }); }
          await box.evaluate((e) => { e.scrollTop = e.scrollHeight; });
          await wait(500);
          const gone = await box.evaluate((e) => parseFloat(getComputedStyle(e.parentElement.querySelector(".pk-more") || e).opacity));
          check(gone < 0.5, `${tag}: results row ${i + 1}: the cue stays after scrolling to the bottom (opacity ${gone})`);
        }
      }
      check(overflowed > 0, `${tag}: no results box overflowed, so the scroll cue went untested`);
      // the board counts the game
      const boardAfter = await pokerBoard(port);
      check(boardAfter.visitors === boardBefore.visitors + 1, `${tag}: board visitors ${boardBefore.visitors} -> ${boardAfter.visitors}`);
      const n = boardAfter.visitors;
      check((await page.locator("#plaqueN").textContent()).includes(String(n)), `${tag}: plaque reads "${await page.locator("#plaqueN").textContent()}", board has ${n} visitors`);

      // results left alone go back to attract; so does a quiz left mid-spot
      await page.evaluate(() => { window.__poker.state.lastInput = 0; });
      await page.waitForFunction(() => window.__poker.state.mode === "attract", null, { timeout: 3000 }).catch(() => problems.push(`${tag}: idle results did not go back to attract`));
      check(await page.locator("#attract").isVisible() && !(await page.locator("#results.on").count()), `${tag}: attract not shown after idle results`);
      await page.mouse.click(w / 2, h / 2);
      await page.waitForFunction(() => window.__poker.state.mode === "play", null, { timeout: 10000 });
      await page.evaluate(() => { window.__poker.state.lastInput = 0; });
      await page.waitForFunction(() => window.__poker.state.mode === "attract", null, { timeout: 3000 }).catch(() => problems.push(`${tag}: an idle quiz did not go back to attract`));
      check(!(await page.locator("#chips .chip:not(:disabled)").count()), `${tag}: buttons still live on the attract screen`);
      check((await pokerBoard(port)).visitors === n, `${tag}: an abandoned quiz was counted on the board`);

      // a server error mid-quiz says so briefly, then goes back to attract by itself
      serverFaults = true;
      await page.route("**/api/poker/reveal", (r) => r.fulfill({ status: 500, body: "boom" }));
      await page.mouse.click(w / 2, h / 2);
      await page.waitForFunction(() => window.__poker.state.mode === "play" && !!document.querySelector("#chips .chip:not(:disabled)"), null, { timeout: 10000 });
      await page.locator("#chips .chip:not(:disabled)").first().click();
      await lostThenAttract(page, `${tag}: a 500 on reveal`, false);
      await page.unroute("**/api/poker/reveal");
      // a deal that never answers times out, and a tap on the message goes straight back
      await page.route("**/api/poker/deal*", () => {});   // never fulfilled
      await page.mouse.click(w / 2, h / 2);
      await lostThenAttract(page, `${tag}: a hung deal`, true);
      await page.unroute("**/api/poker/deal*");
      check((await pokerBoard(port)).visitors === n, `${tag}: a quiz cut short by a server error was counted on the board`);
      // no poker data (503 on the deal): visitors are sent to blackjack; the fix for staff goes to the console
      const logged = [];
      page.on("console", (m) => logged.push(m.text()));
      await page.route("**/api/poker/deal*", (r) => r.fulfill({ status: 503, body: "no poker data" }));
      await page.mouse.click(w / 2, h / 2);
      await page.waitForSelector("#empty:not(.hide)", { timeout: 8000 }).catch(() => {});
      const empty = (await page.locator("#empty").innerText()).replace(/\s+/g, " ").trim();
      check(/Poker is warming up/i.test(empty) && /try Blackjack/i.test(empty), `${tag}: the no-data screen reads "${empty}"`);
      check(!/export_poker_demo_data|\.py\b/.test(empty) && !(await page.locator("#empty code").count()), `${tag}: the no-data screen shows a command to visitors: "${empty}"`);
      check(logged.some((t) => /scripts\/export_poker_demo_data\.py/.test(t)), `${tag}: the export command is not in the console (${JSON.stringify(logged)})`);
      const home = page.locator("#empty a");
      check((await home.count()) === 1 && new URL(await home.getAttribute("href"), page.url()).pathname === "/", `${tag}: the no-data screen has no link home`);
      await page.screenshot({ path: path.join(OUT, `${tag}-6-not-ready.png`) });
      if (await home.count()) {
        await home.click();
        await page.waitForURL((u) => !/poker\.html/.test(u.pathname), { timeout: 5000 }).catch(() => problems.push(`${tag}: the link on the no-data screen did not go home`));
      }
      await page.unroute("**/api/poker/deal*");
      serverFaults = false;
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
