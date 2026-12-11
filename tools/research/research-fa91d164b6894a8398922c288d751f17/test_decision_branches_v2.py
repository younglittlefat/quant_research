import pytest
import provider as P
from analyze_v2 import judgment_change
@pytest.mark.parametrize('kind',P.KINDS)
def test_each_kind_only_reads_its_actual_controls(kind):
 accessed=[]
 def gaps(role):
  assert role in P.ROLES[kind],(kind,role);accessed.append(role);return [.001,-.002,.003]
 result=judgment_change(kind,gaps,lambda x:str(x));assert result and accessed
 expected={P.KINDS[0]:{'compress','equal'},P.KINDS[1]:{'matched','pb_only'},P.KINDS[2]:{'matched','short_only'},P.KINDS[3]:{'matched'},P.KINDS[4]:{'matched','size_only'}}
 assert set(accessed)==expected[kind]
