import inspect, royalegym
print([x for x in dir(royalegym) if not x.startswith('_')][:40])
from royalegym import make_env
print('make_env sig', inspect.signature(make_env))
env = make_env()
from royaleimitate.replays import _battle_env
battle = _battle_env(env)
print('battle type', type(battle))
print('has engine', hasattr(battle, 'engine'), 'has action_parser', hasattr(battle, 'action_parser'), 'has battle_state', hasattr(battle, 'battle_state'))
print('n cards', len(list(battle.engine.cards())))
st = battle.battle_state
print('state attrs', [a for a in dir(st) if not a.startswith('_')][:20])
print('tick', getattr(st, 'tick', None))
