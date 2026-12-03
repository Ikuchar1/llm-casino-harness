"""Tests for the poker endpoints of scripts/demo_server.py (the spot quiz).

The page must not see any answer before the visitor commits, so /api/poker/deal sends only
what is on screen, spot ids are opaque, and poker_data.json is never served as a file.
"""

import json
import random
import re
import threading
import time
import urllib.error
import urllib.request

import pytest

from test_demo import http, load, post, raw_post, stop  # noqa: F401  (shared server helpers)

server_mod = load("demo_server")

BOTS = ("calling_station", "maniac", "rock")
JSON = {"Content-Type": "application/json"}


def button(action, label, right, amount=0):
    return {"action": action, "label": label, "amount": amount if action else None, "right": right if action else None}


def seat(action, btn, right, chips, coached=False):
    entry = {"action": action, "amount": 0, "button": btn, "right": right, "no_move": action is None,
             "parse_status": "ok" if action else "fallback", "reasoning": f"why {action}", "recheck": None, "chips": chips}
    if coached:
        entry.update(equity=0.5, pot_odds=None, chart_play=None, notes=["calls a lot - CONFIRMED"],
                     self_check={"first_action": action, "final_action": action, "flipped": False})
    return entry


def spot(id_, bot, *, pool=True, presenter=False, fold=False, call=True, raise_=None, plain=True, coached=False):
    """A spot. Each button's verdict (None = button disabled); the seats' rightness."""
    return {
        "id": id_, "bot": bot, "seed": 1, "hand_number": 1, "decision_index": 0, "street": "flop",
        "pool": pool, "presenter": presenter,
        "view": {"hole_cards": ["Kc", "Kd"], "board": ["8c", "Ac", "3c"], "pot": 12, "to_call": 4, "stack": 190,
                 "opponent_stack": 186, "seat": "button", "is_button": True,
                 "log": [{"street": "flop", "who": "opponent", "text": "Opponent bets 4"}]},
        "menu": [{"action": "call", "amount": 4}],
        "buttons": {"fold": button("fold", "Fold", fold), "call": button("call", "Call", call, 4),
                    "raise": button("raise_pot" if raise_ is not None else None, "Raise", raise_, 24)},
        "habits": ["x"], "reason": f"reason for {id_}", "equity": 0.7,
        "stat": {"text": "This opponent has called 1 of 2 bets so far (50%).", "k": 1, "n": 2},
        "runout": {"bot_hole": ["3d", "5d"], "board": ["8c", "Ac", "3c", "2s", "Ts"]},
        "seats": {"plain": seat("call", "call", plain, 10), "coached": seat("fold", "fold", coached, -4, coached=True)},
        "reveal": {"name": f"The {bot}", "habit": f"{bot} habit"},
    }


@pytest.fixture
def poker_data():
    return {"format": "poker-demo-data-v1", "spots": [
        spot("calling_station-1-0", "calling_station", raise_=True, plain=True, coached=False),
        spot("calling_station-2-0", "calling_station", presenter=2, raise_=False, plain=False, coached=True),
        spot("maniac-1-0", "maniac", fold=False, call=True, plain=True, coached=True),
        spot("rock-1-0", "rock", fold=True, call=False, raise_=False, plain=False, coached=True),
        spot("rock-9-9", "rock", pool=False, presenter=1, plain=True, coached=True),
    ]}


@pytest.fixture
def paths(tmp_path, poker_data):
    data_path = tmp_path / "poker_data.json"
    data_path.write_text(json.dumps(poker_data))
    bj_data = tmp_path / "demo_data.json"
    bj_data.write_text(json.dumps({"scenarios": []}))
    return {"bj": bj_data, "bj_results": tmp_path / "visitor_results.jsonl",
            "data": data_path, "results": tmp_path / "poker_visitor_results.jsonl", "dir": tmp_path}


def start(paths):
    server = server_mod.make_server("127.0.0.1", 0, paths["bj"], paths["bj_results"], directory=paths["dir"],
                                    poker_data_path=paths["data"], poker_results_path=paths["results"])
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


@pytest.fixture
def live(paths):
    server, base = start(paths)
    yield base
    stop(server)


def get(url):
    status, body = http(url)
    return status, json.loads(body) if body else None


def send(url, body):
    status, raw = http(url, body)
    return status, json.loads(raw)


def deal_ids(base, presenter=False):
    """The opaque ids a deal hands out, mapped to the real spot ids (via the reveal's reason)."""
    return get(base + "/api/poker/deal" + ("?presenter=1" if presenter else ""))[1]["spots"]


def real_id(base, public):
    """Which fixture spot an opaque id is (the reveal's reason names it)."""
    status, reply = send(base + "/api/poker/reveal", {"spot_id": public, "button": "call"})
    assert status == 200
    return reply["reason"].removeprefix("reason for ")


def by_bot(base):
    """{bot: opaque id} for one dealt quiz."""
    out = {}
    for s in deal_ids(base):
        rid = real_id(base, s["id"])
        out[rid.split("-")[0]] = (s["id"], rid)
    return out


def answers(ids, buttons):
    return {"answers": [{"spot_id": ids[b][0], "button": buttons[b]} for b in BOTS]}


# ---------- pure functions ----------


def test_public_view_holds_only_what_is_on_screen(poker_data):
    view = server_mod.public_spot(poker_data["spots"][0])
    assert set(view) == {"id", "view", "stat", "buttons"}
    assert view["stat"] == "This opponent has called 1 of 2 bets so far (50%)."
    assert view["view"] == poker_data["spots"][0]["view"]
    assert view["buttons"] == {"fold": {"enabled": True, "label": "Fold", "amount": 0},
                               "call": {"enabled": True, "label": "Call", "amount": 4},
                               "raise": {"enabled": True, "label": "Raise", "amount": 24}}
    # the opaque id names no bot and is stable
    assert not any(bot in view["id"] for bot in BOTS) and "-" not in view["id"]
    assert view["id"] == server_mod.public_spot(poker_data["spots"][0])["id"]
    disabled = server_mod.public_spot(poker_data["spots"][2])["buttons"]["raise"]
    assert disabled == {"enabled": False, "label": "Raise", "amount": None}


def test_deal_draws_one_pool_spot_per_bot_in_random_order(poker_data):
    pool_ids = {s["id"] for s in poker_data["spots"] if s["pool"]}
    seen_orders, seen_cs = set(), set()
    for k in range(200):
        dealt = server_mod.deal_spots(poker_data, random.Random(k))
        assert len(dealt) == 3
        assert all(s["id"] in pool_ids for s in dealt)
        assert sorted(s["bot"] for s in dealt) == sorted(BOTS)
        seen_orders.add(tuple(s["bot"] for s in dealt))
        seen_cs.update(s["id"] for s in dealt if s["bot"] == "calling_station")
    assert len(seen_orders) == 6
    assert seen_cs == {"calling_station-1-0", "calling_station-2-0"}


def test_presenter_spots_follow_the_pick_rank_not_the_data_file_order(poker_data):
    assert [s["id"] for s in server_mod.presenter_spots(poker_data)] == ["rock-9-9", "calling_station-2-0"]


def test_grade_poker_submission_regrades_and_ignores_client_verdicts(poker_data):
    pub = {s["id"]: server_mod.public_spot(s)["id"] for s in poker_data["spots"]}
    body = {"answers": [
        {"spot_id": pub["rock-1-0"], "button": "fold", "right": False},
        {"spot_id": pub["calling_station-1-0"], "button": "call", "right": True, "correct": True},
        {"spot_id": pub["maniac-1-0"], "button": "call"},
    ], "correct": [True, True, True]}
    row = server_mod.grade_poker_submission(poker_data, body)
    assert set(row) == {"ts", "spots", "bots", "buttons", "correct"}
    assert row["spots"] == ["rock-1-0", "calling_station-1-0", "maniac-1-0"]
    assert row["bots"] == ["rock", "calling_station", "maniac"]
    assert row["buttons"] == ["fold", "call", "call"]
    assert row["correct"] == [True, True, True]


def _pub(poker_data, id_):
    return server_mod.public_spot(next(s for s in poker_data["spots"] if s["id"] == id_))["id"]


@pytest.mark.parametrize("make", [
    lambda p: {},
    lambda p: {"answers": []},
    lambda p: {"answers": "x"},
    # two calling-station spots, no rock
    lambda p: {"answers": [{"spot_id": _pub(p, "calling_station-1-0"), "button": "call"},
                           {"spot_id": _pub(p, "calling_station-2-0"), "button": "call"},
                           {"spot_id": _pub(p, "maniac-1-0"), "button": "call"}]},
    # only two
    lambda p: {"answers": [{"spot_id": _pub(p, "calling_station-1-0"), "button": "call"},
                           {"spot_id": _pub(p, "maniac-1-0"), "button": "call"}]},
    # presenter-only spot
    lambda p: {"answers": [{"spot_id": _pub(p, "calling_station-1-0"), "button": "call"},
                           {"spot_id": _pub(p, "maniac-1-0"), "button": "call"},
                           {"spot_id": _pub(p, "rock-9-9"), "button": "call"}]},
    # disabled button (maniac has no raise)
    lambda p: {"answers": [{"spot_id": _pub(p, "calling_station-1-0"), "button": "call"},
                           {"spot_id": _pub(p, "maniac-1-0"), "button": "raise"},
                           {"spot_id": _pub(p, "rock-1-0"), "button": "call"}]},
    # unknown button, unknown id, real (non-opaque) id
    lambda p: {"answers": [{"spot_id": _pub(p, "calling_station-1-0"), "button": "allin"},
                           {"spot_id": _pub(p, "maniac-1-0"), "button": "call"},
                           {"spot_id": _pub(p, "rock-1-0"), "button": "call"}]},
    lambda p: {"answers": [{"spot_id": "nope", "button": "call"},
                           {"spot_id": _pub(p, "maniac-1-0"), "button": "call"},
                           {"spot_id": _pub(p, "rock-1-0"), "button": "call"}]},
    lambda p: {"answers": [{"spot_id": "calling_station-1-0", "button": "call"},
                           {"spot_id": _pub(p, "maniac-1-0"), "button": "call"},
                           {"spot_id": _pub(p, "rock-1-0"), "button": "call"}]},
    lambda p: {"answers": [{"spot_id": ["x"], "button": "call"}, 1, 2]},
])
def test_grade_poker_submission_rejects_bad_bodies(poker_data, make):
    with pytest.raises(ValueError):
        server_mod.grade_poker_submission(poker_data, make(poker_data))


def test_poker_board_scores_ais_on_the_spots_visitors_played(poker_data):
    results = [
        {"spots": ["calling_station-1-0", "maniac-1-0", "rock-1-0"], "correct": [True, False, True]},
        {"spots": ["calling_station-2-0", "maniac-1-0", "rock-1-0"], "correct": [False, False, False]},
        {"spots": ["gone-1-0"], "correct": [True]},  # a spot no longer in the data is skipped
    ]
    board = server_mod.compute_poker_board(poker_data, results)
    assert board["visitors"] == 3 and board["spots_played"] == 6 and board["distinct_spots"] == 4
    assert board["visitor"] == {"correct": 2, "total": 6, "accuracy": 2 / 6}
    # plain right on cs-1, maniac(x2); coached right on cs-2, maniac(x2), rock(x2)
    assert board["plain"] == {"correct": 3, "total": 6, "accuracy": 0.5}
    assert board["coached"] == {"correct": 5, "total": 6, "accuracy": 5 / 6}


def test_poker_board_with_no_visitors_has_no_accuracy(poker_data):
    board = server_mod.compute_poker_board(poker_data, [])
    assert board["visitors"] == 0 and board["visitor"]["accuracy"] is None and board["coached"]["accuracy"] is None


# ---------- the endpoints ----------


LEAK_KEYS = {"bot", "pool", "presenter", "reason", "seats", "runout", "reveal", "right", "habits", "equity",
             "menu", "seed", "hand_number", "action", "correct", "verdict"}


def all_keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from all_keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from all_keys(v)


@pytest.mark.parametrize("presenter", [False, True])
def test_deal_leaks_no_answer(live, presenter):
    status, reply = get(live + "/api/poker/deal" + ("?presenter=1" if presenter else ""))
    assert status == 200
    assert set(reply) == {"presenter", "spots"}
    assert not LEAK_KEYS & set(all_keys(reply["spots"]))
    text = json.dumps(reply)
    assert not any(bot in text for bot in BOTS)
    for s in reply["spots"]:
        assert set(s) == {"id", "view", "stat", "buttons"} | ({"pick"} if presenter else set())


def test_deal_gives_three_spots_one_per_bot(live):
    spots = deal_ids(live)
    assert len(spots) == 3
    assert sorted(real_id(live, s["id"]).split("-")[0] for s in spots) == sorted(BOTS)
    status, reply = get(live + "/api/poker/deal")
    assert reply["presenter"] is False


def test_presenter_deal_follows_the_pick_numbers(live):
    status, reply = get(live + "/api/poker/deal?presenter=1")
    assert status == 200 and reply["presenter"] is True
    assert [real_id(live, s["id"]) for s in reply["spots"]] == ["rock-9-9", "calling_station-2-0"]
    assert [s["pick"] for s in reply["spots"]] == [1, 2]


@pytest.mark.parametrize("path", ["/poker_data.json", "/./poker_data.json", "/%70oker_data.json",
                                  "/x/../poker_data.json", "/poker_data.json?x=1", "/poker_presenter_spots.json",
                                  "/poker_visitor_results.jsonl",
                                  # macOS's file system ignores case, so these open the same files
                                  "/POKER_DATA.JSON", "/Poker_Data.json", "/poker_data.JSON",
                                  "/Poker_Presenter_Spots.json", "/POKER_PRESENTER_SPOTS.JSON",
                                  "/POKER_VISITOR_RESULTS.JSONL", "/VISITOR_RESULTS.20261201-140104.JSONL",
                                  "/Visitor_Results.jsonl",
                                  # an encoded null makes realpath raise; still a clean 404
                                  "/poker_data.json%00", "/poker_data.json%00.html"])
def test_poker_data_is_never_served_as_a_file(paths, live, path):
    (paths["dir"] / "poker_presenter_spots.json").write_text("{}")
    paths["results"].write_text("{}\n")
    (paths["dir"] / "visitor_results.20261201-140104.jsonl").write_text("{}\n")
    paths["bj_results"].write_text("{}\n")
    assert http(live + "/demo_data.json")[0] == 200
    assert http(live + path)[0] == 404
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(urllib.request.Request(live + path, method="HEAD"), timeout=5)
    assert error.value.code == 404


def test_the_default_poker_data_file_is_hidden_too(tmp_path):
    """The real demo/poker_data.json, served from demo/, is blocked even with other paths configured."""
    paths = {"bj": tmp_path / "d.json", "bj_results": tmp_path / "r.jsonl", "dir": server_mod.DEMO_DIR,
             "data": tmp_path / "other.json", "results": tmp_path / "p.jsonl"}
    server, base = start(paths)
    try:
        assert http(base + "/poker_data.json")[0] == 404
        assert http(base + "/poker_presenter_spots.json")[0] == 404
    finally:
        stop(server)


def test_reveal_gives_the_full_answer_for_one_spot(live, poker_data):
    pub = _pub(poker_data, "rock-1-0")
    status, reply = send(live + "/api/poker/reveal", {"spot_id": pub, "button": "fold"})
    assert status == 200
    full = poker_data["spots"][3]
    assert reply["spot_id"] == pub and reply["button"] == "fold" and reply["right"] is True
    assert reply["reason"] == full["reason"]
    assert reply["seats"] == full["seats"]
    assert reply["seats"]["coached"]["notes"] and "self_check" in reply["seats"]["coached"]
    assert reply["runout"] == full["runout"] and reply["reveal"] == full["reveal"]
    assert send(live + "/api/poker/reveal", {"spot_id": pub, "button": "call"})[1]["right"] is False


def test_reveal_is_not_recorded(live, paths, poker_data):
    send(live + "/api/poker/reveal", {"spot_id": _pub(poker_data, "rock-1-0"), "button": "fold"})
    assert not paths["results"].exists()
    assert get(live + "/api/poker/board")[1]["visitors"] == 0


def test_reveal_works_for_presenter_spots(live, poker_data):
    status, reply = send(live + "/api/poker/reveal", {"spot_id": _pub(poker_data, "rock-9-9"), "button": "call"})
    assert status == 200 and reply["reveal"]["name"] == "The rock"


@pytest.mark.parametrize("body", [
    {"spot_id": "nope", "button": "call"},
    {"spot_id": "rock-1-0", "button": "call"},  # the real id is not accepted
    {"button": "call"},
    {"spot_id": "MANIAC", "button": "raise"},
    {"spot_id": "MANIAC", "button": "allin"},
    {"spot_id": "MANIAC"},
    [],
])
def test_reveal_rejects_unknown_spots_and_disabled_buttons(live, poker_data, body):
    if isinstance(body, dict) and body.get("spot_id") == "MANIAC":
        body = {**body, "spot_id": _pub(poker_data, "maniac-1-0")}
    assert http(live + "/api/poker/reveal", body)[0] == 400


def test_results_are_regraded_stored_and_on_the_board(live, paths, poker_data):
    ids = {bot: (_pub(poker_data, rid), rid) for bot, rid in
           [("calling_station", "calling_station-1-0"), ("maniac", "maniac-1-0"), ("rock", "rock-1-0")]}
    body = answers(ids, {"calling_station": "raise", "maniac": "fold", "rock": "call"})
    for a in body["answers"]:
        a["right"] = True  # the client's claim is ignored
    status, reply = send(live + "/api/poker/results", body)
    assert status == 200
    assert reply["correct"] == [True, False, False]
    assert reply["board"]["visitor"] == {"correct": 1, "total": 3, "accuracy": 1 / 3}
    stored = [json.loads(line) for line in paths["results"].read_text().splitlines()]
    assert len(stored) == 1
    assert stored[0]["spots"] == ["calling_station-1-0", "maniac-1-0", "rock-1-0"]
    assert stored[0]["correct"] == [True, False, False]
    status, board = get(live + "/api/poker/board")
    assert status == 200 and board["visitors"] == 1
    assert board["plain"] == {"correct": 2, "total": 3, "accuracy": 2 / 3}
    assert board["coached"] == {"correct": 2, "total": 3, "accuracy": 2 / 3}
    # the blackjack board is untouched
    assert get(live + "/api/board")[1]["visitors"] == 0


def test_results_from_a_real_deal_round_trip(live, paths):
    ids = by_bot(live)
    status, reply = send(live + "/api/poker/results", answers(ids, {b: "call" for b in BOTS}))
    assert status == 200 and len(reply["correct"]) == 3


def test_results_reject_presenter_only_spots_and_store_nothing(live, paths, poker_data):
    body = {"answers": [{"spot_id": _pub(poker_data, "calling_station-1-0"), "button": "call"},
                        {"spot_id": _pub(poker_data, "maniac-1-0"), "button": "call"},
                        {"spot_id": _pub(poker_data, "rock-9-9"), "button": "call"}]}
    assert http(live + "/api/poker/results", body)[0] == 400
    assert not paths["results"].exists()


def test_poker_board_survives_a_restart(paths, poker_data):
    server, base = start(paths)
    ids = {"calling_station": (_pub(poker_data, "calling_station-1-0"),), "maniac": (_pub(poker_data, "maniac-1-0"),),
           "rock": (_pub(poker_data, "rock-1-0"),)}
    try:
        assert http(base + "/api/poker/results", answers(ids, {b: "call" for b in BOTS}))[0] == 200
    finally:
        stop(server)
    server, base = start(paths)
    try:
        assert get(base + "/api/poker/board")[1]["visitors"] == 1
    finally:
        stop(server)


def post_poker_reset(base, headers=JSON):
    request = urllib.request.Request(base + "/api/poker/reset", data=b"{}", method="POST", headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=5) as reply:
            return reply.status, json.loads(reply.read())
    except urllib.error.HTTPError as error:
        return error.code, None


def test_poker_reset_archives_and_leaves_blackjack_alone(live, paths, poker_data):
    ids = {b: (_pub(poker_data, rid),) for b, rid in
           [("calling_station", "calling_station-1-0"), ("maniac", "maniac-1-0"), ("rock", "rock-1-0")]}
    assert http(live + "/api/poker/results", answers(ids, {b: "call" for b in BOTS}))[0] == 200
    paths["bj_results"].write_text('{"deals": ["a"], "correct": [true]}\n')
    before = paths["results"].read_text()
    status, reply = post_poker_reset(live)
    assert status == 200 and reply["board"]["visitors"] == 0
    archives = sorted(paths["dir"].glob("poker_visitor_results.*.jsonl"))
    assert len(archives) == 1 and reply["archived"] == archives[0].name
    assert re.fullmatch(r"poker_visitor_results\.\d{8}-\d{6}\.jsonl", archives[0].name)
    assert archives[0].read_text() == before and not paths["results"].exists()
    assert paths["bj_results"].exists() and not list(paths["dir"].glob("visitor_results.*.jsonl"))
    assert http(live + "/" + archives[0].name)[0] == 404
    # an empty board resets to nothing archived
    assert post_poker_reset(live)[1]["archived"] is None


# ---------- safeguards ----------


POKER_POSTS = ["/api/poker/reveal", "/api/poker/results", "/api/poker/reset"]


@pytest.mark.parametrize("path", POKER_POSTS)
@pytest.mark.parametrize("origin", ["https://evil.example", "null"])
def test_poker_posts_from_another_site_are_refused(live, paths, path, origin):
    assert post(live, path, {}, {**JSON, "Origin": origin}) == 403


@pytest.mark.parametrize("path", POKER_POSTS)
@pytest.mark.parametrize("kind", [None, "text/plain"])
def test_poker_posts_that_are_not_json_are_refused(live, path, kind):
    assert post(live, path, {}, {} if kind is None else {"Content-Type": kind}) == 415


def test_poker_post_from_the_demo_page_is_allowed(paths, poker_data):
    server, base = start(paths)
    port = server.server_address[1]
    try:
        body = {"spot_id": _pub(poker_data, "maniac-1-0"), "button": "call"}
        assert post(base, "/api/poker/reveal", body, {**JSON, "Origin": f"http://localhost:{port}"}) == 200
    finally:
        stop(server)


@pytest.mark.parametrize("body,length", [(b"{}", "abc"), (b"", "0"), (b"{}", "99999999"), (b"not json", None)])
def test_poker_malformed_posts_get_400(live, paths, body, length):
    import http.client
    host, port = live.rsplit("/", 1)[1].split(":")
    for path in ("/api/poker/reveal", "/api/poker/results"):
        conn = http.client.HTTPConnection(host, int(port), timeout=5)
        try:
            conn.putrequest("POST", path)
            conn.putheader("Content-Type", "application/json")
            conn.putheader("Content-Length", length if length is not None else str(len(body)))
            conn.endheaders()
            conn.send(body)
            assert conn.getresponse().status == 400
        finally:
            conn.close()
    assert not paths["results"].exists()


def test_missing_poker_data_gives_503_but_the_server_runs(paths):
    paths["data"].unlink()
    server, base = start(paths)
    try:
        assert http(base + "/api/board")[0] == 200
        assert http(base + "/api/poker/deal")[0] == 503
        assert http(base + "/api/poker/board")[0] == 503
        assert http(base + "/api/poker/reveal", {"spot_id": "x", "button": "call"})[0] == 503
        assert http(base + "/api/poker/results", {"answers": []})[0] == 503
        assert http(base + "/api/poker/reset", {})[0] == 503
    finally:
        stop(server)


def test_poker_data_is_reloaded_when_it_changes(paths, poker_data):
    server, base = start(paths)
    try:
        assert len(get(base + "/api/poker/deal?presenter=1")[1]["spots"]) == 2
        for s in poker_data["spots"]:
            s["presenter"] = False
        poker_data["spots"][0]["presenter"] = 1
        paths["data"].write_text(json.dumps(poker_data))
        stamp = time.time() + 5
        import os
        os.utime(paths["data"], (stamp, stamp))
        assert len(get(base + "/api/poker/deal?presenter=1")[1]["spots"]) == 1
    finally:
        stop(server)


def test_poker_data_appearing_later_is_picked_up(paths, poker_data):
    paths["data"].unlink()
    server, base = start(paths)
    try:
        assert http(base + "/api/poker/deal")[0] == 503
        paths["data"].write_text(json.dumps(poker_data))
        assert http(base + "/api/poker/deal")[0] == 200
    finally:
        stop(server)


def test_main_starts_without_poker_data(tmp_path, monkeypatch, capsys):
    """main() only warns when poker_data.json is missing (blackjack still needs its data)."""
    bj = tmp_path / "d.json"
    bj.write_text('{"scenarios": []}')
    started = {}

    class FakeServer:
        store = server_mod.DemoStore(bj, tmp_path / "r.jsonl")

        def serve_forever(self):
            started["ok"] = True

        def server_close(self):
            pass

    monkeypatch.setattr(server_mod, "make_server", lambda *a, **k: FakeServer())
    assert server_mod.main(["--data", str(bj), "--poker-data", str(tmp_path / "missing.json")]) == 0
    assert started["ok"]
    assert "poker" in capsys.readouterr().err.lower()
