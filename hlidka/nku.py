"""Nejvyšší kontrolní úřad: nové tiskové zprávy o výsledcích kontrol, zahajované kontroly a jednání Kolegia (RSS)."""
from __future__ import annotations

import datetime as dt
import email.utils
import re
import xml.etree.ElementTree as ET

from .common import PRAHA, get, item

DRUHY = [  # (část adresy, popisek, pořadí)
    ("/tiskove-zpravy/", "výsledek kontroly / tisková zpráva", 0),
    ("/zahajovane-kontroly/", "zahajované kontroly", 1),
    ("/jednani-kolegia/", "jednání Kolegia NKÚ (schválené kontrolní závěry)", 2),
]
SILNE = re.compile(r"závažn|porušil|porušen|neúčeln|nehospodárn|podezřen|oznámení orgánům|nezákonn", re.I)


def nacti(cfg: dict, stav: dict, do: dt.datetime) -> tuple[list[dict], list[str]]:
    """RSS má u položek jen datum (bez času), proto se nové položky poznávají podle odkazu, ne podle času."""
    r = get(cfg["zdroje"]["nku_rss"], timeout=60)
    root = ET.fromstring(r.content)
    videno: list = stav.setdefault("nku_videno", [])
    prvni = not videno
    dnes = do.astimezone(PRAHA).date()
    out = []
    for it in root.iter("item"):
        odkaz = (it.findtext("link") or "").strip().replace("http://", "https://", 1)
        if not odkaz or odkaz in videno:
            continue
        videno.append(odkaz)
        try:
            kdy = email.utils.parsedate_to_datetime((it.findtext("pubDate") or "").strip()).date()
        except (TypeError, ValueError):
            kdy = None
        if prvni and (kdy is None or kdy < dnes - dt.timedelta(days=3)):
            continue  # při prvním běhu jen čerstvé položky, zbytek se označí jako viděný
        titulek = (it.findtext("title") or "").strip()
        popis = re.sub(r"\s+", " ", (it.findtext("description") or "")).strip()
        druh, poradi = next(((p, n) for k, p, n in DRUHY if k in odkaz), ("ostatní", 3))
        detail = druh + (f" · {popis[:300]}…" if len(popis) > 300 else (f" · {popis}" if popis else ""))
        out.append(item(titulek=titulek, odkaz=odkaz, urad="Nejvyšší kontrolní úřad", detail=detail,
                        cas=kdy.isoformat() if kdy else None,
                        priznak="pozor" if poradi == 0 and SILNE.search(titulek + " " + popis) else None)
                   | {"_poradi": poradi})
    stav["nku_videno"] = videno[-300:]
    out.sort(key=lambda x: (x.pop("_poradi"), x["cas"] or ""))
    return out, []
