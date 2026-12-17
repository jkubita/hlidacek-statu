"""Společné pomocné funkce Hlídáčku státu."""
from __future__ import annotations

import datetime as dt
import time
from zoneinfo import ZoneInfo

import requests

PRAHA = ZoneInfo("Europe/Prague")
UA = "HlidacekStatu/1.0 (novinarsky projekt; github.com/jkubita/hlidacek-statu)"

session = requests.Session()
session.headers.update({"User-Agent": UA})


def get(url: str, *, params=None, headers=None, timeout=60, tries=3, stream=False) -> requests.Response:
    """GET s několika pokusy; při selhání vyhodí poslední výjimku."""
    last = None
    for i in range(tries):
        try:
            r = session.get(url, params=params, headers=headers, timeout=timeout, stream=stream)
            if r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(3 * (i + 1))
    raise last  # type: ignore[misc]


def sparql(endpoint: str, query: str, timeout=120) -> list[dict]:
    r = get(endpoint, params={"query": query, "format": "json"},
            headers={"Accept": "application/sparql-results+json"}, timeout=timeout)
    rows = r.json()["results"]["bindings"]
    return [{k: v["value"] for k, v in row.items()} for row in rows]


def parse_dt(s: str | None) -> dt.datetime | None:
    """Přečte ISO datum/čas; bez časové zóny bere pražský čas."""
    if not s:
        return None
    s = s.strip()
    try:
        if len(s) == 10:
            d = dt.date.fromisoformat(s)
            return dt.datetime(d.year, d.month, d.day, tzinfo=PRAHA)
        x = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        if x.tzinfo is None:
            x = x.replace(tzinfo=PRAHA)
        return x
    except ValueError:
        return None


def kc(v: float | None) -> str:
    if v is None:
        return "neuvedeno"
    def cz(x: float, des: int) -> str:
        return f"{x:,.{des}f}".replace(",", " ").replace(".", ",")
    if v >= 1e9:
        return f"{cz(v / 1e9, 2)} mld. Kč"
    if v >= 1e6:
        return f"{cz(v / 1e6, 1)} mil. Kč"
    return f"{cz(v, 0)} Kč"


def item(titulek: str, odkaz: str | None = None, urad: str | None = None,
         detail: str | None = None, cas: str | None = None, priznak: str | None = None) -> dict:
    """Jedna položka přehledu."""
    return {"titulek": titulek, "odkaz": odkaz, "urad": urad, "detail": detail,
            "cas": cas, "priznak": priznak}


ARES = "https://ares.gov.cz/ekonomicke-subjekty-v-be/rest/ekonomicke-subjekty/"


def ares_vznik(ico: str, stav: dict) -> dt.date | None:
    """Datum vzniku firmy z ARES; výsledky se pamatují ve stavu, aby se ARES nedotazoval opakovaně."""
    ico = (ico or "").strip().zfill(8)
    if not ico.isdigit() or ico == "00000000":
        return None
    cache: dict = stav.setdefault("ares_vznik", {})
    if ico not in cache:
        try:
            r = session.get(ARES + ico, timeout=20, headers={"Accept": "application/json"})
            cache[ico] = r.json().get("datumVzniku") if r.status_code == 200 else None
        except Exception:  # noqa: BLE001
            return None  # nezapamatovat, zkusí se příště
        time.sleep(0.15)
    v = cache.get(ico)
    try:
        return dt.date.fromisoformat(v) if v else None
    except ValueError:
        return None


def nova_firma(ico: str, k_datu: dt.date, stav: dict, mesicu: int) -> str | None:
    """Vrátí důvod k prověření, pokud firma vznikla méně než `mesicu` měsíců před daným dnem."""
    vznik = ares_vznik(ico, stav)
    if vznik and dt.timedelta(0) <= (k_datu - vznik) <= dt.timedelta(days=round(mesicu * 30.4)):
        dni = (k_datu - vznik).days
        return f"dodavatel (IČO {ico.zfill(8)}) vznikl {vznik.day}. {vznik.month}. {vznik.year}, jen {dni} dní předtím"
    return None
