"""Offline test modulů Sněmovna (interpelace) a NKÚ s výřezy skutečných stránek. Spuštění: python -m tests.test_interpelace"""
import datetime as dt
import json

from hlidka import interpelace, nku
from hlidka.common import PRAHA

CFG = json.load(open("config.json", encoding="utf-8"))

SEZNAM = """<tr class="active"><td class="col-number"><a href="interp.sqw?o=10&amp;s=37"><b>37. schůze</b></a></td>
<td>od 24.&nbsp;listopadu&nbsp;2026, losování <a href="interp.sqw?o=10&amp;s=37&amp;dx=20261126">26.&nbsp;11.</a>,
<a href="interp.sqw?o=10&amp;s=37&amp;dx=20261217">17.&nbsp;12.&nbsp;2026</a></td></tr>"""

LOS = """<h1>Vylosované pořadí</h1><h2>Vylosované pořadí ústních interpelací na předsedu vlády</h2><table border=1>
<tr class="barva-modra2"><td><b>Pořadí</b></td><td><b>Poslanec</b></td><td><b>Interpelace na</b></td><td><b>Věc</b></td></tr>
<tr valign=top bgcolor="#ececec"><td align="right">1.&nbsp;</td><td>Mgr.&nbsp;<a href="detail.sqw?o=10&id=7002">Karel&nbsp;Dvořák</a></td><td>Ing.&nbsp;<a href="detail.sqw?o=10&id=6150">Andrej&nbsp;Babiš</a></td><td><i>ve věci Konec analytiků: Dost bylo analýz?</i></td></tr>
<tr valign=top bgcolor="#ececec"><td align="right">2.&nbsp;</td><td>MUDr.&nbsp;<a href="detail.sqw?o=10&id=7046">Eva&nbsp;Šrámková</a></td><td>Ing.&nbsp;<a href="detail.sqw?o=10&id=6150">Andrej&nbsp;Babiš</a></td><td><i>ve věci ve věci pokynu ke zrušení závazných výživových norem ve školních jídelnách</i></td></tr>
<tr valign=top><td align="right">3.&nbsp;</td><td><a href="detail.sqw?o=10&id=7011">Matěj&nbsp;Hlavatý</a></td><td>Ing.&nbsp;<a href="detail.sqw?o=10&id=6150">Andrej&nbsp;Babiš</a></td><td><s>ve věci Výběr systému protivzdušné obrany</s></td></tr>
</table><h2>Vylosované pořadí ústních interpelací na členy vlády</h2><table border=1>
<tr valign=top bgcolor="#ececec"><td align="right">1.&nbsp;</td><td>doc. Ing.&nbsp;<a href="detail.sqw?o=10&id=7042">Lucie&nbsp;Sedmihradská</a>,&nbsp;Ph.D.</td><td>doc. Ing.&nbsp;<a href="detail.sqw?o=10&id=6621">Karel&nbsp;Havlíček</a>,&nbsp;Ph.D., MBA</td><td><i>ve věci Metodika financování (N)</i></td></tr>
<tr valign=top bgcolor="#ececec"><td align="right">3.&nbsp;</td><td>Mgr.&nbsp;<a href="detail.sqw?o=10&id=7048">Kateřina&nbsp;Stojanová</a></td><td>JUDr.&nbsp;Jeroným&nbsp;Tejc</td><td>ve věci přípravy zákona</td></tr>
<tr valign=top bgcolor="#ececec"><td align="right">4.&nbsp;</td><td>Bc.&nbsp;<a href="detail.sqw?o=10&id=7015">Jakub&nbsp;Krainer</a></td><td>Ivan&nbsp;Bednárik,&nbsp;MBA</td><td>ve věci Provoz motorových člunů</td></tr>
<tr valign=top><td align="right">27.&nbsp;</td><td>Mgr.&nbsp;<a href="detail.sqw?o=10&id=6881">Petr&nbsp;Hladík</a></td><td>JUDr.&nbsp;<a href="detail.sqw?o=10&id=6545">Alena&nbsp;Schillerová</a>,&nbsp;Ph.D.</td><td><s><i>ve věci Nákup vozidel na MF</i></s></td></tr>
<tr valign=top><td align="right">30.&nbsp;</td><td>Ing. et Ing.&nbsp;Martin&nbsp;Šmída</td><td>Ing.&nbsp;Martin&nbsp;Šebestyán,&nbsp;MBA</td><td>ve věci Odklad výplaty podpor ANC</td></tr>
</table><hr noshade>Stav projednávání:<table border=0><tr><td bgcolor="#ececec">Přednesené&nbsp;</td></tr></table>"""

STENO = """<a name="b195" id="b195"></a><b>195. Ústní interpelace</b><br><br>
<a href="37-3.html#q360">Projednávání</a>, část č. 1 (26. listopadu 2026)<br>
<a href="37-10.html#q1315">Projednávání</a>, část č. 2 (17. prosince 2026)<br>
</p><p>"""

HP = """<table><tr class="lightblue"><td><b>Číslo</b></td><td><b>Název</b></td></tr><tr><td class="a-top"><a href="historie.sqw?o=10&t=191">191</a>/0</td><td><a href="text/tiskt.sqw?O=10&CT=191&CT1=0">Písemná interpelace poslankyně Gabriely Svárovské na předsedu vlády Andreje Babiše ve věci zajištění financí</a></td></tr>
<tr><td class="a-top"><a href="historie.sqw?o=10&t=241">241</a>/0</td><td><a href="text/tiskt.sqw?O=10&CT=241&CT1=0">Písemná interpelace poslance Mariana Jurečky na předsedu vlády Andreje Babiše ve věci stanovení měřitelných cílů vlády</a></td></tr></table>"""

NKU = """<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel><title>NKÚ</title>
<item><title>Cermat chyboval při zakázkách za miliony, problémy i v hospodaření NPI</title>
<link>http://www.nku.cz/cz/pro-media/tiskove-zpravy/cermat-chyboval-id16161/</link>
<description>Nejvyšší kontrolní úřad zjistil závažné nedostatky při hospodaření Cermatu.</description>
<pubDate>Wed, 16 Dec 2026 00:00:00 GMT</pubDate></item>
<item><title>18. jednání Kolegia NKÚ dne 7.12.2026</title><link>http://www.nku.cz/cz/pro-media/jednani-kolegia/18-id16144/</link>
<description></description><pubDate>Fri, 11 Dec 2026 00:00:00 GMT</pubDate></item>
<item><title>Kontroly zahajované v prosinci 2026</title><link>http://www.nku.cz/cz/pro-media/zahajovane-kontroly/prosinec-id16109/</link>
<description></description><pubDate>Mon, 30 Nov 2026 00:00:00 GMT</pubDate></item>
</channel></rss>"""

hp_text = {"t": HP}


class R:
    def __init__(self, text):
        self.content = text.encode("cp1250") if "<?xml" not in text else text.encode()


def fake_get(url, **kw):
    if url.endswith("interp.sqw?o=10"):
        return R(SEZNAM)
    if "interp.sqw" in url:
        return R(LOS)
    if "stenprot" in url:
        return R(STENO)
    if "hp.sqw?k=691" in url:
        return R(hp_text["t"])
    if "nku.cz" in url:
        return R(NKU)
    raise AssertionError(url)


interpelace.get = fake_get
nku.get = fake_get

# --- ústní interpelace: den 17. 12., běh v pátek ráno => hotový den se vypíše a označí
stav: dict = {}
DO = dt.datetime(2026, 12, 18, 4, 41, tzinfo=PRAHA)
p, _ = interpelace.ustni(CFG, stav, DO)
souhrn, *radky = p
assert "přednesených 5 z 8" in souhrn["titulek"], souhrn
assert "Andrej Babiš (2×)" in souhrn["detail"] and "Karel Havlíček (1×)" in souhrn["detail"], souhrn
assert souhrn["odkaz"].endswith("037schuz/37-10.html#q1315"), souhrn
assert radky[0]["titulek"] == "Karel Dvořák → Andrej Babiš: Konec analytiků: Dost bylo analýz?", radky[0]
assert radky[1]["titulek"].endswith(": pokynu ke zrušení závazných výživových norem ve školních jídelnách"), radky[1]
hav = next(r for r in radky if "Havlíček" in r["titulek"])
assert hav["priznak"] == "pozor" and "nepřítomen" in hav["detail"] and "(N)" not in hav["titulek"], hav
assert any(r["titulek"].startswith("Kateřina Stojanová → Jeroným Tejc") for r in radky)
assert any(r["titulek"].startswith("Martin Šmída → Martin Šebestyán") for r in radky), [r["titulek"] for r in radky]
assert "vzata zpět" in radky[2]["detail"] if "Hlavatý" in radky[2]["titulek"] else True
assert any("zrušena" in r["detail"] for r in radky)
assert stav["interpelace_hotovo"] == ["10/37/20261217"], stav  # 26. 11. je víc než 4 dny zpět
p2, _ = interpelace.ustni(CFG, stav, DO)
assert p2 == [], p2  # hotový den se podruhé nevypisuje

# --- týž den v 11:20 (po losování): náhled, den se neoznačí jako hotový
stav2: dict = {}
LOS_RANO = LOS.replace(' bgcolor="#ececec"', "").replace("<s>", "").replace("<i>", "")
_puvodni = fake_get
interpelace.get = lambda url, **kw: R(LOS_RANO) if "dx=" in url else _puvodni(url)
p3, _ = interpelace.ustni(CFG, stav2, dt.datetime(2026, 12, 17, 11, 20, tzinfo=PRAHA))
assert p3[0]["titulek"].startswith("Vylosováno na 17. 12. 2026"), p3[0]
assert all("zatím neprojednána" in r["detail"] for r in p3[1:]) and not stav2["interpelace_hotovo"]
interpelace.get = fake_get

# --- písemné interpelace: první běh nastaví výchozí stav, pak se hlásí jen nové tisky
stav3: dict = {}
p4, v4 = interpelace.pisemne(CFG, stav3)
assert p4 == [] and "první běh" in v4[0]
hp_text["t"] = HP.replace("</table>", '<tr><td class="a-top"><a href="historie.sqw?o=10&t=300">300</a>/0</td><td>'
                          '<a href="text/tiskt.sqw?O=10&CT=300&CT1=0">Písemná interpelace poslance Jana Nováka na '
                          'ministra financí Alenu Schillerovou ve věci daně</a></td></tr></table>')
p5, _ = interpelace.pisemne(CFG, stav3)
assert len(p5) == 1 and p5[0]["titulek"] == "poslance Jana Nováka → ministra financí Alenu Schillerovou: daně", p5
assert p5[0]["odkaz"] == "https://www.psp.cz/sqw/text/tiskt.sqw?O=10&CT=300&CT1=0", p5

# --- NKÚ: první běh jen čerstvé položky (3 dny), druhý běh nic
stav4: dict = {}
n, _ = nku.nacti(CFG, stav4, dt.datetime(2026, 12, 17, 4, 41, tzinfo=PRAHA))
assert [x["titulek"][:6] for x in n] == ["Cermat"] and n[0]["priznak"] == "pozor", n
assert n[0]["odkaz"].startswith("https://") and len(stav4["nku_videno"]) == 3
assert nku.nacti(CFG, stav4, dt.datetime(2026, 12, 18, 4, 41, tzinfo=PRAHA))[0] == []
stav5 = {"nku_videno": ["x"]}
n2, _ = nku.nacti(CFG, stav5, dt.datetime(2026, 12, 17, 4, 41, tzinfo=PRAHA))
assert [x["detail"].split(" ·")[0] for x in n2] == [
    "výsledek kontroly / tisková zpráva", "zahajované kontroly", "jednání Kolegia NKÚ (schválené kontrolní závěry)"], n2

import run  # noqa: E402
sek = [{"nazev": "Sněmovna – ústní interpelace", "popis": "", "polozky": p, "varovani": [], "chyba": None},
       {"nazev": "NKÚ", "popis": "", "polozky": n2, "varovani": [], "chyba": None}]
open("/tmp/test_interpelace.html", "w").write(run.render(sek, DO - dt.timedelta(days=1), DO))
print("Testy interpelací a NKÚ prošly.")
for x in p:
    print(" ", x["titulek"], "|", x["detail"])
