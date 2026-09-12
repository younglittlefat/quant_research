import pytest
from aer_influenza_transport import headers, validate_range


def test_range_identity_and_proxy_headers():
    raw=b'HTTP/1.1 200 Connection established\r\n\r\nHTTP/1.1 206 Partial Content\r\nContent-Range: bytes 3-5/9\r\nContent-Length: 3\r\nETag: "v1"\r\nLast-Modified: Fri, 26 Nov 2021 07:00:00 GMT\r\n\r\n'
    h=headers(raw); identity=validate_range(h,b'abc',3,5,9)
    assert identity['etag']=='"v1"'
    with pytest.raises(AssertionError): validate_range(h,b'abc',3,5,9,{'etag':'"v2"','last-modified':h['last-modified']})


def test_reject_ignored_range_wrong_offset_and_truncation():
    base={':status':206,'content-range':'bytes 3-5/9','content-length':'3','etag':'"v1"'}
    for change,body in [({':status':200},b'abc'),({'content-range':'bytes 0-2/9'},b'abc'),({},b'ab'),({'content-range':'bytes 3-5/10'},b'abc')]:
        with pytest.raises(AssertionError): validate_range({**base,**change},body,3,5,9)


def test_reject_weak_missing_or_encoded_representation():
    base={':status':206,'content-range':'bytes 0-2/9','content-length':'3','etag':'"v1"'}
    for change in [{'etag':'W/"v1"'},{'etag':''},{'content-encoding':'gzip'}]:
        with pytest.raises(AssertionError): validate_range({**base,**change},b'abc',0,2,9)
