"""Registr dotací (MF, Monitor státní pokladny – historická data RED): kdo dostal dotace.

Z ročních souborů se jednou za čas postaví malý index IČO příjemce -> dotace podle poskytovatele,
uloží se do cache/dotace_index.json.gz a pravidla K prověření se pak jen dívají do něj.
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import io
import json
import sys
import traceback
import tempfile
import zipfile
from pathlib import Path

from .common import PRAHA, get, kc

CACHE = Path(__file__).resolve().parent.parent / "cache" / "dotace_index.json.gz"
csv.field_size_limit(sys.maxsize)  # některé popisy projektů jsou velmi dlouhé

URL = "https://monitor.statnipokladna.gov.cz/data/extrakty/csv/RED/{rok}_12_Data_RED.zip"

# sloupce CSV (pořadí podle hlavičky souboru)
C_ICO, C_ZDROJ, C_POSKYT, C_ROZH, C_UVOL, C_CLENENI, C_ICO_POSKYT = 1, 10, 11, 15, 16, 20, 23

_index: dict | None = None
chyba: str | None = None


def _cislo(s: str) -> float:
    try:
        return float((s or "0").strip().replace(",", "."))
    except ValueError:
        return 0.0


def _postav(roky: list[int]) -> dict:
    prijemci: dict[str, dict] = {}
    for rok in roky:
        try:
            r = get(URL.format(rok=rok), stream=True, timeout=300)
        except Exception:  # noqa: BLE001  (soubor za daný rok nemusí existovat)
            continue
        with tempfile.TemporaryFile() as tmp:
            for chunk in r.iter_content(1 << 20):
                tmp.write(chunk)
            tmp.seek(0)
            with zipfile.ZipFile(tmp) as z:
                for jmeno in z.namelist():
                    if not jmeno.lower().endswith(".csv"):
                        continue
                    with z.open(jmeno) as f:
                        text = io.TextIOWrapper(f, encoding="utf-8", errors="replace", newline="")
                        rd = csv.reader(text, delimiter=";")
                        next(rd, None)
                        for row in rd:
                            if len(row) <= C_ICO_POSKYT:
                                continue
                            ico = row[C_ICO].strip()
                            if not ico.isdigit() or int(ico) == 0:
                                continue
                            if row[C_CLENENI].strip() == "11" or "vlastní zdroje" in row[C_ZDROJ].lower():
                                continue  # vlastní peníze příjemce nejsou dotace
                            castka = _cislo(row[C_ROZH]) or _cislo(row[C_UVOL])
                            if castka <= 0:
                                continue
                            p = prijemci.setdefault(ico.zfill(8), {"c": 0.0, "p": {}})
                            p["c"] += castka
                            ico_pos = row[C_ICO_POSKYT].strip().zfill(8)
                            pos = p["p"].setdefault(ico_pos, [row[C_POSKYT].strip(), 0.0, 0])
                            pos[1] += castka
                            pos[2] += 1
    for p in prijemci.values():  # zaokrouhlit, ať je soubor menší
        p["c"] = round(p["c"])
        for v in p["p"].values():
            v[1] = round(v[1])
    return prijemci


def index(cfg: dict) -> dict:
    """Načte index z cache; když je starší než 30 dní nebo chybí, postaví ho znovu."""
    global _index, chyba
    if _index is not None:
        return _index
    pr = cfg.get("proverit", {})
    dnes = dt.datetime.now(PRAHA).date()
    try:
        if CACHE.exists():
            data = json.loads(gzip.decompress(CACHE.read_bytes()))
            if (dnes - dt.date.fromisoformat(data["postaveno"])).days < 30:
                _index = data["prijemci"]
                return _index
        roky = list(range(dnes.year - pr.get("dotace_roky", 3) + 1, dnes.year + 1))
        prijemci = _postav(roky)
        if not prijemci:
            raise RuntimeError("Registr dotací: nepodařilo se stáhnout žádný roční soubor")
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_bytes(gzip.compress(json.dumps(
            {"postaveno": dnes.isoformat(), "roky": roky, "prijemci": prijemci},
            ensure_ascii=False, separators=(",", ":")).encode()))
        _index = prijemci
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        chyba = f"Registr dotací nedostupný ({type(e).__name__}), pravidlo o dotacích dnes nekontrolováno."
        if CACHE.exists():  # radši starý index než žádný
            try:
                _index = json.loads(gzip.decompress(CACHE.read_bytes()))["prijemci"]
            except Exception:  # noqa: BLE001
                _index = {}
        else:
            _index = {}
    return _index


def duvod(cfg: dict, ico: str, nazev: str, ico_uradu: str) -> str | None:
    """Důvod k prověření, když dodavatel zároveň dostává dotace (zvlášť od téhož úřadu)."""
    ico = (ico or "").strip().zfill(8)
    p = index(cfg).get(ico)
    min_kc = cfg.get("proverit", {}).get("dotace_min_kc", 1_000_000)
    if not p or p["c"] < min_kc:
        return None
    kdo = f"dodavatel {nazev} (IČO {ico})".replace("  ", " ") if nazev else f"dodavatel (IČO {ico})"
    roky = cfg.get("proverit", {}).get("dotace_roky", 3)
    text = f"{kdo} zároveň dostal dotace za {kc(p['c'])} (za poslední {roky} roky)"
    od_uradu = p["p"].get(ico_uradu)
    if od_uradu:
        text += f", z toho od stejného úřadu {kc(od_uradu[1])} ({od_uradu[2]}×)"
    else:
        hlavni = max(p["p"].values(), key=lambda v: v[1])
        text += f", nejvíc od: {hlavni[0]} ({kc(hlavni[1])})"
    return text
