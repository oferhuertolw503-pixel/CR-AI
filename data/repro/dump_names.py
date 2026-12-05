
import json, royalesim, collections
b0 = royalesim.Battle(card_names=None, slot_of_k=[[0,1,2],[0,1,2]])
cats = json.loads(b0.catalogue_json())
names = [r[0] for r in cats]
print(len(names))
print(json.dumps(names, ensure_ascii=True))
