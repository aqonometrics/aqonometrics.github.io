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
import json, re, html, datetime, pathlib, shutil, collections
import markdown

ROOT = pathlib.Path(__file__).resolve().parent
SITE_NAME = "Afiq Yahya · Birding Journal"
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

SECTION_ORDER = ["Ecological importance", "Origin", "Lineage", "Identification", "Behaviour"]

def reorder_sections(body):
    """Put species-profile sections in SECTION_ORDER (unknown sections keep their place, Sources last)."""
    parts = re.split(r"(?m)^(?=## )", body)
    head, secs = parts[0], parts[1:]
    def title(sec):
        return sec.splitlines()[0][3:].strip()
    known = {title(x): x for x in secs}
    ordered = [known[t] for t in SECTION_ORDER if t in known]
    others = [x for x in secs if title(x) not in SECTION_ORDER and title(x) != "Sources"]
    tail = [x for x in secs if title(x) == "Sources"]
    return head + "".join(x if x.endswith("\n\n") else x.rstrip("\n") + "\n\n" for x in ordered + others + tail)

def tldr_box(meta):
    items = [x.strip() for x in meta.get("tldr", "").split("||") if x.strip()]
    if not items:
        return ""
    labels = ["Origin", "Lineage", "Identification", "Behaviour", "Ecological importance"]
    if len(items) == len(labels):   # show in page order: ecological importance first
        order = [4, 0, 1, 2, 3]
        items, labels = [items[i] for i in order], [labels[i] for i in order]
    lis = "".join(f'<li><span class="tldr-k">{labels[i] if i < len(labels) else ""}</span>'
                  f'<span>{markdown.markdown(x)[3:-4]}</span></li>' for i, x in enumerate(items))
    return f'<aside class="tldr" aria-label="TLDR summary"><p class="record-kicker">TLDR</p><ul>{lis}</ul></aside>'

def renumber_footnotes(html_out):
    """Number footnotes in reading order and sort the source list to match."""
    order = []
    for fid in re.findall(r'class="footnote-ref" href="#fn:([^"]+)"', html_out):
        if fid not in order:
            order.append(fid)
    if not order:
        return html_out
    num = {fid: i + 1 for i, fid in enumerate(order)}
    html_out = re.sub(r'(class="footnote-ref" href="#fn:([^"]+)">)\d+(</a>)',
                      lambda m: f"{m.group(1)}{num.get(m.group(2), '?')}{m.group(3)}", html_out)
    m = re.search(r'(<div class="footnote">\s*<hr\s*/?>\s*<ol>)(.*?)(</ol>\s*</div>)', html_out, re.S)
    if m:
        items = re.findall(r'<li id="fn:([^"]+)">.*?</li>', m.group(2), re.S)
        blocks = {fid: blk for fid, blk in zip(items, re.findall(r'<li id="fn:[^"]+">.*?</li>', m.group(2), re.S))}
        ordered = [blocks[f] for f in order if f in blocks] + [blocks[f] for f in items if f not in num]
        html_out = html_out[:m.start(2)] + "\n".join(ordered) + html_out[m.end(2):]
    # adjacent refs in ascending order ("1,2", not "2,1")
    sup = r'<sup id="fnref[^"]*"><a class="footnote-ref" href="#fn:[^"]+">(\d+)</a></sup>'
    def sort_run(mm):
        parts = re.findall(r'<sup id="fnref[^"]*"><a class="footnote-ref" href="#fn:[^"]+">\d+</a></sup>', mm.group(0))
        return "".join(sorted(parts, key=lambda x: int(re.search(r'>(\d+)</a>', x).group(1))))
    html_out = re.sub(rf'(?:{sup}\s*){{2,}}', sort_run, html_out)
    # one back-link per source, not one per citation
    def one_backref(mm):
        links = re.findall(r'\s*<a class="footnote-backref"[^>]*>.*?</a>', mm.group(0))
        if len(links) <= 1:
            return mm.group(0)
        out = mm.group(0)
        for l in links[1:]:
            out = out.replace(l, "", 1)
        return out
    html_out = re.sub(r'<li id="fn:[^"]+">.*?</li>', one_backref, html_out, flags=re.S)
    return html_out

def render_md(body):
    md = markdown.Markdown(extensions=["footnotes", "sane_lists", "attr_list"],
                           extension_configs={"footnotes": {"BACKLINK_TEXT": "↩", "USE_DEFINITION_ORDER": False}})
    out = md.convert(body)
    out = renumber_footnotes(out)
    out = re.sub(r"</sup>(\s*)<sup", r"</sup>,<sup", out)   # comma between adjacent footnote refs
    # Drop the empty "Sources" heading; footnotes render as the sources list.
    out = re.sub(r"<h2[^>]*>Sources</h2>\s*", "", out)
    out = out.replace('<div class="footnote">', '<section class="sources"><h2>Sources</h2><div class="footnote">', 1)
    if '<section class="sources">' in out:
        out = re.sub(r"(</div>)\s*$", r"\1</section>", out.strip())
    return out

# ---------------------------------------------------------------- layout
NAV = [("Home", "/"), ("Life List", "/species/"), ("Life Map", "/explore/"), ("Goose Watch", "/goose-watch/"), ("Advocacy", "/advocacy/"), ("Resources", "/resources/"), ("About", "/about/")]
INSTAGRAM = "pwoddiibordie"
# Drop-down menus in the header (label -> [(text, link), ...])
NAV_MENUS = {"Resources": [("Ethical Birding", "/resources/#ethical-birding"),
                           ("Recommendations", "/resources/#recommendations"),
                           ("Further reading", "/resources/#further-reading")]}

def page(title, body, active="", desc="", og_image="", body_class="", head_extra=""):
    full_title = f"{title} · {SITE_NAME}" if title else SITE_NAME
    desc = desc or "Afiq Yahya's confirmed bird sightings in Brunei Darussalam, with species profiles and wetland advocacy."
    cur = ' aria-current="page"'
    def nav_item(label, href):
        a = f'<a href="{href}"{cur if label == active else ""}>{label}</a>'
        kids = NAV_MENUS.get(label)
        if not kids:
            return a
        menu = "".join(f'<a href="{h}">{t}</a>' for t, h in kids)
        a = (f'<a href="{href}" class="nav-dd-top" aria-haspopup="true"{cur if label == active else ""}>'
             f'{label}<span class="caret" aria-hidden="true"></span></a>')
        return f'<div class="nav-dd">{a}<div class="nav-menu" aria-label="{label}">{menu}</div></div>'
    nav = "".join(nav_item(label, href) for label, href in NAV)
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
<script>(function(){{var s='bn';try{{s=localStorage.getItem('scope')||'bn'}}catch(e){{}}var u=new URLSearchParams(location.search).get('scope');if(u==='bn'||u==='world')s=u;document.documentElement.dataset.scope=s;}})();</script>
<link rel="stylesheet" href="{v('/assets/css/site.css')}">
<script src="{v('/assets/js/scope.js')}" defer></script>
<script src="{v('/assets/js/protect.js')}" defer></script>
{head_extra}
</head>
<body class="{body_class}">
<a class="skip" href="#main">Skip to content</a>
<header class="masthead">
  <div class="wrap masthead-inner">
    <a class="brand" href="/"><span class="brand-mark" aria-hidden="true"></span><span>Afiq Yahya<small>Birding Journal</small></span></a>
    <div class="mast-right">
      <nav class="nav" aria-label="Main">{nav}</nav>
      <div class="scope-switch" role="group" aria-label="Show sightings from">
        <button type="button" data-set-scope="bn" aria-pressed="true">Brunei</button><button type="button" data-set-scope="world" aria-pressed="false">World</button>
      </div>
    </div>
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
species = json.loads((ROOT / "data" / "species.json").read_text())   # every confident species, anywhere
profiles = {}
for p in sorted((ROOT / "src" / "species").glob("*.md")):
    meta, body = read_md(p)
    profiles[p.stem] = (meta, body)

_iucn = json.loads((ROOT / "data" / "iucn.json").read_text()) if (ROOT / "data" / "iucn.json").exists() else {"species": {}, "_meta": {}}
IUCN, IUCN_META = _iucn["species"], _iucn["_meta"]
IUCN_NAMES = {"CR": "Critically Endangered", "EN": "Endangered", "VU": "Vulnerable", "NT": "Near Threatened",
              "LC": "Least Concern", "DD": "Data Deficient", "NE": "Not Evaluated"}
IUCN_ORDER = ["CR", "EN", "VU", "NT", "LC", "DD", "NE"]

def iucn_cat(d):
    return IUCN.get(d["sci"], {}).get("cat", "NE")

def iucn_chip(cat, extra=""):
    return f'<span class="iucn iucn-{cat}{extra}" title="IUCN Red List: {IUCN_NAMES[cat]}">{cat}</span>'

HEARD = json.loads((ROOT / "data" / "heard_only.json").read_text()) if (ROOT / "data" / "heard_only.json").exists() else []
STATS = json.loads((ROOT / "data" / "stats.json").read_text()) if (ROOT / "data" / "stats.json").exists() else {}
n_cl = STATS.get("bn", {}).get("checklists", 0)
n_cl_w = STATS.get("world", {}).get("checklists", 0)

GALLERY = json.loads((ROOT / "data" / "gallery.json").read_text()) if (ROOT / "data" / "gallery.json").exists() else {}
bn_species = [d for d in species if d["bn"]]
by_lifer = sorted(bn_species, key=lambda d: d["lifer_no"])
by_world = sorted(species, key=lambda d: d["world_no"])
n_species, n_world = len(bn_species), len(species)
n_families = len({d["family"] for d in bn_species})
n_families_w = len({d["family"] for d in species})
n_sites = len({s for d in bn_species for s in d["sites"]})
n_sites_w = len({s for d in species for s in d["world"]["sites"]})
n_countries = len({c for d in species for c in d["countries"]})

def dual(bn_html, world_html):
    """Text that follows the Brunei/World switch."""
    return f'<span class="scope-bn">{bn_html}</span><span class="scope-world">{world_html}</span>'

# ---------------------------------------------------------------- species pages
def checklist_link(loc, sub):
    return "" if is_private(loc) else f' · <a href="https://ebird.org/checklist/{esc(sub)}">eBird checklist</a>'

def record_box(d):
    w = d["world"]
    if d["bn"]:
        loc = public_site(d["first_loc"])
        sites = sorted({public_site(s) for s in d["sites"]})
        abroad = ""
        if d["abroad"]:
            out_sites = sorted({public_site(s) for s in w["sites"]} - set(sites))
            abroad = (f'<dt>Also seen in</dt><dd>{esc(", ".join(d["abroad"]))}'
                      f'<br><span class="muted">{"; ".join(esc(s) for s in out_sites)}</span></dd>')
        head = f'<p class="record-no">Lifer <strong>#{d["lifer_no"]}</strong> <span class="muted">in Brunei · #{d["world_no"]} worldwide</span></p>'
        rows = (f'<dt>First seen in Brunei</dt><dd>{fmt_date(d["first_date"])}<br><span class="muted">{esc(loc)}{checklist_link(d["first_loc"], d["first_sub"])}</span></dd>'
                f'<dt>Checklists</dt><dd>{d["n_checklists"]}</dd><dt>Highest count</dt><dd>{d["max_count"] or "—"}</dd>'
                f'<dt>Last recorded</dt><dd>{fmt_date(d["last_date"])}</dd><dt>Sites in Brunei</dt><dd>{"; ".join(esc(s) for s in sites)}</dd>{abroad}')
    else:
        loc = public_site(w["first_loc"])
        sites = sorted({public_site(s) for s in w["sites"]})
        head = f'<p class="record-no">World lifer <strong>#{d["world_no"]}</strong></p><p class="muted small">Not yet recorded in Brunei.</p>'
        rows = (f'<dt>First seen</dt><dd>{fmt_date(w["first_date"])}, {esc(", ".join(d["abroad"]))}<br><span class="muted">{esc(loc)}{checklist_link(w["first_loc"], w["first_sub"])}</span></dd>'
                f'<dt>Checklists</dt><dd>{w["n_checklists"]}</dd><dt>Highest count</dt><dd>{w["max_count"] or "—"}</dd>'
                f'<dt>Sites</dt><dd>{"; ".join(esc(s) for s in sites)}</dd>')
    return f'<aside class="record" aria-label="My record"><p class="record-kicker">My record</p>{head}<dl>{rows}</dl></aside>'

def press_box(meta):
    if not meta.get("press"):
        return ""
    outlet, headline, url, when = meta["press"].split("|")
    return (f'<aside class="press" aria-label="In the news"><p class="record-kicker">In the news</p>'
            f'<p class="press-outlet">{esc(outlet)} · {esc(when)}</p>'
            f'<p class="press-head"><a href="{esc(url)}" rel="noopener">{esc(headline)} ↗</a></p>'
            f'<p class="muted small">I was interviewed about this sighting for national news.</p></aside>')

def facts_box(d, meta):
    rows = [("Scientific name", f"<i>{esc(d['sci'])}</i>"),
            ("Family", f"{esc(d['family_common'])} (<i>{esc(d['family'])}</i>)"),
            ("Order", f"<i>{esc(d['order'])}</i>")]
    if meta.get("size"): rows.append(("Length", esc(meta["size"])))
    if meta.get("brunei_status"): rows.append(("In Brunei", esc(meta["brunei_status"])))
    rec = IUCN.get(d["sci"])
    if rec:
        cat = rec["cat"]
        label = esc(meta.get("iucn") or IUCN_NAMES[cat])
        link = f' · <a href="https://www.iucnredlist.org/species/{esc(rec["id"])}" rel="noopener">Red List ↗</a>' if rec.get("id") else ""
        note = f'<br><span class="muted small">Assessed by IUCN as part of <i>{esc(rec["as"])}</i></span>' if rec.get("as") else ""
        rows.append(("IUCN Red List", f'{iucn_chip(cat)} {label}{link}{note}'))
    elif meta.get("iucn"): rows.append(("IUCN Red List", esc(meta["iucn"])))
    dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
    return f'<aside class="facts" aria-label="Quick facts"><p class="record-kicker">Quick facts</p><dl>{dl}</dl></aside>'

def neighbours(d):
    seq, key, label = (by_lifer, "lifer_no", "") if d["bn"] else (by_world, "world_no", "world ")
    i = seq.index(d)
    prev_d = seq[i - 1] if i > 0 else None
    next_d = seq[i + 1] if i < len(seq) - 1 else None
    a = f'<a href="/species/{prev_d["slug"]}/">← {label}#{prev_d[key]} {esc(prev_d["common"])}</a>' if prev_d else "<span></span>"
    b = f'<a href="/species/{next_d["slug"]}/">{label}#{next_d[key]} {esc(next_d["common"])} →</a>' if next_d else "<span></span>"
    return f'<nav class="pager" aria-label="Life list order">{a}{b}</nav>'

def gallery_section(d):
    items = GALLERY.get(d["slug"], [])
    if not items:
        return ""
    figs = []
    for i, it in enumerate(items):
        full = f'/assets/gallery/{d["slug"]}/{it["src"]}.jpg'
        thumb = f'/assets/gallery/{d["slug"]}/{it["src"]}-t.jpg'
        when = fmt_date(it["date"]) if it.get("date") else ""
        figs.append(f'<li class="g-item"><a href="{full}" data-index="{i}" data-w="{it["w"]}" data-h="{it["h"]}" data-date="{esc(when)}">'
                    f'<img src="{thumb}" alt="{esc(d["common"])}, photo {i + 1} of {len(items)}" loading="lazy"></a></li>')
    return f"""<section class="gallery" aria-label="Photo gallery">
  <div class="g-head"><h2>Gallery</h2><p class="muted">{len(items)} more photo{"s" if len(items) != 1 else ""} by me · click to enlarge</p>
    <div class="g-nav"><button type="button" class="g-prev" aria-label="Scroll gallery left">←</button><button type="button" class="g-next" aria-label="Scroll gallery right">→</button></div></div>
  <ul class="g-track">{''.join(figs)}</ul>
</section>"""

def species_page(d):
    meta, body = profiles.get(d["slug"], ({}, None))
    img = photo_path(d["slug"])
    ebird = f"https://ebird.org/species/{d['code']}"
    if img:
        hero = f"""<figure class="sp-hero"><img src="{img}" alt="{esc(d['common'])} photographed by Afiq Yahya" width="1600">
<figcaption>{esc(meta.get('photo_caption', ''))} <span class="credit">© Afiq Yahya</span></figcaption></figure>"""
        if d["slug"] in GALLERY:
            hero = hero.replace('<figure class="sp-hero">', '<figure class="sp-hero has-gallery">')
    else:
        hero = f"""<div class="sp-hero sp-hero--empty" style="--tint:{tint(d['order'])}"><span>{monogram(d['common'])}</span>
<p>Photo to come</p></div>"""
    if body:
        content, status = tldr_box(meta) + render_md(reorder_sections(body)), ""
    else:
        content = f"""<div class="stub">
<h2>Profile in progress</h2>
<p>I am writing a full profile of the {esc(d['common'])}: its origin, lineage, identification, behaviour and ecological importance, with sources. Until then, my record is on this page, and you can read more on <a href="{ebird}">eBird</a>.</p>
</div>"""
        status = '<span class="pill pill--soft">Profile in progress</span>'
    summary = meta.get("summary", "")
    lede = f'<p class="lede">{esc(summary)}</p>' if summary else ""
    kicker = f"Lifer #{d['lifer_no']}" if d["bn"] else f"Seen outside Brunei · {esc(', '.join(d['abroad']))}"
    html_body = f"""<article class="species wrap">
  <p class="crumbs"><a href="/species/">Life List</a> / {esc(d['family_common'])}</p>
  <header class="sp-head">
    <p class="kicker">{kicker} · {esc(d['family_common'])} {status}</p>
    <h1>{esc(d['common'])}</h1>
    <p class="sci"><i>{esc(d['sci'])}</i></p>
    {lede}
  </header>
  {hero}
  <div class="sp-grid">
    <div class="sp-body prose">{content}
      <p class="more">More on this species: <a href="{ebird}">eBird</a> · <a href="https://birdsoftheworld.org/bow/species/{esc(d['code'])}/cur/introduction">Birds of the World</a></p>
    </div>
    <div class="sp-side">{press_box(meta)}{record_box(d)}{facts_box(d, meta)}</div>
  </div>
  {gallery_section(d)}
  {neighbours(d)}
</article>"""
    desc = summary or f"{d['common']} ({d['sci']}): Afiq Yahya's record."
    if d["slug"] in GALLERY:
        html_body += f'<script src="{v("/assets/js/gallery.js")}" defer></script>'
    return page(d["common"], html_body, "Life List", desc, img or "")

# ---------------------------------------------------------------- species index
def card(d, eager=False):
    thumb = photo_path(d["slug"], small=True)
    has = d["slug"] in profiles
    media = (f'<img src="{thumb}" alt="" loading="{"eager" if eager else "lazy"}">' if thumb
             else f'<span class="mono" style="--tint:{tint(d["order"])}">{monogram(d["common"])}</span>')
    badge = '<span class="pill">Full profile</span>' if has else ""
    abroad = "" if d["bn"] else f'<span class="pill pill--soft">{esc(", ".join(d["abroad"]))}</span>'
    w = d["world"]
    bn_no = f"#{d['lifer_no']} · {fmt_date(d['first_date'])}" if d["bn"] else ""
    w_no = f"#{d['world_no']} · {fmt_date(w['first_date'])}"
    cls = "card" if d["bn"] else "card world-only"
    return f"""<a class="{cls}" href="/species/{d['slug']}/">
  <div class="card-media">{media}{iucn_chip(iucn_cat(d), " iucn--card")}</div>
  <div class="card-body">
    <p class="card-no">{dual(bn_no, w_no)}</p>
    <h3>{esc(d['common'])}</h3>
    <p class="card-sci"><i>{esc(d['sci'])}</i></p>
    <p class="card-fam">{esc(d['family_common'])}</p>
    {badge}{abroad}
  </div>
</a>"""

def species_index():
    fam_opts, seen = [], set()
    for d in sorted(species, key=lambda d: d["taxon_order"]):
        if d["family_common"] not in seen:
            seen.add(d["family_common"])
            fam_opts.append(f'<option value="{esc(d["family_common"])}">{esc(d["family_common"])}</option>')
    data = [{"slug": d["slug"], "common": d["common"], "sci": d["sci"], "family": d["family_common"],
             "no": d["lifer_no"], "wno": d["world_no"], "tax": d["taxon_order"], "bn": d["bn"],
             "profile": d["slug"] in profiles, "iucn": iucn_cat(d)} for d in species]
    present = [c for c in IUCN_ORDER if any(iucn_cat(d) == c for d in species)]
    iucn_opts = ('<option value="">All IUCN categories</option>'
                 + ('<option value="threatened">Threatened (CR, EN, VU)</option>' if any(c in present for c in ("CR", "EN", "VU")) else "")
                 + "".join(f'<option value="{c}">{IUCN_NAMES[c]} ({c})</option>' for c in present))
    legend = "".join(f'<li>{iucn_chip(c)} {IUCN_NAMES[c]}</li>' for c in present)
    cards = "\n".join(card(d) for d in sorted(species, key=lambda d: -d["world_no"]))
    heard_html = ""
    if HEARD:
        items = "".join(f'<li><strong>{esc(h["common"])}</strong> <em>{esc(h["sci"])}</em> <span class="muted">· heard {fmt_date(h["date"])}, {esc(h["loc"])}</span></li>' for h in HEARD)
        heard_html = (f'  <aside class="heard-only" aria-label="Heard only"><h2>Heard, not yet seen</h2>'
                      f'<p class="muted small">I am confident of the identification by call, but these stay off the count until I see the bird.</p><ul>{items}</ul></aside>')
    body = f"""<section class="wrap page-head">
  <p class="kicker">Life list · {dual("Brunei Darussalam", "World")}</p>
  <h1>{dual(f"{n_species} species, confirmed", f"{n_world} species, confirmed")}</h1>
  <p class="lede">Every bird here is one I am confident I saw {dual("in Brunei", "in Brunei or on trips abroad")}. A bird I have only heard does not count until I see it. Each has a page with my record; the ones marked <span class="pill">Full profile</span> also cover origin, lineage, identification, behaviour and ecological importance.</p>
</section>
<section class="wrap">
  <form class="filters" role="search" onsubmit="return false">
    <label class="f-search"><span class="sr">Search species</span><input id="q" type="search" placeholder="Search by name or scientific name" autocomplete="off"></label>
    <label><span class="sr">Family</span><select id="fam"><option value="">All families</option>{''.join(fam_opts)}</select></label>
    <label><span class="sr">Sort</span><select id="sort">
      <option value="new">Newest lifers first</option><option value="old">Oldest lifers first</option>
      <option value="tax">Taxonomic order</option><option value="az">A–Z</option></select></label>
    <label><span class="sr">IUCN Red List category</span><select id="iucn">{iucn_opts}</select></label>
    <label class="f-check"><input id="prof" type="checkbox"> Full profiles only</label>
  </form>
  <p class="count" id="count" aria-live="polite"></p>
  <div class="iucn-key"><ul>{legend}</ul><p class="muted small">Global <a href="https://www.iucnredlist.org/" rel="noopener">IUCN Red List</a> category for each species (BirdLife International assesses birds for IUCN), checked {fmt_date(IUCN_META.get("retrieved", ""))}. It describes the species' extinction risk worldwide, not its status in Brunei.</p></div>
  <div class="grid" id="grid">
{cards}
  </div>
{heard_html}
</section>
<script>window.SPECIES = {json.dumps(data, ensure_ascii=False)};</script>
<script src="{v('/assets/js/list.js')}" defer></script>"""
    return page("Life List", body, "Life List", f"All {n_species} bird species Afiq Yahya has confirmed in Brunei Darussalam, and {n_world} worldwide.")

# ---------------------------------------------------------------- home
def recent_list(seq, key, date_of):
    return "".join(
        f'<li><a href="/species/{d["slug"]}/"><span class="r-no">#{d[key]}</span><span class="r-name">{esc(d["common"])}</span><span class="r-date">{fmt_date(date_of(d))}</span></a></li>'
        for d in seq[-6:][::-1])

# ---------------------------------------------------------------- lifer of the day
def fnv1a(text):
    h = 0x811C9DC5
    for ch in text.encode("utf-8"):
        h ^= ch
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h

def lotd_payload():
    """Every species on the list, in a fixed shuffled order (by a hash of its slug).
    lotd.js shows entry (day number in Brunei time) mod n, so the pick changes at
    midnight and runs through the whole list before any species repeats."""
    rows = []
    for d in sorted(species, key=lambda d: fnv1a(d["slug"])):
        w = d["world"]
        rows.append({
            "slug": d["slug"], "name": d["common"], "sci": d["sci"], "family": d["family_common"],
            "img": photo_path(d["slug"]) or "", "bn": d["bn"],
            "bn_no": d.get("lifer_no"), "bn_date": d.get("first_date") if d["bn"] else None, "bn_loc": d.get("first_loc") if d["bn"] else None,
            "w_no": d["world_no"], "w_date": w["first_date"], "w_loc": w["first_loc"],
            "n": d.get("n_checklists") if d["bn"] else w.get("n_checklists"),
            "mono": monogram(d["common"]), "tint": tint(d["order"]),
        })
    return rows

def lotd_static(rows, scope):
    pool = [r for r in rows if r["bn"]] if scope == "bn" else rows
    day = (datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date() - datetime.date(1970, 1, 1)).days
    r = pool[day % len(pool)]
    no, date, loc = (r["bn_no"], r["bn_date"], r["bn_loc"]) if scope == "bn" else (r["w_no"], r["w_date"], r["w_loc"])
    media = (f'<img src="{r["img"]}" alt="{esc(r["name"])}" loading="lazy">' if r["img"]
             else f'<span class="mono" style="--tint:{r["tint"]}">{esc(r["mono"])}</span>')
    label = "Brunei lifer" if scope == "bn" else "Lifer"
    n = r["n"]
    return f"""<a class="lotd scope-{'bn' if scope == 'bn' else 'world'}" href="/species/{r['slug']}/" data-lotd="{scope}">
    <div class="lotd-media" data-lotd-media>{media}</div>
    <div class="lotd-body">
      <p class="kicker">Lifer of the day</p>
      <h3 data-lotd-name>{esc(r['name'])}</h3>
      <p class="lotd-sci"><i data-lotd-sci>{esc(r['sci'])}</i> · <span data-lotd-family>{esc(r['family'])}</span></p>
      <p class="lotd-meta" data-lotd-meta>{label} #{no} · first seen {fmt_date(date)} at {esc(loc)}{f" · on {n} checklists" if n else ""}</p>
      <p class="lotd-more">Read about it →</p>
    </div>
  </a>"""

def home():
    featured = [d for d in by_lifer if d["slug"] in profiles]
    feat_cards = "\n".join(card(d, eager=True) for d in sorted(featured, key=lambda d: -d["lifer_no"]))
    recent_bn = recent_list(by_lifer, "lifer_no", lambda d: d["first_date"])
    recent_w = recent_list(by_world, "world_no", lambda d: d["world"]["first_date"])
    hero_img = photo_path("northern-pintail")
    lotd_rows = lotd_payload()
    body = f"""<section class="hero">
  <img class="hero-img" src="{hero_img}" alt="Northern Pintail on a flooded paddy at Wasan, Brunei">
  <div class="hero-shade"></div>
  <div class="wrap hero-text">
    <p class="kicker kicker--light">Birding Journal · Brunei Darussalam</p>
    <h1>Paddies, peat swamps and the birds that pass through.</h1>
    <p>I am Afiq Yahya. I record every bird I can confirm in Brunei, and write about what each one is, where it comes from and why it matters here.</p>
    <p class="hero-cta"><a class="btn" href="/species/">Browse my Life List ({dual(n_species, n_world)} species)</a> <a class="btn btn--ghost" href="/advocacy/">Why it matters</a></p>
  </div>
  <p class="hero-credit">Northern Pintail, Wasan · my 100th Brunei species</p>
</section>
<section class="wrap" aria-label="Life list in numbers"><div class="stats stats--5">
  <div><strong>{dual(n_species, n_world)}</strong><span>species confirmed{dual("", f" · {n_countries} countries")}</span></div>
  <div><strong>{dual(n_families, n_families_w)}</strong><span>bird families</span></div>
  <div><strong>{dual(n_sites, n_sites_w)}</strong><span>places birded</span></div>
  <div><strong>{dual(n_cl, n_cl_w)}</strong><span>eBird checklists</span></div>
  <div><strong>Jul 2026</strong><span>birding properly since</span></div>
</div></section>
<section class="wrap split">
  <div>
    <p class="kicker">Latest lifers · {dual("Brunei", "World")}</p>
    <h2>New to the list</h2>
    <ol class="recent scope-bn">{recent_bn}</ol>
    <ol class="recent scope-world">{recent_w}</ol>
    <p><a href="/species/">See the full list →</a></p>
  </div>
  <div class="home-side">
  <div class="callout">
    <p class="kicker">In the news · December 2026</p>
    <h2>Arctic geese on a Brunei paddy</h2>
    <p>Five Greater White-fronted Geese from the Arctic spent weeks on a harvested paddy at Kulapis-Batong, a probable first for Brunei. The find made national news, and the <em>Borneo Bulletin</em> interviewed me about it.</p>
    <p class="callout-links"><a href="/goose-watch/">Follow Goose Watch →</a><a href="https://borneobulletin.com.bn/arctic-geese-spotted-in-batong/" rel="noopener">Read the Borneo Bulletin story ↗</a><a href="/species/greater-white-fronted-goose/">Read the species profile →</a></p>
  </div>
  {lotd_static(lotd_rows, "bn")}
  {lotd_static(lotd_rows, "world")}
  <script type="application/json" id="lotd-data">{json.dumps(lotd_rows, ensure_ascii=False).replace("</", "<\\/")}</script>
  </div>
</section>
<section class="wrap">
  <p class="kicker">Species profiles</p>
  <h2>Start here</h2>
  <div class="grid grid--feature">{feat_cards}</div>
</section>"""
    return page("", body, "Home", og_image=hero_img or "", body_class="home",
                head_extra=f'<script src="{v("/assets/js/lotd.js")}" defer></script>')

# ---------------------------------------------------------------- explore
def explore():
    sites = json.loads((ROOT / "data" / "sites.json").read_text())
    sp = [{"slug": d["slug"], "name": d["common"], "family": d["family_common"], "fsci": d["family"],
           "tax": d["taxon_order"], "bn": d["bn"], "no": d["lifer_no"], "date": d["first_date"] if d["bn"] else None,
           "wno": d["world_no"], "wdate": d["world"]["first_date"],
           "img": photo_path(d["slug"], small=True) or "", "mono": monogram(d["common"]), "tint": tint(d["order"])} for d in species]
    payload = {"species": sp, "sites": sites["sites"]}



    body = f"""<section class="wrap page-head">
  <p class="kicker">Life Map · {dual("Brunei", "World")}</p>
  <h1>My list, three ways</h1>
  <p class="lede">See how the list grew, where each bird was found, and which families make up the {dual(f"{n_species} Brunei species", f"{n_world} species I have seen anywhere")}. Hover or tap anything to see the detail, then click through to the species pages. Use the Brunei / World switch at the top of the page to change what is shown.</p>
</section>
<section class="wrap" aria-label="Life Map in numbers"><div class="stats stats--flat">
  <div><strong>{dual(n_species, n_world)}</strong><span>species confirmed</span></div>
  <div><strong>{dual(n_cl, n_cl_w)}</strong><span>eBird checklists</span></div>
  <div><strong>{dual(n_sites, n_sites_w)}</strong><span>places birded</span></div>
  <div><strong>{dual(n_families, n_families_w)}</strong><span>bird families</span></div>
</div><p class="muted small stats-note">Checklists counted from {fmt_date(STATS.get("world", {}).get("first", ""))} to {fmt_date(STATS.get("world", {}).get("last", ""))}, including those at private or roadside locations that the map does not show.</p></section>

<section class="wrap ex-block" id="growth">
  <div class="ex-head"><div><p class="kicker">1 · Over time</p><h2>How the list grew</h2></div>
  <p class="ex-note">Each step is a new species. The flat stretches are weeks without a lifer, and the steep runs are new habitats or the start of migration season.</p></div>
  <div class="chart-card"><p class="chart-title">{dual("Brunei species confirmed, cumulative", "Species confirmed worldwide, cumulative")}</p><div id="growth-chart" class="chart" role="img" aria-label="Step chart of cumulative species confirmed from May to December 2026"></div></div>
</section>

<section class="wrap ex-block" id="map">
  <div class="ex-head"><div><p class="kicker">2 · By place</p><h2>Where I find them</h2></div>
  <p class="ex-note">Each circle is a place I have birded, sized by how many species I have recorded there. Scroll over the map to zoom and drag to move: the panel lists every species recorded in the area on screen. Click a circle to see one site. Positions are rounded to about 1 km, and {dual(sites["private_count"], sites["private_count_world"])} private or roadside locations are not shown.</p></div>
  <div class="map-wrap"><div id="site-map" class="map" aria-label="Map of birding sites"></div><aside id="site-panel" class="site-panel" aria-live="polite"><p class="muted">The species recorded in the area shown on the map appear here.</p></aside></div>
</section>

<section class="wrap ex-block" id="families">
  <div class="ex-head"><div><p class="kicker">3 · By family</p><h2>Who is on the list</h2></div>
  <p class="ex-note">{dual(n_families, n_families_w)} bird families so far. Herons and egrets lead, because so much of my birding is on paddies. Click a bar to open the species list filtered to that family.</p></div>
  <div class="chart-card"><p class="chart-title">Species per family (top 15)</p><div id="family-chart" class="chart" role="img" aria-label="Bar chart of species per bird family"></div></div>
</section>
<div id="tip" class="tip" role="tooltip" hidden></div>
<script>window.EXPLORE = {json.dumps(payload, ensure_ascii=False)};</script>
<script src="/assets/vendor/leaflet/leaflet.js" defer></script>
<script src="/assets/vendor/maplibre/maplibre-gl.js" defer></script>
<script src="/assets/vendor/maplibre/leaflet-maplibre-gl.js" defer></script>
<script src="{v('/assets/js/explore.js')}" defer></script>"""
    head = '<link rel="stylesheet" href="/assets/vendor/leaflet/leaflet.css"><link rel="stylesheet" href="/assets/vendor/maplibre/maplibre-gl.css">'
    return page("Life Map", body, "Life Map", f"Interactive views of Afiq Yahya's bird list: growth over time, map of sites, families.", head_extra=head)

# ---------------------------------------------------------------- goose watch
def short_date(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%b')}"

def goose_watch():
    gw = json.loads((ROOT / "data" / "goose_watch.json").read_text())
    visits = gw["visits"]
    seen = [x for x in visits if (x["count"] or 0) > 0]
    first, last = seen[0], seen[-1]
    misses = [x for x in visits if x["count"] == 0 and (x["date"], x["time"] or "") > (last["date"], last["time"] or "")]
    if gw.get("departed"):
        status, note, cls = "Departed", f"Judged to have left by {fmt_date(gw['departed'])}.", "gw-status--gone"
    elif len(misses) >= 2:
        status, note, cls = "Not seen lately", "Missed on the last checks. They may be keeping out of sight of farm work, have moved to quieter fields nearby, or have left.", "gw-status--maybe"
    elif misses:
        status, note, cls = "Missed last check", f"Not found on {short_date(misses[-1]['date'])}; all five were last seen on {short_date(last['date'])}. A single miss is common, as they often feed on other fields.", "gw-status--maybe"
    else:
        status, note, cls = "Present", "All five still here at the last check.", "gw-status--here"
    span = (datetime.date.fromisoformat(last["date"]) - datetime.date.fromisoformat(first["date"])).days + 1
    last_n = last["count"]

    # day strip: every date from the first sighting to the latest record
    by_day = collections.defaultdict(list)
    for x in visits:
        by_day[x["date"]].append(x)
    # The strip runs to the date the log was last brought up to date, so a day with no visit shows as "no check".
    d0 = datetime.date.fromisoformat(first["date"])
    d1 = max(datetime.date.fromisoformat(visits[-1]["date"]), datetime.date.fromisoformat(gw["updated"]))
    cells = []
    for i in range((d1 - d0).days + 1):
        d = d0 + datetime.timedelta(days=i)
        xs = by_day.get(d.isoformat(), [])
        best = max((x["count"] or 0 for x in xs), default=None)
        if best is None:
            k, lab = "none", "no check"
        elif best >= 5:
            k, lab = "all", "all 5 seen"
        elif best > 0:
            k, lab = "some", f"{best} of 5 seen"
        else:
            k, lab = "miss", "searched, not seen"
        cells.append(f'<li class="gw-day gw-day--{k}" title="{d.day} {d.strftime("%b")}: {lab}"><span class="gw-day-n">{d.day}</span><span class="sr">{d.strftime("%B")}: {lab}</span></li>')
    strip = "".join(cells)

    def dots(n):
        if n is None:
            return "—"
        return ('<span class="gw-dots" aria-label="' + f"{n} of 5" + '">' + "".join(
            f'<i class="{"on" if i < n else ""}"></i>' for i in range(5)) + f'</span> <span class="gw-n">{n}</span>')
    rows = "".join(
        f'<tr><td>{short_date(x["date"])}</td><td>{esc(x["time"] or "")}</td><td>{dots(x["count"])}</td>'
        f'<td>{esc(x["site"])}</td><td>{esc(x["behaviour"]) or ("Searched, not found" if x["count"] == 0 else "")}</td>'
        f'<td>{esc(x["by"])}</td></tr>'
        for x in reversed(visits))
    n_checks, n_seen = len(visits), len(seen)

    slides = [
        ("gw-01", "4 Dec 2026", "An adult: the white patch at the base of the bill and the orange-pink bill give the species its name.",
         "Greater White-fronted Goose standing in green paddy, showing its white forehead patch and orange-pink bill"),
        ("gw-02", "4 Dec 2026", "Feeding together on young rice.",
         "Several Greater White-fronted Geese feeding in a grassy paddy field at the edge of tall grass"),
        ("gw-03", "1 Dec 2026", "All five in flight on the day they were found.",
         "Five geese flying across a pale blue sky"),
        ("gw-04", "4 Dec 2026", "A wing stretch between bouts of grazing.",
         "A goose raising both wings in a paddy field while two others stand beside it"),
        ("gw-05", "3 Dec 2026", "Grazing among rice shoots.",
         "Geese walking through bright green rice shoots"),
        ("gw-06", "4 Dec 2026", "Two of the group at the field edge.",
         "Two Greater White-fronted Geese at the grassy edge of a paddy field"),
        ("gw-07", "4 Dec 2026", "Another wing flap in the evening light.",
         "A goose flapping its wings among others in a sunlit paddy field"),
        ("gw-08", "1 Dec 2026", "The first sighting: feeding in a harvested, partly flooded field.",
         "Geese feeding on a muddy, recently harvested paddy field"),
    ]
    slide_html = "".join(
        f'<figure class="gw-slide{" is-on" if i == 0 else ""}" data-i="{i}"{"" if i == 0 else " aria-hidden=\"true\""}>'
        f'<img src="/assets/photos/goose-watch/{f}.jpg" width="1200" height="800" alt="{esc(alt)}"{"" if i == 0 else " loading=\"lazy\""}>'
        f'<figcaption>{esc(cap)} <span>{d} · © Afiq Yahya</span></figcaption></figure>'
        for i, (f, d, cap, alt) in enumerate(slides))
    dots = "".join(f'<button type="button" class="gw-dot{" is-on" if i == 0 else ""}" aria-label="Photo {i + 1} of {len(slides)}"></button>'
                   for i in range(len(slides)))

    body = f"""<section class="wrap page-head page-head--slides">
  <div>
  <p class="kicker">Goose Watch · Kulapis-Batong, Brunei-Muara</p>
  <h1>Goose Watch</h1>
  <p class="lede">Five Greater White-fronted Geese from the Arctic have been spending the northern winter on paddy fields in Brunei since about November 2026, the first known record for Brunei. This page follows their stay, from the day they were found to the day they leave.</p>
  </div>
  <div class="gw-show" role="region" aria-roledescription="carousel" aria-label="Photos of the geese">
    <div class="gw-frame">{slide_html}
      <button type="button" class="gw-nav gw-prev" aria-label="Previous photo">&#8249;</button>
      <button type="button" class="gw-nav gw-next" aria-label="Next photo">&#8250;</button>
    </div>
    <div class="gw-dots">{dots}</div>
  </div>
</section>
<script src="/assets/js/gw-slides.js" defer></script>
<section class="wrap" aria-label="Current status"><div class="stats gw-stats">
  <div class="gw-status {cls}"><strong>{status}</strong><span>{note}</span></div>
  <div><strong>{short_date(last["date"])}</strong><span>last confirmed{f", {last['time']}" if last["time"] else ""} · {last_n} of 5</span></div>
  <div><strong>{span}</strong><span>days on record, since {short_date(first["date"])}</span></div>
  <div><strong>{n_seen}<small> / {n_checks}</small></strong><span>checks with geese present</span></div>
</div>
<p class="muted small gw-updated">Updated {fmt_date(gw["updated"])}. Exact locations are not published.</p></section>

<section class="wrap ex-block">
  <div class="ex-head"><div><p class="kicker">Day by day</p><h2>Every day since they were found</h2></div>
  <p class="ex-note">One square per day. On some days the geese were present but roosting out of sight, so a missed check does not always mean they had gone.</p></div>
  <ol class="gw-strip">{strip}</ol>
  <ul class="gw-key"><li><i class="gw-day--all"></i>All 5 seen</li><li><i class="gw-day--some"></i>Some seen</li><li><i class="gw-day--miss"></i>Searched, not seen</li><li><i class="gw-day--none"></i>No check</li></ul>
</section>

<section class="wrap ex-block">
  <div class="ex-head"><div><p class="kicker">The log</p><h2>Every check, newest first</h2></div>
  <p class="ex-note">Counts out of five. Checks by other birders are included where I know the result; unverified reports are left out.</p></div>
  <div class="gw-table-wrap"><table class="gw-table">
    <thead><tr><th>Date</th><th>Time</th><th>Count</th><th>Site</th><th>What they were doing</th><th>Recorded by</th></tr></thead>
    <tbody>{rows}</tbody>
  </table></div>
</section>

<section class="wrap ex-block" id="visitors">
  <div class="ex-head"><div><p class="kicker">Visitors, not invaders</p><h2>Why these geese are not an invasive species</h2></div>
  <p class="ex-note">“Non-native” and “invasive” are often confused. They mean different things.</p></div>
  <div class="gw-compare">
    <div class="callout">
      <h3>An invasive species</h3>
      <ul>
        <li><strong>Is brought in by people</strong>, on purpose or by accident: as pets, with crops or on ships.</li>
        <li><strong>Settles and breeds</strong> in its new home.</li>
        <li><strong>Spreads and causes harm</strong> to native wildlife, farming or people.</li>
      </ul>
    </div>
    <div class="callout">
      <h3>These five geese</h3>
      <ul>
        <li><strong>Arrived on their own</strong>, on a natural if unusual migration. Birds like this are called vagrants: wild birds far outside their normal range.</li>
        <li><strong>Cannot breed here.</strong> The species nests only on Arctic tundra, so they cannot settle and multiply in Brunei.</li>
        <li><strong>Are only staying a while.</strong> They will fly north again, and a family grazing harvested paddy for a few months does no meaningful harm.</li>
      </ul>
    </div>
  </div>
  <p class="gw-visitors-note">The species is native to the Arctic and East Asia. In Brunei these birds are <strong>rare migratory visitors</strong>, a natural event worth protecting, not pests to be removed.</p>
</section>

<section class="wrap split gw-split">
  <div class="prose">
    <p class="kicker">If you go to see them</p>
    <h2>Watch from a distance</h2>
    <ul>
      <li><strong>Stay at least 100 m away.</strong> At about 80 m the geese stop feeding and go on alert. Watch from your car or from the edge of the field.</li>
      <li><strong>Never flush them.</strong> Every flight burns the reserves they need for the journey home.</li>
      <li><strong>Mornings are for resting.</strong> They roost early in the day, so keep visits short and quiet.</li>
      <li><strong>Don't feed, chase or catch them</strong>, and keep dogs away.</li>
      <li><strong>This is a working farm.</strong> Keep to the bunds and respect the people who farm there.</li>
    </ul>
    <p>If you see them, or if you notice they have gone, please <a href="https://www.instagram.com/{INSTAGRAM}/">message me on Instagram</a> or add your sighting to <a href="https://ebird.org">eBird</a>.</p>
  </div>
  <div class="callout">
    <p class="kicker">The story</p>
    <h2>Arctic geese on a Brunei paddy</h2>
    <p>I found the five on 1 December 2026, feeding on a harvested paddy at Kulapis-Batong. Experienced local birders helped confirm the identification, and the record made national news. One of the five is a young bird travelling with its family, which is typical of this species.</p>
    <p class="callout-links"><a href="/species/greater-white-fronted-goose/">Read the species profile →</a><a href="https://borneobulletin.com.bn/arctic-geese-spotted-in-batong/" rel="noopener">Borneo Bulletin story ↗</a></p>
  </div>
</section>"""
    img = photo_path("greater-white-fronted-goose")
    return page("Goose Watch", body, "Goose Watch",
                "Tracking five Greater White-fronted Geese from the Arctic during their stay in Brunei: status, day-by-day log and how to watch them responsibly.",
                img or "")

# ---------------------------------------------------------------- simple pages
def recommendations_html():
    f = ROOT / "data" / "recommendations.json"
    if not f.exists():
        return ""
    rec = json.loads(f.read_text())
    out = [f'<p>{esc(rec.get("intro", ""))}</p>']
    for g in rec["groups"]:
        cards = []
        for it in g["items"]:
            url = f'https://www.youtube.com/watch?v={it["id"]}'
            note = f'<p class="rec-note">{esc(it["note"])}</p>' if it.get("note") else ""
            cards.append(f'<a class="rec-card" href="{url}" target="_blank" rel="noopener">'
                         f'<span class="rec-thumb"><img src="https://i.ytimg.com/vi/{it["id"]}/hqdefault.jpg" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">'
                         f'<span class="rec-play" aria-hidden="true"></span></span>'
                         f'<span class="rec-body"><span class="rec-title">{esc(it["title"])}</span>'
                         f'<span class="rec-by">{esc(it["by"])} · YouTube ↗</span>{note}</span></a>')
        out.append(f'<h3>{esc(g["title"])}</h3><div class="rec-grid">{"".join(cards)}</div>')
    return "".join(out)

def md_page(name, active, kicker):
    meta, body = read_md(ROOT / "src" / "pages" / f"{name}.md")
    content = render_md(body).replace("<!-- RECOMMENDATIONS -->", recommendations_html())
    head = (f'<p class="kicker">{esc(kicker)}</p><h1>{esc(meta.get("title", active))}</h1>'
            + (f'<p class="lede">{esc(meta["lede"])}</p>' if meta.get("lede") else ""))
    if meta.get("portrait"):
        head = (f'<div class="page-head-text">{head}</div>'
                f'<figure class="portrait"><img src="{esc(meta["portrait"])}" alt="{esc(meta.get("portrait_alt", ""))}" width="900" height="900"></figure>')
    html_body = f"""<article class="wrap narrow">
  <header class="page-head{' page-head--portrait' if meta.get('portrait') else ''}">{head}</header>
  <div class="prose">{content}</div>
</article>"""
    return page(meta.get("title", active), html_body, active, meta.get("lede", ""))

def not_found():
    body = """<section class="wrap narrow page-head"><p class="kicker">404</p><h1>This page flew off.</h1>
<p class="lede">It may have moved. Try my <a href="/species/">Life List</a> or go <a href="/">home</a>.</p></section>"""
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
    write("goose-watch/index.html", goose_watch())
    write("about/index.html", md_page("about", "About", "About me"))
    write("advocacy/index.html", md_page("advocacy", "Advocacy", "Advocacy"))
    write("resources/index.html", md_page("resources", "Resources", "Resources"))
    write("404.html", not_found())
    urls = ["/", "/species/", "/explore/", "/resources/", "/goose-watch/", "/about/", "/advocacy/"] + [f"/species/{d['slug']}/" for d in species]
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"<url><loc>{BASE_URL}{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    print(f"Built {len(species)} species pages ({n_species} Brunei + {n_world - n_species} abroad; {len(profiles)} full profiles), {n_families}/{n_families_w} families, {n_sites}/{n_sites_w} sites.")

if __name__ == "__main__":
    main()
