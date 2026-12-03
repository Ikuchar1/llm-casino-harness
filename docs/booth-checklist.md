# Booth checklist

The operator run-of-show for the demo (blackjack and poker). Run everything from the repo root of a `worktree-ablation-phase` checkout.

## Before

- Plug the laptop in.
- Keep the screen awake: run `caffeinate -dis` in a spare terminal (leave it running), or set display sleep to Never.
- Turn on Do Not Disturb.
- Wi-Fi can be off. The demo works offline.

## Start

- Start the server: `python3 scripts/demo_server.py` (plain `python3` is enough, no venv).
- Confirm the startup line: `Demo at http://localhost:8000/  (N visitors so far, results in ...)`.
- Open Chrome in kiosk mode: `open -a "Google Chrome" --args --kiosk http://localhost:8000` (quit Chrome first, or the flag is ignored).
- Set the browser zoom to 100% (Cmd+0).

## Presenter

- Open `http://localhost:8000/index.html#presenter` (blackjack) or `http://localhost:8000/poker.html#presenter` (poker), or press Shift+Alt+P on a game page.
- Or press and hold the faint gear in the bottom-right corner for about 1.5 seconds (a finger tap does nothing; a mouse click opens it) and flip the Presenter switch.
- Opened by `#presenter` or Shift+Alt+P, presenter mode never times out. Opened from the gear switch, it idles back to attract like a visitor game.
- Exit it afterwards: the Exit presenter button, or Shift+Alt+P.

## Reset the live board

- Per game: hold the gear, then tap Reset live board twice.
- Nothing is deleted. The results file is renamed to a timestamped archive, for example `demo/visitor_results.20261206-101500.jsonl` or `demo/poker_visitor_results.<stamp>.jsonl`.
- To restore: stop the server (Ctrl+C), rename the archive back to `visitor_results.jsonl` (or `poker_visitor_results.jsonl`), start the server again.

## Recover

- The page shows OFFLINE, "Live board offline" or "Connection lost": restart the server. The board survives a restart.
- Stuck in Presenter: press Shift+Alt+P.
- Page stuck: reload (Cmd+R).
- "Port 8000 is busy": an old server is still running. `lsof -ti :8000` prints its process id; stop it with `kill <pid>`.

## Second device

- Start the server with `python3 scripts/demo_server.py --host 0.0.0.0`.
- The startup lines print the LAN URL (`http://<laptop-ip>:8000/`). Open that on the tablet or second machine.
- Both devices must be on the same network, so Wi-Fi must be on for this.

## After

- Visitor results stay on this machine (`demo/*visitor_results*.jsonl`, git-ignored).
- Never copy them into the paper or the report.
