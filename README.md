# aqonometrics.github.io — Birding Journal

Afiq Yahya's confirmed bird sightings in Brunei Darussalam, with species profiles and wetland advocacy.
Live at **https://aqonometrics.github.io**.

## How it's built
A plain static site, no framework. `build.py` turns the data and Markdown into HTML at the repo root, which GitHub Pages serves directly.

| Path | What it holds |
|---|---|
| `data/species.json` | One record per confirmed species: names, eBird code, family/order, lifer number, first/last dates, sites. Generated from my eBird export. |
| `data/sites.json` | Public birding sites for the Explore map: coordinates rounded to ~1 km, species per site. Private/roadside locations are excluded. |
| `src/species/<slug>.md` | Full species profiles: front matter (status, size, IUCN, photo caption, summary) + Markdown sections with footnote sources. |
| `src/pages/about.md`, `src/pages/advocacy.md` | The About and Advocacy pages. |
| `assets/photos/<slug>.jpg` and `<slug>-sm.jpg` | Featured photo per species, cropped on the bird (1600 px and 640 px). Used on the species page and as the card thumbnail. |
| `assets/gallery/<slug>/NN.jpg` + `NN-t.jpg`, `data/gallery.json` | The rest of my photos of each species, shown in the Gallery strip and lightbox on its page. |
| `assets/css`, `assets/js`, `assets/img` | Styles, the species-list filter (`list.js`), the Explore charts and map (`explore.js`), favicon. |
| `assets/vendor/leaflet` | Leaflet 1.9.4 (BSD-2-Clause), self-hosted for the map. Map tiles © OpenStreetMap contributors (standard tile server, no API key). |

## Brunei / World switch
The header switch sets `<html data-scope="bn|world">` (remembered in the browser; `?scope=world` in a URL also works). Brunei mode uses my Brunei life-list numbers; World mode adds checklists from outside Brunei and numbers species by first sighting anywhere.

## Updating
```bash
pip install markdown
python3 build.py      # rebuilds index.html, species/, explore/, about/, advocacy/, 404.html, sitemap.xml
```
- **New photos:** add them to `1 - website/Species/<Common Name>/` on my Mac, set the featured pick in `picks.json`, run `tools/process_photos.py`, copy the outputs in (see the script's header), rebuild.
- **New profile:** add `src/species/<slug>.md` (copy an existing one), add photos as `assets/photos/<slug>.jpg` + `-sm.jpg`, rebuild.
- **New lifer or new checklists:** regenerate the data from my eBird exports, then rebuild:
  ```bash
  python3 tools/prepare_data.py --ebird MyEBirdData_confident.csv \
      --lifelist ebird_BN_life_list_confident.csv --taxonomy ebird_taxonomy.csv
  python3 build.py
  ```

- **Goose Watch** (`/goose-watch/`): the page reads `data/goose_watch.json`, made from my Greater White-fronted Goose observation log. After adding a visit to the spreadsheet:
  ```bash
  python3 tools/goose_watch.py "GWFG observation log.xlsx"          # add --departed YYYY-MM-DD once they have gone
  python3 build.py
  ```
  Only date, time, count, site name, behaviour and "Afiq / Another birder" are published. Coordinates, notes, other observers' names and unverified reports stay in the spreadsheet.

Personal eBird locations (addresses, coordinates, postcodes, roadside spots) are shown only as "Private location, <district>".

Photographs © Afiq Yahya, all rights reserved. Text sources are cited on each page.
