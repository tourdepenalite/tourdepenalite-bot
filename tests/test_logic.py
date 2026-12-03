"""Tests rapides : python -m pytest tests/ (ou python tests/test_logic.py)."""
import datetime as dt
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ["TDP_DRY_RUN"] = "1"
from tdp import config, publish, stats, tick  # noqa: E402


def test_parse_time():
    assert stats.parse_time("24:31.4") == 24 * 60 + 31.4
    assert stats.parse_time("+1:02.5") == 62.5
    assert stats.parse_time("1:02:03.0") == 3723.0
    assert stats.parse_time("") is None


def test_ordinals_and_names():
    assert stats.ordinal(1) == "1er" and stats.ordinal_f(1) == "1re" and stats.ordinal(3) == "3e"
    assert stats.person({"FamilyName": "FILLON MAILLET", "GivenName": "Quentin"}) == ("Quentin", "Fillon Maillet")
    assert stats.person({"FamilyName": "JEANMONNOT-LAURENT", "GivenName": "X"})[1] == "Jeanmonnot-Laurent"


def test_movers():
    before = {"a": 1, "b": 2, "c": 10}
    after = [{"ibu": "b", "rank": 1, "name": "B", "nat": "FRA"}, {"ibu": "a", "rank": 2, "name": "A", "nat": "NOR"}, {"ibu": "c", "rank": 3, "name": "C", "nat": "SWE"}]
    m = stats.movers(before, after)
    assert [d["ibu"] for d in m["up"]] == ["c", "b"] and m["down"][0]["ibu"] == "a"


def test_official_status():
    res = {"Results": [{"Rank": str(i)} for i in range(1, 6)]}
    assert stats.is_official({**res, "Competition": {"StatusText": "Official Results"}})
    assert not stats.is_official({**res, "Competition": {"StatusText": "Unofficial Results"}})
    assert not stats.is_official({**res, "Competition": {"StatusText": "Official Start List"}})
    assert not stats.is_official({"Results": [], "Competition": {"StatusText": "Official Results"}})


def test_approval_flow(monkeypatch=None):
    now = dt.datetime(2026, 12, 17, 15, 0, tzinfo=config.TZ)
    tick.NOW = now
    st = {"posts": {"post:X": {"status": "pending", "urls": ["u1"], "caption": "c", "expires": (now + dt.timedelta(hours=1)).isoformat()},
                    "post:Y": {"status": "pending", "urls": ["u2"], "caption": "c", "expires": (now - dt.timedelta(hours=1)).isoformat()}},
          "tg_offset": 0}
    orig = publish.read_decisions
    publish.read_decisions = lambda off: ([("ok", "post:X", {"chat_id": 1, "message_id": 2, "text": "post:X"})], off + 1)
    try:
        tick.handle_decisions(st, now)
    finally:
        publish.read_decisions = orig
    assert st["posts"]["post:X"]["status"] == "published"
    assert st["posts"]["post:Y"]["status"] == "expired"


def test_retry_after_error():
    st = {"posts": {"a": {"status": "error", "attempts": 1}, "b": {"status": "error", "attempts": 3}, "c": {"status": "pending"}}}
    assert not tick.finished(st, "a") and tick.finished(st, "b") and tick.finished(st, "c") and not tick.finished(st, "d")


def test_weather_from_ibu():
    class C:
        def weather(self, rid):
            return {"AirTemperature_C": -4, "AirTemperatureDec_C": -4.4, "WeatherCondition": "Overcast",
                    "WindSpeed_KMH": 8, "SnowCondition": "Hard packed variable"}
    assert tick.weather({"race_id": "X", "site_key": None, "start": None}, C()) == "-4 °C · couvert · vent 8 km/h · neige dure"


def test_upcoming_ignores_training_days():
    # Etape A : publiee a partir du 22/11 (entrainements), 1re course le 26/11. Etape B : 1er/12, 1re course le 4/12.
    class C:
        def current_season(self): return "2627"
        def events(self, season, level): return [
            {"EventId": "A", "StartDate": "2026-11-22T00:00:00Z", "EndDate": "2026-11-29T00:00:00Z"},
            {"EventId": "B", "StartDate": "2026-12-01T00:00:00Z", "EndDate": "2026-12-07T00:00:00Z"}]
        def competitions(self, eid): return {
            "A": [{"RaceId": "A1", "DisciplineId": "IN", "catId": "SM", "StartTime": "2026-11-26T15:15:00Z"},
                  {"RaceId": "A2", "DisciplineId": "MS", "catId": "SM", "StartTime": "2026-11-29T13:00:00Z"}],
            "B": [{"RaceId": "B1", "DisciplineId": "SP", "catId": "SM", "StartTime": "2026-12-04T13:00:00Z"}]}[eid]
    at = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=config.TZ)
    assert tick.Season(C(), at("2026-11-25T09:05")).upcoming(days=6)["EventId"] == "A"
    assert tick.Season(C(), at("2026-11-27T13:00")).running()["EventId"] == "A"
    assert tick.Season(C(), at("2026-12-02T09:05")).upcoming(days=6)["EventId"] == "B"
    assert tick.Season(C(), at("2026-11-30T09:05")).just_ended()["EventId"] == "A"


def test_in_form():
    r = lambda ibu, rank, wc=None: {"ibu": ibu, "rank": rank, "wc": wc, "name": ibu, "nat": "NOR"}
    races = [({}, [r("a", 1), r("b", 2), r("c", 3)]), ({}, [r("b", 1), r("a", 5), r("c", 2)])]
    assert stats.in_form(races, set())["ibu"] == "b"          # 75 + 90 = 165 > 90 + 45
    assert stats.in_form(races, {"b"})["ibu"] == "a"          # a et c a 135 pts : a a le meilleur resultat (1er)
    assert stats.in_form([({}, [r("x", 1, wc=50)])], set())["pts"] == 50   # points IBU prioritaires


def test_penalty_counts():
    races = [({"disc": "SP", "penalty_s": 0}, [{"ibu": "a", "rank": 1, "misses_total": 2, "nat": "FRA", "name": "A", "shots": 10},
                                              {"ibu": "b", "rank": 2, "misses_total": 0, "nat": "NOR", "name": "B", "shots": 10},
                                              {"ibu": "c", "rank": 4, "misses_total": 1, "nat": "FRA", "name": "C", "shots": 10}]),
             ({"disc": "IN", "penalty_s": 60}, [{"ibu": "a", "rank": 3, "misses_total": 1, "nat": "FRA", "name": "A", "shots": 20}])]
    r = stats.penalty_counts(races, [({}, [{"nat": "NOR", "penalties": 1}])])
    fra = r["nations"][0]
    assert (fra["nat"], fra["tours"], fra["minutes"]) == ("FRA", 3, 1.0)       # individuel = minutes, pas de tour
    assert fra["athletes"] == 2 and fra["moy"] == 2.0                          # 4 fautes / 2 athletes
    nor = r["nations"][1]
    assert nor["tours"] == 1 and nor["moy"] == 0                              # relais compte au total, pas dans la moyenne
    a = r["athletes"][0]
    assert (a["tours"], a["minutes"], a["fautes"], a["courses"]) == (2, 1.0, 3, 2) and a["moy"] == 1.5



def test_duel():
    gen = [{"rank": 1, "ibu": "A", "nat": "NOR", "score": 300, "name": "A A", "first": "A", "last": "A"},
           {"rank": 2, "ibu": "B", "nat": "SWE", "score": 250, "name": "B B", "first": "B", "last": "B"},
           {"rank": 3, "ibu": "C", "nat": "FRA", "score": 200, "name": "C C", "first": "C", "last": "C"}]
    r = lambda ibu, rank: {"ibu": ibu, "rank": rank, "shots": 20, "misses_total": 2, "ski": (None, rank)}
    races = [({}, [r("A", 1), r("C", 2)]), ({}, [r("C", 1), r("A", 4)]), ({}, [r("A", 2)])]
    d = stats.duel(gen, races)
    assert d["b"]["ibu"] == "C" and d["rule"] == "fr" and d["gap"] == 100
    assert d["h2h"] == [1, 1] and d["a"]["wins"] == 1 and d["a"]["podiums"] == 2
    gen[0]["nat"] = "FRA"
    d = stats.duel(gen, races)
    assert d["b"]["ibu"] == "B" and d["rule"] == "2e"

def test_past_highlights():
    import datetime as dt
    t = dt.datetime(2025, 12, 18, 12)
    row = lambda ibu, nat, rank, behind, miss: {"ibu": ibu, "name": ibu, "nat": nat, "rank": rank, "behind_s": behind,
                                                "shots": 20, "misses_total": miss}
    races = [({"cat": "SM", "label": "Sprint", "start": t}, [row("a", "NOR", 1, 0, 0), row("b", "FRA", 2, 12.0, 1)]),
             ({"cat": "SM", "label": "Poursuite", "start": t}, [row("b", "FRA", 1, 0, 0), row("a", "NOR", 2, 40.5, 2)])]
    h = {x["kind"]: x for x in stats.past_highlights(races)}
    assert h["domination"]["sub"] == "b · Poursuite" and h["domination"]["big"] == "40,5 s"
    assert h["tir"]["big"] == "39/40" and h["tir"]["nat"] == "FRA"
    assert h["france"]["big"] == "1er"


def test_birthdays():
    import datetime as dt
    races = [({"cat": "SM"}, [{"ibu": "a", "nat": "FRA", "name": "A"}, {"ibu": "b", "nat": "NOR", "name": "B"}]),
             ({"cat": "SW"}, [{"ibu": "c", "nat": "FRA", "name": "C"}])]
    births = {"a": dt.date(1998, 12, 22), "b": dt.date(1999, 12, 22), "c": dt.date(2000, 2, 29), "x": dt.date(2001, 12, 22)}
    r = stats.birthdays(races, births, dt.date(2026, 12, 22), 1)
    assert [(x["ibu"], x["age"]) for x in r] == [("a", 28)]           # Francais ayant couru seulement
    assert stats.birthdays(races, births, dt.date(2027, 2, 28), 1)[0]["ibu"] == "c"   # 29 fevrier fete le 28
    assert len(stats.birthdays(races, births, dt.date(2026, 12, 16), 7)) == 1


def test_pursuit_moves():
    r = lambda ibu, nat, rank: {"ibu": ibu, "nat": nat, "rank": rank, "name": ibu}
    rows = [r("a", "NOR", 1), r("b", "ITA", 5), r("c", "SWE", 24), r("d", "FRA", 20), r("e", "GER", None)]
    start = {"a": 2, "b": 32, "c": 3, "d": 35, "e": 1}
    mv = stats.pursuit_moves(rows, start)
    assert (mv["up"]["ibu"], mv["up"]["gain"]) == ("b", 27)
    assert (mv["down"]["ibu"], mv["down"]["gain"]) == ("c", -21)        # e abandonne : pas une chute
    assert mv["fr"]["ibu"] == "d" and mv["fr"]["gain"] == 15
    mv = stats.pursuit_moves(rows, {**start, "d": 25})
    assert mv["fr"] is None                                              # remontee francaise < 10 places


def test_session_parse():
    import base64, json as js, zlib
    from tdp import session, reel
    ops = [{"O": 7, "X": "$:t1", "V": "X.Starter, A"}, {"O": 7, "X": "$:t2", "V": "X.Competitor, A"},
           {"O": 7, "X": "$:t3", "V": "X.BTHShooting, A"}, {"O": 7, "X": "$:t4", "V": "X.BTHShot, A"},
           {"O": 7, "X": "$:d", "V": "GUIDGUIDGUIDGUIDGUID01"}, {"O": 7, "X": "$:sh", "V": "GUIDGUIDGUIDGUIDGUID02"},
           {"O": 1, "I": "$:s", "N": "$:t1"}, {"O": 1, "I": "$:c", "N": "$:t2"}, {"O": 2, "I": "$:c", "X": "IFId", "V": "BTFRA1"},
           {"O": 2, "I": "$:s", "X": "Competitor", "V": "$:c"}, {"O": 2, "I": "$:s", "X": "RaceData", "V": "$:d"},
           {"O": 1, "I": "$:sh", "N": "$:t3"}, {"O": 2, "I": "$:sh", "X": "Target", "V": "04301"},
           {"O": 2, "I": "$:sh", "X": "MissedShots", "V": 2}, {"O": 2, "I": "$:sh", "X": "Shots", "V": "$:col"},
           {"O": 4, "I": "$:d", "V": js.dumps({"KV": "S1", "VV": "GUIDGUIDGUIDGUIDGUID02"})}]
    for nr, (tg, hit, iv) in enumerate([(5, True, 15e6), (None, False, 3e6), (3, True, 3e6), (2, True, 3e6), (None, False, 3e6)], 1):
        ops += [{"O": 1, "I": f"$:q{nr}", "N": "$:t4"}, {"O": 2, "I": f"$:q{nr}", "X": "ShotNr", "V": nr},
                {"O": 2, "I": f"$:q{nr}", "X": "TargetNr", "V": tg}, {"O": 2, "I": f"$:q{nr}", "X": "Hit", "V": hit},
                {"O": 2, "I": f"$:q{nr}", "X": "IntervalTime", "V": iv}, {"O": 4, "I": "$:col", "V": f"$:q{nr}"}]
    raw = zlib.compressobj(9, zlib.DEFLATED, -15)
    blob = raw.compress(js.dumps({"O": ops}).encode()) + raw.flush()
    root = session._decode("D" + base64.b64encode(blob).decode().rstrip("="))
    d = session.parse(root)
    assert d["BTFRA1"]["S1"]["target"] == "04301" and d["BTFRA1"]["S1"]["misses"] == 2
    seq = reel._seq(d["BTFRA1"]["S1"])
    assert [x[0] for x in seq] == [5, 0, 3, 2, 0] and seq[0][1] == 0 and seq[-1][1] == 1.0


def test_season_leaders():
    r = lambda ibu, nat, miss, skr: {"ibu": ibu, "name": ibu, "first": "", "last": ibu, "nat": nat, "shots": 20,
                                    "misses_total": miss, "ski": (100.0, skr)}
    races = [({}, [r("a", "NOR", 0, 5), r("b", "FRA", 2, 1), r("c", "GER", 1, 3)]) for _ in range(3)]
    races.append(({}, [r("d", "ITA", 0, 1)]))                    # 1 seule course : exclu
    L = stats.season_leaders(races, min_races=3, n=2)
    assert [a["ibu"] for a in L["shoot"]] == ["a", "c"] and L["shoot_fr"]["ibu"] == "b" and L["shoot_fr"]["rank"] == 3
    assert [a["ibu"] for a in L["ski"]] == ["b", "c"] and L["ski_fr"] is None and L["pool"] == 3
    assert L["shoot"][0]["pct"] == 100 and L["shoot"][0]["hits"] == 60


def test_profile():
    r = lambda ibu, rank, ski, sh, rng, miss: {"ibu": ibu, "rank": rank, "ski": (ski, 0), "shoot": (sh, 0), "range": (rng, 0),
                                               "shots": 20, "misses_total": miss}
    race = ({}, [r("a", 1, 100, 30, 120, 0), r("b", 2, 101, 25, 110, 2), r("c", 3, 99, 35, 130, 4)])
    p = stats.profile([race], "a")
    raw = p.pop("raw")
    assert p == {"n": 1, "perf": 100, "ski": 50, "hit": 100, "shoot": 50, "range": 50}
    # vraies valeurs : 4 passages au tir (20 balles), temps et ecarts ramenes a un passage
    assert raw["perf"]["rank"] == 1 and raw["ski"] == {"rank": 2, "gap": 1} and raw["hit"]["pct"] == 100
    assert raw["shoot"] == {"t": 7.5, "gap": 1.25, "rank": 2} and raw["range"] == {"t": 30, "gap": 2.5, "rank": 2}
    p = stats.profile([race, race], "c")
    assert p["perf"] == 0 and p["ski"] == 100 and p["n"] == 2
    assert stats.profile([race], "zz") is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
