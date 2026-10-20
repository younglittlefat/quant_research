"""UNEXECUTED v4 checks; supersedes v3 Stock envelope test only."""
from copy import deepcopy

NAMES = ("actual_Source_ref", "actual_Pure_result_ref", "actual_true_Base_ref")


def check_missing_original_refs_STOP(entry_module, template, original_complete_request=None):
    request = deepcopy(template)
    assert all(request["config"][name] is None for name in NAMES)
    def rejected(value):
        try:
            entry_module.prepare(value)
        except ValueError as error:
            assert "missing original Source/Pure/true-Base reference before construction" in str(error)
            return str(error)
        raise AssertionError("missing original refs must STOP before construction")
    result = {"all_required_refs_absent_STOP": rejected(request), "account_calls": 0}
    # Only if actual original refs later exist; do not fabricate refs to make
    # current36 positive. Each intact ref may be physically verified, no replay.
    if original_complete_request is not None:
        assert all(isinstance(original_complete_request["config"][n], dict) for n in NAMES)
        result["one_missing_STOP"] = {}
        for name in NAMES:
            value = deepcopy(original_complete_request)
            value["config"][name] = None
            result["one_missing_STOP"][name] = rejected(value)
    return result