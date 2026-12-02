"""Sonde : rapports IBU disponibles pour le Grand-Bornand + pistes OSM + altitude."""
import json, pathlib, requests, sys
sys.path.insert(0, ".")
from tdp.ibu import Client
out = pathlib.Path("probe_out"); out.mkdir(exist_ok=True)
c = Client()
for season in ("2627", "2425"):
    for ev in c.events(season):
        if "Grand" not in json.dumps(ev, ensure_ascii=False):
            continue
        print("EVENT", season, ev["EventId"], ev.get("ShortDescription"), ev.get("Organizer"))
        # rapports au niveau de l'etape
        for meth, kw in (("Reports", {"EventId": ev["EventId"]}),):
            try:
                print("  event reports:", json.dumps(c.get(meth, **kw), ensure_ascii=False)[:1500])
            except Exception as e:
                print("  event reports err", e)
        for comp in c.competitions(ev["EventId"]):
            rid = comp["RaceId"]
            reps = c.reports(rid)
            print(" RACE", rid, comp.get("ShortDescription"), "|", [ (r.get("ReportName") or r.get("Name") or r) for r in reps])
            for r in reps:
                u = r.get("ReportUrl") or r.get("Url") or ""
                name = json.dumps(r, ensure_ascii=False)
                if any(k in name.upper() for k in ("COURSE", "PROFIL", "MAP", "C82", "C73", "TRACK", "TECHN")):
                    try:
                        b = requests.get(u, timeout=60).content
                        (out / f"{rid}_{(r.get('ReportType') or r.get('ReportName') or 'r')}.pdf".replace(" ", "_").replace("/", "-")).write_bytes(b)
                    except Exception as e:
                        print("   dl err", e)
            if season == "2425":
                break
# OSM : pistes nordiques autour du stade du Grand-Bornand
q = """[out:json][timeout:60];
(way["piste:type"="nordic"](45.92,6.40,45.99,6.50); way["leisure"="sports_centre"]["sport"~"biathlon"](45.92,6.40,45.99,6.50);
 node["sport"~"biathlon"](45.92,6.40,45.99,6.50); way["sport"~"biathlon"](45.92,6.40,45.99,6.50););
out geom tags;"""
try:
    r = requests.post("https://overpass-api.de/api/interpreter", data={"data": q}, timeout=90)
    (out / "osm.json").write_text(r.text)
    d = r.json(); print("OSM elements", len(d.get("elements", [])))
    for e in d["elements"][:60]:
        print("  ", e["type"], e["id"], e.get("tags", {}))
except Exception as e:
    print("OSM err", e)
try:
    r = requests.get("https://api.opentopodata.org/v1/eudem25m?locations=45.9452,6.4268|45.95,6.43", timeout=60)
    print("DEM", r.status_code, r.text[:300])
except Exception as e:
    print("DEM err", e)
