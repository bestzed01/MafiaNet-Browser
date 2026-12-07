"""Thread-safe Mafia game state for the browser/WebSocket server."""
from __future__ import annotations
import random, threading, time
from dataclasses import dataclass, field

@dataclass
class Player:
    id: str
    name: str
    role: str = ""
    alive: bool = True
    room: str = ""

@dataclass
class Room:
    code: str
    players: dict[str, Player] = field(default_factory=dict)
    phase: str = "lobby"
    host_id: str | None = None
    lock: threading.RLock = field(default_factory=threading.RLock)
    mafia_target: str | None = None
    mafia_choices: dict[str, str] = field(default_factory=dict)
    doctor_target: str | None = None
    votes: dict[str, str] = field(default_factory=dict)
    investigated: set[str] = field(default_factory=set)
    winner: str | None = None
    timer: threading.Timer | None = None
    night_actions: set[str] = field(default_factory=set)
    phase_deadline: float = 0.0

class MafiaGame:
    def __init__(self, send_to, broadcast):
        self.rooms: dict[str, Room] = {}
        self.player_rooms: dict[str, str] = {}
        self.send_to = send_to
        self.broadcast = broadcast
        self.guard = threading.RLock()

    def _send(self, pid, typ, **data): self.send_to(pid, {"type": typ, **data})
    def _broadcast(self, room_obj, typ, **data): self.broadcast(room_obj.code, {"type": typ, **data})
    def _error(self, pid, message): self._send(pid, "error", message=message)

    def on_message(self, pid, msg):
        if not isinstance(msg, dict) or not isinstance(msg.get("type"), str):
            self._error(pid, "Invalid message format"); return
        typ = msg["type"]
        if typ == "join": self.join_room(pid, msg.get("name", ""), msg.get("room", "")); return
        code = self.player_rooms.get(pid)
        room = self.rooms.get(code) if code else None
        if not room: self._error(pid, "Join a room first"); return
        with room.lock:
            p = room.players.get(pid)
            if not p: self._error(pid, "Player not found"); return
            if typ == "start": self.start_game(room, pid)
            elif typ == "action": self.action(room, p, msg.get("target", ""))
            elif typ == "vote": self.vote(room, p, msg.get("target", ""))
            elif typ == "chat": self.chat(room, p, msg.get("text", ""), msg.get("channel", "public"))
            elif typ == "return_lobby": self.return_lobby(room, pid)
            else: self._error(pid, "Unknown command")

    def join_room(self, pid, name, code):
        name = str(name).strip()[:18]; code = str(code).strip().upper()[:8]
        if not name or not code: self._error(pid, "Enter a nickname and room code"); return
        with self.guard:
            if pid in self.player_rooms: self._error(pid, "You already joined a room"); return
            room = self.rooms.setdefault(code, Room(code))
        with room.lock:
            if room.phase != "lobby": self._error(pid, "Game already started"); return
            if len(room.players) >= 10: self._error(pid, "Room is full (10 players maximum)"); return
            if any(x.name.lower() == name.lower() for x in room.players.values()): self._error(pid, "Nickname already taken"); return
            player = Player(pid, name, room=code); room.players[pid] = player
            self.player_rooms[pid] = code
            if room.host_id is None: room.host_id = pid
            self._broadcast(room, "lobby", room=code, host=room.host_id, players=self.public_players(room))
            self._send(pid, "joined", player_id=pid, room=code, host=(room.host_id == pid))

    def public_players(self, room):
        return [{"id": p.id, "name": p.name, "alive": p.alive, "is_you": False} for p in room.players.values()]

    def state_for(self, room, player):
        players = self.public_players(room)
        for item in players: item["is_you"] = item["id"] == player.id
        allies = [p.name for p in room.players.values() if p.role == "mafia" and p.id != player.id] if player.role == "mafia" else []
        return {"type":"state", "room":room.code, "phase":room.phase, "players":players,
                "role":player.role or None, "host":room.host_id, "is_host":player.id == room.host_id,
                "mafia_allies":allies, "winner":room.winner,
                "can_act":player.alive and room.phase == "night" and player.role in ("mafia","doctor","detective") and player.id not in room.night_actions,
                "can_vote":player.alive and room.phase == "vote" and player.id not in room.votes,
                "seconds_left":max(0, int(room.phase_deadline-time.time())) if room.phase_deadline else 0}

    def push_states(self, room):
        for p in room.players.values(): self._send(p.id, "state", state=self.state_for(room,p))

    def start_game(self, room, pid):
        if pid != room.host_id: self._error(pid, "Only the host can start"); return
        if len(room.players) < 4: self._error(pid, "At least 4 players are required"); return
        players = list(room.players.values()); random.shuffle(players)
        mafia_count = 2 if len(players) >= 7 else 1
        roles = ["mafia"] * mafia_count + ["doctor", "detective"] + ["villager"] * (len(players)-mafia_count-2)
        random.shuffle(roles)
        for p, role in zip(players, roles): p.role, p.alive = role, True
        room.winner = None
        self.start_night(room)

    def action(self, room, player, target):
        if room.phase != "night" or not player.alive: self._error(player.id, "You cannot act now"); return
        target = str(target)
        victim = room.players.get(target)
        if not victim or not victim.alive: self._error(player.id, "Choose a living player"); return
        if player.id in room.night_actions: self._error(player.id, "You already acted this night"); return
        if player.role == "mafia":
            if victim.role == "mafia": self._error(player.id, "Mafia cannot target a teammate"); return
            room.mafia_choices[player.id] = target
            self._broadcast(room, "event", text="The Mafia has submitted its choice.", private_role="mafia")
        elif player.role == "doctor": room.doctor_target = target; self._send(player.id,"event",text=f"You chose to protect {victim.name}.")
        elif player.role == "detective":
            if target == player.id: self._error(player.id,"You cannot investigate yourself"); return
            self._send(player.id, "private", text=f"Investigation: {victim.name} is {'MAFIA' if victim.role == 'mafia' else 'NOT mafia'}.")
        else: self._error(player.id, "Your role has no night action"); return
        room.night_actions.add(player.id)
        self.push_states(room)
        required = {p.id for p in room.players.values() if p.alive and p.role in ("mafia", "doctor", "detective")}
        if required.issubset(room.night_actions): self.resolve_night(room)

    def resolve_night(self, room):
        with room.lock:
            if room.phase != "night": return
            choices = list(room.mafia_choices.values())
            if choices:
                counts = {choice: choices.count(choice) for choice in set(choices)}
                top = max(counts.values())
                selected = [target for target, count in counts.items() if count == top]
                room.mafia_target = selected[0] if len(selected) == 1 else None
            victim = room.players.get(room.mafia_target) if room.mafia_target else None
            if victim and victim.alive and room.mafia_target != room.doctor_target:
                victim.alive = False; text = f"Morning: {victim.name} was eliminated during the night."
            else: text = "Morning: nobody was eliminated."
            room.mafia_target = room.doctor_target = None; room.mafia_choices.clear(); room.night_actions.clear()
            if room.timer: room.timer.cancel(); room.timer = None
            self._broadcast(room,"event",text=text)
            if self.check_win(room): return
            self.start_day(room)

    def start_night(self, room):
        if room.timer: room.timer.cancel()
        room.phase = "night"; room.mafia_target = room.doctor_target = None; room.mafia_choices.clear(); room.night_actions.clear()
        room.phase_deadline=time.time()+35
        room.timer = threading.Timer(35, self.resolve_night, args=(room,)); room.timer.daemon=True; room.timer.start()
        self._broadcast(room,"event",text="Night falls. Special roles, choose your actions."); self.push_states(room)

    def start_day(self, room):
        room.phase = "day"; room.phase_deadline=time.time()+45
        room.timer = threading.Timer(45, self.start_vote, args=(room,)); room.timer.daemon=True; room.timer.start()
        self._broadcast(room,"event",text="Day begins. Discuss who might be Mafia."); self.push_states(room)

    def start_vote(self, room):
        with room.lock:
            if room.phase != "day": return
            room.phase = "vote"; room.votes.clear(); room.phase_deadline=time.time()+25
            room.timer = threading.Timer(25, self.resolve_vote, args=(room,)); room.timer.daemon=True; room.timer.start()
            self._broadcast(room,"event",text="Voting is open. Select a player."); self.push_states(room)

    def resolve_vote(self, room):
        with room.lock:
            if room.phase != "vote": return
            counts = {}
            for choice in room.votes.values(): counts[choice] = counts.get(choice,0)+1
            if counts:
                best=max(counts.values()); winners=[k for k,v in counts.items() if v==best]
                if len(winners)==1:
                    victim=room.players.get(winners[0])
                    if victim and victim.alive:
                        victim.alive=False; self._broadcast(room,"event",text=f"{victim.name} was voted out. Their role was {victim.role}.")
                else: self._broadcast(room,"event",text="The vote ended in a tie. Nobody was eliminated.")
            else: self._broadcast(room,"event",text="Nobody voted. No one was eliminated.")
            if self.check_win(room): return
            self.start_night(room)

    def vote(self, room, player, target):
        if room.phase != "vote" or not player.alive: self._error(player.id,"Voting is not open"); return
        target = str(target); victim = room.players.get(target)
        if not victim or not victim.alive or target == player.id: self._error(player.id,"Choose another living player"); return
        if player.id in room.votes: self._error(player.id,"You already voted"); return
        room.votes[player.id] = target
        living = [p for p in room.players.values() if p.alive]
        self._broadcast(room,"event",text=f"Vote received ({len(room.votes)}/{len(living)}).")
        self.push_states(room)
        if len(room.votes) >= len(living): self.resolve_vote(room)

    def chat(self, room, player, text, channel):
        text = str(text).strip()[:500]
        if not text or not player.alive: self._error(player.id,"Message cannot be sent"); return
        if channel == "mafia":
            if player.role != "mafia" or room.phase != "night": self._error(player.id,"Mafia chat is only available to Mafia at night"); return
            for p in room.players.values():
                if p.role == "mafia": self._send(p.id,"chat",name=player.name,text=text,channel="mafia")
        else:
            if room.phase not in ("lobby","day","vote"): self._error(player.id,"Public chat is closed at night"); return
            self._broadcast(room,"chat",name=player.name,text=text,channel="public")

    def check_win(self, room):
        alive = [p for p in room.players.values() if p.alive]
        mafia = sum(p.role == "mafia" for p in alive); town = len(alive)-mafia
        if mafia == 0: room.winner = "town"
        elif mafia >= town: room.winner = "mafia"
        else: return False
        room.phase = "game_over"
        if room.timer: room.timer.cancel(); room.timer=None
        room.phase_deadline=0
        self._broadcast(room,"game_over",winner=room.winner,players=[{"name":p.name,"role":p.role,"alive":p.alive} for p in room.players.values()])
        return True

    def return_lobby(self, room, pid):
        if room.phase != "game_over": self._error(pid,"The game is still running"); return
        room.phase="lobby"; room.winner=None; room.votes.clear(); room.phase_deadline=0
        for p in room.players.values(): p.role=""; p.alive=True
        self._broadcast(room,"lobby",room=room.code,host=room.host_id,players=self.public_players(room))

    def on_disconnect(self, pid):
        code = self.player_rooms.pop(pid, None)
        if not code: return
        room = self.rooms.get(code)
        if not room: return
        with room.lock:
            p = room.players.pop(pid, None)
            if p and p.alive: p.alive=False
            if room.host_id == pid: room.host_id = next(iter(room.players), None)
            if not room.players: self.rooms.pop(code,None); return
            self._broadcast(room,"event",text=f"{p.name if p else 'A player'} disconnected.")
            if room.phase not in ("lobby","game_over") and not self.check_win(room): self.push_states(room)
            else: self._broadcast(room,"lobby",room=room.code,host=room.host_id,players=self.public_players(room))
