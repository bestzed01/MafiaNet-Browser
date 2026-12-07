# 15-minute live demonstration

## Before the instructor arrives
1. Run `python server.py` and open `http://localhost:8080` in four browser windows.
2. Join the same room with four distinct nicknames.
3. Keep DevTools Network → WS available for the protocol explanation.
4. Run `python -m unittest discover -s tests -v` in a terminal.

## Demonstration sequence
- Show the HTTP page request and explain that the Python TCP server serves `index.html`, CSS and JavaScript.
- Show the WebSocket upgrade request to `/ws` and the server's `101 Switching Protocols` response.
- Join four players and show host-only start control.
- Start the game. Compare role cards across browsers; roles are sent in per-player `state` messages, not broadcast as a shared role list.
- Use Mafia, Doctor and Detective actions. Show the Detective's result only in the Detective's browser.
- Demonstrate public daytime chat and private Mafia night chat.
- Complete a vote and explain elimination and win checking.
- Explain client masking, frame lengths, `recv_exact`, thread-per-client handling and game-state locks.
- Finish by running the automated test command.

## Team speaking split (edit to match actual work)
- Server/WebSocket implementation: explain HTTP, handshake, frame parser, TCP and threading.
- Game engine: explain room/player models, phases, actions, voting and role privacy.
- Frontend: explain browser WebSocket events, JSON message handling, rendering and responsive UI.

Do not claim work that a member did not actually perform. Each member should be able to explain at least one concrete function and its tests.
