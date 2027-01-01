"""Build the lookup snapshot from locally cached public Verify PDFs."""
import argparse
import concurrent.futures
import gzip
import json
import re
from pathlib import Path

from pypdf import PdfReader
from fitds_verify_metrics import (COMPETITOR, SCHEMAS, competitor_reports, name_key,
                                  division_code, parse_competitors, stage_code, stage_metrics)

MONTHS = dict(zip("gen feb mar apr mag giu lug ago set ott nov dic".split(), range(1,13)))

def by_stage(reader):
    people={}
    stage=None
    for page_number,page in enumerate(reader.pages,1):
        for line in (page.extract_text(extraction_mode="layout") or "").splitlines():
            h=re.search(r"Scores For Stage (\d+[A-Z]?)",line,re.I)
            if h:
                stage=stage_code(h[1]);continue
            if stage is None:continue
            m=re.fullmatch(r"\s*(\d+)\s+(.+?)\s{2,}(\d+(?:\s+\d+){5,6})\s+([\d.,]+)\s*",line)
            if not m or "," not in m[2]:continue
            number,name,values,seconds=m.groups()
            values=list(map(int,values.split()))
            hits=values[:3]; penalties=values[3:]
            deduction=penalties[0] if len(penalties)==4 else None
            miss,_,procedural=penalties[-3:]
            entry=people.setdefault((number,name_key(name)),{})
            entry[stage]={"stage":stage,"pdf_page":page_number,
                "metrics":{"hit_factor":None,"points":None,"time_seconds":float(seconds.replace(",",".")),
                    "alpha":hits[0],"charlie":hits[1],"delta":hits[2],"penalties":{
                        "miss":miss,"no_shoot":None,"procedural":procedural,"deduction":deduction,"overtime":None}},
                "verify_benchmark":{"percent":None}}
    return [{"name_key":key,"competitor_number":number,"division":"ND","status":"incomplete",
             "stages":list(rows.values())} for (number,key),rows in people.items()]

def legacy_competitors(reader):
    people = {}
    current = None
    heading = None
    for page_number, page in enumerate(reader.pages, 1):
        for line in (page.extract_text(extraction_mode="layout") or "").splitlines():
            header = COMPETITOR.match(line)
            if header:
                number, name, division = header.groups()
                key = (number, name_key(name), division_code(division))
                current = people.setdefault(key, {
                    "competitor_number": number, "division": key[2],
                    "stages": {}, "unparsed_stages": set(),
                })
                heading = None
                continue
            if current is None:
                continue
            columns = list(re.finditer(r"\S+", line))
            labels = " ".join(col[0].lower().rstrip(".") for col in columns)
            if labels in SCHEMAS:
                heading = (SCHEMAS[labels], [col.start() for col in columns[1:]])
                continue
            row = re.fullmatch(r"\s*(\d+[A-Z]?)\s+(-?\d+(?:[.,]\d+)?(?:\s+-?\d+(?:[.,]\d+)?)*)\s*", line)
            if heading is None or row is None:
                continue
            stage = stage_code(row[1])
            fields, positions = heading
            values = [None] * len(fields)
            for cell in re.finditer(r"\S+", row[2]):
                offset = row.start(2) + cell.start()
                col = min(range(len(positions)), key=lambda index: abs(positions[index] - offset))
                if values[col] is not None:
                    break
                values[col] = cell[0]
            else:
                optional = {"deduction", "overtime"}
                if all(value is not None or field in optional for field, value in zip(fields, values)):
                    metrics = stage_metrics(fields, values)
                    existing = current["stages"].get(stage)
                    if metrics is not None and (not existing or existing["metrics"] == metrics):
                        current["stages"][stage] = {"stage": stage, "pdf_page": page_number, "metrics": metrics}
                        continue
            current["unparsed_stages"].add(stage)
    entrants = competitor_reports(people)
    if not any(a["stages"] for a in entrants):
        return []
    return entrants

def parse(path):
    reader=PdfReader(path)
    pages=[page.extract_text() or "" for page in reader.pages]
    meta=pages[0].splitlines()
    title=meta[1].strip() if len(meta)>1 and "Score Verification" in meta[0] else None
    d=re.search(r"Printed\s+(\d{1,2})\s+([a-z]{3})\s+(\d{4})",pages[0],re.I)
    date=f"{d[3]}-{MONTHS[d[2].lower()]:02}-{int(d[1]):02}" if d and d[2].lower() in MONTHS else None
    if not date:
        legacy = re.search(r"Printed\s+([a-z]+)\s+(\d{1,2}),\s+(\d{4})", pages[0], re.I)
        if legacy and legacy[1][:3].lower() in MONTHS:
            date = f"{legacy[3]}-{MONTHS[legacy[1][:3].lower()]:02}-{int(legacy[2]):02}"
    if not date:
        ess=re.search(r"(?m)^(.*?)\nPrinted:\s+([A-Za-z]{3})\s+(\d{1,2}),\s+(\d{4})",pages[0])
        en=dict(zip("jan feb mar apr may jun jul aug sep oct nov dec".split(),range(1,13)))
        if ess and ess[2].lower() in en:
            title=ess[1].strip()
            date=f"{ess[4]}-{en[ess[2].lower()]:02}-{int(ess[3]):02}"
    entrants=competitor_reports(parse_competitors(pages))
    if not any(a["stages"] for a in entrants) and "Score Verification By Competitor" in pages[0]:
        entrants = legacy_competitors(reader)
    if not entrants and any("Score Verification By Stage" in page for page in pages[:2]):
        entrants=by_stage(reader)
        title=meta[0].strip() if meta else None
    if not entrants: raise ValueError("No readable competitor table")
    return title,date,entrants

def load_pdf(task):
    path,cache=task
    saved=cache/(path.stem+".json")
    if saved.exists(): return path.stem,json.loads(saved.read_text())
    try:
        result=parse(path)
        saved.write_text(json.dumps(result,separators=(",",":")))
        return path.stem,result
    except Exception as e:
        print(path.name, str(e)[:150],flush=True)
        return path.stem,None

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--pdfs",type=Path,required=True)
    p.add_argument("--official",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    schedule=json.loads(args.manifest.read_text())
    known=json.loads(args.official.read_text())["confirmed_verify"]
    confirmed={int(m["match_id"]):m for m in known}
    references = {}
    for match in known:
        for entry in match.get("stage_results", []):
            for stage in entry.get("stages", []):
                ref = stage.get("official")
                if not ref:
                    continue
                key = (int(match["match_id"]), division_code(entry["division"]), stage_code(stage["stage"]))
                pair = (ref.get("bestHf"), ref.get("maxPoints"), ref.get("source"))
                if references.setdefault(key, pair) != pair:
                    raise ValueError(f"Conflicting official stage reference {key}")
    indexed={};matches={}; people={}
    cache=args.pdfs.parent/"parse-cache-v2";cache.mkdir(exist_ok=True)
    with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
        indexed=dict(pool.map(load_pdf,((path,cache) for path in sorted(args.pdfs.glob("*.pdf")))))
    counts={str(y):{"year":y,"archive_gare":0,"checked":0,"without_verify_link":[],"unresolved_requests":[]} for y in sorted({m["year"] for m in schedule})}
    for m in schedule:
        i=m["id"]; meta=counts[str(m["year"])];meta["archive_gare"]+=1
        docs=[indexed.get(f"{i}-{j}") for j in range(len(m["urls"]))]
        if m["status"]=="request_error":
            meta["unresolved_requests"].append(i)
            continue
        if not docs:
            meta["without_verify_link"].append(i)
            continue
        if not all(docs):meta["unresolved_requests"].append(i)
        else:meta["checked"]+=1
        reference=confirmed.get(i)
        matches[str(i)]=[m["year"],None,None,m["urls"]]
        for j,doc in enumerate(docs):
            if not doc:continue
            title,date,entrants=doc
            matches[str(i)][:3]=[m["year"],reference.get("date") if reference else date, title]
            for a in entrants:
                key=" ".join(a["name_key"])
                rows=[]
                for s in a["stages"]:
                    v=s["metrics"];q=v["penalties"];b=s["verify_benchmark"]
                    official=None
                    ref = references.get((int(i), division_code(a["division"]), stage_code(s["stage"])))
                    hf = v.get("hit_factor")
                    if ref and hf is not None and ref[0] and ref[1] and 0 <= hf <= ref[0] and ref[1] > 0:
                        official = [ref[0], ref[1], hf / ref[0] * ref[1], ref[2]]
                    rows.append([s["stage"],s["pdf_page"],v["hit_factor"],v["time_seconds"],v["points"],v["alpha"],v["charlie"],v["delta"],
                        q["miss"],q["no_shoot"],q["procedural"],q["deduction"],q["overtime"],b["percent"],official])
                people.setdefault(key,[]).append([i,j,a["competitor_number"],a["division"],a["status"],rows])
    obj={"coverage":list(counts.values()),"matches":matches,"people":people,"official_matches":list(confirmed)}
    args.output.write_bytes(gzip.compress(json.dumps(obj,separators=(",",":"),ensure_ascii=False).encode(),mtime=0))
    print("readable PDFs",sum(bool(v) for v in indexed.values()),"athlete keys",len(people),"gzip bytes",args.output.stat().st_size)
if __name__=="__main__":main()
