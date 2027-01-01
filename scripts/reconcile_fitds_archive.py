"""Merge an incremental FITDS archive refresh into an indexed snapshot."""
import gzip
import json
from pathlib import Path
import sys

def load(path):
    return json.loads(gzip.decompress(path.read_bytes()))

snapshot = load(Path(sys.argv[1]))
updates = Path(sys.argv[2])
known_years = {season["year"] for season in snapshot["coverage"]}
for folder in sorted(updates.iterdir()):
    catalog_file = folder / "inventory.json"
    if not catalog_file.is_file():
        continue
    catalog = json.loads(catalog_file.read_text())
    year = catalog["year"]
    if year not in known_years and catalog["archive_complete"] and catalog["ids"]:
        snapshot["coverage"].append({
            "year": year, "archive_gare": 0, "checked": 0,
            "without_verify_link": [], "unresolved_requests": [],
        })
        known_years.add(year)
snapshot["coverage"].sort(key=lambda season: season["year"])
for season in snapshot["coverage"]:
    year = season["year"]
    folder = updates / str(year)
    catalog_file = folder / "inventory.json"
    if not catalog_file.exists():
        continue
    catalog = json.loads(catalog_file.read_text())
    if not catalog["archive_complete"]:
        season["archive_complete"] = False
        continue
    ids = set(catalog["ids"])
    old_missing = set(season["without_verify_link"])
    old_pending = set(season["unresolved_requests"])
    previous = {int(key) for key, match in snapshot["matches"].items() if match[0] == year} | old_missing | old_pending
    checked = previous - old_missing - old_pending
    manifest_file = folder / "manifest.json"
    parsed_file = folder / "index.json.gz"
    missing = old_missing
    if manifest_file.exists() and parsed_file.exists():
        references = folder / "references.json"
        if references.exists():
            catalog = snapshot.setdefault("stage_catalog", {})
            for mid, item in json.loads(references.read_text()).items():
                if int(mid) in ids and mid not in catalog:
                    catalog[mid] = item
        reviewed = {row["id"] for row in json.loads(manifest_file.read_text())}
        new = load(parsed_file)
        result = next(y for y in new["coverage"] if y["year"] == year)
        new_missing = set(result["without_verify_link"])
        new_pending = set(result["unresolved_requests"])
        checked |= reviewed - new_missing - new_pending
        missing = (old_missing - reviewed) | new_missing
        for key, rows in new["people"].items():
            known = snapshot["people"].setdefault(key, [])
            seen = {tuple(row[:4]) for row in known}
            known.extend(row for row in rows if tuple(row[:4]) not in seen)
        for key, match in new["matches"].items():
            if key not in snapshot["matches"] or not snapshot["matches"][key][2]:
                snapshot["matches"][key] = match
    checked &= ids
    missing &= ids
    pending = ids - checked - missing
    season.update(
        archive_gare=len(ids), checked=len(checked), without_verify_link=sorted(missing),
        unresolved_requests=sorted(pending), archive_complete=True, archive_pages=catalog["pages"],
    )
    print(year, len(ids), len(checked), len(missing), len(pending), "pages", catalog["pages"])
Path(sys.argv[3]).write_bytes(gzip.compress(json.dumps(snapshot,ensure_ascii=False,separators=(",",":")).encode(),mtime=0))
