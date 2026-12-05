
import json, glob, os, collections, statistics, math
import pyarrow.parquet as pq
import numpy as np

FILES = ['data/raw/replays_part-000000.parquet'] + [f'data/raw/il/replays_part-00000{i}.parquet' for i in (1,2,3)]
rows = []
for p in FILES:
    with pq.ParquetFile(p) as f:
        for batch in f.iter_batches(batch_size=1024, columns=['replay_tag','battle_type','game_mode','result','team_crowns','opponent_crowns','event_count','warning_count','payload_json','requested_player_tag']):
            rows.extend(batch.to_pylist())
print('rows_total', len(rows), 'files', len(FILES))
cnt = collections.Counter(r['replay_tag'] for r in rows)
print('unique_tags', len(cnt), 'dup_dist', dict(collections.Counter(cnt.values())))
print('empty_player_tag_share', round(sum(1 for r in rows if not r['requested_player_tag'])/len(rows), 3))
print('warning_count>0 share', round(sum(1 for r in rows if r['warning_count']>0)/len(rows), 4))

# dedupe: first row per tag
seen = {}
for r in rows:
    if r['replay_tag'] not in seen:
        seen[r['replay_tag']] = r
battles = list(seen.values())
print('battles', len(battles))
out = {}

# card catalogue from royalesim (143 cards, cost at index 2)
import royalesim
b0 = royalesim.Battle(card_names=None, slot_of_k=[[0,1,2],[0,1,2]])
cats = json.loads(b0.catalogue_json())
def norm(s):
    return ''.join(ch for ch in s.lower() if ch.isalnum())
cost = {}
for row in cats:
    cost[norm(row[0])] = row[2]
def base_key(k):
    if not k: return None
    k = k.lower()
    for suf in ('-ev1','-ev2','-ev3','-hero','-hero1'):
        if k.endswith(suf): k = k[:-len(suf)]
    return k
def card_cost(k):
    bk = base_key(k)
    return cost.get(norm(bk)) if bk else None

btype = collections.Counter(); gmode = collections.Counter()
durations = []; crowns_joint = collections.Counter()
res = collections.Counter()
deck_team = collections.Counter(); deck_opp = collections.Counter()
card_in_deck = collections.Counter(); card_plays = collections.Counter()
levels = collections.Counter(); level_by_card = collections.defaultdict(list)
ev_per_battle = []; plays_team = []; plays_opp = []
gaps_team = []; gaps_opp = []
phase_plays = collections.defaultdict(lambda: [0,0])  # bucket -> [team, opp]
leak_team = []; leak_opp = []; win_by_leak = collections.defaultdict(lambda: [0,0])
hp_total_team = []; hp_total_opp = []
cycle_elixir = []; avg_elixir = []
plays_per_min = collections.defaultdict(lambda: [0,0])
time_of_play_team = []
cost_spent_team = []; cost_spent_opp = []
tower_nowin = 0
kinds = collections.Counter()
winres = collections.Counter()

for b in battles:
    p = json.loads(b['payload_json'])
    bt = b['battle_type']; btype[bt] += 1; gmode[b['game_mode']] += 1
    dur = p['replay']['duration']['timeline_seconds']
    durations.append(dur)
    tc = b['team_crowns']; oc = b['opponent_crowns']
    crowns_joint[(tc, oc)] += 1
    res[b['result']] += 1
    team = p['battle']['team']['players'][0]; opp = p['battle']['opponent']['players'][0]
    dt = tuple(sorted(x['card_key'] for x in team['deck']))
    do = tuple(sorted(x['card_key'] for x in opp['deck']))
    deck_team[dt] += 1; deck_opp[do] += 1
    for side, pl in (('team', team), ('opp', opp)):
        for c in pl['deck']:
            card_in_deck[base_key(c['card_key'])] += 1
            levels[c['level']] += 1
            level_by_card[base_key(c['card_key'])].append(c['level'])
    lt = team.get('elixir_leaked'); lo = opp.get('elixir_leaked')
    if lt is not None: leak_team.append(lt)
    if lo is not None: leak_opp.append(lo)
    hp_total_team.append(team.get('final_tower_hitpoints', {}).get('total'))
    hp_total_opp.append(opp.get('final_tower_hitpoints', {}).get('total'))
    cycle_elixir.append(team.get('four_card_cycle_elixir'))
    avg_elixir.append((team.get('average_elixir'), opp.get('average_elixir')))
    ev = p.get('events') or []
    ev_per_battle.append(len(ev))
    if not ev: continue
    ev_sorted = sorted(ev, key=lambda e: (e['side'], e['replay_tick_20hz']))
    team_ev = [e for e in ev if e['side'] == 'team']
    opp_ev = [e for e in ev if e['side'] != 'team']
    plays_team.append(len(team_ev)); plays_opp.append(len(opp_ev))
    for name, evs, gaps, phase_key in (('team', team_ev, gaps_team, 0), ('opp', opp_ev, gaps_opp, 1)):
        ticks = sorted(e['replay_tick_20hz'] for e in evs)
        for a, c in zip(ticks, ticks[1:]):
            gaps.append((c - a) / 20.0)
        csum = 0.0
        for e in evs:
            bk = base_key(e['card_key'])
            kinds[e.get('kind')] += 1
            if bk: card_plays[bk] += 1
            t = e['replay_tick_20hz'] / 20.0
            c = card_cost(e['card_key']); csum += (c or 0)
            if name == 'team': time_of_play_team.append(t)
            if t < 120: phase_plays['reg_0_120'][0 if name=='team' else 1] += 1
            elif t < 180: phase_plays['double_120_180'][0 if name=='team' else 1] += 1
            else: phase_plays['ot_180+'][0 if name=='team' else 1] += 1
            m = int(t // 60)
            plays_per_min[m][0 if name=='team' else 1] += 1
        if name == 'team': cost_spent_team.append(csum)
        else: cost_spent_opp.append(csum)
    # win rate by team leaked quartile later

def pct(a, qs=(0,1,5,25,50,75,95,99,100)):
    a = np.asarray([x for x in a if x is not None], dtype=float)
    return {str(q): round(float(np.percentile(a, q)), 2) for q in qs} | {'mean': round(float(a.mean()), 2), 'n': int(a.size)}

out['n_battles'] = len(battles)
out['battle_type'] = dict(btype.most_common())
out['game_mode'] = dict(gmode.most_common())
out['duration_s'] = pct(durations)
out['dur_ge_120'] = round(sum(1 for d in durations if d >= 120)/len(durations), 3)
out['dur_ge_180'] = round(sum(1 for d in durations if d >= 180)/len(durations), 3)
out['dur_lt_60'] = round(sum(1 for d in durations if d < 60)/len(durations), 3)
out['crowns_joint'] = {f'{k[0]}-{k[1]}': v for k, v in crowns_joint.most_common(12)}
out['result'] = dict(res)
out['three_crown_share'] = round(sum(1 for b in battles if b['team_crowns'] == 3 or b['opponent_crowns'] == 3)/len(battles), 3)
out['one_crown_win_share'] = round(sum(1 for b in battles if (b['team_crowns'] == 1 and b['result'] == 'victory') or (b['opponent_crowns'] == 1 and b['result'] == 'defeat'))/len(battles), 3)
out['event_count'] = pct(ev_per_battle)
out['plays_per_side'] = {'team': pct(plays_team), 'opp': pct(plays_opp)}
out['gap_s'] = {'team': pct(gaps_team, (1,5,10,25,50,75,90,95,99)), 'opp': pct(gaps_opp, (1,5,10,25,50,75,90,95,99))}
out['gap_lt_1s_share'] = round(sum(1 for g in gaps_team if g < 1.0)/len(gaps_team), 3)
out['phase_plays_total'] = dict(phase_plays)
out['leak'] = {'team': pct(leak_team), 'opp': pct(leak_opp)}
out['hp_total'] = {'team': pct(hp_total_team), 'opp': pct(hp_total_opp)}
out['cycle_elixir'] = pct(cycle_elixir)
out['avg_elixir_team'] = pct([a[0] for a in avg_elixir if a[0] is not None])
out['avg_elixir_opp'] = pct([a[1] for a in avg_elixir if a[1] is not None])
out['plays_per_min_by_minute'] = {str(k): v for k, v in sorted(plays_per_min.items()) if k < 8}
out['card_deck_usage_top30'] = card_in_deck.most_common(30)
out['card_plays_top30'] = card_plays.most_common(30)
out['levels'] = dict(sorted(levels.items()))
out['level16_share'] = round(levels.get(16, 0)/max(1, sum(levels.values())), 3)
out['event_kinds'] = dict(kinds)
out['distinct_decks'] = len(set(deck_team) | set(deck_opp))
all_decks = deck_team + deck_opp
out['top_decks'] = [('/'.join(k), v) for k, v in all_decks.most_common(20)]
out['deck_counter_total'] = sum(all_decks.values())
out['top20_deck_share'] = round(sum(v for _, v in all_decks.most_common(20))/out['deck_counter_total'], 4)
out['decks_n_ge_100'] = sum(1 for k, v in all_decks.items() if v >= 100)
out['decks_n_ge_50'] = sum(1 for k, v in all_decks.items() if v >= 50)
out['decks_n_ge_20'] = sum(1 for k, v in all_decks.items() if v >= 20)
# elixir leak vs result
def wilson(k, n, z=1.96):
    if n == 0: return (0, 0, 0)
    ph = k/n; d = 1 + z*z/n; c = ph + z*z/(2*n); r = z*math.sqrt(ph*(1-ph)/n + z*z/(4*n*n))
    return (round((c-r)/d, 4), round(ph, 4), round((c+r)/d, 4))
leak_win = []
for b in battles:
    p = json.loads(b['payload_json'])
    lt = p['battle']['team']['players'][0].get('elixir_leaked')
    if lt is None: continue
    leak_win.append((lt, 1 if b['result'] == 'victory' else 0))
leak_win.sort(key=lambda x: x[0])
arr = np.array(leak_win)
for lo, hi, label in [(0, 2, '0-2'), (2, 5, '2-5'), (5, 10, '5-10'), (10, 999, '10+')]:
    sub = arr[(arr[:,0] >= lo) & (arr[:,0] < hi)]
    if len(sub): out.setdefault('winrate_by_team_leak', {})[label] = {'n': int(len(sub)), 'win': wilson(int(sub[:,1].sum()), len(sub))}
# spent elixir per minute vs duration
spm = [c/(d/60) for c, d in zip(cost_spent_team, durations) if d > 0]
out['elixir_spent_per_min_team'] = pct(spm, (5,25,50,75,95))
# top decks win rate (n>=100)
deck_side = collections.defaultdict(lambda: [0,0])
for b in battles:
    p = json.loads(b['payload_json'])
    win = 1 if b['result'] == 'victory' else 0
    kt = '/'.join(sorted(x['card_key'] for x in p['battle']['team']['players'][0]['deck']))
    ko = '/'.join(sorted(x['card_key'] for x in p['battle']['opponent']['players'][0]['deck']))
    deck_side[kt][0] += win; deck_side[kt][1] += 1
    deck_side[ko][0] += (1 - win); deck_side[ko][1] += 1
top = sorted([(k, v) for k, v in deck_side.items() if v[1] >= 100], key=lambda x: -x[1][1])[:12]
out['top_deck_winrates_n100'] = [(k, v[1], wilson(v[0], v[1])) for k, v in top]
out['decks_with_winrate_n100'] = len([1 for k, v in deck_side.items() if v[1] >= 100])
out['time_first_play_median'] = round(float(np.median(time_of_play_team)), 2) if time_of_play_team else None
print(json.dumps(out, ensure_ascii=True, default=str)[:12000])
json.dump(out, open('data/analysis_replays.json','w'), ensure_ascii=True, default=str, indent=1)