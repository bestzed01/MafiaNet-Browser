# MafiaNet Browser — Multiplayer Mafia over TCP/WebSocket

**Course:** Homework 2 — Socket Programming  
**Language:** Python 3 + HTML/CSS/JavaScript  
**Networking:** TCP sockets, HTTP/1.1, WebSocket (RFC 6455)  
**Dependencies:** Python standard library only

MafiaNet Browser is a small browser-based multiplayer Mafia game. The Python server accepts TCP connections, serves the web interface over HTTP, upgrades `/ws` connections to WebSocket, parses masked client frames, and routes JSON game messages. The browser handles the user interface.

> **Important:** This is a classroom implementation of the WebSocket protocol sufficient for the included client. It supports text frames, close, ping/pong and payload lengths up to 64 KiB. It intentionally rejects fragmented frames and does not claim to be a production-grade general-purpose WebSocket server.

## 1. Team details — Team 3

| Member | Student ID | Assigned responsibility / review owner |
|---|---|---|
| HAYITOV SAIDUMARBEK KHUSHVAKT UGL | 24013661 | Main coordinator (MC); coordinate the project, review the overall architecture and integration, maintain the protocol/project documentation, and lead the live demonstration. |
| RAMAZAN ZAGYPAR | 24013669 | Review and explain the networking layer in `server.py`: TCP connection handling, HTTP responses, WebSocket upgrade/frame handling, and client connection management. |
| URALOV DAMIRJON ALISHEROVICH | 25013378 | Review and explain game behavior in `game.py` and the browser UI in `static/`; run functional checks for roles, phases, actions, chat, and voting. |

These are the team's assigned responsibility areas for review and presentation. Each member should inspect the relevant files, verify the behavior they will explain, and be able to answer questions about that area. The project was developed with AI assistance; do not describe AI-generated implementation as individually hand-written work.

## 2. Run the project

Requirements: Python 3.10+ and a modern browser. No pip installation is required.

```bash
python server.py
```

Open **http://localhost:8080**. Enter a nickname and room code. Open the same URL in at least three more browser windows (use different nicknames and the same room code). The host presses **Start game** once four players have joined.

To use a different port:

```bash
# Windows PowerShell
$env:PORT=8081; python server.py

# macOS/Linux
PORT=8081 python server.py
```

To allow other computers on the same Wi-Fi to join, find the host computer's LAN IP and open `http://HOST_LAN_IP:8080` on the other devices. Allow Python through the private-network firewall if prompted.

## 3. Game rules

- 4–6 players: one Mafia, one Doctor, one Detective, remaining players are Villagers.
- 7–10 players: two Mafia, one Doctor, one Detective, remaining players are Villagers.
- Night: Mafia selects a target; Doctor selects someone to protect; Detective investigates a player. The Detective receives the result privately.
- Day: players discuss in public chat.
- Vote: living players vote to eliminate another living player. A tie eliminates nobody.
- Win: Town wins when no Mafia remain. Mafia wins when Mafia equal or outnumber the remaining Town.
- Mafia members can use a private Mafia chat at night. Role information is sent individually; the public player list never contains roles.

Phase timers: Night 35 seconds, discussion 45 seconds, voting 25 seconds. The game advances early when all required night actions or all living-player votes are received.

## 4. Network protocol

The application uses TCP as its transport. A browser first requests `/` using HTTP/1.1. For `/ws`, it sends a WebSocket upgrade request. The server calculates `Sec-WebSocket-Accept` as Base64(SHA-1(client key + WebSocket GUID)) and returns `101 Switching Protocols`.

After the upgrade, the connection carries WebSocket frames. Browser-to-server frames are masked as required by RFC 6455; server-to-browser frames are unmasked. The server handles text, close, ping and pong opcodes. Text payloads are UTF-8 JSON objects with a `type` field.

| Client message | Purpose |
|---|---|
| `{"type":"join","name":"Said","room":"SEJONG"}` | Join/create a room |
| `{"type":"start"}` | Host starts the game |
| `{"type":"action","target":"player-id"}` | Submit a night action |
| `{"type":"vote","target":"player-id"}` | Vote during voting phase |
| `{"type":"chat","text":"...","channel":"public"}` | Public chat |
| `{"type":"chat","text":"...","channel":"mafia"}` | Mafia-only night chat |
| `{"type":"return_lobby"}` | Return after game over |

TCP is a byte stream, so the server's `recv_exact` helper reads the exact number of bytes needed for a frame header, extended length, mask and payload. It does not assume that one `recv()` call equals one complete frame.

## 5. Architecture

```text
Browser A ── TCP / HTTP + WebSocket ──┐
Browser B ── TCP / HTTP + WebSocket ──┼── server.py ── game.py
Browser C ── TCP / HTTP + WebSocket ──┤      │
Browser D ── TCP / HTTP + WebSocket ──┘      └── static/index.html
                                                static/client.js
                                                static/style.css
```

- `server.py`: TCP listener, HTTP static-file serving, WebSocket handshake, frame parsing/encoding, client registry and JSON routing.
- `game.py`: Player/Room models, room management, private per-player state, roles, game phases, actions, voting, chat and win conditions.
- `static/index.html`: entry form, lobby, game screen and game-over screen.
- `static/client.js`: WebSocket client, UI rendering, player actions and chat.
- `static/style.css`: responsive visual design and night/day themes.
- `tests/`: frame, HTTP response and game-logic tests.

## 6. Tests

```bash
python -m unittest discover -s tests -v
```

The tests check WebSocket server-frame encoding, masked client-frame decoding (including extended lengths), HTTP static serving, role assignment, host-only start, per-player role state and a Mafia win condition. Also perform a manual four-browser test before the live demonstration; automated unit tests do not replace an end-to-end browser test.

## 7. Suggested 15-minute demo

1. **2 min:** Explain TCP listener, HTTP static response and WebSocket upgrade.
2. **2 min:** Show four browser windows joining the same room; identify the host.
3. **2 min:** Start the game and show that each browser receives only its own role.
4. **3 min:** Demonstrate Mafia/Doctor/Detective night actions and private Detective result.
5. **2 min:** Demonstrate public chat and Mafia-only chat.
6. **2 min:** Demonstrate day discussion and voting, including elimination/win condition.
7. **2 min:** Explain frame masking, `recv_exact`, thread-per-client, locks and tests.

## 8. Limitations and honest claims

- This is a small classroom prototype, not a production game server.
- The WebSocket implementation handles the subset required by this client; fragmented frames are rejected. The 64 KiB limit is intentional.
- The current version hosts rooms in memory; a server restart loses active games.
- There is no login, TLS, persistence, moderation or rate limiting.
- The browser UI uses a Google Fonts import when internet access is available; system fonts remain as fallbacks.
- The project is built with AI assistance. Every team member must inspect and understand their claimed contribution before submission.
