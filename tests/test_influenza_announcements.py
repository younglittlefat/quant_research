from aer_influenza_announcements import announcement,period

URL='https://ivdc.chinacdc.cn/cnic/zyzx/lgzb/202106/t20210625_231624.htm'


def test_nested_headers_and_observed_attachment_identity():
    r=announcement(URL,'<h3>2021 <span>第24周</span></h3><h5>发布时间：2021-06-25<br><a href="./a.pdf">2021年第24周第653期周报.pdf</a></h5>'.encode(),'2021-W24')
    assert r['title_matches_catalog'] and r['publication_dates']==['2021-06-25'] and r['unique_PDF_URL']
    assert r['PDF_links'][0]['anchor_periods']==['2021-W24'] and r['PDF_links'][0]['issue_numbers']==[653]


def test_wrong_title_and_multiple_pdfs_not_silently_selected():
    r=announcement(URL,'<h3>2021第25周</h3><h5>发布时间：2021-06-25</h5><a href="a.pdf">a</a><a href="b.pdf">b</a>'.encode(),'2021-W24')
    assert not r['title_matches_catalog'] and not r['unique_PDF_URL'] and len(r['PDF_links'])==2


def test_external_pdf_and_duplicate_dates_preserved():
    r=announcement(URL,'<h3>2021第24周</h3><h5>发布时间：2021-06-25 发布时间：2021-06-26</h5><a href="https://example.com/a.pdf">a</a>'.encode(),'2021-W24')
    assert not r['PDF_links'] and len(r['rejected_PDF_links'])==1 and not r['unique_publication_date']


def test_iso_year_and_title_with_no_valid_week():
    assert period('2020年第53周')=='2020-W53' and period('2021第53周') is None
    assert period('2021第24周勘误') is None
