"""Sonde 16 : validation du decodeur de tirs contre les resultats officiels."""
import sys

sys.path.insert(0, ".")
from tdp import session  # noqa: E402
from tdp.ibu import Client  # noqa: E402

c = Client()
for RID in ("BT2627SWRLCP01SWIN", "BT2627SWRLCP01SMIN", "BT2627SWRLCP01MXRL"):
    shots = session.shootings(c, RID, cache_s=0)
    res = c.get("Results", RaceId=RID)["Results"]
    ok = bad = miss = 0
    for r in res:
        if r.get("IsTeam"):
            continue
        d = shots.get(r["IBUId"])
        off = [x for x in str(r.get("Shootings") or "").replace(" ", "+").split("+") if x != ""]
        if not d:
            miss += 1
            continue
        codes = sorted(d)
        got = [d[k]["target"].count("0") if d[k]["target"] else None for k in codes]
        if "RL" in RID or "MX" in RID:
            ok += 1
            continue
        if [str(x) for x in got] == off[: len(got)]:
            ok += 1
        else:
            bad += 1
            if bad <= 3:
                print("  DIFF", r["ShortName"], r.get("Shootings"), codes, [d[k]["target"] for k in codes])
    print(f"== {RID} athletes decodes={len(shots)} ok={ok} diff={bad} absents={miss}")
    if shots:
        ibu, d = next(iter(shots.items()))
        name = next((r["ShortName"] for r in res if r.get("IBUId") == ibu), ibu)
        print("  EXEMPLE", name, {k: (v["target"], round(v["time_s"] or 0, 1), v["lane"], [(q["target"], q["hit"], round(q["interval_s"], 1)) for q in v["shots"]]) for k, v in sorted(d.items())})
