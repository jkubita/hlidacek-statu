"""Hlídáček státu: projde zdroje, uloží přehled a vystaví web (e-mail je volitelný a zatím vypnutý)."""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import sys
import traceback
from pathlib import Path

from hlidka import desky, dotace, interpelace, nku, smlouvy, zakazky, zakony
from hlidka.common import PRAHA, session

KOREN = Path(__file__).parent
STAV = KOREN / "state" / "state.json"
DNY = ["pondělí", "úterý", "středa", "čtvrtek", "pátek", "sobota", "neděle"]
MESICE = ["ledna", "února", "března", "dubna", "května", "června", "července",
          "srpna", "září", "října", "listopadu", "prosince"]


def datum_cesky(d: dt.date) -> str:
    return f"{DNY[d.weekday()]} {d.day}. {MESICE[d.month - 1]} {d.year}"


def nacti_stav() -> dict:
    if STAV.exists():
        return json.loads(STAV.read_text(encoding="utf-8"))
    return {}


def uloz_stav(stav: dict) -> None:
    STAV.parent.mkdir(exist_ok=True)
    STAV.write_text(json.dumps(stav, ensure_ascii=False, indent=1), encoding="utf-8")


def sber(cfg: dict, stav: dict, od_vychozi: dt.datetime, do: dt.datetime) -> list[dict]:
    """Každý zdroj si pamatuje poslední úspěšný běh, takže po výpadku dožene zmeškané."""
    sekce = []
    uspech: dict = stav.setdefault("posledni_uspech", {})

    def zkus(nazev, popis, fn, limit=None):
        s = {"nazev": nazev, "popis": popis, "polozky": [], "varovani": [], "chyba": None}
        od = od_vychozi
        if uspech.get(nazev):
            od = max(dt.datetime.fromisoformat(uspech[nazev]), do - dt.timedelta(days=4))
        try:
            res = fn(od)
            if isinstance(res, tuple):
                s["polozky"], s["varovani"] = res
            else:
                s["polozky"] = res
        except Exception as e:  # noqa: BLE001
            s["chyba"] = f"{type(e).__name__}: {e}"[:300]
            traceback.print_exc()
        else:
            uspech[nazev] = do.isoformat()
        hlavni = [p for p in s["polozky"] if not p.get("jen_proverit")][: limit or cfg["max_polozek_na_sekci"]]
        s["polozky"] = hlavni + [p for p in s["polozky"] if p.get("jen_proverit")]
        sekce.append(s)

    zkus("Vláda", "Tiskové zprávy vlády od posledního běhu; výsledky a program jednání jsou nahoře.",
         lambda od: zakony.vlada(cfg, od))
    zkus("Sněmovna – ústní interpelace",
         "Na co se poslanci ptali premiéra a ministrů při čtvrtečních ústních interpelacích (vylosované pořadí "
         "a stav projednání; přednesené odkazují do stenozáznamu). Červeně: člen vlády nepřítomen, odpoví písemně.",
         lambda od: interpelace.ustni(cfg, stav, do), limit=cfg.get("max_interpelaci", 200))
    zkus("Sněmovna – písemné interpelace",
         "Nové sněmovní tisky: písemné interpelace s odpověďmi členů vlády zařazené k projednání ve Sněmovně.",
         lambda od: interpelace.pisemne(cfg, stav))
    zkus("NKÚ", "Nové výsledky kontrol Nejvyššího kontrolního úřadu (tiskové zprávy ke kontrolním závěrům), "
         "zahajované kontroly a jednání Kolegia. Červeně: zpráva mluví o závažných nedostatcích či porušení pravidel.",
         lambda od: nku.nacti(cfg, stav, do))
    zkus("Sbírka zákonů – nově vyhlášené", "Předpisy vyhlášené od posledního běhu.",
         lambda od: zakony.nove_vyhlasene(cfg, stav))
    zkus("Sbírka zákonů – dnes účinné", "Předpisy, kterým dnes začíná platit nové znění.",
         lambda od: zakony.ucinne_dnes(cfg))
    zkus("Velké smlouvy", f"Smlouvy hlídaných úřadů od {cfg['prah_smlouvy_kc'] / 1e6:.0f} mil. Kč zveřejněné v registru smluv.",
         lambda od: smlouvy.nacti(cfg, od, do, stav))
    zkus("Veřejné zakázky", "Formuláře ve Věstníku veřejných zakázek, kde je zadavatelem hlídaný úřad.",
         lambda od: zakazky.nacti(cfg, od, stav))
    zkus("Úřední desky", "Nově vyvěšené dokumenty na úředních deskách hlídaných úřadů.",
         lambda od: desky.nacti(cfg, od, stav))
    return [sestav_proverit(sekce)] + sekce


ZDROJ_JMENO = {"Velké smlouvy": "Registr smluv", "Veřejné zakázky": "Věstník veřejných zakázek"}


def sestav_proverit(sekce: list[dict]) -> dict:
    """Rubrika K prověření: položky, které splnily některé pravidlo. Menší smlouvy, které se do
    rubriky dostaly jen kvůli pravidlu, se z původní rubriky přesunou sem."""
    polozky = []
    for s in sekce:
        zustava = []
        for p in s["polozky"]:
            if p.get("proverit"):
                kopie = dict(p, zdroj=ZDROJ_JMENO.get(s["nazev"], s["nazev"]))
                kopie.pop("jen_proverit", None)
                polozky.append(kopie)
            if not p.pop("jen_proverit", False):
                zustava.append(p)
        s["polozky"] = zustava
    polozky.sort(key=lambda x: -len(x["proverit"]))
    varovani = [dotace.chyba] if dotace.chyba else []
    return {"nazev": "K prověření",
            "popis": "Automaticky označené smlouvy a zakázky. Označení neznamená pochybení – jen důvod podívat se blíž: "
                     "zakázka bez soutěže nebo s jedinou nabídkou, dodavatel, který zároveň dostává dotace, "
                     "pozdě zveřejněná smlouva, dodatek, čerstvě založený dodavatel.",
            "polozky": polozky, "varovani": varovani, "chyba": None}


# ---------- výstup ----------

CSS = """
body{overflow-wrap:anywhere;font-family:Georgia,'Times New Roman',serif;max-width:760px;margin:0 auto;padding:24px 16px;color:#1a1a1a;background:#fbfaf7;line-height:1.45}
h1{font-size:30px;margin:0}
.sub{color:#666;font-family:Arial,sans-serif;font-size:14px;margin:4px 0 24px}
details.sek{border-top:2px solid #1a1a1a}
details.sek:last-of-type{border-bottom:2px solid #1a1a1a}
summary{list-style:none;cursor:pointer;display:flex;align-items:baseline;gap:10px;padding:13px 2px;font-size:19px;font-weight:bold}
summary::-webkit-details-marker{display:none}
summary::before{content:'▸';font-size:14px;color:#8a6d1f;width:12px}
details[open]>summary::before{content:'▾'}
summary:hover .t{text-decoration:underline}
summary .n{font-family:Arial,sans-serif;font-size:13px;color:#888;font-weight:normal;margin-left:auto}
summary .c{font-family:Arial,sans-serif;font-size:12px;font-weight:normal;color:#fff;background:#c0392b;border-radius:10px;padding:1px 7px}
summary .x{font-family:Arial,sans-serif;font-size:12px;font-weight:normal;color:#a33;background:#fbeaea;border-radius:10px;padding:1px 7px}
details[open]>summary{border-bottom:1px solid #e4e1d8}
details.sek>:last-child{margin-bottom:18px}
.popis{font-family:Arial,sans-serif;font-size:13px;color:#777;margin:10px 0}
.ovl{display:flex;gap:8px;margin:-12px 0 18px}
.ovl button{font-family:Arial,sans-serif;font-size:12px;background:none;border:1px solid #bbb;border-radius:4px;padding:4px 10px;cursor:pointer;color:#555}
.ovl button:hover{border-color:#1a1a1a;color:#1a1a1a}
.it{padding:9px 0;border-bottom:1px solid #e4e1d8}
.it a{color:#1a1a1a;text-decoration:none;font-weight:bold}
.it a:hover{text-decoration:underline}
.meta{font-family:Arial,sans-serif;font-size:13px;color:#555;margin-top:2px}
.urad{font-family:Arial,sans-serif;font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:#8a6d1f}
.p-pozor{border-left:4px solid #c0392b;padding-left:9px}
.p-velka{border-left:4px solid #8a6d1f;padding-left:9px}
.p-nove{border-left:4px solid #2c6e49;padding-left:9px}
.chyba{font-family:Arial,sans-serif;font-size:13px;color:#a33;background:#fbeaea;padding:8px;border-radius:4px}
.var{font-family:Arial,sans-serif;font-size:12px;color:#8a6d1f}
.duvod{font-family:Arial,sans-serif;font-size:13px;color:#a3301f;margin-top:3px}
.nic{font-family:Arial,sans-serif;font-size:13px;color:#999;font-style:italic}
footer{margin-top:40px;font-family:Arial,sans-serif;font-size:12px;color:#888}
footer a{color:#888}
"""


JS = """
function vse(o){document.querySelectorAll('details.sek').forEach(d=>d.open=o)}
function zKotvy(){var d=location.hash&&document.getElementById(decodeURIComponent(location.hash.slice(1)));
 if(d&&d.tagName==='DETAILS'){d.open=true;d.scrollIntoView()}}
window.addEventListener('hashchange',zKotvy);zKotvy();
document.querySelectorAll('details.sek').forEach(function(d){d.addEventListener('toggle',function(){
 if(d.open&&history.replaceState)history.replaceState(null,'','#'+d.id)})});
"""


def _kotva(nazev: str) -> str:
    """Krátká adresa kapitoly do odkazu (např. #snemovna-ustni-interpelace)."""
    import unicodedata
    t = unicodedata.normalize("NFKD", nazev.lower()).encode("ascii", "ignore").decode()
    return "-".join(w for w in __import__("re").split(r"[^a-z0-9]+", t) if w)


def _srozumitelne(chyba: str) -> str:
    if chyba.startswith(("ConnectTimeout", "ReadTimeout", "Timeout")):
        return "server zdroje neodpovídá (vypršel čas)"
    if chyba.startswith("SSLError"):
        return "server zdroje má neplatný certifikát"
    if chyba.startswith(("ConnectionError", "HTTPError")):
        return "server zdroje vrátil chybu nebo není dostupný"
    return chyba.split(":", 1)[0]


def _cas(s: str | None) -> str:
    if not s:
        return ""
    try:
        x = dt.datetime.fromisoformat(s).astimezone(PRAHA)
        return f"{x.day}. {x.month}. {x.hour}:{x.minute:02d}" if (x.hour or x.minute) else f"{x.day}. {x.month}."
    except ValueError:
        return ""


def render(sekce: list[dict], od: dt.datetime, do: dt.datetime, archiv_odkaz: str = "archiv/") -> str:
    e = html.escape
    celkem = sum(len(s["polozky"]) for s in sekce)
    dnes = do.astimezone(PRAHA).date()
    casti = [f"<!DOCTYPE html><html lang='cs'><head><meta charset='utf-8'>"
             f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
             f"<title>Hlídáček státu – {e(datum_cesky(dnes))}</title><style>{CSS}</style></head><body>",
             f"<h1>Hlídáček státu</h1><div class='sub'>Co stát zveřejnil od {e(_cas(od.isoformat()))} do "
             f"{e(_cas(do.isoformat()))} · {e(datum_cesky(dnes))} · {celkem} položek</div>"
             "<div class='ovl'><button type='button' onclick='vse(true)'>Rozbalit vše</button>"
             "<button type='button' onclick='vse(false)'>Sbalit vše</button></div>"]
    for s in sekce:
        cervene = sum(1 for p in s["polozky"] if p.get("priznak") == "pozor")
        stitky = (f"<span class='c'>{cervene} ⚑</span>" if cervene else "") + \
                 ("<span class='x'>chyba zdroje</span>" if s["chyba"] else "")
        casti.append(f"<details class='sek' id='{_kotva(s['nazev'])}'><summary><span class='t'>{e(s['nazev'])}</span>"
                     f"<span class='n'>{len(s['polozky'])}</span>{stitky}</summary>"
                     f"<div class='popis'>{e(s['popis'])}</div>")
        if s["chyba"]:
            casti.append(f"<div class='chyba'>Zdroj se nepodařilo načíst: {e(_srozumitelne(s['chyba']))}. Další běh to zkusí znovu a zmeškané doplní.</div>")
        for v in s["varovani"]:
            casti.append(f"<div class='var'>{e(v)}</div>")
        if not s["polozky"] and not s["chyba"]:
            casti.append("<div class='nic'>Nic nového.</div>")
        for p in s["polozky"]:
            trida = f"it p-{p['priznak']}" if p.get("priznak") else "it"
            nadpis = (f"<a href='{e(p['odkaz'])}'>{e(p['titulek'])}</a>" if p.get("odkaz")
                      else f"<b>{e(p['titulek'])}</b>")
            meta = " · ".join(x for x in (_cas(p.get("cas")), p.get("detail") or "") if x)
            if p.get("proverit") and s["nazev"] == "K prověření":
                meta = (f"{p.get('zdroj', '')}: " if p.get("zdroj") else "") + meta
                nadpis += "".join(f"<div class='duvod'>▸ {e(d)}</div>" for d in p["proverit"])
            casti.append(f"<div class='{trida}'><div class='urad'>{e(p.get('urad') or '')}</div>{nadpis}"
                         + (f"<div class='meta'>{e(meta)}</div>" if meta else "") + "</div>")
        casti.append("</details>")
    casti.append("<footer>Automatický přehled z otevřených dat státu: Věstník veřejných zakázek, registr smluv, "
                 "e-Sbírka, úřední desky (NKOD), RSS vlády, psp.cz (interpelace), RSS NKÚ. Před použitím ověřte u zdroje. "
                 f"<a href='{archiv_odkaz}'>Archiv</a> · Jan Kubita s pomocí Claude AI</footer><script>{JS}</script></body></html>")
    return "\n".join(casti)


def sloucit_se_dnem(sekce, od, do):
    """Když už dnes jeden běh proběhl, přidá nové položky k těm dřívějším (nic nemaže)."""
    soubor = KOREN / "data" / f"{do.astimezone(PRAHA).date().isoformat()}.json"
    if not soubor.exists():
        return sekce, od
    drive = json.loads(soubor.read_text(encoding="utf-8"))
    stare = {s["nazev"]: s for s in drive.get("sekce", [])}
    for s in sekce:
        st = stare.get(s["nazev"])
        if not st:
            continue
        klice = {(p.get("odkaz"), p.get("titulek")) for p in s["polozky"]}
        s["polozky"] = s["polozky"] + [p for p in st["polozky"] if (p.get("odkaz"), p.get("titulek")) not in klice]
        s["varovani"] = list(dict.fromkeys(s["varovani"] + st.get("varovani", [])))
    od_drive = dt.datetime.fromisoformat(drive["od"]) if drive.get("od") else od
    return sekce, min(od, od_drive)


def uloz_web(sekce, od, do) -> None:
    docs = KOREN / "docs"
    (docs / "archiv").mkdir(parents=True, exist_ok=True)
    dnes = do.astimezone(PRAHA).date().isoformat()
    (docs / "index.html").write_text(render(sekce, od, do), encoding="utf-8")
    (docs / "archiv" / f"{dnes}.html").write_text(render(sekce, od, do, archiv_odkaz="./"), encoding="utf-8")
    dny = sorted((p.stem for p in (docs / "archiv").glob("20*.html")), reverse=True)
    odkazy = "".join(f"<div class='it'><a href='{d}.html'>{datum_cesky(dt.date.fromisoformat(d))}</a></div>" for d in dny)
    (docs / "archiv" / "index.html").write_text(
        f"<!DOCTYPE html><html lang='cs'><head><meta charset='utf-8'><meta name='viewport' "
        f"content='width=device-width,initial-scale=1'><title>Hlídáček státu – archiv</title><style>{CSS}</style>"
        f"</head><body><h1>Hlídáček státu – archiv</h1><div class='sub'><a href='../'>Dnešní přehled</a></div>"
        f"{odkazy}</body></html>", encoding="utf-8")
    data = KOREN / "data"
    data.mkdir(exist_ok=True)
    (data / f"{dnes}.json").write_text(json.dumps({"od": od.isoformat(), "do": do.isoformat(), "sekce": sekce},
                                                  ensure_ascii=False, indent=1), encoding="utf-8")
    export_pro_moduly()


def export_pro_moduly(dni: int = 7) -> None:
    """docs/data/posledni-dny.json: ploché položky za posledních N dní pro Modul pro zprávy a Modul pro glosy."""
    cil = KOREN / "docs" / "data"
    cil.mkdir(parents=True, exist_ok=True)
    soubory = sorted((KOREN / "data").glob("20*.json"), reverse=True)[:dni]
    polozky, videno = [], set()
    for f in soubory:
        d = json.loads(f.read_text(encoding="utf-8"))
        for s in d.get("sekce", []):
            for p in s.get("polozky", []):
                klic = (p.get("odkaz"), p.get("titulek"))
                if klic in videno:
                    continue
                videno.add(klic)
                polozky.append({"den": f.stem, "sekce": s["nazev"], **p})
    (cil / "posledni-dny.json").write_text(json.dumps({
        "popis": "Hlídáček státu – položky z otevřených dat ústředních úřadů za posledních "
                 f"{dni} dní. 'den' = den přehledu, 'cas' = čas zveřejnění u zdroje (je-li znám), "
                 "'priznak': pozor = zakázka bez uveřejnění / jednání vlády, velka = smlouva nad 100 mil. Kč, "
                 "nove = nově vyhlášený předpis. Sekce 'K prověření' = položky, které splnily automatická pravidla; "
                 "'proverit' = důvody, 'zdroj' = původní rubrika. Označení neznamená pochybení.",
        "vygenerovano": dt.datetime.now(PRAHA).isoformat(timespec="minutes"),
        "pocet": len(polozky),
        "polozky": polozky,
    }, ensure_ascii=False, indent=1), encoding="utf-8")


def posli_email(sekce, od, do) -> None:
    klic, komu, od_koho = (os.environ.get(k) for k in ("BREVO_API_KEY", "EMAIL_TO", "EMAIL_FROM"))
    if not (klic and komu and od_koho):
        print("E-mail přeskočen: chybí BREVO_API_KEY, EMAIL_TO nebo EMAIL_FROM.")
        return
    dnes = do.astimezone(PRAHA).date()
    celkem = sum(len(s["polozky"]) for s in sekce)
    r = session.post("https://api.brevo.com/v3/smtp/email", timeout=60, headers={"api-key": klic}, json={
        "sender": {"email": od_koho, "name": "Hlídáček státu"},
        "to": [{"email": a.strip()} for a in komu.split(",") if a.strip()],
        "subject": f"Hlídáček státu – {datum_cesky(dnes)} ({celkem})",
        "htmlContent": render(sekce, od, do, archiv_odkaz=os.environ.get("ARCHIV_URL", "#")),
    })
    print("Brevo:", r.status_code, r.text[:200])
    r.raise_for_status()


def main() -> int:
    cfg = json.loads((KOREN / "config.json").read_text(encoding="utf-8"))
    stav = nacti_stav()
    do = dt.datetime.now(PRAHA)
    posledni = stav.get("posledni_beh")
    od = dt.datetime.fromisoformat(posledni) if posledni else do - dt.timedelta(hours=24)
    od = max(od, do - dt.timedelta(days=4))  # po výpadku nejvýš 4 dny zpět
    sekce = sber(cfg, stav, od, do)
    sekce, od_dne = sloucit_se_dnem(sekce, od, do)
    uloz_web(sekce, od_dne, do)
    if "--s-emailem" in sys.argv:
        try:
            posli_email(sekce, od, do)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
    stav["posledni_beh"] = do.isoformat()
    uloz_stav(stav)
    for s in sekce:
        print(f"{s['nazev']}: {len(s['polozky'])} položek" + (f" – CHYBA {s['chyba']}" if s["chyba"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
