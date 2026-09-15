from aer_semiconductor_source import allowed, select_links


def test_exact_public_hosts_and_link_provenance():
    assert allowed('https://www.wsts.org/a.pdf')
    assert not allowed('https://www.wsts.org.evil.test/a.pdf')
    assert not allowed('https://user@www.wsts.org/a.pdf')
    assert not allowed('http://www.wsts.org/a.pdf')
    assert not allowed('https://www.wsts.org:8080/a.pdf')
    html = b'<a href="/public/history.xlsx">Historical report</a><a href="https://other.test/a.pdf">PDF</a><script src="/app.js"></script>'
    links, selected = select_links('https://www.wsts.org/67/Historical-Billings-Report',html)
    assert len(links) == 3
    assert selected == [{'url':'https://www.wsts.org/public/history.xlsx','kind':'wsts_history_download','anchor_text':'Historical report'}]


def test_release_selection_deduplicates_and_does_not_follow_navigation():
    html = b'<a href="/global-semiconductor-sales-example/">Release</a><a href="/global-semiconductor-sales-example/">Repeated</a><a href="/wp-json/">API</a><a href="/policies/tax/market-data/page/2/">Next</a>'
    links, selected = select_links('https://www.semiconductors.org/policies/tax/market-data/',html)
    assert len(links) == 4 and len(selected) == 1
    assert selected[0]['url'] == 'https://www.semiconductors.org/global-semiconductor-sales-example/'
    assert selected[0]['kind'] == 'sia_visible_monthly_release'
