# Hlídáček státu

Každou noc projde otevřená data státu a ráno pošle přehled toho, co ústřední úřady zveřejnily:

- **Vláda** – tiskové zprávy vlády (RSS), výsledky a program jednání nahoře
- **Sbírka zákonů** – nově vyhlášené předpisy a předpisy, kterým dnes začíná platit nové znění (e-Sbírka, SPARQL)
- **Velké smlouvy** – smlouvy hlídaných úřadů nad 10 mil. Kč (registr smluv, otevřená data)
- **Veřejné zakázky** – formuláře ve Věstníku veřejných zakázek se zadavatelem z hlídaných úřadů
- **Úřední desky** – nové dokumenty na deskách hlídaných úřadů (OFN Úřední desky, nalezené přes NKOD)

**K prověření** – automaticky označené položky (neznamená pochybení, jen důvod podívat se blíž):
  smlouva zveřejněná víc než 30 dní po uzavření, dodatek / změna závazku ze smlouvy, dodavatel založený méně
  než 12 měsíců před smlouvou či zakázkou (ARES), zakázka zadaná bez uveřejnění. Pro tuto rubriku se sledují
  smlouvy už od 1 mil. Kč. Prahy jsou v `config.json` → `proverit`.

Výstup: web na GitHub Pages (`docs/`, adresa jkubita.github.io/hlidacek-statu), souhrn pro moduly `docs/data/posledni-dny.json`, archiv (`docs/archiv/`) a surová data (`data/`).
E-mail přes Brevo je připravený, ale zatím vypnutý.

## Nastavení

- `config.json` – seznam hlídaných úřadů (IČO), práh pro smlouvy, adresy zdrojů.
- E-mail (až bude potřeba): do *Settings → Secrets and variables → Actions* přidat `BREVO_API_KEY`,
  `EMAIL_TO` a `EMAIL_FROM`, předat je ve workflow kroku jako `env` a spouštět `python run.py --s-emailem`.
- Web: *Settings → Pages → Deploy from a branch → main / docs*.

## Spuštění

Automaticky každou noc (workflow `Hlídáček státu`, 4:41 v zimě), ručně přes *Actions → Hlídáček státu → Run workflow*.
Lokálně: `pip install -r requirements.txt && python run.py`. Test bez sítě: `python -m tests.test_offline`.

Každý zdroj si pamatuje poslední úspěšný běh (`state/state.json`), takže po výpadku zdroje dožene zmeškané (nejvýš 4 dny).
Přehled je tip pro novinářskou práci, ne hotový text: vše ověřujte u zdroje.
