import json, pathlib, requests, sys, io
sys.path.insert(0, ".")
from pypdf import PdfReader
out = pathlib.Path("probe_out"); out.mkdir(exist_ok=True)
for d in ("SMSP", "SWSP", "SMPU", "SMMS"):
    u = f"https://ibu.blob.core.windows.net/docs/2425/BT/SWRL/CP03/{d}/C82_v1.pdf"
    try:
        b = requests.get(u, timeout=60).content; (out / f"C82_{d}.pdf").write_bytes(b)
        t = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(b)).pages)
        print("=====", d); print(t[:2500])
    except Exception as e:
        print(d, "err", e)
q = """[out:json][timeout:90];
(way["piste:type"="nordic"](45.90,6.38,46.00,6.52);
 nwr["sport"="biathlon"](45.90,6.38,46.00,6.52);
 nwr["leisure"="shooting_ground"](45.90,6.38,46.00,6.52););
out geom tags;"""
for ep in ("https://overpass.kumi.systems/api/interpreter", "https://overpass-api.de/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"):
    try:
        r = requests.post(ep, data={"data": q}, timeout=120, headers={"User-Agent": "tourdepenalite-probe/1.0"})
        print("OSM", ep, r.status_code, r.text[:200] if not r.text.startswith("{") else "")
        d = r.json(); (out / "osm.json").write_text(r.text)
        print("OSM elements", len(d["elements"]))
        for e in d["elements"]:
            g = e.get("geometry") or []
            print("  ", e["type"], e["id"], len(g), e.get("tags", {}), g[:1])
        break
    except Exception as e:
        print("OSM err", ep, e)
