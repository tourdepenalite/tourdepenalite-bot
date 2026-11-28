"""Sonde 17 : donnees compactes (tirs reels + relais mixte) pour les prototypes."""
import json
import sys

sys.path.insert(0, ".")
from tdp import session  # noqa: E402
from tdp.ibu import Client  # noqa: E402

c = Client()
out = {"SMIN": session.shootings(c, "BT2627SWRLCP01SMIN", cache_s=0)}
RID = "BT2627SWRLCP01MXRL"
res = c.get("Results", RaceId=RID)
an = {}
for t in [f"LAP{i}" for i in range(1, 13)] + [f"CRS{i}" for i in range(1, 13)]:
    an[t] = {x["IBUId"]: x.get("TotalTime") for x in (c.get("AnalyticResults", RaceId=RID, TypeId=t).get("Results") or [])}
keep = ("IBUId", "IsTeam", "Name", "FamilyName", "GivenName", "Nat", "Bib", "Leg", "Rank", "IRM", "Shootings", "ShootingTotal", "TotalTime", "Behind")
out["MXRL"] = {"rows": [{k: r.get(k) for k in keep} for r in res["Results"]], "an": an, "session": session.shootings(c, RID, cache_s=0),
               "comp": {k: (res.get("Competition") or {}).get(k) for k in ("km", "ShortDescription", "catId")}}
# on garde l'essentiel des tirs (cible, rythme) pour limiter la taille
for key in ("SMIN",):
    for ibu, d in out[key].items():
        for code, v in d.items():
            v.pop("arrival_us", None)
for ibu, d in out["MXRL"]["session"].items():
    for code, v in d.items():
        v.pop("arrival_us", None)
import base64, zlib
blob = base64.b64encode(zlib.compress(json.dumps(out, separators=(",", ":")).encode(), 9)).decode()
print("DATA_BEGIN", len(blob))
for i in range(0, len(blob), 4000):
    print("D|" + blob[i:i + 4000])
print("DATA_END")
