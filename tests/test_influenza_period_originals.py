from aer_influenza_period_originals import complete_transfer,notice_attachment,transport_gate


def test_complete_transfer_requires_exact_length_and_eof():
    raw=b'%PDF-1.4\ntransport test\n%%EOF\n';h={'fields':{'content-length':[str(len(raw))]}}
    assert complete_transfer(raw,h)
    assert not complete_transfer(raw[:-8],h) and not complete_transfer(raw,{'fields':{'content-length':[str(len(raw)+1)]}})


def test_critical_duplicate_or_encoded_content_not_accepted():
    raw=b'%PDF-1.4\n%%EOF\n'
    assert not complete_transfer(raw,{'fields':{'content-length':[str(len(raw)),str(len(raw))]}})
    assert not complete_transfer(raw,{'fields':{'content-length':[str(len(raw))],'content-encoding':['gzip']}})


def test_notice_identity_and_multiple_attachments_block_following():
    url='https://ivdc.chinacdc.cn/cnic/zyzx/lgzb/202212/t20221213_263016.htm'
    raw='<h3>2022第49周</h3><h5>发布时间：2022-12-13<a href="a.pdf">2022年第49周第730期.pdf</a></h5>'.encode()
    assert notice_attachment(url,raw,'2022-W49')[0]['url'].endswith('/202212/a.pdf')
    assert notice_attachment(url,raw,'2022-W48')[0] is None
    assert notice_attachment(url,raw+b'<a href="b.pdf">b</a>','2022-W49')[0] is None


def test_four_sentinel_gate_keeps_incomplete_probe_closed():
    passed={'status':'received'};failed={'status':'unavailable'}
    assert transport_gate([passed,passed,passed,failed])
    assert not transport_gate([passed,passed,failed,failed]) and not transport_gate([passed,passed,passed])
