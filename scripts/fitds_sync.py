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

class MatchRows(HTMLParser):
    def __init__(self):
        super().__init__(); self.urls=[]
    def handle_starttag(self, tag, attrs):
        if tag.lower() != "tr": return
        props=dict(attrs)
        href=props.get("data-href")
        if href: self.urls.append(href)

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

def discover_archive(page_count):
    """Extract IDs ONLY from actual archive anchors pointing to match ranking pages."""
    ids=set(); diagnostics=[]
    for page_num in range(1,page_count+1):
        url=f"{BASE}/front/match/archive?page={page_num}"
        try:
            html=get(url,4_000_000).decode("utf-8","replace")
            parser=Links(); parser.feed(html)
            found=set(); candidate_links=[]
            for href,label in parser.links:
                target=urlparse(urljoin(url,href))
                if target.hostname!="mare2.fitds.it": continue
                match=re.fullmatch(r"/front/match/ranking/(\d+)(?:/)?",target.path)
                if match:
                    found.add(int(match.group(1)))
                    candidate_links.append({"href":href,"label":label[:100]})
            # FITDS archive rows are clickable <tr data-href=".../front/match/details/ID">.
            # These are not <a> anchors and were missed by the previous parser.
            row_parser=MatchRows(); row_parser.feed(html)
            detail_urls=row_parser.urls
            for detail_url in detail_urls:
                target=urlparse(urljoin(url,detail_url))
                if target.hostname!="mare2.fitds.it": continue
                parts=target.path.strip("/").split("/")
                if len(parts)==4 and parts[:3]==["front","match","details"] and parts[3].isdigit():
                    found.add(int(parts[3]))
            ids.update(found)
            sample_links=[{"href":href[:250],"label":label[:90]} for href,label in parser.links[:35]]
            ranking_mentions=re.findall(r".{0,90}(?:ranking|/match/|verify|gara).{0,130}",html,re.I)[:15]
            # Inspect table structure and inline navigation without dumping the entire page.
            table_blocks=re.findall(r"<table\\b[^>]*>.*?</table>",html,re.I|re.S)
            table_samples=[]
            for block in table_blocks[:3]:
                rows=re.findall(r"<tr\\b[^>]*>.*?</tr>",block,re.I|re.S)
                table_samples.append({"rows":len(rows),
                                      "first_rows":[re.sub(r"\\s+"," ",row)[:1400] for row in rows[:3]]})
            action_samples=re.findall(r"<[^>]{0,400}(?:onclick|data-id|data-href|data-url|window.location)[^>]{0,400}>",html,re.I)[:25]
            script_sources=re.findall(r"<script[^>]+src=[\\\"']([^\\\"']+)",html,re.I)[:20]
            diagnostics.append({"page":page_num,"match_ids_found":sorted(found),
                                "ranking_anchors":candidate_links[:20],"detail_row_count":len(detail_urls),
                                "anchor_count":len(parser.links),"html_bytes":len(html),
                                "sample_links":sample_links,"ranking_mentions":ranking_mentions,
                                "table_samples":table_samples,"action_samples":action_samples,
                                "script_sources":script_sources,
                                "discovery_note":"Only exact ranking anchors accepted; no text-number guessing"})
        except Exception as e:
            diagnostics.append({"page":page_num,"error":str(e)[:250]})
        time.sleep(2)
    return sorted(ids),diagnostics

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
                        if all(token in re.sub(r"\s+"," ",t).upper() for token in name.upper().split()):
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
    ap.add_argument("--match-ids",default="",help="Optional known match IDs, max 10; leave blank for discovery-only")
    ap.add_argument("--discover-pages",type=int,default=0,help="Search 1-3 archive pages for match IDs")
    args=ap.parse_args()
    ids=[int(x.strip()) for x in args.match_ids.split(",") if x.strip()]
    if len(ids)>10 or any(i<1 for i in ids):ap.error("Supply at most 10 valid match IDs")
    if args.discover_pages<0 or args.discover_pages>3:ap.error("Discovery limited to 3 pages")
    discovered,diagnostics=discover_archive(args.discover_pages) if args.discover_pages else ([],[])
    ids=list(dict.fromkeys(discovered+ids))[:10]
    if not ids and not args.discover_pages:ap.error("Provide match IDs or discover pages")
    out={"athlete_query":args.name,"mode":"bounded_archive_discovery" if args.discover_pages else "bounded_known_matches","archive_diagnostics":diagnostics,"discovered_ids":discovered,"matches":scan(ids,args.name) if ids else []}
    Path("fitds-sync-test.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"name":args.name,"discovered_ids":discovered,"archive_diagnostics":diagnostics,"tested":len(ids),"results":[{"match_id":x["match_id"],"status":x["status"],"links":len(x["verify_links"])} for x in out["matches"]]},ensure_ascii=False,indent=2))
