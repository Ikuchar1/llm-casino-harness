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
    mode: "loading",       // loading | attract | play | reveal | tally | results | empty
    board: null, online: false,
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
    return gen;
  }
  function swallow(e) { if (e !== ABORT) console.error(e); }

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
    newFlow();
    setMode("attract");
    $("#attract").classList.remove("hide");
    fetchBoard();
  }

  // ---------- helpers ----------
  function esc(t) {
    return String(t).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; });
  }

  // ---------- boot ----------
  startAttract();
  setInterval(fetchBoard, BOARD_POLL_MS);

  // for the end-to-end check
  window.__poker = { state: state, get gen() { return gen; } };
})();
