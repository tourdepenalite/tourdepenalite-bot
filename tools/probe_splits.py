"""Sonde 10 : peut-on obtenir l'ordre des cibles ? SessionInfo, Stats, StatItems, autres methodes."""
import base64
import gzip
import json
import re
import sys
import zlib

sys.path.insert(0, ".")
from tdp.ibu import API, Client  # noqa: E402

c = Client()
c.key = c._fetch_key()
RID = "BT2627SWRLCP01SWIN"
for m, p in (("SessionInfo", {"RaceId": RID}), ("SessionInfo", {"raceId": RID}), ("Stats", {"RaceId": RID}),
             ("StatItems", {"RaceId": RID}), ("ShootingDetails", {"RaceId": RID}), ("Shootings", {"RaceId": RID}),
             ("Targets", {"RaceId": RID}), ("RangeDetails", {"RaceId": RID}), ("LiveData", {"RaceId": RID})):
    try:
        r = c.s.get(API + m, params=p, headers={"apikey": c.key or ""}, timeout=30)
        print(f"\n== {m} {r.status_code} {r.headers.get('content-type')} len={len(r.content)}")
        body = r.content
        print("head:", body[:300])
        try:
            d = r.json()
            print("json keys:", list(d)[:20] if isinstance(d, dict) else type(d), json.dumps(d, ensure_ascii=False)[:800])
            if isinstance(d, dict):
                for k, v in d.items():
                    if isinstance(v, str) and len(v) > 200:
                        raw = v.encode()
                        for name, fn in (("b64", lambda x: base64.b64decode(x)), ("b64+gzip", lambda x: gzip.decompress(base64.b64decode(x))),
                                         ("b64+zlib", lambda x: zlib.decompress(base64.b64decode(x))), ("b64+raw", lambda x: zlib.decompress(base64.b64decode(x), -15))):
                            try:
                                out = fn(raw)
                                print(f"  {k} {name} ok len={len(out)}:", out[:600])
                            except Exception as exc:  # noqa: BLE001
                                print(f"  {k} {name} fail {str(exc)[:60]}")
        except Exception:
            pass
    except Exception as exc:  # noqa: BLE001
        print(m, "ERR", exc)
