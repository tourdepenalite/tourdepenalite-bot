"""Sonde 11 : contenu du fichier de session live (initchangeset.session.js)."""
import json
import re
import sys
from collections import Counter

sys.path.insert(0, ".")
from tdp.ibu import API, Client  # noqa: E402

c = Client()
c.key = c._fetch_key()
RID = "BT2627SWRLCP01SWIN"
info = c.s.get(API + "SessionInfo", params={"RaceId": RID}, headers={"apikey": c.key}, timeout=30).json()
url = info["FullUri"] + "?" + info["SASToken"]
r = c.s.get(url, timeout=60)
body = r.text
print("status", r.status_code, "len", len(body), r.headers.get("content-type"))
print("HEAD", body[:1500])
print("TAIL", body[-800:])
words = Counter(re.findall(r'"([A-Za-z_]{3,30})"\s*:', body))
print("KEYS", words.most_common(80))
for kw in ("Shot", "shot", "Target", "target", "Hit", "Miss", "Range", "Lane", "Position"):
    i = body.find(kw)
    if i >= 0:
        print(f"CTX[{kw}]", body[max(0, i - 300): i + 500].replace("\n", " "))
