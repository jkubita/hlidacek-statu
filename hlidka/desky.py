"""Úřední desky hlídaných úřadů (otevřená data podle OFN Úřední desky, nalezená přes NKOD)."""
from __future__ import annotations

import datetime as dt

from .common import get, item, parse_dt, sparql

DOTAZ = """
PREFIX dcat: <http://www.w3.org/ns/dcat#>
PREFIX dct: <http://purl.org/dc/terms/>
SELECT DISTINCT ?pub ?dl WHERE {
  ?ds dct:publisher ?pub ; dcat:distribution ?d .
  ?d dcat:downloadURL ?dl .
  { ?d dct:conformsTo ?spec } UNION { ?ds dct:conformsTo ?spec }
  FILTER(STRSTARTS(STR(?spec), "https://ofn.gov.cz/úřední-desky"))
}
"""


def najdi_desky(cfg: dict) -> dict[str, list[str]]:
    """Vrátí {IČO: [URL desky,...]} pro hlídané úřady."""
    urady = cfg["urady"]
    desky: dict[str, list[str]] = {}
    for row in sparql(cfg["zdroje"]["nkod_sparql"], DOTAZ):
        ico = row["pub"].rstrip("/").rsplit("/", 1)[-1]
        if ico in urady:
            desky.setdefault(ico, [])
            if row["dl"] not in desky[ico]:
                desky[ico].append(row["dl"])
    return desky


def _cs(v) -> str:
    if isinstance(v, dict):
        return v.get("cs") or next(iter(v.values()), "") or ""
    return v or ""


def _datum(v) -> dt.datetime | None:
    if isinstance(v, dict):
        return parse_dt(v.get("datum_a_čas") or v.get("datum"))
    if isinstance(v, str):
        return parse_dt(v)
    return None


def nacti(cfg: dict, od: dt.datetime, stav: dict) -> tuple[list[dict], list[str]]:
    """Vrací (položky, varování). stav['desky_videno'] = {url_desky: [id, ...]}."""
    urady = cfg["urady"]
    videno: dict = stav.setdefault("desky_videno", {})
    out, varovani = [], []
    try:
        desky = najdi_desky(cfg)
        stav["desky_adresy"] = desky  # záloha pro dny, kdy katalog NKOD nefunguje
    except Exception as e:  # noqa: BLE001
        desky = stav.get("desky_adresy")
        if not desky:
            raise
        varovani.append(f"Katalog NKOD nedostupný ({type(e).__name__}), použity naposledy známé adresy desek.")
    chybi = [urady[i] for i in urady if i not in desky]
    if chybi:
        varovani.append("Úřední deska v NKOD nenalezena: " + ", ".join(chybi))
    for ico, urls in desky.items():
        for url in urls:
            try:
                data = get(url, headers={"Accept": "application/ld+json, application/json"}, timeout=90).json()
            except Exception as e:  # noqa: BLE001
                varovani.append(f"{urady[ico]}: deska nejde načíst ({type(e).__name__})")
                continue
            info = data.get("informace") or data.get("informace_na_úřední_desce") or []
            prvni_beh = url not in videno
            stare = set(videno.get(url, []))
            nove_id = []
            for i in info:
                ident = i.get("iri") or i.get("url") or _cs(i.get("název"))
                nove_id.append(ident)
                if ident in stare:
                    continue
                vyveseni = _datum(i.get("vyvěšení"))
                if prvni_beh and (vyveseni is None or vyveseni.date() < od.date()):
                    continue  # při prvním běhu nezahltit starými oznámeními
                odkaz = i.get("url")
                if not odkaz:
                    dok = i.get("dokument") or []
                    if dok and isinstance(dok, list):
                        odkaz = dok[0].get("url")
                detail = []
                if i.get("číslo_jednací"):
                    detail.append(f"č. j. {i['číslo_jednací']}")
                if i.get("agenda"):
                    ag = i["agenda"]
                    ag = ag[0] if isinstance(ag, list) and ag else ag
                    nazev_ag = _cs(ag.get("název")) if isinstance(ag, dict) else ""
                    if nazev_ag:
                        detail.append(nazev_ag)
                out.append(item(
                    titulek=_cs(i.get("název")) or "(bez názvu)",
                    odkaz=odkaz,
                    urad=urady[ico],
                    detail=" · ".join(detail) or None,
                    cas=vyveseni.isoformat() if vyveseni else None,
                ))
            videno[url] = nove_id[-3000:]
    out.sort(key=lambda x: (x["urad"] or "", x["cas"] or ""))
    return out, varovani
