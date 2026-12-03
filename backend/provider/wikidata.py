"""Wikidata (owner 12-02, 都市管理): free public SPARQL endpoint, read only. One query at a time, 2 s apart, a UA that says
what we are (no personal data). Every number and type list comes from the caller (setting metro_rules), never from here."""
import time                                                          # pacing between queries

import httpx                                                         # HTTP

EP = "https://query.wikidata.org/sparql"                             # the public endpoint
UA = "myrealm-metro-fetch/1.0 (city landmark list; sequential, low rate)"   # who we are, no contact data
GAP_S = 2.0                                                          # seconds between two queries (same pace as fetch_originals.py)
_last = 0.0                                                          # when the last query was sent
LANGS = {"zh_tw": ("zh-tw", "zh-hant", "zh-hk"), "zh_cn": ("zh-cn", "zh-hans", "zh"), "ja": ("ja",), "en": ("en",)}   # our key -> Wikidata label languages, first found wins; zh_tw never takes plain "zh" (often 簡體, probe 12-02: 金门公园)


def _query(sparql: str) -> list[dict]:
    """One SPARQL query -> its rows (bindings). Waits so two queries are never closer than GAP_S."""
    global _last
    wait = GAP_S - (time.time() - _last)                             # time left before the next query may go
    if wait > 0:
        time.sleep(wait)                                             # keep the pace
    _last = time.time()                                              # this one goes now
    r = httpx.get(EP, params={"query": sparql, "format": "json"}, headers={"User-Agent": UA}, timeout=120)   # GET is cached by Wikidata
    r.raise_for_status()                                             # 429/5xx -> the caller's job fails, nothing is saved
    return r.json()["results"]["bindings"]                           # the rows


def _qid(uri: str) -> str:
    return uri.rsplit("/", 1)[-1]                                    # http://www.wikidata.org/entity/Q1867 -> Q1867


def _vals(qids: list[str]) -> str:
    return " ".join(f"wd:{q}" for q in qids if q.startswith("Q") and q[1:].isdigit())   # a SPARQL VALUES list; anything not a Q-id is dropped


def _label_part(var: str) -> str:
    """OPTIONAL label per Wikidata language we read, as ?<var>_<lang> (lang with - replaced by _)."""
    langs = sorted({l for ls in LANGS.values() for l in ls})         # every language once
    return " ".join(f"OPTIONAL {{ ?{var} rdfs:label ?{var}_{l.replace('-', '_')} FILTER(lang(?{var}_{l.replace('-', '_')}) = '{l}') }}" for l in langs)


def _cols(var: str) -> str:
    """Every label column, ?<var>_<lang> (the outer query is already one row per item: no SAMPLE needed)."""
    langs = sorted({l for ls in LANGS.values() for l in ls})
    return " ".join(f"?{var}_{l.replace('-', '_')}" for l in langs)


def _names(row: dict, var: str) -> dict:
    """The 4 names from one row: first Wikidata language found per key; '' when Wikidata has none (never made up)."""
    out = {}
    for k, ls in LANGS.items():                                      # zh_tw, zh_cn, ja, en
        out[k] = next((row[f"{var}_{l.replace('-', '_')}"]["value"] for l in ls if f"{var}_{l.replace('-', '_')}" in row), "")
    return out


def cities(min_population: int, limit: int, city_types: list[str], must: list[str] | None = None) -> list[dict]:
    """The best-known cities (most Wikipedia language editions = sitelinks) with at least min_population people, plus
    every city in `must` whatever its rank or population (owner 12-02: Taipei, Tokyo, San Francisco always)."""
    pick = f"VALUES ?c {{ {_vals(must or [])} }}" if must is not None else (   # the must list: by id only
        f"VALUES ?ct {{ {_vals(city_types)} }} ?c wdt:P31/wdt:P279* ?ct. FILTER(?pop >= {int(min_population)})")   # the ranked list
    rows = _query(f"""SELECT ?c ?p ?k ?s ?xy {_cols('c')} WHERE {{
      {{ SELECT ?c (MAX(?pop) AS ?p) (SAMPLE(?cc) AS ?k) (MAX(?sl) AS ?s) (SAMPLE(?co) AS ?xy) WHERE {{   # rank first, no labels (12-02: labels on every city -> 504)
         {pick} ?c wdt:P1082 ?pop; wikibase:sitelinks ?sl; wdt:P17 ?ko. ?ko wdt:P297 ?cc. OPTIONAL {{ ?c wdt:P625 ?co }}
      }} GROUP BY ?c ORDER BY DESC(?s) LIMIT {int(limit)} }}
      {_label_part('c')}
    }} ORDER BY DESC(?s)""")                                         # labels only for the cities kept; best known first
    return [{"id": _qid(r["c"]["value"]), "name": _names(r, "c"), "country": r["k"]["value"],   # Q-id, 4 names, ISO country code
             "population": int(float(r["p"]["value"])), "fame": int(r["s"]["value"]), **_point(r.get("xy"))} for r in rows]


def landmarks(city: str, limit: int, landmark_types: list[str], exclude_types: list[str]) -> list[dict]:
    """A city's best-known buildings/structures/attractions inside it (P131 any depth), minus every excluded type."""
    rows = _query(f"""SELECT ?i ?s ?hm ?pic ?xy {_cols('i')} WHERE {{
      {{ SELECT ?i (MAX(?sl) AS ?s) (MAX(?h) AS ?hm) (SAMPLE(?img) AS ?pic) (SAMPLE(?co) AS ?xy) WHERE {{   # rank first, no labels
         ?i wdt:P131+ wd:{city if city[1:].isdigit() else 'Q0'}; wikibase:sitelinks ?sl.
         VALUES ?t {{ {_vals(landmark_types)} }} ?i wdt:P31/wdt:P279* ?t.
         FILTER NOT EXISTS {{ VALUES ?x {{ {_vals(exclude_types) or 'wd:Q0'} }} ?i wdt:P31/wdt:P279* ?x }}
         OPTIONAL {{ ?i p:P2048/psn:P2048/wikibase:quantityAmount ?h }} OPTIONAL {{ ?i wdt:P18 ?img }} OPTIONAL {{ ?i wdt:P625 ?co }}
      }} GROUP BY ?i ORDER BY DESC(?s) LIMIT {int(limit)} }}
      {_label_part('i')}
    }} ORDER BY DESC(?s)""")                                         # height in metres (normalised), Commons picture, place
    return [{"id": _qid(r["i"]["value"]), "name": _names(r, "i"), "fame": int(r["s"]["value"]),
             "height_m": round(float(r["hm"]["value"])) if "hm" in r else None,   # None: Wikidata has no height
             "photo": r["pic"]["value"] if "pic" in r else "", **_point(r.get("xy"))} for r in rows]   # photo = Commons file URL


def _point(b: dict | None) -> dict:
    """WKT 'Point(lon lat)' -> {lat, lon}; None when missing."""
    if not b:
        return {"lat": None, "lon": None}                            # no coordinates on Wikidata
    lon, lat = b["value"].removeprefix("Point(").rstrip(")").split()[:2]   # WKT order is lon lat
    return {"lat": float(lat), "lon": float(lon)}
