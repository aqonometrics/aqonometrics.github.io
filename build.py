#!/usr/bin/env python3
"""Build the static site for aqonometrics.github.io.

Inputs
  data/species.json          one record per confident Brunei species (from eBird export)
  src/species/<slug>.md      full species profiles (front matter + Markdown with footnotes)
  src/pages/*.md             About and Advocacy pages
  assets/                    CSS, JS, photos

Output: HTML files written at the repository root (GitHub Pages serves the root of main).
Run:    python3 build.py
"""
import json, re, html, datetime, pathlib, shutil
import markdown

ROOT = pathlib.Path(__file__).resolve().parent
SITE_NAME = "Afiq Yahya · Birding Notebook"
BASE_URL = "https://aqonometrics.github.io"
START_DATE = "20 July 2026"

# ---------------------------------------------------------------- helpers
import hashlib
def v(rel):
    """Asset URL with a content hash, so browsers fetch new CSS/JS as soon as it changes."""
    h = hashlib.sha1((ROOT / rel.lstrip("/")).read_bytes()).hexdigest()[:8]
    return f"{rel}?v={h}"

def slugify(s):
    s = s.lower().replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")

def esc(s):
    return html.escape(str(s), quote=True)

def fmt_date(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%B %Y')}"

DISTRICTS = [("Temburong", "Temburong"), ("Belait", "Belait"), ("Kuala Balai", "Belait"),
             ("Tutong", "Tutong"), ("Brunei And Muara", "Brunei-Muara")]

def public_site(name):
    """Hide personal/roadside eBird locations (addresses, coordinates, postcodes)."""
    n = name.strip()
    if re.search(r"\d", n) or n.startswith(("Jalan ", "Simpang")):
        for key, dist in DISTRICTS:
            if key in n:
                return f"Private location, {dist}"
        return "Private location"
    return n

def is_private(name):
    return public_site(name).startswith("Private location")

def read_md(path):
    text = path.read_text(encoding="utf-8")
    meta = {}
    if text.startswith("---"):
        _, fm, body = text.split("---", 2)
        for line in fm.strip().splitlines():
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    else:
        body = text
    return meta, body

def render_md(body):
    md = markdown.Markdown(extensions=["footnotes", "sane_lists", "attr_list"],
                           extension_configs={"footnotes": {"BACKLINK_TEXT": "↩"}})
    out = md.convert(body)
    # Drop the empty "Sources" heading; footnotes render as the sources list.
    out = re.sub(r"<h2[^>]*>Sources</h2>\s*", "", out)
    out = out.replace('<div class="footnote">', '<section class="sources"><h2>Sources</h2><div class="footnote">', 1)
    if '<section class="sources">' in out:
        out = re.sub(r"(</div>)\s*$", r"\1</section>", out.strip())
    return out

# ---------------------------------------------------------------- layout
NAV = [("Home", "/"), ("Species", "/species/"), ("Explore", "/explore/"), ("Advocacy", "/advocacy/"), ("About", "/about/")]
INSTAGRAM = "pwoddiibordie"

def page(title, body, active="", desc="", og_image="", body_class="", head_extra=""):
    full_title = f"{title} · {SITE_NAME}" if title else SITE_NAME
    desc = desc or "Afiq Yahya's confirmed bird sightings in Brunei Darussalam, with species profiles and wetland advocacy."
    cur = ' aria-current="page"'
    nav = "".join(f'<a href="{href}"{cur if label == active else ""}>{label}</a>' for label, href in NAV)
    og = f'<meta property="og:image" content="{BASE_URL}{og_image}">' if og_image else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(desc)}">
{og}
<link rel="icon" href="/assets/img/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400..700;1,9..144,400&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{v('/assets/css/site.css')}">
{head_extra}
</head>
<body class="{body_class}">
<a class="skip" href="#main">Skip to content</a>
<header class="masthead">
  <div class="wrap masthead-inner">
    <a class="brand" href="/"><span class="brand-mark" aria-hidden="true"></span><span>Afiq Yahya<small>Birding Notebook</small></span></a>
    <nav class="nav" aria-label="Main">{nav}</nav>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="footer">
  <div class="wrap footer-inner">
    <p><strong>Afiq Yahya</strong> · Birding in Brunei Darussalam · <a href="https://www.instagram.com/{INSTAGRAM}/">Instagram @{INSTAGRAM}</a></p>
    <p>Photographs © Afiq Yahya, all rights reserved. Sighting data from my <a href="https://ebird.org">eBird</a> records; taxonomy follows eBird/Clements.</p>
  </div>
</footer>
</body>
</html>
"""

def photo_path(slug, small=False):
    p = ROOT / "assets" / "photos" / f"{slug}{'-sm' if small else ''}.jpg"
    return f"/assets/photos/{p.name}" if p.exists() else None

ORDER_TINT = {}
TINTS = ["#DCE6DF", "#E8E1D2", "#DDE3EA", "#EADBD6", "#E3E6D3", "#E6DDE8", "#D8E4E4", "#EFE6CF"]

def tint(order):
    if order not in ORDER_TINT:
        ORDER_TINT[order] = TINTS[len(ORDER_TINT) % len(TINTS)]
    return ORDER_TINT[order]

def monogram(name):
    parts = [p for p in re.split(r"[\s-]+", name) if p]
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()

# ---------------------------------------------------------------- data
species = json.loads((ROOT / "data" / "species.json").read_text())
for d in species:
    d["slug"] = slugify(d["common"])
profiles = {}
for p in sorted((ROOT / "src" / "species").glob("*.md")):
    meta, body = read_md(p)
    profiles[p.stem] = (meta, body)

by_lifer = sorted(species, key=lambda d: d["lifer_no"])
n_species = len(species)
n_families = len({d["family"] for d in species})
n_sites = len({s for d in species for s in d["sites"]})
latest = by_lifer[-1]

# ---------------------------------------------------------------- species pages
def record_box(d):
    loc = public_site(d["first_loc"])
    chk = "" if is_private(d["first_loc"]) else \
        f' · <a href="https://ebird.org/checklist/{esc(d["first_sub"])}">eBird checklist</a>'
    sites = sorted({public_site(s) for s in d["sites"]})
    return f"""<aside class="record" aria-label="My record">
  <p class="record-kicker">My record</p>
  <p class="record-no">Lifer <strong>#{d['lifer_no']}</strong></p>
  <dl>
    <dt>First seen</dt><dd>{fmt_date(d['first_date'])}<br><span class="muted">{esc(loc)}{chk}</span></dd>
    <dt>Checklists</dt><dd>{d['n_checklists']}</dd>
    <dt>Highest count</dt><dd>{d['max_count'] or '—'}</dd>
    <dt>Last recorded</dt><dd>{fmt_date(d['last_date'])}</dd>
    <dt>Sites</dt><dd>{'; '.join(esc(s) for s in sites)}</dd>
  </dl>
</aside>"""

def facts_box(d, meta):
    rows = [("Scientific name", f"<i>{esc(d['sci'])}</i>"),
            ("Family", f"{esc(d['family_common'])} (<i>{esc(d['family'])}</i>)"),
            ("Order", f"<i>{esc(d['order'])}</i>")]
    if meta.get("size"): rows.append(("Length", esc(meta["size"])))
    if meta.get("brunei_status"): rows.append(("In Brunei", esc(meta["brunei_status"])))
    if meta.get("iucn"): rows.append(("IUCN Red List", esc(meta["iucn"])))
    dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
    return f'<aside class="facts" aria-label="Quick facts"><p class="record-kicker">Quick facts</p><dl>{dl}</dl></aside>'

def neighbours(d):
    i = by_lifer.index(d)
    prev_d = by_lifer[i - 1] if i > 0 else None
    next_d = by_lifer[i + 1] if i < len(by_lifer) - 1 else None
    a = f'<a href="/species/{prev_d["slug"]}/">← #{prev_d["lifer_no"]} {esc(prev_d["common"])}</a>' if prev_d else "<span></span>"
    b = f'<a href="/species/{next_d["slug"]}/">#{next_d["lifer_no"]} {esc(next_d["common"])} →</a>' if next_d else "<span></span>"
    return f'<nav class="pager" aria-label="Life list order">{a}{b}</nav>'

def species_page(d):
    meta, body = profiles.get(d["slug"], ({}, None))
    img = photo_path(d["slug"])
    ebird = f"https://ebird.org/species/{d['code']}"
    if img:
        hero = f"""<figure class="sp-hero"><img src="{img}" alt="{esc(d['common'])} photographed by Afiq Yahya" width="1600">
<figcaption>{esc(meta.get('photo_caption', ''))} <span class="credit">© Afiq Yahya</span></figcaption></figure>"""
    else:
        hero = f"""<div class="sp-hero sp-hero--empty" style="--tint:{tint(d['order'])}"><span>{monogram(d['common'])}</span>
<p>Photo to come</p></div>"""
    if body:
        content = render_md(body)
        status = ""
    else:
        content = f"""<div class="stub">
<h2>Profile in progress</h2>
<p>I am writing a full profile of the {esc(d['common'])}: its origin, lineage, identification, behaviour and ecological importance, with sources. Until then, my record is on this page, and you can read more on <a href="{ebird}">eBird</a>.</p>
</div>"""
        status = '<span class="pill pill--soft">Profile in progress</span>'
    summary = meta.get("summary", "")
    lede = f'<p class="lede">{esc(summary)}</p>' if summary else ""
    html_body = f"""<article class="species wrap">
  <p class="crumbs"><a href="/species/">All species</a> / {esc(d['family_common'])}</p>
  <header class="sp-head">
    <p class="kicker">Lifer #{d['lifer_no']} · {esc(d['family_common'])} {status}</p>
    <h1>{esc(d['common'])}</h1>
    <p class="sci"><i>{esc(d['sci'])}</i></p>
    {lede}
  </header>
  {hero}
  <div class="sp-grid">
    <div class="sp-body prose">{content}
      <p class="more">More on this species: <a href="{ebird}">eBird</a> · <a href="https://birdsoftheworld.org/bow/species/{esc(d['code'])}/cur/introduction">Birds of the World</a></p>
    </div>
    <div class="sp-side">{record_box(d)}{facts_box(d, meta)}</div>
  </div>
  {neighbours(d)}
</article>"""
    desc = summary or f"{d['common']} ({d['sci']}): Afiq Yahya's record in Brunei Darussalam."
    return page(d["common"], html_body, "Species", desc, img or "")

# ---------------------------------------------------------------- species index
def card(d, eager=False):
    thumb = photo_path(d["slug"], small=True)
    has = d["slug"] in profiles
    if thumb:
        media = f'<img src="{thumb}" alt="" loading="{"eager" if eager else "lazy"}">'
    else:
        media = f'<span class="mono" style="--tint:{tint(d["order"])}">{monogram(d["common"])}</span>'
    badge = '<span class="pill">Full profile</span>' if has else ""
    return f"""<a class="card" href="/species/{d['slug']}/">
  <div class="card-media">{media}</div>
  <div class="card-body">
    <p class="card-no">#{d['lifer_no']} · {fmt_date(d['first_date'])}</p>
    <h3>{esc(d['common'])}</h3>
    <p class="card-sci"><i>{esc(d['sci'])}</i></p>
    <p class="card-fam">{esc(d['family_common'])}</p>
    {badge}
  </div>
</a>"""

def species_index():
    families = sorted({(d["taxon_order"], d["family_common"]) for d in species})
    fam_opts = []
    seen = set()
    for _, f in sorted(families):
        if f not in seen:
            seen.add(f); fam_opts.append(f'<option value="{esc(f)}">{esc(f)}</option>')
    data = [{"slug": d["slug"], "common": d["common"], "sci": d["sci"], "family": d["family_common"],
             "no": d["lifer_no"], "tax": d["taxon_order"], "date": d["first_date"],
             "profile": d["slug"] in profiles} for d in species]
    cards = "\n".join(card(d) for d in sorted(species, key=lambda d: -d["lifer_no"]))
    body = f"""<section class="wrap page-head">
  <p class="kicker">Life list · Brunei Darussalam</p>
  <h1>{n_species} species, confirmed</h1>
  <p class="lede">Every bird here is one I am confident I saw (or, for a few, heard clearly) in Brunei. Each has a page with my record; the ones marked <span class="pill">Full profile</span> also cover origin, lineage, identification, behaviour and ecological importance.</p>
</section>
<section class="wrap">
  <form class="filters" role="search" onsubmit="return false">
    <label class="f-search"><span class="sr">Search species</span><input id="q" type="search" placeholder="Search by name or scientific name" autocomplete="off"></label>
    <label><span class="sr">Family</span><select id="fam"><option value="">All families ({n_families})</option>{''.join(fam_opts)}</select></label>
    <label><span class="sr">Sort</span><select id="sort">
      <option value="new">Newest lifers first</option><option value="old">Oldest lifers first</option>
      <option value="tax">Taxonomic order</option><option value="az">A–Z</option></select></label>
    <label class="f-check"><input id="prof" type="checkbox"> Full profiles only</label>
  </form>
  <p class="count" id="count" aria-live="polite"></p>
  <div class="grid" id="grid">
{cards}
  </div>
</section>
<script>window.SPECIES = {json.dumps(data, ensure_ascii=False)};</script>
<script src="{v('/assets/js/list.js')}" defer></script>"""
    return page("Species", body, "Species", f"All {n_species} bird species Afiq Yahya has confirmed in Brunei Darussalam.")

# ---------------------------------------------------------------- home
def home():
    featured = [d for d in by_lifer if d["slug"] in profiles]
    feat_cards = "\n".join(card(d, eager=True) for d in sorted(featured, key=lambda d: -d["lifer_no"]))
    recent = by_lifer[-6:][::-1]
    recent_li = "".join(
        f'<li><a href="/species/{d["slug"]}/"><span class="r-no">#{d["lifer_no"]}</span><span class="r-name">{esc(d["common"])}</span><span class="r-date">{fmt_date(d["first_date"])}</span></a></li>'
        for d in recent)
    hero_img = photo_path("northern-pintail")
    body = f"""<section class="hero">
  <img class="hero-img" src="{hero_img}" alt="Northern Pintail on a flooded paddy at Wasan, Brunei">
  <div class="hero-shade"></div>
  <div class="wrap hero-text">
    <p class="kicker kicker--light">Birding Notebook · Brunei Darussalam</p>
    <h1>Paddies, peat swamps and the birds that pass through.</h1>
    <p>I am Afiq Yahya. I record every bird I can confirm in Brunei, and write about what each one is, where it comes from and why it matters here.</p>
    <p class="hero-cta"><a class="btn" href="/species/">Explore the {n_species} species</a> <a class="btn btn--ghost" href="/advocacy/">Why it matters</a></p>
  </div>
  <p class="hero-credit">Northern Pintail, Wasan · my 100th Brunei species</p>
</section>
<section class="wrap" aria-label="Life list in numbers"><div class="stats">
  <div><strong>{n_species}</strong><span>species confirmed</span></div>
  <div><strong>{n_families}</strong><span>bird families</span></div>
  <div><strong>{n_sites}</strong><span>places birded</span></div>
  <div><strong>Jul 2026</strong><span>birding properly since</span></div>
</div></section>
<section class="wrap split">
  <div>
    <p class="kicker">Latest lifers</p>
    <h2>New to the list</h2>
    <ol class="recent">{recent_li}</ol>
    <p><a href="/species/">See the full list →</a></p>
  </div>
  <div class="callout">
    <p class="kicker">Field note · December 2026</p>
    <h2>Geese on a Brunei paddy</h2>
    <p>Five Greater White-fronted Geese from the Arctic spent weeks on a harvested paddy at Kulapis-Batong, a probable first for Brunei. They survived because the farm let them be.</p>
    <p><a href="/species/greater-white-fronted-goose/">Read the profile →</a></p>
  </div>
</section>
<section class="wrap">
  <p class="kicker">Species profiles</p>
  <h2>Start here</h2>
  <div class="grid grid--feature">{feat_cards}</div>
</section>"""
    return page("", body, "Home", og_image=hero_img or "", body_class="home")


# ---------------------------------------------------------------- explore
def explore():
    sites = json.loads((ROOT / "data" / "sites.json").read_text())
    names = {d["slug"]: d["common"] for d in species}
    lifers = [{"no": d["lifer_no"], "name": d["common"], "slug": d["slug"], "date": d["first_date"]} for d in by_lifer]
    fam = {}
    for d in species:
        fam.setdefault(d["family_common"], {"family": d["family_common"], "sci": d["family"], "n": 0, "tax": d["taxon_order"]})
        fam[d["family_common"]]["n"] += 1
        fam[d["family_common"]]["tax"] = min(fam[d["family_common"]]["tax"], d["taxon_order"])
    fams = sorted(fam.values(), key=lambda f: (-f["n"], f["tax"]))
    payload = {"lifers": lifers, "sites": sites["sites"], "names": names, "families": fams}
    fam_rows = "".join(f'<tr><td>{esc(f["family"])} (<i>{esc(f["sci"])}</i>)</td><td>{f["n"]}</td></tr>' for f in fams)
    life_rows = "".join(f'<tr><td>{d["no"]}</td><td>{fmt_date(d["date"])}</td><td><a href="/species/{d["slug"]}/">{esc(d["name"])}</a></td></tr>' for d in lifers)
    body = f"""<section class="wrap page-head">
  <p class="kicker">Explore</p>
  <h1>My list, three ways</h1>
  <p class="lede">See how the list grew, where each bird was found, and which families make up the {n_species} species. Hover or tap anything to see the detail, then click through to the species pages.</p>
</section>

<section class="wrap ex-block" id="growth">
  <div class="ex-head"><div><p class="kicker">1 · Over time</p><h2>How the list grew</h2></div>
  <p class="ex-note">Each step is a new species. The flat stretches are weeks without a lifer, and the steep runs are new habitats or the start of migration season.</p></div>
  <div class="chart-card"><p class="chart-title">Brunei species confirmed, cumulative</p><div id="growth-chart" class="chart" role="img" aria-label="Step chart of cumulative species confirmed from May to December 2026"></div></div>
  <details class="table-view"><summary>View as table</summary><table><thead><tr><th>#</th><th>First seen</th><th>Species</th></tr></thead><tbody>{life_rows}</tbody></table></details>
</section>

<section class="wrap ex-block" id="map">
  <div class="ex-head"><div><p class="kicker">2 · By place</p><h2>Where I find them</h2></div>
  <p class="ex-note">Each circle is a place I have birded, sized by how many species I have recorded there. Click a circle to see the species. Positions are rounded to about 1 km, and {sites["private_count"]} private or roadside locations are not shown.</p></div>
  <div class="map-wrap"><div id="site-map" class="map" aria-label="Map of birding sites in Brunei"></div><aside id="site-panel" class="site-panel" aria-live="polite"><p class="muted">Select a site on the map to see the species recorded there.</p></aside></div>
</section>

<section class="wrap ex-block" id="families">
  <div class="ex-head"><div><p class="kicker">3 · By family</p><h2>Who is on the list</h2></div>
  <p class="ex-note">{n_families} bird families so far. Herons and egrets lead, because so much of my birding is on paddies. Click a bar to open the species list filtered to that family.</p></div>
  <div class="chart-card"><p class="chart-title">Species per family (top 15)</p><div id="family-chart" class="chart" role="img" aria-label="Bar chart of species per bird family"></div></div>
  <details class="table-view"><summary>View all {n_families} families as a table</summary><table><thead><tr><th>Family</th><th>Species</th></tr></thead><tbody>{fam_rows}</tbody></table></details>
</section>
<div id="tip" class="tip" role="tooltip" hidden></div>
<script>window.EXPLORE = {json.dumps(payload, ensure_ascii=False)};</script>
<script src="/assets/vendor/leaflet/leaflet.js" defer></script>
<script src="{v('/assets/js/explore.js')}" defer></script>"""
    head = '<link rel="stylesheet" href="/assets/vendor/leaflet/leaflet.css">'
    return page("Explore", body, "Explore", f"Interactive views of Afiq Yahya's {n_species} Brunei bird species: growth over time, map of sites, families.", head_extra=head)

# ---------------------------------------------------------------- simple pages
def md_page(name, active, kicker):
    meta, body = read_md(ROOT / "src" / "pages" / f"{name}.md")
    content = render_md(body)
    html_body = f"""<article class="wrap narrow">
  <header class="page-head"><p class="kicker">{esc(kicker)}</p><h1>{esc(meta.get('title', active))}</h1>
  {f'<p class="lede">{esc(meta["lede"])}</p>' if meta.get('lede') else ''}</header>
  <div class="prose">{content}</div>
</article>"""
    return page(meta.get("title", active), html_body, active, meta.get("lede", ""))

def not_found():
    body = """<section class="wrap narrow page-head"><p class="kicker">404</p><h1>This page flew off.</h1>
<p class="lede">It may have moved. Try the <a href="/species/">species list</a> or go <a href="/">home</a>.</p></section>"""
    return page("Not found", body)

# ---------------------------------------------------------------- write
def write(rel, text):
    out = ROOT / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")

def main():
    sp_dir = ROOT / "species"
    if sp_dir.exists():
        shutil.rmtree(sp_dir)
    write("index.html", home())
    write("species/index.html", species_index())
    for d in species:
        write(f"species/{d['slug']}/index.html", species_page(d))
    write("explore/index.html", explore())
    write("about/index.html", md_page("about", "About", "About me"))
    write("advocacy/index.html", md_page("advocacy", "Advocacy", "Advocacy"))
    write("404.html", not_found())
    urls = ["/", "/species/", "/explore/", "/about/", "/advocacy/"] + [f"/species/{d['slug']}/" for d in species]
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"<url><loc>{BASE_URL}{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    print(f"Built {len(species)} species pages ({len(profiles)} full profiles), {n_families} families, {n_sites} sites.")

if __name__ == "__main__":
    main()
