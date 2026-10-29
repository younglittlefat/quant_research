"""Boundary regression for fixture-only saved delivery continuation."""
from types import SimpleNamespace

import pytest

from quant_research.continuity.models import period_fire_fixture as fixture


def test_saved_delivery_recovery_rejects_production_before_any_capability():
    context = SimpleNamespace(spec={'purpose': 'production'})
    with pytest.raises(AssertionError):
        fixture.complete_saved_private_deliveries(context, {'author': '/root'})


@pytest.mark.parametrize('foreign_location', [None, 'gate_root', 'output_root', 'delivery'])
def test_private_binding_requires_every_writer_under_the_same_fixture(monkeypatch, foreign_location):
    root = r'\\fnos\backtesting_archive\quant_research\tests\round13\boundary-fixture'
    foreign = r'\\fnos\backtesting_archive\quant_research\working\production'
    profile = {'gate_root': root+'\\gates', 'output_root': root+'\\pool'}
    binding = {'profile_ref': {'key': 'profile'}, 'closure_group': {'output_root': root+'\\delivery'}}
    if foreign_location == 'delivery':
        binding['closure_group']['output_root'] = foreign
    elif foreign_location:
        profile[foreign_location] = foreign
    monkeypatch.setattr(fixture, '_read', lambda ref: profile if ref.get('key') == 'profile' else binding)
    context = SimpleNamespace(spec={'purpose': 'engineering_fixture'}, parameters={'fixture_root': root})
    assert fixture.binding_locations_private(context, {'key': 'binding'}) is (foreign_location is None)
