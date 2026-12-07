import unittest
from game import MafiaGame

class GameTests(unittest.TestCase):
    def setUp(self):
        self.messages=[]
        self.game=MafiaGame(lambda pid,msg:self.messages.append((pid,msg)),lambda room,msg:self.messages.append((room,msg)))
        for i in range(5): self.game.join_room(f'p{i}',f'Player{i}','TEST')
        self.room=self.game.rooms['TEST']
    def test_join_and_host(self):
        self.assertEqual(self.room.host_id,'p0'); self.assertEqual(len(self.room.players),5)
    def test_roles_assigned_and_private(self):
        self.game.start_game(self.room,'p0')
        roles=[p.role for p in self.room.players.values()]
        self.assertEqual(roles.count('mafia'),1); self.assertEqual(roles.count('doctor'),1); self.assertEqual(roles.count('detective'),1)
        mafia=next(p for p in self.room.players.values() if p.role=='mafia')
        villager=next(p for p in self.room.players.values() if p.role=='villager')
        self.assertEqual(self.game.state_for(self.room,mafia)['role'],'mafia')
        self.assertEqual(self.game.state_for(self.room,villager)['role'],'villager')
        self.assertEqual(self.game.state_for(self.room,villager)['mafia_allies'],[])
    def test_only_host_starts(self):
        self.game.start_game(self.room,'p1')
        self.assertEqual(self.room.phase,'lobby')
    def test_night_actions_advance_to_day(self):
        self.game.start_game(self.room,'p0')
        mafia=next(p for p in self.room.players.values() if p.role=='mafia')
        doctor=next(p for p in self.room.players.values() if p.role=='doctor')
        detective=next(p for p in self.room.players.values() if p.role=='detective')
        target=next(p for p in self.room.players.values() if p.role=='villager')
        self.game.action(self.room,mafia,target.id)
        self.game.action(self.room,doctor,target.id)
        other=next(p for p in self.room.players.values() if p.id not in (detective.id,))
        self.game.action(self.room,detective,other.id)
        self.assertEqual(self.room.phase,'day')
        self.assertTrue(target.alive)  # Doctor protected the Mafia target.
        if self.room.timer: self.room.timer.cancel()

    def test_mafia_win_condition(self):
        self.game.start_game(self.room,'p0')
        for p in self.room.players.values(): p.role='mafia' if p.id=='p0' else 'villager'
        self.room.players['p1'].alive=False; self.room.players['p2'].alive=False; self.room.players['p3'].alive=False
        self.assertTrue(self.game.check_win(self.room)); self.assertEqual(self.room.winner,'mafia')

if __name__=='__main__': unittest.main()
