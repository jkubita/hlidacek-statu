"""Offline test parserů s ukázkovými daty (bez sítě). Spuštění: python -m tests.test_offline"""
import datetime as dt
import io
import json

from hlidka import common, desky, dotace, smlouvy, zakazky, zakony
from hlidka.common import PRAHA

CFG = json.load(open("config.json", encoding="utf-8"))
OD = dt.datetime(2026, 12, 16, 4, 0, tzinfo=PRAHA)
DO = dt.datetime(2026, 12, 17, 4, 0, tzinfo=PRAHA)


class R:
    def __init__(self, text=None, js=None, content=None):
        self.text = text or ""
        self._js = js
        self.content = content if content is not None else self.text.encode()

    def json(self):
        return self._js

    def iter_content(self, n):
        yield self.content


VVZ = [
    {"id": "a1", "data": {"zadavatele": [{"ico": "66003008", "nazev": "MD"}], "dodavatele": [{"nazev": "Firma s.r.o.", "ico": "11111111"}], "druhFormulare": "29",
                          "nazevZakazky": "Oprava mostu", "datumUverejneniVvz": "2026-12-17T01:00:01+01:00",
                          "uzivatelskyNazevFormulare": "29 Oznámení o výsledku zadávacího řízení"}},
    {"id": "a2", "data": {"zadavatele": [{"ico": "00290599", "nazev": "Obec"}], "nazevZakazky": "Obecní",
                          "datumUverejneniVvz": "2026-12-17T01:00:01+01:00", "uzivatelskyNazevFormulare": "x"}},
    {"id": "a3", "data": {"zadavatele": [{"ico": "60162694"}], "nazevZakazky": "Munice",
                          "datumUverejneniVvz": "2026-12-16T20:00:01+01:00",
                          "uzivatelskyNazevFormulare": "Oznámení o dobrovolné průhlednosti ex ante"}},
    {"id": "a5", "data": {"zadavatele": [{"ico": "00006947"}], "dodavatele": [{"ico": "99999999", "nazev": "Nová s.r.o."}],
                          "nazevZakazky": "Dodatek IT", "datumUverejneniVvz": "2026-12-17T02:00:01+01:00",
                          "uzivatelskyNazevFormulare": "38 Oznámení o změně závazku ze smlouvy"}},
    {"id": "a4", "data": {"zadavatele": [{"ico": "60162694"}], "nazevZakazky": "Stará",
                          "datumUverejneniVvz": "2026-12-15T20:00:01+01:00", "uzivatelskyNazevFormulare": "x"}},
]

SML = """<?xml version="1.0"?><dump xmlns="http://portal.gov.cz/rejstriky/ISRS/1.2/">
<zaznam><identifikator><idSmlouvy>111</idSmlouvy><idVerze>1</idVerze></identifikator><odkaz>https://smlouvy.gov.cz/smlouva/111</odkaz>
<casZverejneni>2026-12-16T10:00:00</casZverejneni><smlouva><subjekt><nazev>MF</nazev><ico>00006947</ico></subjekt>
<smluvniStrana><nazev>Velká IT a.s.</nazev><ico>12345678</ico></smluvniStrana><predmet>Provoz systému</predmet>
<datumUzavreni>2026-12-10</datumUzavreni><hodnotaBezDph>150000000</hodnotaBezDph></smlouva></zaznam>
<zaznam><identifikator><idSmlouvy>113</idSmlouvy></identifikator><odkaz>https://smlouvy.gov.cz/smlouva/113</odkaz>
<casZverejneni>2026-12-16T11:00:00</casZverejneni><smlouva><subjekt><ico>66003008</ico></subjekt>
<smluvniStrana><nazev>Nová s.r.o.</nazev><ico>99999999</ico></smluvniStrana><predmet>Poradenství</predmet>
<datumUzavreni>2026-10-01</datumUzavreni><hodnotaVcetneDph>2500000</hodnotaVcetneDph></smlouva></zaznam>
<zaznam><identifikator><idSmlouvy>112</idSmlouvy></identifikator><odkaz>x</odkaz><casZverejneni>2026-12-16T10:00:00</casZverejneni>
<smlouva><subjekt><ico>00006947</ico></subjekt><predmet>Malá</predmet><hodnotaBezDph>5000</hodnotaBezDph></smlouva></zaznam>
</dump>"""

INDEX = "<index><dump><odkaz>https://data.smlouvy.gov.cz/dump_2026_12.xml</odkaz></dump></index>"

RSS = """<rss><channel><item><title>Výsledky jednání vlády 16. prosince 2026</title><link>https://vlada.gov.cz/a</link>
<pubDate>16 Dec 2026 18:00:00 +0100</pubDate></item><item><title>Stará</title><link>b</link>
<pubDate>10 Dec 2026 18:00:00 +0100</pubDate></item></channel></rss>"""

DESKA = {"informace": [
    {"iri": "x1", "url": "https://mf.gov.cz/d1", "název": {"cs": "Vyhláška o něčem"},
     "vyvěšení": {"datum": "2026-12-16"}, "číslo_jednací": "MF-1/2026"},
    {"iri": "x0", "url": "https://mf.gov.cz/d0", "název": {"cs": "Staré"}, "vyvěšení": {"datum": "2026-11-01"}},
]}


EFORMS = [{"data": {"ND-Root": {
    "ND-ProcedureTenderingProcess": {"BT-88-Procedure": "Jednací řízení bez uveřejnění", "BT-105-Procedure": "neg-wo-call"},
    "ND-RootExtension": {"ND-NoticeResult": {
        "ND-LotResult": [{"ND-ReceivedSubmissions": [{"BT-759-LotResult": "1", "BT-760-LotResult": "tenders"}]}],
        "ND-LotTender": [{"BT-720-Tender": {"_value": 12500000, "_currencyID": "CZK"}}]}}}}}]


def fake_get(url, **kw):
    if "children" in url:
        return R(js=EFORMS if kw["params"]["submission"] == "a1" else [])
    if "vvz" in url:
        return R(js=VVZ if kw["params"]["page"] == 1 else [])
    if url.endswith("index.xml"):
        return R(text=INDEX)
    if "dump_" in url:
        return R(content=SML.encode())
    if "rss" in url:
        return R(content=RSS.encode())
    if "deska" in url:
        return R(js=DESKA)
    return R(js={"uplnaCitace": "Zákon č. 270/2026 Sb., o testu", "datumUcinnostiOd": "2027-01-01"})


def fake_sparql(endpoint, q, timeout=120):
    if "ofn.gov.cz" in q:
        return [{"pub": "https://rpp-opendata.egon.gov.cz/odrpp/zdroj/orgán-veřejné-moci/00006947",
                 "dl": "https://mf.gov.cz/deska.jsonld"}]
    if "číslo-předpisu" in q:
        return [{"c": "269", "cit": "269/2026 Sb."}, {"c": "270", "cit": "270/2026 Sb."}]
    return [{"a": "https://opendata.eselpoint.gov.cz/esel-esb/eli/cz/sb/2026/250", "cit": "250/2026 Sb."}]


class FakeSession:
    def get(self, url, **kw):
        ico = url.rstrip("/").rsplit("/", 1)[-1]
        r = R(js={"datumVzniku": "2026-08-01" if ico == "99999999" else "1995-01-01"})
        r.status_code = 200
        return r


common.session = FakeSession()

for m in (common, desky, smlouvy, zakazky, zakony):
    if hasattr(m, "get"):
        m.get = fake_get
    if hasattr(m, "sparql"):
        m.sparql = fake_sparql
zakony.time.sleep = lambda s: None
dotace._index = {"11111111": {"c": 30_000_000, "p": {"66003008": ["Ministerstvo dopravy", 20_000_000, 3],
                                                     "00006947": ["Ministerstvo financí", 10_000_000, 1]}}}

z = zakazky.nacti(CFG, OD)
tit = [x["titulek"] for x in z]
assert set(tit) == {"Munice", "Dodatek IT", "Oprava mostu"}, tit
most = next(x for x in z if x["titulek"] == "Oprava mostu")
assert most["priznak"] == "pozor" and len(most["proverit"]) == 3, most  # JŘBU + jediná nabídka + dotace
assert "stejného úřadu 20,0 mil" in most["proverit"][2] and "cena 12,5 mil" in most["detail"], most
dod = next(x for x in z if x["titulek"] == "Dodatek IT")
assert len(dod["proverit"]) == 2, dod  # změna závazku + nová firma
s = smlouvy.nacti(CFG, OD, DO, {})
assert len(s) == 2 and s[0]["urad"] == "Ministerstvo financí" and "150,0 mil" in s[0]["detail"], s
assert s[1]["jen_proverit"] and len(s[1]["proverit"]) == 2, s[1]  # pozdě zveřejněno + nová firma
import run
sek = [{"nazev": "Velké smlouvy", "polozky": s, "varovani": [], "chyba": None, "popis": ""},
       {"nazev": "Veřejné zakázky", "polozky": z, "varovani": [], "chyba": None, "popis": ""}]
kp = run.sestav_proverit(sek)
assert len(kp["polozky"]) == 4 and len(sek[0]["polozky"]) == 1, (kp, sek[0])
open("/tmp/test_proverit.html", "w").write(run.render([kp] + sek, OD, DO))
v = zakony.vlada(CFG, OD)
assert len(v) == 1 and v[0]["priznak"] == "pozor", v
stav = {"esbirka_posledni_2026": 269}
n, _ = zakony.nove_vyhlasene(CFG, stav)
assert len(n) == 1 and "270/2026" in n[0]["titulek"], n
d, var = desky.nacti(CFG, OD, {})
assert [x["titulek"] for x in d] == ["Vyhláška o něčem"], d
from hlidka import interpelace as ip
_html = ('<a name="q9"></a><b>195. Ústní interpelace</b><br><a href="s1.htm#r2">Místopředseda PSP X</a>'
         '<a href="s1.htm#r3">Poslanec Jan Bureš</a><a href="s1.htm#r5">Předseda vlády ČR A</a>'
         '<a href="s2.htm#r2">Poslanec Jan Bureš</a><a href="s2.htm#r4">Předseda vlády ČR A</a>'
         '<a href="s2.htm#r6">Poslankyně Eva Nová</a><a href="s3.htm#r1">Ministr B</a>'
         '<a href="s3.htm#r3">Poslanec Jan Bureš</a><b>43. Další bod</b><a href="s9.htm#r1">Poslanec Jan Bureš</a>')
_k, _rec = ip.parsuj_recniky(_html)
assert _k == "q9" and len(_rec) == 8, (_k, _rec)
_rows = [{"premier": True, "poradi": "1", "poslanec": "Jan Bureš", "prednesena": True},
         {"premier": False, "poradi": "2", "poslanec": "Jan Bureš", "prednesena": True},
         {"premier": True, "poradi": "2", "poslanec": "Eva Nová", "prednesena": True},
         {"premier": False, "poradi": "1", "poslanec": "Karel Málo", "prednesena": False}]
assert ip.prirad_vystoupeni(_rows, _rec) == {0: "s1.htm#r3", 2: "s2.htm#r6", 1: "s3.htm#r3"}, ip.prirad_vystoupeni(_rows, _rec)
print("Všechny offline testy prošly.")
print(json.dumps(kp["polozky"], ensure_ascii=False, indent=1))
