"""Read MOF's static attachment literal without executing page JavaScript."""
import re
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
