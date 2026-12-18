"""Poslanecká sněmovna: ústní interpelace (vylosované pořadí a stav projednání) a písemné interpelace,
jejichž odpovědi čekají na projednání ve Sněmovně. Zdroj: stránky psp.cz (kódování windows-1250)."""
from __future__ import annotations

import datetime as dt
import html
import re

from .common import PRAHA, get, item

MESICE = {"ledna": 1, "února": 2, "března": 3, "dubna": 4, "května": 5, "června": 6, "července": 7,
          "srpna": 8, "září": 9, "října": 10, "listopadu": 11, "prosince": 12}


def _stahni(url: str) -> str:
    return get(url, timeout=60).content.decode("cp1250", errors="replace")


def _cist(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", html.unescape(s).replace("\xa0", " ")).strip()


def _jmeno(bunka: str) -> str:
    """Jen jméno bez titulů (z odkazu, nebo když odkaz chybí, z textu buňky)."""
    m = re.search(r"<a [^>]*>(.*?)</a>", bunka, re.S)
    if m:
        return _cist(m.group(1))
    slova = _cist(bunka).split(",")[0].split()
    while len(slova) > 2 and ("." in slova[0] or slova[0] == "et"):
        slova.pop(0)
    return " ".join(slova)


def _stav(radek: str, projednano: bool, vec: str) -> tuple[str, str | None]:
    """Stav podle formátování na psp.cz (legenda pod tabulkou):
    šedé pozadí = přednesené (kurzíva: odpověď písemně, (N) = interpelovaný nepřítomen),
    přeškrtnuté = vzato zpět / propadlo, přeškrtnuté kurzívou = zrušeno, jinak stav zatím neznámý."""
    s, i = "<s>" in radek, "<i>" in radek
    if projednano:
        if not i:
            return "přednesena, odpověď na místě", None
        if "(N)" in vec:
            return "přednesena – člen vlády nepřítomen, odpoví písemně do 30 dní", "pozor"
        return "přednesena – odpoví písemně do 30 dní", None
    if s and i:
        return "nepřednesena – zrušena", None
    if s:
        return "nepřednesena – vzata zpět nebo propadla", None
    return "zatím neprojednána", None


def parsuj_losovani(text: str) -> list[dict]:
    """Řádky z vylosovaného pořadí (obě tabulky: na předsedu vlády a na členy vlády)."""
    out = []
    for cast in re.split(r"<h2>", text)[1:]:
        nadpis = _cist(cast.split("</h2>", 1)[0]).lower()
        if "interpelac" not in nadpis:
            continue
        na_premiera = "předsedu vlády" in nadpis
        for m in re.finditer(r'<tr valign=top( bgcolor="#ececec")?>(.*?)</tr>', cast, re.S):
            bunky = re.findall(r"<td[^>]*>(.*?)</td>", m.group(2), re.S)
            if len(bunky) < 4:
                continue
            vec_raw = _cist(bunky[3])
            stav, priznak = _stav(m.group(2), bool(m.group(1)), vec_raw)
            vec = re.sub(r"\s*\(N\)\s*$", "", vec_raw)
            vec = re.sub(r"^ve věci\s+(ve věci\s+)?", "", vec).strip()
            out.append({"premier": na_premiera, "poradi": _cist(bunky[0]).rstrip("."),
                        "poslanec": _jmeno(bunky[1]), "clen": _jmeno(bunky[2]), "vec": vec,
                        "stav": stav, "priznak": priznak, "prednesena": stav.startswith("přednesena")})
    return out


def parsuj_steno(text: str) -> dict[str, str]:
    """Z pořadu schůze ve stenoprotokolech: datum -> odkaz na začátek ústních interpelací toho dne."""
    i = text.find("Ústní interpelace</b>")
    if i < 0:
        return {}
    blok = text[i: text.find("</p>", i)]
    out = {}
    for href, den, mesic, rok in re.findall(
            r'href="([^"]+)">Projednávání</a>[^(]*\((\d+)\.\s*(\w+)\s+(\d{4})\)', blok):
        if mesic in MESICE:
            out[dt.date(int(rok), MESICE[mesic], int(den)).isoformat()] = href
    return out


def parsuj_recniky(text: str) -> tuple[str | None, list[tuple[str, str]]]:
    """Ze stránky stenozáznamu jednoho dne: kotva začátku bloku „Ústní interpelace“ a seznam
    vystoupení v něm v pořadí, jak zazněla: [(řečník, odkaz na jeho vystoupení), ...]."""
    m = re.search(r"<b>\s*\d+\.\s*Ústní interpelace\s*</b>", text)
    if not m:
        return None, []
    kotvy = re.findall(r'name="(q\d+)"', text[:m.start()])
    blok = text[m.end():]
    konec = re.search(r"<b>", blok)
    blok = blok[:konec.start()] if konec else blok
    recnici = [(_cist(jm), href) for href, jm in re.findall(r'<a href="(s\d+\.htm#r\d+)">(.*?)</a>', blok, re.S)]
    return (kotvy[-1] if kotvy else None), recnici


def prirad_vystoupeni(radky: list[dict], recnici: list[tuple[str, str]]) -> dict[int, str]:
    """Přednesené interpelace (v pořadí projednání: nejdřív na premiéra, pak na ministry) spáruje
    s prvním vystoupením tazatele ve stenozáznamu. Vrací {index řádku: odkaz na vystoupení}."""
    poradi = sorted((i for i, r in enumerate(radky) if r["prednesena"]),
                    key=lambda i: (not radky[i]["premier"],
                                   int(radky[i]["poradi"]) if radky[i]["poradi"].isdigit() else 999))

    def jmeno(recnik: str) -> str:
        return re.sub(r"^(Poslanec|Poslankyně)\s+", "", recnik).strip()

    out, kurzor = {}, 0
    for i in poradi:
        hledany = radky[i]["poslanec"]
        for j in range(kurzor, len(recnici)):
            if recnici[j][0].startswith(("Poslanec", "Poslankyně")) and jmeno(recnici[j][0]) == hledany:
                out[i] = recnici[j][1]
                # doplňující otázka téhož poslance hned po odpovědi už k této interpelaci patří
                kurzor = j + 3 if j + 2 < len(recnici) and jmeno(recnici[j + 2][0]) == hledany else j + 1
                break
    return out


def ustni(cfg: dict, stav: dict, do: dt.datetime) -> tuple[list[dict], list[str]]:
    """Ústní interpelace z posledních dní. Dnešní (po ranním losování) se ukážou jako náhled,
    po skončení interpelačního dne se vypíšou s konečným stavem a den se označí jako hotový."""
    base = cfg["zdroje"]["psp_sqw"]
    obdobi = cfg["psp_obdobi"]
    dnes = do.astimezone(PRAHA).date()
    seznam = _stahni(f"{base}interp.sqw?o={obdobi}")
    dny = sorted(set(re.findall(rf'interp\.sqw\?o={obdobi}&(?:amp;)?s=(\d+)&(?:amp;)?dx=(\d{{8}})', seznam)),
                 key=lambda x: x[1])
    hotovo: list = stav.setdefault("interpelace_hotovo", [])
    polozky, varovani = [], []
    for schuze, dx in dny:
        den = dt.date(int(dx[:4]), int(dx[4:6]), int(dx[6:]))
        klic = f"{obdobi}/{schuze}/{dx}"
        if klic in hotovo or not (dnes - dt.timedelta(days=4) <= den <= dnes):
            continue
        url = f"{base}interp.sqw?o={obdobi}&s={schuze}&dx={dx}"
        radky = parsuj_losovani(_stahni(url))
        steno, vystoupeni = "", {}
        try:
            idx = f"https://www.psp.cz/eknih/{cfg['psp_steno']}/stenprot/{int(schuze):03d}schuz/"
            h = parsuj_steno(_stahni(idx + "index.htm")).get(den.isoformat())
            if h:
                stranka = idx + h.split("#")[0]
                kotva, recnici = parsuj_recniky(_stahni(stranka))
                steno = stranka + (f"#{kotva}" if kotva else "")
                vystoupeni = {k: idx + v for k, v in prirad_vystoupeni(radky, recnici).items()}
        except Exception:  # noqa: BLE001  stenozáznam je jen bonus
            pass
        hotovy_den = den < dnes
        if hotovy_den:
            hotovo.append(klic)
        datum = f"{den.day}. {den.month}. {den.year}"
        prednes = [r for r in radky if r["prednesena"]]
        pisemne_n: dict[str, int] = {}
        for r in radky:
            if "písemně" in r["stav"]:
                pisemne_n[r["clen"]] = pisemne_n.get(r["clen"], 0) + 1
        nepritomni = sorted(pisemne_n, key=lambda k: -pisemne_n[k])
        if hotovy_den or prednes:
            souhrn = f"Interpelační den {datum} ({schuze}. schůze): přednesených {len(prednes)} z {len(radky)} vylosovaných"
            detail = ("Písemně odpoví (do 30 dní): " + ", ".join(f"{k} ({pisemne_n[k]}×)" for k in nepritomni)
                      ) if nepritomni else "Všichni interpelovaní odpovídali na místě."
        else:
            souhrn = f"Vylosováno na {datum} ({schuze}. schůze): {len(radky)} ústních interpelací"
            detail = "Na premiéra 14:30–16:00, na ministry do 18:00. Stav se doplní po skončení."
        polozky.append(item(titulek=souhrn, odkaz=steno or url, urad="Poslanecká sněmovna",
                            detail=detail, cas=den.isoformat(), priznak="pozor" if nepritomni else None))
        for k, r in enumerate(radky):
            r["vystoupeni"] = vystoupeni.get(k)
        radky.sort(key=lambda r: (not r["premier"], not r["prednesena"],
                                  0 if r["prednesena"] or r["stav"] == "zatím neprojednána" else 1,
                                  int(r["poradi"]) if r["poradi"].isdigit() else 999))
        for r in radky:
            if hotovy_den and r["stav"] == "zatím neprojednána":
                r["stav"] = "stav psp.cz neuvádí"
            info = [r["stav"], f"pořadí {r['poradi']}", f"{schuze}. schůze"]
            if r["prednesena"] and r.get("vystoupeni"):
                info.append("odkaz vede na vystoupení ve stenozáznamu")
            elif r["prednesena"] and steno:
                info.append("text ve stenozáznamu dne")
            odkaz = r.get("vystoupeni") or (steno if r["prednesena"] and steno else None)
            polozky.append(item(
                titulek=f"{r['poslanec']} → {r['clen']}: {r['vec']}",
                odkaz=odkaz or url + f"#{'p' if r['premier'] else 'm'}{r['poradi']}",
                urad="Interpelace na premiéra" if r["premier"] else "Interpelace na člena vlády",
                detail=" · ".join(info), cas=den.isoformat(), priznak=r["priznak"]))
    stav["interpelace_hotovo"] = hotovo[-60:]
    return polozky, varovani


def pisemne(cfg: dict, stav: dict) -> tuple[list[dict], list[str]]:
    """Nové sněmovní tisky s písemnými interpelacemi a odpověďmi, které čekají na projednání ve Sněmovně."""
    base = cfg["zdroje"]["psp_sqw"]
    obdobi = cfg["psp_obdobi"]
    text = _stahni(f"{base}hp.sqw?k=691")
    nalez = re.findall(r'historie\.sqw\?o=(\d+)&(?:amp;)?t=(\d+)">\d+</a>/0</td>\s*<td[^>]*>'
                       r'<a href="([^"]+)">(.*?)</a>', text, re.S)
    videno: list = stav.setdefault("pisemne_interpelace_videno", [])
    prvni = not videno
    polozky = []
    for o, t, odkaz_text, nazev in nalez:
        klic = f"{o}/{t}"
        if klic in videno:
            continue
        videno.append(klic)
        if prvni:
            continue
        nazev = _cist(nazev)
        m = re.match(r"Písemná interpelace (poslan\w+ .+?) na (.+?) ve věci (.+)$", nazev)
        titulek = f"{m.group(1)} → {m.group(2)}: {m.group(3)}" if m else nazev
        polozky.append(item(titulek=titulek, odkaz=base + html.unescape(odkaz_text),
                            urad="Písemná interpelace",
                            detail=f"sněmovní tisk {t} – odpověď člena vlády zařazená k projednání ve Sněmovně "
                                   f"(čtvrtky 9–11 h)"))
    stav["pisemne_interpelace_videno"] = videno[-500:]
    if prvni:
        return [], [f"Písemné interpelace: první běh, výchozí stav nastaven ({len(nalez)} neprojednaných tisků)."]
    return polozky, []
