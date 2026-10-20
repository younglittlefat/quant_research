"""Windows path gate regressions; never mkdir a device path."""
import os
from pathlib import Path

import pytest

from quant_research.core.nas_paths import resolved_nas_unc
from quant_research.adapters.performance_gate import PerformanceGate, PerformanceGateError
from quant_research.continuity import provider_binding, provider_pool


pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows UNC/device namespace")


@pytest.mark.parametrize("literal", [
    r"\\?\D:\native-pool-device-rejected",
    r"\\.\D:\native-pool-device-rejected",
    r"\\?\UNC\fnos\backtesting_archive\device-prefix-rejected",
    r"D:\native-pool-local-rejected",
])
def test_device_or_local_is_not_ordinary_unc_before_mkdir(literal, monkeypatch):
    calls = []
    monkeypatch.setattr(Path, "mkdir", lambda *a, **k: calls.append((a, k)))
    assert resolved_nas_unc(literal) is None
    with pytest.raises(PerformanceGateError, match="NAS UNC"):
        PerformanceGate(literal, require_nas=True)
    with pytest.raises(ValueError, match="NAS"):
        provider_pool._nas(literal, "pool output must be NAS UNC")
    with pytest.raises(Exception):
        provider_binding.require_native_pool_account_storage(literal, literal, None)
    assert calls == []


# Existing real-UNC and D-link-to-UNC tests remain the positive path contract.
# Do not replace them with a mocked resolver or a fabricated Source/approval.
