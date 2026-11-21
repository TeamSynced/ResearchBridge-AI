"""Bounded public web-result retrieval; snippets are not full-page evidence."""
import json
from html.parser import HTMLParser
from urllib.request import Request,urlopen
from urllib.parse import urlencode,urlparse,parse_qs
from services.scholarly import base_record,clean
from services.papers import safe_url


class Results(HTMLParser):
    def __init__(self):
        super().__init__();self.items=[];self.current=None;self.capture=None;self.depth=0
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs);classes=attrs.get('class','').split()
        if tag=='a' and 'result__a' in classes:
            self.current={'title':'','url':attrs.get('href',''),'snippet':''};self.items.append(self.current);self.capture='title'
        elif 'result__snippet' in classes and self.current:self.capture='snippet';self.depth=0
        if self.capture=='snippet':self.depth+=1
    def handle_endtag(self,tag):
        if self.capture=='title' and tag=='a':self.capture=None
        elif self.capture=='snippet':
            self.depth-=1
            if self.depth<=0:self.capture=None
    def handle_data(self,data):
        if self.capture and self.current:self.current[self.capture]+=data


def category(url):
    host=urlparse(url).hostname or ''
    if host.endswith(('.gov','.gov.uk','.gov.au','.gov.my')):return 'Official guidance'
    if host.endswith(('.edu','.ac.uk','.edu.au','.edu.my')):return 'University article'
    return 'Web article'


def search_web(query,limit=8,api_key=None,free_plan_confirmed=False):
    """No API key; public HTML search may block requests, reported by caller."""
    if api_key and free_plan_confirmed:
        request=Request('https://api.search.brave.com/res/v1/web/search?'+urlencode({'q':query[:350],'count':limit}),headers={'Accept':'application/json','X-Subscription-Token':api_key})
        with urlopen(request,timeout=10) as response:
            payload=json.loads(response.read(1500000))
        records=[]
        for item in payload.get('web',{}).get('results',[])[:limit]:
            url=safe_url(item.get('url'))
            if not url or not item.get('title'):continue
            record=base_record(url,item['title'],'Brave web results')
            record.update(paper_url=url,source_name=urlparse(url).hostname,paper_type=category(url),
                abstract=clean(item.get('description')),content_scope='Search-result snippet, not full article text')
            records.append(record)
        return records
    request=Request('https://html.duckduckgo.com/html/?'+urlencode({'q':query[:350]}),headers={'User-Agent':'Mozilla/5.0 (compatible; ResearchBridge/0.3)'})
    with urlopen(request,timeout=10) as response:html=response.read(1500000).decode('utf-8','replace')
    parser=Results();parser.feed(html);records=[];seen=set()
    for item in parser.items:
        url=item['url']
        if url.startswith('//'):url='https:'+url
        redirect=parse_qs(urlparse(url).query).get('uddg')
        if redirect:url=redirect[0]
        url=safe_url(url)
        if not url or url in seen or not clean(item['title']):continue
        seen.add(url);record=base_record(url,item['title'],'DuckDuckGo web results')
        record.update(paper_url=url,source_name=urlparse(url).hostname,paper_type=category(url),
            abstract=clean(item['snippet']),content_scope='Search-result snippet, not full article text')
        records.append(record)
        if len(records)>=limit:break
    if not records:raise ValueError('Web search returned no usable results or blocked automated access.')
    return records
