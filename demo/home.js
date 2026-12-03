/* Home screen (demo/home.html, served at "/"): pick Blackjack or Poker.
 * Each half is a link to its game; this script only scales the 1920x1080 canvas to the
 * window and fills each half's live-board line from /api/board and /api/poker/board. */
(function () {
  "use strict";
  var BOARD_POLL_MS = 10000;
  var canvas = document.getElementById("canvas");
  // kiosk: a long-press (or right-click) opens no menu
  document.addEventListener("contextmenu", function (e) { e.preventDefault(); });
  // kiosk: a trackpad pinch (ctrl+wheel) does not zoom
  document.addEventListener("wheel", function (e) { if (e.ctrlKey) e.preventDefault(); }, { passive: false });

  function fit() {
    var scale = Math.min(window.innerWidth / 1920, window.innerHeight / 1080);
    canvas.style.transform = "translate(-50%,-50%) scale(" + scale + ")";
  }
  window.addEventListener("resize", fit);
  fit();

  function pct(t) { return t && t.accuracy != null ? Math.round(t.accuracy * 100) + "%" : "—"; }

  function render(line, b) {
    line.dataset.ready = "1";
    if (!b) { line.textContent = "Live board offline"; return; }
    if (!b.visitors) { line.textContent = "Live board: be the first to play"; return; }
    line.innerHTML = 'Live board: Visitors <b class="you">' + pct(b.visitor) + "</b> · Plain AI <b>" + pct(b[line.dataset.plain]) +
      '</b> · Coached AI <b class="full">' + pct(b[line.dataset.coached]) + "</b>";
  }

  function fetchBoards() {
    Array.prototype.forEach.call(document.querySelectorAll(".home-line"), function (line) {
      fetch(line.dataset.board, { cache: "no-store" }).then(function (r) {
        if (!r.ok) throw new Error("board " + r.status);
        return r.json();
      }).then(function (b) { render(line, b); }, function () { render(line, null); });
    });
  }
  fetchBoards();
  setInterval(fetchBoards, BOARD_POLL_MS);
})();
