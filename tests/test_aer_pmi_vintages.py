"""Regression coverage for the original NBS multi-row manufacturing header."""
from pathlib import Path
import importlib.util

import pytest


@pytest.fixture
def parser(monkeypatch):
    root=Path(__file__).resolve().parents[1]/'tools'
    monkeypatch.syspath_prepend(str(root))
    spec=importlib.util.spec_from_file_location('pmi_vintage_fixture',root/'aer_pmi_release_vintages.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module.manufacturing_rows


@pytest.mark.parametrize('header',[
    '<tr><td></td><td rowspan="2">PMI</td><td colspan="5"></td></tr>'
    '<tr><td>生产</td><td>新订单</td><td>原材料库存</td><td>从业人员</td><td>供应商配送时间</td></tr>',
    '<tr><td></td><td>PMI</td><td>生产</td><td>新订单</td><td>原材料库存</td><td>从业人员</td><td>供应商配送时间</td></tr>',
])
def test_original_header_and_unrelated_table(parser,header):
    row='<tr><td>2021年4月</td><td>51.1</td><td>52.2</td><td>52.0</td><td>48.3</td><td>49.6</td><td>48.7</td></tr>'
    unrelated='<tr><td>非制造业</td><td>商务活动</td></tr>'+row.replace('51.1','99.9')
    assert parser('<table>'+header+row+'</table><table>'+unrelated+'</table>')=={
        '2021-04':(51.1,52.2,52.0,48.3,49.6,48.7)}


def test_missing_header_is_explicitly_empty(parser):
    assert parser('<html><p>unrelated document</p></html>')=={}


def test_conflicting_duplicate_release_rows_are_rejected(parser):
    header='<tr><td></td><td>PMI</td><td>生产</td><td>新订单</td><td>原材料库存</td><td>从业人员</td><td>供应商配送时间</td></tr>'
    row='<tr><td>2021年4月</td><td>51.1</td><td>52.2</td><td>52.0</td><td>48.3</td><td>49.6</td><td>48.7</td></tr>'
    with pytest.raises(AssertionError,match='conflicting duplicate'):
        parser('<table>'+header+row+row.replace('48.7','48.8')+'</table>')
