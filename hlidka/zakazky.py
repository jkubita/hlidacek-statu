"""Věstník veřejných zakázek: formuláře uveřejněné od posledního běhu, kde zadavatelem je hlídaný úřad."""
from __future__ import annotations

import datetime as dt

from . import dotace
from .common import PRAHA, get, item, kc, nova_firma, parse_dt

PODEZRELE = ("průhlednosti", "bez uveřejnění", "bez předchozího uveřejnění")
API = "https://api.vvz.nipez.cz/api/submissions/children/search"
HLAVICKY = {"Accept": "application/json", "Origin": "https://vvz.nipez.cz", "Referer": "https://vvz.nipez.cz/"}


def _projdi(o, klic):
    """Najde všechny hodnoty pod klíčem `klic` kdekoli ve vnořeném JSON (formuláře eForms)."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k == klic:
                yield v
            yield from _projdi(v, klic)
    elif isinstance(o, list):
        for v in o:
            yield from _projdi(v, klic)


def detail_formulare(id_: str, druh: str) -> dict:
    """Druh řízení, počet nabídek a cena z plného formuláře (eForms). Prázdné, když nejde načíst."""
    try:
        r = get(API, params={"submission": id_, "form": f"vvz2-oznameni-{druh}"}, headers=HLAVICKY,
                timeout=45, tries=2)
        data = r.json()
        root = data[0]["data"]["ND-Root"] if data else {}
    except Exception:  # noqa: BLE001
        return {}
    out = {"druh_kod": next(_projdi(root, "BT-105-Procedure"), None),
           "druh_text": next(_projdi(root, "BT-88-Procedure"), None)}
    nabidky = []
    for podani in _projdi(root, "ND-ReceivedSubmissions"):
        for x in podani if isinstance(podani, list) else [podani]:
            if isinstance(x, dict) and x.get("BT-760-LotResult") == "tenders":
                try:
                    nabidky.append(int(x.get("BT-759-LotResult")))
                except (TypeError, ValueError):
                    pass
    out["nabidky"] = nabidky
    ceny = []
    for v in _projdi(root, "BT-720-Tender"):
        try:
            if isinstance(v, dict) and v.get("_currencyID", "CZK") == "CZK":
                ceny.append(float(v["_value"]))
        except (KeyError, TypeError, ValueError):
            pass
    out["cena"] = sum(ceny) if ceny else None
    return out


def nacti(cfg: dict, od: dt.datetime, stav: dict | None = None) -> list[dict]:
    stav = stav if stav is not None else {}
    pr = cfg.get("proverit", {})
    urady = cfg["urady"]
    url = cfg["zdroje"]["vvz_api"]
    out: list[dict] = []
    for page in range(1, 41):  # nejvýš 4000 formulářů na jeden běh
        params = {
            "formGroup": "vz", "form": "vz", "page": page, "limit": 100,
            "workflowPlace": "UVEREJNENO_VVZ",
            "order[data.datumUverejneniVvz]": "DESC",
        }
        r = get(url, params=params, headers={"Accept": "application/json",
                                             "Origin": "https://vvz.nipez.cz",
                                             "Referer": "https://vvz.nipez.cz/"})
        rows = r.json()
        if isinstance(rows, dict):  # pro jistotu, kdyby API vracelo obálku
            rows = rows.get("hydra:member") or rows.get("items") or []
        if not rows:
            break
        starsi = False
        for f in rows:
            d = f.get("data") or {}
            kdy = parse_dt(d.get("datumUverejneniVvz"))
            if kdy and kdy < od:
                starsi = True
                continue
            zad = [z for z in d.get("zadavatele") or [] if (z.get("ico") or "").zfill(8) in urady]
            if not zad:
                continue
            nazev_form = d.get("uzivatelskyNazevFormulare") or "Formulář"
            dodavatele = ", ".join(x.get("nazev", "") for x in d.get("dodavatele") or [] if x.get("nazev"))
            detail = nazev_form + (f" · dodavatel: {dodavatele}" if dodavatele else "")
            if d.get("zakazkaZrusena"):
                detail += " · zakázka zrušena"
            priznak = "pozor" if any(p in nazev_form.lower() for p in PODEZRELE) else None
            duvody = []
            if priznak:
                duvody.append("zakázka zadaná bez předchozího uveřejnění (oznámení o dobrovolné průhlednosti)")
            det = detail_formulare(f.get("id"), d.get("druhFormulare") or "") if d.get("druhFormulare") else {}
            druh_text = (det.get("druh_text") or "").strip()
            if det.get("druh_kod") == "neg-wo-call" or "bez uveřejnění" in druh_text.lower():
                if not priznak:
                    duvody.append(f"zakázka bez soutěže: {druh_text or 'jednací řízení bez uveřejnění'}")
                priznak = "pozor"
            if det.get("nabidky") and min(det["nabidky"]) == 1:
                duvody.append("přišla jediná nabídka – soutěž fakticky neproběhla")
            if druh_text:
                detail += f" · {druh_text}"
            if det.get("nabidky"):
                detail += f" · nabídek: {', '.join(str(n) for n in det['nabidky'])}"
            if det.get("cena"):
                detail += f" · cena {kc(det['cena'])}"
            ico_uradu = (zad[0].get("ico") or "").zfill(8)
            for dod in d.get("dodavatele") or []:
                if dod.get("ico"):
                    duv = dotace.duvod(cfg, dod["ico"], dod.get("nazev", ""), ico_uradu)
                    if duv:
                        duvody.append(duv)
            if "změně závazku" in nazev_form.lower() or "změna závazku" in nazev_form.lower():
                duvody.append("změna závazku ze smlouvy – dodatek, ověřit, o kolik se mění cena a proč")
            for dod in d.get("dodavatele") or []:
                if dod.get("ico"):
                    duv = nova_firma(dod["ico"], (kdy or od).astimezone(PRAHA).date(), stav,
                                     pr.get("nova_firma_mesicu", 12))
                    if duv:
                        duvody.append(duv.replace("dodavatel", f"dodavatel {dod.get('nazev', '')}".strip(), 1))
            out.append(item(
                titulek=d.get("nazevZakazky") or "(bez názvu)",
                odkaz=f"https://vvz.nipez.cz/vyhledat-formular/{f.get('id')}",
                urad=urady[(zad[0].get("ico") or "").zfill(8)],
                detail=detail,
                cas=kdy.isoformat() if kdy else None,
                priznak=priznak,
            ))
            if duvody:
                out[-1]["proverit"] = duvody
        if starsi:
            break
    # zakázky k prověření nahoru
    out.sort(key=lambda x: (not x.get("proverit"), x["priznak"] is None, x["urad"] or ""))
    return out
