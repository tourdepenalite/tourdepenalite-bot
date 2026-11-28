"""Detail des tirs depuis le fichier de session live de l'IBU (celui du direct de biathlonresults.com).

Source non documentee : SessionInfo?RaceId=... donne l'URL d'un fichier « initchangeset » sur le stockage
de l'IBU (jeton SAS temporaire). Contenu : marqueur « D » + base64 + deflate brut, puis un journal
d'operations sur des objets :
  O:7  X=id  V=GUID ou nom de type      O:1  I=id  N=type      O:2  I=id  X=propriete  V=valeur
  O:4  I=collection  V=element (ou entree de dictionnaire en JSON : KV=cle, VV=GUID de la valeur)
Chemin utile : Starter --Competitor--> Competitor (IFId = identifiant IBU)
               Starter --RaceData-->   dictionnaire {S1, S2, ...} --> BTHShooting
BTHShooting : Target (ordre des cibles tombees, 0 = balle manquee, ex. « 54320 »), ShootingTime (µs),
ArrivalTime, LaneNr, MissedShots, Shots --> BTHShot (ShotNr, TargetNr, Hit, IntervalTime en µs).
En cas d'echec (format modifie, fichier absent), renvoie {} : le Reel garde l'affichage approximatif.
"""
from __future__ import annotations

import base64
import json
import pathlib
import time
import zlib

from .ibu import API, CACHE_DIR, FIXTURES, Client


def _decode(text: str) -> dict:
    text = text.strip().lstrip("﻿")
    if text[:1] in ("{", "P"):
        return json.loads(text[1:] if text[:1] == "P" else text)
    body = text[1:] if text[:1] == "D" else text
    body += "=" * (-len(body) % 4)
    return json.loads(zlib.decompress(base64.b64decode(body), -15).decode("utf-8-sig"))


def _graph(root: dict):
    strings, types, props, coll, dicts = {}, {}, {}, {}, {}
    for o in root.get("O") or []:
        k = o.get("O")
        if k == 7:
            strings[o["X"]] = o.get("V")
        elif k == 1:
            types[o["I"]] = strings.get(o.get("N"), o.get("N")) or ""
        elif k == 2:
            props.setdefault(o["I"], {})[o["X"]] = o.get("V")
        elif k == 4:
            v = o.get("V")
            if isinstance(v, str) and v.startswith("{"):
                try:
                    e = json.loads(v)
                    dicts.setdefault(o["I"], {})[e.get("KV")] = e.get("VV")
                except ValueError:
                    pass
            else:
                coll.setdefault(o["I"], []).append(v)
    g2id = {v: k for k, v in strings.items() if isinstance(v, str) and len(v) == 22}
    for d in dicts.values():
        for key, v in list(d.items()):
            if isinstance(v, str) and not v.startswith("$:"):
                d[key] = g2id.get(v, v)
    short = {i: t.split(",")[0].split(".")[-1] for i, t in types.items()}
    return short, props, coll, dicts


def parse(root: dict, race_id: str | None = None) -> dict[str, dict[str, dict]]:
    """{IBUId: {"S1": {"target": "54320", "misses": 1, "time_s": 30.9, "lane": 29, "arrival_us": ...,
                       "shots": [{"nr": 1, "target": 5, "hit": True, "interval_s": 19.1}, ...]}, ...}}"""
    short, props, coll, dicts = _graph(root)
    units = {}
    for i, t in short.items():
        if t == "Unit":
            bth = props.get(i, {}).get("BTH")
            units[i] = (props.get(bth, {}) or {}).get("IBURaceId")
    out: dict[str, dict[str, dict]] = {}
    for sid, t in short.items():
        if t != "Starter":
            continue
        p = props.get(sid, {})
        if race_id and units.get(p.get("Unit")) not in (race_id, None):
            continue
        ibu = (props.get(p.get("Competitor"), {}) or {}).get("IFId")
        rd = dicts.get(p.get("RaceData")) or {}
        if not ibu or not rd:
            continue
        for code, shid in rd.items():
            if short.get(shid) != "BTHShooting":
                continue
            s = props.get(shid, {})
            shots = []
            for x in coll.get(s.get("Shots")) or []:
                q = props.get(x, {})
                if q.get("ShotNr") is not None:
                    shots.append({"nr": q.get("ShotNr"), "target": q.get("TargetNr"), "hit": bool(q.get("Hit")),
                                  "interval_s": (q.get("IntervalTime") or 0) / 1e6})
            shots.sort(key=lambda q: q["nr"] or 0)
            target = str(s.get("Target") or "")
            out.setdefault(ibu, {})[code] = {
                "target": target, "misses": s.get("MissedShots"), "penalties": s.get("Penalties"),
                "time_s": (s.get("ShootingTime") or 0) / 1e6 or None, "lane": s.get("LaneNr"),
                "arrival_us": s.get("ArrivalTime"), "shots": shots}
    return out


def shootings(client: Client, race_id: str, cache_s: int = 6 * 3600) -> dict[str, dict[str, dict]]:
    """Detail des tirs d'une course (mis en cache, version reduite). {} si indisponible."""
    if FIXTURES:
        return {}
    cache = CACHE_DIR / f"session_{race_id}.json"
    if cache.exists() and time.time() - cache.stat().st_mtime < cache_s:
        data = json.loads(cache.read_text())
        if data:
            return data
    try:
        if not client.key:
            client.key = client._fetch_key()
        info = client.s.get(API + "SessionInfo", params={"RaceId": race_id}, headers={"apikey": client.key or ""},
                            timeout=30).json()
        url = info["FullUri"] + ("?" + info["SASToken"] if info.get("SASToken") else "")
        data = parse(_decode(client.s.get(url, timeout=120).text), race_id)
    except Exception as exc:  # noqa: BLE001
        print(f"[session] detail des tirs indisponible pour {race_id} : {exc}")
        return {}
    if data:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(data))
    return data
