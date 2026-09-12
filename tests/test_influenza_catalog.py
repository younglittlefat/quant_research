from aer_influenza_catalog import catalog,boundary,PREFIX


def test_dates_attached_to_each_li_and_iso_year():
    raw=b'<script>var currentPage=14;var countPage=30;</script><li><span><a href="./a.htm">2020 '+ '第53周'.encode()+b'</a></span><span>(2021-01-09)</span></li><li><a href="./b.htm">2021'+ '年第01周'.encode()+b'</a>(2021-01-15)</li>'
    r=catalog(PREFIX,raw);assert not r['unparsed'] and len(r['entries'])==2
    assert r['entries'][0]['week_end']=='2021-01-03' and r['entries'][0]['catalog_date']=='2021-01-09'
    assert r['entries'][1]['catalog_date']=='2021-01-15'


def test_invalid_week_external_or_missing_date_preserved():
    text='<li><a href="a.htm">2021第53周</a>(2021-12-31)</li><li><a href="https://example.com/a.htm">2021第01周</a>(2021-01-15)</li><li><a href="a.htm">2021第02周</a></li>'
    r=catalog(PREFIX,text.encode());assert not r['entries'] and len(r['unparsed'])==3


def test_boundary_uses_directory_date_preserves_ambiguity():
    rows=[{'url':'a','year':2021,'week':24,'catalog_date':'2021-06-25'},{'url':'b','year':2021,'week':25,'catalog_date':'2021-07-02'}]
    assert boundary(rows,'2021-07-01')['candidates'][0]['url']=='a'
    assert boundary(rows,'2021-06-01')['status']=='absent'
    assert boundary(rows+[dict(rows[0],url='c')],'2021-07-01')['status']=='ambiguous'
