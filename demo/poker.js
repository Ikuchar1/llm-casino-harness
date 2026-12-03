/* Showcase demo, poker: a spot quiz (docs/poker-demo-plan.md).
 *
 * A Visitor plays 3 spots, one recorded decision against each leak bot, in random order.
 * Each spot shows the visitor's cards, the board, the pot, the betting so far, what the bot
 * just did and one stat line about it; the bot's name stays hidden. The visitor answers
 * Fold, Call (Check) or Raise, and the same table then reveals, with no taps: the verdict
 * for all three seats and each AI's move, the bot's cards and the rest of the board, each
 * AI's chip result, and the bot's name and habit with the Coached AI's notes. After 3 spots:
 * the tally and the results table.
 *
 * The page never holds an answer before the visitor commits: /api/poker/deal sends only
 * what is on screen, and /api/poker/reveal is called after the press (scripts/demo_server.py).
 */
(function () {
  "use strict";

  var IDLE_MS = 30000;          // results -> attract
  var IDLE_GAME_MS = 120000;    // a quiz left mid-spot -> attract
  var BOARD_POLL_MS = 15000;
  var SEAT_NAME = { you: "You", plain: "Plain AI", coached: "Coached AI" };
  var SEAT_COLOR = { you: "var(--you)", plain: "var(--base)", coached: "var(--full)" };
  var ABORT = { abort: true };

  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  var canvas = $("#canvas");
  canvas.addEventListener("scroll", function () { canvas.scrollTop = 0; canvas.scrollLeft = 0; });
  var state = {
    mode: "loading",       // loading | attract | play | reveal | tally | results | lost | empty
    phase: null,           // in a spot: spot | asking | verdict | runout | chips | name | done; then summary
    board: null, online: false, presenter: false,
    revealing: false,      // a spot's reveal is running (a tap skips to its end)
    played: [],            // {spot, button, rv}: filled only after each press
    lastInput: Date.now(),
  };
  function setMode(m) { state.mode = m; canvas.dataset.mode = m; }

  // ---------- generations, waits ----------
  // Every async flow runs under a generation number; starting a new one rejects the old waits.
  var gen = 0, pending = [];
  function newFlow() {
    gen++;
    var old = pending; pending = [];
    old.forEach(function (p) { p.reject(ABORT); });
    endReveal();
    return gen;
  }
  function ck(g) { if (g !== gen) throw ABORT; }
  function sleep(ms, g) {
    if (skip.on) ms = 0;
    return new Promise(function (resolve, reject) {
      var entry = { reject: reject };
      function done() {
        pending = pending.filter(function (p) { return p !== entry; });
        if (g !== gen) reject(ABORT); else resolve();
      }
      var t = setTimeout(done, ms);
      entry.wake = function () { clearTimeout(t); done(); };
      pending.push(entry);
    });
  }

  // ---------- tap to skip the reveal ----------
  // While a spot's reveal runs, a tap (or Space/Enter) jumps to its last step: every wait
  // ends now, so the steps land at once, and the Next countdown that follows is shorter.
  // A second tap of a double tap lands after the skip: canvas taps can advance only SKIP_GRACE_MS later.
  var skip = { on: false, at: 0 }, SKIP_GRACE_MS = 600;
  function startReveal() {
    state.revealing = true; skip.on = false;
    var note = $("#tapnote");
    note.textContent = "tap to speed up"; note.classList.remove("hide");
  }
  function endReveal() {
    var skipped = skip.on;
    state.revealing = false; skip.on = false;
    var note = document.getElementById("tapnote");
    if (note) note.classList.add("hide");
    return skipped;
  }
  function skipReveal() {
    if (!state.revealing || skip.on) return;
    skip.on = true; skip.at = Date.now();
    $("#tapnote").classList.add("hide");
    pending.slice().forEach(function (p) { if (p.wake) p.wake(); });
  }

  // ---------- scaling ----------
  function fit() {
    var scale = Math.min(window.innerWidth / 1920, window.innerHeight / 1080);
    canvas.style.transform = "translate(-50%,-50%) scale(" + scale + ")";
  }
  window.addEventListener("resize", fit);
  fit();

  // ---------- live board ----------
  function fetchBoard() {
    return fetch("api/poker/board", { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error("board " + r.status);
      return r.json();
    }).then(function (b) { state.board = b; state.online = true; renderBoard(); })
      .catch(function () { state.online = false; renderBoard(); });
  }
  function pctText(t) { return t && t.accuracy != null ? Math.round(t.accuracy * 100) + "%" : "—"; }
  function pctWidth(t) { return t && t.accuracy != null ? Math.round(t.accuracy * 100) + "%" : "0%"; }
  function renderBoard() {
    var b = state.board || {};
    var live = $("#live");
    live.textContent = state.online ? "LIVE" : "OFFLINE";
    live.classList.toggle("off", !state.online);
    ["visitor", "plain", "coached"].forEach(function (k) {
      var st = $('.plaque .stat[data-who="' + k + '"]');
      $("em", st).textContent = pctText(b[k]);
      $(".bar b", st).style.width = pctWidth(b[k]);
    });
    var n = b.visitors || 0;
    $("#plaque").classList.toggle("zero", !n);
    $("#plaqueN").textContent = n ? n + (n === 1 ? " visitor" : " visitors") : "Be the first to play";
    var rows = [["visitor", "Visitors", "var(--you)"], ["plain", "Plain AI", "var(--base)"], ["coached", "Coached AI", "var(--full)"]];
    [$("#attractBoard"), $("#resultsBoard")].forEach(function (box) {
      if (!box.firstChild) {   // build once; later renders only move the bars
        var html = '<div class="title">Who reads the opponent best? <small>Right moves over the same spots</small></div>';
        rows.forEach(function (row) {
          html += '<div class="col" data-who="' + row[0] + '"><div class="top"><span class="who">' + row[1] + '</span><span class="pct" style="color:' + row[2] +
            '">—</span></div><div class="bar"><b style="background:' + row[2] + '"></b></div></div>';
        });
        box.innerHTML = html + '<div class="first">Be the first to play</div>' +
          '<div class="foot"><span class="info"></span><span>' + esc($(".note").textContent) + "</span></div>";
      }
      box.classList.toggle("zero", !n);
      rows.forEach(function (row) {
        var col = $('.col[data-who="' + row[0] + '"]', box);
        $(".pct", col).textContent = pctText(b[row[0]]);
        var bar = $(".bar b", col);
        requestAnimationFrame(function () { requestAnimationFrame(function () { bar.style.width = pctWidth(b[row[0]]); }); });
      });
      $(".foot .info", box).textContent = (state.online ? "Live board" : "Board offline") + " · " + n + (n === 1 ? " visitor" : " visitors") +
        " · " + (b.spots_played || 0) + " spots";
    });
  }

  // ---------- attract mode ----------
  function startAttract() {
    var g = newFlow();
    setMode("attract");
    state.presenter = false; state.presenterIdles = false; setPresenterUi(false);
    // out of presenter mode means no #presenter in the URL, so a reload cannot slip back into it
    if (location.hash === "#presenter") history.replaceState(null, "", location.pathname + location.search);
    leaveOverlays(); hideCtas(); clearSpot();
    $("#chips").style.display = "none";
    setPips(null, null);
    $("#attract").classList.remove("hide");
    fetchBoard();
    sampleLoop(g);
  }

  /** Behind the headline, dimmed: a made-up spot dealt over and over (hole cards, then the
   *  board turning over flop, turn, river). Random cards, no deal fetched: nothing is played. */
  var RANKS = "23456789TJQKA", SUITS = "shdc";
  async function sampleLoop(g) {
    try {
      for (;;) {
        var deck = [];
        for (var r = 0; r < 13; r++) for (var s = 0; s < 4; s++) deck.push(RANKS[r] + SUITS[s]);
        for (var i = deck.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)), t = deck[i]; deck[i] = deck[j]; deck[j] = t; }
        ["#oppCards", "#youCards", "#boardCards"].forEach(function (sel) { $(sel).innerHTML = ""; });
        for (var k = 0; k < 2; k++) {
          var you = cardEl(deck.pop()), opp = cardEl(null, true);
          you.classList.add("deal"); opp.classList.add("deal");
          $("#youCards").appendChild(you); $("#oppCards").appendChild(opp);
          await sleep(220, g);
        }
        var board = [];
        for (k = 0; k < 5; k++) { board.push(cardEl(deck.pop(), true)); $("#boardCards").appendChild(board[k]); }
        await sleep(1400, g);
        for (k = 0; k < 3; k++) { board[k].classList.remove("down"); await sleep(260, g); }
        await sleep(2400, g);
        board[3].classList.remove("down");
        await sleep(2400, g);
        board[4].classList.remove("down");
        await sleep(4200, g);
      }
    } catch (e) { if (e !== ABORT) throw e; }
  }

  // ---------- the quiz ----------
  var HOLD_MS = 9000;           // the "Next spot" button advances on its own after this
  var SKIP_HOLD_MS = 5000;      // ...sooner when the visitor tapped to skip the reveal
  var STEP_MS = 1300;           // pause between reveal steps
  var lastDealUrl = "api/poker/deal";

  /** Start a quiz from a deal URL. Presenter mode can later call this with
   * "api/poker/deal?presenter=1"; a presenter deal is never posted to the board. */
  async function startQuiz(dealUrl) {
    lastDealUrl = dealUrl || "api/poker/deal";
    var g = newFlow();
    state.lastInput = Date.now();
    state.played = []; state.phase = "deal";
    leaveOverlays(); hideCtas(); clearSpot();
    setMode("loading");
    try {
      var deal = await getJson(lastDealUrl, null, g);
      state.presenter = !!deal.presenter;
      var spots = deal.spots || [];
      if (!spots.length) throw new Error("empty deal");
      for (var k = 0; k < spots.length; k++) {
        var skipped = await playSpot(spots[k], k, spots.length, g);
        // the presenter sets the pace: no countdown, Next waits for a tap
        var last = k + 1 === spots.length;
        await waitAdvance(last ? "See the score" : state.presenter ? "Next pick" : "Next spot", g, state.presenter ? {} : { countdown: skipped ? SKIP_HOLD_MS : HOLD_MS });
      }
      postResults();
      await runSummary(g);
    } catch (e) {
      if (e === ABORT) return;
      console.warn(e);
      // only a server with no poker data (503 on the deal) needs staff; anything else starts over
      if (e.status === 503 && state.phase === "deal") {
        console.log("Poker has no spot data: run scripts/export_poker_demo_data.py and restart the demo server.");
        showEmpty("Poker is warming up", 'Try Blackjack in the meantime. <a class="homelink" href="./">Back to the games</a>');
      } else connectionLost(g);
    }
  }

  var FETCH_TIMEOUT_MS = 10000;
  async function getJson(url, body, g) {
    var ctl = new AbortController(), t = setTimeout(function () { ctl.abort(); }, FETCH_TIMEOUT_MS), r;
    try {
      r = await fetch(url, body === null ? { cache: "no-store", signal: ctl.signal } :
        { method: "POST", cache: "no-store", signal: ctl.signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    } finally { clearTimeout(t); }
    ck(g);
    if (!r.ok) { var err = new Error(url + " " + r.status); err.status = r.status; throw err; }
    var out = await r.json();
    ck(g);
    return out;
  }

  /** One spot: show it, wait for a button, then the 4-step reveal. True if a tap skipped it. */
  async function playSpot(spot, k, n, g) {
    clearSpot();
    state.phase = "spot";
    if (state.presenter) setPips(null, null, "Presenter · Pick " + (spot.pick || k + 1) + " of " + n);
    else setPips(k, n, k);
    renderSpot(spot);
    setMode("play");
    var button = await pressChip(spot, g);
    state.lastInput = Date.now();
    setMode("reveal");
    state.phase = "asking";
    var rv = await getJson("api/poker/reveal", { spot_id: spot.id, button: button }, g);
    state.played.push({ spot: spot, button: button, rv: rv });
    startReveal();
    await sleep(500, g);

    // 1: a verdict on every seat, the reason, and each AI's exact move
    state.phase = "verdict";
    mark($("#youMove"), rv.right === true);
    ["plain", "coached"].forEach(function (seat) {
      var e = rv.seats[seat], box = seatBox(seat);
      $(".think", box).classList.remove("on");
      var txt = $(".pk-move .txt", box);
      txt.textContent = e.no_move ? "No move" : actionLabel(e.action, e.amount, spot.view);
      txt.classList.toggle("no-move", !!e.no_move);
      mark($(".pk-move", box), e.right === true);
    });
    $("#reason").textContent = rv.reason;
    $("#reason").classList.add("on");
    await sleep(STEP_MS + 700, g);

    // 2: the bot's cards and the rest of the board
    state.phase = "runout";
    $$("#oppCards .card").forEach(function (c, i) {
      var code = rv.runout.bot_hole[i];
      c.dataset.card = code;
      $(".face.front", c).outerHTML = frontHtml(code);
      requestAnimationFrame(function () { requestAnimationFrame(function () { c.classList.remove("down"); }); });
    });
    await sleep(700, g);
    var board = $("#boardCards"), shown = spot.view.board.length;
    for (var i = shown; i < rv.runout.board.length; i++) {
      var slot = $(".pk-slot", board), c = cardEl(rv.runout.board[i]);
      c.classList.add("deal");
      if (slot) board.replaceChild(c, slot); else board.appendChild(c);
      await sleep(350, g);
    }
    await sleep(STEP_MS, g);

    // 3: each AI's chip result (the visitor's move has no recorded hand to play out)
    state.phase = "chips";
    ["plain", "coached"].forEach(function (seat) {
      var chips = rv.seats[seat].chips, el = $(".pk-chips", seatBox(seat));
      el.textContent = chipsText(chips);
      el.className = "pk-chips on " + (chips > 0 ? "won" : chips < 0 ? "lost" : "even");
    });
    await sleep(STEP_MS, g);

    // 4: who the opponent was, and what the Coached AI had noted about it
    state.phase = "name";
    $("#oppName").textContent = rv.reveal.name;
    $("#oppName").classList.add("named");
    $("#oppStat").classList.add("gone");   // the habit takes the stat line's place
    $("#oppHabit").textContent = rv.reveal.habit;
    $("#oppHabit").classList.add("on");
    var why = $("#coachedWhy"), whyIn = $("#coachedWhyIn");
    whyIn.innerHTML = coachedNotes(rv.seats.coached);
    whyIn.scrollTop = 0;
    why.classList.add("on");
    moreCue();
    await sleep(STEP_MS, g);
    state.phase = "done";
    return endReveal();
  }

  function renderSpot(spot) {
    var v = spot.view;
    var opp = $("#oppCards");
    opp.innerHTML = "";
    [0, 1].forEach(function () { opp.appendChild(cardEl(null, true)); });
    $("#oppStat").textContent = spot.stat;
    var board = $("#boardCards");
    board.innerHTML = "";
    v.board.forEach(function (code) { board.appendChild(cardEl(code)); });
    for (var i = v.board.length; i < 5; i++) board.insertAdjacentHTML("beforeend", '<div class="pk-slot"></div>');
    $("#pot").innerHTML = "Pot <b>" + v.pot + "</b> chips";
    $("#youHand").innerHTML = "<small>You have:</small> <b>" + esc(handName(v.hole_cards, v.board)) + "</b> · " +
      (v.to_call ? "call costs " + v.to_call : "nothing to call");
    var log = $("#logList");
    log.innerHTML = "";
    v.log.forEach(function (e, i) {
      var li = document.createElement("li");
      li.className = (e.who === "opponent" ? "opp" : "") + (i === v.log.length - 1 ? " last" : "");
      li.innerHTML = "<i>" + esc(e.street) + "</i><span>" + esc(plainLog(e)) + "</span>";
      log.appendChild(li);
    });
    var lastOpp = v.log.slice().reverse().filter(function (e) { return e.who === "opponent"; })[0];
    $("#justText").textContent = lastOpp ? lastOpp.text.replace(/^Opponent /, "") : "";
    var you = $("#youCards");
    you.innerHTML = "";
    v.hole_cards.forEach(function (code) { you.appendChild(cardEl(code)); });
    $$("#chips .chip").forEach(function (b) {
      var d = spot.buttons[b.dataset.btn];
      b.classList.remove("pressed");
      b.classList.toggle("off", !d.enabled);
      b.disabled = true;   // armed below
      b.innerHTML = "<span>" + esc(chipLabel(spot, b.dataset.btn)) + (d.enabled && d.amount ? "<small>" + d.amount + "</small>" : "") + "</span>";
    });
    armChips(spot);
    $("#chips").style.display = "flex";
    $("#yourMove small").textContent = moveLine(spot);
    $("#yourMove").classList.add("on");
  }

  // A new spot's chips take taps only after CHIP_ARM_MS: the chips sit where the "Next" button
  // was, so the second tap of a double tap on "Next" would otherwise answer the new spot.
  // While they wait they keep their normal look (#chips.arming).
  var CHIP_ARM_MS = 400, armTimer = null;
  function armChips(spot) {
    clearTimeout(armTimer);
    $("#chips").classList.add("arming");
    armTimer = setTimeout(function () {
      $("#chips").classList.remove("arming");
      $$("#chips .chip").forEach(function (b) { b.disabled = !spot.buttons[b.dataset.btn].enabled; });
    }, CHIP_ARM_MS);
  }

  /** Resolve with the pressed button's name. Disabled buttons never resolve. */
  var chipResolve = null;
  function pressChip(spot, g) {
    return new Promise(function (resolve, reject) {
      var entry = { reject: function (e) { chipResolve = null; reject(e); } };
      pending.push(entry);
      chipResolve = function (name, el) {
        if (g !== gen) return;
        chipResolve = null;
        pending = pending.filter(function (p) { return p !== entry; });
        $$("#chips .chip").forEach(function (b) { b.disabled = true; });
        el.classList.add("pressed");
        $("#yourMove").classList.remove("on");
        var d = spot.buttons[name];
        $("#youMove .txt").textContent = chipLabel(spot, name) + (d.amount ? " " + d.amount : "");
        resolve(name);
      };
    });
  }
  $$("#chips .chip").forEach(function (b) {
    b.addEventListener("click", function (e) {
      e.stopPropagation();
      if (b.disabled || b.classList.contains("off") || !chipResolve || state.mode !== "play") return;
      chipResolve(b.dataset.btn, b);
    });
  });

  function clearSpot() {
    chipResolve = null;
    clearTimeout(armTimer); $("#chips").classList.remove("arming");
    ["#oppCards", "#boardCards", "#youCards", "#logList", "#coachedWhyIn", "#oppHabit", "#oppStat", "#justText", "#pot", "#youHand", "#reason"].forEach(function (sel) { $(sel).innerHTML = ""; });
    $("#oppName").textContent = "Opponent";
    $("#oppName").classList.remove("named");
    $("#oppHabit").classList.remove("on");
    $("#oppStat").classList.remove("gone");
    $("#coachedWhy").classList.remove("on", "more");
    readHolds.over = readHolds.scroll = false;
    $("#reason").classList.remove("on");
    $$(".pk-move .txt").forEach(function (t) { t.textContent = ""; t.classList.remove("no-move"); });
    $$(".pk-move .m").forEach(function (m) { m.remove(); });
    $$(".pk-move .think").forEach(function (t) { t.classList.add("on"); });
    $$(".pk-chips").forEach(function (c) { c.className = "pk-chips"; c.textContent = ""; });
    $$("#chips .chip").forEach(function (b) { b.disabled = true; b.classList.remove("pressed"); });
    $("#yourMove").classList.remove("on");
  }

  function seatBox(seat) { return $('.pk-seat[data-seat="' + seat + '"]'); }
  function mark(moveEl, ok) {
    var m = document.createElement("span");
    m.className = "m " + (ok ? "ok" : "no");
    m.textContent = ok ? "✓" : "✗";
    moveEl.appendChild(m);
    requestAnimationFrame(function () { requestAnimationFrame(function () { m.classList.add("on"); }); });
  }
  var ACTION = { fold: "Fold", check: "Check", call: "Call", raise_half_pot: "Raise half pot", raise_pot: "Raise pot", all_in: "All-in" };
  /** An AI's move; an aggressive one reads as a bet when nothing is owed ("Bet pot (32)"). */
  function actionLabel(action, amount, view) {
    if (action === "fold" || action === "check") return ACTION[action];
    if (action === "call") return "Call " + amount;
    var word = ACTION[action] || action;
    if (view && view.to_call === 0) word = word.replace(/^Raise/, "Bet");
    return word + " (" + amount + ")";
  }
  /** A chip's word: the data says "Raise", which reads "All-in" when it takes the whole stack
   * (the page is not told the move, but only an all-in reaches the stack) and "Bet" when nothing is owed. */
  function chipLabel(spot, name) {
    var d = spot.buttons[name];
    if (name === "raise" && d.enabled && d.amount >= spot.view.stack) return "All-in";
    if (name === "raise" && d.enabled && spot.view.to_call === 0) return "Bet";
    return d.label;
  }
  /** "Your move" names the live chips: "Check or bet against this opponent", "Fold or call ...". */
  function moveLine(spot) {
    var words = ["fold", "call", "raise"].filter(function (n) { return spot.buttons[n].enabled; })
      .map(function (n) { return chipLabel(spot, n).toLowerCase(); });
    var list = words.length > 1 ? words.slice(0, -1).join(", ") + " or " + words[words.length - 1] : words[0] || "";
    return list.charAt(0).toUpperCase() + list.slice(1) + " against this opponent";
  }
  function chipsText(n) {
    var unit = Math.abs(n) === 1 ? " chip" : " chips";
    return n > 0 ? "won " + n + unit : n < 0 ? "lost " + -n + unit : "broke even";
  }
  /** The Coached AI's box at the last reveal step: its notes on this opponent, then its reasoning. */
  function coachedNotes(e) {
    var html = "";
    if (e.notes && e.notes.length) html += "<div><h5>Its notes on this opponent</h5><ul>" + e.notes.map(function (t) { return "<li>" + esc(t) + "</li>"; }).join("") + "</ul></div>";
    html += '<div class="reasoning"><h5>Its reasoning</h5><p>' + esc(e.reasoning || "(no reply)") + "</p></div>";
    if (e.recheck) html += '<div class="recheck"><h5>Self-check reply</h5><p>' + esc(e.recheck) + "</p></div>";
    return html;
  }
  /** "Scroll for more" shows while the Coached box has text below the fold. */
  function moreCue() {
    var sc = $("#coachedWhyIn");
    $("#coachedWhy").classList.toggle("more", sc.scrollHeight - sc.scrollTop - sc.clientHeight > 4);
  }
  // While the visitor reads the Coached box (pointer over it, touching or scrolling it) the
  // Next-spot countdown holds; it resumes once they leave.
  var READ_SCROLL_MS = 1500;
  var readHolds = { over: false, scroll: false }, scrollTimer = null;
  function syncHold() {
    if (!countdown) return;
    if (readHolds.over || readHolds.scroll) countdown.pause(); else countdown.resume();
  }
  (function () {
    var why = $("#coachedWhy"), sc = $("#coachedWhyIn");
    why.addEventListener("pointerenter", function () { readHolds.over = true; syncHold(); });
    why.addEventListener("pointerleave", function () { readHolds.over = false; syncHold(); });
    why.addEventListener("pointercancel", function () { readHolds.over = false; syncHold(); });
    sc.addEventListener("scroll", function () {
      moreCue();
      state.lastInput = Date.now();
      readHolds.scroll = true; syncHold();
      clearTimeout(scrollTimer);
      scrollTimer = setTimeout(function () { readHolds.scroll = false; syncHold(); }, READ_SCROLL_MS);
    }, { passive: true });
  })();

  // ---------- cards ----------
  var SUIT = { s: "♠", h: "♥", d: "♦", c: "♣" };
  function rankOf(code) { return code[0] === "T" ? "10" : code[0]; }
  function frontHtml(code) {
    if (!code) return '<div class="face front"></div>';
    var r = rankOf(code), s = SUIT[code[1]], red = s === "♥" || s === "♦", court = r === "J" || r === "Q" || r === "K";
    return '<div class="face front' + (red ? " red" : "") + '">' +
      '<div class="cn tl' + (r === "10" ? " ten" : "") + '">' + r + "<small>" + s + "</small></div>" +
      (court ? '<div class="court">' + r + "</div>" : '<div class="pip">' + s + "</div>") +
      '<div class="cn br' + (r === "10" ? " ten" : "") + '">' + r + "<small>" + s + "</small></div></div>";
  }
  function cardEl(code, down) {
    var c = document.createElement("div");
    c.className = "card" + (down ? " down" : "");
    if (code) c.dataset.card = code;
    c.innerHTML = '<div class="in">' + frontHtml(code) + '<div class="face back"></div></div>';
    return c;
  }

  // ---------- the visitor's hand in words ----------
  var RANK_ONE = { 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "jack", 12: "queen", 13: "king", 14: "ace" };
  function rankWords(r) { return r === 6 ? "sixes" : RANK_ONE[r] + "s"; }
  function rankValue(code) { return "23456789TJQKA".indexOf(code[0]) + 2; }
  /** The highest straight in these rank values (an ace also plays low), or 0. */
  function straightHigh(values) {
    var has = {};
    values.forEach(function (r) { has[r] = true; if (r === 14) has[1] = true; });
    for (var top = 14; top >= 5; top--) {
      var run = true;
      for (var k = 0; k < 5 && run; k++) run = !!has[top - k];
      if (run) return top;
    }
    return 0;
  }
  /** The best hand from the hole cards and the board, for someone who does not play poker:
   *  "king-high", "pair of kings", "two pair, kings and eights", ... "straight flush"; "(on the
   *  board)" when the board alone makes that same hand; with a flush draw ("..., with a flush
   *  draw") while cards are still to come. */
  function handName(hole, board) {
    var best = madeHand(hole.concat(board)), name = best.name;
    if (board.length && madeHand(board).key === best.key) name += " (on the board)";
    // four to a flush, one of them in the visitor's hand, with a card still to come
    var draw = board.length >= 3 && board.length < 5 && "shdc".split("").some(function (u) {
      var n = hole.concat(board).filter(function (c) { return c[1] === u; }).length;
      return n === 4 && hole.some(function (c) { return c[1] === u; });
    });
    return draw ? name + ", with a flush draw" : name;
  }
  /** The best hand in these cards: its name, and a key that also tells straights and flushes apart by their top cards. */
  function madeHand(cards) {
    var count = {}, suits = {};
    cards.forEach(function (c) {
      var r = rankValue(c);
      count[r] = (count[r] || 0) + 1;
      (suits[c[1]] = suits[c[1]] || []).push(r);
    });
    var ranks = Object.keys(count).map(Number).sort(function (a, b) { return b - a; });
    var atLeast = function (n) { return ranks.filter(function (r) { return count[r] >= n; }); };
    var flush = Object.keys(suits).filter(function (u) { return suits[u].length >= 5; })[0];
    var top5 = flush ? suits[flush].slice().sort(function (a, b) { return b - a; }).slice(0, 5).join() : "";
    var quads = atLeast(4), trips = atLeast(3), pairs = atLeast(2);
    var named = function (name, extra) { return { name: name, key: name + "|" + (extra || "") }; };
    if (flush && straightHigh(suits[flush])) return named("straight flush", straightHigh(suits[flush]));
    if (quads.length) return named("four of a kind, " + rankWords(quads[0]));
    var under = pairs.filter(function (r) { return r !== trips[0]; });
    if (trips.length && under.length) return named("full house, " + rankWords(trips[0]) + " full of " + rankWords(under[0]));
    if (flush) return named("flush", top5);
    if (straightHigh(ranks)) return named("straight", straightHigh(ranks));
    if (trips.length) return named("three of a kind, " + rankWords(trips[0]));
    if (pairs.length >= 2) return named("two pair, " + rankWords(pairs[0]) + " and " + rankWords(pairs[1]));
    if (pairs.length) return named("pair of " + rankWords(pairs[0]));
    return named(RANK_ONE[ranks[0]] + "-high");
  }
  /** The blinds line in plain words: "Both put money in before the flop: you 1 (small blind), opponent 2 (big blind)". */
  function plainLog(e) {
    if (e.who !== "blinds") return e.text;
    return e.text.replace(/^(You|Opponent) posts? (\d+) \(small blind\), (you|opponent) posts? (\d+) \(big blind\)$/, function (m, a, x, b, y) {
      return "Both put money in before the flop: " + a.toLowerCase() + " " + x + " (small blind), " + b + " " + y + " (big blind)";
    });
  }

  // ---------- pips, buttons under the table ----------
  /** Spot dots in the header; `cur` is the spot being played. With no total, a text label (or nothing). */
  function setPips(done, total, cur) {
    var p = $("#pips");
    if (total == null) { p.innerHTML = cur ? "<em>" + esc(cur) + "</em>" : ""; return; }
    var html = "Spot ";
    for (var k = 0; k < total; k++) html += '<span class="' + (k < done ? "on" : k === cur ? "cur" : "") + '"></span>';
    html += '<em class="of">' + (cur + 1) + " of " + total + "</em>";
    p.innerHTML = html;
  }
  var advanceHook = null;
  var countdown = null;         // {pause, resume} for the running timed button
  /** The big Next button (or a tap anywhere); opts.countdown advances on its own. */
  function waitAdvance(label, g, opts) {
    opts = opts || {};
    return new Promise(function (resolve, reject) {
      var timer = null, left = opts.countdown, startedAt = 0;
      var entry = { reject: function (e) { clearTimeout(timer); advanceHook = null; countdown = null; hideCtas(); reject(e); } };
      pending.push(entry);
      var el = document.createElement("button");
      el.className = "cta next";
      el.textContent = label;
      if (opts.countdown) {
        el.classList.add("timed");
        el.style.setProperty("--count", opts.countdown + "ms");
        el.insertAdjacentHTML("beforeend", RING);
        countdown = {
          pause: function () {
            if (timer === null) return;
            clearTimeout(timer); timer = null;
            left = Math.max(0, left - (Date.now() - startedAt));
            el.classList.add("paused");
          },
          resume: function () {
            if (timer !== null) return;
            startedAt = Date.now();
            timer = setTimeout(go, left);
            el.classList.remove("paused");
          },
        };
        countdown.resume();
        syncHold();
      }
      el.addEventListener("click", function (e) { e.stopPropagation(); go(); });
      hideCtas();
      $("#ctas").appendChild(el);
      advanceHook = go;
      function go() {
        if (g !== gen) return;
        clearTimeout(timer);
        pending = pending.filter(function (p) { return p !== entry; });
        advanceHook = null; countdown = null; hideCtas();
        resolve();
      }
    });
  }
  var RING = '<svg class="ring" viewBox="0 0 40 40" aria-hidden="true"><circle class="track" cx="20" cy="20" r="16"/><circle class="prog" cx="20" cy="20" r="16" pathLength="100"/></svg>';
  function hideCtas() { $("#ctas").innerHTML = ""; }

  // ---------- after the last spot: tally and results ----------
  function postResults() {
    if (state.presenter || state.played.length !== 3) return;
    var answers = state.played.map(function (p) { return { spot_id: p.spot.id, button: p.button }; });
    fetch("api/poker/results", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ answers: answers }) })
      .then(function (r) { if (!r.ok) throw new Error("results " + r.status); return r.json(); })
      .then(function (res) { state.board = res.board; state.online = true; renderBoard(); })
      .catch(function () { state.online = false; renderBoard(); });
  }
  async function runSummary(g) {
    state.lastInput = Date.now();
    state.phase = "summary";
    setPips(null, null, state.presenter ? "Presenter" : null);
    await showTally(g);
    showResults();
  }
  function scoreOf() {
    var out = { you: 0, plain: 0, coached: 0, n: state.played.length };
    state.played.forEach(function (p) {
      if (p.rv.right === true) out.you++;
      ["plain", "coached"].forEach(function (k) { if (p.rv.seats[k].right === true) out[k]++; });
    });
    return out;
  }
  function verdictOf(sc) {
    var best = Math.max(sc.plain, sc.coached);
    if (sc.you > best) return "You beat the AI!";
    if (sc.you === best && sc.you === sc.n) return "Perfect. You read every opponent.";
    if (sc.you === best) return "Dead even with the AI.";
    if (sc.coached > sc.plain) return "The Coached AI takes it.";
    if (sc.plain > sc.coached) return "The Plain AI takes it.";
    return "The AI takes this one.";
  }
  async function showTally(g) {
    setMode("tally");
    $("#chips").style.display = "none";   // .controls sits above the tally overlay; only its button belongs there
    var sc = scoreOf();
    $("#scrim").classList.add("on");
    var row = $("#tallyRow"); row.innerHTML = "";
    ["you", "plain", "coached"].forEach(function (k) {
      var d = document.createElement("div");
      d.className = "who"; d.dataset.k = k;
      d.innerHTML = '<span style="color:' + SEAT_COLOR[k] + '">' + SEAT_NAME[k] + "</span><b><i>0</i><small>/" + sc.n + "</small></b>";
      row.appendChild(d);
    });
    $("#verdict").textContent = verdictOf(sc);
    $("#verdict").classList.remove("on");
    $("#tally").classList.add("on");
    var whos = $$("#tallyRow .who");
    for (var k = 0; k < whos.length; k++) {
      await sleep(450, g);
      whos[k].classList.add("on");
      $("i", whos[k]).textContent = String(sc[whos[k].dataset.k]);
    }
    await sleep(700, g);
    var top = Math.max(sc.you, sc.plain, sc.coached);
    if (top > 0) whos.forEach(function (w) { if (sc[w.dataset.k] === top) w.classList.add("win"); });
    $("#verdict").classList.add("on");
    await waitAdvance("See every spot", g, state.presenter ? {} : { countdown: 5000 });
    $("#tally").classList.remove("on");
  }

  function miniCards(codes) {
    return codes.map(function (c) {
      var s = SUIT[c[1]];
      return '<span class="' + (s === "♥" || s === "♦" ? "r" : "") + '">' + rankOf(c) + s + "</span>";
    }).join("");
  }
  function seatCell(e, view) {
    if (e.no_move) return '<span class="act inv">no move ✗</span>';
    return '<span class="act ' + (e.right ? "ok" : "no") + '">' + esc(actionLabel(e.action, e.amount, view)) + "</span>";
  }
  var SHORT_MAX = 140;
  function firstSentence(t) {
    var m = /^[\s\S]*?[.!?](?=\s|$)/.exec(t), one = (m ? m[0] : t).trim();
    if (one.length <= SHORT_MAX) return one;
    var cutAt = one.lastIndexOf(" ", SHORT_MAX);
    return one.slice(0, cutAt > 60 ? cutAt : SHORT_MAX).replace(/[\s,;:]+$/, "") + "…";
  }
  /** One AI's reasoning: its first sentence with a "more" toggle; the Coached AI adds its notes
   * on the opponent (first, as in the reveal) and its self-check reply. The box scrolls past its
   * height, with the reveal's "Scroll for more" cue while text is below the fold. */
  function reasoningBox(e, k) {
    var c = SEAT_COLOR[k], full = String(e.reasoning || "").trim() || "(no reply)", short = firstSentence(full);
    var html = '<div class="whybox"><div class="why" style="--c:' + c + '"><h4>' + SEAT_NAME[k] + " said</h4>";
    if (e.notes && e.notes.length) html += '<ul class="notes">' + e.notes.map(function (t) { return "<li>" + esc(t) + "</li>"; }).join("") + "</ul>";
    var extra = e.recheck ? '<span class="first">Self-check reply: ' + esc(e.recheck) + "</span>" : "";
    if (short === full && !extra) html += '<p class="txt">' + esc(full) + "</p>";
    else html += '<p class="txt short">' + esc(short) + '</p><div class="long"><p class="txt">' + esc(full) + "</p>" + extra + "</div>" +
      '<button class="more" type="button">more</button>';
    if (e.no_move) html += '<span class="flip">Its reply had no move we could use.</span>';
    return html + '</div><div class="pk-more">Scroll for more</div></div>';
  }
  /** Shows a results box's cue while it has text below the fold. */
  function boxCue(box) {
    box.parentElement.classList.toggle("over", box.scrollHeight - box.scrollTop - box.clientHeight > 4);
  }
  function showResults() {
    setMode("results");
    var sc = scoreOf();
    $("#score").innerHTML = ["you", "plain", "coached"].map(function (k) {
      return '<span style="color:' + SEAT_COLOR[k] + '">' + SEAT_NAME[k] + "<b>" + sc[k] + "/" + sc.n + "</b></span>";
    }).join("");
    var body = $("#resBody"); body.innerHTML = "";
    $(".res-hint").classList.remove("hide");
    state.played.forEach(function (p) {
      var v = p.spot.view, rv = p.rv, d = p.spot.buttons[p.button];
      var tr = document.createElement("tr");
      tr.className = "row";
      tr.innerHTML = '<td><span class="minicards">' + miniCards(v.hole_cards) + "</span>" +
        '<span class="rowlabel">' + esc(v.board.length ? "Board " : "Preflop") + (v.board.length ? '<span class="minicards">' + miniCards(v.board) + "</span>" : "") + "</span></td>" +
        '<td><span class="act ' + (rv.right ? "ok" : "no") + '">' + esc(chipLabel(p.spot, p.button) + (d.amount ? " " + d.amount : "")) + "</span></td>" +
        "<td>" + seatCell(rv.seats.plain, v) + "</td><td>" + seatCell(rv.seats.coached, v) + "</td>" +
        '<td class="basic">' + esc(rv.reveal.name) + "</td>";
      var det = document.createElement("tr");
      det.className = "detail";
      det.innerHTML = '<td colspan="5"><div class="detail-in"><div><div class="dgrid">' +
        '<div class="why reasonbox" style="--c:var(--gold-2)"><h4>The right play</h4><span class="reason">' + esc(rv.reason) + "</span>" + esc(rv.reveal.habit) + "</div>" +
        reasoningBox(rv.seats.plain, "plain") + reasoningBox(rv.seats.coached, "coached") + "</div></div></div></td>";
      tr.addEventListener("click", function () {
        var open = !tr.classList.contains("open");
        tr.classList.toggle("open", open); det.classList.toggle("open", open);
        if (open) $(".res-hint").classList.add("hide");
        $$(".whybox .why", det).forEach(boxCue);
      });
      $$(".more", det).forEach(function (b) {
        b.addEventListener("click", function (ev) {
          ev.stopPropagation();
          var box = b.closest(".why"), on = !box.classList.contains("full");
          box.classList.toggle("full", on);
          b.textContent = on ? "less" : "more";
          boxCue(box);
        });
      });
      $$(".whybox .why", det).forEach(function (box) {
        box.addEventListener("scroll", function () { boxCue(box); state.lastInput = Date.now(); }, { passive: true });
      });
      body.appendChild(tr); body.appendChild(det);
    });
    renderBoard();
    $("#resultsBoard").classList.toggle("hide", state.presenter);
    $("#presBoard").classList.toggle("hide", !state.presenter);
    if (state.presenter) renderPresBoard(sc);
    $("#scrim").classList.add("on");
    $("#results").classList.add("on");
    hideCtas();
    $("#chips").style.display = "none";
    $("#againBtn").textContent = state.presenter ? "Start over" : "Play again";
    $("#exitPresBtn").classList.toggle("hide", !state.presenter);
    state.lastInput = Date.now();
  }
  /** Presenter results sidebar: this run's scores over the picks, in place of the visitor live board. */
  function renderPresBoard(sc) {
    $("#presBoard").innerHTML = '<div class="title">This run <small>Right moves over the ' + sc.n + " picks</small></div>" +
      ["you", "plain", "coached"].map(function (k) {
        return '<div class="col"><div class="top"><span class="who">' + SEAT_NAME[k] + '</span><span class="pct" style="color:' + SEAT_COLOR[k] + '">' +
          sc[k] + "/" + sc.n + '</span></div><div class="bar"><b style="background:' + SEAT_COLOR[k] + ";width:" + (sc.n ? Math.round(sc[k] / sc.n * 100) : 0) + '%"></b></div></div>';
      }).join("") +
      '<div class="foot"><span>' + esc($(".note").textContent) + "</span></div>";
  }
  function leaveOverlays() {
    $("#results").classList.remove("on");
    $("#tally").classList.remove("on");
    $("#scrim").classList.remove("on");
    $("#attract").classList.add("hide");
    $("#empty").classList.add("hide");
  }
  $("#againBtn").addEventListener("click", function (e) { e.stopPropagation(); startQuiz(lastDealUrl); });

  // ---------- presenter mode: the 15 picks of docs/poker-presenter-picks.md, in order ----------
  var PRESENTER_DEAL = "api/poker/deal?presenter=1";
  function setPresenterUi(on) {
    $("#presTag").classList.toggle("hide", !on);
    $("#presSwitch").setAttribute("aria-checked", on ? "true" : "false");
  }
  /** viaSwitch: entered from the gear's switch, which a visitor might find, so it idles out
   * like a visitor's quiz; the #presenter URL and Shift+Alt+P stay on until left. */
  function enterPresenter(viaSwitch) {
    state.presenter = true;
    state.presenterIdles = !!viaSwitch;
    setPresenterUi(true);
    startQuiz(PRESENTER_DEAL);
  }
  function exitPresenter() { startAttract(); }
  $("#exitPresBtn").addEventListener("click", function (e) { e.stopPropagation(); exitPresenter(); });
  function togglePresenter() { if (state.presenter) exitPresenter(); else enterPresenter(); }
  window.addEventListener("hashchange", function () { if (location.hash === "#presenter" && !state.presenter) enterPresenter(); });

  // ---------- operator settings: the gear (bottom-right) or Shift+Alt+S ----------
  function settingsOpen() { return $("#settings").classList.contains("on"); }
  function openSettings() {
    $("#presSwitch").setAttribute("aria-checked", state.presenter ? "true" : "false");
    $("#settings").classList.add("on"); $("#settingsCatch").classList.add("on");
    $("#gearBtn").setAttribute("aria-expanded", "true");
    $("#presSwitch").focus({ preventScroll: true });
  }
  function closeSettings() {
    if (!settingsOpen()) return;
    $("#settings").classList.remove("on"); $("#settingsCatch").classList.remove("on");
    $("#gearBtn").setAttribute("aria-expanded", "false");
    if ($("#settings").contains(document.activeElement)) document.activeElement.blur();
  }
  // The gear opens on a mouse click (or the keyboard), but a finger or pen must hold it for
  // GEAR_HOLD_MS: a visitor's tap on the corner does nothing.
  var GEAR_HOLD_MS = 1500, gearTimer = 0, gearPointer = "";
  var gear = $("#gearBtn");
  gear.addEventListener("pointerdown", function (e) {
    gearPointer = e.pointerType;
    clearTimeout(gearTimer);
    if (e.pointerType !== "mouse") gearTimer = setTimeout(openSettings, GEAR_HOLD_MS);
  });
  ["pointerup", "pointercancel", "pointerleave"].forEach(function (t) { gear.addEventListener(t, function () { clearTimeout(gearTimer); }); });
  gear.addEventListener("click", function (e) {
    e.stopPropagation();
    var touched = gearPointer && gearPointer !== "mouse";
    gearPointer = "";
    if (touched) return;   // a hold already opened it; a tap does nothing
    if (settingsOpen()) closeSettings(); else openSettings();
  });
  $("#settingsCatch").addEventListener("click", function (e) { e.stopPropagation(); closeSettings(); });
  $("#settings").addEventListener("click", function (e) { e.stopPropagation(); });
  $("#presSwitch").addEventListener("click", function () { closeSettings(); if (state.presenter) exitPresenter(); else enterPresenter(true); });
  // runs before the page's own keys: Shift+Alt+S toggles the popup, Shift+Alt+P presenter mode;
  // while the popup is open, Escape closes it and other keys stay in it
  document.addEventListener("keydown", function (e) {
    if (e.shiftKey && e.altKey && (e.code === "KeyS" || e.code === "KeyP")) {
      e.preventDefault(); e.stopPropagation();
      if (e.code === "KeyP") { closeSettings(); togglePresenter(); } else if (settingsOpen()) closeSettings(); else openSettings();
      return;
    }
    if (!settingsOpen()) return;
    if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeSettings(); return; }
    e.stopPropagation();
  }, true);

  // ---------- empty / error ----------
  function showEmpty(title, html) {
    newFlow();
    setMode("empty");
    $("#emptyTitle").textContent = title;
    $("#emptyText").innerHTML = html;
    $("#empty").classList.remove("hide");
  }
  /** A server error or timeout mid-quiz: say so, then back to attract after a few seconds or a tap. */
  var LOST_MS = 4000;
  async function connectionLost(g) {
    if (g !== gen) return;
    leaveOverlays(); hideCtas(); clearSpot();
    $("#chips").style.display = "none";
    setPips(null, null);
    setMode("lost");
    state.online = false; renderBoard();   // the header reads OFFLINE until the board loads again
    $("#emptyTitle").textContent = "Connection lost";
    $("#emptyText").textContent = "Starting over…";
    $("#empty").classList.remove("hide");
    try { await sleep(LOST_MS, g); } catch (e) { return; }
    startAttract();
  }

  // ---------- input ----------
  function touch() { state.lastInput = Date.now(); }
  // kiosk: a long-press (or right-click) opens no menu
  document.addEventListener("contextmenu", function (e) { e.preventDefault(); });
  // kiosk: a trackpad pinch (ctrl+wheel) does not zoom
  document.addEventListener("wheel", function (e) { if (e.ctrlKey) e.preventDefault(); }, { passive: false });
  document.addEventListener("pointerdown", touch, true);
  document.addEventListener("keydown", touch, true);
  document.addEventListener("wheel", touch, { capture: true, passive: true });
  document.addEventListener("keydown", function (e) {
    if (e.metaKey || e.ctrlKey || e.altKey || /^(Shift|Alt|Meta|Control|CapsLock|Tab)$/.test(e.key)) return;
    if (state.mode === "attract") { e.preventDefault(); startQuiz(); return; }
    if (state.mode === "lost") { e.preventDefault(); startAttract(); return; }
    if (e.key === " " || e.key === "Enter" || e.key === "ArrowRight") {
      if (state.revealing) { e.preventDefault(); skipReveal(); }
      else if (advanceHook) { e.preventDefault(); advanceHook(); }
    }
  });
  canvas.addEventListener("click", function (e) {
    if (state.mode === "attract") { startQuiz(); return; }   // even on the results sheet still sliding away
    if (state.mode === "lost") { startAttract(); return; }
    if (e.target.closest("button, .results, .pk-why")) return;   // a tap in the Coached box is for reading
    if (state.revealing) { skipReveal(); return; }
    if (Date.now() - skip.at < SKIP_GRACE_MS) return;
    if (advanceHook) advanceHook();
  });
  // a quiz or results screen left alone goes back to attract (in presenter mode, only when the gear's switch started it)
  setInterval(function () {
    if ((state.presenter && !state.presenterIdles) || state.mode === "attract" || state.mode === "empty" || state.mode === "loading") return;
    var limit = state.mode === "play" || state.mode === "reveal" ? IDLE_GAME_MS : IDLE_MS;
    if (Date.now() - state.lastInput > limit) startAttract();
  }, 1000);

  // ---------- helpers ----------
  function esc(t) {
    return String(t).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; });
  }

  // ---------- boot ----------
  if (location.hash === "#presenter") enterPresenter(); else startAttract();
  setInterval(fetchBoard, BOARD_POLL_MS);

  // for the end-to-end check
  window.__poker = { state: state, startQuiz: startQuiz, handName: handName, chipsText: chipsText, get gen() { return gen; } };
})();
