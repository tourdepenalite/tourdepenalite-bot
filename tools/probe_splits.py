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
print("TYPES", Counter(short(t) for t in types.values()).most_common(60))
# props des types interessants
for tname in ("BTHShot", "BTHShooting", "BTHResult", "Competitor", "Starter", "Result"):
    ids = [i for i, t in types.items() if short(t).startswith(tname)]
    if ids:
        print(f"PROPS[{tname}] n={len(ids)}", sorted(props[ids[0]].items())[:40])
shots = [i for i, t in types.items() if short(t) == "BTHShooting"]
for sid in shots[:2]:
    print("\nCHAIN for", sid, props[sid])
    cur, depth = sid, 0
    while cur and depth < 8:
        ps = parents.get(cur) or []
        if not ps:
            break
        pid, via = ps[0]
        scal = {k: v for k, v in props[pid].items() if not (isinstance(v, str) and v.startswith("$:"))}
        print(f"  <- {pid} {short(types.get(pid))} via {via} scalars={json.dumps(scal, ensure_ascii=False)[:500]}")
        cur, depth = pid, depth + 1
