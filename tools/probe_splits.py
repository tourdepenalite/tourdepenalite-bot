"""Sonde 12 : decodage du fichier de session (base64 + deflate brut)."""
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
raw = base64.b64decode(body)
out = None
for name, fn in (("raw", lambda b: zlib.decompress(b, -15)), ("zlib", zlib.decompress), ("gzip", lambda b: zlib.decompress(b, 31))):
    try:
        out = fn(raw); print("DECODE", name, len(out)); break
    except Exception as exc:  # noqa: BLE001
        print("FAIL", name, str(exc)[:80])
if out:
    txt = out.decode("utf-8", "replace")
    print("HEAD", txt[:3000])
    keys = Counter(re.findall(r'"([A-Za-z_][A-Za-z0-9_]{1,30})"\s*:', txt))
    print("KEYS", keys.most_common(120))
    for kw in ("Shot", "shot", "Target", "target", "Hit", "Miss", "Range", "Lane", "Spare"):
        i = txt.find(kw)
        if i >= 0:
            print(f"CTX[{kw}]", txt[max(0, i - 400): i + 900].replace("\n", " "))
    open("session.json", "w").write(txt)
