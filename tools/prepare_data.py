#!/usr/bin/env python3
"""Regenerate data/species.json and data/sites.json from my eBird exports.

Usage:
  python3 tools/prepare_data.py \
      --ebird MyEBirdData_confident.csv \
      --lifelist ebird_BN_life_list_confident.csv \
      --taxonomy ebird_taxonomy.csv

--ebird     eBird "Download my data" export, already filtered to confident records.
--lifelist  my confident Brunei life list (Row # 1 = newest); sets Brunei lifer numbers.
--taxonomy  eBird/Clements taxonomy CSV with columns scientific_name, common_name,
            species_code, order, family, family_common, taxonomic_order
            (e.g. exported from the R package `auk`: auk::ebird_taxonomy).

Privacy: personal/roadside locations (names with digits, or starting "Jalan"/"Simpang")
are never written as site names or map points; map coordinates are rounded to 2 dp (~1 km).
"""
import argparse, datetime, collections, csv, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[1]
COUNTRY = {"BN": "Brunei", "MY": "Malaysia"}
STATE = {"MY-13": "Sarawak", "MY-12": "Sabah"}
ALIAS = {"Oriental Dollarbird": "Dollarbird", "Bicolored Babbler": "Grey-hooded Babbler",
         "Sunda Pied-Fantail": "Malaysian Pied-Fantail", "Feral Pigeon": "Rock Dove"}


def slugify(s):
    s = s.lower().replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def is_private(name):
    n = name.strip()
    return bool(re.search(r"\d", n)) or n.startswith(("Jalan ", "Simpang"))


def canon(name):
    return name.replace("Changeable Hawk-Eagle (Changeable)", "Changeable Hawk-Eagle")


def count(r):
    try:
        return int(r["Count"])
    except ValueError:
        return 0


def summary(rs):
    rs = sorted(rs, key=lambda r: (r["Date"], r["Time"]))
    first = rs[0]
    return {
        "first_date": first["Date"], "first_loc": first["Location"].strip(),
        "first_locid": first["Location ID"], "first_sub": first["Submission ID"],
        "n_checklists": len({r["Submission ID"] for r in rs}),
        "max_count": max(count(r) for r in rs), "last_date": rs[-1]["Date"],
        "sites": sorted({r["Location"].strip() for r in rs}),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ebird", required=True)
    ap.add_argument("--lifelist", required=True)
    ap.add_argument("--taxonomy", required=True)
    ap.add_argument("--heard-only", help="CSV of species heard but not yet seen; kept off the life list until seen")
    a = ap.parse_args()

    tax_sci, tax_com = {}, {}
    for r in csv.DictReader(open(a.taxonomy, encoding="utf-8")):
        tax_sci[r["scientific_name"]] = r
        tax_com[r["common_name"]] = r

    all_rows = list(csv.DictReader(open(a.ebird, encoding="utf-8")))
    heard = list(csv.DictReader(open(a.heard_only, encoding="utf-8"))) if a.heard_only else []
    heard_names = {h["Common Name"] for h in heard}
    # a lifer needs a sighting: heard-only species stay out of the species list and site tallies
    rows = [r for r in all_rows if r["Common Name"] not in heard_names]
    # records identified only to a group (spuh, slash, hybrid) never count as species, as on eBird
    NONSPECIES = {"spuh", "slash", "hybrid", "intergrade"}
    rows = [r for r in rows if tax_com.get(r["Common Name"], {}).get("category") not in NONSPECIES]
    (ROOT / "data" / "heard_only.json").write_text(json.dumps(
        [{"common": h["Common Name"], "sci": h["Scientific Name"], "date": datetime.datetime.strptime(h["First heard"], "%d %b %Y").date().isoformat(),
          "loc": h["Location"], "note": h.get("Note", "")} for h in heard], indent=1, ensure_ascii=False))
    by_sp = collections.defaultdict(list)
    for r in rows:
        by_sp[canon(r["Common Name"])].append(r)

    life = list(csv.DictReader(open(a.lifelist, encoding="utf-8")))
    n = len(life)
    lifer_by_name = {r["Common Name"]: n + 1 - int(r["Row #"]) for r in life}
    lifer_by_sci = {r["Scientific Name"].split(" (")[0]: n + 1 - int(r["Row #"]) for r in life}

    out = []
    for cn, rs in by_sp.items():
        sci = " ".join(rs[0]["Scientific Name"].split(" (")[0].split()[:2])
        if cn == "Feral Pigeon":
            sci = "Columba livia"
        t = tax_sci.get(sci) or tax_com.get(cn)
        if t is None:
            raise SystemExit(f"Not in taxonomy: {cn} / {sci}")
        bn_rs = [r for r in rs if r["State/Province"].startswith("BN")]
        countries = sorted({COUNTRY.get(r["State/Province"][:2], r["State/Province"][:2]) for r in rs})
        abroad = sorted({f'{COUNTRY.get(r["State/Province"][:2], r["State/Province"][:2])} ({STATE[r["State/Province"]]})'
                         if r["State/Province"] in STATE else COUNTRY.get(r["State/Province"][:2], r["State/Province"][:2])
                         for r in rs if not r["State/Province"].startswith("BN")})
        d = {"common": cn, "sci": sci, "slug": slugify(cn), "code": t["species_code"], "order": t["order"],
             "family": t["family"], "family_common": t["family_common"],
             "taxon_order": float(t["taxonomic_order"]), "countries": countries, "abroad": abroad,
             "bn": bool(bn_rs), "world": summary(rs)}
        if bn_rs:
            d.update(summary(bn_rs))
            d["lifer_no"] = lifer_by_name.get(cn) or lifer_by_name.get(ALIAS.get(cn, "")) or lifer_by_sci.get(sci)
            if d["lifer_no"] is None:
                raise SystemExit(f"Brunei species missing from life list: {cn}")
        else:
            d["lifer_no"] = None
        out.append(d)

    # world lifer numbers: order of first sighting anywhere (ties: Brunei lifer no, then taxonomy)
    for i, d in enumerate(sorted(out, key=lambda d: (d["world"]["first_date"], d["lifer_no"] or 999, d["taxon_order"])), 1):
        d["world_no"] = i
    out.sort(key=lambda d: d["taxon_order"])
    bn_nos = sorted(d["lifer_no"] for d in out if d["bn"])
    assert bn_nos == list(range(1, len(bn_nos) + 1)), "Brunei lifer numbers are not 1..N"
    (ROOT / "data" / "species.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))

    # public sites, grouped by rounded coordinates
    groups = collections.defaultdict(lambda: {"names": collections.Counter(), "species": set(), "subs": set(), "bn": True})
    private = set()
    for r in rows:
        loc = r["Location"].strip()
        if is_private(loc):
            private.add(loc)
            continue
        key = (round(float(r["Latitude"]), 2), round(float(r["Longitude"]), 2))
        g = groups[key]
        g["names"][loc] += 1
        g["subs"].add(r["Submission ID"])
        g["species"].add(slugify(canon(r["Common Name"])))
        g["bn"] = r["State/Province"].startswith("BN")
    sites = [{"name": g["names"].most_common(1)[0][0], "lat": la, "lon": lo, "bn": g["bn"],
              "n": len(g["species"]), "cl": len(g["subs"]), "species": sorted(g["species"])} for (la, lo), g in groups.items()]
    sites.sort(key=lambda s: -s["n"])
    priv_bn = len({l for l in private if any(r["Location"].strip() == l and r["State/Province"].startswith("BN") for r in rows)})
    (ROOT / "data" / "sites.json").write_text(json.dumps(
        {"sites": sites, "private_count": priv_bn, "private_count_world": len(private)}, indent=1, ensure_ascii=False))
    # checklist totals (unique eBird submissions holding at least one confident record)
    def tally(rs):
        subs = {r["Submission ID"]: r["Date"] for r in rs}
        return {"checklists": len(subs), "first": min(subs.values()), "last": max(subs.values())}
    stats = {"bn": tally([r for r in all_rows if r["State/Province"].startswith("BN")]), "world": tally(all_rows)}
    (ROOT / "data" / "stats.json").write_text(json.dumps(stats, indent=1))
    print(f"checklists: {stats['bn']['checklists']} in Brunei, {stats['world']['checklists']} worldwide")
    print(f"{len(out)} species ({sum(d['bn'] for d in out)} in Brunei); {len(sites)} public site groups; "
          f"{len(private)} private locations withheld")


if __name__ == "__main__":
    main()
