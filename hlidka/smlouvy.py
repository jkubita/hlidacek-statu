"""Registr smluv: smlouvy hlídaných úřadů nad zvolenou částku, zveřejněné od posledního běhu.

Čte otevřená data (XML dumpy) z data.smlouvy.gov.cz. Nejdřív zkusí denní dumpy za
dny od posledního běhu, a když nejsou, projde průběžně aktualizovaný měsíční dump.
"""
from __future__ import annotations

import datetime as dt
import re
import tempfile
import xml.etree.ElementTree as ET

from . import dotace
from .common import PRAHA, get, item, kc, nova_firma, parse_dt


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child(el, name):
    for c in el:
        if _local(c.tag) == name:
            return c
    return None


def _text(el, name):
    c = _child(el, name) if el is not None else None
    return (c.text or "").strip() if c is not None and c.text else ""


def _odkazy_dumpu(cfg: dict) -> list[str]:
    r = get(cfg["zdroje"]["smlouvy_index"], timeout=60)
    urls = re.findall(r"https?://[^<>\"\s]+?\.xml", r.text)
    if not urls:  # relativní odkazy
        urls = [cfg["zdroje"]["smlouvy_base"] + u for u in re.findall(r"(dump_[0-9_]+\.xml)", r.text)]
    return list(dict.fromkeys(urls))


def _vyber_dumpy(urls: list[str], od: dt.datetime, do: dt.datetime) -> list[str]:
    denni, mesicni = {}, {}
    for u in urls:
        m = re.search(r"dump_(\d{4})_(\d{2})_(\d{2})\.xml$", u)
        if m:
            denni[dt.date(int(m[1]), int(m[2]), int(m[3]))] = u
            continue
        m = re.search(r"dump_(\d{4})_(\d{2})\.xml$", u)
        if m:
            mesicni[(int(m[1]), int(m[2]))] = u
    dny = []
    d = od.astimezone(PRAHA).date()
    while d <= do.astimezone(PRAHA).date():
        dny.append(d)
        d += dt.timedelta(days=1)
    if denni and all(x in denni for x in dny[:-1]):  # dnešní den ještě dump mít nemusí
        return [denni[x] for x in dny if x in denni]
    mesice = sorted({(x.year, x.month) for x in dny})
    return [mesicni[m] for m in mesice if m in mesicni]


def _hodnota(sml) -> float | None:
    for pole in ("hodnotaVcetneDph", "hodnotaBezDph"):
        t = _text(sml, pole)
        if t:
            try:
                return float(t.replace(",", "."))
            except ValueError:
                pass
    cizi = _child(sml, "ciziMena")
    if cizi is not None and _text(cizi, "mena").upper() == "CZK":
        try:
            return float(_text(cizi, "hodnota"))
        except ValueError:
            pass
    return None


def nacti(cfg: dict, od: dt.datetime, do: dt.datetime, stav: dict | None = None) -> list[dict]:
    """Smlouvy hlídaných úřadů. Položky nad prahem jdou do rubriky Velké smlouvy; menší smlouvy
    (od proverit.prah_kc) se vracejí jen tehdy, když splní některé pravidlo pro K prověření."""
    stav = stav if stav is not None else {}
    urady = cfg["urady"]
    prah = cfg["prah_smlouvy_kc"]
    pr = cfg.get("proverit", {})
    prah_pr = pr.get("prah_kc", prah)
    out: dict[str, dict] = {}
    dumpy = _vyber_dumpy(_odkazy_dumpu(cfg), od, do)
    if not dumpy:
        raise RuntimeError("v indexu registru smluv jsem nenašel dump pro hlídané období")
    for url in dumpy:
        with tempfile.TemporaryFile() as tmp:
            r = get(url, stream=True, timeout=600)
            for chunk in r.iter_content(1 << 20):
                tmp.write(chunk)
            tmp.seek(0)
            for _, el in ET.iterparse(tmp, events=("end",)):
                if _local(el.tag) != "zaznam":
                    continue
                kdy = parse_dt(_text(el, "casZverejneni"))
                sml = _child(el, "smlouva")
                if sml is None or kdy is None or kdy < od:
                    el.clear()
                    continue
                subj = _child(sml, "subjekt")
                ico = _text(subj, "ico").zfill(8) if subj is not None else ""
                strany = [s for s in sml if _local(s.tag) == "smluvniStrana"]
                ico_stran = [_text(s, "ico").zfill(8) for s in strany]
                hlidany = ico if ico in urady else next((i for i in ico_stran if i in urady), None)
                hodnota = _hodnota(sml)
                if not hlidany or hodnota is None or hodnota < prah_pr:
                    el.clear()
                    continue
                ident = _child(el, "identifikator")
                id_sml = _text(ident, "idSmlouvy") if ident is not None else ""
                protistrany = [(_text(s, "nazev"), _text(s, "ico")) for s in strany
                               if _text(s, "ico").zfill(8) != hlidany]
                detail = f"{kc(hodnota)} · protistrana: {', '.join(n for n, _ in protistrany if n) or 'neuvedena'}"
                uzavreno = _text(sml, "datumUzavreni")
                if uzavreno:
                    detail += f" · uzavřeno {uzavreno}"
                # --- pravidla K prověření ---
                duvody = []
                d_uzavreni = parse_dt(uzavreno)
                if d_uzavreni:
                    zpozdeni = (kdy.date() - d_uzavreni.date()).days
                    if zpozdeni > pr.get("pozde_zverejneno_dni", 30):
                        duvody.append(f"zveřejněno {zpozdeni} dní po uzavření (zákon o registru smluv: do 30 dní, "
                                      "jinak hrozí zrušení smlouvy)")
                for nazev_p, ico_p in protistrany:
                    if ico_p:
                        d = nova_firma(ico_p, (d_uzavreni or kdy).date(), stav, pr.get("nova_firma_mesicu", 12))
                        if d:
                            duvody.append(d)
                        d = dotace.duvod(cfg, ico_p, nazev_p, hlidany)
                        if d:
                            duvody.append(d)
                if hodnota < prah and not duvody:
                    el.clear()
                    continue
                it = item(
                    titulek=_text(sml, "predmet") or "(bez předmětu)",
                    odkaz=_text(el, "odkaz") or (f"https://smlouvy.gov.cz/smlouva/{id_sml}" if id_sml else None),
                    urad=urady[hlidany],
                    detail=detail,
                    cas=kdy.isoformat(),
                    priznak="velka" if hodnota >= 100_000_000 else None,
                )
                it["_hodnota"] = hodnota
                if duvody:
                    it["proverit"] = duvody
                if hodnota < prah:
                    it["jen_proverit"] = True
                out[id_sml or _text(el, "odkaz")] = it
                el.clear()
    return sorted(out.values(), key=lambda x: -x.pop("_hodnota", 0))
