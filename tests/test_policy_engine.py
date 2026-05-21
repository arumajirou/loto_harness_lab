from loto_harness_lab.safety.policy_engine import PolicyEngine


def test_blocks_rm_rf_root():
    engine = PolicyEngine({"policy": {"deny_command_patterns": ["rm -rf /"]}})
    risk = engine.classify_command("rm -rf /")
    assert risk.blocked


def test_redacts_password():
    engine = PolicyEngine({})
    assert "***REDACTED***" in engine.redact("password=abc123")
