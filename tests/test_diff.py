from flagdrift.diff import FlagValue, build_environment_flags, compute_drift

ON = FlagValue(True)
OFF = FlagValue(False)


def test_identical_environments_have_no_drift():
    snap = {"dev": {"a": ON, "b": OFF}, "prod": {"a": ON, "b": OFF}}
    assert compute_drift(snap) == []


def test_enabled_mismatch():
    drifts = compute_drift({"staging": {"a": ON}, "prod": {"a": OFF}})
    assert [d.feature for d in drifts] == ["a"]
    assert drifts[0].reasons == ["enabled"]


def test_value_mismatch_and_ignore_values():
    snap = {"staging": {"a": FlagValue(True, "blue")}, "prod": {"a": FlagValue(True, "red")}}
    assert compute_drift(snap)[0].reasons == ["value"]
    assert compute_drift(snap, ignore_values=True) == []


def test_numeric_and_string_values_are_equal():
    snap = {"dev": {"a": FlagValue(True, 1)}, "prod": {"a": FlagValue(True, "1")}}
    assert compute_drift(snap) == []


def test_missing_flag():
    drifts = compute_drift({"dev": {"a": ON}, "prod": {}})
    assert drifts[0].reasons == ["missing"]
    assert drifts[0].values["prod"] is None


def test_ignore_features():
    snap = {"dev": {"debug": ON}, "prod": {"debug": OFF}}
    assert compute_drift(snap, ignore_features=["debug"]) == []


def test_build_skips_overrides_and_resolves_names():
    states = [
        {"feature": 1, "enabled": True, "feature_state_value": "x", "identity": None, "feature_segment": None},
        {"feature": 1, "enabled": False, "identity": 99},  # identity override: skipped
        {"feature": 2, "enabled": True, "feature_segment": 5},  # segment override: skipped
        {"feature": {"id": 3, "name": "inline"}, "enabled": False, "feature_state_value": ""},
    ]
    flags = build_environment_flags(states, {1: "checkout", 2: "banner"})
    assert flags == {"checkout": FlagValue(True, "x"), "inline": FlagValue(False, None)}


def test_environment_order_is_natural_not_alphabetical():
    from flagdrift.diff import environment_sort_key

    names = ["Production", "Staging", "Development", "QA"]
    assert sorted(names, key=environment_sort_key) == ["Development", "QA", "Staging", "Production"]


def test_drift_keeps_the_order_of_the_snapshot():
    snap = {"Production": {"a": OFF}, "Staging": {"a": ON}}
    assert list(compute_drift(snap)[0].values) == ["Production", "Staging"]
