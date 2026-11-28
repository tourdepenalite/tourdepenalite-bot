"""Sonde 14 : decodage du fichier de session (marqueur « D » + base64 + deflate brut) et recherche des tirs."""
import base64
import json
import re
import sys
import zlib
from collections import Counter

sys.path.insert(0, ".")
from tdp.ibu import API, Client  # noqa: E402

c = Client()
c.key = c._fetch_key()
RID = "BT2627SWRLCP01SWIN"
info = c.s.get(API + "SessionInfo", params={"RaceId": RID}, headers={"apikey": c.key}, timeout=30).json()
body = c.s.get(info["FullUri"] + "?" + info["SASToken"], timeout=60).text.strip()
print("MARK", body[:1])
b = body[1:]
b += "=" * (-len(b) % 4)
txt = zlib.decompress(base64.b64decode(b), -15).decode("utf-8", "replace")
print("DECODE", len(txt))
print("HEAD", txt[:2500])
keys = Counter(re.findall(r'"([A-Za-z_][A-Za-z0-9_]{1,30})"\s*:', txt))
print("KEYS", keys.most_common(150))
for kw in ("Shot", "Target", "Hit", "Miss", "Lane", "Spare", "ShootingDetail", "Shooting"):
    i = txt.find(kw)
    if i >= 0:
        print(f"CTX[{kw}]", txt[max(0, i - 600): i + 1500].replace("\n", " "))
