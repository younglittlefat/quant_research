"""Read MOF's static attachment literal without executing page JavaScript."""
import re
from html.parser import HTMLParser
from urllib.parse import quote, urlsplit, urlunsplit
from aer_treasury_calendar_source import Links


def attachment_links(html):
    page=Links();page.feed(html)
    for script in re.findall(r'<script\b[^>]*>(.*?)</script\s*>',html,re.I|re.S):
        if not re.search(r'document\.write\(\s*n\s*\)',script):
            continue
        match=re.search(r"\bvar\s+n\s*=\s*'([^']*)'\s*;",script)
        if match:
            literal=Links();literal.feed(match.group(1))
            page.links.extend(literal.links)
    seen=set();out=[]
    for link in page.links:
        if link['href'] not in seen:
            out.append(link);seen.add(link['href'])
    return out


def wire_url(url):
    """Encode an observed IRI path/query while preserving existing percent escapes."""
    p=urlsplit(url)
    return urlunsplit((p.scheme,p.netloc,
        quote(p.path,safe="/%:@-._~!$&'()*+,;="),
        quote(p.query,safe="=&%:@/?-._~!$'()*+,;"),''))


class DocumentMedia(HTMLParser):
    """Extract article images and static document containers without running scripts."""
    def __init__(self):
        super().__init__();self.article_div_depth=0;self.images=[];self.documents=[]

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='div':
            if self.article_div_depth:self.article_div_depth+=1
            elif 'xhcj_detail_main' in a.get('class','').split():self.article_div_depth=1
        if tag=='img' and self.article_div_depth:
            for name in ['src','data-src']:
                if a.get(name):self.images.append(a[name])
        if tag in ['iframe','embed','object']:
            value=a.get('data' if tag=='object' else 'src','')
            if re.search(r'\.pdf(?:[?#]|$)',value,re.I):self.documents.append(value)

    def handle_endtag(self,tag):
        if tag=='div' and self.article_div_depth:self.article_div_depth-=1
