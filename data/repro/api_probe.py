import royalesim, inspect
b = royalesim.Battle(card_names=None, slot_of_k=[[0,1,2],[0,1,2]])
print([m for m in dir(b) if not m.startswith('_')])
print('Battle doc:', (royalesim.Battle.__doc__ or '')[:500])
import royaleimitate
print('royaleimitate exports:', [x for x in dir(royaleimitate) if not x.startswith('_')])
from royaleimitate.replays import from_replays
print('from_replays sig:', inspect.signature(from_replays))
