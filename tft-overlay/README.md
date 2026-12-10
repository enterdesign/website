# TFT Overlay (szkielet)

Overlay, który tylko podpowiada: wybór kompa i wszystkie kliknięcia w grze robi gracz.
Dane o grze pochodzą wyłącznie z oficjalnych zdarzeń Overwolf GEP (bez screenów, bez ingerencji w grę).
**Augmenty są celowo pominięte**: Riot zabrania ich wyświetlania w aplikacjach zewnętrznych.

```
Overwolf (background.js) --ws /ingest--> backend (FastAPI) --ws /ui--> frontend (Svelte, okno Overwolf)
        zdarzenia GEP                  stan + silnik rekomendacji       <-- {"type":"select_comp","id":..}
```

## Uruchomienie (dev, bez gry)

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
TFT_OFFLINE=1 .venv/bin/python -m app            # 127.0.0.1:8765
.venv/bin/python tools/simulate.py               # sztuczny mecz
cd ../frontend && npm install && npm run dev     # http://localhost:5173
.venv/bin/python -m pytest                       # testy backendu (w backend/)
```

`npm run build` zapisuje UI do `overwolf/ui/`, skąd ładuje go `manifest.json`.
Aplikację Overwolf ładujesz w trybie developerskim (Settings → Support → Development options → Load unpacked extension → katalog `overwolf/`).

## Zasady działania silnika
- **Wybór kompa należy do użytkownika.** Backend nigdy sam nie zmienia `active`. Gdy lepszy jest inny komp, UI pokazuje „Przełącz”.
- **Rekomendacja jest stabilna** (histereza: przewaga ≥ 7 pkt przez 2 rundy albo ≥ 14 pkt od razu).
- **Podpowiedzi** (sklep, itemy, ekonomia) liczone są względem wybranego kompa, a gdy nic nie wybrano, względem rekomendowanego (oznaczone jako „tymczasowo”).
- **Scoring** = waga_board·plansza + waga_items·itemy + waga_prior·meta; na początku meczu liczy się meta i komponenty, później to, co leży na planszy (`engine/scoring.py`).

## Dane
- `data/comps.json` (docelowo z pipeline'u meta) albo `data/comps.demo.json`.
- Dane statyczne z Community Dragon (cache w `data/cache`), a gdy host niedostępny, `data/demo_static.json` (placeholder, UI pokazuje „DANE DEMO”).

## Nieweryfikowane (nie dało się sprawdzić bez Overwolfa / sieci)
- Kształt payloadów `onInfoUpdates2` (reducer przyjmuje formę płaską i zagnieżdżoną), manifest i hotkey.
- Struktura JSON-a Community Dragon w `staticdata.from_cdragon`.
- `rules.SHOP_ODDS` i `DEFAULT_LEVEL_PLAN`: wartości z pamięci, do sprawdzenia po patchu.
