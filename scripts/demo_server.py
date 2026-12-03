"""Serve the showcase demo and keep its live board (standard library only).

Usage (from the repo root):
    .venv/bin/python scripts/demo_server.py            # http://localhost:8000
    .venv/bin/python scripts/demo_server.py --port 8080

Serves demo/ on localhost only: "/" is the home screen (demo/home.html, pick a game),
blackjack is /index.html and poker /poker.html. Plus three endpoints:

    POST /api/results   {"deals": [{"id": "hard16_vs_10", "action": "hit"}, ...]}
        One visitor's graded first decisions. The server re-grades each one against
        basic strategy from demo/demo_data.json and appends one line to
        demo/visitor_results.jsonl: {ts, deals, actions, correct}. Nothing personal
        is stored. Replies with the board.
    GET  /api/board
        Visitor accuracy, and the baseline and full harness seats' accuracy over the
        same deals (each deal counted once per visitor who played it), with counts.
    POST /api/reset
        Start the live board over (the page's settings popup, gear in the bottom-right
        corner or Shift+Alt+S). Nothing is deleted: the results file is renamed to
        visitor_results.<YYYYmmdd-HHMMSS>.jsonl in the same folder (an empty or missing
        file is left alone), so the board reads as empty. Replies with
        {"archived": <new file name or null>, "board": ...}.

Poker spot quiz (data: demo/poker_data.json, never served as a file; spot ids are opaque):

    GET  /api/poker/deal[?presenter=1]   3 view-only spots, one per bot (or the presenter spots in pick order, with "pick")
    POST /api/poker/reveal  {"spot_id", "button"}   the full answer for one spot, not stored
    POST /api/poker/results {"answers": [{"spot_id", "button"} x3]}   re-graded, appended to
        demo/poker_visitor_results.jsonl; replies {"correct": [...], "board": ...}
    GET  /api/poker/board,  POST /api/poker/reset   as for blackjack
    Missing poker_data.json: the server still starts and these answer 503.

All POSTs must be sent as Content-Type: application/json (else 415), and a POST whose
Origin header names another site is refused with 403, so a page from elsewhere open in
the booth browser cannot reset or pad the board. No Origin header (curl) is fine.
With --host 0.0.0.0 a second device opens http://<laptop-ip>:PORT; an Origin that
matches the request's Host (an IP address or a .local name, on this port) is allowed,
and the startup lines print those LAN URLs.

The board is recomputed from the jsonl file on every request, so it survives a
restart. demo_data.json is re-read when its modification time changes, so a fresh
scripts/export_demo_data.py shows up without restarting the server.
"""

import argparse
import errno
import hashlib
import ipaddress
import json
import os
import random
import socket
import sys
import threading
from datetime import datetime
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, urlsplit

REPO_ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = REPO_ROOT / "demo"
DEFAULT_DATA = DEMO_DIR / "demo_data.json"
DEFAULT_RESULTS = DEMO_DIR / "visitor_results.jsonl"
DEFAULT_POKER_DATA = DEMO_DIR / "poker_data.json"
DEFAULT_POKER_RESULTS = DEMO_DIR / "poker_visitor_results.jsonl"
DEFAULT_PORT = 8000
MAX_DEALS_PER_VISITOR = 10
MAX_BODY_BYTES = 16_384
SEATS = ("baseline", "full")
POKER_POSTS = ("/api/poker/reveal", "/api/poker/results", "/api/poker/reset")
POKER_BOTS = ("calling_station", "maniac", "rock")
POKER_BUTTONS = ("fold", "call", "raise")
POKER_SEATS = ("plain", "coached")
# Files in demo/ that hold poker answers. Never served, so the page cannot peek.
POKER_SECRET_FILES = ("poker_data.json", "poker_presenter_spots.json")


# ---------- the board math (pure functions, tested directly) ----------


def read_results(path: Path) -> list[dict[str, Any]]:
    """Every visitor line in the results file. A broken line (a crash mid-write) is skipped."""
    path = Path(path)
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and isinstance(row.get("deals"), list) and isinstance(row.get("correct"), list):
            rows.append(row)
    return rows


def _tally(correct: int, total: int) -> dict[str, Any]:
    return {"correct": correct, "total": total, "accuracy": correct / total if total else None}


def compute_board(data: dict[str, Any], results: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate accuracy over every visitor deal.

    Each agent seat is scored on the deals visitors actually played (a deal played by
    five visitors counts five times), so the three bars are over the same hands. A
    deal the seat has not answered yet is left out of that seat's count.
    """
    by_id = {s["id"]: s for s in data.get("scenarios", [])}
    visitor = [0, 0]
    seats = {seat: [0, 0] for seat in SEATS}
    distinct = set()
    for row in results:
        for deal_id, ok in zip(row["deals"], row["correct"]):
            scenario = by_id.get(deal_id)
            if scenario is None:
                continue
            distinct.add(deal_id)
            visitor[0] += bool(ok)
            visitor[1] += 1
            for seat in SEATS:
                entry = scenario["seats"][seat]
                if entry.get("status") == "answered":
                    seats[seat][0] += bool(entry["correct"])
                    seats[seat][1] += 1
    return {
        "visitors": len(results),
        "deals_played": visitor[1],
        "distinct_deals": len(distinct),
        "visitor": _tally(*visitor),
        **{seat: _tally(*seats[seat]) for seat in SEATS},
    }


def grade_submission(data: dict[str, Any], body: Any) -> dict[str, Any]:
    """Check a POST body and turn it into the line to store. Raises ValueError if bad."""
    if not isinstance(body, dict) or not isinstance(body.get("deals"), list):
        raise ValueError('body must be {"deals": [{"id": ..., "action": ...}, ...]}')
    deals = body["deals"]
    if not 1 <= len(deals) <= MAX_DEALS_PER_VISITOR:
        raise ValueError(f"send between 1 and {MAX_DEALS_PER_VISITOR} deals")
    by_id = {s["id"]: s for s in data.get("scenarios", [])}
    ids, actions, correct = [], [], []
    for deal in deals:
        if not isinstance(deal, dict):
            raise ValueError("each deal must be an object")
        deal_id = deal.get("id")
        if not isinstance(deal_id, str):
            raise ValueError("each deal id must be a string")
        scenario = by_id.get(deal_id)
        if scenario is None:
            raise ValueError(f"unknown deal id {deal.get('id')!r}")
        action = deal.get("action")
        if action not in scenario["legal"]:
            raise ValueError(f"{action!r} is not a legal first action for {scenario['id']}")
        ids.append(scenario["id"])
        actions.append(action)
        correct.append(action == scenario["basic"])
    if len(set(ids)) != len(ids):
        raise ValueError("a visitor plays each deal once")
    return {"ts": datetime.now().astimezone().isoformat(timespec="seconds"), "deals": ids,
            "actions": actions, "correct": correct}


# ---------- poker: the spot quiz (pure functions, tested directly) ----------
#
# The page must not be able to see an answer before the visitor commits. So a deal
# carries only what is on screen, and spot ids are opaque: the export's ids name the
# bot ("maniac-263-7"), so the page gets a hash of the whole spot instead. It is
# stable across restarts and re-exports of the same data, and cannot be guessed
# without the data file.


def public_id(spot: dict[str, Any]) -> str:
    canonical = json.dumps(spot, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def public_spot(spot: dict[str, Any]) -> dict[str, Any]:
    """What the page shows before the visitor answers: no verdict, seat, runout or bot name."""
    buttons = {}
    for name in POKER_BUTTONS:
        entry = spot["buttons"][name]
        enabled = entry.get("action") is not None
        buttons[name] = {"enabled": enabled, "label": entry.get("label"),
                         "amount": entry.get("amount") if enabled else None}
    return {"id": public_id(spot), "view": spot["view"], "stat": spot["stat"]["text"], "buttons": buttons}


def deal_spots(data: dict[str, Any], rng: random.Random) -> list[dict[str, Any]]:
    """One pool spot per bot, each drawn uniformly, in random order. Raises ValueError if a bot has none."""
    dealt = []
    for bot in POKER_BOTS:
        pool = [s for s in data.get("spots", []) if s.get("pool") and s.get("bot") == bot]
        if not pool:
            raise ValueError(f"no pool spots for {bot}")
        dealt.append(rng.choice(pool))
    rng.shuffle(dealt)
    return dealt


def presenter_spots(data: dict[str, Any]) -> list[dict[str, Any]]:
    """The presenter picks, ordered by their rank (the numbering in docs/poker-presenter-picks.md)."""
    return sorted((s for s in data.get("spots", []) if s.get("presenter")), key=lambda s: s["presenter"])


def poker_spot_index(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every spot by its opaque id."""
    return {public_id(s): s for s in data.get("spots", [])}


def _poker_answer(index: dict[str, dict[str, Any]], answer: Any) -> tuple[dict[str, Any], str]:
    """Look up one {spot_id, button}; raises ValueError for an unknown spot or a disabled button."""
    if not isinstance(answer, dict):
        raise ValueError('send {"spot_id": ..., "button": "fold" | "call" | "raise"}')
    spot_id, button = answer.get("spot_id"), answer.get("button")
    if not isinstance(spot_id, str) or spot_id not in index:
        raise ValueError(f"unknown spot id {spot_id!r}")
    if not isinstance(button, str) or button not in POKER_BUTTONS:
        raise ValueError(f"button must be one of {', '.join(POKER_BUTTONS)}")
    spot = index[spot_id]
    if spot["buttons"][button].get("action") is None:
        raise ValueError(f"{button} is not available in this spot")
    return spot, button


def reveal_spot(data: dict[str, Any], body: Any) -> dict[str, Any]:
    """The full answer for one spot and the visitor's button. Nothing is stored."""
    spot, button = _poker_answer(poker_spot_index(data), body)
    return {"spot_id": body["spot_id"], "button": button, "right": spot["buttons"][button]["right"],
            "reason": spot["reason"], "seats": spot["seats"], "runout": spot["runout"], "reveal": spot["reveal"]}


def grade_poker_submission(data: dict[str, Any], body: Any) -> dict[str, Any]:
    """Check a visitor's 3 answers and turn them into the line to store. Raises ValueError if bad.

    Verdicts come from the data file only; anything else in the body is ignored. Exactly one
    pool spot per bot; presenter-only spots are refused.
    """
    if not isinstance(body, dict) or not isinstance(body.get("answers"), list):
        raise ValueError('body must be {"answers": [{"spot_id": ..., "button": ...}, ...]}')
    answers = body["answers"]
    if len(answers) != len(POKER_BOTS):
        raise ValueError(f"send exactly {len(POKER_BOTS)} answers, one per opponent")
    index = poker_spot_index(data)
    spots, bots, buttons, correct = [], [], [], []
    for answer in answers:
        spot, button = _poker_answer(index, answer)
        if not spot.get("pool"):
            raise ValueError("presenter spots are not recorded")
        spots.append(spot["id"])
        bots.append(spot["bot"])
        buttons.append(button)
        correct.append(spot["buttons"][button]["right"] is True)
    if sorted(bots) != sorted(POKER_BOTS):
        raise ValueError("a visitor plays one spot against each opponent")
    return {"ts": datetime.now().astimezone().isoformat(timespec="seconds"), "spots": spots, "bots": bots,
            "buttons": buttons, "correct": correct}


def read_poker_results(path: Path) -> list[dict[str, Any]]:
    """Every poker visitor line. A broken line (a crash mid-write) is skipped."""
    path = Path(path)
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and isinstance(row.get("spots"), list) and isinstance(row.get("correct"), list):
            rows.append(row)
    return rows


def compute_poker_board(data: dict[str, Any], results: list[dict[str, Any]]) -> dict[str, Any]:
    """Visitor, Plain AI and Coached AI accuracy over the spots visitors actually played.

    A spot played by five visitors counts five times for each AI, so the three bars are over
    the same hands. A spot no longer in the data file is left out of every count.
    """
    by_id = {s["id"]: s for s in data.get("spots", [])}
    visitor = [0, 0]
    seats = {seat: [0, 0] for seat in POKER_SEATS}
    distinct = set()
    for row in results:
        for spot_id, ok in zip(row["spots"], row["correct"]):
            spot = by_id.get(spot_id)
            if spot is None:
                continue
            distinct.add(spot_id)
            visitor[0] += bool(ok)
            visitor[1] += 1
            for seat in POKER_SEATS:
                right = spot["seats"][seat].get("right")
                if right is not None:
                    seats[seat][0] += bool(right)
                    seats[seat][1] += 1
    return {
        "visitors": len(results),
        "spots_played": visitor[1],
        "distinct_spots": len(distinct),
        "visitor": _tally(*visitor),
        **{seat: _tally(*seats[seat]) for seat in POKER_SEATS},
    }


# ---------- the server ----------


def _lan_host(host_header: str, port: int) -> bool:
    """True for a Host header that names this server's port at an IP address or a .local name."""
    name, sep, host_port = host_header.rpartition(":")
    if not sep or host_port != str(port):
        return False
    if name.endswith(".local"):
        return True
    try:
        ipaddress.ip_address(name.strip("[]"))
    except ValueError:
        return False
    return True


class DemoStore:
    """demo_data.json (reloaded when it changes) and the append-only results file."""

    def __init__(self, data_path: Path, results_path: Path):
        self.data_path = Path(data_path)
        self.results_path = Path(results_path)
        self.lock = threading.Lock()
        self._data: dict[str, Any] = {}
        self._mtime: Optional[float] = None

    def data(self) -> dict[str, Any]:
        with self.lock:
            try:
                mtime = self.data_path.stat().st_mtime
            except FileNotFoundError:
                return {"scenarios": []}
            if mtime != self._mtime:
                self._data = json.loads(self.data_path.read_text(encoding="utf-8"))
                self._mtime = mtime
            return self._data

    def append(self, row: dict[str, Any]) -> None:
        with self.lock:
            self.results_path.parent.mkdir(parents=True, exist_ok=True)
            with self.results_path.open("a+b") as handle:
                # A crash mid-write leaves a last line with no newline: end it first, so this
                # row is not glued onto the broken one (read_results skips only the broken one).
                if handle.seek(0, os.SEEK_END) > 0:
                    handle.seek(-1, os.SEEK_END)
                    if handle.read(1) != b"\n":
                        handle.write(b"\n")
                handle.write((json.dumps(row) + "\n").encode("utf-8"))
                handle.flush()

    def reset(self) -> Optional[Path]:
        """Move the results file aside so the board starts over. Returns where it went.

        visitor_results.jsonl becomes visitor_results.<YYYYmmdd-HHMMSS>.jsonl next to it
        (with -2, -3, ... if that name is taken). Nothing is deleted or overwritten. An
        empty or missing file is left as it is and None is returned. Holds the same lock as
        append(), so a visitor's POST lands either in the archive or in the new file.
        """
        with self.lock:
            path = self.results_path
            try:
                if path.stat().st_size == 0:
                    return None
            except FileNotFoundError:
                return None
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            target = path.with_name(f"{path.stem}.{stamp}{path.suffix}")
            n = 2
            while target.exists():
                target = path.with_name(f"{path.stem}.{stamp}-{n}{path.suffix}")
                n += 1
            path.rename(target)
            return target

    def board(self) -> dict[str, Any]:
        data = self.data()
        with self.lock:
            results = read_results(self.results_path)
        return compute_board(data, results)


class PokerStore(DemoStore):
    """poker_data.json (reloaded when it changes, None while missing) and the poker results file.

    append() and reset() are DemoStore's: the same lock, and a reset renames
    poker_visitor_results.jsonl to poker_visitor_results.<stamp>.jsonl.
    """

    def data(self) -> Optional[dict[str, Any]]:  # type: ignore[override]
        with self.lock:
            try:
                mtime = self.data_path.stat().st_mtime
            except FileNotFoundError:
                self._mtime = None
                return None
            if mtime != self._mtime:
                self._data = json.loads(self.data_path.read_text(encoding="utf-8"))
                self._mtime = mtime
            return self._data

    def board(self) -> Optional[dict[str, Any]]:  # type: ignore[override]
        data = self.data()
        if data is None:
            return None
        with self.lock:
            results = read_poker_results(self.results_path)
        return compute_poker_board(data, results)


class DemoHandler(SimpleHTTPRequestHandler):
    store: DemoStore  # set by make_server
    poker: PokerStore  # set by make_server
    rng = random.SystemRandom()

    # The results file lives in demo/ but is never served, nor is any other .jsonl (the
    # archives /api/reset leaves, visitor_results.<stamp>.jsonl, included) or a
    # half-written .tmp. Checked on the resolved file path, so "/./x" or "%76" spellings
    # of a hidden name are caught too.
    HIDDEN_SUFFIXES = (".jsonl", ".tmp")

    # Names are compared lower-cased: macOS's file system ignores case, so /POKER_DATA.JSON
    # opens poker_data.json. A path realpath cannot resolve (an encoded null) is hidden too.
    def _hidden(self) -> bool:
        try:
            real = os.path.realpath(self.translate_path(self.path)).lower()
            secret = {os.path.realpath(p).lower() for p in
                      (self.store.results_path, self.poker.data_path, self.poker.results_path)}
        except ValueError:
            return True
        if real.endswith(self.HIDDEN_SUFFIXES) or os.path.basename(real) in POKER_SECRET_FILES:
            return True
        return real in secret

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, format: str, *args: Any) -> None:
        if self.path.startswith("/api/"):
            super().log_message(format, *args)

    # The site root is the home screen (pick a game); blackjack stays at /index.html.
    HOME_PAGE = "/home.html"

    def _route_home(self) -> str:
        path = self.path.split("?", 1)[0]
        if path == "/":
            self.path = self.HOME_PAGE
            return self.HOME_PAGE
        return path

    def do_GET(self) -> None:
        path = self._route_home()
        if path == "/api/board":
            return self._json(HTTPStatus.OK, self.store.board())
        if path in ("/api/poker/deal", "/api/poker/board"):
            return self._poker_get(path)
        if path.startswith("/api/") or self._hidden():
            return self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        return super().do_GET()

    def do_HEAD(self) -> None:
        path = self._route_home()
        if path.startswith("/api/") or self._hidden():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        super().do_HEAD()

    def _foreign_origin(self) -> bool:
        """True when a browser says this POST comes from a page on another site.

        A page from anywhere open in the booth browser could otherwise POST to
        localhost and reset the board. Requests with no Origin header (curl, the
        tests) are allowed; a browser always sends one on a POST.

        A second device on the LAN (--host 0.0.0.0) opens http://<laptop-ip>:PORT, so an
        Origin that matches the request's own Host header is the demo page too. Only for an
        IP address or a .local name: a made-up domain pointed at this machine (DNS
        rebinding) would match its own Host header as well.
        """
        origin = self.headers.get("Origin")
        if origin is None:
            return False
        origin = origin.rstrip("/")
        port = self.server.server_address[1]
        allowed = {f"http://localhost:{port}", f"http://127.0.0.1:{port}"}
        host = self.server.server_address[0]
        if host not in ("0.0.0.0", "::", ""):
            allowed.add(f"http://{host}:{port}")
        if origin in allowed:
            return False
        request_host = (self.headers.get("Host") or "").strip().lower()
        return not (_lan_host(request_host, port) and origin.lower() == f"http://{request_host}")

    def _is_json(self) -> bool:
        kind = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        return kind == "application/json"

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in ("/api/reset", "/api/results", *POKER_POSTS):
            if self._foreign_origin():
                return self._json(HTTPStatus.FORBIDDEN, {"error": "cross-site request refused"})
            if not self._is_json():
                return self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "send Content-Type: application/json"})
        if path == "/api/reset":
            return self._reset()
        if path == "/api/poker/reset":
            return self._poker_reset()
        if path in POKER_POSTS:
            return self._poker_post(path)
        if path != "/api/results":
            return self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > MAX_BODY_BYTES:
                raise ValueError("missing or oversized body")
            body = json.loads(self.rfile.read(length))
            row = grade_submission(self.store.data(), body)
        except (TypeError, ValueError) as error:  # json.JSONDecodeError is a ValueError
            return self._json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        self.store.append(row)
        return self._json(HTTPStatus.OK, {"stored": row, "board": self.store.board()})

    def _reset(self) -> None:
        # the body is not used; read it (if small) so the connection stays clean
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if 0 < length <= MAX_BODY_BYTES:
            self.rfile.read(length)
        archived = self.store.reset()
        if archived is not None:
            sys.stderr.write(f"Live board reset: old results kept in {archived}\n")
        return self._json(HTTPStatus.OK, {"archived": archived.name if archived else None,
                                          "board": self.store.board()})

    def _read_body(self) -> Any:
        """The JSON body; raises ValueError if missing, oversized or not JSON."""
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY_BYTES:
            raise ValueError("missing or oversized body")
        return json.loads(self.rfile.read(length))

    def _poker_unavailable(self) -> None:
        return self._json(HTTPStatus.SERVICE_UNAVAILABLE,
                          {"error": "poker data missing: run scripts/export_poker_demo_data.py"})

    def _poker_get(self, path: str) -> None:
        data = self.poker.data()
        if data is None:
            return self._poker_unavailable()
        if path == "/api/poker/board":
            return self._json(HTTPStatus.OK, self.poker.board())
        query = parse_qs(urlsplit(self.path).query)
        presenter = query.get("presenter", [""])[0] not in ("", "0", "false")
        if presenter:
            spots = [{**public_spot(s), "pick": s["presenter"]} for s in presenter_spots(data)]
            return self._json(HTTPStatus.OK, {"presenter": True, "spots": spots})
        try:
            dealt = deal_spots(data, self.rng)
        except ValueError as error:
            return self._json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(error)})
        return self._json(HTTPStatus.OK, {"presenter": False, "spots": [public_spot(s) for s in dealt]})

    def _poker_post(self, path: str) -> None:
        data = self.poker.data()
        if data is None:
            return self._poker_unavailable()
        try:
            body = self._read_body()
            if path == "/api/poker/reveal":
                return self._json(HTTPStatus.OK, reveal_spot(data, body))
            row = grade_poker_submission(data, body)
        except (TypeError, ValueError) as error:
            return self._json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        self.poker.append(row)
        return self._json(HTTPStatus.OK, {"correct": row["correct"], "board": self.poker.board()})

    def _poker_reset(self) -> None:
        if self.poker.data() is None:
            return self._poker_unavailable()
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if 0 < length <= MAX_BODY_BYTES:
            self.rfile.read(length)
        archived = self.poker.reset()
        if archived is not None:
            sys.stderr.write(f"Poker live board reset: old results kept in {archived}\n")
        return self._json(HTTPStatus.OK, {"archived": archived.name if archived else None,
                                          "board": self.poker.board()})

    def _json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def make_server(
    host: str = "127.0.0.1", port: int = DEFAULT_PORT, data_path: Path = DEFAULT_DATA,
    results_path: Path = DEFAULT_RESULTS, directory: Path = DEMO_DIR,
    poker_data_path: Path = DEFAULT_POKER_DATA, poker_results_path: Path = DEFAULT_POKER_RESULTS,
) -> ThreadingHTTPServer:
    store = DemoStore(data_path, results_path)
    poker = PokerStore(poker_data_path, poker_results_path)
    handler = type("BoundDemoHandler", (DemoHandler,), {"store": store, "poker": poker})
    server = ThreadingHTTPServer((host, port), partial(handler, directory=str(directory)))
    server.daemon_threads = True
    server.store = store  # type: ignore[attr-defined]
    server.poker = poker  # type: ignore[attr-defined]
    return server


LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")
WILDCARD_HOSTS = ("0.0.0.0", "::", "")


def lan_addresses() -> list[str]:
    """This machine's IPv4 addresses other devices can reach. Sends nothing (a UDP connect only picks a route)."""
    found = []
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("10.255.255.255", 1))
        found.append(probe.getsockname()[0])
    except OSError:
        pass
    finally:
        probe.close()
    try:
        found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    return sorted({ip for ip in found if not ip.startswith("127.") and ip != "0.0.0.0"})


def lan_urls(host: str, port: int) -> list[str]:
    """The URLs a second device opens, or [] when the server listens on this machine only."""
    if host in LOOPBACK_HOSTS:
        return []
    addresses = lan_addresses() if host in WILDCARD_HOSTS else [host]
    return [f"http://{ip}:{port}/" for ip in addresses]


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Serve the showcase demo on localhost.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"port (default {DEFAULT_PORT})")
    parser.add_argument("--host", default="127.0.0.1", help="address to bind (default 127.0.0.1, this machine only)")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="demo data (default demo/demo_data.json)")
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS,
                        help="visitor results file (default demo/visitor_results.jsonl)")
    parser.add_argument("--poker-data", type=Path, default=DEFAULT_POKER_DATA,
                        help="poker spot data (default demo/poker_data.json)")
    parser.add_argument("--poker-results", type=Path, default=DEFAULT_POKER_RESULTS,
                        help="poker visitor results file (default demo/poker_visitor_results.jsonl)")
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    if not args.data.exists():
        print(f"ERROR: {args.data} not found. Run scripts/export_demo_data.py first.", file=sys.stderr)
        return 1
    if not args.poker_data.exists():
        print(f"WARNING: {args.poker_data} not found, so the poker endpoints answer 503. "
              "Run scripts/export_poker_demo_data.py.", file=sys.stderr)
    try:
        server = make_server(args.host, args.port, args.data, args.results,
                             poker_data_path=args.poker_data, poker_results_path=args.poker_results)
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        print(f"Port {args.port} is busy — another demo server running? Find it with: lsof -ti :{args.port} -sTCP:LISTEN",
              file=sys.stderr)
        return 1
    board = server.store.board()  # type: ignore[attr-defined]
    print(f"Demo at http://localhost:{args.port}/  ({board['visitors']} visitors so far, results in {args.results})")
    if args.host not in LOOPBACK_HOSTS:
        urls = lan_urls(args.host, args.port)
        if urls:
            print("Other devices on this network: " + "  ".join(urls))
        else:
            print("Other devices: no network address found (Wi-Fi off?). Find it with: ipconfig getifaddr en0")
    print("Presenter mode: Shift+Alt+P on the page, or open http://localhost:%d/index.html#presenter (blackjack)"
          " or http://localhost:%d/poker.html#presenter (poker)" % (args.port, args.port))
    print("Settings (presenter toggle, reset the live board): gear in the bottom-right corner, or Shift+Alt+S")
    print("Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
