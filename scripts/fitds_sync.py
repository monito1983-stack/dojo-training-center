#!/usr/bin/env python3
"""Bounded public FITDS VERIFY discovery proof of concept. No login, no bulk crawling."""
import argparse, json, re, time
from urllib.error import HTTPError
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse
from urllib.request import Request, urlopen
from pypdf import PdfReader
from fitds_verify_metrics import extract_metrics, name_key

BASE = "https://mare2.fitds.it"
last_request = None


class AccessStopped(Exception):
    """Stop the run when the portal declines further requests."""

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
        super().__init__(); self.urls=[]; self.next_page=None
    def handle_starttag(self, tag, attrs):
        props=dict(attrs)
        if tag == "a" and "next" in (props.get("rel") or "").split():
            self.next_page = props.get("href")
        if tag != "tr": return
        href=props.get("data-href")
        if href: self.urls.append(href)

class RankingNames(HTMLParser):
    """Match name columns in public ranking tables, without inferring absences."""
    def __init__(self, athlete):
        super().__init__()
        self.athlete = name_key(athlete)
        self.columns = None
        self.row = None
        self.cell = None
        self.found = False

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.columns = None
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append(" ".join("".join(self.cell).casefold().split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if "nome" in self.row and "cognome" in self.row:
                self.columns = (self.row.index("nome"), self.row.index("cognome"))
            elif self.columns and len(self.row) > max(self.columns):
                name = " ".join(self.row[index] for index in self.columns)
                self.found |= name_key(name) == self.athlete
            self.row = None
            self.cell = None
        elif tag == "table":
            self.columns = None


def get(url, max_bytes=15_000_000):
    if urlparse(url).hostname != "mare2.fitds.it": raise ValueError("Unexpected host")
    global last_request
    if last_request is not None:
        time.sleep(max(0, 2 - (time.monotonic() - last_request)))
    last_request = time.monotonic()
    req=Request(url,headers={"User-Agent":"DOJO-FITDS-Research/0.1 (public documents, manual bounded test)","Accept":"text/html,application/pdf"})
    try:
        with urlopen(req,timeout=25) as res:
            data=res.read(max_bytes+1)
            if len(data)>max_bytes: raise ValueError("Response exceeds size limit")
            return data
    except HTTPError as exc:
        if exc.code in (401, 403, 429):
            raise AccessStopped(f"Portal returned HTTP {exc.code}; stopped requests") from exc
        raise

def verify_urls(html, page):
    parser=Links(); parser.feed(html.decode("utf-8","replace"))
    candidates=[]
    for href,label in parser.links:
        url=urljoin(page,href)
        if urlparse(url).hostname!="mare2.fitds.it":continue
        if re.search(r"\bverify\b", label, re.I) and urlparse(url).path.lower().endswith(".pdf"):
            candidates.append({"label":label,"url":url})
    return list({x["url"]:x for x in candidates}.values())

def discover_archive(page_count, year=None):
    """Extract IDs from public ranking anchors and clickable detail rows."""
    diagnostics=[]
    url=f"{BASE}/front/match/archive?page=1"
    if year is not None:
        url += f"&search_year={year}"
    seen_urls=set()
    for page_num in range(1,page_count+1):
        seen_urls.add(url)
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
            diagnostics.append({"page":page_num,"year":year,"match_ids_found":sorted(found),
                                "ranking_anchors":candidate_links[:20],"detail_row_count":len(detail_urls),
                                "anchor_count":len(parser.links),"html_bytes":len(html),
                                "sample_links":sample_links,"ranking_mentions":ranking_mentions,
                                "table_samples":table_samples,"action_samples":action_samples,
                                "script_sources":script_sources,
                                "discovery_note":"Only exact ranking anchors and match detail rows accepted",
                                "has_next":bool(row_parser.next_page)})
            if not row_parser.next_page:
                break
            next_url=urljoin(url,row_parser.next_page)
            target=urlparse(next_url)
            params=parse_qs(target.query)
            if (target.scheme != "https" or target.netloc != "mare2.fitds.it"
                    or target.path != "/front/match/archive" or next_url in seen_urls
                    or params.get("page") != [str(page_num + 1)]
                    or (year is not None and params.get("search_year") != [str(year)])):
                diagnostics[-1]["error"]="Unexpected next archive page"
                break
            url=next_url
        except AccessStopped as e:
            diagnostics.append({"page":page_num,"year":year,"error":str(e),"stopped":True})
            break
        except Exception as e:
            diagnostics.append({"page":page_num,"year":year,"error":str(e)[:250]})
            break
    return list(dict.fromkeys(match_id for page in diagnostics for match_id in page.get("match_ids_found", []))),diagnostics

def scan(ids, name):
    results=[]
    tokens = name.casefold().split()
    name_patterns = [r"(?<!\w)" + r"(?:\s*,\s*|\s+)".join(map(re.escape, order)) + r"(?!\w)"
                     for order in (tokens, tokens[::-1])]
    for match_id in ids:
        page=f"{BASE}/front/match/ranking/{match_id}"
        item={"match_id":match_id,"page":page,"verify_links":[],"status":"unknown"}
        try:
            html=get(page,3_000_000)
            links=verify_urls(html,page)
            item["verify_links"]=links
            if not links:
                ranking = RankingNames(name)
                ranking.feed(html.decode("utf-8", "replace"))
                item["athlete_in_ranking"] = ranking.found
            item["status"]="no_verify_link" if not links else "verify_link_found"
            item["uninspected_links"] = max(0, len(links) - 3)
            for link in links[:3]:
                try:
                    pdf=get(link["url"])
                    reader=PdfReader(BytesIO(pdf))
                    found_pages=[]
                    page_texts=[]
                    for i,p in enumerate(reader.pages):
                        t=p.extract_text() or ""
                        page_texts.append(t)
                        if any(re.search(pattern, t.casefold()) for pattern in name_patterns):
                            found_pages.append(i+1)
                    link.update({"pages":len(reader.pages),"athlete_found":bool(found_pages),"matching_pages":found_pages[:20]})
                    if found_pages:
                        item["status"]="athlete_found"
                        stage_results = extract_metrics(page_texts, name)
                        link["stage_results"] = stage_results
                        if len(stage_results) > 1:
                            link["stage_metrics_status"] = "ambiguous_athlete"
                        elif stage_results:
                            link["stage_metrics_status"] = stage_results[0]["status"]
                        else:
                            link["stage_metrics_status"] = "unavailable"
                except AccessStopped:
                    raise
                except Exception as e:
                    link["error"]=str(e)[:250]
            if links and item["status"] != "athlete_found":
                incomplete = item["uninspected_links"] or any("error" in link for link in links)
                item["status"] = "verify_incomplete" if incomplete else "athlete_not_found"
        except AccessStopped as e:
            item.update(status="access_stopped", error=str(e))
            results.append(item)
            break
        except Exception as e:
            item["status"]="request_error";item["error"]=str(e)[:250]
        results.append(item)
    return results

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--name",default="Jacopo Ioppolo")
    ap.add_argument("--match-ids",default="",help="Optional known match IDs, max 10; leave blank for discovery-only")
    ap.add_argument("--discover-pages",type=int,default=0,help="Search 1-3 archive pages for match IDs")
    ap.add_argument("--year", type=int, help="Filter discovery using the archive year field")
    ap.add_argument("--max-matches", type=int, default=10, help="Maximum rankings to inspect (1-10)")
    args=ap.parse_args()
    if len(args.name.split()) < 2: ap.error("Provide at least a first and last name")
    if args.year is not None and not 1990 <= args.year <= 2099: ap.error("Invalid archive year")
    if not 1 <= args.max_matches <= 10: ap.error("Match limit must be 1-10")
    ids=[int(x.strip()) for x in args.match_ids.split(",") if x.strip()]
    if len(ids)>10 or any(i<1 for i in ids):ap.error("Supply at most 10 valid match IDs")
    page_limit = 20 if args.year is not None else 3
    if not 0 <= args.discover_pages <= page_limit:
        ap.error(f"Discovery limited to {page_limit} pages")
    discovered,diagnostics=discover_archive(args.discover_pages, args.year) if args.discover_pages else ([],[])
    candidates=list(dict.fromkeys(ids+discovered))
    ids=candidates[:args.max_matches]
    if not ids and not args.discover_pages:ap.error("Provide match IDs or discover pages")
    out={"athlete_query":args.name,"mode":"bounded_archive_discovery" if args.discover_pages else "bounded_known_matches","archive_diagnostics":diagnostics,"discovered_ids":discovered,"archive_year":args.year,"archive_complete":bool(diagnostics) and not any(d.get("error") for d in diagnostics) and diagnostics[-1].get("has_next") is False,"candidate_count":len(candidates),"match_limit":args.max_matches,"matches":scan(ids,args.name) if ids and not any(d.get("stopped") for d in diagnostics) else []}
    Path("fitds-sync-test.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"name":args.name,"discovered_ids":discovered,"archive_diagnostics":diagnostics,"tested":len(out["matches"]),"results":[{"match_id":x["match_id"],"status":x["status"],"links":len(x["verify_links"])} for x in out["matches"]]},ensure_ascii=False,indent=2))
