from aer_influenza_weekly_fields_parse import parse_engine,table_checks,cell


def test_conflicting_ili_is_not_selected():
    text='2023年第48周，南方省份哨点医院报告的ILI%为8.6%。\n2023年第48周，南方省份哨点医院报告的ILI%为8.7%。'
    assert parse_engine(text,'2023-W48')['ILI_selected']['south'] is None


def test_wrong_week_is_not_selected():
    assert parse_engine('2023年第47周，北方省份哨点医院报告的ILI%为7.1%。','2023-W48')['ILI_selected']['north'] is None


def test_image_table_remains_unparsed():
    table=parse_engine('表1 流感样病例监测实验室检测结果','2021-W27')['tables'][0]
    assert table['rows']=={} and not table['complete']


def test_printed_disagreement_is_preserved():
    rows={'tested':[cell(x) for x in ['100','100','200']],'positive':[cell(x) for x in ['10(50%)','20(20%)','30(15%)']]}
    checks=table_checks(rows)
    assert rows['positive'][0]['printed_percent']=='50' and any(not r['pass'] for r in checks)
