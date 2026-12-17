"""Recover the complete FITDS index from an authorized Sites source checkout."""

import argparse
import base64
import gzip
import json
from pathlib import Path
import re


def decode(value):
    return json.loads(gzip.decompress(base64.b64decode(value, validate=True)))


def recover(worker):
    source = worker.read_text(encoding="utf-8")
    metadata = re.search(r'^const SNAPSHOT = ("[A-Za-z0-9+/=]+");$', source, re.M)
    shards = re.search(r'^const SHARDS\s*=\s*(\[.*\]);$', source, re.M)
    if not metadata or not shards:
        raise ValueError("This worker does not contain a packaged FITDS snapshot")
    index = decode(json.loads(metadata[1]))
    people = {}
    for value in json.loads(shards[1]):
        entries = decode(value)
        if people.keys() & entries.keys():
            raise ValueError("Duplicate athlete key across index shards")
        people.update(entries)
    return {**index, "people": people}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    index = recover(args.worker)
    data = json.dumps(index, ensure_ascii=False, separators=(",", ":")).encode()
    with args.output.open("xb") as stream:
        stream.write(gzip.compress(data, mtime=0))


if __name__ == "__main__":
    main()
