"""Build the lookup snapshot from locally cached public Verify PDFs."""
import argparse
import concurrent.futures
import gzip
import json
import re
from pathlib import Path

from pypdf import PdfReader
from fitds_verify_metrics import competitor_reports, parse_competitors

MONTHS = dict(zip("gen feb mar apr mag giu lug ago set ott nov dic".split(), range(1,13)))

def parse(path):
    pages=[page.extract_text() or "" for page in PdfReader(path).pages]
    meta=pages[0].splitlines()
    title=meta[1].strip() if len(meta)>1 and "Score Verification" in meta[0] else None
    d=re.search(r"Printed\s+(\d{1,2})\s+([a-z]{3})\s+(\d{4})",pages[0],re.I)
    date=f"{d[3]}-{MONTHS[d[2].lower()]:02}-{int(d[1]):02}" if d and d[2].lower() in MONTHS else None
    entrants=competitor_reports(parse_competitors(pages))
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
    confirmed={m["match_id"]:m for m in known}
    indexed={};matches={}; people={}
    cache=args.pdfs.parent/"parse-cache";cache.mkdir(exist_ok=True)
    with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
        indexed=dict(pool.map(load_pdf,((path,cache) for path in sorted(args.pdfs.glob("*.pdf")))))
    counts={str(y):{"year":y,"archive_gare":0,"checked":0,"without_verify_link":[],"unresolved_requests":[]} for y in (2023,2024,2025,2026)}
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
                    if reference:
                        ref=reference["stage_results"][0]
                        ref_stage=next((x for x in ref["stages"] if x["stage"]==s["stage"]),None)
                        if ref["division"]==a["division"] and ref_stage and ref_stage.get("official"):
                            o=ref_stage["official"]
                            # Same official division-stage denominator. Published rounded HF may differ slightly.
                            if v["hit_factor"]<=o["bestHf"]:
                                official=[o["bestHf"],o["maxPoints"],v["hit_factor"]/o["bestHf"]*o["maxPoints"],o["source"]]
                            if key=="ioppolo jacopo" and a["competitor_number"]==ref["competitor_number"]:
                                official=[o["bestHf"],o["maxPoints"],o["officialPoints"],o["source"]]
                    rows.append([s["stage"],s["pdf_page"],v["hit_factor"],v["time_seconds"],v["points"],v["alpha"],v["charlie"],v["delta"],
                        q["miss"],q["no_shoot"],q["procedural"],q["deduction"],q["overtime"],b["percent"],official])
                people.setdefault(key,[]).append([i,j,a["competitor_number"],a["division"],a["status"],rows])
    obj={"coverage":list(counts.values()),"matches":matches,"people":people,"official_matches":list(confirmed)}
    args.output.write_bytes(gzip.compress(json.dumps(obj,separators=(",",":"),ensure_ascii=False).encode(),mtime=0))
    print("readable PDFs",sum(bool(v) for v in indexed.values()),"athlete keys",len(people),"gzip bytes",args.output.stat().st_size)
if __name__=="__main__":main()
