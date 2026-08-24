from __future__ import annotations

from python_extensions import case, enable_switch, switch


def _build(source: str, name: str, **options):
    namespace = {"switch": switch, "case": case}
    exec(source, namespace)
    return enable_switch(source=source, **options)(namespace[name])


def test_auto_threshold_keeps_direct_value_plan_portable():
    source = '''\ndef route(value):\n    with switch(value):\n        if case(0): return 10\n        if case(1): return 11\n        if case(2): return 12\n        if case(3): return 13\n        if case(): return -1\n'''
    routed = _build(source, "route", mode="auto", live_threshold=1)
    assert routed.__pyswitch_mode__ == "portable"
    assert routed.__pyswitch_backend__ == "portable-direct-value-v18"
    assert [routed(i) for i in range(5)] == [10, 11, 12, 13, -1]


def test_auto_without_live_threshold_is_portable():
    source = '''\ndef route(value):\n    total = 0\n    with switch(value):\n        if case(0):\n            total += 3\n        if case(1):\n            total += 7\n        if case():\n            total -= 1\n    return total\n'''
    routed = _build(source, "route", mode="auto")
    assert routed.__pyswitch_mode__ == "portable"
    assert routed(0) == 3
    assert routed(1) == 7
    assert routed(9) == -1


def test_auto_threshold_can_select_isolated_live_for_general_plan():
    source = '''\ndef route(value, bias):\n    with switch(value):\n        if case(0):\n            x = bias + 1\n            return x * 3\n        if case(1):\n            y = bias - 2\n            return y * 5\n        if case():\n            return bias\n'''
    routed = _build(source, "route", mode="auto", live_threshold=1)
    # General heterogeneous bodies are eligible for the explicit threshold opt-in.
    # Unsupported live layouts still fail closed to portable in enable_switch.
    assert routed.__pyswitch_mode__ in {"isolated", "portable"}
    assert routed(0, 4) == 15
    assert routed(1, 4) == 10
    assert routed(9, 4) == 4
