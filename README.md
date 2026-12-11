# SAME LoL 2026/2027

Verejný prehľad tímov, súpisiek, zápasov a poradí turnaja.

[Otvoriť SAME LoL](https://lexendo.github.io/same-lol/)

GitHub Actions sťahuje oficiálny Google Sheet a nasadí statický web po úspešnej kontrole. Sezónny peak vychádza z doloženého snapshotu. Aktuálne ranky sa zobrazia po pripojení zdroja.

```sh
python -m pip install -r src/requirements.txt
python src/refresh.py --output dist/index.html
```

Výsledný súbor funguje aj priamo z disku. Vstupy z Google Sheetu sa spracúvajú v dočasnom priečinku.
