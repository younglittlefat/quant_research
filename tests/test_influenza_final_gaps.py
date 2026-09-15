from aer_influenza_final_gaps import attachment

URL='https://www.chinaivdc.cn/cnic/zyzx/lgzb/202112/t20211224_254947.htm'
HTML='<h3>2021 第50周</h3><h5>发布时间：2021-12-24</h5><a href="sample.pdf">2021年第50周第679期.pdf</a>'.encode('utf-8')


def test_actual_https_anchor_resolves_on_same_legacy_origin():
    result=attachment(URL,HTML)
    assert result['selected']['url']=='https://www.chinaivdc.cn/cnic/zyzx/lgzb/202112/sample.pdf'
    assert result['selected']['issues']==[679]


def test_http_relative_pdf_is_recorded_but_not_followed():
    result=attachment(URL.replace('https:','http:'),HTML)
    assert result['selected'] is None and len(result['links'])==1
    assert not result['links'][0]['eligible_transport']


def test_wrong_identity_or_multiple_anchors_blocks_following():
    assert attachment(URL,HTML.replace(b'679',b'680'))['selected'] is None
    assert attachment(URL,HTML.replace('2021 第50周'.encode(),'2021 第49周'.encode()))['selected'] is None
    assert attachment(URL,HTML+HTML)['selected'] is None


def test_unlisted_host_or_userinfo_is_not_followed():
    for href in ['https://example.com/sample.pdf','https://user@www.chinaivdc.cn/cnic/zyzx/lgzb/sample.pdf']:
        assert attachment(URL,HTML.replace(b'sample.pdf',href.encode(),1))['selected'] is None
