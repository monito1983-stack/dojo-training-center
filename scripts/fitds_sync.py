#!/usr/bin/env python3
"""Bounded public FITDS VERIFY discovery proof of concept. No login, no bulk crawling."""
import argparse, json, re, time
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen
from pypdf import PdfReader

BASE = "https://mare2.fitds.it"
class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]; self.a=None
    def handle_starttag(self, tag, attrs):
        if tag=="a": self.a=dict(attrs).get("href",""); self.label=""
    def handle_data(self, data):
        if self.a is not None: self.label+=data
    def handle_endtag(self, tag):
        if tag=="a" and self.a is not None:
            self.links.append((self.a,self.label.strip())); self.a=None

def get(url, max_bytes=15_000_000):
    if urlparse(url).hostname != "mare2.fitds.it": raise ValueError("Unexpected host")
    req=Request(url,headers={"User-Agent":"DOJO-FITDS-Research/0.1 (public documents, manual bounded test)","Accept":"text/html,application/pdf"})
    with urlopen(req,timeout=25) as res:
        data=res.read(max_bytes+1)
        if len(data)>max_bytes: raise ValueError("Response exceeds size limit")
        return data

def verify_urls(html, page):
    parser=Links(); parser.feed(html.decode("utf-8","replace"))
    candidates=[]
    for href,label in parser.links:
        url=urljoin(page,href)
        if urlparse(url).hostname!="mare2.fitds.it":continue
        if "verify" in label.lower() or ("/uploads/gare/" in url and url.lower().endswith(".pdf")):
            candidates.append({"label":label,"url":url})
    return list({x["url"]:x for x in candidates}.values())

def scan(ids, name):
    results=[]
    for match_id in ids:
        page=f"{BASE}/front/match/ranking/{match_id}"
        item={"match_id":match_id,"page":page,"verify_links":[],"status":"unknown"}
        try:
            html=get(page,3_000_000)
            links=verify_urls(html,page)
            item["verify_links"]=links
            item["status"]="no_verify_link" if not links else "verify_link_found"
            for link in links[:3]:
                try:
                    pdf=get(link["url"])
                    reader=PdfReader(BytesIO(pdf))
                    found_pages=[]
                    for i,p in enumerate(reader.pages):
                        t=p.extract_text() or ""
                        if all(token in re.sub(r"\\s+"," ",t).upper() for token in name.upper().split()):
                            found_pages.append(i+1)
                    link.update({"pages":len(reader.pages),"athlete_found":bool(found_pages),"matching_pages":found_pages[:20]})
                    if found_pages:item["status"]="athlete_found"
                except Exception as e:
                    link["error"]=str(e)[:250]
        except Exception as e:
            item["status"]="request_error";item["error"]=str(e)[:250]
        results.append(item)
        time.sleep(2)
    return results

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--name",default="Jacopo Ioppolo")
    ap.add_argument("--match-ids",default="1465,1615",help="Explicit match IDs only, max 10")
    args=ap.parse_args()
    ids=[int(x.strip()) for x in args.match_ids.split(",") if x.strip()]
    if not ids or len(ids)>10 or any(i<1 for i in ids):ap.error("Supply 1 to 10 valid match IDs")
    out={"athlete_query":args.name,"mode":"bounded_known_matches_not_archive_search","matches":scan(ids,args.name)}
    Path("fitds-sync-test.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"name":args.name,"tested":len(ids),"results":[{"match_id":x["match_id"],"status":x["status"],"links":len(x["verify_links"])} for x in out["matches"]]},ensure_ascii=False,indent=2))
