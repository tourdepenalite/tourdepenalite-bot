"""Sonde 13 : comment le site decode le fichier de session (recherche dans son JavaScript)."""
import re
import sys
from urllib.parse import urljoin

sys.path.insert(0, ".")
from tdp.ibu import _SCRIPT_SRC, Client  # noqa: E402

c = Client()
SITE = "https://biathlonresults.com/"
pages = [SITE, SITE + "#/live", SITE + "live"]
srcs = set()
for p in pages:
    try:
        html = c.s.get(p, timeout=30).text
        srcs |= set(_SCRIPT_SRC.findall(html))
    except Exception as exc:  # noqa: BLE001
        print("page", p, exc)
print("SCRIPTS", sorted(srcs))
pat = re.compile(r"(SASToken|FullUri|initchangeset|changeset|session\.js|pako|inflate|atob|decrypt|CryptoJS|AES|xor|charCodeAt|fromCharCode|Uint8Array|DecompressionStream|LZString|lzstring)")
for src in sorted(srcs):
    js = c.s.get(urljoin(SITE, src), timeout=60).text
    hits = [(m.group(1), m.start()) for m in pat.finditer(js)]
    print(f"\n### {src} len={len(js)} hits={sorted(set(h for h, _ in hits))}")
    shown = 0
    for kw in ("SASToken", "FullUri", "initchangeset", "changeset", "session.js", "inflate", "DecompressionStream", "decrypt", "LZString", "pako"):
        for m in re.finditer(re.escape(kw), js):
            print(f"CTX[{kw}]", js[max(0, m.start() - 500): m.start() + 700].replace("\n", " "))
            shown += 1
            if shown > 12:
                break
            break
