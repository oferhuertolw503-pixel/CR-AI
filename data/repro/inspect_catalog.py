import json, royalesim
b = royalesim.Battle(card_names=None, slot_of_k=[[0, 1, 2], [0, 1, 2]])
cats = json.loads(b.catalogue_json())
print('n cards', len(cats), 'type of first', type(cats[0]).__name__)
print(json.dumps(cats[:2], ensure_ascii=True)[:600])
# find a couple of known cards
for row in cats:
    s = json.dumps(row)
    if 'hog' in s.lower() or 'golem' in s.lower():
        print('MATCH', s[:200])
