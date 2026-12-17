# Hlídáček státu

Každou noc projde otevřená data státu a ráno pošle přehled toho, co ústřední úřady zveřejnily:

- **Vláda** – tiskové zprávy vlády (RSS), výsledky a program jednání nahoře
- **Sněmovna – ústní interpelace** – na co se poslanci ptali premiéra a ministrů (vylosované pořadí z psp.cz, stav
  projednání, odkaz do stenozáznamu); souhrn dne uvádí, kdo z vlády odpoví jen písemně. Ve čtvrtek dopoledne
  po losování běží navíc náhled, kdo se na co bude ptát.
- **Sněmovna – písemné interpelace** – nové sněmovní tisky s písemnými interpelacemi a odpověďmi zařazenými k projednání
- **NKÚ** – nové výsledky kontrol (tiskové zprávy ke kontrolním závěrům), zahajované kontroly a jednání Kolegia (RSS NKÚ)
- **Sbírka zákonů** – nově vyhlášené předpisy a předpisy, kterým dnes začíná platit nové znění (e-Sbírka, SPARQL)
- **Velké smlouvy** – smlouvy hlídaných úřadů nad 10 mil. Kč (registr smluv, otevřená data)
- **Veřejné zakázky** – formuláře ve Věstníku veřejných zakázek se zadavatelem z hlídaných úřadů
- **Úřední desky** – nové dokumenty na deskách hlídaných úřadů (OFN Úřední desky, nalezené přes NKOD)

**K prověření** – automaticky označené položky (neznamená pochybení, jen důvod podívat se blíž):
  zakázka bez soutěže (jednací řízení bez uveřejnění) nebo s jedinou nabídkou, dodavatel, který zároveň
  dostal dotace (Registr dotací MF, index v `cache/`, obnovuje se jednou za 30 dní), smlouva zveřejněná víc než 30 dní po uzavření, dodatek / změna závazku ze smlouvy, dodavatel založený méně
  než 12 měsíců před smlouvou či zakázkou (ARES), zakázka zadaná bez uveřejnění. Pro tuto rubriku se sledují
  smlouvy už od 1 mil. Kč. Prahy jsou v `config.json` → `proverit`.

Výstup: web na GitHub Pages (`docs/`, adresa jkubita.github.io/hlidacek-statu), souhrn pro moduly `docs/data/posledni-dny.json`, archiv (`docs/archiv/`) a surová data (`data/`).
E-mail přes Brevo je připravený, ale zatím vypnutý.

## Nastavení

- `config.json` – seznam hlídaných úřadů (IČO), práh pro smlouvy, adresy zdrojů; `psp_obdobi` a `psp_steno` je po volbách do Sněmovny potřeba přepnout na nové volební období (např. 11 a `2029ps`).
- E-mail (až bude potřeba): do *Settings → Secrets and variables → Actions* přidat `BREVO_API_KEY`,
  `EMAIL_TO` a `EMAIL_FROM`, předat je ve workflow kroku jako `env` a spouštět `python run.py --s-emailem`.
- Web: *Settings → Pages → Deploy from a branch → main / docs*.

## Spuštění

Automaticky každou noc (workflow `Hlídáček státu`, 4:41 v zimě) a ve čtvrtek v 11:23 (náhled interpelací), ručně přes *Actions → Hlídáček státu → Run workflow*.
Lokálně: `pip install -r requirements.txt && python run.py`. Test bez sítě: `python -m tests.test_offline` a `python -m tests.test_interpelace`.

Každý zdroj si pamatuje poslední úspěšný běh (`state/state.json`), takže po výpadku zdroje dožene zmeškané (nejvýš 4 dny).
Přehled je tip pro novinářskou práci, ne hotový text: vše ověřujte u zdroje.
