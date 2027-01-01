"""Inventory public FITDS archive years and Verify links, stopping on access errors."""
import json,re,sys,time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin,urlparse,parse_qs
from urllib.request import urlopen,Request
from urllib.error import HTTPError

HOST='mare2.fitds.it'
BASE='https://'+HOST
last=0
class Page(HTMLParser):
    def __init__(self):
        super().__init__();self.next=None;self.ids=set();self.links=[];self.stage_links=[];self.href=None;self.label=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='tr':
            url=urlparse(urljoin(BASE,a.get('data-href') or ''))
            m=re.fullmatch(r'/front/match/details/(\d+)/?',url.path)
            if url.hostname==HOST and m:self.ids.add(int(m[1]))
        if tag=='a':
            self.href=a.get('href');self.label=[]
            if 'next' in (a.get('rel') or '').split():self.next=self.href
    def handle_data(self,data):
        if self.href:self.label.append(data)
    def handle_endtag(self,tag):
        if tag=='a' and self.href:
            if re.search(r'\bverify\b',' '.join(self.label),re.I):self.links.append(self.href)
            if re.fullmatch(r'\s*stages?\s*',' '.join(self.label),re.I):self.stage_links.append(self.href)
            self.href=None
def fetch(url):
    global last
    time.sleep(max(0,2-(time.monotonic()-last)));last=time.monotonic()
    with urlopen(Request(url,headers={'User-Agent':'DOJO-FITDS-Research/0.1 (public archive serial indexing)'}),timeout=14) as r:
        if urlparse(r.url).hostname!=HOST:raise ValueError('Unexpected redirect')
        b=r.read(4000001)
    if len(b)>4000000:raise ValueError('HTML exceeds limit')
    p=Page();p.html=b.decode('utf-8','replace');p.feed(p.html);return p
def run(root,year,skip=()):
    ids=set(); seen=set(); reached_end=False
    url=f'{BASE}/front/match/archive?search_year={year}'
    inventory=root/'inventory.json'; manifest=root/'manifest.json'
    supplied=[]
    try:
        while url and url not in seen and len(seen)<25:
            seen.add(url);p=fetch(url);ids.update(p.ids)
            if not p.next:
                reached_end=bool(p.ids);break
            url=urljoin(url,p.next);u=urlparse(url)
            if u.scheme!='https' or u.netloc!=HOST or u.path!='/front/match/archive' or parse_qs(u.query).get('search_year')!=[str(year)]:
                raise ValueError('Unexpected pagination link')
        inventory.write_text(json.dumps(dict(year=year,pages=len(seen),archive_complete=reached_end,ids=sorted(ids))))
        print(year,len(seen),len(ids),reached_end,flush=True)
        pending=sorted(ids-set(skip))
        for i in pending:
            row=dict(id=i,year=year,status='request_error',urls=[])
            try:
                url=f'{BASE}/front/match/ranking/{i}'
                p=fetch(url)
                for href in p.links:
                    link=urljoin(url,href);u=urlparse(link)
                    if u.scheme=='https' and u.netloc==HOST and u.path.lower().endswith('.pdf') and link not in row['urls']:row['urls'].append(link)
                if row["urls"] and len(p.stage_links) == 1:
                    link = urljoin(url, p.stage_links[0])
                    if link.startswith(f"{BASE}/uploads/gare/{i}/") and link.lower().endswith(".pdf"):
                        row["stage_url"] = link
                        folder = root / "stage"
                        folder.mkdir(exist_ok=True)
                        (folder / f"{i}.html").write_text(p.html)
                row['status']='public_ranking_checked'
            except HTTPError as e:
                if e.code in (401,403,429,503):
                    (root/'stopped.json').write_text(json.dumps(dict(http=e.code,match_id=i)))
                    break
            except (OSError,ValueError) as e:
                print(i,str(e),flush=True)
            supplied.append(row)
            manifest.write_text(json.dumps(supplied+[dict(id=j,year=year,status='request_error',urls=[]) for j in pending if j not in {r['id'] for r in supplied}]))
    except HTTPError as e:
        if e.code in (401,403,429,503):(root/'stopped.json').write_text(json.dumps(dict(http=e.code,year=year)))
        raise
if __name__=='__main__':
    skip=json.loads(Path(sys.argv[3]).read_text()) if len(sys.argv)>3 else []
    run(Path(sys.argv[1]),int(sys.argv[2]),skip)
