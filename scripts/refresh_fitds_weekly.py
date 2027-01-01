"""Build and validate a FITDS candidate from the last successful snapshot."""

import argparse
from datetime import datetime
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

from discover_fitds_history import run as discover

SCRIPTS = Path(__file__).resolve().parent
ROME = ZoneInfo("Europe/Rome")


def read_index(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return json.load(stream)


def seasons_to_refresh(index, year):
    pending_seasons = [
        season["year"] for season in index["coverage"]
        if season["archive_gare"] > 0
    ]
    latest = max(pending_seasons, default=year - 1)
    if latest > year:
        raise ValueError("The published snapshot includes a future season")
    return range(latest, year + 1)


def match_ids(index, year):
    return {int(key) for key, row in index["matches"].items() if row[0] == year}


def classifications(index, year):
    season = next((row for row in index["coverage"] if row["year"] == year), None)
    if season is None:
        return set(), set()
    return set(season["without_verify_link"]), set(season["unresolved_requests"])


def check_update(base, candidate):
    for name, previous_rows in base["people"].items():
        after = candidate["people"].get(name, [])
        if any(row not in after for row in previous_rows):
            raise ValueError("The candidate dropped or changed historic results")
    if not base["matches"].keys() <= candidate["matches"].keys():
        raise ValueError("The candidate dropped historic matches")
    for season in candidate["coverage"]:
        totals = season["checked"] + len(season["without_verify_link"]) + len(season["unresolved_requests"])
        if totals != season["archive_gare"]:
            raise ValueError(f"Inconsistent coverage for {season['year']}")


def check_portal_stop(folder):
    stopped = folder / "stopped.json"
    if stopped.exists():
        raise RuntimeError(f"FITDS access stopped the refresh: {stopped.read_text()}")


def run_command(script, *arguments):
    subprocess.run(
        [sys.executable, str(SCRIPTS / script), *map(str, arguments)],
        check=True, timeout=600,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if args.base.resolve() == output or output.exists():
        parser.error("--output must be a new path separate from --base")
    previous = read_index(args.base)
    year = datetime.now(ROME).year
    with tempfile.TemporaryDirectory() as working:
        workspace = Path(working)
        official = workspace / "official.json"
        official.write_text('{"confirmed_verify":[]}')
        for season in seasons_to_refresh(previous, year):
            folder = workspace / str(season)
            folder.mkdir()
            missing, unresolved = classifications(previous, season)
            known = match_ids(previous, season)
            discover(folder, season, skip=known - missing - unresolved)
            check_portal_stop(folder)
            inventory = json.loads((folder / "inventory.json").read_text())
            if not inventory["archive_complete"] or not (known | missing | unresolved) <= set(inventory["ids"]):
                raise ValueError(f"FITDS archive for {season} is incomplete or lost previously known IDs")
            if not (folder / "manifest.json").exists():
                continue
            run_command("fetch_fitds_beta_pdfs.py", folder, "--stage")
            check_portal_stop(folder)
            if (folder / "stage").exists():
                run_command("fitds_stage_references.py", folder / "stage", folder / "references.json")
            run_command("build_fitds_beta.py", "--manifest", folder / "manifest.json",
                        "--pdfs", folder / "pdfs", "--official", official,
                        "--output", folder / "index.json.gz")
        merged = workspace / "merged.gz"
        run_command("reconcile_fitds_archive.py", args.base, workspace, merged)
        candidate = read_index(merged)
        check_update(previous, candidate)
        with output.open("xb") as stream:
            stream.write(merged.read_bytes())


if __name__ == "__main__":
    main()
