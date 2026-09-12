from aer_semiconductor_history import category, attachments, public_link


def card(day,title,url):
    return f'<div class="resource-item"><div class="resource-item-meta">Press Release: {day}</div><a href="{url}"><h3>{title}</h3></a></div>'


def test_actual_dated_cards_include_annual_and_stop_before_initial_source():
    html=card('02/06/26','Global Annual Semiconductor Sales Increase','/annual/')+card('05/03/21','Global Semiconductor Sales','/older/')
    html+='<a href="/policies/tax/market-data/page/3/">3</a>'
    result=category('https://www.semiconductors.org/policies/tax/market-data/page/2/',html.encode())
    assert len(result['cards'])==2 and len(result['selected'])==1
    assert result['selected'][0]['url']=='https://www.semiconductors.org/annual/'
    assert result['reached_before_initial_release'] and result['next_page'] is None


def test_only_actual_category_pagination_and_chart_anchors_followed():
    html=card('05/04/26','Global Semiconductor Sales','/release/')
    html+='<link rel="next" href="/page/3/"><a href="/policies/tax/market-data/page/4/">4</a><a href="/policies/tax/market-data/page/3/">3</a>'
    result=category('https://www.semiconductors.org/policies/tax/market-data/page/2/',html.encode())
    assert result['next_page']['url']=='https://www.semiconductors.org/policies/tax/market-data/page/3/'
    links,selected=attachments('https://www.semiconductors.org/annual/',b'<a href="http://www.semiconductors.org/wp-content/uploads/GSR.pdf">Chart</a><a href="https://evil.test/GSR.pdf">Chart</a>')
    assert len(links)==2 and len(selected)==1
    assert selected[0]['original_href'].startswith('http:') and selected[0]['url'].startswith('https:')
    assert public_link('https://www.semiconductors.org/', 'https://user@www.semiconductors.org/GSR.pdf') is None
