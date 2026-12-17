# Noční hlídka

Každou noc projde otevřená data státu a ráno pošle přehled toho, co ústřední úřady zveřejnily:

- **Vláda** – tiskové zprávy vlády (RSS), výsledky a program jednání nahoře
- **Sbírka zákonů** – nově vyhlášené předpisy a předpisy, kterým dnes začíná platit nové znění (e-Sbírka, SPARQL)
- **Velké smlouvy** – smlouvy hlídaných úřadů nad 10 mil. Kč (registr smluv, otevřená data)
- **Veřejné zakázky** – formuláře ve Věstníku veřejných zakázek se zadavatelem z hlídaných úřadů
- **Úřední desky** – nové dokumenty na deskách hlídaných úřadů (OFN Úřední desky, nalezené přes NKOD)

Výstup: web na GitHub Pages (`docs/`), archiv (`docs/archiv/`), surová data (`data/`) a e-mail přes Brevo.

## Nastavení

- `config.json` – seznam hlídaných úřadů (IČO), práh pro smlouvy, adresy zdrojů.
- Tajné hodnoty v *Settings → Secrets and variables → Actions*:
  - `BREVO_API_KEY` – API klíč z Brevo
  - `EMAIL_TO` – kam posílat (víc adres oddělte čárkou)
  - `EMAIL_FROM` – ověřený odesílatel v Brevo (např. adresa na novinarna.cz)
- Web: *Settings → Pages → Deploy from a branch → main / docs*.

## Spuštění

Automaticky každou noc (workflow `Noční hlídka`), ručně přes *Actions → Noční hlídka → Run workflow*.
Lokálně: `pip install -r requirements.txt && python run.py --bez-emailu`. Test bez sítě: `python -m tests.test_offline`.

Každý zdroj si pamatuje poslední úspěšný běh (`state/state.json`), takže po výpadku zdroje dožene zmeškané (nejvýš 4 dny).
Přehled je tip pro novinářskou práci, ne hotový text: vše ověřujte u zdroje.
