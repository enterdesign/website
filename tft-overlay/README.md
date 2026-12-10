# TFT Overlay (skeleton)

An overlay that only **suggests**: picking a comp and every click in the game is done by the player.
Game data comes exclusively from official Overwolf Game Events (GEP): no screen reading and no
interference with the game process.
**Augments are deliberately left out**: Riot forbids showing augment data in third-party apps.

```
Overwolf (background.js) --ws /ingest--> backend (FastAPI) --ws /ui--> frontend (Svelte, Overwolf window)
        GEP events                      state + recommendation engine   <-- {"type":"select_comp","id":..}
```

## Running (dev, no game needed)

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m app                           # 127.0.0.1:8765 (TFT_OFFLINE=1 skips the data download)
.venv/bin/python tools/simulate.py                # fake match, built from the loaded comps
cd ../frontend && npm install && npm run dev      # http://localhost:5173
cd ../backend && .venv/bin/python -m pytest       # backend tests
```

`npm run build` writes the UI to `overwolf/ui/`, which `manifest.json` loads.
Load the app in Overwolf as an unpacked extension (Settings -> Support -> Development options -> Load unpacked extension -> the `overwolf/` folder).

## How the engine behaves
- **The user owns the selection.** The backend never changes `active` by itself. When another comp fits better, the UI offers a "Switch" button.
- **The recommendation is sticky** (hysteresis: lead of >= 7 points for 2 rounds, or >= 14 points at once).
- **Advice** (shop, items, economy) is computed for the selected comp, or for the recommended one when nothing is selected (shown as "provisional").
- **Scoring** = w_board * board + w_items * items + w_prior * meta. Early in a match the meta and loose components dominate; later what is on the board and bench does (`engine/scoring.py`).

## Data
- Champions, costs, icons and item recipes: Community Dragon (`cdragon/tft/en_us.json`), cached in `data/cache/`. The live set is detected automatically. If the host is unreachable, `data/static_snapshot.json` (a real but possibly stale snapshot) is used and the UI shows "OFFLINE DATA".
- Comps: `data/comps.json` (future output of the meta pipeline), otherwise `data/comps.sample.json`: **sample comps built from real units, not real meta**.

## Not verified yet (needs Overwolf / a running game)
- Exact payload shape of `onInfoUpdates2` (the reducer accepts both flat and nested forms), the manifest and the hotkey.
- `rules.SHOP_ODDS` and `DEFAULT_LEVEL_PLAN` are written from memory: check them after each patch.
- The frontend has only been viewed in a regular browser against the simulator, not inside an Overwolf window.
