from aer_influenza_source import PREFIX, allowed, select_links


def test_catalog_selects_earliest_admitted_week_from_actual_links():
    html='''<a href="202607/new.htm">2026 第29周</a><a href="202109/old.htm">2021第39周</a>
    <a href="202606/new.htm">2026 第28周</a><a href="202101/first.htm">2021 第01周</a>
    <a href="202001/out.htm">2020 第01周</a><a href="https://evil.example/a.htm">2021 第01周</a>
    <a href="../../qa/x.htm">2021 第01周</a><a href="fake.pdf">关于甲流</a>'''.encode('utf-8')
    _,selected=select_links(PREFIX,html,'catalog')
    assert [r['url'] for r in selected]==[PREFIX+'202101/first.htm']
    assert selected[0]['period']==[2021,1]


def test_pdf_download_scope_and_deduplication():
    html='''<a href="P020.pdf">全文下载</a><a href="P020.pdf">重复</a>
    <a href="https://evil.example/raw.pdf">外站</a><a href="http://ivdc.chinacdc.cn/cnic/zyzx/lgzb/raw.pdf">非HTTPS</a>
    <a href="../../../../question.pdf">问答</a><a href="P020.png">图片</a>'''.encode('utf-8')
    _,selected=select_links(PREFIX+'202111/test.htm',html,'report')
    assert [r['url'] for r in selected]==[PREFIX+'202111/P020.pdf']
    for url in ['https://u:p@ivdc.chinacdc.cn/cnic/zyzx/lgzb/a.pdf',PREFIX+'a.pdf#other',
                'https://ivdc.chinacdc.cn:8080/cnic/zyzx/lgzb/a.pdf','https://ivdc.chinacdc.cn.evil.example/cnic/zyzx/lgzb/a.pdf']:
        assert not allowed(url)
