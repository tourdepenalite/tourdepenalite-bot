"""Sonde 15 : reconstruction du graphe d'objets du fichier de session, ascendance des BTHShooting."""
import base64
import json
import sys
import zlib
from collections import Counter, defaultdict

sys.path.insert(0, ".")
from tdp.ibu import API, Client  # noqa: E402

c = Client()
c.key = c._fetch_key()
RID = "BT2627SWRLCP01SWIN"
info = c.s.get(API + "SessionInfo", params={"RaceId": RID}, headers={"apikey": c.key}, timeout=30).json()
body = c.s.get(info["FullUri"] + "?" + info["SASToken"], timeout=60).text.strip()
b = body[1:] + "=" * (-(len(body) - 1) % 4)
root = json.loads(zlib.decompress(base64.b64decode(b), -15).decode("utf-8-sig"))
print("ROOTKEYS", list(root.keys()), "ops", len(root["O"]))
print("OPCOUNT", Counter(o.get("O") for o in root["O"]))
strings, types, props, coll, dicts, parents = {}, {}, defaultdict(dict), defaultdict(list), defaultdict(dict), defaultdict(list)
for o in root["O"]:
    k = o.get("O")
    if k == 7:
        strings[o["X"]] = o.get("V")
    elif k == 1:
        types[o["I"]] = strings.get(o.get("N"), o.get("N"))
    elif k == 2:
        v = o.get("V")
        props[o["I"]][o["X"]] = v
        if isinstance(v, str) and v.startswith("$:") and v in types:
            parents[v].append((o["I"], o["X"]))
    elif k == 4:
        v = o.get("V")
        if isinstance(v, str) and v.startswith("{"):
            try:
                e = json.loads(v)
                dicts[o["I"]][e.get("KV")] = e.get("VV")
                if isinstance(e.get("VV"), str) and e["VV"].startswith("$:"):
                    parents[e["VV"]].append((o["I"], "[" + str(e.get("KV")) + "]"))
            except Exception:
                pass
        else:
            coll[o["I"]].append(v)
            if isinstance(v, str):
                parents[v].append((o["I"], "[]"))
short = lambda t: (t or "").split(",")[0].split(".")[-1]
parents = defaultdict(list)
for oid, pr in props.items():
    for k, v in pr.items():
        if isinstance(v, str) and v.startswith("$:"):
            parents[v].append((oid, k))
for cid, items in coll.items():
    for v in items:
        if isinstance(v, str) and v.startswith("$:"):
            parents[v].append((cid, "[]"))
g2id = {v: k for k, v in strings.items() if isinstance(v, str) and len(v) == 22}
for did, m in dicts.items():
    for k, v in list(m.items()):
        if isinstance(v, str):
            vid = v if v.startswith("$:") else g2id.get(v)
            if vid:
                m[k] = vid
                parents[vid].append((did, f"[{k}]"))
print("DICT sample", list(dicts.items())[:3])
shootings = [i for i, t in types.items() if short(t) == "BTHShooting"]
for sid in shootings[:3]:
    print("\nCHAIN", sid, props[sid].get("Code"), props[sid].get("Target"))
    cur = sid
    for depth in range(9):
        ps = parents.get(cur) or []
        if not ps:
            print("  (racine)"); break
        pid, via = ps[0]
        scal = {k: v for k, v in props[pid].items() if not (isinstance(v, str) and v.startswith("$:"))}
        refs = {k: v for k, v in props[pid].items() if isinstance(v, str) and v.startswith("$:")}
        print(f"  <- {pid} {short(types.get(pid))} via {via} n_parents={len(ps)} scal={json.dumps(scal, ensure_ascii=False)[:400]} refs={list(refs)[:12]}")
        cur = pid
bth = [i for i, t in types.items() if short(t) == "BTHCompetitor"]
print("\nBTHCompetitor", props[bth[0]] if bth else None)
st = [i for i, t in types.items() if short(t) == "BTHStarter"]
print("BTHStarter", props[st[0]] if st else None)
comp = [i for i, t in types.items() if short(t) == "Competitor" and not props[i].get("IsTeam")]
print("Competitor(athlete)", props[comp[0]] if comp else None)
units = [i for i, t in types.items() if short(t) in ("Unit", "BTHUnit")]
for u in units: print("UNIT", u, short(types[u]), {k: v for k, v in props[u].items() if not str(v).startswith("$:")})
