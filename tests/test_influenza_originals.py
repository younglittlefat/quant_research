import pytest
from aer_influenza_originals import parse_headers,validate_full

BODY=b'%PDF-1.7 original test body\n%%EOF'


def sample(extra=b''):
    return b'HTTP/1.1 200 Connection established\r\n\r\nHTTP/1.1 200 OK\r\nContent-Type: application/pdf\r\nContent-Length: '+str(len(BODY)).encode()+b'\r\nETag: "v1"\r\nX-Xss-Protection: : 1\r\nX-Xss-Protection: : mod=block\r\nSet-Cookie: a\r\nSet-Cookie: b\r\n'+extra+b'\r\n'


def test_noncontent_duplicates_preserved():
    h=parse_headers(sample());validate_full(h,BODY,len(BODY),BODY[:10])
    assert h['fields']['set-cookie']==['a','b'] and len(h['fields']['x-xss-protection'])==2


def test_duplicate_content_or_encoding_rejected():
    for extra in [b'Content-Length: 1\r\n',b'Content-Type: application/pdf\r\n',b'ETag: "v2"\r\n',b'Content-Encoding: gzip\r\n']:
        with pytest.raises(AssertionError):validate_full(parse_headers(sample(extra)),BODY,len(BODY),BODY[:10])


def test_truncated_changed_prefix_or_wrong_status_rejected():
    h=parse_headers(sample())
    for body,expected,prefix,headers in [(BODY[:-2],len(BODY),BODY[:10],h),(BODY,len(BODY)+1,BODY[:10],h),
        (BODY,len(BODY),b'%PDF-1.6',h),(BODY,len(BODY),BODY[:10],{**h,'status':206})]:
        with pytest.raises(AssertionError):validate_full(headers,body,expected,prefix)
