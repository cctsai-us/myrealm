"""遊戲 › 規則 › NPC (owner 12-03): the comparison table — per NPC character kind and level, how many there are and
their era.json mean stats, next to the rule's range (level_stat_ranges). Reads era.json through the era controller."""
from controller import era, npc_stats, setting                       # era.json per era; the kinds; settings (Repo inside)


def stats(db) -> dict:
    """{ranges: level_stat_ranges.stats, stamina_max, kinds: {rift|fig|starter: {lv: {n, mean: {stat: x}}}}} over every era."""
    acc: dict = {k: {} for k in npc_stats.KINDS}                     # kind -> lv -> [n, sums]
    for e in era.eras(db):
        u = (era.get_data(db, e["code"]) or {}).get("universe") or {}
        for kind, get in npc_stats.KINDS.items():
            for x in get(u):
                st = x.get("stats") or {}
                if not all(isinstance(st.get(k), (int, float)) for k in npc_stats.STATS):
                    continue                                         # no era.json stats: not in the mean
                a = acc[kind].setdefault(str(int(x.get("level") or 1)), [0, {k: 0.0 for k in npc_stats.STATS}])
                a[0] += 1
                for k in npc_stats.STATS:
                    a[1][k] += st[k]
    return {"ranges": (setting.get(db, "level_stat_ranges", None) or {}).get("stats") or {},
            "stamina_max": setting.get(db, "stamina_max", None),
            "kinds": {kind: {lv: {"n": n, "mean": {k: v / n for k, v in s.items()}} for lv, (n, s) in sorted(lvs.items())}
                      for kind, lvs in acc.items()}}
