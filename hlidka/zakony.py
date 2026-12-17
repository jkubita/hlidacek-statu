"""e-Sbírka a vláda: nově vyhlášené předpisy, předpisy s novým zněním účinným dnes, zprávy vlády."""
from __future__ import annotations

import datetime as dt
import email.utils
import time
import xml.etree.ElementTree as ET
from urllib.parse import quote

from .common import PRAHA, get, item, sparql

P = "https://slovník.gov.cz/datový/sbírka/pojem/"


def _detail_predpisu(cfg: dict, rok: str, cislo: str) -> dict:
    try:
        url = cfg["zdroje"]["esbirka_detail"] + quote(f"/sb/{rok}/{cislo}", safe="")
        return get(url, headers={"Accept": "application/json"}, timeout=30, tries=2).json()
    except Exception:  # noqa: BLE001
        return {}


def _polozka(cfg, rok, cislo, citace, priznak=None, poznamka=None):
    d = _detail_predpisu(cfg, rok, cislo)
    time.sleep(0.3)
    nazev = d.get("uplnaCitace") or d.get("nazev") or citace
    detail = []
    if d.get("datumUcinnostiOd"):
        detail.append(f"účinnost od {d['datumUcinnostiOd']}")
    if poznamka:
        detail.append(poznamka)
    return item(titulek=nazev, odkaz=f"https://e-sbirka.gov.cz/sb/{rok}/{cislo}",
                urad="Sbírka zákonů", detail=" · ".join(detail) or None, priznak=priznak)


def nove_vyhlasene(cfg: dict, stav: dict) -> tuple[list[dict], list[str]]:
    rok = str(dt.datetime.now(PRAHA).year)
    q = f"""SELECT ?c ?cit WHERE {{ ?a <{P}rok-předpisu> ?r ; <{P}číslo-předpisu> ?c ; <{P}citace-právního-aktu> ?cit .
      FILTER(STR(?r)="{rok}") FILTER(CONTAINS(STR(?a),"/eli/cz/sb/")) }}"""
    rows = sparql(cfg["zdroje"]["esbirka_sparql"], q)
    cisla = {}
    for r in rows:
        try:
            cisla[int(r["c"])] = r["cit"]
        except (ValueError, KeyError):
            pass
    if not cisla:
        return [], []
    klic = f"esbirka_posledni_{rok}"
    posledni = stav.get(klic)
    nejvyssi = max(cisla)
    stav[klic] = nejvyssi
    if posledni is None:
        return [], [f"e-Sbírka: první běh v roce {rok}, výchozí stav nastaven na č. {nejvyssi}/{rok} Sb."]
    nove = [c for c in sorted(cisla) if c > posledni][: cfg["max_polozek_na_sekci"]]
    return [_polozka(cfg, rok, c, cisla[c], priznak="nove") for c in nove], []


def ucinne_dnes(cfg: dict) -> list[dict]:
    dnes = dt.datetime.now(PRAHA).date().isoformat()
    q = f"""SELECT DISTINCT ?a ?cit WHERE {{ ?a <{P}má-znění> ?z ; <{P}citace-právního-aktu> ?cit .
      ?z <{P}účinnost-znění-od> ?d . FILTER(STR(?d)="{dnes}") FILTER(CONTAINS(STR(?a),"/eli/cz/sb/")) }}"""
    rows = sparql(cfg["zdroje"]["esbirka_sparql"], q)
    out = []
    for r in rows[: cfg["max_polozek_na_sekci"]]:
        casti = r["a"].rstrip("/").split("/")
        rok, cislo = casti[-2], casti[-1]
        out.append(_polozka(cfg, rok, cislo, r["cit"], poznamka="dnes nabývá účinnosti nové znění"))
    # zákony před vyhláškami a nařízeními
    out.sort(key=lambda x: (not x["titulek"].lower().startswith(("zákon", "ústavní")), x["titulek"]))
    return out


def vlada(cfg: dict, od: dt.datetime) -> list[dict]:
    r = get(cfg["zdroje"]["vlada_rss"], timeout=60)
    root = ET.fromstring(r.content)
    out = []
    for it in root.iter("item"):
        kdy_s = (it.findtext("pubDate") or "").strip()
        try:
            kdy = email.utils.parsedate_to_datetime(kdy_s)
        except (TypeError, ValueError):
            kdy = None
        if kdy is None or kdy < od:
            continue
        titulek = (it.findtext("title") or "").strip()
        klicove = any(k in titulek.lower() for k in ("jednání vlády", "schůze vlády", "usnesení", "program"))
        popis = (it.findtext("description") or "").strip()
        out.append(item(titulek=titulek, odkaz=(it.findtext("link") or "").strip(), urad="Vláda ČR",
                        detail=(popis[:280] + "…") if len(popis) > 280 else (popis or None),
                        cas=kdy.isoformat(), priznak="pozor" if klicove else None))
    out.sort(key=lambda x: (x["priznak"] is None, x["cas"] or ""))
    return out
