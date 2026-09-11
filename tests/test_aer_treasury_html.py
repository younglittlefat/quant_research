from aer_treasury_calendar_source import Links
from aer_treasury_html import attachment_links, wire_url, DocumentMedia


def test_mof_attachment_hidden_in_static_script_is_recovered_without_execution():
    html='''<script>
      var n = '<a href="./P020220930502550898143.docx">附件-2022年第四季度国债发行计划表.docx</a>';
      if(n.length > 0){ document.write("附件下载："); document.write(n); }
      throw new Error('this script must never execute');
    </script>'''
    old=Links();old.feed(html)
    assert old.links==[]
    assert attachment_links(html)==[{'href':'./P020220930502550898143.docx',
        'text':'附件-2022年第四季度国债发行计划表.docx'}]


def test_dynamic_expression_is_not_treated_as_frozen_attachment_bytes():
    html='''<a href="known.pdf">Original</a><script>
      var n = remoteFunction(); document.write(n);
    </script><script>var n = '<a href="unrendered.pdf">Unused</a>';</script>'''
    assert attachment_links(html)==[{'href':'known.pdf','text':'Original'}]


def test_observed_chinese_attachment_path_is_encoded_once_without_losing_query():
    from urllib.parse import unquote, urlsplit
    raw='https://czj.benxi.gov.cn/Upload/附件3：2021年第一季度国债发行计划表.pdf.pdf?q=发行&already=%E4%B8%80#preview'
    actual=wire_url(raw)
    actual.encode('ascii')
    assert unquote(urlsplit(actual).path)==urlsplit(raw).path
    assert urlsplit(actual).query=='q=%E5%8F%91%E8%A1%8C&already=%E4%B8%80'
    assert not urlsplit(actual).fragment and wire_url(actual)==actual


def test_article_images_exclude_sidebar_ads_and_script_literals():
    page=DocumentMedia();page.feed('''<img src="logo.png"><div class="xhcj_detail_main">
      <div><p><img src="plan.png"></p></div><img data-src="plan2.jpg"></div>
      <div><img src="ad.png"></div><script>var ad='<img src="hidden.jpg">';</script>''')
    assert page.images==['plan.png','plan2.jpg']


def test_wrapper_only_selects_direct_static_pdf_containers():
    page=DocumentMedia();page.feed('''<iframe src="other.html"></iframe>
      <object data="calendar.PDF#page=1"></object><embed src="calendar2.pdf?download=1">
      <script>load('dynamic.pdf')</script>''')
    assert page.documents==['calendar.PDF#page=1','calendar2.pdf?download=1']
