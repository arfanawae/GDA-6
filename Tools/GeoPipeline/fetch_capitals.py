"""
Downloads the 77 provincial capitals (OSM nodes tagged capital=4, plus Bangkok capital=2) and writes
thai_province_capitals.csv, which build_provinces.py uses as each province's ReferencePoint
(teleport / spawn / checkpoint target) instead of the geometric centroid (often in forest or mountains).

Usage:
  python fetch_capitals.py                 # Overpass API (tries several public servers)
  python fetch_capitals.py --input raw.json  # an Overpass JSON you saved yourself

Data (c) OpenStreetMap contributors, ODbL.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from geo_projection import GeoConfig, latlon_to_ue

HERE = Path(__file__).resolve().parent
PROVINCES = HERE.parents[1] / "Content" / "_Downtown" / "Data" / "Provinces" / "DT_Provinces.json"
OUT = HERE / "thai_province_capitals.csv"
SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
QUERY = ('[out:json][timeout:90];area["ISO3166-1"="TH"][admin_level=2]->.th;'
         '(node(area.th)["capital"="4"];node(area.th)["capital"="2"];);out body;')


def download() -> dict:
    data = urllib.parse.urlencode({"data": QUERY}).encode()
    for attempt in range(3):
        for url in SERVERS:
            try:
                req = urllib.request.Request(url, data=data, headers={"User-Agent": "geo-pipeline/1.0"})
                with urllib.request.urlopen(req, timeout=120) as resp:
                    result = json.loads(resp.read().decode("utf-8"))
                if result.get("elements"):
                    print(f"got {len(result['elements'])} nodes from {url}")
                    return result
            except (OSError, ValueError) as exc:  # busy servers answer with HTML or drop the connection
                print(f"  {url}: {exc.__class__.__name__}")
        time.sleep(5 * (attempt + 1))
    sys.exit("[ERROR] no Overpass server answered. Save the query result manually and use --input.\n"
             f"Query:\n{QUERY}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, help="saved Overpass JSON instead of downloading")
    args = parser.parse_args()

    raw = json.loads(args.input.read_text(encoding="utf-8")) if args.input else download()
    cfg = GeoConfig.load()
    rows = json.loads(PROVINCES.read_text(encoding="utf-8"))
    polys = {r["Code"]: unary_union([Polygon([(p["X"], p["Y"]) for p in g["Points"]]).buffer(0) for g in r["Rings"]])
             for r in rows}

    found: dict[str, dict] = {}
    for e in raw.get("elements", []):
        if "lat" not in e or "lon" not in e:
            continue
        pt = Point(*latlon_to_ue(e["lat"], e["lon"], cfg))
        code = next((c for c, p in polys.items() if p.contains(pt)), None)
        if code is None:
            print(f"  skip {e['tags'].get('name')} ({e['lat']}, {e['lon']}): outside every province")
            continue
        tags = e.get("tags", {})
        candidate = {"code": code, "capital_th": tags.get("name", ""), "capital_en": tags.get("name:en", ""),
                     "lat": round(e["lat"], 6), "lon": round(e["lon"], 6), "osm_node": e["id"]}
        # several capital nodes in one province: prefer city > town > others
        rank = {"city": 0, "town": 1}.get(tags.get("place", ""), 2)
        if code not in found or rank < found[code]["_rank"]:
            found[code] = {**candidate, "_rank": rank}

    missing = sorted(set(polys) - set(found))
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["code", "capital_th", "capital_en", "lat", "lon", "osm_node"])
        w.writeheader()
        for code in sorted(found):
            w.writerow({k: v for k, v in found[code].items() if not k.startswith("_")})
    print(f"{len(found)}/77 capitals -> {OUT.name}" + (f"; missing (centroid will be used): {missing}" if missing else ""))


if __name__ == "__main__":
    main()
