from copy import deepcopy
import pytest
from aer_treasury_calendar_input import AnnouncedCalendar, planned_date, sheet_tables, family


def test_unpublished_schedule_is_unknown_and_future_changes_do_not_leak():
    quarters={'2025Q1':{'available_after':'2024-12-31T23:59:59','document_sha256':'old'},
              '2025Q2':{'available_after':'2025-04-02T23:59:59','document_sha256':'future'}}
    events=[{'quarter':'2025Q1','planned_month':1,'planned_auction_date':'2025-01-08','date_status':'scheduled','event_id':'a'},
            {'quarter':'2025Q2','planned_month':4,'planned_auction_date':'2025-04-02','date_status':'scheduled','event_id':'b'}]
    before=AnnouncedCalendar(quarters,events)
    mutated=deepcopy(events);mutated[1]['planned_auction_date']='2025-04-01'
    after=AnnouncedCalendar(quarters,mutated)
    for event_day in ['2025-01-08','2025-01-09','2025-04-01','2025-04-02']:
        assert before.for_date('2025-01-07T15:00:00',event_day)==after.for_date('2025-01-07T15:00:00',event_day)
    assert before.for_date('2025-04-02T15:00:00','2025-04-02')['rows'] is None
    assert before.for_date('2025-01-07T15:00:00','2025-01-09')['rows']==[]


def test_tentative_month_is_not_an_empty_schedule():
    q={'2025Q1':{'available_after':'2024-12-31T23:59:59','document_sha256':'x'}}
    c=AnnouncedCalendar(q,[{'quarter':'2025Q1','planned_month':1,'planned_auction_date':None,'date_status':'tentative','event_id':'a'}])
    assert c.for_date('2025-01-07T15:00:00','2025-01-08')['reason']=='tentative_ordinary_coupon_date'


def test_excel_hidden_date_year_is_not_silently_changed():
    with pytest.raises(ValueError,match='differs from document'):
        planned_date('2025-03-10T00:00:00','2026Q1')
    assert planned_date('3月10日','2026Q1')=='2026-03-10'


def test_only_explicit_excel_merged_cells_are_filled():
    values=[['表1：关键期限国债发行安排',None],['月份','招标日期'],['1月','1月8日'],[None,None],[None,'1月15日']]
    projection={'file':'fixture.xlsx','sheets':[{'name':'表1','rows':[[{'value':v} for v in row] for row in values],
        'merged_cells':['A3:A4']}]}
    table=sheet_tables(projection)[0]
    assert table['rows'][3]==['1月',None]
    assert table['rows'][4][0] is None
    assert table['anchors'][3][0]==[2,0]


def test_2024_parenthetical_ordinary_titles_do_not_admit_special_bonds():
    assert family('表1：2024年第一季度记账式附息（关键期限）国债发行计划')=='ordinary_coupon'
    assert family('表2：2024年第一季度记账式附息（超长期）国债发行计划')=='ordinary_coupon'
    assert family('表4：2024年第三季度超长期特别国债发行安排')=='special_coupon'


def test_published_but_unparsed_quarter_cannot_look_like_zero_issuance():
    q={'2025Q1':{'available_after':'2024-12-31T23:59:59','document_sha256':'x','input_errors':['missing table']}}
    assert AnnouncedCalendar(q,[]).for_date('2025-01-07T15:00:00','2025-01-08')=={
        'known':False,'reason':'source_parse_error','rows':None}
