from common06 import provider
from decimal import Decimal
P=provider()

def test_equal_up_down_square_selects_ten():
 u,d,net=P.directional_variation([1,2,1]);assert u==d==Decimal(1) and net==0 and not u>d

def test_all_zero_selects_ten():
 u,d,net=P.directional_variation([1.8312]*64);assert u==d==net==0 and not u>d

def test_same_net_different_square_direction():
 u1,d1,n1=P.directional_variation([0,2,1]);u2,d2,n2=P.directional_variation([0,1,2,3,1]);assert n1==n2==1 and u1>d1 and u2<d2
