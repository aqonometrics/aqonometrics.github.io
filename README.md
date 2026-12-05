# aqonometrics.github.io — Birding Notebook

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
| `assets/photos/<slug>.jpg` and `<slug>-sm.jpg` | My photos (1600 px and 640 px). A species gets a photo when both files exist. |
| `assets/css`, `assets/js`, `assets/img` | Styles, the species-list filter (`list.js`), the Explore charts and map (`explore.js`), favicon. |
| `assets/vendor/leaflet` | Leaflet 1.9.4 (BSD-2-Clause), self-hosted for the map. Map tiles © OpenStreetMap contributors (standard tile server, no API key). |

## Updating
```bash
pip install markdown
python3 build.py      # rebuilds index.html, species/, explore/, about/, advocacy/, 404.html, sitemap.xml
```
- **New profile:** add `src/species/<slug>.md` (copy an existing one), add photos as `assets/photos/<slug>.jpg` + `-sm.jpg`, rebuild.
- **New lifer:** update `data/species.json`, rebuild.

Personal eBird locations (addresses, coordinates, postcodes, roadside spots) are shown only as "Private location, <district>".

Photographs © Afiq Yahya, all rights reserved. Text sources are cited on each page.
