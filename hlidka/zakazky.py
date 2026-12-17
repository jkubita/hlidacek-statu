"""Věstník veřejných zakázek: formuláře uveřejněné od posledního běhu, kde zadavatelem je hlídaný úřad."""
from __future__ import annotations

import datetime as dt

from .common import PRAHA, get, item, nova_firma, parse_dt

PODEZRELE = ("průhlednosti", "bez uveřejnění", "bez předchozího uveřejnění")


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
