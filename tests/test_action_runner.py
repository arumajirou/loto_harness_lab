from loto_harness_lab.dashboard.action_runner import action_map, grouped_actions


def test_action_registry_contains_core_actions() -> None:
    actions = action_map()
    assert "collect_metrics" in actions
    assert "research_radar" in actions
    assert "app_audit" in actions
    assert grouped_actions()
